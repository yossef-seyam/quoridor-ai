# Quoridor with Classical AI

CSE472s Artificial Intelligence, Fall 2026 term project (Ain Shams University, Faculty of Engineering).

Two-player Quoridor on a 9×9 board with a pygame GUI and three computer opponents:
**Easy** (greedy shortest path), **Medium** (minimax, depth 3) and **Hard** (alpha-beta + iterative deepening, 2 s per move).

> Status: in development. Design and team conventions: [docs/DESIGN.md](docs/DESIGN.md).

## Installation

```bash
git clone <repo-url>
cd quoridor
python -m pip install -r requirements.txt
```

Requires Python 3.11+.

## Run

```bash
python main.py            # play
python -m pytest          # tests
python -m experiments.tournament --a hard --b greedy --games 50   # experiments
```

## Controls

| Action | Input |
|---|---|
| Move pawn | Left click a highlighted cell |
| Place wall | Hover a groove, left click |
| Toggle wall orientation | Right click or `W` |
| Reset | `R` |
| Undo / redo | `Ctrl+Z` / `Ctrl+Y` |
| Menu | `Esc` |

## Screenshots

_TODO (docs/screenshots/)_

## Demo video

_TODO: link_

## Team

| Name | ID | Role |
|---|---|---|
| | | |
