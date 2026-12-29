# Feedback through GitHub issues

- Created at: 2026. 12. 29.
- Status: Finished
- Updated at: 2026. 12. 29.

## Short description

Let users report problems, ideas, and bad puzzles from the app through pre-filled GitHub issues.

## Long description

User request: "What kind of user feedback loop can we integrate into the app?", then "Lets just connect github for now then".

- **Send feedback** on the home screen and **Report puzzle** after an attempt open a GitHub issue form in the browser (`desktop/feedback.py`, `.github/ISSUE_TEMPLATE/`).
- Filled in automatically: app version, operating system, and for puzzles the ID and the moves played. The app itself sends nothing.
- If no browser opens, the link is copied to the clipboard.
- Not included: crash reports, a web form for people without a GitHub account, update notices.

## Milestone requirements

Adds **M6.8** to [M6_desktop_app.md](../milestones/M6_desktop_app.md).

## Acceptance criteria

- Links only use fields that exist in the issue forms (tested).
- `pytest` and `ruff check .` pass.

## Logs

- 2026. 12. 29. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 29. [Status, In progress -> Finished] Tests and ruff pass; both screens inspected.
