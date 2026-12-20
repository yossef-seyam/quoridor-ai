"""Start menu: choose mode (HvH / HvC), AI level (Easy / Medium / Hard) and which side the human plays.

One screen with three rows of buttons and a Start button. The level and side rows only
matter in Human vs Computer and are dimmed otherwise. Keyboard: Enter starts, Esc quits.
`run_menu` loops menu -> game -> menu until the window is closed.
"""

from __future__ import annotations

import pygame

from gui import renderer
from gui.controller import HVC, HVH, MENU, QUIT, GameController

TITLE = "Quoridor"

# (value, label) for each row of buttons.
MODES = [(HVH, "Human vs Human"), (HVC, "Human vs Computer")]
LEVELS = [("easy", "Easy"), ("medium", "Medium"), ("hard", "Hard")]
SIDES = [(0, "Player 1 (red, moves first)"), (1, "Player 2 (blue)")]

BUTTON_H = 46
ROW_W = 640


class Menu:
    """Menu state and layout. Separate from the loop so tests can click it headlessly."""

    def __init__(self, screen: pygame.Surface | None = None) -> None:
        self.screen = screen
        self.mode = HVC
        self.level = "easy"
        self.side = 0
        self.start = False
        self.quit = False
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_title = pygame.font.Font(None, 72)
        self.font = pygame.font.Font(None, 30)
        self.font_small = pygame.font.Font(None, 24)

    # --- layout ------------------------------------------------------------------
    def rows(self):
        """[(row_name, row_label, y, [(value, label, rect), ...]), ...]"""
        width, _ = renderer.WINDOW_SIZE
        x0 = (width - ROW_W) // 2
        layout = []
        for i, (name, label, options) in enumerate(
            (("mode", "Mode", MODES), ("level", "Computer level", LEVELS), ("side", "You play as", SIDES))
        ):
            y = 190 + i * 110
            w = (ROW_W - 12 * (len(options) - 1)) // len(options)
            buttons = [(value, text, pygame.Rect(x0 + j * (w + 12), y + 30, w, BUTTON_H))
                       for j, (value, text) in enumerate(options)]
            layout.append((name, label, y, buttons))
        return layout

    def start_rect(self) -> pygame.Rect:
        width, _ = renderer.WINDOW_SIZE
        return pygame.Rect((width - 240) // 2, 540, 240, 56)

    def enabled(self, row: str) -> bool:
        return row == "mode" or self.mode == HVC

    def selection(self) -> dict:
        """Arguments for GameController."""
        if self.mode == HVH:
            return {"mode": HVH, "ai_level": None, "human_player": 0}
        return {"mode": HVC, "ai_level": self.level, "human_player": self.side}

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
                    setattr(self, name, value)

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
        s.blit(title, ((width - title.get_width()) // 2, 70))
        sub = self.font_small.render("CSE472s - Classical AI term project", True, renderer.TEXT_DIM)
        s.blit(sub, ((width - sub.get_width()) // 2, 130))
        mouse = pygame.mouse.get_pos() if pygame.display.get_init() else (-1, -1)

        for name, label, y, buttons in self.rows():
            on = self.enabled(name)
            color = renderer.TEXT if on else (90, 94, 104)
            s.blit(self.font_small.render(label, True, color), (buttons[0][2].x, y))
            for value, text, rect in buttons:
                chosen = getattr(self, name) == value
                fill = (44, 50, 62)
                if on and chosen:
                    fill = (70, 120, 90)
                elif on and rect.collidepoint(mouse):
                    fill = (60, 66, 80)
                pygame.draw.rect(s, fill, rect, border_radius=8)
                if on and chosen:
                    pygame.draw.rect(s, renderer.HIGHLIGHT, rect, width=2, border_radius=8)
                img = self.font.render(text, True, color)
                s.blit(img, img.get_rect(center=rect.center))

        rect = self.start_rect()
        pygame.draw.rect(s, (70, 140, 90) if rect.collidepoint(mouse) else (60, 120, 80), rect, border_radius=10)
        img = self.font.render("Start (Enter)", True, renderer.TEXT)
        s.blit(img, img.get_rect(center=rect.center))
        hint = self.font_small.render("Esc: quit", True, renderer.TEXT_DIM)
        s.blit(hint, ((width - hint.get_width()) // 2, height - 50))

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
