"""Candidate generation and ordering for search.

Wall-candidate filtering (DESIGN.md section 5.2): full minimax over ~130 moves per ply is
far too slow in Python, so search only considers walls that touch the opponent's shortest
path or are near either pawn. The GUI still uses rules.legal_moves (the full set) for humans.
This filter is used identically with and without alpha-beta, so the pruning experiment is fair.
"""

from __future__ import annotations

from game.actions import Move
from game.state import GameState


def candidate_moves(state: GameState) -> list[Move]:
    """Legal pawn moves + filtered legal walls for the current player."""
    raise NotImplementedError


def order_moves(state: GameState, moves: list[Move], best_first: Move | None = None) -> list[Move]:
    """Most promising first: previous-iteration best move, then pawn moves along the
    shortest path, then walls that lengthen the opponent's path most."""
    raise NotImplementedError
