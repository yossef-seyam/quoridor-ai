"""Move encoding shared by game, AI, GUI and experiments.

A Move is an immutable, hashable NamedTuple:
    Move("P", r, c)  -> move the pawn to cell (r, c)
    Move("H", r, c)  -> horizontal wall anchored at intersection (r, c), 0 <= r, c < size - 1
    Move("V", r, c)  -> vertical wall anchored at intersection (r, c), 0 <= r, c < size - 1

Wall geometry (see docs/DESIGN.md, section 3.2):
    H(r, c) blocks the edges between rows r and r+1, for columns c and c+1.
    V(r, c) blocks the edges between cols c and c+1, for rows r and r+1.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from config import BOARD_SIZE

PAWN, HWALL, VWALL = "P", "H", "V"


class Move(NamedTuple):
    kind: str  # PAWN, HWALL or VWALL
    row: int
    col: int

    @property
    def is_wall(self) -> bool:
        return self.kind != PAWN

    def to_notation(self, size: int = BOARD_SIZE) -> str:
        """Human-readable form for logs, e.g. 'e2' for a pawn move or 'e3h' for a wall."""
        if self.kind not in (PAWN, HWALL, VWALL):
            raise ValueError(f"Unknown move kind: {self.kind!r}")
        # A wall is named for the cell below and to the left of its anchor.
        limit = size - int(self.is_wall)
        if (
            type(self.row) is not int
            or type(self.col) is not int
            or not (0 <= self.row < limit and 0 <= self.col < limit)
        ):
            raise ValueError("Move is outside the board")
        suffix = self.kind.lower() if self.is_wall else ""
        return f"{chr(ord('a') + self.col)}{limit - self.row}{suffix}"

    @classmethod
    def from_notation(cls, text: str, size: int = BOARD_SIZE) -> Move:
        """Decode pawn and wall notation, including two-digit ranks on larger boards."""
        if not isinstance(text, str):
            raise TypeError("Expected move notation")
        match = re.fullmatch(r"([a-z])([1-9][0-9]*)([hv]?)", text.strip().lower())
        if match:
            letter, rank, wall = match.groups()
            limit = size - int(bool(wall))
            col = ord(letter) - ord("a")
            row = limit - int(rank)
            if 0 <= row < limit and col < limit:
                return cls(wall.upper() or PAWN, row, col)
        raise ValueError(f"Invalid move notation: {text!r}")
