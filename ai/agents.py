"""Concrete agents and the factory the GUI and experiments use.

    make_agent("random") / "greedy" / "medium" / "hard"

Easy level in the GUI = greedy (spec allows random or greedy). Random is kept for the
strength-target experiment (Hard must beat Random >= 90%, Greedy >= 70%).

Every agent:
- returns a legal Move and leaves the given state exactly as it was (search pairs every
  apply with an undo, the simple agents only test moves with apply/undo too);
- fills `last_stats` = {"nodes", "depth", "time"} after each call (base_agent.py).
  Random and Greedy do no search, so they report 0 nodes and depth 0.
"""

from __future__ import annotations

import math
import random
import time

import config
from ai.base_agent import Agent
from ai.search import iterative_deepening, search
from game.actions import Move
from game.pathfinding import shortest_path_length
from game.rules import legal_moves, legal_pawn_moves
from game.state import GameState


def _no_move_error(state: GameState) -> ValueError:
    return ValueError(f"No legal move for player {state.current_player}"
                      + (" (game is over)" if state.is_terminal() else ""))


class RandomAgent(Agent):
    """Uniformly random legal move (pawn moves and every legal wall), seeded."""
    name = "random"

    def __init__(self, seed: int | None = None) -> None:
        super().__init__()
        self.rng = random.Random(seed)

    def choose_move(self, state: GameState) -> Move:
        start = time.perf_counter()
        moves = legal_moves(state)
        if not moves:
            raise _no_move_error(state)
        move = self.rng.choice(moves)
        self.last_stats = {"nodes": 0, "depth": 0, "time": time.perf_counter() - start}
        return move


class GreedyAgent(Agent):
    """Steps along its own shortest path and never places walls.

    It plays the legal pawn move that leaves the shortest path to its goal row. Checking
    every legal pawn move (not only the next cell of one BFS path) means it also jumps
    when the opponent stands in the way. When several moves are equally short, one is
    picked with the seeded random generator, so experiment games are not all identical;
    seed=None keeps the first one (fully deterministic, same as search.fallback_move).
    """
    name = "greedy"

    def __init__(self, seed: int | None = None) -> None:
        super().__init__()
        self.rng = random.Random(seed) if seed is not None else None

    def choose_move(self, state: GameState) -> Move:
        start = time.perf_counter()
        player = state.current_player
        best: list[Move] = []
        best_len = math.inf
        for move in legal_pawn_moves(state, player):
            state.apply(move)
            try:
                length = shortest_path_length(state, player)
            finally:
                state.undo()
            if length is None:
                continue
            if length < best_len:
                best, best_len = [move], length
            elif length == best_len:
                best.append(move)
        if not best:   # cannot happen in legal play (a path always exists); stay safe
            moves = legal_moves(state)
            if not moves:
                raise _no_move_error(state)
            best = moves[:1]
        move = self.rng.choice(best) if self.rng is not None else best[0]
        self.last_stats = {"nodes": 0, "depth": 0, "time": time.perf_counter() - start}
        return move


class MediumAgent(Agent):
    """Plain minimax, fixed depth (config.MEDIUM_DEPTH), no alpha-beta.

    Uses ai.search.search with alpha_beta=False and ordering=False: without pruning the
    order of the moves cannot change the result, so ordering would only cost time.
    """
    name = "medium"

    def __init__(self, depth: int = config.MEDIUM_DEPTH, weights: dict | None = None) -> None:
        super().__init__()
        self.depth = depth
        self.weights = config.WEIGHTS if weights is None else weights

    def choose_move(self, state: GameState) -> Move:
        start = time.perf_counter()
        result = search(state, self.depth, weights=self.weights,
                        alpha_beta=False, ordering=False)
        move = result.move
        if move is None:
            raise _no_move_error(state)
        self.last_stats = {"nodes": result.nodes, "depth": result.depth,
                           "time": time.perf_counter() - start}
        return move


class HardAgent(Agent):
    """Alpha-beta + iterative deepening + move ordering, config.HARD_TIME_LIMIT per move.

    The whole time budget is passed to iterative_deepening, which keeps the safety
    margin (config.HARD_SAFETY_MARGIN) for itself and always has a legal fallback move,
    so choose_move returns in under `time_limit` seconds.
    """
    name = "hard"

    def __init__(self, time_limit: float = config.HARD_TIME_LIMIT, weights: dict | None = None,
                 use_tt: bool = False) -> None:
        super().__init__()
        self.time_limit = time_limit
        self.weights = config.WEIGHTS if weights is None else weights
        self.use_tt = use_tt
        if use_tt:
            self.name = "hard_tt"

    def choose_move(self, state: GameState) -> Move:
        start = time.perf_counter()
        result = iterative_deepening(state, self.time_limit, weights=self.weights,
                                     ordering=True, use_tt=self.use_tt)
        move = result.move
        if move is None:
            raise _no_move_error(state)
        self.last_stats = {"nodes": result.nodes, "depth": result.depth,
                           "time": time.perf_counter() - start}
        return move


AGENTS = {"random": RandomAgent, "greedy": GreedyAgent,
          "medium": MediumAgent, "hard": HardAgent}


def make_agent(level: str, **kwargs) -> Agent:
    """Build an agent by name. `kwargs` go to that agent's constructor."""
    if level not in AGENTS:
        raise ValueError(f"Unknown agent {level!r}; choose from {sorted(AGENTS)}")
    return AGENTS[level](**kwargs)
