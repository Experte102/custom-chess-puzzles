# Implement pure solving and mastery rules

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Build the puzzle-line validator, mastery scheduler, session state transitions, and stats aggregation as pure functions. This is the rule engine used by the web UI; it has no database or HTTP dependencies.

## Long description

Scope: M2.1–M2.3 in [M2_solving_core.md](../milestones/M2_solving_core.md). Acceptance criteria quoted from the milestone:

- "unit tests cover a normal multi-move solution, a wrong move, a mate-in-one solved by a different mating move, and illegal moves."
- "unit tests with injected seed and clock prove ordering, streak changes, graduation, requeue, and session completion."
- "unit tests with fixed timestamps verify each statistic, including empty-data defaults."

Implement in `src/chess_puzzles/core/` (plain dicts, `python-chess` allowed, no IO):

- `validation.py`: `player_start_fen(puzzle) -> str` (apply `moves_uci[0]` to `fen`), `solution_player_moves(puzzle) -> list[str]` (elements 1, 3, ...), `evaluate_attempt(puzzle, player_moves) -> dict` returning `{"solved": bool, "reason": str}`. Apply opponent replies automatically. A wrong move fails immediately. For a mate-in-one, any delivered checkmate counts. Illegal moves fail.
- `mastery.py`: `create_session(set_id, mastery_target, puzzle_ids, seed, started_at, progress=None) -> dict`, `submit_attempt(state, puzzle_id, solved, moves_played, duration_ms, occurred_at) -> dict`, `is_complete(state) -> bool`, `session_summary(state) -> dict`. Session state is a pure dict: `{"set_id", "mastery_target", "seed", "queue", "index", "progress": {puzzle_id: PuzzleProgress}, "attempts": [AttemptRecord], "started_at", "finished_at"}`. Correct answers increment `correct_streak` and graduate at the target; wrong answers reset it to 0 and requeue the puzzle later in the same session; use `random.Random(seed)` for ordering. Return new state objects, never mutate inputs.
- `stats.py`: `build_stats(puzzles_by_id, attempts, sessions, today) -> dict` returning `StatsSnapshot` from [contracts.md](../architecture/contracts.md), and `per_puzzle_history(attempts, puzzles_by_id) -> dict`. Include per-puzzle accuracy, session history, theme and rating-band breakdown (`0-1199`, `1200-1599`, `1600-1999`, `2000+`), daily streaks (consecutive calendar days with an attempt ending today or yesterday), longest solve streak, best session accuracy, and fastest solve. Handle empty inputs with the documented defaults.

Use small fixture CSV rows in `tests/fixtures/` (create them here if needed, e.g. a real mate-in-one and a short tactical line). One test file per module under `tests/core/`. All timestamps and seeds are injected by tests. Module loggers only; no `print()`.

## Acceptance criteria

- `python -m pytest tests/core -q` passes with deterministic assertions for all three modules.
- `python -m ruff check src/chess_puzzles/core tests/core` passes.
- Core modules import only stdlib and `python-chess`; no imports from `data`, `web`, `sqlite3`, or HTTP libraries.

## Logs

- 2026. 11. 29. [Comment] Task created by the planning agent.
- 2026. 11. 29. [Comment] Task 003 claimed in worktree `wt-task003` on branch `task/003-solving-core`; implementing M2.1–M2.3.
- 2026. 11. 29. [Verification] `.\.venv\Scripts\python -m pytest` — 22 passed (19 core tests plus 3 bootstrap tests). `.\.venv\Scripts\python -m ruff check .` — All checks passed. Core modules import only stdlib and `python-chess`; no `print()` calls.

## Comments

- Contract shapes are fixed in `agent_resources/architecture/contracts.md`; post any needed change there and in the comms channel in the same cycle.
- Validation result reasons are stable strings: `solved`, `illegal_move`, `wrong_move`, `incomplete`, `extra_moves`.
- `per_puzzle_history` maps puzzle ID to `{"puzzle_id", "attempts", "solved", "accuracy", "history"}`; `session_summary` uses `session_id=0` until the data layer assigns one.
- Work only in the task worktree; do not commit to master.
