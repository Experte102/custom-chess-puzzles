# Desktop verification and docs

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Run final verification for the desktop pivot and update user/developer docs.

## Long description

Related milestone: [M6_desktop_app.md](../milestones/M6_desktop_app.md) (M6.5).

After implementation tasks, run full pytest/ruff and a desktop smoke run, update README/testing docs with desktop commands, and mark milestone/task statuses based on evidence.

## Acceptance criteria

- `python -m pytest` and `python -m ruff check .` pass.
- README and `agent_resources/testing_logging_debugging.md` include desktop run/test commands.
- M6 requirements marked done only with evidence.

## Logs

- 2026. 11. 29. [Comment] Task created from M6 planning.
- 2026. 12. 28. [Status, Backlog -> In progress] Verified merged desktop pivot on master.
- 2026. 12. 28. [Comment] `pytest -q` 91 passed, 1 warning (existing Starlette deprecation). `ruff check .` clean. Desktop import + SDL dummy draw smoke passed.
- 2026. 12. 28. [Status, In progress -> Finished] README/testing docs updated; M6 marked done.

## Comments

- 
