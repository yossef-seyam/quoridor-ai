"""Minimax, alpha-beta and iterative deepening in ONE place, switched by flags.

Why one module: the pruning experiment (spec 3.5) compares node counts with and without
alpha-beta at the same depth, so both must share the same move generator and evaluation.

Node counting: every call of the recursive search function counts as one node.

Time control (Hard AI):
- `deadline` is an absolute time.perf_counter() value.
- Check it every few hundred nodes; on timeout raise SearchTimeout.
- iterative_deepening keeps the best move of the last COMPLETED depth, and computes a
  fallback move before depth 1 so it can always return something legal.

Implementation notes:
- Minimax is written in negamax form: a position's score is always from the side to
  move, and a child's score is negated. This is the same algorithm with one code path
  for both players.
- The deadline is checked at EVERY node and also inside move generation and ordering
  (candidate_moves / order_moves call `check` before each BFS). Those two functions are the
  most expensive part of a node, so checking only every few nodes could overrun the limit.
  time.perf_counter() costs well under a microsecond, far less than one BFS.
- apply/undo are paired with try/finally, so the state is restored even when
  SearchTimeout unwinds the recursion.
- use_tt (bonus): a table keyed by the position remembers the best move found there.
  It is used only to search that move first, never to cut off a search, so scores and
  chosen moves are exactly the same with and without it; only node counts change.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import config
from ai.evaluation import evaluate
from ai.move_ordering import candidate_moves, order_moves
from game.actions import Move
from game.pathfinding import shortest_path_length
from game.rules import legal_moves, legal_pawn_moves
from game.state import GameState


class SearchTimeout(Exception):
    pass


@dataclass
class SearchResult:
    move: Move | None
    score: float
    nodes: int
    depth: int          # deepest depth fully completed
    timed_out: bool = False


def _position_key(state: GameState) -> tuple:
    return (
        tuple(state.pawns),
        tuple(state.walls_left),
        frozenset(state.h_walls),
        frozenset(state.v_walls),
        state.current_player,
    )


class _Searcher:
    """Holds the counters and settings shared by every node of one search."""

    def __init__(self, state, weights, alpha_beta, ordering, deadline, tt):
        self.state = state
        self.weights = weights
        self.alpha_beta = alpha_beta
        self.ordering = ordering
        self.deadline = deadline
        self.tt = tt                    # dict or None
        self.nodes = 0

    def _moves(self, first: Move | None) -> list[Move]:
        moves = candidate_moves(self.state, check=self.check_time)
        if self.tt is not None and first is None:
            first = self.tt.get(_position_key(self.state))
        if self.ordering:
            return order_moves(self.state, moves, best_first=first, check=self.check_time)
        if first is not None and first in moves:
            moves.remove(first)
            moves.insert(0, first)
        return moves

    def check_time(self) -> None:
        """Raise SearchTimeout once the deadline has passed (no-op without a deadline)."""
        if self.deadline is not None and time.perf_counter() >= self.deadline:
            raise SearchTimeout

    def _tick(self) -> None:
        self.nodes += 1
        self.check_time()

    def node(self, depth: int, ply: int, alpha: float, beta: float,
             first: Move | None = None) -> tuple[float, Move | None]:
        """Negamax value of the current position for the side to move, and its best move."""
        self._tick()
        state = self.state
        if state.is_terminal():
            # The previous mover just won, so the side to move has lost.
            return -(config.WIN_SCORE - ply), None
        if depth == 0:
            return evaluate(state, state.current_player, self.weights), None

        moves = self._moves(first)
        if not moves:   # boxed in with no walls: cannot happen in legal play, but stay safe
            return evaluate(state, state.current_player, self.weights), None

        best_score, best_move = -math.inf, None
        for move in moves:
            state.apply(move)
            try:
                score = -self.node(depth - 1, ply + 1, -beta, -alpha)[0]
            finally:
                state.undo()
            if score > best_score:
                best_score, best_move = score, move
            if self.alpha_beta:
                alpha = max(alpha, score)
                if alpha >= beta:
                    break
        if self.tt is not None:
            self.tt[_position_key(state)] = best_move
        return best_score, best_move


def _run(state, depth, weights, alpha_beta, ordering, deadline, tt, first=None):
    searcher = _Searcher(state, weights, alpha_beta, ordering, deadline, tt)
    try:
        score, move = searcher.node(depth, 0, -math.inf, math.inf, first)
    except SearchTimeout:
        return SearchResult(None, 0.0, searcher.nodes, 0, timed_out=True)
    return SearchResult(move, score, searcher.nodes, depth)


def search(
    state: GameState,
    depth: int,
    *,
    weights: dict,
    alpha_beta: bool = True,
    ordering: bool = True,
    deadline: float | None = None,
    use_tt: bool = False,          # bonus: transposition table
) -> SearchResult:
    """Fixed-depth search from the current player's point of view.

    Raises SearchTimeout if `deadline` passes before the search finishes; the state is
    left exactly as it was given.
    """
    if depth < 1:
        raise ValueError("depth must be at least 1")
    result = _run(state, depth, weights, alpha_beta, ordering, deadline,
                  {} if use_tt else None)
    if result.timed_out:
        raise SearchTimeout
    return result


def fallback_move(state: GameState) -> Move | None:
    """Greedy step: the legal pawn move that leaves the shortest path to the goal.

    Choosing among legal_pawn_moves (not just the next path cell) handles the case where
    the opponent stands on the next cell of the path and a jump is needed.
    """
    player = state.current_player
    best, best_len = None, math.inf
    for move in legal_pawn_moves(state, player):
        state.apply(move)
        try:
            length = shortest_path_length(state, player)
        finally:
            state.undo()
        if length is not None and length < best_len:
            best, best_len = move, length
    if best is None:
        moves = legal_moves(state)
        best = moves[0] if moves else None
    return best


def _deadline_for(start: float, time_limit: float) -> float:
    """Stop HARD_SAFETY_MARGIN before the limit (a quarter of it for very short limits)."""
    margin = min(config.HARD_SAFETY_MARGIN, time_limit / 4)
    return start + time_limit - margin


def iterative_deepening(
    state: GameState,
    time_limit: float,
    *,
    weights: dict,
    max_depth: int = 20,
    ordering: bool = True,
    use_tt: bool = False,
) -> SearchResult:
    """Depth 1, 2, 3, ... until the deadline. Must ALWAYS return a legal move in time.

    `time_limit` is the whole budget in seconds, measured from this call. The result holds
    the best move of the deepest completed depth (the greedy fallback if none completed),
    the total nodes over all depths, and timed_out=True if a depth was cut off.
    """
    start = time.perf_counter()
    deadline = _deadline_for(start, time_limit)
    result = SearchResult(fallback_move(state), 0.0, 0, 0)
    if state.is_terminal():
        return result
    tt = {} if use_tt else None
    nodes = 0
    for depth in range(1, max_depth + 1):
        attempt = _run(state, depth, weights, True, ordering, deadline, tt, first=result.move)
        nodes += attempt.nodes
        if attempt.timed_out:
            result.timed_out = True
            break
        result = SearchResult(attempt.move, attempt.score, nodes, depth)
        if abs(attempt.score) >= config.WIN_SCORE - max_depth:
            break   # forced win or loss found: deeper search cannot change it
    result.nodes = nodes
    return result
