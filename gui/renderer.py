"""Drawing only, no game logic: board, pawns, placed walls, wall preview on hover,
legal-move highlights, turn indicator, walls left per player, status messages."""

import pygame

from game.state import GameState


class Renderer:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen

    def draw(self, state: GameState, highlights=(), wall_preview=None, message: str = "") -> None:
        raise NotImplementedError

    def pixel_to_cell(self, pos: tuple[int, int]):
        raise NotImplementedError

    def pixel_to_wall(self, pos: tuple[int, int], orientation: str):
        raise NotImplementedError
