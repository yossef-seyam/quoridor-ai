"""Ordinary pawn moves, terminal states and public move generation."""

import pytest

from game.actions import Move
from game.rules import is_legal, legal_moves, legal_pawn_moves, legal_wall_moves


@pytest.mark.parametrize("player,row,step", [(0, 8, 7), (1, 0, 1)])
def test_opening_pawns(new_state, player, row, step):
    assert set(legal_pawn_moves(new_state, player)) == {
        Move("P", row, 3),
        Move("P", row, 5),
        Move("P", step, 4),
    }


def test_initial_legal_moves_pawns_first(new_state):
    before = new_state.to_dict()
    moves = legal_moves(new_state)
    assert moves[:3] == legal_pawn_moves(new_state, 0)
    assert len(moves) == len(set(moves)) == 131
    assert sum(m.kind == "H" for m in moves) == 64
    assert sum(m.kind == "V" for m in moves) == 64
    assert all(is_legal(new_state, m) for m in moves)
    assert new_state.to_dict() == before


def test_corner_and_wall(new_state):
    new_state.pawns[0] = (8, 0)
    new_state.h_walls.add((7, 0))
    assert legal_pawn_moves(new_state, 0) == [Move("P", 8, 1)]
    assert not is_legal(new_state, Move("P", 7, 0))


def test_four_ways_from_center(new_state):
    new_state.pawns[0] = (4, 4)
    assert set(legal_pawn_moves(new_state, 0)) == {
        Move("P", 4, 3),
        Move("P", 4, 5),
        Move("P", 3, 4),
        Move("P", 5, 4),
    }


@pytest.mark.parametrize(
    "move",
    [
        Move("P", 9, 4),
        Move("P", 7, 5),
        Move("P", 6, 4),
        Move("P", 8, 4),
        Move("P", 1, 4),
        Move("X", 2, 3),
        Move("P", 7.0, 4),
    ],
)
def test_illegal_inputs(new_state, move):
    assert not is_legal(new_state, move)


@pytest.mark.parametrize("p, start, goal", [(0, 1, 0), (1, 7, 8)])
def test_winning_move_stops_play_until_undo(new_state, p, start, goal):
    new_state.pawns[p] = (start, 2)
    new_state.current_player = p
    before = new_state.to_dict()
    move = Move("P", goal, 2)
    assert is_legal(new_state, move)
    new_state.apply(move)
    assert new_state.winner() == p
    assert new_state.is_terminal()
    assert legal_moves(new_state) == []
    assert legal_pawn_moves(new_state, 1 - p) == []
    assert legal_wall_moves(new_state, 1 - p) == []
    assert not is_legal(new_state, Move("H", 3, 3))
    assert not is_legal(new_state, Move("P", 1 if p == 0 else 7, 4))
    new_state.undo()
    assert new_state.to_dict() == before


def test_replay_game_with_jump_and_win(new_state):
    before = new_state.to_dict()
    moves = ["e2", "e8", "e3", "e7", "e4", "e6", "e5", "e4", "e6", "e3", "e7", "e2", "e8", "e1"]
    for text in moves:
        move = Move.from_notation(text)
        assert is_legal(new_state, move)
        new_state.apply(move)
    assert new_state.winner() == 1
    for _ in moves:
        new_state.undo()
    assert new_state.to_dict() == before
