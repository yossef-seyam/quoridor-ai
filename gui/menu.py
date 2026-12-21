"""Choose the mode, board size, wall stock and (for computer games) AI settings.

Selections belong to this menu. They never change the experiment configuration.
"""

from __future__ import annotations

import pygame

from config import BOARD_SIZE, BOARD_SIZES, FOUR_PLAYER_WALLS, MAX_CUSTOM_WALLS, WALLS_PER_PLAYER
from gui import renderer
from gui.controller import FOUR, HVC, HVH, MENU, QUIT, GameController

TITLE = "Quoridor"

# (value, label) for each row of buttons.
MODES = [(HVH, "Human vs Human"), (HVC, "Human vs Computer"), (FOUR, "4 Players")]
SIZES = [(n, f"{n} x {n}") for n in BOARD_SIZES]
STOCKS = [(n, str(n)) for n in (5, 10, 15)]
LEVELS = [("easy", "Easy"), ("medium", "Medium"), ("hard", "Hard")]
SIDES = [(0, "Player 1 (red, moves first)"), (1, "Player 2 (blue)")]

BUTTON_H = 44
ROW_W = 708


class Menu:
    """Menu state and layout. Separate from the loop so tests can click it headlessly."""

    def __init__(self, screen: pygame.Surface | None = None) -> None:
        self.screen = screen
        self.mode = HVC
        self.size = BOARD_SIZE
        # Keep separate wall selections when switching between two and four.
        self.stocks = {2: WALLS_PER_PLAYER, 4: FOUR_PLAYER_WALLS}
        self.level = "easy"
        self.side = 0
        self.start = False
        self.quit = False
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_title = pygame.font.Font(None, 72)
        self.font = pygame.font.Font(None, 30)
        self.font_small = pygame.font.Font(None, 24)

    @property
    def walls_per_player(self) -> int:
        return self.stocks[4 if self.mode == FOUR else 2]

    @walls_per_player.setter
    def walls_per_player(self, count: int) -> None:
        self.stocks[4 if self.mode == FOUR else 2] = max(0, min(count, MAX_CUSTOM_WALLS))

    # --- layout ------------------------------------------------------------------
    def rows(self):
        """[(row_name, row_label, y, [(value, label, rect), ...]), ...]"""
        width, _ = renderer.WINDOW_SIZE
        x0 = (width - ROW_W) // 2
        layout = []
        for i, (name, label, options) in enumerate((
            ("mode", "Mode", MODES),
            ("size", "Board size", SIZES),
            ("walls_per_player", "Walls per player", STOCKS),
            ("level", "Computer level", LEVELS),
            ("side", "You play as", SIDES),
        )):
            y = 121 + i * 85
            row_width = ROW_W if name != "walls_per_player" else ROW_W * 2 // 3 - 4
            w = (row_width - 12 * (len(options) - 1)) // len(options)
            buttons = [(value, text, pygame.Rect(x0 + j * (w + 12), y + 24, w, BUTTON_H))
                       for j, (value, text) in enumerate(options)]
            if name == "walls_per_player":
                x = x0 + row_width + 12
                buttons.extend([
                    ("minus", "-", pygame.Rect(x, y + 24, 54, BUTTON_H)),
                    ("plus", "+", pygame.Rect(x0 + ROW_W - 54, y + 24, 54, BUTTON_H)),
                ])
            layout.append((name, label, y, buttons))
        return layout

    def start_rect(self) -> pygame.Rect:
        width, _ = renderer.WINDOW_SIZE
        return pygame.Rect((width - 260) // 2, 558, 260, 54)

    def enabled(self, row: str) -> bool:
        return row not in ("level", "side") or self.mode == HVC

    def selection(self) -> dict:
        """Keep the original three arguments for the default two-player games."""
        choice = {"mode": self.mode, "ai_level": None, "human_player": 0}
        if self.mode == HVC:
            choice.update(ai_level=self.level, human_player=self.side)
        if self.size != BOARD_SIZE:
            choice["size"] = self.size
        if self.walls_per_player != (FOUR_PLAYER_WALLS if self.mode == FOUR else WALLS_PER_PLAYER):
            choice["walls_per_player"] = self.walls_per_player
        return choice

    # --- input -------------------------------------------------------------------
    def click(self, pos) -> None:
        if self.start_rect().collidepoint(pos):
            self.start = True
            return
        for name, _, _, buttons in self.rows():
            if not self.enabled(name):
                continue
            for value, _, rect in buttons:
                if rect.collidepoint(pos):
                    if value in ("minus", "plus"):
                        self.walls_per_player += 1 if value == "plus" else -1
                    else:
                        setattr(self, name, value)
                    return

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.quit = True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(event.pos)
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start = True
            elif event.key == pygame.K_ESCAPE:
                self.quit = True

    # --- drawing -----------------------------------------------------------------
    def draw(self) -> None:
        s = self.screen
        width, height = renderer.WINDOW_SIZE
        s.fill(renderer.BG)
        title = self.font_title.render(TITLE, True, renderer.TEXT)
        s.blit(title, ((width - title.get_width()) // 2, 25))
        sub = self.font_small.render("CSE472s - Classical AI term project", True, renderer.TEXT_DIM)
        s.blit(sub, ((width - sub.get_width()) // 2, 80))
        mouse = pygame.mouse.get_pos() if pygame.display.get_init() else (-1, -1)

        for name, label, y, buttons in self.rows():
            if not self.enabled(name):
                continue
            s.blit(self.font_small.render(label, True, renderer.TEXT), (buttons[0][2].x, y))
            if name == "walls_per_player":
                minus, plus = buttons[-2][2], buttons[-1][2]
                number = self.font.render(str(self.walls_per_player), True, renderer.TEXT)
                s.blit(number, number.get_rect(center=((minus.right + plus.left) // 2, minus.centery)))
                hint = self.font_small.render(f"Custom   0 - {MAX_CUSTOM_WALLS}", True, renderer.TEXT_DIM)
                s.blit(hint, (minus.x, y))
            for value, text, rect in buttons:
                chosen = getattr(self, name) == value
                fill = (44, 50, 62)
                if chosen:
                    fill = (48, 98, 73)
                elif rect.collidepoint(mouse):
                    fill = (60, 66, 80)
                pygame.draw.rect(s, fill, rect, border_radius=8)
                if chosen:
                    pygame.draw.rect(s, renderer.HIGHLIGHT, rect, width=2, border_radius=8)
                img = self.font.render(text, True, renderer.TEXT)
                s.blit(img, img.get_rect(center=rect.center))

        if self.mode != HVC:
            self._draw_seats()
        rect = self.start_rect()
        pygame.draw.rect(s, (70, 140, 90) if rect.collidepoint(mouse) else (60, 120, 80), rect, border_radius=10)
        img = self.font.render("Start (Enter)", True, renderer.TEXT)
        s.blit(img, img.get_rect(center=rect.center))
        hint = self.font_small.render("Esc: quit", True, renderer.TEXT_DIM)
        s.blit(hint, ((width - hint.get_width()) // 2, height - 50))

    def _draw_seats(self) -> None:
        """Show each player's start and goal before a local game begins."""
        x = (renderer.WINDOW_SIZE[0] - ROW_W) // 2
        four = self.mode == FOUR
        seats = [("Bottom", "Top"), ("Top", "Bottom")]
        if four:
            seats = [seats[0], ("Left", "Right"), seats[1], ("Right", "Left")]
        label = "Turn order   /   Clockwise" if four else "Turn order"
        self.screen.blit(self.font_small.render(label, True, renderer.TEXT), (x, 376))
        w = (ROW_W - 12 * (len(seats) - 1)) // len(seats)
        for p, (start, end) in enumerate(seats):
            box = pygame.Rect(x + p * (w + 12), 400, w, 98)
            pygame.draw.rect(self.screen, (40, 46, 57), box, border_radius=8)
            pygame.draw.circle(self.screen, renderer.PAWN_COLORS[p], (box.left + 22, 424), 8)
            self.screen.blit(self.font.render(f"Player {p + 1}", True, renderer.TEXT), (box.x + 40, 414))
            for j, text in enumerate((f"Start at {start.lower()}", f"Reach {end.lower()}")):
                self.screen.blit(self.font_small.render(text, True, renderer.TEXT_DIM),
                                 (box.left + 15, 444 + j * 22))

    def run(self) -> dict | None:
        """Show the menu until Start (returns the selection) or quit (returns None)."""
        clock = pygame.time.Clock()
        self.start = self.quit = False
        while not (self.start or self.quit):
            for event in pygame.event.get():
                self.handle_event(event)
            self.draw()
            pygame.display.flip()
            clock.tick(60)
        return None if self.quit else self.selection()


def run_menu() -> None:
    pygame.init()
    pygame.display.set_caption(TITLE)
    screen = pygame.display.set_mode(renderer.WINDOW_SIZE)
    menu = Menu(screen)
    try:
        while True:
            choice = menu.run()
            if choice is None:
                break
            result = GameController(screen=screen, **choice).run()
            if result == QUIT:
                break
            assert result == MENU
    finally:
        pygame.quit()
