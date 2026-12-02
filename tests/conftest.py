"""Shared fixtures. Add helpers that build positions quickly, e.g. a state with given pawns and walls."""

import pytest

from game.state import GameState


@pytest.fixture
def new_state() -> GameState:
    return GameState()
