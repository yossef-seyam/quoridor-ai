"""Hard agent returns a legal move in < 2.0 s on crowded and empty boards (mark slow).

Tested through ai.search.iterative_deepening, the time control the Hard agent wraps.
"""

import time

import pytest

import config
from ai.search import iterative_deepening
from game.rules import is_legal
from game.state import GameState

W = config.WEIGHTS


def crowded():
    """Many walls, both pawns in the middle, both sides still holding walls."""
    state = GameState()
    state.pawns = [(4, 3), (3, 5)]
    state.h_walls = {(0, 0), (1, 6), (2, 2), (3, 4), (5, 0), (5, 5), (6, 3), (7, 6)}
    state.v_walls = {(0, 3), (2, 0), (3, 6), (4, 1), (6, 7), (7, 1)}
    state.walls_left = [3, 3]
    return state


def run_timed(state, limit):
    before = state.to_dict()
    start = time.perf_counter()
    result = iterative_deepening(state, limit, weights=W)
    elapsed = time.perf_counter() - start
    assert state.to_dict() == before
    assert result.move is not None and is_legal(state, result.move)
    return result, elapsed


@pytest.mark.slow
@pytest.mark.parametrize("make", [GameState, crowded], ids=["empty", "crowded"])
def test_hard_time_limit_respected(make):
    result, elapsed = run_timed(make(), config.HARD_TIME_LIMIT)
    assert elapsed < config.HARD_TIME_LIMIT
    assert result.depth >= 2
    assert result.nodes > 0


@pytest.mark.slow
def test_tt_option_also_respects_limit():
    state = crowded()
    start = time.perf_counter()
    result = iterative_deepening(state, config.HARD_TIME_LIMIT, weights=W, use_tt=True)
    assert time.perf_counter() - start < config.HARD_TIME_LIMIT
    assert is_legal(state, result.move)


def test_move_generation_checks_the_clock_before_every_wall_probe():
    """candidate_moves must call `check` before each BFS-backed wall test, so a search
    cannot overrun its deadline while generating moves."""
    from ai.move_ordering import candidate_moves
    from ai.search import SearchTimeout

    calls = []

    def check():
        calls.append(1)
        if len(calls) == 3:
            raise SearchTimeout

    state = crowded()
    before = state.to_dict()
    with pytest.raises(SearchTimeout):
        candidate_moves(state, check=check)
    assert len(calls) == 3
    assert state.to_dict() == before


def test_search_past_deadline_stops_immediately():
    from ai.search import SearchTimeout, search

    with pytest.raises(SearchTimeout):
        search(crowded(), 3, weights=W, deadline=time.perf_counter() - 1)


@pytest.mark.slow
@pytest.mark.parametrize("limit", [0.3, 0.6])
def test_short_limits_never_overrun(limit):
    """Repeat short searches: the clock is checked inside move generation too, so even
    small budgets finish inside the limit every time."""
    for make in (GameState, crowded):
        for _ in range(5):
            _, elapsed = run_timed(make(), limit)
            assert elapsed < limit


def test_tiny_budget_still_returns_a_legal_move():
    result, elapsed = run_timed(crowded(), 0.01)
    assert elapsed < 0.5
    assert result.timed_out


def test_stops_early_on_forced_win():
    state = GameState()
    state.pawns = [(1, 4), (6, 0)]
    result, elapsed = run_timed(state, config.HARD_TIME_LIMIT)
    assert result.move.row == 0
    assert not result.timed_out
    assert elapsed < 1.0


def test_max_depth_caps_search():
    state = GameState()
    result = iterative_deepening(state, 10.0, weights=W, max_depth=2)
    assert result.depth == 2
    assert not result.timed_out
