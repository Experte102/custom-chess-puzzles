# Verify end to end and finalize user docs

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Run the full app from a fresh database, add an automated end-to-end smoke test, and make sure the README and verification docs match reality.

## Long description

Scope: M4.1–M4.3 in [M4_verification_and_docs.md](../milestones/M4_verification_and_docs.md). Acceptance criteria quoted from the milestone:

- "the smoke test passes with the documented command and needs no network or manual import."
- "commands in the README match `testing_logging_debugging.md` and were run successfully."
- "`python -m pytest` and `python -m ruff check .` both exit successfully."

Implement `tests/test_smoke.py`: with a temporary DB path and the real committed bundle, create an app via `create_app`, check `/health`, create a set with a small seed and count, solve at least one puzzle through the HTTP flow using its known solution (read the line from the bundle), check the session summary, and confirm the stats page reflects the attempt. No network and no manual CSV import.

Review and update `README.md` and `agent_resources/testing_logging_debugging.md` so commands, layout, and feature descriptions are accurate. Verify the bundled puzzle count and attribution. Run the complete verification suite and record the results in this task's log. Update the related milestone files: prepend `[Done]` only to requirements whose acceptance criteria actually pass, and mark M3/M4 statuses where fully complete.

## Acceptance criteria

- `python -m pytest` and `python -m ruff check .` both exit 0 in a clean worktree.
- `tests/test_smoke.py` passes without network access.
- README quick start works from a clean checkout and states that puzzles are bundled and no import is needed.

## Logs

- 2026. 11. 29. [Comment] Task created by the planning agent.
- 2026. 11. 29. [Comment] Task claimed in worktree `wt-task006` on branch `task/006-final-verification`; starting M4.1–M4.3.
- 2026. 11. 29. [Verification] Added `tests/test_smoke.py`: fresh temporary DB, real committed bundle (5,000 puzzles), fixed seed 17/count 1, `/health`, set creation, solve via known bundle line, session summary, and `/stats` attempt assertions. No network or monkeypatched fixture bundle. Targeted run passed.
- 2026. 11. 29. [Verification] Environment created with the documented `python -m venv .venv` and `.\.venv\Scripts\python -m pip install -e ".[dev]"`. Documented full commands run successfully: `.\.venv\Scripts\python -m pytest` (67 passed, one non-blocking Starlette/httpx deprecation warning from dependencies) and `.\.venv\Scripts\python -m ruff check .` (All checks passed).
- 2026. 11. 29. [Verification] Real server smoke: ran `python -m chess_puzzles.web` with a temporary HOME/USERPROFILE (no env override exists in the app), confirmed `/health` returned `{"status":"ok"}` and `/` returned 200, and confirmed the temp `.chess_puzzles/puzzles.db` was created. Process stopped and temp directory removed; the default user DB was untouched.
- 2026. 11. 29. [Docs] Corrected README bundle count to exactly 5,000 puzzles; aligned README and `testing_logging_debugging.md` with the automated smoke test and verified commands; marked M1–M4 `Done` in `milestones_specification.md` with a dated changelog line.
- 2026. 11. 29. [Result] M4.1–M4.3 accepted and prepended `[Done]`; M4 status `Done`. No blockers or scope deviations.

## Comments

- This is the final integration task; do not add new features here.
- Work only in the task worktree; do not commit to master.
