"""BFS over the 9x9 grid. Pawns are ignored; only walls block (see DESIGN.md assumptions).

These functions are the hottest code in the project: wall legality and the evaluation
function both call them thousands of times per AI move. Keep them allocation-light.
"""

from __future__ import annotations

from collections import deque

from game.state import Cell, GameState


def _directions(player: int) -> tuple[tuple[int, int], ...]:
    """Forward first, then sideways, then back, so ties resolve toward the goal.

    Player 0 walks up (row 0), player 1 walks down (row 8). The order only changes
    which of several equally short paths `shortest_path` returns, never the length.
    """
    forward = -1 if player == 0 else 1
    return ((forward, 0), (0, -1), (0, 1), (-forward, 0))


def _bfs(state: GameState, player: int) -> tuple[Cell | None, dict[Cell, Cell | None]]:
    """Search from the player's pawn until any goal-row cell is reached.

    Returns the goal cell that was reached (None if the goal row is walled off) and the
    parent map, which `shortest_path` walks backwards. The edge test is
    `state.is_blocked`, so pathfinding and move generation agree on what a wall blocks.
    """
    start = state.pawns[player]
    goal = state.goal_row(player)
    if start[0] == goal:
        return start, {start: None}
    steps = _directions(player)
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
            if other[0] == goal:
                return other, parent
            queue.append(other)
    return None, parent


def shortest_path_length(state: GameState, player: int) -> int | None:
    """Number of steps from the player's pawn to its goal row, or None if unreachable."""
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
