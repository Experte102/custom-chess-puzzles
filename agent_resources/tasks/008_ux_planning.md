# Plan usability and interaction improvements

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

User reported that the solve board and set builder are hard to use: no previous-move indicator, no legal-move indicator, no drag-to-move, unrecognizable piece glyphs, and free-text theme entry. This task creates milestone M5, breaks it into implementation tasks 009–011, and adds the small shared template hook those tasks need.

## Long description

Related milestone: [M5_usability_and_interaction.md](../milestones/M5_usability_and_interaction.md) (M5.1–M5.6). User request: "UI and UX needs significant improvements ... Find other similar parts where improvements could be made. Plan milestones, tasks, and get working on these issues!"

Additional findings from a review of the current UI:

- The board always renders rank 8 at the top even when the player is Black.
- There is no move list, no last-move highlight, and no check indication.
- Themes are entered as comma-separated free text; typos silently produce empty sets.
- `/stats` is not in the main navigation, and it renders an unfiltered list of all 5,000 puzzles.
- Drag-and-drop and promotion are missing; the SAN/UCI fallback is easy to miss.

This task owns only planning docs, `agent_resources/milestones_specification.md`, the `{% block head %}` hook in `base.html`, and the comms handoff. Implementation belongs to tasks 009–011.

## Acceptance criteria

- M5 exists with requirement IDs, acceptance criteria, related tasks, and a changelog entry.
- Tasks 009, 010, and 011 exist using the template format and reference M5 requirement IDs.
- The milestone index links M5 and records it in its changelog.
- `base.html` exposes an optional `head` block for per-page CSS/JS without changing existing page output.
- Full `pytest` and `ruff check .` still pass.

## Logs

- 2026. 11. 29. [Comment] Task created from the user's UX feedback; M5 and tasks 009–011 drafted.
- 2026. 11. 29. [Status, Backlog -> In progress] Planning work started in worktree `wt-task008`.
- 2026. 11. 29. [Comment] Verification: `pytest` 67 passed, `ruff check .` clean; docs and shared `head` template hook in place.
- 2026. 11. 29. [Status, In progress -> Finished] M5 and tasks 009–011 created and handed off in comms.
