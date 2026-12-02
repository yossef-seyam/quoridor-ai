"""Minimax, alpha-beta and iterative deepening in ONE place, switched by flags.

Why one module: the pruning experiment (spec 3.5) compares node counts with and without
alpha-beta at the same depth, so both must share the same move generator and evaluation.

Node counting: every call of the recursive search function counts as one node.

Time control (Hard AI):
- `deadline` is an absolute time.perf_counter() value.
- Check it every few hundred nodes; on timeout raise SearchTimeout.
- iterative_deepening keeps the best move of the last COMPLETED depth, and computes a
  fallback move before depth 1 so it can always return something legal.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.actions import Move
from game.state import GameState


class SearchTimeout(Exception):
    pass


@dataclass
class SearchResult:
    move: Move | None
    score: float
    nodes: int
    depth: int          # deepest depth fully completed
    timed_out: bool = False


def search(
    state: GameState,
    depth: int,
    *,
    weights: dict,
    alpha_beta: bool = True,
    ordering: bool = True,
    deadline: float | None = None,
    use_tt: bool = False,          # bonus: transposition table
) -> SearchResult:
    """Fixed-depth search from the current player's point of view."""
    raise NotImplementedError


def iterative_deepening(
    state: GameState,
    time_limit: float,
    *,
    weights: dict,
    max_depth: int = 20,
    ordering: bool = True,
    use_tt: bool = False,
) -> SearchResult:
    """Depth 1, 2, 3, ... until the deadline. Must ALWAYS return a legal move in time."""
    raise NotImplementedError
