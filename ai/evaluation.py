"""Hand-designed evaluation function (spec 3.4).

score = sum(weights[name] * feature(state, player)) from `player`'s point of view.
Every feature must be explained in the report: what it measures, why it helps, how
its weight was chosen. Weights come from config.WEIGHTS so experiments can swap them.
"""

from __future__ import annotations

from game.state import GameState


def features(state: GameState, player: int) -> dict[str, float]:
    """Raw feature values, keyed like config.WEIGHTS. Useful for debugging and the report."""
    raise NotImplementedError


def evaluate(state: GameState, player: int, weights: dict) -> float:
    raise NotImplementedError
