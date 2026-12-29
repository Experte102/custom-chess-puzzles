# Release builds for Windows, Linux and macOS

- Created at: 2026. 12. 29.
- Status: Finished
- Updated at: 2026. 12. 29.

## Short description

Package the desktop app so people can run it without installing Python.

## Long description

User request: "Can we make a release for windows linux and macos so i can distribute the app easily?" The user's repository is <https://github.com/RedBlue-Games/custom-chess-puzzles> (public).

- `scripts/build_release.py` builds, archives, and checks the app for the current system with PyInstaller (`release/chess_puzzles.spec`). PyInstaller cannot cross-compile.
- `.github/workflows/release.yml` runs it on Windows x64, Linux x64, macOS arm64 and macOS x64. A `v*` tag matching the project version creates a draft release.
- The window now opens before the first puzzle import and shows its progress.
- Stockfish is not included; `release/README.txt` tells users how to add it.
- The app is unsigned, so Windows and macOS warn on first start.
- The user chose GPL-3.0-or-later for the project, matching python-chess.
- The author email in the history was replaced with a placeholder before the first push, at the user's request.

## Milestone requirements

Adds **M6.7** to [M6_desktop_app.md](../milestones/M6_desktop_app.md).

## Acceptance criteria

- Each system's archive passes the smoke check after being extracted elsewhere.
- Archives contain a README and third-party licenses.
- Pushing a version tag creates a draft GitHub release with all archives and checksums.
- `pytest` and `ruff check .` pass.

## Logs

- 2026. 12. 29. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 29. [Comment] Windows archive (22 MB) built locally; the extracted exe opened a real window in 1.8 s and finished the first import in 9.9 s. All tests and ruff pass. Linux and macOS builds have not run yet; they need the workflow on GitHub.
- 2026. 12. 29. [Status, In progress -> Finished] The `v0.1.0` tag built and checked all four systems on GitHub and created the draft release.
