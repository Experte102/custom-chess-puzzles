# Engine analysis after a puzzle

- Created at: 2026. 12. 28.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

Let the user analyse a puzzle with a local UCI engine once it is solved or failed.

## Long description

User request: "I need some sort of option to analyze puzzles after i solved them or failed them". The user approved the design and the Stockfish 19 download.

- `desktop/engine.py`: finds the engine and runs it on a worker thread; the UI never waits for it.
- `desktop/analysis.py`: move navigation model and the analysis screen (`AnalysisView` mixin of `DesktopApp`).
- Stockfish (GPLv3) is a separate program in `~/.chess_puzzles/engine`. It is not committed or bundled.

## Milestone requirements

Adds **M6.6** to [M6_desktop_app.md](../milestones/M6_desktop_app.md); engine analysis was previously out of scope.

## Acceptance criteria

- Analyze appears only after an attempt is finished.
- The user can step through the solution and their own moves, and play any legal move for either side.
- Evaluation bar, top three lines and best-move arrow update without blocking the UI.
- Analysis never changes attempts, progress, or stats.
- Without an engine the board still works and the panel says what to install.
- `pytest` and `ruff check .` pass without Stockfish installed.

## Logs

- 2026. 12. 28. [Status, Backlog -> In progress] Created from user request. Installed the official `stockfish-windows-x86-64-universal.zip` (sf_19); its SHA-256 matched the digest published by GitHub.
- 2026. 12. 28. [Status, In progress -> Finished] pytest 132 passed with a stub engine, ruff clean. Checked with real Stockfish 19: finds a sample puzzle's solution, worst frame 35 ms while analysing, survives rapid stepping, no process left after closing. Screens inspected.
