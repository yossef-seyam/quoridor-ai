"""Game loop: turns mouse/keyboard input into Moves, validates them with rules.is_legal,
and runs the AI on a worker thread with state.copy() so the window never freezes.

Controls (keep README and docs/DESIGN.md section 7 in sync):
    left click          move pawn (green cell) / place wall (groove)
    right click or W    toggle wall orientation
    U or Ctrl+Z         undo            Ctrl+Y   redo
    R                   reset           S / L    save / load (savegame.json)
    Esc                 back to the menu

The controller holds no rules of its own: legality comes from game.rules, and the
reason shown for an illegal wall comes from the same checks (wall_fits + has_path).
Input handling (`handle_event`) is separate from the pygame loop (`run`), so tests can
feed synthetic events without opening a window.
"""

from __future__ import annotations

import json
import queue
import threading
from pathlib import Path

import pygame

from ai.agents import make_agent
from ai.base_agent import Agent
from ai.search import fallback_move
from game import pathfinding, rules
from game.actions import HWALL, PAWN, VWALL, Move
from game.state import GameState
from gui import renderer
from gui.renderer import Renderer

HVH, HVC = "hvh", "hvc"
MENU, QUIT = "menu", "quit"
FPS = 60
SAVE_PATH = Path("savegame.json")

# Menu level name -> agent name for ai.agents.make_agent (DESIGN 5.1: Easy = greedy).
LEVEL_TO_AGENT = {"easy": "greedy", "medium": "medium", "hard": "hard"}


def player_label(p: int) -> str:
    """Players are 0/1 in code and "Player 1"/"Player 2" on screen."""
    return f"Player {p + 1}"


