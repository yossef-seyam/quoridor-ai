# Quoridor with Classical AI: Design Document

CSE472s Fall 2026 term project. Deadline: **Thursday 24 Dec 2026, 11:59 PM (Cairo)**. Internal target: **submit on 23 Dec**.

This document is the contract between the team members. Sections 3 and 4 (coordinates, move encoding, APIs) are **frozen after the Dec 4 meeting**. Changing them needs agreement from everyone, because GUI, AI and experiments are all built against them in parallel.

---

## 1. Goals and grading

| Component | % | What earns it |
|---|---|---|
| Game implementation | 25 | Every rule in spec section 2, including the path rule checked with BFS |
| User interface | 15 | Clear board, valid-move highlighting, turn indicator, walls left, messages, reset |
| AI implementation | 35 | Easy/Medium/Hard (15), evaluation + strength targets (10), experiments + analysis (10) |
| Documentation | 15 | README, 6–10 page report, 3–5 min demo video |
| Code quality + repo | 10 | Separation of game/UI/AI, readability, **commits from every member** |
| Bonus | +10 | Planned: undo/redo, save/load, transposition table compared against plain alpha-beta |

**Originality rule:** every member must be able to explain any part of the code. Code from public Quoridor repos or AI tools must be understood, and cited if used. Code reviews (section 8) are how we make sure everyone understands everything.

---

## 2. Architecture

```
            +-------------------+
            |   gui/ (pygame)   |  input -> Move, draws state, never contains rules
            +---------+---------+
                      | uses
     +----------------v-----------------+       +---------------------+
     |  game/  state, actions, rules,   |<------|  ai/  agents,       |
     |         pathfinding  (pure logic) |       |  search, evaluation |
     +----------------^-----------------+       +----------^----------+
                      | uses                               | uses
            +---------+----------------------------------+-+
            |  experiments/  headless runner, CSV, plots  |
            +---------------------------------------------+
```

- `game/` imports nothing from the other packages. It is the only place rules live.
- `ai/` imports `game/` only. `gui/` and `experiments/` import both.
- All tunables live in `config.py`.

| Path | Responsibility |
|---|---|
| `game/actions.py` | `Move` NamedTuple + text notation |
| `game/state.py` | `GameState`: pawns, walls, walls left, turn, `apply`/`undo`, `copy`, save/load |
| `game/rules.py` | Legal pawn moves (incl. jumps), wall geometry checks, full legal move list |
| `game/pathfinding.py` | BFS shortest path / length / reachability |
| `ai/base_agent.py` | `Agent` interface + `last_stats` |
| `ai/agents.py` | Random, Greedy, Medium, Hard + `make_agent(level)` |
| `ai/search.py` | Minimax with alpha-beta switch, iterative deepening, node counting, time control |
| `ai/evaluation.py` | Features and weighted evaluation |
| `ai/move_ordering.py` | Wall-candidate filtering and move ordering |
| `gui/menu.py`, `renderer.py`, `controller.py` | Menu, drawing, input + AI thread |
| `experiments/` | Headless games, tournaments, pruning/depth/weight experiments, plots |
| `tests/` | pytest suite, one file per area |

---

## 3. Board conventions (FROZEN)

### 3.1 Cells and players

- Cells are `(row, col)`, both `0..8`. **Row 0 is the top of the screen.**
- **Player 0** starts at `(8, 4)` (bottom), moves first, goal is **row 0**.
- **Player 1** starts at `(0, 4)` (top), goal is **row 8**.
- In Human vs Computer the human picks a side in the menu; player 0 always moves first.

### 3.2 Walls

A wall is anchored at the **intersection** between four cells. Anchor `(r, c)` with `0 <= r, c <= 7` is the corner shared by cells `(r, c)`, `(r, c+1)`, `(r+1, c)`, `(r+1, c+1)`.

```
        col c      col c+1
      +--------+--------+
row r |        |        |
      |        |        |
      +========*========+   <- H(r, c): blocks (r,c)<->(r+1,c) and (r,c+1)<->(r+1,c+1)
row   |        |        |
r+1   |        |        |
      +--------+--------+

      +--------+--------+
row r |        #        |
      |        #        |
      +--------*--------+   <- V(r, c): blocks (r,c)<->(r,c+1) and (r+1,c)<->(r+1,c+1)
row   |        #        |
r+1   |        #        |
      +--------+--------+
```

