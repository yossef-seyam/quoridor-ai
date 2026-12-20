"""Win-rate experiments (spec 3.5), sides alternating each game, results saved as CSV.

    python -m experiments.tournament --a hard --b greedy --games 50 --seed 472

Required matchups: easy-medium, easy-hard, medium-hard, hard-random, hard-greedy.

    python -m experiments.tournament --all --games 50 --workers 4    # all five, overnight
    python -m experiments.tournament --a hard_tt --b hard --games 20  # bonus: TT vs no TT
    python -m experiments.tournament --a hard --b greedy --games 4 --hard-time 0.5  # dry run

Levels: random, easy (= greedy, like the GUI), greedy, medium, hard, hard_tt.

Fairness and variety:
- Games come in pairs that start from the same short random opening (--opening-plies
  random pawn moves, no walls), once with A as player 0 (moves first) and once with B.
  Without it Greedy, Medium and Hard are deterministic and every game would be the same.
- Greedy breaks ties between equally short steps with a per-game seed; Random is seeded
  per game too. Everything follows from --seed, so a run can be repeated.
- A game longer than config.MAX_PLIES plies is a draw and is reported as one.

--workers N plays N games at the same time in separate processes. Hard is limited by
wall-clock time, so use at most one worker per CPU core (fewer if the PC is busy),
or its search depth drops a little.

Output (experiments/results/, each file is rewritten by a new run of the same matchup):
    tournament_<a>_vs_<b>.csv        one row per game (written as games finish)
    tournament_<a>_vs_<b>_moves.csv  nodes/depth/time of every Medium/Hard move
"""

from __future__ import annotations

import argparse
import csv
import time
from multiprocessing import Pool
from pathlib import Path

import config
from ai.agents import GreedyAgent, HardAgent, MediumAgent, RandomAgent
from ai.base_agent import Agent
from experiments.runner import play_game, random_opening

RESULTS = Path(__file__).with_name("results")
LEVELS = ("random", "easy", "greedy", "medium", "hard", "hard_tt")
REQUIRED = [("easy", "medium"), ("easy", "hard"), ("medium", "hard"),
            ("hard", "random"), ("hard", "greedy")]
TARGETS = {("hard", "random"): 0.90, ("hard", "greedy"): 0.70}   # spec strength targets
DEFAULT_OPENING_PLIES = 2

GAME_FIELDS = ["game", "a", "b", "a_player", "agent0", "agent1", "winner_player",
               "winner", "plies", "walls_used_0", "walls_used_1", "opening", "seconds"]
MOVE_FIELDS = ["game", "ply", "player", "agent", "move", "nodes", "depth", "time"]


def build_agent(level: str, seed: int, hard_time: float) -> Agent:
    if level == "random":
        return RandomAgent(seed=seed)
    if level in ("easy", "greedy"):
        return GreedyAgent(seed=seed)
    if level == "medium":
        return MediumAgent()
    if level in ("hard", "hard_tt"):
        return HardAgent(time_limit=hard_time, use_tt=level == "hard_tt")
    raise ValueError(f"Unknown level {level!r}; choose from {LEVELS}")


def play_one(job: tuple) -> tuple[dict, list[dict]]:
    """One game of the matchup. Module-level so worker processes can run it."""
    game, a, b, seed, opening_plies, hard_time, max_plies = job
    pair = game // 2
    opening = random_opening(opening_plies, seed * 1000 + pair)
    agent_a = build_agent(a, seed * 1000 + game * 2, hard_time)
    agent_b = build_agent(b, seed * 1000 + game * 2 + 1, hard_time)
    a_player = game % 2                   # even games: A moves first
    players = (agent_a, agent_b) if a_player == 0 else (agent_b, agent_a)
    levels = (a, b) if a_player == 0 else (b, a)

    start = time.perf_counter()
    record = play_game(players[0], players[1], max_plies=max_plies, opening=opening)
    seconds = time.perf_counter() - start

    winner = record["winner"]
    row = {
        "game": game, "a": a, "b": b, "a_player": a_player,
        "agent0": levels[0], "agent1": levels[1],
        "winner_player": "" if winner is None else winner,
        "winner": "draw" if winner is None else ("a" if winner == a_player else "b"),
        "plies": record["plies"],
        "walls_used_0": record["walls_used"][0], "walls_used_1": record["walls_used"][1],
        "opening": " ".join(record["opening"]),
        "seconds": round(seconds, 2),
    }
    moves = [{"game": game, **m} for m in record["moves"] if m["nodes"] > 0]
    return row, moves


