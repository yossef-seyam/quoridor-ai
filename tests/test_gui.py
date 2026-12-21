"""GUI tests that run without a window (SDL dummy video driver): board geometry,
drawing smoke tests, and controller/menu logic driven by synthetic pygame events."""

import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest

pygame = pytest.importorskip("pygame")

from ai.base_agent import Agent  # noqa: E402
from game.actions import HWALL, PAWN, VWALL, Move  # noqa: E402
from game.state import GameState  # noqa: E402
from gui import renderer  # noqa: E402
from gui.controller import HVC, HVH, MENU, QUIT, GameController  # noqa: E402
from gui.menu import Menu  # noqa: E402
from gui.renderer import (  # noqa: E402
    CELL, GAP, MARGIN, STEP, Renderer, cell_rect, pixel_to_cell, pixel_to_wall, wall_rect,
)


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def screen():
    return pygame.Surface(renderer.WINDOW_SIZE)


def anchor_center(r, c):
    """Pixel at the groove crossing of wall anchor (r, c)."""
    return MARGIN + c * STEP + CELL + GAP // 2, MARGIN + r * STEP + CELL + GAP // 2


def click(ctrl, pos, button=1):
    ctrl.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))


def press(ctrl, key, mod=0):
    ctrl.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod))


def wait_for_ai(ctrl, timeout=5.0):
    end = time.time() + timeout
    ctrl.update()
    while ctrl.ai_busy and time.time() < end:
        time.sleep(0.01)
        ctrl.update()
    assert not ctrl.ai_busy, "AI did not answer in time"


class FixedAgent(Agent):
    """Plays the first legal pawn move, optionally after a delay."""
    name = "fixed"

    def __init__(self, delay=0.0):
        super().__init__()
        self.delay = delay

    def choose_move(self, state):
        from game.rules import legal_pawn_moves
        time.sleep(self.delay)
        return legal_pawn_moves(state, state.current_player)[0]


class BrokenAgent(Agent):
    """An agent that crashes, to check the GUI survives it."""
    name = "broken"

    def choose_move(self, state):
        raise RuntimeError("boom")


# --- geometry -------------------------------------------------------------------
def test_window_fits_a_laptop_screen():
    w, h = renderer.WINDOW_SIZE
    assert w <= 1280 and h <= 720


def test_pixel_to_cell_round_trip_all_cells():
    for r in range(9):
        for c in range(9):
            rect = cell_rect((r, c))
            assert pixel_to_cell(rect.center) == (r, c)
            assert pixel_to_cell(rect.topleft) == (r, c)
            assert pixel_to_cell((rect.right - 1, rect.bottom - 1)) == (r, c)


def test_pixel_to_cell_none_on_grooves_and_outside():
    assert pixel_to_cell(anchor_center(3, 3)) is None
    assert pixel_to_cell((5, 5)) is None
    assert pixel_to_cell(renderer.WINDOW_SIZE) is None
    assert pixel_to_cell((renderer.PANEL_X + 10, 100)) is None


@pytest.mark.parametrize("kind", [HWALL, VWALL])
def test_pixel_to_wall_at_every_anchor(kind):
    for r in range(8):
        for c in range(8):
            assert pixel_to_wall(anchor_center(r, c), kind) == Move(kind, r, c)


def test_pixel_to_wall_inside_groove_between_cells():
    # Horizontal groove under cell (2, 5), left half of the cell: nearest crossing is (2, 4).
    x = cell_rect((2, 5)).x + 5
    y = cell_rect((2, 5)).bottom + GAP // 2
    assert pixel_to_wall((x, y), HWALL) == Move(HWALL, 2, 4)
    # Right half: crossing (2, 5).
    x = cell_rect((2, 5)).right - 5
    assert pixel_to_wall((x, y), HWALL) == Move(HWALL, 2, 5)


def test_pixel_to_wall_clamps_at_board_edge():
    # Groove right of column 0, next to the top edge: anchor row clamps to 0.
    x = cell_rect((0, 0)).right + GAP // 2
    y = cell_rect((0, 0)).y + 3
    assert pixel_to_wall((x, y), VWALL) == Move(VWALL, 0, 0)
    # Groove under the last column, far right: anchor column clamps to 7.
    x = cell_rect((7, 8)).right - 3
    y = cell_rect((7, 8)).bottom + GAP // 2
    assert pixel_to_wall((x, y), HWALL) == Move(HWALL, 7, 7)


