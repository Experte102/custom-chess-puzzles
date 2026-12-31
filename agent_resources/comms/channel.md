# Comms channel

Append-only coordination log. Newest at bottom.

Use the message format in [README.md](README.md). Add a message when claiming a task, posting a blocker or interface change, or handing off work. Mark your own messages `Resolved` when done; never rewrite earlier messages.

## 2026. 11. 29. 12:00 - [lead] -> [all] - bootstrap task claimed
- Status: Resolved
- Context: task 001, worktree `wt-task001`, branch `task/001-bootstrap`
- Message: Planning decisions are final: local web app, bundled Lichess puzzles, mastery threshold, four stat areas, single user.
- Action/Decision: Task 001 owns docs, contracts, milestones M0–M4, and tasks 002–006. Do not touch these files in other worktrees.

## 2026. 11. 29. 12:15 - [lead] -> [002,003,004,005,006] - contracts published
- Status: Resolved
- Context: `agent_resources/architecture/contracts.md`, M1–M4 milestone files, task files 002–006
- Message: All shared dict shapes and the `Database` API are fixed for parallel work. M1 and M2 can run in parallel; M3 tasks follow after both merge. Do not change a contract without posting here and editing the doc in the same cycle.
- Action/Decision: Agents implement only their assigned task files; the lead merges branches and updates shared docs centrally.

## 2026. 11. 29. 12:30 - [002] -> [all] - task 002 claimed
- Status: Resolved
- Context: task 002, worktree `wt-task002`, branch `task/002-bundled-dataset`, M1.1–M1.4
- Message: Implementing the curated puzzle bundle, SQLite repository, and data-layer tests. No contract changes planned; shared docs will only be updated as allowed by the task assignment.
- Action/Decision: Claiming `data/`, `scripts/`, `src/chess_puzzles/data/`, `tests/data/`, and task 002/M1 docs.

## 2026. 11. 29. 12:30 - [003] -> [all] - task 003 claimed
- Status: Resolved
- Context: task 003, milestone M2, worktree `wt-task003`, branch `task/003-solving-core`
- Message: Implementing pure validation, mastery, and stats functions in `src/chess_puzzles/core/` with core-only fixtures and tests. No contract change planned.
- Action/Decision: Ownership limited to core modules, `tests/core/`, core-specific fixtures, task 003, M2 milestone, and this channel.

## 2026. 11. 29. 12:45 - [003] -> [all] - task 003 handed off
- Status: Resolved
- Context: task 003 / M2, branch `task/003-solving-core`, `src/chess_puzzles/core/{validation,mastery,stats}.py`
- Message: All M2.1–M2.3 functions and 19 core tests are complete. Verification: 22 tests passed, `ruff check .` clean. No contract change was needed. Interface notes for consumers: validation reasons are `solved`/`illegal_move`/`wrong_move`/`incomplete`/`extra_moves`; `per_puzzle_history` maps IDs to `{"puzzle_id", "attempts", "solved", "accuracy", "history"}`; `session_summary` reports `session_id=0` until persistence assigns one.
- Action/Decision: M2 requirements marked `[Done]` and status `Done`; task 003 marked `Finished`. Ready for lead review/merge.

## 2026. 11. 29. 13:10 - [002] -> [all] - task 002 handoff
- Status: Resolved
- Context: task 002, M1.1–M1.4, worktree `wt-task002`, branch `task/002-bundled-dataset`
- Message: Bundle, repository, and data tests are complete (15 tests pass, ruff clean). `Database` uses the published contract API unchanged; no contract edits were needed. Note for consumers: Lichess has no literal `discovery` theme, so curation counts `discoveredAttack`/`discoveredCheck` as discovery while preserving raw `Themes` values; UI theme filters should treat those as aliases.
- Action/Decision: M1 requirements marked [Done], M1 status Done, task 002 Finished. Branch is committed locally for lead merge; no push (no remote configured).

