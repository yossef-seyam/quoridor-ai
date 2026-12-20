"""Average depth reached by the Hard AI within the 2 s limit, plus max time per move
(proves the time limit is respected).

    python -m experiments.depth_test                 # every fixed position, 2 s each
    python -m experiments.depth_test --tt            # same with the transposition table

The Hard agent (ai.agents.HardAgent) chooses a move on each fixed position from
experiments.positions; the script records the deepest completed depth, nodes and the
wall-clock time of choose_move. Real game moves are measured too: the tournament saves
the same numbers for every Hard move in experiments/results/*_moves.csv, and
plot_results.py draws both.

Output: experiments/results/depth.csv (or depth_tt.csv) and a summary on screen. The
summary ends with PASS/FAIL for "every move took less than the time limit".
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

import config
from ai.agents import HardAgent
from experiments.positions import load_positions

RESULTS = Path(__file__).with_name("results")


def main() -> None:
    parser = argparse.ArgumentParser(description="Depth reached by Hard in the time limit")
    parser.add_argument("--time-limit", type=float, default=config.HARD_TIME_LIMIT)
    parser.add_argument("--tt", action="store_true", help="Hard agent with the TT (bonus)")
    parser.add_argument("--repeat", type=int, default=1,
                        help="search each position this many times (timing varies a little)")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out or RESULTS / ("depth_tt.csv" if args.tt else "depth.csv")

    agent = HardAgent(time_limit=args.time_limit, use_tt=args.tt)
    rows = []
    positions = load_positions()
    for i, state in enumerate(positions):
        for rep in range(args.repeat):
            move = agent.choose_move(state)
            stats = agent.last_stats
            rows.append({"position": i, "repeat": rep, "agent": agent.name,
                         "move": move.to_notation(), "depth": stats["depth"],
                         "nodes": stats["nodes"], "time": round(stats["time"], 4)})
            print(f"position {i:2d} run {rep}: depth {stats['depth']}, "
                  f"{stats['nodes']} nodes, {stats['time']:.3f} s", flush=True)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    depths = [r["depth"] for r in rows]
    times = [r["time"] for r in rows]
    print(f"\n{agent.name}, time limit {args.time_limit} s, {len(rows)} moves")
    print(f"average depth {sum(depths) / len(depths):.2f}, min {min(depths)}, max {max(depths)}")
    print("depth histogram: " + ", ".join(f"depth {d}: {n}"
                                          for d, n in sorted(Counter(depths).items())))
    print(f"average time {sum(times) / len(times):.3f} s, max time {max(times):.3f} s")
    ok = max(times) < args.time_limit
    print(f"{'PASS' if ok else 'FAIL'}: every move took less than {args.time_limit} s")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