def test_pixel_to_wall_none_in_cell_middle_and_outside():
    assert pixel_to_wall(cell_rect((4, 4)).center, HWALL) is None
    assert pixel_to_wall((5, 5), VWALL) is None
    assert pixel_to_wall((renderer.PANEL_X + 50, 300), HWALL) is None
    with pytest.raises(ValueError):
        pixel_to_wall(anchor_center(0, 0), PAWN)


def test_wall_rect_covers_two_cells_of_groove():
    h = wall_rect(Move(HWALL, 0, 0))
    assert h.width == 2 * CELL + GAP and h.height == GAP
    assert h.left == cell_rect((0, 0)).left and h.right == cell_rect((0, 1)).right
    v = wall_rect(Move(VWALL, 0, 0))
    assert v.height == 2 * CELL + GAP and v.width == GAP
    assert v.top == cell_rect((0, 0)).top and v.bottom == cell_rect((1, 0)).bottom
    for kind in (HWALL, VWALL):
        assert wall_rect(Move(kind, 3, 3)).collidepoint(anchor_center(3, 3))


# --- drawing --------------------------------------------------------------------
def test_renderer_draws_a_busy_position(screen):
    state = GameState()
    state.apply(Move(HWALL, 3, 3))
    state.apply(Move(VWALL, 5, 2))
    state.apply(Move(PAWN, 7, 4))
    r = Renderer(screen)
    r.draw(state, highlights=[Move(PAWN, 6, 4), (7, 3)], wall_preview=(Move(HWALL, 0, 0), False),
           message="A long message " * 10, thinking=True, orientation=VWALL,
           last_move=Move(PAWN, 7, 4))
    # The placed wall is painted in the wall colour.
    assert screen.get_at(anchor_center(3, 3))[:3] == renderer.WALL_COLOR
    # Player 0's pawn is drawn at its cell.
    assert screen.get_at(cell_rect((7, 4)).center)[:3] == renderer.PAWN_COLORS[0]


def test_renderer_draws_winner(screen):
    state = GameState()
    state.pawns[0] = (0, 4)
    Renderer(screen).draw(state, message="Player 1 wins!")


def test_controller_draw_smoke(screen):
    ctrl = GameController(HVH, screen=screen)
    ctrl.mouse_pos = anchor_center(4, 4)
    ctrl.draw()


# --- controller: human vs human ----------------------------------------------
def test_click_highlighted_cell_moves_pawn(screen):
    ctrl = GameController(HVH, screen=screen)
    assert Move(PAWN, 7, 4) in ctrl.highlights()
    click(ctrl, cell_rect((7, 4)).center)
    assert ctrl.state.pawns[0] == (7, 4)
    assert ctrl.state.current_player == 1
    assert "Player 2" in ctrl.message


def test_click_unreachable_cell_is_rejected(screen):
    ctrl = GameController(HVH, screen=screen)
    click(ctrl, cell_rect((4, 4)).center)
    assert ctrl.state.pawns[0] == (8, 4)
    assert ctrl.state.current_player == 0
    assert ctrl.message.startswith("Invalid move")


def test_click_groove_places_wall_and_right_click_rotates(screen):
    ctrl = GameController(HVH, screen=screen)
    click(ctrl, (0, 0), button=3)
    assert ctrl.orientation == VWALL
    click(ctrl, anchor_center(2, 2))
    assert (2, 2) in ctrl.state.v_walls
    assert ctrl.state.walls_left[0] == 9
    press(ctrl, pygame.K_w)
    assert ctrl.orientation == HWALL


def test_overlapping_wall_message(screen):
    ctrl = GameController(HVH, screen=screen)
    click(ctrl, anchor_center(2, 2))          # H(2,2)
    click(ctrl, anchor_center(2, 3))          # H(2,3) overlaps
    assert (2, 3) not in ctrl.state.h_walls
    assert "overlaps or crosses" in ctrl.message
    assert ctrl.state.current_player == 1


