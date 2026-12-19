"""Straight jumps take precedence, and diagonal landings use the opponent's exits."""

import pytest

from game.actions import Move
from game.rules import is_legal, legal_pawn_moves


def destinations(state):
    return {(m.row, m.col) for m in legal_pawn_moves(state, 0)}


@pytest.mark.parametrize("dr,dc", [(1, 0), (-1, 0), (0, -1), (0, 1)])
def test_straight_jump_only_when_clear(new_state, dr, dc):
    opponent = (4 + dr, 4 + dc)
    new_state.pawns = [(4, 4), opponent]
    moves = destinations(new_state)
    assert (4 + 2 * dr, 4 + 2 * dc) in moves
    assert opponent not in moves
    assert (4 + dr + dc, 4 + dc - dr) not in moves
    assert (4 + dr - dc, 4 + dc + dr) not in moves
    assert not is_legal(new_state, Move("P", *opponent))


def test_wall_between_players_prevents_any_jump(new_state):
    new_state.pawns = [(4, 4), (5, 4)]
    new_state.h_walls.add((4, 4))
    assert destinations(new_state) == {(3, 4), (4, 3), (4, 5)}


def test_wall_behind_opponent_and_blocked_side(new_state):
    new_state.pawns = [(4, 4), (5, 4)]
    new_state.h_walls.add((5, 4))
    assert destinations(new_state) == {(3, 4), (4, 3), (4, 5), (5, 3), (5, 5)}
    new_state.v_walls.add((5, 3))
    assert (5, 3) not in destinations(new_state)
    assert (5, 5) in destinations(new_state)


def test_sideways_jump_blocked(new_state):
    new_state.pawns = [(3, 3), (3, 4)]
    new_state.v_walls.add((3, 4))
    assert destinations(new_state) == {(2, 3), (4, 3), (3, 2), (2, 4), (4, 4)}


def test_edge_allows_two_diagonals(new_state):
    new_state.pawns = [(1, 4), (0, 4)]
    assert destinations(new_state) == {(2, 4), (1, 3), (1, 5), (0, 3), (0, 5)}
    assert is_legal(new_state, Move("P", 0, 3))


def test_corner_has_only_one_diagonal(new_state):
    new_state.pawns = [(1, 0), (0, 0)]
    assert destinations(new_state) == {(2, 0), (1, 1), (0, 1)}
