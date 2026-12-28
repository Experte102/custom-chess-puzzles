# Desktop pivot planning and milestone setup

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Plan and document the pivot from the existing web UI to a local Python pygame desktop app, while preserving the reusable core/data layers and Woodpecker workflow.

## Long description

Related milestone: [M6_desktop_app.md](../milestones/M6_desktop_app.md) (M6.1-M6.5 planning scope).

User-requested defaults accepted:
- Desktop (pygame + python-chess) becomes the primary app; web remains legacy/untouched.
- Keep core/data/SQLite contract compatible; no puzzle generation or runtime downloads.
- Collections are saved training sets; include restart/run-again for a fresh pass.
- Keep UI minimal/readable: previous-move highlight, legal-move indicators, click/drag, promotion choice.
- Ensure common themes (mateIn2/fork/skewer/pin) are well covered; extend bundle via reproducible script if needed.

This task creates the milestone/tasks/docs baseline before implementation.

## Acceptance criteria

- M6 milestone file and index entry exist with testable requirements.
- Implementation tasks 014-016 exist with acceptance criteria.
- Project spec/changelog records the desktop pivot decision.
- Comms channel updated for the pivot.

## Logs

- 2026. 11. 29. [Status, Backlog -> In progress] Created planning worktree/task for desktop pivot.
- 2026. 11. 29. [Comment] Audited codebase: core/data/validation/mastery/stats and 5000-puzzle bundle are reusable; web UI is adapter-only.
- 2026. 11. 29. [Status, In progress -> Finished] Added M6 milestone, tasks 014-016, and project-spec pivot decision (desktop primary, web legacy).

## Comments

- Keep changes additive; avoid breaking existing tests.
