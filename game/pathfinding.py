"""BFS over the current grid. Pawns are ignored; only walls block (see DESIGN.md assumptions).

These functions are the hottest code in the project: wall legality and the evaluation
function both call them thousands of times per AI move. Keep them allocation-light.
"""

from __future__ import annotations

from collections import deque

from game.state import Cell, GameState


def _directions(axis: int, target: int) -> tuple[Cell, ...]:
    """Forward first for deterministic ties, including horizontal races."""
    forward = -1 if target == 0 else 1
    if axis == 1:
        return ((0, forward), (-1, 0), (1, 0), (0, -forward))
    return ((forward, 0), (0, -1), (0, 1), (-forward, 0))


def _bfs(state: GameState, player: int) -> tuple[Cell | None, dict[Cell, Cell | None]]:
    """Return the first reachable goal-edge cell and a map for path reconstruction."""
    start = state.pawns[player]
    axis, goal = state.goals[player]
    if start[axis] == goal:
        return start, {start: None}
    steps = _directions(axis, goal)
    blocked = state.is_blocked
    parent: dict[Cell, Cell | None] = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        r, c = cell
        for dr, dc in steps:
            other = (r + dr, c + dc)
            if other in parent or blocked(cell, other):
                continue
            parent[other] = cell
            if other[axis] == goal:
                return other, parent
            queue.append(other)
    return None, parent


def shortest_path_length(state: GameState, player: int) -> int | None:
    """Number of steps from the player's pawn to its goal edge, or None if unreachable."""
    path = shortest_path(state, player)
    return None if path is None else len(path)


def shortest_path(state: GameState, player: int) -> list[tuple[int, int]] | None:
    """The cells of one shortest path, start excluded, goal included. Used by Greedy AI
    and by wall-candidate filtering."""
    end, parent = _bfs(state, player)
    if end is None:
        return None
    path = []
    cell = end
    while parent[cell] is not None:
        path.append(cell)
        cell = parent[cell]
    path.reverse()
    return path


def has_path(state: GameState, player: int) -> bool:
    return _bfs(state, player)[0] is not None
