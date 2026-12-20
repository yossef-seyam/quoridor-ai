"""Drawing only, no game logic: board, pawns, placed walls, wall preview on hover,
legal-move highlights, turn indicator, walls left per player, status messages.

Screen layout (pixels), board on the left and an info panel on the right:

    MARGIN | 9 cells of CELL px with GAP px grooves between them | MARGIN | panel

Cell (r, c) has its top-left corner at (MARGIN + c * STEP, MARGIN + r * STEP).
Wall anchor (r, c) is the groove crossing just below-right of cell (r, c), so its
centre is at (MARGIN + c * STEP + CELL + GAP / 2, MARGIN + r * STEP + CELL + GAP / 2).
The geometry helpers below are pure functions, so tests can use them without a window.
"""

from __future__ import annotations

import pygame

from config import BOARD_SIZE
from game.actions import HWALL, PAWN, VWALL, Move
from game.state import GameState

Cell = tuple[int, int]

# --- Layout ----------------------------------------------------------------
CELL = 56
GAP = 12
STEP = CELL + GAP
MARGIN = 40
BOARD_PX = BOARD_SIZE * CELL + (BOARD_SIZE - 1) * GAP   # 600
PANEL_X = MARGIN * 2 + BOARD_PX
PANEL_W = 300
WINDOW_SIZE = (PANEL_X + PANEL_W, BOARD_PX + MARGIN * 2)  # (980, 680)

# How far outside a groove (in px) the mouse may be and still preview a wall.
WALL_HOVER_SLACK = 6

# --- Colours ---------------------------------------------------------------
BG = (28, 32, 40)
BOARD_BG = (58, 44, 34)
CELL_COLOR = (196, 164, 122)
CELL_GOAL_TINT = ((222, 120, 110), (110, 150, 222))   # goal rows of player 0 / player 1
HIGHLIGHT = (120, 210, 120)
LAST_MOVE = (240, 210, 90)
WALL_COLOR = (238, 228, 210)
WALL_OK = (90, 220, 110)
WALL_BAD = (230, 70, 70)
PAWN_COLORS = ((214, 64, 52), (52, 108, 214))          # player 0 red (bottom), player 1 blue (top)
TEXT = (235, 235, 235)
TEXT_DIM = (150, 156, 168)
MESSAGE_COLOR = (250, 200, 90)


# --- Geometry (pure, no pygame display needed) -----------------------------
def cell_rect(cell: Cell) -> pygame.Rect:
    r, c = cell
    return pygame.Rect(MARGIN + c * STEP, MARGIN + r * STEP, CELL, CELL)


def wall_rect(move: Move) -> pygame.Rect:
    """Screen rectangle covering the two groove segments a wall occupies."""
    r, c = move.row, move.col
    x0, y0 = MARGIN + c * STEP, MARGIN + r * STEP
    if move.kind == HWALL:
        return pygame.Rect(x0, y0 + CELL, 2 * CELL + GAP, GAP)
    if move.kind == VWALL:
        return pygame.Rect(x0 + CELL, y0, GAP, 2 * CELL + GAP)
    raise ValueError(f"Not a wall: {move!r}")


def pixel_to_cell(pos: tuple[int, int]) -> Cell | None:
    """The cell under the mouse, or None over a groove or outside the board."""
    x, y = pos[0] - MARGIN, pos[1] - MARGIN
    if not (0 <= x < BOARD_PX and 0 <= y < BOARD_PX):
        return None
    col, dx = divmod(x, STEP)
    row, dy = divmod(y, STEP)
    if dx >= CELL or dy >= CELL:
        return None
    return int(row), int(col)


def _nearest_groove(offset: float) -> tuple[int, float]:
    """Index (0..7) of the internal groove nearest to a board offset, and the distance
    to it in px (0 when the offset is inside the groove)."""
    k = min(max(round((offset - CELL - GAP / 2) / STEP), 0), BOARD_SIZE - 2)
    start = k * STEP + CELL
    end = start + GAP - 1
    if start <= offset <= end:
        return k, 0.0
    return k, min(abs(offset - start), abs(offset - end))


