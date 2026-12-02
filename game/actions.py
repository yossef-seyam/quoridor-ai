"""Move encoding shared by game, AI, GUI and experiments.

A Move is an immutable, hashable NamedTuple:
    Move("P", r, c)  -> move the pawn to cell (r, c)
    Move("H", r, c)  -> horizontal wall anchored at intersection (r, c), 0 <= r, c <= 7
    Move("V", r, c)  -> vertical wall anchored at intersection (r, c), 0 <= r, c <= 7

Wall geometry (see docs/DESIGN.md, section 3.2):
    H(r, c) blocks the edges between rows r and r+1, for columns c and c+1.
    V(r, c) blocks the edges between cols c and c+1, for rows r and r+1.
"""

from __future__ import annotations

from typing import NamedTuple

PAWN, HWALL, VWALL = "P", "H", "V"


class Move(NamedTuple):
    kind: str   # PAWN, HWALL or VWALL
    row: int
    col: int

    @property
    def is_wall(self) -> bool:
        return self.kind != PAWN

    def to_notation(self) -> str:
        """Human-readable form for logs, e.g. 'e2' for a pawn move or 'e3h' for a wall."""
        raise NotImplementedError

    @classmethod
    def from_notation(cls, text: str) -> "Move":
        raise NotImplementedError
