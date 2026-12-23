"""Candidate generation and ordering for search.

Wall-candidate filtering (DESIGN.md section 5.2): full minimax over ~130 moves per ply is
far too slow in Python, so search only considers walls that touch the opponent's shortest
path or are near either pawn. The GUI still uses rules.legal_moves (the full set) for humans.
This filter is used identically with and without alpha-beta, so the pruning experiment is fair.

Time control: both functions run several BFS searches per call, so they accept an optional
`check` callable. The search passes its deadline check here; it is called before every BFS
and raises SearchTimeout once time is up, so move generation cannot overrun the deadline.
"""

from __future__ import annotations

from collections.abc import Callable

from game.actions import HWALL, PAWN, VWALL, Move
from game.pathfinding import shortest_path, shortest_path_length
from game.rules import is_legal, legal_pawn_moves
from game.state import Cell, GameState


def _walls_blocking_step(a: Cell, b: Cell) -> tuple[Move, Move]:
    """The two walls that would close the edge a <-> b (mirror of GameState.is_blocked)."""
    (r1, c1), (r2, c2) = a, b
    if c1 == c2:  # vertical step: closed by a horizontal wall under the upper cell
        top = min(r1, r2)
        return Move(HWALL, top, c1 - 1), Move(HWALL, top, c1)
    left = min(c1, c2)  # horizontal step: closed by a vertical wall right of the left cell
    return Move(VWALL, r1 - 1, left), Move(VWALL, r1, left)


def _path_edges(state: GameState, player: int) -> set[tuple[Cell, Cell]]:
    """Edges (in walking order) of one shortest path of `player`; empty if none."""
    path = shortest_path(state, player)
    if not path:
        return set()
    cells = [state.pawns[player], *path]
    return set(zip(cells, cells[1:]))


def _walls_cutting(edges: set[tuple[Cell, Cell]]) -> set[Move]:
    return {wall for a, b in edges for wall in _walls_blocking_step(a, b)}


def _walls_touching(cell: Cell) -> set[Move]:
    """Walls anchored on one of the four corners of `cell`."""
    r, c = cell
    return {
        Move(kind, ar, ac)
        for kind in (HWALL, VWALL)
        for ar in (r - 1, r)
        for ac in (c - 1, c)
    }


def _no_check() -> None:
    pass


def candidate_moves(state: GameState, check: Callable[[], None] = _no_check) -> list[Move]:
    """Legal pawn moves + filtered legal walls for the current player.

    Walls kept: every wall that cuts the opponent's current shortest path (the only walls
    that can lengthen it), plus walls on the corners of either pawn's cell (defence and
    local fights). Each one is still checked with rules.is_legal (geometry, then BFS).
    The order is deterministic: pawn moves, then walls sorted by (kind, row, col).
    """
    player = state.current_player
    moves = legal_pawn_moves(state, player)
    if state.is_terminal() or state.walls_left[player] <= 0:
        return moves
    opponent = 1 - player
    check()
    walls = _walls_cutting(_path_edges(state, opponent))
    walls |= _walls_touching(state.pawns[player])
    walls |= _walls_touching(state.pawns[opponent])
    for wall in sorted(walls):
        check()     # each is_legal can run two BFS searches
        if is_legal(state, wall):
            moves.append(wall)
    return moves


def order_moves(state: GameState, moves: list[Move], best_first: Move | None = None,
                check: Callable[[], None] = _no_check) -> list[Move]:
    """Most promising first: previous-iteration best move, then pawn moves along the
    shortest path, then walls that lengthen the opponent's path most.

    Ranking (sorted is stable, so ties keep the input order):
    1. `best_first` (best move of the previous iteration / TT move), if it is in `moves`
    2. pawn moves that shorten the mover's path, shortest resulting path first
    3. walls that lengthen the opponent's path, biggest gain first. Only walls cutting the
       opponent's current shortest path can do that, so only those pay for a BFS.
    4. other pawn moves, then other walls
    """
    player = state.current_player
    opponent = 1 - player
    check()
    my_len = shortest_path_length(state, player)
    opp_len = shortest_path_length(state, opponent)
    cutters = _walls_cutting(_path_edges(state, opponent))

    def key(move: Move) -> tuple[int, int]:
        if move == best_first:
            return (0, 0)
        check()
        if move.kind == PAWN:
            state.apply(move)
            try:
                new_len = shortest_path_length(state, player)
            finally:
                state.undo()
            if my_len is not None and new_len is not None and new_len < my_len:
                return (1, new_len)
            return (3, 0)
        if move in cutters and opp_len is not None:
            state.apply(move)
            try:
                new_len = shortest_path_length(state, opponent)
            finally:
                state.undo()
            gain = (new_len - opp_len) if new_len is not None else 0
            if gain > 0:
                return (2, -gain)
        return (4, 0)

    return sorted(moves, key=key)
