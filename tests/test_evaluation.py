"""Symmetric position scores 0, closer-to-goal scores higher, weight change flips a decision (fixed position)."""

import pytest

from ai.evaluation import evaluate, features
from config import WEIGHTS
from game.actions import Move
from game.rules import legal_moves


def test_feature_names_match_config(new_state):
    assert set(features(new_state, 0)) == set(WEIGHTS)


def test_start_position_is_balanced(new_state):
    assert features(new_state, 0) == {"path_diff": 0.0, "walls_diff": 0.0, "mobility": 0.0}
    assert evaluate(new_state, 0, WEIGHTS) == 0
    assert evaluate(new_state, 1, WEIGHTS) == 0


def test_mirrored_position_is_balanced(new_state):
    new_state.pawns = [(6, 2), (2, 2)]
    new_state.h_walls |= {(5, 1), (2, 1)}
    new_state.walls_left = [9, 9]
    assert evaluate(new_state, 0, WEIGHTS) == 0


def test_scores_are_zero_sum(new_state):
    new_state.apply(Move("P", 7, 4))
    new_state.apply(Move("H", 6, 3))
    new_state.apply(Move("V", 3, 0))
    assert evaluate(new_state, 0, WEIGHTS) == -evaluate(new_state, 1, WEIGHTS)
    assert evaluate(new_state, 0, WEIGHTS) != 0


def test_closer_to_goal_scores_higher(new_state):
    start = evaluate(new_state, 0, WEIGHTS)
    new_state.apply(Move("P", 7, 4))
    assert features(new_state, 0)["path_diff"] == 1
    assert evaluate(new_state, 0, WEIGHTS) > start
    assert evaluate(new_state, 1, WEIGHTS) < -start


def test_walls_in_hand_count(new_state):
    new_state.walls_left = [10, 7]
    assert features(new_state, 0)["walls_diff"] == 3
    assert features(new_state, 1)["walls_diff"] == -3


def test_boxed_in_pawn_has_lower_mobility(new_state):
    new_state.pawns[0] = (8, 0)  # corner: 2 moves, opponent in the middle of row 0: 3
    assert features(new_state, 0)["mobility"] == -1


def test_sealed_goal_is_finite_and_worst(new_state):
    new_state.pawns[1] = (0, 0)
    new_state.h_walls.add((0, 0))
    new_state.v_walls.add((0, 0))
    assert features(new_state, 0)["path_diff"] == 81 - 8


def test_missing_weight_counts_as_zero_and_unknown_weight_raises(new_state):
    new_state.apply(Move("P", 7, 4))
    assert evaluate(new_state, 0, {"path_diff": 2.0}) == 2.0
    with pytest.raises(KeyError):
        evaluate(new_state, 0, {"path_dif": 1.0})


def _greedy_choice(state, weights):
    """Best moves after one ply, scored from the mover's point of view."""
    player = state.current_player
    scored = []
    for move in legal_moves(state):
        state.apply(move)
        scored.append((evaluate(state, player, weights), move))
        state.undo()
    best = max(score for score, _ in scored)
    return [move for score, move in scored if score == best]


def test_weight_change_flips_decision(new_state):
    # Player 1 is two steps from goal inside a half-built cup. One more wall closes it.
    new_state.pawns = [(4, 4), (6, 4)]
    new_state.h_walls.add((6, 2))
    new_state.v_walls.add((6, 5))
    before = new_state.to_dict()

    race_only = _greedy_choice(new_state, {"path_diff": 1.0})
    thrifty = _greedy_choice(new_state, {"path_diff": 1.0, "walls_diff": 3.0})

    assert race_only == [Move("H", 6, 4)]
    assert thrifty == [Move("P", 3, 4)]
    assert new_state.to_dict() == before
