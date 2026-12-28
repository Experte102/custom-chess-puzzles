# Desktop app implementation (pygame)

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Implement the pygame desktop app for solving saved puzzle collections with Woodpecker-style repetition.

## Long description

Related milestone: [M6_desktop_app.md](../milestones/M6_desktop_app.md) (M6.1-M6.4).

Build a new `src/chess_puzzles/desktop/` adapter that reuses `core` and `data`:
- Board screen: FEN render, orientation, coordinates, piece sprites, previous-move/check highlights, legal-move targets.
- Input: click-to-move and drag-drop, promotion chooser, illegal-move feedback.
- Solve flow: apply move via `core.validation` rules, auto opponent reply, update mastery (`core.mastery`), persist via `Database`.
- Collection screens: list/create/open collections (n, rating range, themes, seed randomize), continue session, restart/run-again collection.
- Summary/stats screens: session summary and `core.stats` views.

## Acceptance criteria

- `python -m chess_puzzles.desktop` launches the app.
- Desktop flow supports create/open/continue/restart collection and solving with legal-move/last-move indicators.
- Existing core/data tests still pass; new automated tests cover desktop helper logic/wiring.
- No network/CDN dependency.

## Logs

- 2026. 11. 29. [Status, Backlog -> In progress] Started implementation.
- 2026. 11. 29. [Comment] Task created from M6 planning.
- 2026. 12. 28. [Comment] Implemented pygame desktop adapter (home/new/solve/summary/stats), legal-move/last-move/check highlights, click+drag+promotion, mastery/session persistence, restart/reset flow.
- 2026. 12. 28. [Comment] Verification (wt-task014, PYTHONPATH=src): `pytest -q` 91 passed, 1 warning (existing Starlette deprecation); `ruff check .` clean; `python -c "from chess_puzzles.desktop.app import DesktopApp; print('ok')"` ok. GUI smoke used SDL dummy/pygame-ce in venv because pygame wheel unavailable for Python 3.14 here.
- 2026. 12. 28. [Status, In progress -> Finished] Ready for merge.

## Comments

- 

