"""Central configuration. Every tunable constant lives here so experiments can override it.

See docs/DESIGN.md for the meaning of each value.
"""

# --- Board ---------------------------------------------------------------
BOARD_SIZE = 9          # 9x9 cells, rows/cols 0..8
WALLS_PER_PLAYER = 10
FOUR_PLAYER_WALLS = 5
BOARD_SIZES = (7, 9, 11)     # menu choices, independent of the experiment defaults
MAX_CUSTOM_WALLS = 20

# --- AI ------------------------------------------------------------------
MEDIUM_DEPTH = 3            # spec: fixed depth >= 3
HARD_TIME_LIMIT = 2.0       # seconds per move (spec)
HARD_SAFETY_MARGIN = 0.15   # stop searching this many seconds before the limit
WIN_SCORE = 10_000          # terminal score; adjusted by depth so faster wins score higher

# Evaluation weights (owner: evaluation). Keys must match features in ai/evaluation.py.
WEIGHTS = {
    "path_diff": 10.0,      # opponent shortest path - my shortest path
    "walls_diff": 1.0,      # my walls left - opponent walls left
    "mobility": 0.5,        # my legal pawn moves - opponent legal pawn moves
}

# --- Experiments ----------------------------------------------------------
MAX_PLIES = 200             # game is declared a draw after this many plies
DEFAULT_SEED = 472
