# Verify end to end and finalize user docs

- Created at: 2026. 11. 29.
- Status: Backlog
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

## Comments

- This is the final integration task; do not add new features here.
- Work only in the task worktree; do not commit to master.
