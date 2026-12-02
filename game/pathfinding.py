"""BFS over the 9x9 grid. Pawns are ignored; only walls block (see DESIGN.md assumptions).

These functions are the hottest code in the project: wall legality and the evaluation
function both call them thousands of times per AI move. Keep them allocation-light.
"""

from __future__ import annotations

from game.state import GameState


def shortest_path_length(state: GameState, player: int) -> int | None:
    """Number of steps from the player's pawn to its goal row, or None if unreachable."""
    raise NotImplementedError


def shortest_path(state: GameState, player: int) -> list[tuple[int, int]] | None:
    """The cells of one shortest path, start excluded, goal included. Used by Greedy AI
    and by wall-candidate filtering."""
    raise NotImplementedError


def has_path(state: GameState, player: int) -> bool:
    return shortest_path_length(state, player) is not None