def test_blocking_wall_names_the_player(screen):
    ctrl = GameController(HVH, screen=screen)
    # Player 2's pawn sits at (0, 4). V(0,3) and V(0,4) close the corridor (0,4)-(1,4)
    # on both sides, so H(1,4) under it would seal Player 2 in.
    ctrl.state.v_walls.update({(0, 3), (0, 4)})
    ctrl.state.walls_left = [8, 8]
    wall = Move(HWALL, 1, 4)
    ctrl.mouse_pos = anchor_center(1, 4)
    assert ctrl.wall_preview() == (wall, False)
    click(ctrl, anchor_center(1, 4))
    assert ctrl.message == "Invalid wall: it blocks Player 2's path to the goal."
    assert (1, 4) not in ctrl.state.h_walls
    assert ctrl.state.current_player == 0
    # A legal wall shows a green preview.
    ctrl.mouse_pos = anchor_center(5, 5)
    assert ctrl.wall_preview() == (Move(HWALL, 5, 5), True)


def test_no_walls_left_message(screen):
    ctrl = GameController(HVH, screen=screen)
    ctrl.state.walls_left[0] = 0
    click(ctrl, anchor_center(4, 4))
    assert ctrl.message == "Invalid wall: you have no walls left."
    assert not ctrl.state.h_walls


def test_wall_preview_hidden_over_green_cell(screen):
    ctrl = GameController(HVH, screen=screen)
    ctrl.mouse_pos = cell_rect((7, 4)).center
    assert ctrl.wall_preview() is None
    # Edge of a green cell next to a groove still moves the pawn (pawn wins over wall).
    rect = cell_rect((7, 4))
    click(ctrl, (rect.centerx, rect.top + 2))
    assert ctrl.state.pawns[0] == (7, 4)


@pytest.mark.parametrize("key,mod", [(pygame.K_u, 0), (pygame.K_z, pygame.KMOD_LCTRL)])
def test_undo_keys(screen, key, mod):
    ctrl = GameController(HVH, screen=screen)
    click(ctrl, cell_rect((7, 4)).center)
    press(ctrl, key, mod)
    assert ctrl.state.pawns[0] == (8, 4)
    assert ctrl.state.current_player == 0
    press(ctrl, pygame.K_y, pygame.KMOD_RCTRL)
    assert ctrl.state.pawns[0] == (7, 4)
    assert ctrl.state.current_player == 1


def test_undo_redo_empty_and_new_move_clears_redo(screen):
    ctrl = GameController(HVH, screen=screen)
    press(ctrl, pygame.K_u)
    assert ctrl.message == "Nothing to undo."
    click(ctrl, cell_rect((7, 4)).center)
    press(ctrl, pygame.K_u)
    click(ctrl, cell_rect((8, 3)).center)
    press(ctrl, pygame.K_y, pygame.KMOD_CTRL)
    assert ctrl.message == "Nothing to redo."
    assert ctrl.state.pawns[0] == (8, 3)


def test_plain_z_and_y_do_nothing(screen):
    ctrl = GameController(HVH, screen=screen)
    click(ctrl, cell_rect((7, 4)).center)
    press(ctrl, pygame.K_z)
    assert ctrl.state.pawns[0] == (7, 4)


def test_reset_and_escape(screen):
    ctrl = GameController(HVH, screen=screen)
    click(ctrl, cell_rect((7, 4)).center)
    press(ctrl, pygame.K_r)
    assert ctrl.state.to_dict() == GameState().to_dict()
    assert ctrl.result is None
    press(ctrl, pygame.K_ESCAPE)
    assert ctrl.result == MENU
    ctrl.handle_event(pygame.event.Event(pygame.QUIT))
    assert ctrl.result == QUIT


def test_winner_announced_and_input_blocked(screen):
    ctrl = GameController(HVH, screen=screen)
    ctrl.state.pawns = [(1, 0), (5, 8)]
    click(ctrl, cell_rect((0, 0)).center)
    assert ctrl.state.winner() == 0
    assert "Player 1 wins!" in ctrl.message
    assert ctrl.highlights() == []
    click(ctrl, anchor_center(4, 4))
    assert not ctrl.state.h_walls


def test_save_and_load(screen, tmp_path):
    path = tmp_path / "save.json"
    ctrl = GameController(HVH, screen=screen, save_path=path)
    click(ctrl, anchor_center(3, 3))
    click(ctrl, cell_rect((1, 4)).center)
    snapshot = ctrl.state.to_dict()
    press(ctrl, pygame.K_s)
    assert path.exists()
    press(ctrl, pygame.K_r)
    press(ctrl, pygame.K_l)
    assert ctrl.state.to_dict() == snapshot
    press(ctrl, pygame.K_u)                       # history survives the round trip
    assert ctrl.state.pawns[1] == (0, 4)


