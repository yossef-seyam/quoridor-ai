"""Move generation and legality. Pure functions over GameState; nothing here mutates it permanently.

Rule checklist (spec section 2), each one needs a test:
- Pawn moves one cell orthogonally, never through walls or onto the opponent.
- Straight jump over an adjacent opponent if nothing blocks it.
- If a wall or the board edge blocks the straight jump, diagonal moves around the opponent.
- A wall must be inside the board, must not overlap a same-orientation wall,
  must not cross the other orientation at the same anchor, and the player must have walls left.
- A wall must leave a path to the goal for BOTH players (_reaches_goal until M2 lands).
"""

from __future__ import annotations

from collections import deque

from game.actions import HWALL, PAWN, VWALL, Move
from game.state import GameState

_STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def legal_pawn_moves(state: GameState, player: int) -> list[Move]:
    """Generate destinations for either pawn, regardless of whose turn it is."""
    if state.is_terminal():
        return []
    start = state.pawns[player]
    opponent = state.pawns[1 - player]
    moves = []
    for dr, dc in _STEPS:
        r, c = start[0] + dr, start[1] + dc
        if state.is_blocked(start, (r, c)):
            continue
        if (r, c) != opponent:
            moves.append(Move(PAWN, r, c))
            continue

        beyond = (r + dr, c + dc)
        if not state.is_blocked(opponent, beyond):
            moves.append(Move(PAWN, *beyond))
            continue

        # The straight jump is closed. Try both perpendicular exits from the opponent.
        for side in ((r + dc, c - dr), (r - dc, c + dr)):
            if not state.is_blocked(opponent, side):
                moves.append(Move(PAWN, *side))
    return moves


def wall_fits(state: GameState, move: Move) -> bool:
    """Check only wall geometry, independent of stock, turn and reachability."""
    kind, r, c = move
    limit = state.size - 1
    if type(r) is not int or type(c) is not int or not (0 <= r < limit and 0 <= c < limit):
        return False
    if (r, c) in state.h_walls or (r, c) in state.v_walls:
        return False
    if kind == HWALL:
        return (r, c - 1) not in state.h_walls and (r, c + 1) not in state.h_walls
    if kind == VWALL:
        return (r - 1, c) not in state.v_walls and (r + 1, c) not in state.v_walls
    return False


def _reaches_goal(state: GameState, player: int) -> bool:
    """Wall-only BFS. M2 can replace this body with pathfinding.has_path(state, player)."""
    start = state.pawns[player]
    goal = state.goal_row(player)
    queue = deque([start])
    seen = {start}
    while queue:
        cell = queue.popleft()
        r, c = cell
        if r == goal:
            return True
        for dr, dc in _STEPS:
            other = (r + dr, c + dc)
            if other not in seen and not state.is_blocked(cell, other):
                seen.add(other)
                queue.append(other)
    return False


def _keeps_paths(state: GameState, move: Move) -> bool:
    """Temporarily add a fitting wall without consuming either player's turn."""
    walls = state.h_walls if move.kind == HWALL else state.v_walls
    anchor = (move.row, move.col)
    walls.add(anchor)
    try:
        return _reaches_goal(state, 0) and _reaches_goal(state, 1)
    finally:
        walls.remove(anchor)


def legal_wall_moves(state: GameState, player: int) -> list[Move]:
    """All walls the specified player may place, checking geometry before BFS."""
    if state.is_terminal() or state.walls_left[player] <= 0:
        return []
    candidates = (
        Move(kind, r, c)
        for kind in (HWALL, VWALL)
        for r in range(state.size - 1)
        for c in range(state.size - 1)
    )
    return [m for m in candidates if wall_fits(state, m) and _keeps_paths(state, m)]


def legal_moves(state: GameState) -> list[Move]:
    """Pawn moves first, then walls, for the current player."""
    p = state.current_player
    return legal_pawn_moves(state, p) + legal_wall_moves(state, p)


def is_legal(state: GameState, move: Move) -> bool:
    """Check just one candidate, without generating every possible wall."""
    if not isinstance(move, Move) or state.is_terminal():
        return False
    p = state.current_player
    if move.kind == PAWN:
        return (
            type(move.row) is int
            and type(move.col) is int
            and move in legal_pawn_moves(state, p)
        )
    return state.walls_left[p] > 0 and wall_fits(state, move) and _keeps_paths(state, move)
