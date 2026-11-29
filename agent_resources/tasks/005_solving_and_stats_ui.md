# Add solving and stats pages

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Add the training loop UI: click-to-move board, automatic opponent replies, immediate feedback, solution reveal, session summary, and the stats dashboard.

## Long description

Scope: M3.3–M3.5 in [M3_web_application.md](../milestones/M3_web_application.md). Acceptance criteria quoted from the milestone:

- "integration test solves a known fixture puzzle through the HTTP layer and observes correct feedback and streak change."
- "integration test checks the summary page after a solved attempt."
- "integration test with seeded records verifies values rendered on the stats page."

Implement in `src/chess_puzzles/web/` using the app factory from task 004 and core functions from task 003:

- Routes: `GET /sets/{set_id}/solve` starts or resumes a persisted session (load/create state via `Database.save_session`, `save_session_state`, `load_session_state`); `POST /sets/{set_id}/solve/move` receives a player UCI move (and optional SAN text), evaluates it with `core.validation.evaluate_attempt`, updates state with `core.mastery.submit_attempt`, persists attempt/progress/session, and returns the next board or feedback; `GET /sessions/{session_id}/summary` renders `core.mastery.session_summary`; `GET /stats` renders `core.stats.build_stats`; `GET /stats/puzzles/{puzzle_id}` shows per-puzzle history.
- Templates: `solve.html`, `session_summary.html`, `stats.html`, `puzzle_history.html`, extending `base.html` from task 004 without modifying it. Static `static/board.js`: click a piece then a destination to submit UCI moves; a small text input accepts SAN/UCI as fallback. `static/style.css` may be extended only by appending new rules (task 004 owns the base file).
- Show the board from `core.validation.player_start_fen(puzzle)`, progress toward mastery (`correct_streak`/target), and reveal the remaining solution after a mistake.
- Use plain dict contracts; timestamps via injected clock in tests. No CDN assets.

## Acceptance criteria

- `python -m pytest tests/web/test_solving.py tests/web/test_stats.py -q` passes using `TestClient` and a temporary database with fixture puzzles.
- `python -m ruff check src/chess_puzzles/web tests/web` passes.
- A user can create a set, solve a puzzle, view its summary, and see updated stats entirely through HTTP routes.

## Logs

- 2026. 11. 29. [Comment] Task created by the planning agent.
- 2026. 11. 29. [Comment] Task 005 claimed in worktree `wt-task005` on branch `task/005-solving-ui`; implementing M3.3–M3.5.
- 2026. 11. 29. [Verification] Full suite `.\.venv\Scripts\python -m pytest`: 65 passed; `.\.venv\Scripts\python -m ruff check .`: clean. HTTP tests cover fixture solving, automatic replies, mistakes/solution reveal, SAN fallback, resume, summary, and seeded stats. M3.3–M3.5 marked [Done]; M3 status Done.

## Comments

- Depends on tasks 002, 003, and 004 being merged first.
- Work only in the task worktree; do not commit to master.
