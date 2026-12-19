"""Finds a winning move in 1, blocks an opponent win in 1, alpha-beta returns same move/score as minimax at same depth with fewer nodes, state unchanged after search."""

import time

import pytest

import config
from ai.move_ordering import candidate_moves, order_moves
from ai.search import SearchTimeout, fallback_move, search
from game.actions import Move
from game.pathfinding import shortest_path_length
from game.rules import is_legal, legal_moves, legal_pawn_moves
from game.state import GameState

W = config.WEIGHTS


def make_state(pawns, h=(), v=(), walls_left=(10, 10), player=0):
    state = GameState()
    state.pawns = list(pawns)
    state.h_walls = set(h)
    state.v_walls = set(v)
    state.walls_left = list(walls_left)
    state.current_player = player
    return state


def midgame():
    """A few walls on the board, both pawns advanced, both sides with walls left."""
    return make_state(
        pawns=[(5, 3), (3, 5)],
        h={(4, 2), (2, 5), (5, 6)},
        v={(3, 3), (6, 1)},
        walls_left=(8, 7),
    )


# Positions shared by the minimax vs alpha-beta comparison.
POSITIONS = {
    "opening": GameState,
    "midgame": midgame,
    "player1_to_move": lambda: make_state([(6, 4), (2, 4)], h={(6, 3)}, walls_left=(9, 10),
                                          player=1),
    "no_walls_left": lambda: make_state([(4, 1), (4, 7)], h={(3, 0), (5, 6)},
                                        walls_left=(0, 0)),
}


# --- move generation -----------------------------------------------------------

def test_candidates_are_legal_and_filtered(new_state):
    cands = candidate_moves(new_state)
    full = legal_moves(new_state)
    assert set(cands) <= set(full)
    assert len(set(cands)) == len(cands)
    assert 0 < len(cands) < len(full) / 2


@pytest.mark.parametrize("name", POSITIONS)
def test_candidates_include_every_pawn_move(name):
    state = POSITIONS[name]()
    p = state.current_player
    cands = candidate_moves(state)
    assert set(legal_pawn_moves(state, p)) <= set(cands)
    assert all(is_legal(state, m) for m in cands)


def test_no_wall_candidates_without_walls_left():
    state = POSITIONS["no_walls_left"]()
    assert all(not m.is_wall for m in candidate_moves(state))


def test_candidates_include_walls_cutting_opponent_path(new_state):
    # Opponent (player 1) walks straight down column 4, so a wall under (0, 4) cuts it.
    cands = candidate_moves(new_state)
    assert Move("H", 0, 4) in cands or Move("H", 0, 3) in cands


def test_order_puts_best_first_and_keeps_all_moves():
    state = midgame()
    moves = candidate_moves(state)
    last = moves[-1]
    ordered = order_moves(state, moves, best_first=last)
    assert ordered[0] == last
    assert sorted(ordered) == sorted(moves)


def test_order_prefers_forward_step_then_path_cutting_walls(new_state):
    ordered = order_moves(new_state, candidate_moves(new_state))
    assert ordered[0] == Move("P", 7, 4)
    # Next come walls that lengthen player 1's path.
    assert ordered[1].is_wall
    new_state.apply(ordered[1])
    assert shortest_path_length(new_state, 1) > 8


def test_ordering_does_not_change_state():
    state = midgame()
    before = state.to_dict()
    order_moves(state, candidate_moves(state))
    assert state.to_dict() == before


# --- search ---------------------------------------------------------------------

@pytest.mark.parametrize("depth", [1, 2, 3])
@pytest.mark.parametrize("alpha_beta", [False, True])
def test_finds_win_in_one(depth, alpha_beta):
    state = make_state([(1, 4), (6, 0)])
    result = search(state, depth, weights=W, alpha_beta=alpha_beta)
    assert result.move.kind == "P" and result.move.row == 0
    # Winning now is worth WIN_SCORE - 1; a slower win would score less.
    assert result.score == config.WIN_SCORE - 1


def test_finds_win_in_one_for_player_one():
    state = make_state([(4, 0), (7, 6)], player=1)
    result = search(state, 2, weights=W)
    assert result.move == Move("P", 8, 6)


def test_blocks_opponent_win_in_one():
    # Player 1 is one step from row 8; player 0 is far from its goal and must wall.
    state = make_state([(5, 0), (7, 4)])
    result = search(state, 2, weights=W)
    assert result.move.is_wall
    state.apply(result.move)
    assert all(m.row != 8 for m in legal_pawn_moves(state, 1))


def test_terminal_position_scores_as_loss_for_side_to_move():
    state = make_state([(0, 4), (3, 4)], player=1)   # player 0 already won
    result = search(state, 2, weights=W)
    assert result.move is None
    assert result.score == -config.WIN_SCORE


def test_depth_one_counts_root_plus_children(new_state):
    result = search(new_state, 1, weights=W, alpha_beta=False)
    assert result.nodes == 1 + len(candidate_moves(new_state))
    assert result.depth == 1


@pytest.mark.parametrize("name", POSITIONS)
def test_alpha_beta_matches_minimax_with_fewer_nodes(name):
    plain = search(POSITIONS[name](), 2, weights=W, alpha_beta=False, ordering=False)
    pruned = search(POSITIONS[name](), 2, weights=W, alpha_beta=True, ordering=False)
    ordered = search(POSITIONS[name](), 2, weights=W, alpha_beta=True, ordering=True)
    assert pruned.score == plain.score
    assert pruned.move == plain.move
    assert ordered.score == plain.score
    assert pruned.nodes < plain.nodes
    assert ordered.nodes <= plain.nodes


def test_alpha_beta_matches_minimax_at_depth_three():
    plain = search(midgame(), 3, weights=W, alpha_beta=False, ordering=False)
    pruned = search(midgame(), 3, weights=W, alpha_beta=True, ordering=False)
    assert (pruned.move, pruned.score) == (plain.move, plain.score)
    assert pruned.nodes < plain.nodes / 5


@pytest.mark.parametrize("name", POSITIONS)
def test_transposition_table_keeps_the_result(name):
    base = search(POSITIONS[name](), 2, weights=W)
    with_tt = search(POSITIONS[name](), 2, weights=W, use_tt=True)
    assert (with_tt.move, with_tt.score) == (base.move, base.score)


@pytest.mark.parametrize("name", POSITIONS)
@pytest.mark.parametrize("alpha_beta", [False, True])
def test_state_unchanged_and_move_legal(name, alpha_beta):
    state = POSITIONS[name]()
    before = state.to_dict()
    result = search(state, 2, weights=W, alpha_beta=alpha_beta)
    assert state.to_dict() == before
    assert is_legal(state, result.move)


def test_timeout_raises_and_restores_state():
    state = midgame()
    before = state.to_dict()
    with pytest.raises(SearchTimeout):
        search(state, 6, weights=W, deadline=time.perf_counter() + 0.05)
    assert state.to_dict() == before


def test_depth_must_be_positive(new_state):
    with pytest.raises(ValueError):
        search(new_state, 0, weights=W)


def test_fallback_jumps_when_opponent_blocks_the_path():
    # Opponent stands right in front; the greedy step must be the jump, not that cell.
    state = make_state([(5, 4), (4, 4)])
    assert fallback_move(state) == Move("P", 3, 4)
    assert is_legal(state, fallback_move(state))