class GameController:
    def __init__(
        self,
        mode: str,
        ai_level: str | None = None,
        human_player: int = 0,
        screen: pygame.Surface | None = None,
        agent: Agent | None = None,
        save_path: Path | str = SAVE_PATH,
    ) -> None:
        if mode not in (HVH, HVC):
            raise ValueError(f"Unknown mode: {mode!r}")
        if mode == HVC and ai_level not in LEVEL_TO_AGENT and agent is None:
            raise ValueError(f"Unknown AI level: {ai_level!r}")
        self.mode = mode
        self.ai_level = ai_level
        self.human_player = human_player
        self.ai_player = 1 - human_player if mode == HVC else None
        # `agent` lets tests (and later experiments) inject any Agent.
        self.agent = agent or (make_agent(LEVEL_TO_AGENT[ai_level]) if mode == HVC else None)
        self.save_path = Path(save_path)

        self.screen = screen
        self.renderer = Renderer(screen) if screen is not None else None

        self.state = GameState()
        self.redo_stack: list[Move] = []
        self.orientation = HWALL
        self.mouse_pos: tuple[int, int] = (-1, -1)
        self.message = ""
        self.result: str | None = None   # set to MENU or QUIT to leave run()

        # AI worker. `generation` changes on reset/undo/load, so a stale answer is dropped.
        self.generation = 0
        self.ai_queue: queue.Queue = queue.Queue()
        self.ai_thread: threading.Thread | None = None
        self.ai_busy = False

        self.message = self._turn_message()

    # --- names and messages ------------------------------------------------------
    def player_names(self) -> tuple[str, str]:
        if self.mode == HVH:
            return player_label(0), player_label(1)
        names = ["", ""]
        names[self.human_player] = f"You ({player_label(self.human_player)})"
        level = (self.ai_level or self.agent.name).capitalize()
        names[self.ai_player] = f"Computer - {level}"
        return names[0], names[1]

    def subtitle(self) -> str:
        if self.mode == HVH:
            return "Human vs Human"
        return f"Human vs Computer ({(self.ai_level or self.agent.name).capitalize()})"

    def _turn_message(self) -> str:
        winner = self.state.winner()
        if winner is not None:
            return f"{self.player_names()[winner]} wins! Press R to play again."
        name = self.player_names()[self.state.current_player]
        if self.is_ai_turn():
            return f"{name} is thinking..."
        return f"{name}: move your pawn or place a wall."

    # --- turn helpers ------------------------------------------------------------------
    def is_ai_turn(self) -> bool:
        return (
            self.mode == HVC
            and not self.state.is_terminal()
            and self.state.current_player == self.ai_player
        )

    def is_human_turn(self) -> bool:
        return not self.state.is_terminal() and not self.is_ai_turn()

    def highlights(self) -> list[Move]:
        if not self.is_human_turn():
            return []
        return rules.legal_pawn_moves(self.state, self.state.current_player)

    def wall_preview(self) -> tuple[Move, bool] | None:
        """Ghost wall under the mouse, unless the mouse is on a green (movable) cell."""
        if not self.is_human_turn():
            return None
        if self._pawn_target(self.mouse_pos) is not None:
            return None
        wall = renderer.pixel_to_wall(self.mouse_pos, self.orientation)
        if wall is None:
            return None
        return wall, rules.is_legal(self.state, wall)

    def _pawn_target(self, pos) -> Move | None:
        cell = renderer.pixel_to_cell(pos)
        if cell is None:
            return None
        move = Move(PAWN, *cell)
        return move if move in self.highlights() else None

    def wall_error(self, wall: Move) -> str:
        """Why a wall is illegal, from the same checks rules.is_legal uses."""
        p = self.state.current_player
        if self.state.walls_left[p] <= 0:
            return "Invalid wall: you have no walls left."
        if not rules.wall_fits(self.state, wall):
            return "Invalid wall: it overlaps or crosses another wall."
        walls = self.state.h_walls if wall.kind == HWALL else self.state.v_walls
        walls.add((wall.row, wall.col))
        try:
            blocked = [q for q in (0, 1) if not pathfinding.has_path(self.state, q)]
        finally:
            walls.remove((wall.row, wall.col))
        if blocked:
            names = " and ".join(f"{player_label(q)}'s" for q in blocked)
            return f"Invalid wall: it blocks {names} path to the goal."
        return "Invalid wall."

    # --- playing moves -------------------------------------------------------------------
    def play(self, move: Move) -> bool:
        """Apply a move if legal. Returns False (and sets a message) if it is not."""
        if self.state.is_terminal():
            self.message = self._turn_message()
            return False
        if not rules.is_legal(self.state, move):
            if move.kind == PAWN:
                self.message = "Invalid move: you can't move your pawn there."
            else:
                self.message = self.wall_error(move)
            return False
        self.state.apply(move)
        self.redo_stack.clear()
        self.message = self._turn_message()
        return True

    def undo(self) -> None:
        """Undo one turn (HvH) or back to the human's previous turn (HvC)."""
        if not self.state.history:
            self.message = "Nothing to undo."
            return
        self._cancel_ai()
        self.redo_stack.append(self.state.history[-1][0])
        self.state.undo()
        if self.mode == HVC:
            # Keep undoing until it is the human's turn again (skips the AI reply).
            while self.state.current_player != self.human_player and self.state.history:
                self.redo_stack.append(self.state.history[-1][0])
                self.state.undo()
        self.message = "Move undone. " + self._turn_message()

    def redo(self) -> None:
        if not self.redo_stack:
            self.message = "Nothing to redo."
            return
        self._cancel_ai()
        move = self.redo_stack.pop()
        self.state.apply(move)
        if self.mode == HVC:
            # Redo the AI's reply too, so the human gets the move back.
            while self.redo_stack and self.state.current_player != self.human_player:
                self.state.apply(self.redo_stack.pop())
        self.message = "Move redone. " + self._turn_message()

    def reset(self) -> None:
        self._cancel_ai()
        self.state = GameState()
        self.redo_stack.clear()
        self.message = "New game. " + self._turn_message()

    def save(self) -> None:
        data = {"mode": self.mode, "ai_level": self.ai_level,
                "human_player": self.human_player, "state": self.state.to_dict()}
        try:
            self.save_path.write_text(json.dumps(data), encoding="utf-8")
        except OSError as exc:
            self.message = f"Could not save: {exc}"
            return
        self.message = f"Game saved to {self.save_path}."

    def load(self) -> None:
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
            state = GameState.from_dict(data["state"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.message = f"Could not load {self.save_path}: {exc}"
            return
        self._cancel_ai()
        self.state = state
        self.redo_stack.clear()
        self.message = "Game loaded. " + self._turn_message()

    # --- AI worker ---------------------------------------------------------------------
    def _cancel_ai(self) -> None:
        """Forget any running search. The thread finishes on its own; its answer is dropped."""
        self.generation += 1
        self.ai_busy = False

    def _start_ai(self) -> None:
        self.ai_busy = True
        generation = self.generation
        snapshot = self.state.copy()   # the worker never touches self.state
        agent = self.agent

        def work() -> None:
            note = ""
            try:
                move = agent.choose_move(snapshot)
            except NotImplementedError:
                # M5 hook: the Easy/Medium/Hard agents are filled in by M5 (ai/agents.py).
                # Until then the GUI stays playable with the greedy step from ai/search.py.
                move = fallback_move(snapshot)
                note = f"({agent.name} agent not implemented yet: greedy placeholder move.)"
            except Exception as exc:   # never let a crash in the AI kill the window
                move, note = None, f"AI error: {exc}"
            self.ai_queue.put((generation, move, note))

        self.ai_thread = threading.Thread(target=work, name="quoridor-ai", daemon=True)
        self.ai_thread.start()

    def update(self) -> None:
        """Called once per frame: start the AI on its turn and apply its answer when ready."""
        while True:
            try:
                generation, move, note = self.ai_queue.get_nowait()
            except queue.Empty:
                break
            if generation != self.generation:
                continue   # answer for a position that no longer exists
            self.ai_busy = False
            if move is None or not rules.is_legal(self.state, move):
                self.message = note or f"AI returned an illegal move: {move}"
                continue
            self.state.apply(move)
            self.redo_stack.clear()
            self.message = f"Computer played {move.to_notation()}. {self._turn_message()} {note}".strip()
        if self.is_ai_turn() and not self.ai_busy:
            self._start_ai()

    # --- input -------------------------------------------------------------------------
    def toggle_orientation(self) -> None:
        self.orientation = VWALL if self.orientation == HWALL else HWALL

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.result = QUIT
        elif event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.mouse_pos = event.pos
            if event.button == 1:
                self.click(event.pos)
            elif event.button == 3:
                self.toggle_orientation()
        elif event.type == pygame.KEYDOWN:
            self.key(event.key, getattr(event, "mod", 0))

    def click(self, pos: tuple[int, int]) -> None:
        if self.state.is_terminal():
            self.message = self._turn_message()
            return
        if self.is_ai_turn():
            self.message = "Please wait: the computer is thinking."
            return
        target = self._pawn_target(pos)
        if target is not None:
            self.play(target)
            return
        wall = renderer.pixel_to_wall(pos, self.orientation)
        if wall is not None:
            self.play(wall)
            return
        cell = renderer.pixel_to_cell(pos)
        if cell is not None:
            self.message = "Invalid move: you can't move your pawn there."

    def key(self, key: int, mod: int = 0) -> None:
        ctrl = bool(mod & pygame.KMOD_CTRL)
        if key == pygame.K_ESCAPE:
            self._cancel_ai()
            self.result = MENU
        elif ctrl and key == pygame.K_z:
            self.undo()
        elif ctrl and key == pygame.K_y:
            self.redo()
        elif key == pygame.K_u:
            self.undo()
        elif key == pygame.K_w:
            self.toggle_orientation()
        elif key == pygame.K_r:
            self.reset()
        elif key == pygame.K_s:
            self.save()
        elif key == pygame.K_l:
            self.load()

    # --- loop --------------------------------------------------------------------------
    def draw(self) -> None:
        last_move = self.state.history[-1][0] if self.state.history else None
        self.renderer.draw(
            self.state,
            highlights=self.highlights(),
            wall_preview=self.wall_preview(),
            message=self.message,
            player_names=self.player_names(),
            subtitle=self.subtitle(),
            thinking=self.ai_busy,
            orientation=self.orientation,
            last_move=last_move,
        )

    def run(self) -> str:
        """Play until Esc (returns "menu") or the window is closed (returns "quit")."""
        if self.screen is None:
            self.screen = pygame.display.set_mode(renderer.WINDOW_SIZE)
            self.renderer = Renderer(self.screen)
        clock = pygame.time.Clock()
        self.result = None
        while self.result is None:
            for event in pygame.event.get():
                self.handle_event(event)
            self.update()
            self.draw()
            pygame.display.flip()
            clock.tick(FPS)
        return self.result