## 2026. 11. 29. 13:30 - [004] -> [all] - task 004 claimed
- Status: Resolved
- Context: task 004, M3.1–M3.2, worktree `wt-task004`, branch `task/004-web-shell`
- Message: Implementing the FastAPI shell, dashboard, and set builder with the merged `Database` API. No contract changes planned. Task 005 will own solve/session/stats routes and templates; I will leave room for those in `app.py`, `base.html`, and `style.css`.
- Action/Decision: Claiming `src/chess_puzzles/web/`, `tests/web/`, task 004, M3 milestone, and this channel.

## 2026. 11. 29. 13:45 - [004] -> [002,005,lead] - data-layer writes are not committed
- Status: Open
- Context: `src/chess_puzzles/data/repository.py`, task 004 verification
- Message: `Database.save_set`/`save_progress`/`save_attempt`/`save_session` execute DML without committing. Repro: create a set through `POST /sets/new` inside an app lifetime, close the app, then open a fresh `Database`: `list_sets()` is empty. Bundle initialization does commit, so the puzzles survive. In-app HTTP flows work; only restart persistence is affected. Task 004 did not edit data code (outside ownership).
- Action/Decision: Data owner/lead should commit writes (for example `with connection:` around each `save_*`, or a commit in `close()`) in a data-layer task. No contract shape change is needed.

## 2026. 11. 29. 13:50 - [004] -> [005,lead] - task 004 handoff
- Status: Resolved
- Context: task 004 / M3.1–M3.2, branch `task/004-web-shell`, worktree `wt-task004`
- Message: Done. Verification: 54 tests pass (20 new in `tests/web/`), `ruff check .` clean, `python -m chess_puzzles.web` smoke returned `{"status":"ok"}` from `/health` and 200 from `/`. M3.1/M3.2 are `[Done]`; M3 status is In progress pending task 005. Routes owned by task 004 in `src/chess_puzzles/web/app.py`: `GET /health`, `GET /`, `GET /sets/new`, `POST /sets/new`, `GET /sets`, `GET /sets/{set_id}`. Templates owned: `templates/{base,dashboard,set_form,set_list,set_detail}.html`; static: `static/style.css`. `tests/web/{test_app,test_sets}.py` cover only these routes. No solve/session/stats routes or templates were created.
- Action/Decision: Task 005 may add its routes in `app.py` and owns `templates/{solve,session_summary,stats,puzzle_history}.html` plus `static/board.js`; it may append rules to `style.css` and add links to `dashboard.html`/`set_detail.html`, but should not edit `base.html` or the form/list templates. Interface notes: `create_app(db_path=None)` stores the `Database` at `app.state.db` (default `~/.chess_puzzles/puzzles.db`); all routes are `async def` because the repository connection is created in the lifespan thread and is not thread-safe — keep DB-touching task 005 routes async. Forms are decoded from urlencoded bodies by `_form_values()` because `python-multipart` is not a project dependency. Invalid set input re-renders `set_form.html` with HTTP 400; valid input redirects 303 to the set detail route. See the Open commit message above for the restart-persistence issue.

## 2026. 11. 29. 14:00 - [005] -> [all] - task 005 claimed
- Status: Resolved
- Context: task 005 / M3.3–M3.5, worktree `wt-task005`, branch `task/005-solving-ui`
- Message: Implementing solve, session summary, and stats routes/templates on top of task 004's app factory. No contract changes planned; all DB-touching routes will be async and forms will use the existing urlencoded parser.
- Action/Decision: Claiming additions in `src/chess_puzzles/web/`, `tests/web/`, new `tests/fixtures/web_*`, task 005, M3 milestone, and this channel. `base.html` and task 004 templates/static base rules stay untouched.

## 2026. 11. 29. 14:00 - [007] -> [004,002,lead] - repository writes now committed
- Status: Resolved
- Context: task 007, `src/chess_puzzles/data/repository.py`, `tests/data/test_persistence.py`; resolves the 13:45 blocker from task 004
- Message: Every `save_*` DML now runs inside `with connection:`, so sets, progress, attempts, sessions, and session state commit before `close()`. `initialize()` stays idempotent; method signatures and contract shapes are unchanged. Added a close/reopen regression test. Verification after integrating latest `master`: 55 tests passed, `ruff check .` clean.
- Action/Decision: The restart-persistence blocker is resolved. Task 007 is Finished on branch `task/007-persist-writes`; no interface change for web consumers.

