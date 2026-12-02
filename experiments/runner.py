"""Headless game runner: plays one AI-vs-AI game with no GUI and returns a result record.

Record fields: winner (0/1/None for draw), plies, agent names, which side each agent played,
and per-move stats (nodes, depth, time) copied from agent.last_stats.
A game with more than config.MAX_PLIES plies is a draw."""

from ai.base_agent import Agent


def play_game(agent0: Agent, agent1: Agent, max_plies: int | None = None) -> dict:
    raise NotImplementedError
