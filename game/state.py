"""Game state: pawn positions, walls, walls left, side to move, and move history.

Contract (see docs/DESIGN.md, section 3):
- Cells are (row, col), counted from the top left.
- Two players start at the bottom and top. Four start at the bottom, left, top
  and right (clockwise). Each wins anywhere along the opposite edge.
- The state is MUTABLE. `apply` pushes onto a history stack and `undo` pops it, so search
  never copies the whole state. Use `copy()` when handing a state to another thread.
- `apply` does NOT validate. Validate human input with `rules.is_legal` first.
"""

from __future__ import annotations

from config import BOARD_SIZE, FOUR_PLAYER_WALLS, WALLS_PER_PLAYER
from game.actions import HWALL, PAWN, Move

Cell = tuple[int, int]


class GameState:
    def __init__(
        self, size: int = BOARD_SIZE, walls_per_player: int | None = None, num_players: int = 2
    ) -> None:
        if type(num_players) is not int or num_players not in (2, 4):
            raise ValueError("Choose two or four players")
        if type(size) is not int or size < 3:
            raise ValueError("Invalid board size")
        if walls_per_player is None:
            walls_per_player = FOUR_PLAYER_WALLS if num_players == 4 else WALLS_PER_PLAYER
        if type(walls_per_player) is not int or walls_per_player < 0:
            raise ValueError("Invalid initial wall count")
        self.size = size
        self.num_players = num_players
        self.walls_per_player = walls_per_player
        last, mid = size - 1, size // 2
        # Each goal is (coordinate axis, target value). BFS and victory use the
        # same definition, including the left/right players' goal columns.
        if num_players == 4:
            self.pawns = [(last, mid), (mid, 0), (0, mid), (mid, last)]
            self.goals = ((0, 0), (1, last), (0, last), (1, 0))
        else:
            self.pawns = [(last, mid), (0, mid)]
            self.goals = ((0, 0), (0, last))
        self.walls_left = [walls_per_player] * num_players
        self.h_walls: set[Cell] = set()
        self.v_walls: set[Cell] = set()
        self.current_player = 0
        # Keep the original two-player format. Four-player entries also record
        # the mover because a blocked seat can be skipped before the next turn.
        self.history: list[tuple[Move, Cell] | tuple[Move, Cell, int]] = []

    def goal_row(self, player: int) -> int | None:
        """Compatibility helper for vertical races. Horizontal goals use columns."""
        axis, target = self.goals[player]
        return target if axis == 0 else None

    def winner(self) -> int | None:
        for p, (axis, target) in enumerate(self.goals):
            if self.pawns[p][axis] == target:
                return p
        return None

    def is_terminal(self) -> bool:
        return self.winner() is not None

    def is_blocked(self, cell: Cell, neighbor: Cell) -> bool:
        """Only an in-bounds orthogonal step can be an open edge."""
        r, c = cell
        nr, nc = neighbor
        n = self.size
        if not (0 <= r < n and 0 <= c < n and 0 <= nr < n and 0 <= nc < n):
            return True
        if r == nr and abs(c - nc) == 1:
            left = min(c, nc)
            return (r, left) in self.v_walls or (r - 1, left) in self.v_walls
        if c == nc and abs(r - nr) == 1:
            top = min(r, nr)
            return (top, c) in self.h_walls or (top, c - 1) in self.h_walls
        return True

    def apply(self, move: Move) -> None:
        """Play an already validated move in place. Pair with undo during search."""
        p = self.current_player
        if self.num_players == 4:
            self.history.append((move, self.pawns[p], p))
        else:
            self.history.append((move, self.pawns[p]))
        target = (move.row, move.col)
        if move.kind == PAWN:
            self.pawns[p] = target
        else:
            walls = self.h_walls if move.kind == HWALL else self.v_walls
            walls.add(target)
            self.walls_left[p] -= 1
        self.current_player = (p + 1) % self.num_players

    def undo(self) -> None:
        """Restore one turn. Calling undo on an empty history raises IndexError."""
        entry = self.history.pop()
        move, previous = entry[0], entry[1]
        p = entry[2] if self.num_players == 4 else 1 - self.current_player
        self.current_player = p
        if move.kind == PAWN:
            self.pawns[p] = previous
        else:
            walls = self.h_walls if move.kind == HWALL else self.v_walls
            walls.remove((move.row, move.col))
            self.walls_left[p] += 1

    def copy(self) -> GameState:
        """All items in the containers are immutable, including history entries."""
        result = GameState(self.size, self.walls_per_player, self.num_players)
        result.pawns = self.pawns.copy()
        result.walls_left = self.walls_left.copy()
        result.h_walls = self.h_walls.copy()
        result.v_walls = self.v_walls.copy()
        result.current_player = self.current_player
        result.history = self.history.copy()
        return result

    def to_dict(self) -> dict:
        """A detached JSON-compatible snapshot with deterministic wall ordering."""
        data = {
            "size": self.size,
            "pawns": [list(cell) for cell in self.pawns],
            "walls_left": self.walls_left.copy(),
            "h_walls": [list(cell) for cell in sorted(self.h_walls)],
            "v_walls": [list(cell) for cell in sorted(self.v_walls)],
            "current_player": self.current_player,
            "history": [[list(entry[0]), list(entry[1]), *entry[2:]] for entry in self.history],
        }

        # Preserve the original shape of the standard experiment snapshots.
        if self.num_players != 2 or self.walls_per_player != WALLS_PER_PLAYER:
            data.update(num_players=self.num_players, walls_per_player=self.walls_per_player)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> GameState:
        """Restore a snapshot or a fixed experiment position without a history."""
        if not isinstance(data, dict):
            raise ValueError("Invalid game snapshot")
        state = cls(data.get("size", BOARD_SIZE), data.get("walls_per_player"),
                    data.get("num_players", 2))
        state.pawns = [(r, c) for r, c in data["pawns"]]
        state.walls_left = list(data["walls_left"])
        state.h_walls = {(r, c) for r, c in data["h_walls"]}
        state.v_walls = {(r, c) for r, c in data["v_walls"]}
        state.current_player = data["current_player"]
        for entry in data.get("history", []):
            if state.num_players == 4:
                move, (r, c), actor = entry
                if type(actor) is not int or not 0 <= actor < 4:
                    raise ValueError("Invalid saved turn")
                state.history.append((Move(*move), (r, c), actor))
            else:
                move, (r, c) = entry
                state.history.append((Move(*move), (r, c)))
        if (len(state.pawns) != state.num_players or len(set(state.pawns)) != state.num_players
                or len(state.walls_left) != state.num_players
                or type(state.current_player) is not int
                or not 0 <= state.current_player < state.num_players
                or any(type(w) is not int or not 0 <= w <= state.walls_per_player
                       for w in state.walls_left)):
            raise ValueError("Invalid players or wall counts")
        for cells, limit in ((state.pawns, state.size),
                             (state.h_walls | state.v_walls, state.size - 1)):
            if any(type(x) is not int or not 0 <= x < limit for cell in cells for x in cell):
                raise ValueError("Saved coordinates outside the board")
        return state
