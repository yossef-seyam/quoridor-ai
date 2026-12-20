"""Fixed set of >= 20 test positions (spec 3.5 pruning experiment).
Generate them reproducibly (e.g. seeded random/greedy play for N plies) and save them
with GameState.to_dict so every run uses exactly the same positions.

    python -m experiments.positions            # (re)generate experiments/positions.json
    python -m experiments.positions --show     # print the saved positions as boards

The JSON file is committed, so every team member runs the experiments on exactly the
same positions. load_positions() regenerates it only if it is missing.

How a position is made (all from one seeded random.Random):
- play 6..40 plies from the start position; at each ply the side to move places a random
  legal wall with probability 0.35 (if it has walls left), otherwise steps along its
  shortest path (ties broken at random), with a 15% chance of a random pawn move instead;
- keep the position only if nobody has won and both pawns are at least 2 steps from
  their goal (an almost finished race makes every search trivial).
That gives openings, middle games with many walls, and late positions with few walls.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from ai.agents import GreedyAgent
from game.pathfinding import shortest_path_length
from game.rules import legal_pawn_moves, legal_wall_moves
from game.state import GameState

POSITIONS_PATH = Path(__file__).with_name("positions.json")
DEFAULT_COUNT = 24
DEFAULT_SEED = 472


def _random_position(rng: random.Random) -> GameState | None:
    state = GameState()
    greedy = GreedyAgent(seed=rng.randrange(1 << 30))
    for _ in range(rng.randint(6, 40)):
        player = state.current_player
        walls = legal_wall_moves(state, player) if state.walls_left[player] else []
        if walls and rng.random() < 0.35:
            move = rng.choice(walls)
        elif rng.random() < 0.15:
            move = rng.choice(legal_pawn_moves(state, player))
        else:
            move = greedy.choose_move(state)
        state.apply(move)
        if state.is_terminal():
            return None
    for p in (0, 1):
        if shortest_path_length(state, p) < 2:
            return None
    state.history = []          # positions are snapshots, not games
    return state


def generate_positions(count: int = DEFAULT_COUNT, seed: int = DEFAULT_SEED) -> list[GameState]:
    rng = random.Random(seed)
    positions: list[GameState] = []
    seen: set[str] = set()
    while len(positions) < count:
        state = _random_position(rng)
        if state is None:
            continue
        key = json.dumps(state.to_dict(), sort_keys=True)
        if key not in seen:
            seen.add(key)
            positions.append(state)
    return positions


def save_positions(positions: list[GameState], path: Path = POSITIONS_PATH) -> None:
    data = [p.to_dict() for p in positions]
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def load_positions(path: Path = POSITIONS_PATH) -> list[GameState]:
    """The fixed positions; generates and saves them first if the file is missing."""
    if not path.exists():
        save_positions(generate_positions(), path)
    return [GameState.from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))]


def board_text(state: GameState) -> str:
    """Small text drawing: 0/1 pawns, '-' horizontal and '|' vertical wall halves."""
    n = state.size
    lines = []
    for r in range(n):
        row = ""
        for c in range(n):
            cell = "."
            for p in (0, 1):
                if state.pawns[p] == (r, c):
                    cell = str(p)
            row += f" {cell} "
            if c < n - 1:
                row += "|" if state.is_blocked((r, c), (r, c + 1)) else " "
        lines.append(f"{n - r} {row}".rstrip())
        if r < n - 1:
            under = "".join(
                (" - " if state.is_blocked((r, c), (r + 1, c)) else "   ") + " "
                for c in range(n)
            )
            lines.append(("  " + under).rstrip())
    lines.append("   " + "   ".join("abcdefghi"[:n]))
    lines.append(f"to move: player {state.current_player} "
                 f"({'bottom' if state.current_player == 0 else 'top'}), "
                 f"walls left {state.walls_left}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--show", action="store_true", help="print the saved positions")
    args = parser.parse_args()
    if args.show:
        for i, state in enumerate(load_positions()):
            print(f"--- position {i} ---\n{board_text(state)}\n")
        return
    positions = generate_positions(args.count, args.seed)
    save_positions(positions)
    walls = [len(p.h_walls) + len(p.v_walls) for p in positions]
    print(f"Saved {len(positions)} positions to {POSITIONS_PATH} "
          f"(walls on board: min {min(walls)}, max {max(walls)})")


if __name__ == "__main__":
    main()