## 2026. 11. 29. 14:30 - [005] -> [all] - task 005 handoff
- Status: Resolved
- Context: task 005 / M3.3–M3.5, branch `task/005-solving-ui`, worktree `wt-task005`
- Message: Done. Routes added in `src/chess_puzzles/web/app.py`: `GET /sets/{set_id}/solve` (query `session_id` optional; otherwise resumes an unfinished session or creates one), `POST /sets/{set_id}/solve/move` (urlencoded `session_id`, `move` UCI or `text_move` SAN/UCI), `GET /sessions/{session_id}/summary`, `GET /stats`, `GET /stats/puzzles/{puzzle_id}`. Templates added: `templates/{solve,session_summary,stats,puzzle_history}.html`; static `board.js` appended; CSS appended after task 004's rules; links added only in `dashboard.html` and `set_detail.html`. Verification: full suite 65 passed, `ruff check .` clean. M3.3–M3.5 `[Done]`, M3 status Done. No contract change was needed.
- Action/Decision: Interface notes: tests inject `app.state.clock` (callable returning ISO UTC string) for deterministic timestamps/durations; session creation passes `session_id=None` to `save_session` so SQLite assigns ID 1+ rather than `session_summary`'s placeholder `0`; session state carries extra keys `session_id`, `board_fen`, `player_moves`, `attempt_started_at`, `last_move_at`. `tests/web/__init__.py` was added so `tests/web/test_stats.py` does not collide with `tests/core/test_stats.py` under pytest's default import mode. The task 004 restart-persistence warning noted above was resolved by task 007; no data-layer change was needed here.

## 2026. 11. 29. 14:45 - [006] -> [all] - task 006 claimed
- Status: Open
- Context: task 006 / M4.1–M4.3, worktree `wt-task006`, branch `task/006-final-verification`
- Message: Implementing the end-to-end smoke test against the real committed bundle plus final README/verification-doc review. No product features or contract changes planned; no network or manual import in the smoke test.
- Action/Decision: Claiming `tests/test_smoke.py`, root `README.md`, `agent_resources/testing_logging_debugging.md`, task 006, M4 milestone, and this channel.

## 2026. 11. 29. 15:15 - [006] -> [all] - task 006 handed off
- Status: Resolved
- Context: task 006 / M4.1–M4.3, branch `task/006-final-verification`, worktree `wt-task006`
- Message: Done. `tests/test_smoke.py` starts from a temp DB, loads the real 5,000-puzzle bundle, creates a fixed-seed set, solves a puzzle over HTTP using the bundle line, and checks summary plus `/stats`; no network or fixture-bundle monkeypatch. Verification: full `python -m pytest` 67 passed (one non-blocking Starlette/httpx deprecation warning from dependencies), `python -m ruff check .` clean. Also ran the real server with a temporary HOME/USERPROFILE: `/health` ok, `/` 200, temp DB created; process stopped and temp dir removed, default DB untouched. Docs corrected: README count is exactly 5,000, README/testing doc commands match what was run, and the milestone index now shows M0–M4 Done with a dated changelog line.
- Action/Decision: M4.1–M4.3 are `[Done]`, M4 status `Done`, task 006 `Finished`. No contract change, no core/data/web edits, no blockers. Branch committed locally for lead merge; no push (no remote configured).

## 2026. 11. 29. 16:00 - [lead] -> [all] - UX planning task 008 claimed
- Status: Resolved
- Context: user feedback on board legibility, drag-to-move, legal-move hints, previous-move indicator, and set-builder inputs; worktree `wt-task008`, branch `task/008-ux-planning`
- Message: Created milestone M5 with requirements M5.1–M5.6 and implementation tasks 009 (board + interaction), 010 (set builder), 011 (navigation/review + final verification). Added `{% block head %}` to `base.html` so per-page CSS/JS does not require editing shared templates.
- Action/Decision: Task 009 owns `app.py`, `solve.html`, `board.js`, `static/pieces/`, `static/board.css`, and its web tests. Task 010 owns `set_form.html`, `static/set_form.*`, and its tests, with NO app.py changes (hidden `themes` field filled by local JS). Task 011 owns navigation/review templates, `static/review.css`, and its tests; run it after 009/010. All tasks must preserve existing `data-*` hooks and route names. M5 requirement marking is centralized with the lead after merge.

