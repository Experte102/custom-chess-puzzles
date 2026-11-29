# Build the web shell and set builder

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Create the FastAPI application shell, automatic database initialization, dashboard, and set-building flow. The solving and stats pages are added by task 005.

## Long description

Scope: M3.1–M3.2 in [M3_web_application.md](../milestones/M3_web_application.md). Acceptance criteria quoted from the milestone:

- "`TestClient` smoke test checks `/health` and `/`; no CDN assets are referenced."
- "integration test creates a set through the HTTP layer and verifies it appears in the list."

Implement in `src/chess_puzzles/web/`:

- `app.py`: `create_app(db_path: Path | None = None) -> FastAPI`; initialize `Database` at startup using a local default path (e.g. `~/.chess_puzzles/puzzles.db`, overridable for tests); mount Jinja2 templates and static files from the package; configure logging once.
- `__main__.py`: `python -m chess_puzzles.web` runs uvicorn on `127.0.0.1:8000`.
- Routes: `GET /health` → `{"status":"ok"}`; `GET /` dashboard with links and set count; `GET /sets/new` form; `POST /sets/new` validates fields (count >= 1, mastery target >= 1, seed integer, rating bounds, themes) and stores the set via `Database.save_set`; `GET /sets` list; `GET /sets/{set_id}` detail showing spec and progress.
- Templates: `templates/base.html`, `dashboard.html`, `set_form.html`, `set_list.html`, `set_detail.html`; static `static/style.css`. Keep markup simple and readable. Use local assets only, no CDN references.
- Use the `Database` API from [contracts.md](../architecture/contracts.md) and task 002. All shapes are plain dicts.

Do not create solve/session/stats routes or templates; task 005 owns those files. Add placeholders links only if they do not require those routes to exist.

## Acceptance criteria

- `python -m pytest tests/web/test_app.py tests/web/test_sets.py -q` passes using FastAPI `TestClient` with a temporary database.
- `python -m ruff check src/chess_puzzles/web tests/web` passes.
- `python -m chess_puzzles.web` starts successfully; `/health` returns `{"status":"ok"}` and `/` renders.

## Logs

- 2026. 11. 29. [Comment] Task created by the planning agent.
- 2026. 11. 29. [Comment] Task claimed in worktree `wt-task004` on branch `task/004-web-shell`; implementing M3.1–M3.2 only.
- 2026. 11. 29. [Verification] `python -m pytest` 54 passed (20 new web tests); `python -m ruff check .` clean. `python -m chess_puzzles.web` smoke: `/health` returned `{"status":"ok"}` and `/` returned 200 with a temp HOME. M3.1/M3.2 marked `[Done]`; flagged the data-layer commit issue in comms without changing data code.

## Comments

- Work only in the task worktree; do not commit to master.
- Coordinate route names and template ownership with task 005 via the comms channel before adding shared files.
