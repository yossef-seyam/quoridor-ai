"""Reads CSVs from experiments/results/ and writes the report charts (PNG) next to them.

    python -m experiments.plot_results

Charts (only for the experiments that have results; missing CSVs are skipped):
    winrates.png   one 100% bar per tournament matchup: wins of each side and draws
    pruning.png    average nodes per move for each search variant (pruning_test.py)
    depth.png      how often Hard completed each depth: fixed positions and real games
Also writes summary.md: the same numbers as Markdown tables, ready for the report.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")            # no window: works on any machine and in scripts
import matplotlib.pyplot as plt  # noqa: E402

import config  # noqa: E402

RESULTS = Path(__file__).with_name("results")

# Colours: first side, second side, draws / neutral. Text stays dark grey, not coloured.
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#b4b4b4"
TEXT, MUTED = "#191919", "#666666"
TARGETS = {("hard", "random"): 0.90, ("hard", "greedy"): 0.70, ("hard", "easy"): 0.70}
MATCHUP_ORDER = ["easy_vs_medium", "easy_vs_hard", "medium_vs_hard",
                 "hard_vs_random", "hard_vs_greedy"]


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def style(ax) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GREY)
    ax.tick_params(colors=MUTED)
    ax.title.set_color(TEXT)


# --- win rates -------------------------------------------------------------------------
def tournament_files() -> list[Path]:
    files = [p for p in RESULTS.glob("tournament_*_vs_*.csv") if not p.stem.endswith("_moves")]
    order = {name: i for i, name in enumerate(MATCHUP_ORDER)}
    return sorted(files, key=lambda p: (order.get(p.stem[len("tournament_"):], 99), p.stem))


def win_table() -> list[dict]:
    table = []
    for path in tournament_files():
        rows = read_csv(path)
        if not rows:
            continue
        a, b = rows[0]["a"], rows[0]["b"]
        n = len(rows)
        wins_a = sum(r["winner"] == "a" for r in rows)
        wins_b = sum(r["winner"] == "b" for r in rows)
        table.append({"a": a, "b": b, "games": n, "wins_a": wins_a, "wins_b": wins_b,
                      "draws": n - wins_a - wins_b,
                      "avg_plies": sum(int(r["plies"]) for r in rows) / n,
                      "first_mover_wins": sum(r["winner_player"] == "0" for r in rows)})
    return table


def plot_winrates(table: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(8, 0.7 * len(table) + 1.4), dpi=150)
    for y, t in enumerate(table):
        n = t["games"]
        parts = [(t["wins_a"] / n, BLUE, f"{t['a']} {t['wins_a'] / n:.0%}"),
                 (t["draws"] / n, GREY, f"draw {t['draws'] / n:.0%}"),
                 (t["wins_b"] / n, ORANGE, f"{t['b']} {t['wins_b'] / n:.0%}")]
        left = 0.0
        for share, colour, label in parts:
            if share > 0:
                ax.barh(y, share, left=left, color=colour, height=0.6,
                        edgecolor="white", linewidth=2)
                if share >= 0.12:
                    ax.text(left + share / 2, y, label, ha="center", va="center",
                            color="white", fontsize=9, fontweight="bold")
            left += share
    ax.set_yticks(range(len(table)))
    ax.set_yticklabels([f"{t['a']} vs {t['b']}  (n={t['games']})" for t in table],
                       color=TEXT)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("Win rates, sides alternating (blue = first named, orange = second)",
                 fontsize=10, loc="left")
    style(ax)
    fig.tight_layout()
    fig.savefig(RESULTS / "winrates.png")
    plt.close(fig)


# --- pruning -----------------------------------------------------------------------------
def pruning_table() -> list[dict]:
    path = RESULTS / "pruning.csv"
    if not path.exists():
        return []
    rows = read_csv(path)
    variants = list(dict.fromkeys(r["variant"] for r in rows))
    table = []
    for v in variants:
        mine = [r for r in rows if r["variant"] == v]
        table.append({"variant": v, "depth": mine[0]["depth"], "positions": len(mine),
                      "avg_nodes": sum(int(r["nodes"]) for r in mine) / len(mine),
                      "avg_time": sum(float(r["time"]) for r in mine) / len(mine),
                      "same_score": all(r["same_score"] == "True" for r in mine)})
    return table


def plot_pruning(table: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(8, 0.6 * len(table) + 1.4), dpi=150)
    nodes = [t["avg_nodes"] for t in table]
    ax.barh(range(len(table)), nodes, color=BLUE, height=0.6)
    for y, value in enumerate(nodes):
        ax.text(value + max(nodes) * 0.01, y, f"{value:,.0f}  ({value / nodes[0]:.0%})",
                va="center", color=TEXT, fontsize=9)
    ax.set_yticks(range(len(table)))
    ax.set_yticklabels([t["variant"] for t in table], color=TEXT)
    ax.invert_yaxis()
    ax.set_xlim(0, max(nodes) * 1.25)
    ax.set_xlabel("average nodes per move", color=MUTED)
    ax.set_title(f"Nodes searched at depth {table[0]['depth']} "
                 f"({table[0]['positions']} fixed positions)", fontsize=10, loc="left")
    style(ax)
    fig.tight_layout()
    fig.savefig(RESULTS / "pruning.png")
    plt.close(fig)


# --- depth -----------------------------------------------------------------------------
def depth_samples() -> dict[str, list[dict]]:
    samples = {}
    if (RESULTS / "depth.csv").exists():
        samples["fixed positions"] = read_csv(RESULTS / "depth.csv")
    game_moves = []
    for path in RESULTS.glob("tournament_*_moves.csv"):
        game_moves += [r for r in read_csv(path) if r["agent"] == "hard"]
    if game_moves:
        samples["tournament games"] = game_moves
    return samples


def plot_depth(samples: dict[str, list[dict]]) -> None:
    found = {int(r["depth"]) for rows in samples.values() for r in rows}
    depths = list(range(min(found), max(found) + 1))
    width = 0.8 / len(samples)
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    for i, ((name, rows), colour) in enumerate(zip(samples.items(), (BLUE, AQUA))):
        count = Counter(int(r["depth"]) for r in rows)
        shares = [count[d] / len(rows) for d in depths]
        xs = [j + (i - (len(samples) - 1) / 2) * width for j in range(len(depths))]
        ax.bar(xs, shares, width=width - 0.04, color=colour, label=f"{name} (n={len(rows)})")
    ax.set_xticks(range(len(depths)))
    ax.set_xticklabels([str(d) for d in depths], color=TEXT)
    ax.set_xlabel("deepest completed depth", color=MUTED)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title(f"Hard AI: depth reached within {config.HARD_TIME_LIMIT:g} s",
                 fontsize=10, loc="left")
    ax.legend(frameon=False, labelcolor=TEXT)
    style(ax)
    fig.tight_layout()
    fig.savefig(RESULTS / "depth.png")
    plt.close(fig)


def depth_table(samples: dict[str, list[dict]]) -> list[dict]:
    table = []
    for name, rows in samples.items():
        depths = [int(r["depth"]) for r in rows]
        times = [float(r["time"]) for r in rows]
        table.append({"sample": name, "moves": len(rows),
                      "avg_depth": sum(depths) / len(depths), "max_depth": max(depths),
                      "avg_time": sum(times) / len(times), "max_time": max(times)})
    return table


# --- summary -------------------------------------------------------------------------------
def write_summary(wins, pruning, depth) -> Path:
    out = ["# Experiment results", "",
           "Generated by `python -m experiments.plot_results` from experiments/results/*.csv.", ""]
    if wins:
        out += ["## Win rates", "",
                "| Matchup | Games | A wins | B wins | Draws | Avg plies | First mover won |",
                "|---|---|---|---|---|---|---|"]
        for t in wins:
            n = t["games"]
            out.append(f"| {t['a']} vs {t['b']} | {n} | {t['wins_a']} ({t['wins_a'] / n:.0%}) "
                       f"| {t['wins_b']} ({t['wins_b'] / n:.0%}) | {t['draws']} "
                       f"| {t['avg_plies']:.1f} | {t['first_mover_wins']} |")
        targets = [(t, TARGETS[(t["a"], t["b"])]) for t in wins if (t["a"], t["b"]) in TARGETS]
        if targets:
            out += ["", "| Strength target | Result | Pass |", "|---|---|---|"]
            for t, target in targets:
                rate = t["wins_a"] / t["games"]
                out.append(f"| {t['a']} beats {t['b']} >= {target:.0%} | {rate:.0%} "
                           f"| {'yes' if rate >= target else 'no'} |")
        out.append("")
    if pruning:
        out += [f"## Pruning (depth {pruning[0]['depth']}, {pruning[0]['positions']} positions)",
                "", "| Variant | Avg nodes | % of minimax | Avg time (s) | Same score as minimax |",
                "|---|---|---|---|---|"]
        base = pruning[0]["avg_nodes"]
        for t in pruning:
            out.append(f"| {t['variant']} | {t['avg_nodes']:,.0f} | {t['avg_nodes'] / base:.1%} "
                       f"| {t['avg_time']:.3f} | {'yes' if t['same_score'] else 'NO'} |")
        out.append("")
    if depth:
        out += [f"## Hard AI depth and time ({config.HARD_TIME_LIMIT:g} s limit)", "",
                "| Sample | Moves | Avg depth | Max depth | Avg time (s) | Max time (s) |",
                "|---|---|---|---|---|---|"]
        for t in depth:
            out.append(f"| {t['sample']} | {t['moves']} | {t['avg_depth']:.2f} | {t['max_depth']} "
                       f"| {t['avg_time']:.3f} | {t['max_time']:.3f} |")
        out.append("")
    weights = RESULTS / "weight_games.csv"
    if weights.exists():
        out += ["## Weight sets vs default weights (Hard vs Hard)", "",
                "| Weights | Games | Wins | Losses | Draws |", "|---|---|---|---|---|"]
        for r in read_csv(weights):
            out.append(f"| {r['weights']} | {r['games']} | {r['wins_vs_default']} "
                       f"| {r['losses']} | {r['draws']} |")
        out.append("")
    if (RESULTS / "weight_example.txt").exists():
        out += ["Example position where weight sets disagree: "
                "experiments/results/weight_example.txt", ""]
    path = RESULTS / "summary.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    wins, pruning, samples = win_table(), pruning_table(), depth_samples()
    made = []
    if wins:
        plot_winrates(wins)
        made.append("winrates.png")
    if pruning:
        plot_pruning(pruning)
        made.append("pruning.png")
    if samples:
        plot_depth(samples)
        made.append("depth.png")
    summary = write_summary(wins, pruning, depth_table(samples))
    print(f"Wrote {', '.join(made) or 'no charts (no CSVs yet)'} and {summary.name} "
          f"in {RESULTS}")


if __name__ == "__main__":
    main()