def test_load_missing_file_keeps_game(screen, tmp_path):
    ctrl = GameController(HVH, screen=screen, save_path=tmp_path / "missing.json")
    click(ctrl, cell_rect((7, 4)).center)
    press(ctrl, pygame.K_l)
    assert ctrl.message.startswith("Could not load")
    assert ctrl.state.pawns[0] == (7, 4)


def test_bad_arguments():
    with pytest.raises(ValueError):
        GameController("xyz")
    with pytest.raises(ValueError):
        GameController(HVC, ai_level="impossible")


# --- controller: human vs computer -----------------------------------------
def test_ai_replies_on_worker_thread(screen):
    ctrl = GameController(HVC, ai_level="easy", human_player=0, screen=screen, agent=FixedAgent())
    click(ctrl, cell_rect((7, 4)).center)
    assert ctrl.is_ai_turn()
    assert ctrl.highlights() == []
    wait_for_ai(ctrl)
    assert ctrl.state.current_player == 0
    assert len(ctrl.state.history) == 2
    assert ctrl.message.startswith("Computer played")


def test_ai_moves_first_when_human_is_player_2(screen):
    ctrl = GameController(HVC, ai_level="easy", human_player=1, screen=screen, agent=FixedAgent())
    names = ctrl.player_names()
    assert names[1].startswith("You") and names[0].startswith("Computer")
    wait_for_ai(ctrl)
    assert ctrl.state.current_player == 1
    assert len(ctrl.state.history) == 1


def test_clicks_ignored_while_ai_thinks(screen):
    ctrl = GameController(HVC, ai_level="easy", human_player=1, screen=screen,
                          agent=FixedAgent(delay=0.2))
    ctrl.update()
    assert ctrl.ai_busy
    click(ctrl, anchor_center(4, 4))
    assert not ctrl.state.h_walls
    assert "thinking" in ctrl.message
    wait_for_ai(ctrl)


def test_stale_ai_answer_dropped_after_reset(screen):
    ctrl = GameController(HVC, ai_level="easy", human_player=1, screen=screen,
                          agent=FixedAgent(delay=0.15))
    ctrl.update()                    # AI starts thinking about the opening
    press(ctrl, pygame.K_r)          # reset while it thinks
    first_thread = ctrl.ai_thread
    first_thread.join(1)
    ctrl.update()                    # old answer arrives but is discarded; new search starts
    wait_for_ai(ctrl)
    assert len(ctrl.state.history) == 1


def test_undo_in_hvc_goes_back_to_human_turn(screen):
    ctrl = GameController(HVC, ai_level="easy", human_player=0, screen=screen, agent=FixedAgent())
    click(ctrl, cell_rect((7, 4)).center)
    wait_for_ai(ctrl)
    press(ctrl, pygame.K_u)
    assert ctrl.state.history == []
    assert ctrl.state.current_player == 0
    press(ctrl, pygame.K_y, pygame.KMOD_CTRL)
    assert len(ctrl.state.history) == 2
    assert ctrl.state.current_player == 0


def test_crashing_agent_falls_back_to_greedy_move(screen):
    ctrl = GameController(HVC, ai_level="hard", human_player=1, screen=screen, agent=BrokenAgent())
    wait_for_ai(ctrl)
    assert ctrl.state.pawns[0] == (7, 4)          # greedy step toward row 0
    assert "AI error" in ctrl.message and "boom" in ctrl.message


@pytest.mark.parametrize("level", [
    "easy",
    pytest.param("medium", marks=pytest.mark.slow),
    pytest.param("hard", marks=pytest.mark.slow),
])
def test_real_agent_answers_in_the_gui(screen, level):
    ctrl = GameController(HVC, ai_level=level, human_player=1, screen=screen)
    wait_for_ai(ctrl, timeout=20.0)
    assert len(ctrl.state.history) == 1
    assert ctrl.state.current_player == 1          # the human's turn now
    assert ctrl.message.startswith("Computer played")
    assert "AI error" not in ctrl.message


def test_level_names_map_to_agents():
    for level, name in (("easy", "greedy"), ("medium", "medium"), ("hard", "hard")):
        ctrl = GameController(HVC, ai_level=level)
        assert ctrl.agent.name == name


# --- menu -----------------------------------------------------------------------
def _button(menu, row, value):
    for name, _, _, buttons in menu.rows():
        if name == row:
            for v, _, rect in buttons:
                if v == value:
                    return rect.center
    raise KeyError((row, value))


