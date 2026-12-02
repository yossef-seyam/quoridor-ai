"""Game state: pawn positions, walls, walls left, side to move, and move history.

Contract (see docs/DESIGN.md, section 3):
- Cells are (row, col), 0..8, row 0 at the top.
- Player 0 starts at (8, 4) and wins on row 0. Player 1 starts at (0, 4) and wins on row 8.
- The state is MUTABLE. `apply` pushes onto a history stack and `undo` pops it, so search
  never copies the whole state. Use `copy()` when handing a state to another thread.
- `apply` does NOT validate. Validate human input with `rules.is_legal` first.
"""

from __future__ import annotations

from game.actions import Move


class GameState:
    def __init__(self, size: int = 9, walls_per_player: int = 10) -> None:
        self.size = size
        self.pawns: list[tuple[int, int]] = []        # index = player id
        self.walls_left: list[int] = []
        self.h_walls: set[tuple[int, int]] = set()    # anchors of horizontal walls
        self.v_walls: set[tuple[int, int]] = set()    # anchors of vertical walls
        self.current_player: int = 0
        self.history: list = []                       # whatever undo() needs
        raise NotImplementedError

    # --- queries ---------------------------------------------------------
    def goal_row(self, player: int) -> int:
        raise NotImplementedError

    def winner(self) -> int | None:
        """0 or 1 if that player's pawn is on its goal row, else None."""
        raise NotImplementedError

    def is_terminal(self) -> bool:
        raise NotImplementedError

    def is_blocked(self, cell: tuple[int, int], neighbor: tuple[int, int]) -> bool:
        """True if a wall (or the board edge) separates two orthogonally adjacent cells."""
        raise NotImplementedError

    # --- mutation --------------------------------------------------------
    def apply(self, move: Move) -> None:
        """Play `move` for the current player and switch turns. No validation."""
        raise NotImplementedError

    def undo(self) -> None:
        """Revert the last `apply`. Must restore the state exactly."""
        raise NotImplementedError

    def copy(self) -> "GameState":
        raise NotImplementedError

    # --- persistence (bonus: save/load) ----------------------------------
    def to_dict(self) -> dict:
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict) -> "GameState":
        raise NotImplementedError
