"""Concrete agents and the factory the GUI and experiments use.

    make_agent("random") / "greedy" / "medium" / "hard"

Easy level in the GUI = greedy (spec allows random or greedy). Random is kept for the
strength-target experiment (Hard must beat Random >= 90%, Greedy >= 70%).
"""

from __future__ import annotations

import random

import config
from ai.base_agent import Agent
from game.actions import Move
from game.state import GameState


class RandomAgent(Agent):
    name = "random"

    def __init__(self, seed: int | None = None) -> None:
        super().__init__()
        self.rng = random.Random(seed)

    def choose_move(self, state: GameState) -> Move:
        raise NotImplementedError


class GreedyAgent(Agent):
    """Steps along its own shortest path. (Optionally: walls when the opponent is closer.)"""
    name = "greedy"

    def choose_move(self, state: GameState) -> Move:
        raise NotImplementedError


class MediumAgent(Agent):
    """Plain minimax, fixed depth (config.MEDIUM_DEPTH), no alpha-beta."""
    name = "medium"

    def __init__(self, depth: int = config.MEDIUM_DEPTH, weights: dict | None = None) -> None:
        super().__init__()
        self.depth = depth
        self.weights = weights or config.WEIGHTS

    def choose_move(self, state: GameState) -> Move:
        raise NotImplementedError


class HardAgent(Agent):
    """Alpha-beta + iterative deepening + move ordering, config.HARD_TIME_LIMIT per move."""
    name = "hard"

    def __init__(self, time_limit: float = config.HARD_TIME_LIMIT, weights: dict | None = None,
                 use_tt: bool = False) -> None:
        super().__init__()
        self.time_limit = time_limit
        self.weights = weights or config.WEIGHTS
        self.use_tt = use_tt

    def choose_move(self, state: GameState) -> Move:
        raise NotImplementedError


def make_agent(level: str, **kwargs) -> Agent:
    agents = {"random": RandomAgent, "greedy": GreedyAgent,
              "medium": MediumAgent, "hard": HardAgent}
    return agents[level](**kwargs)