def test_menu_selection_and_start(screen):
    menu = Menu(screen)
    menu.click(_button(menu, "mode", HVC))
    menu.click(_button(menu, "level", "hard"))
    menu.click(_button(menu, "side", 1))
    assert menu.selection() == {"mode": HVC, "ai_level": "hard", "human_player": 1}
    menu.draw()
    menu.click(menu.start_rect().center)
    assert menu.start


def test_menu_hvh_ignores_level_and_side(screen):
    menu = Menu(screen)
    menu.click(_button(menu, "mode", HVH))
    menu.click(_button(menu, "level", "medium"))   # dimmed: no effect
    assert menu.level == "easy"
    assert menu.selection() == {"mode": HVH, "ai_level": None, "human_player": 0}
    menu.draw()


def test_menu_keys(screen):
    menu = Menu(screen)
    menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
    assert menu.start
    menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
    assert menu.quit


def test_menu_selection_builds_a_controller(screen):
    menu = Menu(screen)
    ctrl = GameController(screen=screen, **menu.selection())
    assert ctrl.mode == HVC and ctrl.ai_level == "easy" and ctrl.human_player == 0


# Bonus modes use real clicks, the same menu-to-controller path and the same
# window dimensions as the standard game.
@pytest.mark.parametrize("size", [7, 9, 11])
@pytest.mark.parametrize("mode", [HVC, HVH, "four"])
def test_custom_menu_and_board_geometry(screen, size, mode):
    menu = Menu(screen)
    menu.click(_button(menu, "mode", mode))
    menu.click(_button(menu, "size", size))
    menu.click(_button(menu, "walls_per_player", 15))
    menu.click(_button(menu, "walls_per_player", "minus"))
    menu.draw()
    ctrl = GameController(screen=screen, **menu.selection())
    ctrl.draw()
    state = ctrl.state
    assert state.size == size and state.walls_left == [14] * (4 if mode == "four" else 2)
    for r in range(size):
        for c in range(size):
            rect = cell_rect((r, c), size)
            assert rect.right < renderer.PANEL_X
            assert ctrl.renderer.pixel_to_cell(rect.center) == (r, c)
            assert ctrl.renderer.pixel_to_wall(rect.center, HWALL) is None
            if r == size - 1 or c == size - 1:
                continue
            for kind in (HWALL, VWALL):
                wall = Move(kind, r, c)
                center = wall_rect(wall, size).center
                assert ctrl.renderer.pixel_to_cell(center) is None
                assert ctrl.renderer.pixel_to_wall(center, kind) == wall
    last = Move(HWALL, size - 2, size - 2)
    ctrl.mouse_pos = wall_rect(last, size).center
    assert ctrl.wall_preview() == (last, True)
    click(ctrl, ctrl.mouse_pos)
    assert state.walls_left[0] == 13
    assert (size - 2, size - 2) in state.h_walls
    # Once played, the same groove gives an invalid red preview to the next
    # human. Move the pointer away before sampling the permanent wall colour.
    assert ctrl.wall_preview() == (None if mode == HVC else (last, False))
    anchor = ctrl.mouse_pos
    ctrl.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0)))
    ctrl.draw()
    assert screen.get_at(anchor)[:3] == renderer.WALL_COLOR
    ctrl.reset()
    assert ctrl.state.size == size and ctrl.state.walls_left == [14] * state.num_players
    assert not ctrl.state.history


def test_four_player_menu_defaults_and_wall_limits(screen):
    menu = Menu(screen)
    menu.click(_button(menu, "mode", "four"))
    ctrl = GameController(**menu.selection())
    assert ctrl.state.walls_left == [5] * 4 and ctrl.agent is None
    for _ in range(30):
        menu.click(_button(menu, "walls_per_player", "plus"))
    assert menu.walls_per_player == 20
    menu.click(_button(menu, "mode", HVC))
    assert menu.walls_per_player == 10
    menu.click(_button(menu, "mode", "four"))
    assert menu.walls_per_player == 20
    for _ in range(30):
        menu.click(_button(menu, "walls_per_player", "minus"))
    ctrl = GameController(screen=screen, **menu.selection())
    assert ctrl.state.walls_left == [0] * 4
    click(ctrl, anchor_center(0, 0))
    assert "no walls left" in ctrl.message
    assert ctrl.state.current_player == 0


