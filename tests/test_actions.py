"""Move identity, board coordinates and log notation."""

import pytest

from game.actions import Move


def test_move_is_immutable_and_hashable():
    move = Move("P", 7, 4)
    assert not move.is_wall
    assert Move("H", 0, 0).is_wall and Move("V", 1, 2).is_wall
    assert len({move, Move("P", 7, 4), Move("V", 7, 4)}) == 2
    with pytest.raises(AttributeError):
        move.row = 2


@pytest.mark.parametrize(
    "move, text",
    [
        (Move("P", 7, 4), "e2"),
        (Move("P", 0, 8), "i9"),
        (Move("P", 8, 0), "a1"),
        (Move("H", 7, 0), "a1h"),
        (Move("H", 5, 4), "e3h"),
        (Move("V", 0, 7), "h8v"),
    ],
)
def test_notation(move, text):
    assert move.to_notation() == text
    assert Move.from_notation(text) == move
    assert Move.from_notation(f" {text.upper()} ") == move


def test_every_cell_and_wall_round_trips():
    for kind, limit in (("P", 9), ("V", 8), ("H", 8)):
        for r in range(limit):
            for c in range(limit):
                move = Move(kind, r, c)
                assert Move.from_notation(move.to_notation()) == move


@pytest.mark.parametrize(
    "text", ["", "e", "a0", "j1", "a9h", "i3v", "x2", "e4x", "a10", "e2hh"]
)
def test_invalid_notation(text):
    with pytest.raises(ValueError):
        Move.from_notation(text)


@pytest.mark.parametrize("move", [Move("X", 2, 3), Move("V", 8, 1), Move("P", -1, 3)])
def test_cannot_encode_invalid_moves(move):
    with pytest.raises(ValueError):
        move.to_notation()


def test_non_text_notation():
    with pytest.raises(TypeError):
        Move.from_notation(None)


@pytest.mark.parametrize("size", [7, 9, 11])
def test_custom_notation_round_trip(size):
    for kind in ("P", "H", "V"):
        limit = size if kind == "P" else size - 1
        for r in range(limit):
            for c in range(limit):
                move = Move(kind, r, c)
                assert Move.from_notation(move.to_notation(size), size) == move
    assert Move("P", size - 2, 0).to_notation(size) == "a2"
    with pytest.raises(ValueError):
        Move.from_notation(f"a{size + 1}", size)
    with pytest.raises(ValueError):
        Move.from_notation(f"a{size}h", size)
