"""Move generation and legality. Pure functions over GameState; nothing here mutates it permanently.

Rule checklist (spec section 2), each one needs a test:
- Pawn moves one cell orthogonally, never through walls or onto the opponent.
- Straight jump over an adjacent opponent if nothing blocks it.
- If a wall or the board edge blocks the straight jump, diagonal moves around the opponent.
- A wall must be inside the board, must not overlap a same-orientation wall,
  must not cross the other orientation at the same anchor, and the player must have walls left.
- A wall must leave a path to the goal for every player (pathfinding.has_path).
"""

from __future__ import annotations

from game import pathfinding
from game.actions import HWALL, PAWN, VWALL, Move
from game.state import GameState

_STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def legal_pawn_moves(state: GameState, player: int) -> list[Move]:
    """Jump one adjacent pawn. If the landing is blocked, try the side exits."""
    if state.is_terminal():
        return []
    occupied = state.pawns
    start = occupied[player]
    moves = []
    for dr, dc in _STEPS:
        r, c = start[0] + dr, start[1] + dc
        neighbor = (r, c)
        if state.is_blocked(start, neighbor):
            continue
        if neighbor not in occupied:
            moves.append(Move(PAWN, r, c))
            continue

        beyond = (r + dr, c + dc)
        if beyond not in occupied and not state.is_blocked(neighbor, beyond):
            moves.append(Move(PAWN, *beyond))
            continue

        # A second pawn also closes the landing. Never jump two in a row.
        for side in ((r + dc, c - dr), (r - dc, c + dr)):
            if side not in occupied and not state.is_blocked(neighbor, side):
                move = Move(PAWN, *side)
                if move not in moves:   # two adjacent pawns can share an exit
                    moves.append(move)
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
    """Path rule check used by every wall probe.

    Kept as a thin named wrapper (rather than calling pathfinding directly) so tests
    can monkeypatch it to count or interrupt the BFS calls made by wall legality.
    """
    return pathfinding.has_path(state, player)


def _keeps_paths(state: GameState, move: Move) -> bool:
    """Temporarily add a fitting wall without consuming either player's turn."""
    walls = state.h_walls if move.kind == HWALL else state.v_walls
    anchor = (move.row, move.col)
    walls.add(anchor)
    try:
        for p in range(state.num_players):
            if not _reaches_goal(state, p):
                return False
        return True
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


def next_active_player(state: GameState) -> int:
    """A narrow corridor can leave a pawn behind two others with no legal action.

    A player with any valid pawn move or wall must take their turn. Only probe
    walls when all pawn moves are blocked. The caller checks for a winner first.
    """
    for offset in range(state.num_players):
        p = (state.current_player + offset) % state.num_players
        if legal_pawn_moves(state, p) or legal_wall_moves(state, p):
            return p
    # All pawns being immobile would require every goal path to be sealed.
    return state.current_player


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