def test_four_player_history_and_cross_mode_load(screen, tmp_path):
    path = tmp_path / "game.json"
    ctrl = GameController("four", size=11, walls_per_player=8, screen=screen, save_path=path)
    snapshots = [ctrl.state.to_dict()]
    for p, target in enumerate([(9, 5), (5, 1), (1, 5), (5, 9)]):
        assert ctrl.state.current_player == p
        click(ctrl, cell_rect(target, 11).center)
        assert ctrl.state.pawns[p] == target
        ctrl.draw()
        snapshots.append(ctrl.state.to_dict())
    press(ctrl, pygame.K_w)
    click(ctrl, wall_rect(Move(VWALL, 9, 9), 11).center)
    snapshots.append(ctrl.state.to_dict())
    assert ctrl.state.walls_left == [7, 8, 8, 8]
    ctrl.save()
    loaded = GameController(HVC, "easy", screen=screen, save_path=path)
    loaded.load()
    loaded.draw()
    assert loaded.mode == "four" and loaded.agent is None
    assert loaded.orientation == VWALL and loaded.renderer.size == 11
    assert loaded.state.to_dict() == snapshots[-1]
    for expected in reversed(snapshots[:-1]):
        loaded.undo()
        assert loaded.state.to_dict() == expected
    for expected in snapshots[1:]:
        loaded.redo()
        assert loaded.state.to_dict() == expected
    loaded.reset()
    assert loaded.state.to_dict() == snapshots[0]


def test_legacy_two_player_save_loads_inside_four_player_game(screen, tmp_path):
    import json

    path = tmp_path / "game.json"
    old = {"mode": HVC, "human_player": 1, "ai_level": "easy",
           "state": {"size": 9, "pawns": [[8, 4], [0, 4]], "walls_left": [10, 10],
                     "h_walls": [], "v_walls": [], "current_player": 0, "history": []}}
    path.write_text(json.dumps(old), encoding="utf-8")
    ctrl = GameController("four", size=7, screen=screen, save_path=path)
    ctrl.load()
    assert ctrl.mode == HVC and ctrl.ai_level == "easy" and ctrl.ai_player == 0
    assert ctrl.state.size == 9 and ctrl.human_player == 1
    wait_for_ai(ctrl)
    assert ctrl.state.pawns[0] == (7, 4)
    assert ctrl.message.startswith("Computer played e2")
    before = ctrl.state.to_dict()
    old["mode"] = "four"  # a broken file must not partially replace the game
    path.write_text(json.dumps(old), encoding="utf-8")
    ctrl.load()
    assert "Could not load" in ctrl.message
    assert ctrl.state.to_dict() == before and ctrl.mode == HVC


@pytest.mark.parametrize("size", [7, 11])
def test_custom_ai_coordinates_and_stale_worker(screen, tmp_path, size):
    path = tmp_path / "game.json"
    GameController("four", screen=screen, save_path=path).save()
    ctrl = GameController(HVC, "easy", human_player=1, size=size, screen=screen, save_path=path)
    wait_for_ai(ctrl)
    assert f"{chr(97 + size // 2)}2" in ctrl.message
    ctrl.reset()
    ctrl.agent = FixedAgent(delay=0.05)
    ctrl.update()
    ctrl.load()
    ctrl.ai_thread.join(2)
    ctrl.update()
    assert ctrl.state.num_players == 4 and not ctrl.ai_busy
    assert not ctrl.state.history and ctrl.state.current_player == 0


@pytest.mark.parametrize("stock", [0, 1])
def test_corridor_only_skips_a_seat_with_no_legal_action(screen, tmp_path, stock):
    ctrl = GameController("four", size=7, walls_per_player=2, screen=screen,
                          save_path=tmp_path / "game.json")
    # P1's sole exit is a narrow tunnel occupied by two other pawns.
    state = ctrl.state
    state.pawns = [(6, 3), (5, 3), (4, 3), (3, 6)]
    state.v_walls.update({(5, 2), (5, 3)})
    state.walls_left = [stock, 2, 2, 2]
    state.current_player = 3
    before = state.to_dict()
    assert ctrl.play(Move(PAWN, 3, 5))
    assert state.current_player == (1 if stock == 0 else 0)
    assert ("No moves" in ctrl.message) == (stock == 0)
    after = state.to_dict()
    ctrl.save()
    ctrl.load()
    ctrl.undo()
    assert ctrl.state.to_dict() == before
    ctrl.redo()
    assert ctrl.state.to_dict() == after
