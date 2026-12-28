# Delete a collection

- Created at: 2026. 12. 28.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

Let the user delete a saved collection from the desktop collections screen.

## Long description

User request: "Please add delete set option". Each collection row gets a Delete button. Deleting cannot be undone and also removes the collection's progress, sessions, and attempts, so a dialog asks first.

## Milestone requirements

Extends [M6_desktop_app.md](../milestones/M6_desktop_app.md) **M6.3** (collections).

## Acceptance criteria

- Delete asks for confirmation; Cancel, Esc, or clicking outside changes nothing.
- Confirming removes the set and all its rows in every table; other sets and the puzzles are untouched.
- `pytest` and `ruff check .` pass; docs updated.

## Logs

- 2026. 12. 28. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 28. [Status, In progress -> Finished] Added `Database.delete_set`, the Delete button, and a confirmation dialog. pytest 122 passed, ruff clean, dialog checked in a screenshot.
