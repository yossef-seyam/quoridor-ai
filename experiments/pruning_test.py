"""Average nodes per move, minimax vs alpha-beta, same depth, on experiments.positions.
Also: alpha-beta with vs without move ordering, and with vs without TT (bonus).

    python -m experiments.pruning_test                # depth 3 (config.MEDIUM_DEPTH)
    python -m experiments.pruning_test --depth 2

Each fixed position is searched to the same depth by four variants that share the same
move generator and evaluation (ai.search.search), so only the pruning differs:

    minimax         alpha_beta=False, ordering=False
    alphabeta       alpha_beta=True,  ordering=False
    alphabeta_ord   alpha_beta=True,  ordering=True
    id_ord          iterative deepening 1..depth, alpha-beta + ordering   (bonus baseline)
    id_tt           the same with the transposition table                  (bonus)

The TT only remembers the best move of each position to search it first (ai/search.py),
so inside one fixed-depth search it changes almost nothing; its benefit is between the
iterations of iterative deepening, which is how the Hard agent uses it. That is why the
TT comparison is id_ord vs id_tt (their node counts include every depth 1..depth).

Alpha-beta never changes the minimax value, so every variant must report the same root
score; the script checks this and the CSV records it (`same_score`).

Output: experiments/results/pruning.csv (one row per position and variant) and a
summary table on screen.
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import config
from ai.search import iterative_deepening, search
from experiments.positions import load_positions

RESULTS = Path(__file__).with_name("results")

VARIANTS = {
    "minimax": dict(alpha_beta=False, ordering=False),
    "alphabeta": dict(alpha_beta=True, ordering=False),
    "alphabeta_ord": dict(alpha_beta=True, ordering=True),
    "id_ord": dict(iterative=True, use_tt=False),
    "id_tt": dict(iterative=True, use_tt=True),
}


def _search(state, depth: int, flags: dict):
    if flags.get("iterative"):
        # A huge time limit and max_depth=depth: it stops after completing `depth`.
        return iterative_deepening(state, 1e9, weights=config.WEIGHTS, max_depth=depth,
                                   use_tt=flags["use_tt"])
    return search(state, depth, weights=config.WEIGHTS, **flags)


def run(depth: int, out: Path) -> list[dict]:
    rows = []
    positions = load_positions()
    for i, state in enumerate(positions):
        reference = None
        for name, flags in VARIANTS.items():
            start = time.perf_counter()
            result = _search(state, depth, flags)
            elapsed = time.perf_counter() - start
            if reference is None:
                reference = result.score
            rows.append({
                "position": i,
                "variant": name,
                "depth": depth,
                "nodes": result.nodes,
                "time": round(elapsed, 4),
                "score": result.score,
                "move": result.move.to_notation(),
                "same_score": abs(result.score - reference) < 1e-9,
            })
        line = "  ".join(f"{r['variant']}={r['nodes']}" for r in rows[-len(VARIANTS):])
        print(f"position {i:2d}/{len(positions) - 1}: {line}", flush=True)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def summarize(rows: list[dict]) -> None:
    base = None
    print(f"\n{'variant':<15}{'avg nodes':>12}{'avg time s':>12}{'% of minimax':>14}")
    for name in VARIANTS:
        mine = [r for r in rows if r["variant"] == name]
        nodes = sum(r["nodes"] for r in mine) / len(mine)
        secs = sum(r["time"] for r in mine) / len(mine)
        base = base or nodes
        print(f"{name:<15}{nodes:>12.0f}{secs:>12.3f}{100 * nodes / base:>13.1f}%")
    bad = [r for r in rows if not r["same_score"]]
    print("\nAll variants found the same root score." if not bad
          else f"\nWARNING: {len(bad)} rows have a different score than minimax!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimax vs alpha-beta node counts")
    parser.add_argument("--depth", type=int, default=config.MEDIUM_DEPTH)
    parser.add_argument("--out", type=Path, default=RESULTS / "pruning.csv")
    args = parser.parse_args()
    rows = run(args.depth, args.out)
    summarize(rows)
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
