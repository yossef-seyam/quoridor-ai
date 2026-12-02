"""Common interface for every computer player.

Rules for all agents:
- `choose_move` must not leave the given state modified (apply/undo in pairs, or work on a copy).
- It must return a legal Move.
- After each call, `last_stats` holds numbers the experiments read:
      {"nodes": int, "depth": int, "time": float}
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from game.actions import Move
from game.state import GameState


class Agent(ABC):
    name: str = "agent"

    def __init__(self) -> None:
        self.last_stats: dict = {}

    @abstractmethod
    def choose_move(self, state: GameState) -> Move:
        ...
