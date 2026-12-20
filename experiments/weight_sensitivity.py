"""Spec 3.4: find and record at least one position where two weight sets choose different moves.

    python -m experiments.weight_sensitivity                  # move comparison only (~1 min)
    python -m experiments.weight_sensitivity --games 10       # + games vs the default weights

Part 1 (always): every fixed position (experiments.positions) is searched with alpha-beta
to config.MEDIUM_DEPTH plies once per weight set in WEIGHT_SETS. A position where a set
picks a different move than "default" shows that the weights change the AI's play.
    results/weight_sensitivity.csv     position, weight set, chosen move, score
    results/weight_example.txt         the first position where the moves differ: board
                                       drawing, raw feature values, each set's move
Part 2 (--games N): a Hard agent with each other weight set plays N games against a Hard
agent with the default weights (sides alternating, same openings as the tournament).
This is the tuning procedure of DESIGN.md 5.5; it takes N x ~1 min per weight set.
    results/weight_games.csv           one row per weight set: wins, losses, draws
"""

from __future__ import annotations

import argparse
import csv
from multiprocessing import Pool
from pathlib import Path

import config
from ai.agents import HardAgent
from ai.evaluation import features
from ai.search import search
from experiments.positions import board_text, load_positions
from experiments.runner import play_game, random_opening
from experiments.tournament import DEFAULT_OPENING_PLIES

RESULTS = Path(__file__).with_name("results")

WEIGHT_SETS = {
    "default": dict(config.WEIGHTS),
    "path_only": {"path_diff": 10.0},                               # pure race
    "wall_saver": {"path_diff": 10.0, "walls_diff": 6.0, "mobility": 0.5},
    "mobility_heavy": {"path_diff": 10.0, "walls_diff": 1.0, "mobility": 4.0},
}


def compare_moves(depth: int) -> list[dict]:
    rows = []
    example_written = False
    for i, state in enumerate(load_positions()):
        chosen = {}
        for name, weights in WEIGHT_SETS.items():
            result = search(state, depth, weights=weights)
            chosen[name] = result.move
            rows.append({"position": i, "weights": name, "move": result.move.to_notation(),
                         "score": round(result.score, 3),
                         "differs_from_default": result.move != chosen["default"]})
        different = [n for n in WEIGHT_SETS if chosen[n] != chosen["default"]]
        print(f"position {i:2d}: " + "  ".join(f"{n}={m.to_notation()}" for n, m in chosen.items())
              + (f"   <- differs: {', '.join(different)}" if different else ""), flush=True)
        if different and not example_written:
            write_example(i, state, chosen, depth)
            example_written = True
    with (RESULTS / "weight_sensitivity.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    n_diff = len({r["position"] for r in rows if r["differs_from_default"]})
    print(f"\n{n_diff} of {len({r['position'] for r in rows})} positions: "
          "at least one weight set picks a different move than the default.")
    if not example_written:
        print("No differing position found: try another --depth or more positions.")
    return rows


def write_example(index: int, state, chosen: dict, depth: int) -> None:
    me = state.current_player
    lines = [f"Position {index} (experiments/positions.json), alpha-beta depth {depth}", "",
             board_text(state), "",
             f"Raw features for the side to move (player {me}): {features(state, me)}", ""]
    for name, weights in WEIGHT_SETS.items():
        lines.append(f"{name:<15} weights {weights}  ->  {chosen[name].to_notation()}"
                     f"  {tuple(chosen[name])}")
    path = RESULTS / "weight_example.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved the example position to {path}")


def play_weight_game(job: tuple) -> tuple[str, str]:
    name, game, seed, hard_time = job
    opening = random_opening(DEFAULT_OPENING_PLIES, seed * 1000 + game // 2)
    challenger = HardAgent(time_limit=hard_time, weights=WEIGHT_SETS[name])
    default = HardAgent(time_limit=hard_time)
    c_player = game % 2
    players = (challenger, default) if c_player == 0 else (default, challenger)
    winner = play_game(*players, opening=opening)["winner"]
    return name, "draw" if winner is None else ("win" if winner == c_player else "loss")


def weight_games(games: int, seed: int, workers: int, hard_time: float) -> None:
    jobs = [(name, g, seed, hard_time) for name in WEIGHT_SETS if name != "default"
            for g in range(games)]
    tally = {name: {"win": 0, "loss": 0, "draw": 0} for name in WEIGHT_SETS if name != "default"}
    print(f"\nPlaying {len(jobs)} Hard-vs-Hard games ({workers} worker(s))...", flush=True)
    if workers <= 1:
        results = map(play_weight_game, jobs)
        for name, outcome in results:
            tally[name][outcome] += 1
            print(f"  {name}: {outcome}", flush=True)
    else:
        with Pool(workers) as pool:
            for name, outcome in pool.imap_unordered(play_weight_game, jobs):
                tally[name][outcome] += 1
                print(f"  {name}: {outcome}", flush=True)
    with (RESULTS / "weight_games.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["weights", "games", "wins_vs_default", "losses", "draws"])
        for name, t in tally.items():
            writer.writerow([name, games, t["win"], t["loss"], t["draw"]])
            print(f"{name:<15} vs default: {t['win']} wins, {t['loss']} losses, {t['draw']} draws")
    print(f"Saved {RESULTS / 'weight_games.csv'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Effect of the evaluation weights")
    parser.add_argument("--depth", type=int, default=config.MEDIUM_DEPTH)
    parser.add_argument("--games", type=int, default=0,
                        help="also play this many games per weight set vs the default")
    parser.add_argument("--seed", type=int, default=config.DEFAULT_SEED)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--hard-time", type=float, default=config.HARD_TIME_LIMIT)
    args = parser.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    compare_moves(args.depth)
    if args.games > 0:
        weight_games(args.games, args.seed, args.workers, args.hard_time)


if __name__ == "__main__":
    main()