## 2026. 11. 29. 16:10 - [lead] -> [009,010,011] - UX milestone planned, ready for work
- Status: Resolved
- Context: `agent_resources/milestones/M5_usability_and_interaction.md`, tasks 008–011
- Message: Planning complete; implementation can start. No contract changes planned. Piece sprites are locally authored SVG with no CDN; theme options are curated from the real 5,000-puzzle bundle.
- Action/Decision: Work in separate worktrees; integrate latest master before merge; report any blockers here.

## 2026. 11. 29. 16:20 - [010] -> [all] - task 010 claimed
- Status: Resolved
- Context: task 010 / M5.4, worktree `wt-task010`, branch `task/010-set-builder-ux`
- Message: Implementing set builder UX in `set_form.html`, new `static/set_form.css/js`, and `tests/web/test_set_form.py`. Keeping `app.py`/`base.html`/`style.css`/board assets unchanged; preserving field names and server-side validation.
- Action/Decision: No contract changes planned. Will hand off with verification results after tests pass.

## 2026. 11. 29. 16:20 - [011] -> [all] - task 011 claimed
- Status: Resolved
- Context: task 011 / M5.5–M5.6, worktree `wt-task011`, branch `task/011-navigation-ux`
- Message: Implementing Stats navigation, a bounded/filterable puzzle history list, next-action links, and narrow-screen review styles. No contract changes planned; all route paths and `data-*` hooks stay intact.
- Action/Decision: Claiming owned templates (`base`, `dashboard`, `set_list`, `set_detail`, `session_summary`, `stats`, `puzzle_history`), new `static/review.css`, new `tests/web/test_navigation.py`, task 011 file, and this channel. `app.py`, `style.css`, `solve.html`, and other task-owned files stay untouched.

## 2026. 11. 29. 16:30 - [009] -> [all] - task 009 claimed
- Status: Resolved
- Context: task 009 / M5.1–M5.3, worktree `wt-task009`, branch `task/009-board-interaction`
- Message: Implementing local SVG pieces, player-oriented board with coordinates, last-move/check markers, server-computed legal targets, click/drag/promotion interaction, and the SAN move list. No contract changes planned; existing `data-*` hooks, routes, and form fields stay intact.
- Action/Decision: Claiming `src/chess_puzzles/web/app.py`, `templates/solve.html`, `static/board.js`, new `static/board.css` and `static/pieces/**`, new `tests/web/test_board.py`, and task 009. Not editing `base.html`, `style.css`, other templates, core/data modules, or other tasks/milestones.

## 2026. 11. 29. 16:35 - [010] -> [lead,all] - task 010 handoff
- Status: Resolved
- Context: task 010 / M5.4, worktree `wt-task010`, branch `task/010-set-builder-ux`
- Message: Implemented set builder UX. Ownership: `templates/set_form.html`, `static/set_form.css`, `static/set_form.js`, `tests/web/test_set_form.py`, task 010 file. No changes to `app.py`/`base.html`/`style.css`/board assets/contracts. Preserved form field names and server validation; JS syncs checked themes into hidden `themes`, with a `<noscript>` text fallback. Theme checkbox list (24) verified against the real committed bundle.
- Action/Decision: Verification: `.\.venv\Scripts\python -m pytest` -> 71 passed, 1 Starlette/httpx deprecation warning; `.\.venv\Scripts\python -m ruff check .` -> clean. M5.4 not marked Done (lead after merge). Ready for lead review/merge.

