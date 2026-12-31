# Timed Woodpecker rounds

- Created at: 2026. 12. 31.
- Status: Finished
- Updated at: 2026. 12. 31.

## Short description

Let a collection be repeated in timed rounds, as the Woodpecker method describes, next to the existing "solves in a row" mode.

## Long description

The mastery mode repeats a puzzle within one run until it is solved several times in a row. The Woodpecker method instead solves the whole set once, then again and again, each time faster. This task adds that as a choice when creating a collection.

- Every puzzle comes once per round, in the same order. A miss is shown with its solution and waits for the next round.
- The first round has no time limit. Later rounds aim for half the solving time of the round before, but never less than 5 seconds per puzzle.
- While solving, the app shows the target and how far ahead or behind the user is. The summary compares the latest rounds.
- Starting over repeats only the current round; finished rounds stay.
- Round numbers and targets come from the saved sessions, so the only database change is the `sets.mode` column.

## Milestone requirements

M6.9 in [M6_desktop_app.md](../milestones/M6_desktop_app.md).

## Acceptance criteria

- A rounds collection keeps its order and gets a halved target in the next round.
- Existing collections and databases behave as before.
- `pytest` and `ruff check .` pass.

## Logs

- 2026. 12. 31. [Status, Backlog -> In progress] Created from a user request.
- 2026. 12. 31. [Comment] The web UI is legacy and was left alone: it treats a rounds collection as mastery with one solve.
- 2026. 12. 31. [Status, In progress -> Finished] Tests added in `tests/core/test_rounds.py` and `tests/desktop/test_rounds_ui.py`; screens checked at 1280x820.
