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


@pytest.mark.parametrize("size", [7, 9, 11])
def test_four_player_goals_and_initial_paths(size):
    from game.pathfinding import shortest_path

    state = GameState(size=size, num_players=4)
    last, mid = size - 1, size // 2
    assert state.pawns == [(last, mid), (mid, 0), (0, mid), (mid, last)]
    assert state.walls_left == [5] * 4
    assert state.winner() is None
    for p in range(4):
        path = shortest_path(state, p)
        assert len(path) == last
        assert path[-1] == state.pawns[(p + 2) % 4]


@pytest.mark.parametrize("player,start,target", [
    (0, (1, 2), (0, 2)), (1, (2, 7), (2, 8)),
    (2, (7, 3), (8, 3)), (3, (6, 1), (6, 0)),
])
def test_four_player_winner_and_undo(player, start, target):
    from game.pathfinding import shortest_path_length
    from game.rules import is_legal, legal_moves

    state = GameState(num_players=4)
    state.pawns[player] = start
    state.current_player = player
    move = Move("P", *target)
    assert is_legal(state, move)
    before = state.to_dict()
    state.apply(move)
    assert state.winner() == player
    assert shortest_path_length(state, player) == 0
    assert legal_moves(state) == []
    state.undo()
    assert state.to_dict() == before


def test_four_player_jumps_never_land_on_or_skip_two_pawns():
    from game.rules import legal_pawn_moves

    state = GameState(num_players=4)
    state.pawns = [(4, 4), (3, 4), (2, 4), (3, 3)]
    assert set(legal_pawn_moves(state, 0)) == {
        Move("P", 3, 5), Move("P", 5, 4), Move("P", 4, 3), Move("P", 4, 5),
    }
    # A blocked jump up and a blocked jump right have one diagonal exit in common.
    state.pawns = [(4, 4), (3, 4), (4, 5), (2, 4)]
    state.v_walls.add((4, 5))
    moves = legal_pawn_moves(state, 0)
    assert moves.count(Move("P", 3, 5)) == 1
    assert len(moves) == len(set(moves))
    state.v_walls.clear()
    assert Move("P", 4, 6) in legal_pawn_moves(state, 0)


@pytest.mark.parametrize("p,cell,existing,closing", [
    (0, (8, 0), ("H", 7, 0), ("V", 7, 1)),
    (1, (0, 0), ("V", 0, 0), ("H", 1, 0)),
    (2, (0, 8), ("H", 0, 7), ("V", 0, 6)),
    (3, (8, 8), ("V", 7, 7), ("H", 6, 7)),
])
def test_four_player_wall_cannot_trap_any_seat(p, cell, existing, closing):
    from game.rules import is_legal, wall_fits
    from game.pathfinding import has_path

    state = GameState(num_players=4)
    state.pawns[p] = cell
    assert is_legal(state, Move(*existing))
    state.apply(Move(*existing))
    assert all(has_path(state, q) for q in range(4))
    wall = Move(*closing)
    before = state.to_dict()
    assert wall_fits(state, wall)
    assert not is_legal(state, wall)
    assert state.to_dict() == before
    state.apply(wall)  # probe the forbidden position to verify which path it closes
    assert [q for q in range(4) if not has_path(state, q)] == [p]


def test_custom_game_save_copy_and_full_undo():
    from game.rules import is_legal

    state = GameState(11, 13, 4)
    snapshots = []
    for move in [Move("P", 9, 5), Move("V", 9, 9), Move("P", 1, 5),
                 Move("H", 0, 1), Move("H", 5, 6)]:
        assert is_legal(state, move)
        snapshots.append(state.to_dict())
        state.apply(move)
    assert state.walls_left == [12, 12, 13, 12]
    assert state.current_player == 1
    data = state.to_dict()
    for other in (state.copy(), GameState.from_dict(json.loads(json.dumps(data)))):
        assert other.to_dict() == data
        for before in reversed(snapshots):
            other.undo()
            assert other.to_dict() == before
    assert state.to_dict() == data