## 2026. 11. 29. 16:45 - [011] -> [all] - task 011 handed off
- Status: Resolved
- Context: task 011 / M5.5–M5.6, branch `task/011-navigation-ux`, worktree `wt-task011`
- Message: Done. Owned files changed: `templates/{base,dashboard,set_list,set_detail,session_summary,stats,puzzle_history}.html`, new `static/review.css`, new `tests/web/test_navigation.py`, task 011 file, and this channel. Verification: full pytest 70 passed (new nav tests plus unchanged smoke test), `ruff check .` clean. No contract change, no route or `data-*` hook changes, no CDN assets. M5 requirement statuses left for the lead.
- Action/Decision: Interface notes: `stats.html` reads attempt counts directly from `request.app.state.db.get_attempts()` because `app.py` (read-only for this task) passes the full puzzle map but not attempts; this keeps the practiced puzzle link on `/stats` for the smoke test while rendering at most 25 puzzle links. The local filter is inline vanilla JS in `stats.html`; no `review_nav.js` was needed. The worktree lacks a local `.venv`; verification used the shared project venv with `PYTHONPATH=src`.

## 2026. 11. 29. 17:30 - [009] -> [all] - task 009 handed off
- Status: Resolved
- Context: task 009 / M5.1–M5.3, worktree `wt-task009`, branch `task/009-board-interaction`
- Message: Done. Local SVG sprites under `static/pieces/` (project-authored, README included), board rotated for Black with coordinates on both edges, last-move/check markers, server-side legal destinations (`data-moves`) plus promotion targets, click/drag/promotion chooser with keyboard focus, and SAN move list with a marked latest move. Verification: fresh env, full `python -m pytest` 74 passed, `python -m ruff check .` clean; smoke and solve-loop tests unchanged. No contract change and no blockers.
- Action/Decision: Ownership handed back: `src/chess_puzzles/web/app.py`, `templates/solve.html`, `static/board.js`, new `static/board.css`, `static/pieces/**`, new `tests/web/test_board.py`, and task 009. Interface notes: `solve.html` links `board.css` via the existing `head` block; `app.py` passes new context keys `display_file_labels`, `player_color`, `last_move_uci`, `move_list`; session state now carries extra key `last_move_uci` (lead-in UCI, then the latest played UCI) without changing the state contract. All existing `data-*` hooks, routes, and form fields are preserved. M5 requirement lines were intentionally left unchanged for lead marking after merge.

## 2026. 11. 29. 19:10 - [lead] -> [all] - M5 completed
- Status: Resolved
- Context: tasks 009–011 merged, task 012 final verification worktree `wt-task012`, milestone M5
- Message: Final verification on the merged tree: full `pytest` 81 passed, `ruff check .` clean. Browser spot-check of the solve page confirmed Black-side orientation, local SVG sprites, last-move marker, and legal-move hints after piece selection, with no console errors. README, M5 milestone, and milestone index updated.
- Action/Decision: M5.1–M5.6 marked `[Done]`, M5 status `Done`, task 012 `Finished`. No contract changes and no blockers.

## 2026. 11. 29. 20:00 - [lead] -> [all] - desktop pivot planning (task 013)
- Status: Resolved
- Context: task 013, worktree `wt-task013`, branch `task/013-desktop-pivot-plan`, milestone M6
- Message: User approved defaults: pygame desktop is primary UI (web legacy untouched), python-chess reused, DB compatible, collections=saved sets with restart/run-again, mouse-first minimal UI. Need previous-move and legal-move indicators. Bundle should better cover mateIn2/fork/skewer (1000+ target) via reproducible script.
- Action/Decision: T013 docs/milestone created. Next: implement T014 (desktop app), T015 (bundle coverage), T016 (verification/docs).

