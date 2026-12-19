"""Empty board length 8, detours around walls, unreachable returns None, path cells are adjacent and unblocked."""

import random

import pytest

from game import rules
from game.actions import Move
from game.pathfinding import has_path, shortest_path, shortest_path_length
from game.state import GameState


def assert_valid_path(state, player, path):
    """Each step is one open orthogonal edge, and only the last cell is on the goal row."""
    cell = state.pawns[player]
    goal = state.goal_row(player)
    for nxt in path:
        assert abs(cell[0] - nxt[0]) + abs(cell[1] - nxt[1]) == 1
        assert not state.is_blocked(cell, nxt)
        assert cell[0] != goal
        cell = nxt
    assert cell[0] == goal


@pytest.mark.parametrize("player", [0, 1])
def test_empty_board_is_straight_line(new_state, player):
    assert shortest_path_length(new_state, player) == 8
    assert has_path(new_state, player)
    path = shortest_path(new_state, player)
    assert len(path) == 8
    assert all(c == 4 for _, c in path)
    assert path[-1][0] == new_state.goal_row(player)
    assert new_state.pawns[player] not in path


def test_pawn_on_goal_row_has_zero_length(new_state):
    new_state.pawns[0] = (0, 3)
    assert shortest_path_length(new_state, 0) == 0
    assert shortest_path(new_state, 0) == []
    assert has_path(new_state, 0)


def test_pawns_do_not_block(new_state):
    new_state.pawns = [(8, 4), (7, 4)]
    assert shortest_path_length(new_state, 0) == 8
    assert shortest_path(new_state, 0)[0] == (7, 4)


def test_single_wall_costs_one_sidestep(new_state):
    new_state.apply(Move("H", 7, 3))  # blocks cols 3 and 4 above row 8
    assert shortest_path_length(new_state, 0) == 9
    assert_valid_path(new_state, 0, shortest_path(new_state, 0))
    # Player 1 walks down the same column, so the wall costs it a sidestep too.
    assert shortest_path_length(new_state, 1) == 9


def test_long_detour_around_barrier(new_state):
    # A horizontal barrier under row 3 from column 0 to 7 leaves only column 8 open.
    for c in (0, 2, 4, 6):
        new_state.h_walls.add((3, c))
    new_state.pawns[0] = (8, 0)
    path = shortest_path(new_state, 0)
    assert_valid_path(new_state, 0, path)
    assert (4, 8) in path and (3, 8) in path
    assert shortest_path_length(new_state, 0) == len(path) == 8 + 8


def test_sealed_goal_is_unreachable(new_state):
    for c in (0, 2, 4, 6):
        new_state.h_walls.add((3, c))
    # Column 8 is the only gap. Close it into a dead end at (3, 8).
    new_state.v_walls.add((3, 7))  # between columns 7 and 8 on rows 3 and 4
    new_state.h_walls.add((2, 7))  # above (3, 7) and (3, 8)
    assert shortest_path_length(new_state, 0) is None
    assert shortest_path(new_state, 0) is None
    assert not has_path(new_state, 0)
    assert not has_path(new_state, 1)


def test_box_around_pawn_is_unreachable(new_state):
    new_state.pawns[1] = (0, 0)
    new_state.h_walls.add((0, 0))  # under (0,0) and (0,1)
    new_state.v_walls.add((0, 0))  # right of (0,0) and (1,0)
    assert not has_path(new_state, 1)
    assert has_path(new_state, 0)


def test_queries_do_not_change_state(new_state):
    new_state.apply(Move("V", 3, 3))
    before = new_state.to_dict()
    shortest_path(new_state, 0)
    shortest_path_length(new_state, 1)
    has_path(new_state, 0)
    assert new_state.to_dict() == before


def test_rules_wrapper_delegates_to_has_path(new_state, monkeypatch):
    calls = []

    def spy(state, player):
        calls.append(player)
        return True

    monkeypatch.setattr("game.pathfinding.has_path", spy)
    assert rules._reaches_goal(new_state, 1)
    assert calls == [1]


def _reference_length(state, player):
    """Plain BFS written independently, using only GameState.is_blocked."""
    start = state.pawns[player]
    goal = state.goal_row(player)
    dist = {start: 0}
    frontier = [start]
    while frontier:
        nxt = []
        for r, c in frontier:
            if r == goal:
                return dist[(r, c)]
            for other in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if other not in dist and not state.is_blocked((r, c), other):
                    dist[other] = dist[(r, c)] + 1
                    nxt.append(other)
        frontier = nxt
    return None


def test_random_legal_games_match_reference():
    rng = random.Random(472)
    for _ in range(12):
        state = GameState()
        for _ in range(30):
            moves = rules.legal_moves(state)
            if not moves:
                break
            state.apply(rng.choice(moves))
            for player in (0, 1):
                expected = _reference_length(state, player)
                assert expected is not None  # legal play never seals a goal
                assert shortest_path_length(state, player) == expected
                assert_valid_path(state, player, shortest_path(state, player))
