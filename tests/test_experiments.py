"""Headless runner, fixed positions and the experiment scripts, on tiny fast settings.

Scripts write into a temporary folder here (monkeypatched RESULTS), never into
experiments/results/.
"""

import csv

import pytest

from ai.agents import GreedyAgent, RandomAgent
from ai.base_agent import Agent
from experiments import (depth_test, plot_results, positions, pruning_test, runner,
                         tournament, weight_sensitivity)
from experiments.runner import IllegalMoveError, play_game, random_opening
from game.actions import Move
from game.pathfinding import shortest_path_length
from game.rules import is_legal
from game.state import GameState


class Stubborn(Agent):
    """Walks sideways back and forth forever, so the game can only end as a draw."""
    name = "stubborn"

    def choose_move(self, state):
        r, c = state.pawns[state.current_player]
        self.last_stats = {"nodes": 0, "depth": 0, "time": 0.0}
        return Move("P", r, c + 1 if c < 8 else c - 1)


class Cheater(Agent):
    name = "cheater"

    def choose_move(self, state):
        return Move("P", 4, 4)          # teleport: never legal from the start


@pytest.fixture
def results(tmp_path, monkeypatch):
    for module in (tournament, pruning_test, depth_test, plot_results, weight_sensitivity):
        monkeypatch.setattr(module, "RESULTS", tmp_path)
    return tmp_path


# --- runner ------------------------------------------------------------------------
def test_greedy_beats_random_and_record_is_complete():
    record = play_game(GreedyAgent(), RandomAgent(seed=2))
    assert record["winner"] == 0
    assert record["agent0"] == "greedy" and record["agent1"] == "random"
    assert record["plies"] == len(record["moves"])
    assert {"ply", "player", "agent", "move", "nodes", "depth", "time"} <= set(record["moves"][0])
    assert [m["player"] for m in record["moves"][:4]] == [0, 1, 0, 1]


def test_game_over_max_plies_is_a_draw():
    record = play_game(Stubborn(), Stubborn(), max_plies=30)
    assert record["winner"] is None
    assert record["plies"] == 30


def test_illegal_move_stops_the_game():
    with pytest.raises(IllegalMoveError):
        play_game(Cheater(), GreedyAgent())


def test_random_opening_is_reproducible_legal_and_counted():
    assert random_opening(4, 9) == random_opening(4, 9)
    assert len({tuple(random_opening(4, s)) for s in range(10)}) > 1
    state = GameState()
    for move in random_opening(4, 9):
        assert move.kind == "P" and is_legal(state, move)
        state.apply(move)
    record = play_game(GreedyAgent(), GreedyAgent(), opening=random_opening(4, 9))
    assert len(record["opening"]) == 4
    assert record["moves"][0]["ply"] == 5
    assert record["plies"] == 4 + len(record["moves"])


# --- positions ------------------------------------------------------------------------
def test_fixed_positions_file_has_enough_valid_positions():
    states = positions.load_positions()
    assert len(states) >= 20
    for state in states:
        assert not state.is_terminal()
        assert all(shortest_path_length(state, p) >= 2 for p in (0, 1))
        assert sum(state.walls_left) + len(state.h_walls) + len(state.v_walls) == 20


def test_positions_are_reproducible(tmp_path):
    a = [s.to_dict() for s in positions.generate_positions(5, seed=11)]
    b = [s.to_dict() for s in positions.generate_positions(5, seed=11)]
    assert a == b
    path = tmp_path / "p.json"
    positions.save_positions(positions.generate_positions(5, seed=11), path)
    assert [s.to_dict() for s in positions.load_positions(path)] == a


def test_board_text_shows_pawns_and_walls():
    state = GameState()
    state.h_walls = {(7, 4)}
    text = positions.board_text(state)
    assert "0" in text and "1" in text and "-" in text
    assert "to move: player 0" in text


# --- scripts (tiny settings) ------------------------------------------------------------
def test_tournament_alternates_sides_and_writes_csv(results):
    rows = tournament.run_matchup("easy", "random", games=4, seed=1, workers=1,
                                  opening_plies=2, hard_time=0.2, max_plies=200)
    assert [r["a_player"] for r in sorted(rows, key=lambda r: r["game"])] == [0, 1, 0, 1]
    assert all(r["winner"] == "a" for r in rows)              # greedy beats random
    with (results / "tournament_easy_vs_random.csv").open() as f:
        saved = list(csv.DictReader(f))
    assert len(saved) == 4 and saved[0]["opening"] == saved[1]["opening"]
    assert (results / "tournament_easy_vs_random_moves.csv").exists()


def test_tournament_is_reproducible():
    job = (3, "easy", "random", 5, 2, 0.2, 200)
    first, first_moves = tournament.play_one(job)
    second, second_moves = tournament.play_one(job)

    # The seed controls game choices, but elapsed time varies between runs.
    first_seconds = first.pop("seconds")
    second_seconds = second.pop("seconds")
    assert first_seconds >= 0 and second_seconds >= 0
    assert first == second
    assert first_moves == second_moves


def test_tournament_records_search_moves(results):
    rows = tournament.run_matchup("hard", "greedy", games=2, seed=1, workers=1,
                                  opening_plies=2, hard_time=0.1, max_plies=200)
    assert len(rows) == 2
    with (results / "tournament_hard_vs_greedy_moves.csv").open() as f:
        moves = list(csv.DictReader(f))
    assert moves and all(m["agent"] == "hard" for m in moves)
    assert all(float(m["time"]) < 0.5 for m in moves)


def test_build_agent_levels():
    assert tournament.build_agent("easy", 1, 2.0).name == "greedy"
    assert tournament.build_agent("hard_tt", 1, 2.0).use_tt
    with pytest.raises(ValueError):
        tournament.build_agent("expert", 1, 2.0)


def test_pruning_variants_agree_on_score(results):
    rows = pruning_test.run(depth=2, out=results / "pruning.csv")
    assert all(r["same_score"] for r in rows)
    by = {}
    for r in rows:
        by.setdefault(r["variant"], 0)
        by[r["variant"]] += r["nodes"]
    assert by["alphabeta"] <= by["minimax"]
    assert by["alphabeta_ord"] <= by["minimax"]


def test_weight_sets_choose_different_moves_somewhere(results):
    rows = weight_sensitivity.compare_moves(depth=2)
    assert any(r["differs_from_default"] for r in rows)
    assert (results / "weight_example.txt").exists()


def test_plot_results_makes_charts_and_summary(results):
    tournament.run_matchup("easy", "random", games=2, seed=1, workers=1,
                           opening_plies=2, hard_time=0.2, max_plies=200)
    pruning_test.run(depth=1, out=results / "pruning.csv")
    plot_results.main()
    assert (results / "winrates.png").stat().st_size > 0
    assert (results / "pruning.png").stat().st_size > 0
    summary = (results / "summary.md").read_text(encoding="utf-8")
    assert "easy vs random" in summary and "minimax" in summary


def test_plot_results_with_no_results(results):
    plot_results.main()
    assert (results / "summary.md").exists()