There are 8 × 8 = 64 anchors × 2 orientations = **128 possible walls**.

**A wall `H(r, c)` fits only if none of these are already placed:**
- `H(r, c)` (same wall), `H(r, c-1)`, `H(r, c+1)` (overlapping halves)
- `V(r, c)` (crossing at the same anchor)

**A wall `V(r, c)` fits only if none of these are already placed:**
- `V(r, c)`, `V(r-1, c)`, `V(r+1, c)`
- `H(r, c)`

It must also leave a path for **both** players (BFS), and the player must have walls left.

### 3.3 Edge blocking

`state.is_blocked((r1,c1), (r2,c2))` for orthogonal neighbours:
- moving **down** from `(r, c)` to `(r+1, c)` is blocked by `H(r, c-1)` or `H(r, c)`
- moving **right** from `(r, c)` to `(r, c+1)` is blocked by `V(r-1, c)` or `V(r, c)`
- (up/left are the same check from the other cell; out-of-board counts as blocked)

This one function is the only place that translates walls into blocked edges. Rules, BFS and the renderer all use it.

### 3.4 Jumping (spec section 2)

When the opponent is on the adjacent cell in direction `d` and that edge is not blocked:
1. If the edge **behind** the opponent (same direction `d`) is open and on the board, the only jump is straight over.
2. Otherwise (wall or board edge behind), the player may move to the two cells **diagonally** next to the opponent, each only if the edge from the opponent's cell to that cell is not blocked.

---

## 4. APIs (FROZEN)

### 4.1 Moves (`game/actions.py`)

```python
Move("P", r, c)   # pawn to cell (r, c)  (destination, not direction; jumps are just destinations)
Move("H", r, c)   # horizontal wall at anchor (r, c)
Move("V", r, c)   # vertical wall at anchor (r, c)
```
Immutable and hashable, so it can be a dict/set key (TT, killer moves, test expectations). Text notation for logs: columns `a`–`i`, rows `1`–`9` from player 0's side, e.g. `e2`, `e3h`.

### 4.2 State (`game/state.py`)

| Member | Meaning |
|---|---|
| `pawns[p]` | `(row, col)` of player `p` |
| `walls_left[p]` | remaining walls |
| `h_walls`, `v_walls` | sets of anchors |
| `current_player` | 0 or 1 |
| `goal_row(p)`, `winner()`, `is_terminal()` | game status |
| `is_blocked(a, b)` | edge check (3.3) |
| `apply(move)` / `undo()` | **mutate in place**, history stack, no validation in `apply` |
| `copy()` | independent deep copy (for the AI thread and the GUI) |
| `to_dict()` / `from_dict()` | save/load and fixed experiment positions |

**Why mutate + undo instead of returning new states:** search visits millions of nodes. Copying the wall sets at every node is the single biggest slowdown in Python. Undo/redo (bonus) also falls out of the history stack for free.

### 4.3 Rules (`game/rules.py`)

`legal_pawn_moves(state, p)`, `wall_fits(state, move)`, `legal_wall_moves(state, p)`, `legal_moves(state)`, `is_legal(state, move)`. All pure: if they `apply` to test a wall, they must `undo` before returning.

### 4.4 Pathfinding (`game/pathfinding.py`)

`shortest_path_length(state, p) -> int | None`, `shortest_path(state, p) -> list[cell] | None`, `has_path(state, p) -> bool`. BFS on the 81 cells, **pawns ignored, only walls block**.

### 4.5 Agents (`ai/base_agent.py`, `ai/agents.py`)

```python
agent = make_agent("hard")          # "random" | "greedy" | "medium" | "hard"
move = agent.choose_move(state)     # state unchanged afterwards, move is legal
agent.last_stats                    # {"nodes": int, "depth": int, "time": float}
```

### 4.6 Search (`ai/search.py`)

