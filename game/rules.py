"""Move generation and legality. Pure functions over GameState; nothing here mutates it permanently.

Rule checklist (spec section 2), each one needs a test:
- Pawn moves one cell orthogonally, never through walls or onto the opponent.
- Straight jump over an adjacent opponent if nothing blocks it.
- If a wall or the board edge blocks the straight jump, diagonal moves around the opponent.
- A wall must be inside the board, must not overlap a same-orientation wall,
  must not cross the other orientation at the same anchor, and the player must have walls left.
- A wall must leave a path to the goal for BOTH players (pathfinding.has_path).
"""

from __future__ import annotations

from game.actions import Move
from game.state import GameState


def legal_pawn_moves(state: GameState, player: int) -> list[Move]:
    raise NotImplementedError


def wall_fits(state: GameState, move: Move) -> bool:
    """Geometry only: in bounds, no overlap, no crossing. Cheap, no BFS."""
    raise NotImplementedError


def legal_wall_moves(state: GameState, player: int) -> list[Move]:
    """All walls that fit AND keep a path open for both players. Expensive (BFS per wall)."""
    raise NotImplementedError


def legal_moves(state: GameState) -> list[Move]:
    """Pawn moves first, then walls, for the current player."""
    raise NotImplementedError


def is_legal(state: GameState, move: Move) -> bool:
    """Used by the GUI to validate a human move."""
    raise NotImplementedError