def run_matchup(a: str, b: str, games: int, seed: int, workers: int,
                opening_plies: int, hard_time: float, max_plies: int) -> list[dict]:
    RESULTS.mkdir(parents=True, exist_ok=True)
    games_path = RESULTS / f"tournament_{a}_vs_{b}.csv"
    moves_path = RESULTS / f"tournament_{a}_vs_{b}_moves.csv"
    jobs = [(g, a, b, seed, opening_plies, hard_time, max_plies) for g in range(games)]
    rows: list[dict] = []
    print(f"\n=== {a} vs {b}: {games} games, {workers} worker(s), seed {seed} ===", flush=True)
    start = time.perf_counter()

    with games_path.open("w", newline="", encoding="utf-8") as gf, \
            moves_path.open("w", newline="", encoding="utf-8") as mf:
        game_writer = csv.DictWriter(gf, fieldnames=GAME_FIELDS)
        move_writer = csv.DictWriter(mf, fieldnames=MOVE_FIELDS)
        game_writer.writeheader()
        move_writer.writeheader()

        def record(result: tuple[dict, list[dict]]) -> None:
            row, moves = result
            rows.append(row)
            game_writer.writerow(row)
            move_writer.writerows(moves)
            gf.flush()
            mf.flush()
            winner = {"a": a, "b": b, "draw": "draw"}[row["winner"]]
            print(f"  game {row['game'] + 1:3d}/{games}: {row['agent0']} (P1) vs "
                  f"{row['agent1']} (P2) -> {winner:<7} {row['plies']:3d} plies "
                  f"{row['seconds']:7.1f} s", flush=True)

        if workers <= 1:
            for job in jobs:
                record(play_one(job))
        else:
            with Pool(workers) as pool:
                for result in pool.imap_unordered(play_one, jobs):
                    record(result)

    summarize(a, b, rows, time.perf_counter() - start)
    print(f"Saved {games_path} and {moves_path}")
    return rows


def summarize(a: str, b: str, rows: list[dict], seconds: float) -> None:
    n = len(rows)
    wins_a = sum(r["winner"] == "a" for r in rows)
    wins_b = sum(r["winner"] == "b" for r in rows)
    draws = n - wins_a - wins_b
    first = sum(r["winner_player"] == 0 for r in rows)
    print(f"--- {a} vs {b}: {a} won {wins_a}/{n} ({100 * wins_a / n:.0f}%), "
          f"{b} won {wins_b}/{n} ({100 * wins_b / n:.0f}%), draws {draws}; "
          f"player 1 (first mover) won {first}/{n}; {seconds / 60:.1f} min")
    key = (a, "greedy" if b == "easy" else b)     # easy is the greedy agent
    if key in TARGETS:
        target = TARGETS[key]
        ok = wins_a / n >= target
        print(f"    strength target {a} >= {target:.0%} vs {b}: {'PASS' if ok else 'FAIL'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI vs AI win rates")
    parser.add_argument("--a", choices=LEVELS)
    parser.add_argument("--b", choices=LEVELS)
    parser.add_argument("--all", action="store_true",
                        help="run the five required matchups one after another")
    parser.add_argument("--games", type=int, default=50)
    parser.add_argument("--seed", type=int, default=config.DEFAULT_SEED)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--opening-plies", type=int, default=DEFAULT_OPENING_PLIES)
    parser.add_argument("--hard-time", type=float, default=config.HARD_TIME_LIMIT,
                        help="seconds per Hard move (lower only for quick dry runs)")
    parser.add_argument("--max-plies", type=int, default=config.MAX_PLIES)
    args = parser.parse_args()

    if args.all:
        matchups = REQUIRED
    elif args.a and args.b:
        matchups = [(args.a, args.b)]
    else:
        parser.error("give --a and --b, or --all")
    for a, b in matchups:
        run_matchup(a, b, args.games, args.seed, args.workers, args.opening_plies,
                    args.hard_time, args.max_plies)


if __name__ == "__main__":
    main()