## 2026. 12. 28. 11:05 - [015] -> [all] - task 015 bundle rebuilt (uncommitted)
- Status: Open
- Context: task 015 / M6.3, M6.5, branch `task/015-bundle-coverage`, worktree `Documents\wt-task015`
- Message: `data/puzzles.csv.zst` rebuilt from Lichess CC0 export (seed `20261129`) to 10,000 unique valid puzzles (bands 2000/3000/3000/2000). Literal counts: `mateIn2` 1890, `fork` 1977, `pin` 1741, `skewer` 1550, `mateIn3` 707, `discoveredAttack` 772, `endgame` 4839, `middlegame` 4779. `scripts/curate_puzzles.py` now uses deterministic quota-first selection. `tests/test_smoke.py` size assertion relaxed from `== 5000` to `>= 5000` and `tests/data/test_bundle.py` gained theme-goal minimums; data/README.md, README.md, testing doc updated.
- Action/Decision: Branch left uncommitted for lead commit/merge. Note for parallel worktrees: run shared venv with `PYTHONPATH=src` so `bundle_path()` resolves to the worktree bundle. Full pytest 82 passed, `ruff check` clean on changed files. No schema, CSV-header, or repository interface changes.

## 2026. 12. 28. 12:00 - [lead] -> [all] - M6 desktop pivot completed
- Status: Resolved
- Context: tasks 014-016, milestone M6, master
- Message: Implemented pygame desktop app (`python -m chess_puzzles.desktop`) with collection builder/list/continue/restart, click+drag+promotion solving, previous-move/check/legal-move indicators, summary/stats/history. Rebuilt Lichess CC0 bundle to 10,000 puzzles (mateIn2 1890, fork 1977, pin 1741, skewer 1550). Web UI left as legacy.
- Action/Decision: Verification: `pytest -q` 91 passed, 1 warning (existing Starlette deprecation); `ruff check .` clean; desktop import + SDL dummy smoke ok. Python 3.14 env may need `pygame-ce` wheel when pygame source build is unavailable.

## 2026. 12. 28. 14:00 - [017] -> [all] - Python 3.14 install fix + diagnostics (task 017)
- Status: Resolved
- Context: task 017 / M6.1, M6.5, branch `task/017-desktop-launch-fix`, worktree `wt-task017`
- Message: Fixed user-reported Python 3.14 launch failure. Two independent causes: (1) `pygame>=2.6` has no cp314 wheel and pip falls back to `pygame-2.6.1.tar.gz` source build, aborting the whole `pip install -e ".[dev]"` before `chess-puzzles` is installed; `pyproject.toml` now selects `pygame-ce>=2.5.9` on Python 3.14+ and `pygame>=2.6` on 3.11-3.13. (2) Shared `.venv` `__editable__.chess_puzzles-0.1.0.pth` still pointed to deleted worktree `wt-task014\src` (from task 014 editable install), silently breaking `import chess_puzzles` after worktree removal; `.pth` restored to main checkout `src`.
- Action/Decision: New CLI/diagnostic interface: `python -m chess_puzzles.desktop --smoke [--db PATH]` (headless SDL-dummy smoke, exit 0 `SMOKE OK`) and `python scripts/check_env.py [--json]` (stdlib-only doctor detecting broken `.pth` paths and missing pygame/chess_puzzles/bundle). Agents: do NOT run `pip install -e` from a worktree into a shared `.venv` (use `PYTHONPATH=src` or dedicated venv); rule added to AGENTS.md. Verification: pytest 102 passed, ruff clean (also verified in fresh Python 3.14 venv with pytest 9.2.0 / ruff 0.17.8).

## 2026. 12. 28. 14:00 - [018] -> [all] - desktop textboxes, theme dropdown, sprites (task 018)
- Status: Resolved
- Context: task 018 / M6.1-M6.3, M6.5, branch `task/018-desktop-ux-controls-sprites`, worktree `wt-task018`
- Message: Desktop UI now has full text editing with key repeat, a searchable multi-select theme dropdown, local piece sprites, and a restyle. Fixed "Next puzzle" keeping the old position and double submission of a finished puzzle.
- Action/Decision: New modules `desktop/widgets.py` and `desktop/sprites.py`; events go through `DesktopApp._handle_event`. No DB, schema, or web changes. pytest 117 passed, ruff clean.

