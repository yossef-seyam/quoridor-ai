"""Game loop: turns mouse/keyboard input into Moves, validates them with rules.is_legal,
and runs the AI on a worker thread with state.copy() so the window never freezes.

Controls (keep README in sync): left click = move pawn / place wall, right click or W =
toggle wall orientation, R = reset, U = undo (bonus), Esc = back to menu."""


class GameController:
    def __init__(self, mode: str, ai_level: str | None = None, human_player: int = 0) -> None:
        raise NotImplementedError

    def run(self) -> None:
        raise NotImplementedError
