# Confirm before restarting a collection

- Created at: 2026. 12. 28.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

"Run again" and "Restart run" permanently wipe a collection's progress, so ask first.

## Long description

User approved adding the task 020 confirmation dialog to both buttons. A collection with no attempts has nothing to lose, so it restarts without asking.

## Milestone requirements

Extends [M6_desktop_app.md](../milestones/M6_desktop_app.md) **M6.3** (restart).

## Acceptance criteria

- Restarting a collection with attempts asks first on every screen; cancelling changes nothing.
- `pytest` and `ruff check .` pass.

## Logs

- 2026. 12. 28. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 28. [Status, In progress -> Finished] Generalised the delete dialog to `pending_confirm`; both restart buttons use it. pytest 123 passed, ruff clean, dialog checked in a screenshot.
