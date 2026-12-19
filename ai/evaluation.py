"""Hand-designed evaluation function (spec 3.4).

score = sum(weights[name] * feature(state, player)) from `player`'s point of view.
Every feature must be explained in the report: what it measures, why it helps, how
its weight was chosen. Weights come from config.WEIGHTS so experiments can swap them.

Features (all are "mine minus opponent's", so swapping players negates every value):
- path_diff:  opponent shortest path - my shortest path. The race itself: whoever is
              fewer steps from the goal is ahead. Walls only matter through this number.
- walls_diff: my walls left - opponent walls left. Each wall in hand is a future chance
              to lengthen the opponent's path, so spending one must buy something.
- mobility:   my legal pawn moves - opponent legal pawn moves. Penalises being boxed in,
              where a few more walls could force a long detour.
"""

from __future__ import annotations

from game.pathfinding import shortest_path_length
from game.rules import legal_pawn_moves
from game.state import GameState


def _distance(state: GameState, player: int) -> int:
    """Shortest path length, with a sealed goal row counted as the worst possible race.

    Legal play never seals a goal row, but hand-built test positions can. Using the
    number of cells keeps the feature finite and still worse than any real path.
    """
    length = shortest_path_length(state, player)
    return state.size * state.size if length is None else length


def features(state: GameState, player: int) -> dict[str, float]:
    """Raw feature values, keyed like config.WEIGHTS. Useful for debugging and the report."""
    opponent = 1 - player
    return {
        "path_diff": float(_distance(state, opponent) - _distance(state, player)),
        "walls_diff": float(state.walls_left[player] - state.walls_left[opponent]),
        "mobility": float(
            len(legal_pawn_moves(state, player)) - len(legal_pawn_moves(state, opponent))
        ),
    }


def evaluate(state: GameState, player: int, weights: dict) -> float:
    """Weighted sum of `features`. A feature missing from `weights` counts as weight 0,
    so experiments can switch one off; an unknown weight name is a typo and raises."""
    values = features(state, player)
    unknown = set(weights) - set(values)
    if unknown:
        raise KeyError(f"Unknown evaluation weights: {sorted(unknown)}")
    return sum(weights.get(name, 0.0) * value for name, value in values.items())