def pixel_to_wall(pos: tuple[int, int], orientation: str) -> Move | None:
    """The wall of the given orientation nearest to the mouse, if it is on/near a groove.

    The anchor is the groove crossing closest to the pointer, so the preview follows the
    mouse. Returns None away from the grooves and outside the board, so hovering the
    middle of a cell never shows a wall (that area is for pawn moves).
    """
    if orientation not in (HWALL, VWALL):
        raise ValueError(f"Bad orientation: {orientation!r}")
    x, y = pos[0] - MARGIN, pos[1] - MARGIN
    if not (0 <= x < BOARD_PX and 0 <= y < BOARD_PX):
        return None
    c, dist_x = _nearest_groove(x)
    r, dist_y = _nearest_groove(y)
    if min(dist_x, dist_y) > WALL_HOVER_SLACK:
        return None
    return Move(orientation, r, c)


class Renderer:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_big = pygame.font.Font(None, 40)
        self.font = pygame.font.Font(None, 28)
        self.font_small = pygame.font.Font(None, 22)

    # The two methods below keep the original API; they delegate to the pure helpers.
    def pixel_to_cell(self, pos: tuple[int, int]) -> Cell | None:
        return pixel_to_cell(pos)

    def pixel_to_wall(self, pos: tuple[int, int], orientation: str) -> Move | None:
        return pixel_to_wall(pos, orientation)

    def draw(
        self,
        state: GameState,
        highlights=(),
        wall_preview=None,
        message: str = "",
        *,
        player_names: tuple[str, str] = ("Player 1", "Player 2"),
        subtitle: str = "",
        thinking: bool = False,
        orientation: str = HWALL,
        last_move: Move | None = None,
    ) -> None:
        """Draw one frame.

        highlights:   cells (or pawn Moves) the current player may move to.
        wall_preview: (Move, is_legal) for the ghost wall under the mouse, or None.
        """
        self.screen.fill(BG)
        self._draw_board(state, highlights, last_move)
        for move in self._placed_walls(state):
            pygame.draw.rect(self.screen, WALL_COLOR, wall_rect(move), border_radius=3)
        if wall_preview is not None:
            move, ok = wall_preview
            ghost = pygame.Surface(wall_rect(move).size, pygame.SRCALPHA)
            ghost.fill((*(WALL_OK if ok else WALL_BAD), 170))
            self.screen.blit(ghost, wall_rect(move).topleft)
        self._draw_pawns(state)
        self._draw_panel(state, message, player_names, subtitle, thinking, orientation)

    # --- pieces --------------------------------------------------------------
    @staticmethod
    def _placed_walls(state: GameState):
        for r, c in sorted(state.h_walls):
            yield Move(HWALL, r, c)
        for r, c in sorted(state.v_walls):
            yield Move(VWALL, r, c)

    def _draw_board(self, state: GameState, highlights, last_move: Move | None) -> None:
        board = pygame.Rect(MARGIN - 8, MARGIN - 8, BOARD_PX + 16, BOARD_PX + 16)
        pygame.draw.rect(self.screen, BOARD_BG, board, border_radius=8)
        targets = set()
        for h in highlights:
            targets.add((h.row, h.col) if isinstance(h, Move) else tuple(h))
        moved_to = (last_move.row, last_move.col) if last_move and last_move.kind == PAWN else None
        for r in range(state.size):
            for c in range(state.size):
                color = CELL_COLOR
                if r == state.goal_row(0):
                    color = _mix(CELL_COLOR, CELL_GOAL_TINT[0], 0.25)
                elif r == state.goal_row(1):
                    color = _mix(CELL_COLOR, CELL_GOAL_TINT[1], 0.25)
                rect = cell_rect((r, c))
                pygame.draw.rect(self.screen, color, rect, border_radius=6)
                if (r, c) == moved_to:
                    pygame.draw.rect(self.screen, LAST_MOVE, rect, width=3, border_radius=6)
                if (r, c) in targets:
                    pygame.draw.rect(self.screen, HIGHLIGHT, rect, width=4, border_radius=6)
                    pygame.draw.circle(self.screen, HIGHLIGHT, rect.center, 7)
        # Column letters and row numbers from player 0's side (matches Move notation).
        for i in range(state.size):
            letter = self.font_small.render(chr(ord("a") + i), True, TEXT_DIM)
            x = MARGIN + i * STEP + CELL // 2 - letter.get_width() // 2
            self.screen.blit(letter, (x, MARGIN + BOARD_PX + 12))
            number = self.font_small.render(str(state.size - i), True, TEXT_DIM)
            y = MARGIN + i * STEP + CELL // 2 - number.get_height() // 2
            self.screen.blit(number, (MARGIN - 28, y))

    def _draw_pawns(self, state: GameState) -> None:
        for p, cell in enumerate(state.pawns):
            center = cell_rect(cell).center
            pygame.draw.circle(self.screen, (20, 20, 20), (center[0] + 2, center[1] + 3), CELL // 2 - 7)
            pygame.draw.circle(self.screen, PAWN_COLORS[p], center, CELL // 2 - 8)
            pygame.draw.circle(self.screen, _mix(PAWN_COLORS[p], (255, 255, 255), 0.45),
                               center, CELL // 2 - 8, width=3)

    # --- side panel ------------------------------------------------------------
    def _draw_panel(self, state, message, player_names, subtitle, thinking, orientation) -> None:
        x = PANEL_X
        y = MARGIN
        self._text("Quoridor", self.font_big, TEXT, x, y)
        y += 40
        if subtitle:
            self._text(subtitle, self.font_small, TEXT_DIM, x, y)
        y += 36

        winner = state.winner()
        for p in (1, 0):  # top player listed first, like the board
            box = pygame.Rect(x - 10, y - 8, PANEL_W - 30, 74)
            active = winner is None and state.current_player == p
            pygame.draw.rect(self.screen, (44, 50, 62), box, border_radius=8)
            if active:
                pygame.draw.rect(self.screen, PAWN_COLORS[p], box, width=3, border_radius=8)
            pygame.draw.circle(self.screen, PAWN_COLORS[p], (x + 12, y + 14), 11)
            self._text(player_names[p], self.font, TEXT, x + 32, y + 4)
            self._text(f"Walls left: {state.walls_left[p]}", self.font_small, TEXT_DIM, x + 32, y + 32)
            # Remaining walls as small bars.
            for i in range(state.walls_left[p]):
                pygame.draw.rect(self.screen, WALL_COLOR, (x + 150 + i * 11, y + 32, 6, 16), border_radius=2)
            y += 90

        if winner is not None:
            turn = f"{player_names[winner]} wins!"
            color = PAWN_COLORS[winner]
        else:
            turn = f"Turn: {player_names[state.current_player]}"
            color = PAWN_COLORS[state.current_player]
        self._text(turn, self.font, color, x, y)
        y += 32
        if thinking:
            self._text("Computer is thinking...", self.font_small, TEXT_DIM, x, y)
        y += 28
        label = "horizontal" if orientation == HWALL else "vertical"
        self._text(f"Wall orientation: {label}", self.font_small, TEXT_DIM, x, y)
        y += 34
        for line in _wrap(message, self.font_small, PANEL_W - 30):
            self._text(line, self.font_small, MESSAGE_COLOR, x, y)
            y += 22

        help_lines = [
            "Click a green cell: move pawn",
            "Click a groove: place wall",
            "Right click / W: rotate wall",
            "U or Ctrl+Z: undo   Ctrl+Y: redo",
            "R: reset   S / L: save / load",
            "Esc: back to menu",
        ]
        y = WINDOW_SIZE[1] - MARGIN - 22 * len(help_lines)
        for line in help_lines:
            self._text(line, self.font_small, TEXT_DIM, x, y)
            y += 22

    def _text(self, text: str, font: pygame.font.Font, color, x: int, y: int) -> None:
        self.screen.blit(font.render(text, True, color), (x, y))


def _mix(a, b, t: float):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def _wrap(text: str, font: pygame.font.Font, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            trial = f"{line} {word}".strip()
            if font.size(trial)[0] <= width or not line:
                line = trial
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines
