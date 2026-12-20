"""Every agent returns a legal move from several positions; random agent is reproducible with a seed."""

import time

import pytest

import config
from ai.agents import GreedyAgent, HardAgent, MediumAgent, RandomAgent, make_agent
from ai.base_agent import Agent
from game.actions import Move
from game.pathfinding import shortest_path_length
from game.rules import is_legal, legal_moves
from game.state import GameState


def opening():
    return GameState()


def middle_game():
    """Walls on both sides, pawns in the middle, player 1 to move."""
    state = GameState()
    state.pawns = [(4, 3), (3, 5)]
    state.h_walls = {(2, 2), (3, 4), (5, 5), (6, 3)}
    state.v_walls = {(2, 0), (3, 6), (4, 1)}
    state.walls_left = [6, 7]
    state.current_player = 1
    return state


def face_to_face():
    """Pawns touching on column 4: the next path cell is taken, a jump is needed."""
    state = GameState()
    state.pawns = [(4, 4), (3, 4)]
    return state


def no_walls_left():
    state = GameState()
    state.pawns = [(5, 2), (2, 6)]
    state.walls_left = [0, 0]
    return state


POSITIONS = [opening, middle_game, face_to_face, no_walls_left]
POSITION_IDS = ["opening", "middle", "face_to_face", "no_walls"]
FAST_AGENTS = [lambda: RandomAgent(seed=1), lambda: GreedyAgent(), lambda: GreedyAgent(seed=5),
               lambda: MediumAgent(depth=2), lambda: HardAgent(time_limit=0.3)]
FAST_IDS = ["random", "greedy", "greedy_seeded", "medium_d2", "hard_0.3s"]


def check(agent: Agent, state: GameState) -> Move:
    before = state.to_dict()
    move = agent.choose_move(state)
    assert state.to_dict() == before, "choose_move changed the state"
    assert is_legal(state, move)
    stats = agent.last_stats
    assert set(stats) >= {"nodes", "depth", "time"}
    assert stats["nodes"] >= 0 and stats["depth"] >= 0 and stats["time"] >= 0
    return move


@pytest.mark.parametrize("make_state", POSITIONS, ids=POSITION_IDS)
@pytest.mark.parametrize("make", FAST_AGENTS, ids=FAST_IDS)
def test_agents_return_legal_moves_and_keep_state(make, make_state):
    check(make(), make_state())


def test_make_agent_builds_every_level():
    for level, cls in (("random", RandomAgent), ("greedy", GreedyAgent),
                       ("medium", MediumAgent), ("hard", HardAgent)):
        agent = make_agent(level)
        assert isinstance(agent, cls) and agent.name == level
    assert make_agent("hard", time_limit=0.5).time_limit == 0.5
    with pytest.raises(ValueError):
        make_agent("expert")


def test_default_settings_follow_config():
    assert MediumAgent().depth == config.MEDIUM_DEPTH
    assert MediumAgent().weights == config.WEIGHTS
    hard = HardAgent()
    assert hard.time_limit == config.HARD_TIME_LIMIT and not hard.use_tt
    assert HardAgent(use_tt=True).name == "hard_tt"
    assert MediumAgent(weights={}).weights == {}      # an explicit empty dict is kept


def test_random_agent_is_reproducible_with_a_seed():
    def sequence(seed):
        agent, state, moves = RandomAgent(seed=seed), GameState(), []
        for _ in range(12):
            move = agent.choose_move(state)
            moves.append(move)
            state.apply(move)
        return moves

    assert sequence(7) == sequence(7)
    assert sequence(7) != sequence(8)


def test_random_agent_uses_walls_and_pawn_moves():
    agent, state = RandomAgent(seed=3), GameState()
    kinds = {agent.choose_move(state).kind for _ in range(300)}
    assert "P" in kinds and kinds & {"H", "V"}
    assert all(agent.choose_move(state) in legal_moves(state) for _ in range(5))


def test_greedy_steps_along_shortest_path():
    assert GreedyAgent().choose_move(GameState()) == Move("P", 7, 4)
    state = GameState()
    state.current_player = 1
    assert GreedyAgent().choose_move(state) == Move("P", 1, 4)


def test_greedy_jumps_over_opponent_in_the_way():
    assert GreedyAgent().choose_move(face_to_face()) == Move("P", 2, 4)


def test_greedy_goes_around_a_wall():
    state = GameState()
    state.h_walls = {(7, 3)}                   # blocks (8,3)-(7,3) and (8,4)-(7,4)
    move = GreedyAgent().choose_move(state)
    assert move in (Move("P", 8, 5), Move("P", 8, 3))
    assert GreedyAgent().choose_move(state) == move    # deterministic without a seed


def test_greedy_never_places_walls():
    agent, state = GreedyAgent(seed=1), middle_game()
    for _ in range(6):
        move = agent.choose_move(state)
        assert move.kind == "P"
        state.apply(move)


def test_greedy_tie_break_is_seeded():
    """Opponent on the goal row in front: both diagonal jumps win at once (a tie)."""
    state = GameState()
    state.pawns = [(1, 4), (0, 4)]
    picks = {GreedyAgent(seed=s).choose_move(state) for s in range(20)}
    assert picks == {Move("P", 0, 3), Move("P", 0, 5)}
    assert GreedyAgent(seed=4).choose_move(state) == GreedyAgent(seed=4).choose_move(state)
    assert GreedyAgent().choose_move(state) == GreedyAgent().choose_move(state)


def test_search_agents_take_an_immediate_win():
    state = GameState()
    state.pawns = [(1, 4), (6, 0)]
    for agent in (MediumAgent(depth=2), HardAgent(time_limit=0.5)):
        assert agent.choose_move(state).row == 0


def test_search_agents_block_an_opponent_about_to_win():
    """Player 1 is one step from row 8 and player 0 far away: a wall is the only defence."""
    state = GameState()
    state.pawns = [(8, 0), (7, 8)]
    move = HardAgent(time_limit=0.5).choose_move(state)
    assert move.kind in ("H", "V")
    state.apply(move)
    assert shortest_path_length(state, 1) > 1


def test_medium_reports_full_depth_and_nodes():
    agent = MediumAgent(depth=2)
    agent.choose_move(middle_game())
    assert agent.last_stats["depth"] == 2
    assert agent.last_stats["nodes"] > 1


@pytest.mark.slow
def test_medium_default_depth_from_opening():
    agent = MediumAgent()
    check(agent, GameState())
    assert agent.last_stats["depth"] == config.MEDIUM_DEPTH


@pytest.mark.slow
@pytest.mark.parametrize("make_state", POSITIONS, ids=POSITION_IDS)
def test_hard_respects_time_limit(make_state):
    agent = HardAgent()
    start = time.perf_counter()
    check(agent, make_state())
    assert time.perf_counter() - start < config.HARD_TIME_LIMIT
    assert agent.last_stats["time"] < config.HARD_TIME_LIMIT
    assert agent.last_stats["depth"] >= 1


def test_medium_refuses_a_finished_game():
    state = GameState()
    state.pawns = [(0, 4), (5, 5)]           # player 0 already won
    state.current_player = 1
    with pytest.raises(ValueError, match="game is over"):
        MediumAgent(depth=1).choose_move(state)
