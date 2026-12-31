# Chess Puzzles — local Woodpecker-style trainer

A small, offline-friendly chess puzzle trainer. It ships with thousands of curated Lichess tactics puzzles, lets you build a set by rating and theme, and repeats that set until each puzzle is solved correctly several times in a row. Results and stats are stored locally.

No puzzle generation, no downloads, no account setup: start the app and solve.

## Features

- Bundled puzzle database (50,000 curated puzzles, CC0 from Lichess, including 7,500+ each of mate-in-2, fork, pin, and skewer; see [data/README.md](data/README.md)), auto-loaded on first launch. Existing databases gain new puzzles automatically after an update; saved collections keep their puzzles.
- Collection builder: choose count/rating range/themes/seed/mastery and save collections for repeated runs.
- Timed rounds (Woodpecker method): solve the whole collection once per round, each round aiming for half the time of the one before. Choose this instead of the mastery loop when you create a collection.
- Mastery loop: a puzzle is mastered after several solves in a row; a mistake sets only that puzzle back. The progress bar grows with every solve.
- Update notice: the home screen shows when a newer release is out and links to the download. Progress is backed up before a new version first uses it.
- Full screen (F11 or the button at the top right) and a freely resizable window.
- Stats: per-puzzle history and accuracy, session summaries, theme/rating breakdown, streaks, and personal bests; and recent or missed puzzles as small boards that open for review and analysis.
- Readable board with local piece sprites, played from your side of the board, with coordinates, previous-move/check highlights, legal-move hints, a SAN move list, and automatic opponent replies.
- **Send feedback** and **Report puzzle** open a pre-filled GitHub issue in your browser; nothing is sent until you submit it.
- Click a piece or drag it to a highlighted destination; promotions offer a local chooser, and SAN/UCI text entry remains available.

## Download

Get the installer for Windows, macOS, or Linux from the [latest release](https://github.com/RedBlue-Games/custom-chess-puzzles/releases/latest). No Python needed.

## Run from source (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m chess_puzzles.desktop
```

`pip install -e ".[dev]"` installs `pygame` on Python 3.11–3.13 and the drop-in compatible `pygame-ce` wheel on Python 3.14+ (which has prebuilt Python 3.14 wheels, so no C compiler is needed). Always launch with `.venv\Scripts\python`, not a global `python`.

Desktop app (pygame + python-chess): create/open/delete collections with a searchable theme dropdown, solve with click/drag moves, legal-move and previous-move highlights, and track stats locally.

Legacy web UI (still available): `.\.venv\Scripts\python -m chess_puzzles.web` then open <http://127.0.0.1:8000/>.

### Building a release

`python -m pip install -e ".[build]"`, then `python scripts/build_release.py`, creates the archive and installer for the current system in `dist/release` (the Windows installer needs [Inno Setup 6](https://jrsoftware.org/isinfo.php)). On GitHub, pushing a tag that matches the version in `pyproject.toml` and `src/chess_puzzles/__init__.py` (for example `v0.1.0`) builds and tests the Windows, Linux, and macOS installers and creates a draft release to review and publish.

### Engine analysis (optional)

After you solve or fail a puzzle, **Analyze** opens a board with engine evaluation. It needs a UCI engine such as [Stockfish](https://stockfishchess.org/download/) (GPLv3, not bundled). Put the executable in `%USERPROFILE%\.chess_puzzles\engine`, or have `stockfish` on `PATH`, or set `CHESS_PUZZLES_ENGINE` to its full path.

### Troubleshooting install or launch

Run these from the repository root with the same `.venv` interpreter that fails:

```powershell
# 1. Environment doctor: works even when `import chess_puzzles` fails.
#    Checks Python version, stale editable .pth paths (e.g. deleted worktrees),
#    package imports (pygame/pygame-ce, chess, zstandard), and puzzle bundle.
.\.venv\Scripts\python scripts\check_env.py

# 2. Headless desktop smoke check: initializes DB + pygame (SDL dummy driver),
#    renders one frame, and exits 0 printing `SMOKE OK` (or exits 1 with logs).
.\.venv\Scripts\python -m chess_puzzles.desktop --smoke
```

Common causes of `ModuleNotFoundError`:

- `No module named 'chess_puzzles'`: the editable install did not finish (for example because `pip install -e ".[dev]"` aborted on a dependency), you used the wrong Python interpreter, or `.venv` was overwritten by an editable install from a temporary worktree that was later deleted. Re-run `.\.venv\Scripts\python -m pip install -e ".[dev]"` from this repository root and check `scripts\check_env.py`.
- `No module named 'pygame'`: run `.\.venv\Scripts\python -m pip install pygame-ce` on Python 3.14+ (or `pygame` on Python 3.11–3.13).

On POSIX systems use `.venv/bin/python` instead of `.venv\Scripts\python`.

The local database is created automatically on first launch. No import step is needed.

## Verification

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
```

Health check while the server runs: <http://127.0.0.1:8000/health> returns `{"status":"ok"}`. The automated `tests/test_smoke.py` covers the same HTTP flow from a fresh temporary database using the real committed bundle; it needs no network or import step. See [agent_resources/testing_logging_debugging.md](agent_resources/testing_logging_debugging.md) for details.

## Layout

```text
src/chess_puzzles/
  core/           pure rules: validation, mastery, sessions, stats
  data/           bundle loader, SQLite storage, deterministic set queries
  web/            FastAPI app, Jinja2 templates, static assets
data/puzzles.csv.zst   curated puzzle bundle committed to the repo
tests/                 pytest suite and small fixtures
agent_resources/       product direction, milestones, tasks, contracts, comms
```

## License

Chess Puzzles is licensed under the GNU GPL, version 3 or later; see [LICENSE](LICENSE). It uses [python-chess](https://github.com/niklasf/python-chess), which has the same license.

## Artwork license

The desktop piece sprites are Colin M. L. Burnett's ("Cburnett") chess pieces, used under the 3-clause BSD license; see [NOTICE.txt](src/chess_puzzles/desktop/assets/pieces/NOTICE.txt). Rebuild them offline with `python scripts/build_desktop_sprites.py`.

## Data source and license

Puzzles are a curated subset of the [Lichess open puzzle database](https://database.lichess.org/), published under the Creative Commons **CC0** license. Puzzle IDs, game links, and theme tags are preserved. No puzzles are generated by this project.

## Development workflow

All work is task-driven and follows [agent_workflow.md](agent_resources/agent_workflow.md). Tasks live in `agent_resources/tasks/`. Agents use separate git worktrees and coordinate via `agent_resources/comms/channel.md`. Product direction is in [agent_resources/project_specification.md](agent_resources/project_specification.md); milestones are indexed in [agent_resources/milestones_specification.md](agent_resources/milestones_specification.md).
