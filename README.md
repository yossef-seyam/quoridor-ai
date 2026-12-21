# Quoridor with Classical AI

CSE472s Artificial Intelligence, Fall 2026 term project (Ain Shams University, Faculty of Engineering).

Play locally with two or four people, or play against one of three computer opponents in Pygame.
**Easy** (greedy shortest path), **Medium** (minimax, depth 3) and **Hard** (alpha-beta + iterative deepening, 2 s per move).

> Status: in development. Design and team conventions: [docs/DESIGN.md](docs/DESIGN.md).

## Installation

The whole team uses **Python 3.12** in a local virtual environment managed by [uv](https://docs.astral.sh/uv/), so everyone runs the same versions. uv downloads Python 3.12 by itself if you don't have it.

```powershell
git clone https://github.com/yossef-seyam/quoridor-ai.git
cd quoridor-ai
py -m pip install uv                    # once per machine
py -m uv venv --python 3.12
py -m uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\activate
python --version                        # must print Python 3.12.x
```

If PowerShell refuses to run `activate` ("running scripts is disabled"), run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Activate the venv (`.venv\Scripts\activate`) every time you open a new terminal. After someone changes `requirements.txt`, rerun the `uv pip install` line.

## Run

```bash
python main.py                      # play
python -m pytest                    # all tests (about 1 min)
python -m pytest -m "not slow"      # quick tests only
```

## Game setup

- Select **Human vs Human**, **Human vs Computer** or **4 Players**. The computer plays in two-player games only.
- Pick **7 × 7**, **9 × 9** or **11 × 11**. Select a wall preset (5, 10 or 15) or use **−** and **+** to choose any count from 0 to 20 per player.
- Two players start with 10 walls each by default. Four players start with 5 each. The menu remembers each group's wall setting separately.
- In **4 Players**, turns go clockwise from the bottom, then left, top and right. Reach any square on the edge marked in your colour. The side panel also names your goal.
- Jump one adjacent pawn at a time. If the landing square is blocked by a wall, the edge or another pawn, use an open side exit. A wall must leave every player a route. If a player has neither a legal pawn move nor a legal wall, the game skips that seat automatically.
- **R** restarts with the current settings. **S** saves the current game. **L** restores its mode, players, board, wall counts and move history, even from a different mode. Earlier two-player saves are supported.

The benchmark scripts still use the standard two-player 9 × 9 game and 10 walls per side. The [Quoridor rulebook](https://en.gigamic.com/modern-classics/107-quoridor.html) describes the standard game.

## Experiments

All scripts are headless, seeded and write CSVs to `experiments/results/`.

```bash
python -m experiments.pruning_test              # minimax vs alpha-beta node counts (~1 min)
python -m experiments.depth_test                # depth reached by Hard in 2 s (~1 min)
python -m experiments.weight_sensitivity        # positions where weight sets disagree (~1 min)
python -m experiments.tournament --all --games 50 --workers 4   # win rates (hours: run overnight)
python -m experiments.plot_results              # charts (PNG) + summary.md for the report
```

Single matchup: `python -m experiments.tournament --a hard --b greedy --games 50`.
Levels: `random`, `easy` (= greedy), `medium`, `hard`, `hard_tt` (Hard with the transposition table).
The fixed test positions live in `experiments/positions.json` (`python -m experiments.positions --show` prints them).

## Controls

| Action | Input |
|---|---|
| Move pawn | Left click a highlighted cell |
| Place wall | Hover a groove, left click |
| Toggle wall orientation | Right click or `W` |
| Reset | `R` |
| Undo / redo | `U` or `Ctrl+Z` / `Ctrl+Y` |
| Save / load | `S` / `L` (`savegame.json`) |
| Back to menu | `Esc` |

## Screenshots

_TODO (docs/screenshots/)_

## Demo video

_TODO: link_

## Team

| Name | ID | Role |
|---|---|---|
| | | |
