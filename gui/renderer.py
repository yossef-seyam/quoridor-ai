"""Drawing only, no game logic: board, pawns, placed walls, wall preview on hover,
legal-move highlights, turn indicator, walls left per player, status messages.

Every size uses the original window. The board geometry is calculated per size
so drawing, hovering and clicking share one set of cell and groove coordinates.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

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
CELL_GOAL_TINT = ((222, 120, 110), (110, 150, 222))
HIGHLIGHT = (120, 210, 120)
LAST_MOVE = (240, 210, 90)
WALL_COLOR = (238, 228, 210)
WALL_OK = (90, 220, 110)
WALL_BAD = (230, 70, 70)
PAWN_COLORS = ((214, 64, 52), (52, 108, 214), (20, 147, 106), (236, 171, 40))
TEXT = (235, 235, 235)
TEXT_DIM = (150, 156, 168)
MESSAGE_COLOR = (250, 200, 90)


# --- Geometry (pure, no pygame display needed) -----------------------------
@dataclass(frozen=True)
class BoardLayout:
    size: int
    cell: int
    step: int
    span: int
    offset: int


@lru_cache(maxsize=16)
def layout(size: int) -> BoardLayout:
    step = (BOARD_PX + GAP) // size
    span = size * step - GAP
    return BoardLayout(size, step - GAP, step, span, MARGIN + (BOARD_PX - span) // 2)


def cell_rect(cell: Cell, size: int = BOARD_SIZE) -> pygame.Rect:
    r, c = cell
    g = layout(size)
    return pygame.Rect(g.offset + c * g.step, g.offset + r * g.step, g.cell, g.cell)


def wall_rect(move: Move, size: int = BOARD_SIZE) -> pygame.Rect:
    """Screen rectangle covering the two groove segments a wall occupies."""
    g = layout(size)
    rect = cell_rect((move.row, move.col), size)
    if move.kind == HWALL:
        return pygame.Rect(rect.x, rect.bottom, 2 * g.cell + GAP, GAP)
    if move.kind == VWALL:
        return pygame.Rect(rect.right, rect.y, GAP, 2 * g.cell + GAP)
    raise ValueError(f"Not a wall: {move!r}")


def pixel_to_cell(pos: tuple[int, int], size: int = BOARD_SIZE) -> Cell | None:
    """The cell under the mouse, or None over a groove or outside the board."""
    g = layout(size)
    x, y = pos[0] - g.offset, pos[1] - g.offset
    if not (0 <= x < g.span and 0 <= y < g.span):
        return None
    col, dx = divmod(x, g.step)
    row, dy = divmod(y, g.step)
    if dx >= g.cell or dy >= g.cell:
        return None
    return int(row), int(col)


def _nearest_groove(offset: float, g: BoardLayout) -> tuple[int, float]:
    """The nearest internal groove and the distance to it in pixels."""
    k = min(max(round((offset - g.cell - GAP / 2) / g.step), 0), g.size - 2)
    start = k * g.step + g.cell
    return k, max(start - offset, offset - (start + GAP - 1), 0)


def pixel_to_wall(pos: tuple[int, int], orientation: str, size: int = BOARD_SIZE) -> Move | None:
    """Choose the nearest groove crossing without treating cell centres as walls."""
    if orientation not in (HWALL, VWALL):
        raise ValueError(f"Bad orientation: {orientation!r}")
    g = layout(size)
    x, y = pos[0] - g.offset, pos[1] - g.offset
    if not (0 <= x < g.span and 0 <= y < g.span):
        return None
    c, dist_x = _nearest_groove(x, g)
    r, dist_y = _nearest_groove(y, g)
    if min(dist_x, dist_y) > WALL_HOVER_SLACK:
        return None
    return Move(orientation, r, c)


class Renderer:
    def __init__(self, screen: pygame.Surface, size: int = BOARD_SIZE) -> None:
        self.size = size
        self.screen = screen
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_big = pygame.font.Font(None, 40)
        self.font = pygame.font.Font(None, 28)
        self.font_small = pygame.font.Font(None, 22)

    # The two methods below keep the original API; they delegate to the pure helpers.
    def pixel_to_cell(self, pos: tuple[int, int]) -> Cell | None:
        return pixel_to_cell(pos, self.size)

    def pixel_to_wall(self, pos: tuple[int, int], orientation: str) -> Move | None:
        return pixel_to_wall(pos, orientation, self.size)

    def draw(
        self,
        state: GameState,
        highlights=(),
        wall_preview=None,
        message: str = "",
        *,
        player_names: tuple[str, ...] | None = None,
        subtitle: str = "",
        thinking: bool = False,
        orientation: str = HWALL,
        last_move: Move | None = None,
    ) -> None:
        """Draw one frame.

        highlights:   cells (or pawn Moves) the current player may move to.
        wall_preview: (Move, is_legal) for the ghost wall under the mouse, or None.
        """
        self.size = state.size
        if player_names is None:
            player_names = tuple(f"Player {p + 1}" for p in range(state.num_players))
        self.screen.fill(BG)
        self._draw_board(state, highlights, last_move)
        for move in self._placed_walls(state):
            pygame.draw.rect(self.screen, WALL_COLOR, wall_rect(move, state.size), border_radius=3)
        if wall_preview is not None:
            move, ok = wall_preview
            ghost = pygame.Surface(wall_rect(move, state.size).size, pygame.SRCALPHA)
            ghost.fill((*(WALL_OK if ok else WALL_BAD), 170))
            self.screen.blit(ghost, wall_rect(move, state.size).topleft)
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
        g = layout(state.size)
        board = pygame.Rect(g.offset - 8, g.offset - 8, g.span + 16, g.span + 16)
        pygame.draw.rect(self.screen, BOARD_BG, board, border_radius=8)
        targets = set()
        for h in highlights:
            targets.add((h.row, h.col) if isinstance(h, Move) else tuple(h))
        moved_to = (last_move.row, last_move.col) if last_move and last_move.kind == PAWN else None
        for r in range(state.size):
            for c in range(state.size):
                color = CELL_COLOR
                rect = cell_rect((r, c), state.size)
                if state.num_players == 2:
                    if r == state.goal_row(0):
                        color = _mix(CELL_COLOR, CELL_GOAL_TINT[0], 0.25)
                    elif r == state.goal_row(1):
                        color = _mix(CELL_COLOR, CELL_GOAL_TINT[1], 0.25)
                pygame.draw.rect(self.screen, color, rect, border_radius=6)
                if state.num_players == 4:
                    # Lines sit just outside the cells, so both goals show at corners.
                    for p, (axis, target) in enumerate(state.goals):
                        if (r, c)[axis] != target:
                            continue
                        if axis == 0:
                            y = rect.top - 5 if target == 0 else rect.bottom + 2
                            stripe = (rect.x, y, rect.width, 4)
                        else:
                            x = rect.left - 5 if target == 0 else rect.right + 2
                            stripe = (x, rect.y, 4, rect.height)
                        pygame.draw.rect(self.screen, PAWN_COLORS[p], stripe, border_radius=2)
                if (r, c) == moved_to:
                    pygame.draw.rect(self.screen, LAST_MOVE, rect, width=3, border_radius=6)
                if (r, c) in targets:
                    pygame.draw.rect(self.screen, HIGHLIGHT, rect, width=4, border_radius=6)
                    pygame.draw.circle(self.screen, HIGHLIGHT, rect.center, 7)
        # Column letters and row numbers from player 0's side (matches Move notation).
        for i in range(state.size):
            letter = self.font_small.render(chr(ord("a") + i), True, TEXT_DIM)
            x = g.offset + i * g.step + g.cell // 2 - letter.get_width() // 2
            self.screen.blit(letter, (x, MARGIN + BOARD_PX + 12))
            number = self.font_small.render(str(state.size - i), True, TEXT_DIM)
            y = g.offset + i * g.step + g.cell // 2 - number.get_height() // 2
            self.screen.blit(number, (MARGIN - 28, y))

    def _draw_pawns(self, state: GameState) -> None:
        for p, cell in enumerate(state.pawns):
            center = cell_rect(cell, state.size).center
            radius = layout(state.size).cell // 2 - 8
            pygame.draw.circle(self.screen, (20, 20, 20), (center[0] + 2, center[1] + 3), radius + 1)
            pygame.draw.circle(self.screen, PAWN_COLORS[p], center, radius)
            pygame.draw.circle(self.screen, _mix(PAWN_COLORS[p], (255, 255, 255), 0.45),
                               center, radius, width=3)
            if state.num_players == 4:
                number = self.font.render(str(p + 1), True, BG if p == 3 else TEXT)
                self.screen.blit(number, number.get_rect(center=center))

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
        four = state.num_players == 4
        for p in (range(4) if four else (1, 0)):
            box = pygame.Rect(x - 10, y - 8, PANEL_W - 30, 57 if four else 74)
            active = winner is None and state.current_player == p
            pygame.draw.rect(self.screen, (44, 50, 62), box, border_radius=8)
            if active or winner == p:
                pygame.draw.rect(self.screen, PAWN_COLORS[p], box, width=3, border_radius=8)
            pygame.draw.circle(self.screen, PAWN_COLORS[p], (x + 12, y + 14), 11)
            self._text(player_names[p], self.font, TEXT, x + 32, y + (0 if four else 4))
            if four:
                axis, target = state.goals[p]
                edge = (("Top", "Bottom"), ("Left", "Right"))[axis][int(target != 0)]
                self._text(f"Goal: {edge}", self.font_small, TEXT_DIM, x + 149, y + 2)
            row = y + (24 if four else 32)
            self._text(f"Walls left: {state.walls_left[p]}", self.font_small, TEXT_DIM, x + 32, row)
            # Compress the stock markers when the custom count exceeds ten.
            pitch = min(11, 110 // max(1, state.walls_per_player))
            for i in range(state.walls_left[p]):
                pygame.draw.rect(self.screen, WALL_COLOR,
                                 (x + 150 + i * pitch, row, max(2, pitch - 3), 14), border_radius=2)
            y += 66 if four else 90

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
        if not four:
            y += 28
        label = "horizontal" if orientation == HWALL else "vertical"
        self._text(f"Wall orientation: {label}", self.font_small, TEXT_DIM, x, y)
        y += 26 if four else 34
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