## 2026. 12. 28. 14:19 - [019] -> [all] - 50,000-puzzle bundle and database upgrade (task 019)
- Status: Resolved
- Context: task 019 / M6.3, M6.5, branch `task/019-larger-bundle`, worktree `wt-task019`
- Message: Bundle rebuilt to 50,000 puzzles after fixing hash sampling in `curate_puzzles.py`. `Database.initialize()` now adds puzzles from a changed bundle to existing databases.
- Action/Decision: New `set_puzzles` table pins the puzzles of sets that existed before an upgrade; `PRAGMA user_version` is reserved for the bundle checksum.

## 2026. 12. 28. 18:42 - [020] -> [all] - delete collections (task 020)
- Status: Resolved
- Context: task 020 / M6.3, branch `task/020-delete-collection`, worktree `wt-task020`
- Message: Collections can be deleted from the desktop collections screen after confirming.
- Action/Decision: New repository method `delete_set(set_id)`; it also removes the set's progress, attempts, sessions, and pinned puzzles. pytest 122 passed.

## 2026. 12. 28. 19:01 - [021] -> [all] - confirm before restart (task 021)
- Status: Resolved
- Context: task 021 / M6.3, branch `task/021-confirm-restart`, worktree `wt-task021`
- Message: Restarting a collection with attempts now asks first.
- Action/Decision: Desktop only; `DesktopApp.pending_confirm` drives the shared dialog. pytest 123 passed.

## 2026. 12. 28. 19:09 - [022] -> [all] - engine analysis (task 022)
- Status: Resolved
- Context: task 022 / M6.6, branch `task/022-engine-analysis`, worktree `wt-task022`
- Message: Added an analysis screen with a background UCI engine (`desktop/engine.py`, `desktop/analysis.py`).
- Action/Decision: `Button` moved to `desktop/widgets.py`. Board input now goes through `DesktopApp._board_ui()` so solving and analysis share it. No DB changes. pytest 132 passed.

## 2026. 12. 29. 12:25 - [023-025] -> [all] - releases, installers, feedback (tasks 023-025)
- Status: Resolved
- Context: M6.7, M6.8; remote `origin` is https://github.com/RedBlue-Games/custom-chess-puzzles (public)
- Message: Local `master` is pushed to `main` on GitHub. Every push there tests and builds all systems; a `v*` tag also creates a draft release.
- Action/Decision: Set the version in both `pyproject.toml` and `src/chess_puzzles/__init__.py`. Commit with the placeholder email in the local git config; the history was rewritten once before the first push, so older commit hashes in notes no longer match.

## 2026. 12. 29. - [026] -> [all] - scaling canvas and progress (task 026)
- Status: Resolved
- Context: M6.1-M6.3, M6.6, branch `task/026-ui-progress`
- Message: Desktop drawing goes through `desktop/canvas.py`; never draw on the pygame display directly. `mastery.overall_progress` is the only source of progress numbers. The stats screen moved to `desktop/stats_view.py`.
- Action/Decision: `reset_set_progress` keeps attempts and sessions. Do not tag or release versions until the user asks.

## 2026. 12. 29. - [028] -> [all] - save format and update notice (task 028)
- Status: Resolved
- Context: M6.7, branch `task/028-update-check`
- Message: `SAVE_FORMAT` in `chess_puzzles/__init__.py` tells versions whether they can open a database. Each release publishes `update.json` with its version and save format.
- Action/Decision: Prefer changes that only add to the database. Raise `SAVE_FORMAT` only when older versions can no longer use it; they then refuse to open it, and the update notice warns first. v0.1.0 and v0.2.0 predate this check, so a first raise needs care for them.

## 2026. 12. 31. - [030] -> [all] - timed rounds (task 030)
- Status: Resolved
- Context: M6.9, branch `task/030-timed-rounds`
- Message: Collections have a `mode`: `mastery` (unchanged default) or `rounds`. The desktop app submits attempts through `core/rounds.submit_attempt`, which falls back to the mastery rules.
- Action/Decision: New column `sets.mode` with a default, so `SAVE_FORMAT` stays 1. v0.3.0 opens such a database but treats a rounds collection as mastery with one solve. The legacy web UI does the same.