```python
search(state, depth, weights=..., alpha_beta=True, ordering=True, deadline=None, use_tt=False)
iterative_deepening(state, time_limit, weights=..., max_depth=20, ordering=True, use_tt=False)
  -> SearchResult(move, score, nodes, depth, timed_out)
```
- Scores are from the **side to move at the root**.
- **Node** = one call of the recursive function (this is the number the pruning experiment reports).
- Terminal score: `±(WIN_SCORE - ply)`, so faster wins and slower losses are preferred.

---

## 5. AI design

### 5.1 Levels

| Level (GUI) | Agent | Algorithm | Notes |
|---|---|---|---|
| Easy | `GreedyAgent` | Step along own BFS shortest path | Spec allows random or greedy; greedy looks less silly in the demo |
| (experiments only) | `RandomAgent` | Uniform random legal move, seeded | Needed for the "Hard beats Random ≥ 90%" target |
| Medium | `MediumAgent` | Minimax, fixed depth 3, **no** alpha-beta | `config.MEDIUM_DEPTH` |
| Hard | `HardAgent` | Alpha-beta + iterative deepening + move ordering, 2 s | `config.HARD_TIME_LIMIT` |

### 5.2 Performance budget (the main technical risk)

Per ply there are up to ~4 pawn moves + ~128 walls. Plain minimax at depth 3 is ~130³ ≈ 2.2 M leaves, each needing two BFS runs. In Python that is **minutes per move**.

Mitigations, all required, not optional:
1. **Wall-candidate filtering** (`move_ordering.candidate_moves`): only walls touching the opponent's current shortest path, plus walls within distance ~1 of either pawn. This typically cuts walls from ~128 to ~10–25. It is used by both Medium and Hard, and identically with and without alpha-beta, so experiments stay fair. **Documented as an assumption in the report.**
2. **Cheap geometry check before BFS**: run `wall_fits` first, BFS only for walls that fit.
3. **apply/undo**, no state copies inside search.
4. Measure early: by Dec 10, time one Medium move from the opening and from a mid-game position. Target: Medium < 5 s per move, Hard ≤ 2 s always.

### 5.3 Time control (Hard)

- Deadline = `start + HARD_TIME_LIMIT - HARD_SAFETY_MARGIN` (1.85 s).
- Before depth 1, compute a fallback (greedy step), so a legal move always exists.
- Check `time.perf_counter()` every ~256 nodes. On timeout raise `SearchTimeout` and discard the unfinished depth.
- Next depth searches the previous best move first (ordering).
- The GUI runs the AI on a worker thread with `state.copy()`, so drawing never blocks.

### 5.4 Move ordering

1. Best move from the previous iteration
2. Pawn moves that shorten own path
3. Walls ranked by how much they lengthen the opponent's path (cheap estimate: does the wall cut the opponent's current shortest path?)
4. Bonus experiment: killer moves / TT best move, measured against plain alpha-beta

### 5.5 Evaluation function (initial proposal, tune by experiment)

`score = Σ weight_i × feature_i`, from the evaluating player's view. Weights in `config.WEIGHTS`.

| Feature | Definition | Why |
|---|---|---|
| `path_diff` | opp_shortest_path − my_shortest_path | Core race measure |
| `walls_diff` | my_walls_left − opp_walls_left | Walls are future tempo |
| `mobility` | my legal pawn moves − opp legal pawn moves | Penalises being boxed in |
| (candidate) tempo | +1 if it is my turn | Breaks parity ties in races |
| (candidate) endgame walls | walls matter less when opponent has none left | Prevents wasting walls |

