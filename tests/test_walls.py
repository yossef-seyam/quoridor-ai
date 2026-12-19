"""Geometry, stock, both paths and restoration of tentative changes."""

import pytest

from game import rules
from game.actions import Move
from game.rules import is_legal, legal_moves, legal_wall_moves, wall_fits


@pytest.mark.parametrize("kind", ["H", "V"])
@pytest.mark.parametrize("r,c", [(-1, 3), (0, 8), (8, 0), (3, -1)])
def test_outside_anchor(new_state, kind, r, c):
    move = Move(kind, r, c)
    assert not wall_fits(new_state, move)
    assert not is_legal(new_state, move)


@pytest.mark.parametrize("kind,dr,dc", [("H", 0, 1), ("V", 1, 0)])
def test_overlap_crossing_and_touching(new_state, kind, dr, dc):
    new_state.apply(Move(kind, 3, 3))
    opposite = "V" if kind == "H" else "H"
    assert not wall_fits(new_state, Move(opposite, 3, 3))
    for offset in (0, 1, -1, 2, -2):
        move = Move(kind, 3 + offset * dr, 3 + offset * dc)
        assert wall_fits(new_state, move) == (abs(offset) == 2)
        assert is_legal(new_state, move) == (abs(offset) == 2)


def test_non_wall_does_not_fit(new_state):
    assert not wall_fits(new_state, Move("P", 3, 4))
    assert not wall_fits(new_state, Move("?", 3, 4))


def test_geometry_is_independent_of_wall_count(new_state):
    new_state.walls_left[0] = 0
    candidate = Move("V", 7, 7)
    assert wall_fits(new_state, candidate)
    assert not is_legal(new_state, candidate)
    assert legal_wall_moves(new_state, 0) == []
    assert len(legal_wall_moves(new_state, 1)) == 128
    assert all(not m.is_wall for m in legal_moves(new_state))


@pytest.mark.parametrize("p,row,anchor", [(0, 8, 7), (1, 0, 0)])
@pytest.mark.parametrize("turn", [0, 1])
def test_never_trap_either_pawn(new_state, p, row, anchor, turn):
    # Horizontal wall leaves one way out of a two-cell pocket along the edge.
    new_state.pawns[p] = (row, 0)
    new_state.apply(Move("H", anchor, 0))
    new_state.current_player = turn
    last_gap = Move("V", anchor, 1)
    before = new_state.to_dict()
    assert wall_fits(new_state, last_gap)
    assert not is_legal(new_state, last_gap)
    assert last_gap not in legal_wall_moves(new_state, turn)
    assert new_state.to_dict() == before


def test_path_ignores_pawn_in_only_exit(new_state):
    new_state.pawns = [(8, 0), (7, 0)]
    assert is_legal(new_state, Move("V", 7, 0))


def test_probe_restores_board_on_exception(new_state, monkeypatch):
    def interrupted(state, player):
        raise TimeoutError

    new_state.apply(Move("P", 7, 4))
    before = new_state.to_dict()
    monkeypatch.setattr(rules, "_reaches_goal", interrupted)
    with pytest.raises(TimeoutError):
        is_legal(new_state, Move("V", 7, 0))
    assert new_state.to_dict() == before


def test_no_bfs_when_geometry_fails(new_state, monkeypatch):
    def unexpected(*args):
        pytest.fail("A rejected wall should not trigger BFS")

    new_state.apply(Move("V", 4, 4))
    monkeypatch.setattr(rules, "_reaches_goal", unexpected)
    assert not is_legal(new_state, Move("H", 4, 4))
