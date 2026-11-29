# Persist repository writes across restarts

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Fix the data-layer bug found during task 004: `Database.save_*` methods execute DML without committing, so sets, progress, attempts, and sessions vanish after the app restarts. Standalone maintenance task.

## Long description

Blocker posted by task 004 in `agent_resources/comms/channel.md` (2026. 11. 29. 13:45). Repro: create a set through `POST /sets/new` in one app lifetime, close it, open a fresh `Database` on the same file, and `list_sets()` is empty. Bundle initialization commits, so puzzles survive.

No milestone requirement changes and no contract shape changes. Fix `src/chess_puzzles/data/repository.py` so every `save_*` write is committed deterministically (for example `with connection:` around each write, or autocommit at connection setup). Keep `initialize()` idempotent and all public method signatures unchanged.

## Acceptance criteria

- A new regression test creates a set/progress/attempt/session, closes the database, reopens it, and finds all records intact.
- Full suite `python -m pytest` passes and `python -m ruff check .` passes.
- Existing repository tests still pass unchanged.

## Logs

- 2026. 11. 29. [Status, Backlog -> In progress] Task created from the task 004 blocker in worktree `wt-task007`.
- 2026. 11. 29. [Implementation] Wrapped all `Database.save_*` DML in `with connection:` so writes commit deterministically; signatures, contract shapes, and idempotent `initialize()` unchanged. Added `tests/data/test_persistence.py` covering set/progress/attempt/session/session state across close and reopen.
- 2026. 11. 29. [Verification] Integrated latest `master` (task 004 web shell) into `task/007-persist-writes`; `.\.venv\Scripts\python -m pytest` passed (55 tests, 1 pre-existing Starlette/httpx deprecation warning) and `.\.venv\Scripts\python -m ruff check .` passed. Appended resolution message to `agent_resources/comms/channel.md` without rewriting the 13:45 blocker.
- 2026. 11. 29. [Status, In progress -> Finished] Acceptance criteria met; branch committed locally for lead merge.