Tuning procedure: change one weight at a time, run 20 Hard-vs-Greedy games per setting, keep the best. Record every run (it feeds the report's weight discussion). `weight_sensitivity.py` must save **one concrete position** where two weight sets pick different moves (spec 3.4).

---

## 6. Experiments (spec 3.5)

All run headless via `experiments/`, seeded, results as CSV in `experiments/results/`, charts by `plot_results.py`.

| Experiment | Setup | Output |
|---|---|---|
| Win rates | Easy–Medium, Easy–Hard, Medium–Hard, **50 games each**, sides alternating | Table + bar chart |
| Strength targets | Hard–Random ≥ 90 %, Hard–Greedy ≥ 70 %, 50 games each | Table, real numbers even if missed |
| Pruning | ≥ 20 fixed positions (`positions.py`), same depth, minimax vs alpha-beta (vs alpha-beta+ordering) | Avg nodes table + chart |
| Iterative deepening | Avg (and max) depth reached by Hard in 2 s; max time per move | Table / histogram |
| Bonus: TT | Alpha-beta vs alpha-beta+TT, nodes and win rate | Table |

Rules: games longer than `MAX_PLIES` (200) are draws and are reported as such. Hard games take ~1–2 min each, so a 50-game matchup is ~1–1.5 h. **Run them overnight, and start the first full run by Dec 15**, so there is time to retune.

---

## 7. GUI

- pygame window: board, pawns in two colours, walls drawn in the grooves.
- Pawn move: click your pawn's highlighted destinations (all `legal_pawn_moves` are highlighted).
- Wall: hover near a groove to show a ghost preview (green = legal, red = illegal), **right click or `W`** toggles orientation, left click places.
- Side panel: whose turn, walls left for each player, AI level, status messages ("Invalid wall: it blocks Player 2's path", "Player 1 wins!").
- Keys: `R` reset, `U` undo, `Ctrl+Z`/`Ctrl+Y` undo/redo (bonus), `S`/`L` save/load (bonus), `Esc` menu.
- Menu: Human vs Human / Human vs Computer → level (Easy/Medium/Hard) → play as Player 1 or 2.

---

## 8. Team workflow

**Roles** (fill in names at the Dec 4 meeting; everyone also writes tests for their own area):

| Role | Area | Owner |
|---|---|---|
| A | `game/` core: state, rules, pathfinding (critical path for week 1) | |
| B | `gui/` | |
| C | `ai/search.py`, `move_ordering.py`, time control, Medium/Hard | |
| D | `ai/evaluation.py`, Random/Greedy, `experiments/`, tuning | |
| E | Tests/QA, README, report, video, bonus features (undo/redo, save/load) | |

**Git rules**
- `main` always runs. Work on branches named `area/short-description` (e.g. `game/jump-rules`).
- Open a pull request for every change and get **one review from another member**. The reviewer must be able to explain the code (originality rule).
- Small, frequent commits with clear messages (`rules: add diagonal jump when wall blocks`). Every member commits under their own GitHub account.
- `pytest` must pass before merging.
- Before the real `game/` lands, B and C can develop against a temporary stub, but they must use the frozen APIs above.

---

## 9. Timeline

| Dates | Milestone (definition of done) |
|---|---|
| **Dec 3–4** | Repo created, this doc agreed and frozen, roles assigned, everyone has cloned and run `pytest` |
| **Dec 5–8** | Rules + BFS complete with passing tests (jumps, diagonals, wall overlap/cross, path rule). GUI draws the board and walls. Random and Greedy agents. Minimax skeleton with node counter. |
| **Dec 9–12** | Medium and Hard working and timed (5.2). GUI playable: Human vs Human and Human vs Computer at all levels, AI threaded. Headless runner + tournament script working. |
| **Dec 13–16** | Tune evaluation until strength targets pass. Pruning + depth experiments. Bonus: undo/redo, save/load, TT. **First full overnight run started by Dec 15.** |
| **Dec 17–19** | Final experiment runs, charts, GUI polish, screenshots. Feature freeze on Dec 19. |
| **Dec 20–22** | Report (6–10 pages), README, demo video (3–5 min, all levels shown). |
| **Dec 23** | Final review, **submit**. |
| Dec 24 | Emergency buffer only. |

---

## 10. Assumptions (copy into the report)

1. Path checking ignores pawns: a wall is legal as long as each player could reach the goal through walls alone.
2. Search AIs consider a filtered set of wall placements (5.2); humans may place any legal wall.
3. Easy level in the GUI is the Greedy agent; the Random agent is used only for experiments.
4. AI-vs-AI games longer than 200 plies are counted as draws.
5. Player 0 (bottom) always moves first.
6. The Hard AI's 2 s limit is wall-clock time measured inside `choose_move`, with a 0.15 s safety margin.
