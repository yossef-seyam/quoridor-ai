"""Headless game runner: plays one AI-vs-AI game with no GUI and returns a result record.

Record fields: winner (0/1/None for draw), plies, agent names, which side each agent played,
and per-move stats (nodes, depth, time) copied from agent.last_stats.
A game with more than config.MAX_PLIES plies is a draw.

Every move an agent returns is checked with rules.is_legal, and the state is compared
before and after choose_move, so a buggy agent stops the experiment instead of
silently producing wrong numbers. Agents get a copy of the state (like in the GUI).
"""

from __future__ import annotations

import random

import config
from ai.base_agent import Agent
from game.actions import Move
from game.rules import is_legal, legal_pawn_moves
from game.state import GameState


class IllegalMoveError(RuntimeError):
    pass


def random_opening(plies: int, seed: int) -> list[Move]:
    """`plies` seeded random pawn moves from the start position.

    Greedy, Medium and Hard are deterministic, so without this every game of a matchup
    would be the same game. Only pawn moves are used (no walls are spent), and a
    tournament plays each opening twice with the sides swapped, so it is fair.
    """
    rng = random.Random(seed)
    state = GameState()
    moves = []
    for _ in range(plies):
        move = rng.choice(legal_pawn_moves(state, state.current_player))
        state.apply(move)
        moves.append(move)
        if state.is_terminal():   # impossible in a few plies, but keep openings non-terminal
            state.undo()
            moves.pop()
            break
    return moves


def play_game(agent0: Agent, agent1: Agent, max_plies: int | None = None,
              opening: list[Move] | None = None) -> dict:
    """Play agent0 as player 0 (bottom, moves first) against agent1 as player 1.

    `opening` moves are played first without asking the agents; they count as plies.
    """
    max_plies = config.MAX_PLIES if max_plies is None else max_plies
    agents = (agent0, agent1)
    state = GameState()
    for move in opening or []:
        if not is_legal(state, move):
            raise IllegalMoveError(f"Illegal opening move {move}")
        state.apply(move)

    moves: list[dict] = []
    while not state.is_terminal() and len(state.history) < max_plies:
        player = state.current_player
        agent = agents[player]
        before = state.to_dict()
        move = agent.choose_move(state.copy())
        if state.to_dict() != before:
            raise RuntimeError(f"{agent.name} changed the state")
        if not is_legal(state, move):
            raise IllegalMoveError(f"{agent.name} (player {player}) played illegal {move}")
        stats = agent.last_stats
        moves.append({
            "ply": len(state.history) + 1,
            "player": player,
            "agent": agent.name,
            "move": move.to_notation(),
            "nodes": stats.get("nodes", 0),
            "depth": stats.get("depth", 0),
            "time": stats.get("time", 0.0),
        })
        state.apply(move)

    return {
        "winner": state.winner(),              # None = draw (MAX_PLIES reached)
        "plies": len(state.history),
        "agent0": agent0.name,                 # agent playing player 0 (bottom, first)
        "agent1": agent1.name,
        "walls_used": [config.WALLS_PER_PLAYER - w for w in state.walls_left],
        "opening": [m.to_notation() for m in opening or []],
        "moves": moves,
    }
