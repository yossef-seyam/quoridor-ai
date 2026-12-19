"""State mutations, board edges, copies and JSON round trips."""

import json

import pytest

from game.actions import Move
from game.state import GameState


def test_start(new_state):
    assert new_state.size == 9
    assert new_state.pawns == [(8, 4), (0, 4)]
    assert new_state.current_player == 0
    assert new_state.walls_left == [10, 10]
    assert not (new_state.history or new_state.h_walls or new_state.v_walls)
    assert [new_state.goal_row(p) for p in (0, 1)] == [0, 8]
    assert new_state.winner() is None
    assert not new_state.is_terminal()


def test_custom_size_and_stock():
    state = GameState(5, 3)
    assert state.pawns == [(4, 2), (0, 2)]
    assert state.walls_left == [3, 3]
    assert state.goal_row(1) == 4
    assert state.is_blocked((4, 3), (5, 3))
    assert state.copy().to_dict() == state.to_dict()


@pytest.mark.parametrize("kind", ["H", "V"])
@pytest.mark.parametrize("anchor", [(0, 0), (2, 3), (7, 7)])
def test_a_wall_blocks_exactly_two_undirected_edges(new_state, kind, anchor):
    r, c = anchor
    new_state.apply(Move(kind, r, c))
    if kind == "H":
        expected = {((r, c + i), (r + 1, c + i)) for i in (0, 1)}
    else:
        expected = {((r + i, c), (r + i, c + 1)) for i in (0, 1)}
    for x in range(9):
        for y in range(9):
            a = (x, y)
            for b in ((x + 1, y), (x, y + 1)):
                blocked = 9 in b or (a, b) in expected
                assert new_state.is_blocked(a, b) == blocked
                assert new_state.is_blocked(b, a) == blocked


@pytest.mark.parametrize(
    "a,b",
    [
        ((0, 2), (-1, 2)),
        ((2, 0), (2, -1)),
        ((8, 5), (9, 5)),
        ((5, 8), (5, 9)),
    ],
)
def test_board_edge_counts_as_blocked(new_state, a, b):
    assert new_state.is_blocked(a, b)
    assert new_state.is_blocked(b, a)


def test_apply_updates_only_the_mover(new_state):
    new_state.apply(Move("P", 7, 4))
    assert new_state.pawns == [(7, 4), (0, 4)]
    assert new_state.walls_left == [10, 10]
    assert new_state.current_player == 1
    new_state.apply(Move("H", 3, 3))
    assert new_state.walls_left == [10, 9]
    assert new_state.current_player == 0
    assert new_state.h_walls == {(3, 3)}
    assert len(new_state.history) == 2


def test_copy_is_independent_including_history(new_state):
    new_state.apply(Move("H", 3, 4))
    new_state.apply(Move("V", 6, 7))
    before = new_state.to_dict()
    child = new_state.copy()
    assert child.to_dict() == before
    child.undo()
    child.undo()
    child.apply(Move("P", 7, 4))
    assert child.pawns[0] == (7, 4)
    assert child.walls_left == [10, 10]
    assert not child.v_walls and not child.h_walls
    assert new_state.to_dict() == before


def test_json_round_trip_restores_every_turn(new_state):
    snapshots = []
    for text in ("e2", "e8", "a1h", "h8v", "e3", "e7"):
        snapshots.append(new_state.to_dict())
        new_state.apply(Move.from_notation(text))
    loaded = GameState.from_dict(json.loads(json.dumps(new_state.to_dict())))
    assert loaded.to_dict() == new_state.to_dict()
    for before in reversed(snapshots):
        loaded.undo()
        new_state.undo()
        assert loaded.to_dict() == new_state.to_dict() == before


def test_fixed_position_without_history(new_state):
    new_state.pawns = [(4, 4), (4, 3)]
    new_state.h_walls.add((2, 2))
    data = new_state.to_dict()
    del data["history"]
    loaded = GameState.from_dict(data)
    data["pawns"][0][0] = 0
    data["walls_left"][1] = 0
    data["h_walls"].clear()
    assert loaded.to_dict() == new_state.to_dict()
    assert loaded.history == []


def test_undo_empty_does_not_change_turn(new_state):
    before = new_state.to_dict()
    with pytest.raises(IndexError):
        new_state.undo()
    assert new_state.to_dict() == before
