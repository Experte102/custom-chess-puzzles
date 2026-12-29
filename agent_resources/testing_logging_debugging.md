# Testing, logging, and debugging

**High priority.** This environment must be easy to use and must stay maintained. If a test is awkward to write, a failure is hard to reproduce, or logs are missing, any agent may create a task in `agent_resources/tasks/`, improve the setup, update this file, and commit it. Do not work around bad tooling in silence.

## Current setup

- Language/runtime: Python 3.11+ (verified on 3.14.3).
- Dependency/environment manager: `venv` + `pip`, project installed editable with `pip install -e ".[dev]"`.
- Test runner: pytest 8.3+; fast HTTP checks with FastAPI `TestClient` (httpx).
- Lint: ruff 0.8+.
- Headless verification: pure core tests plus `TestClient` integration tests; no browser required.
- Canonical commands: see below. The same commands appear in the root `README.md`.

## Commands

Run from the repository root. Windows (PowerShell):

```text
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m chess_puzzles.desktop
```

Environment doctor (stdlib-only script; works even when `import chess_puzzles` fails):

```text
.\.venv\Scripts\python scripts\check_env.py
.\.venv\Scripts\python scripts\check_env.py --json
```

It checks Python version (>= 3.11), `.pth` files in site-packages pointing to nonexistent directories (stale editable installs), top-level imports for `chess_puzzles`, `chess`, `zstandard`, `pygame` (reporting `pygame` vs `pygame-ce` distribution/version), and the active checkout's `data/puzzles.csv.zst` bundle (resolved from the importable `chess_puzzles` package, matching `bundle_path()`). Exits 0 with `RESULT: ENV OK` or 1 with per-check fix commands.

Desktop smoke check (headless SDL dummy driver; initializes DB via `DesktopApp.init_db`, runs `DesktopApp._init_pygame`, renders one frame via `_draw` + `pygame.display.flip`, and closes the DB cleanly):

```text
.\.venv\Scripts\python -m chess_puzzles.desktop --smoke
# optional custom DB path (defaults to an auto-cleaned temp DB):
.\.venv\Scripts\python -m chess_puzzles.desktop --smoke --db path\to\test.db
```

Prints `SMOKE OK: ...` and exits 0 on success; logs full traceback and prints `SMOKE FAIL: ...` with exit code 1 on error. If pygame is missing it prints an actionable install hint and exits 1 without a traceback.

Desktop UI tests (`tests/desktop/test_desktop_ui.py`) run headless: they send real pygame events through `DesktopApp._handle_event` and call `_draw` between them. To inspect a screen visually, set `SDL_VIDEODRIVER=dummy`, call `app._draw()`, then `pygame.image.save(app.screen.surface, "out.png")`. Screens are laid out for 1280x820 and scaled by `desktop/canvas.py`; convert layout positions with `app.screen.point(pos)` before posting mouse events.

Engine tests use `tests/fixtures/stub_engine.py`, so Stockfish is not needed. UI tests set `CHESS_PUZZLES_ENGINE` to a missing file to keep an installed engine from starting.

Release build for the current system (use a dedicated environment, because it bundles what is installed there):

```text
python -m pip install -e ".[build]"
python scripts/build_release.py
```

It writes an archive and installer to `dist/release` (the Windows installer is skipped without Inno Setup 6), extracts it to a temporary folder, runs the packaged `--smoke`, and prints `RELEASE OK`. `.github/workflows/release.yml` does this for every system and also installs, starts, and removes the Windows and Linux packages.

### Known pitfalls (diagnosed 2026-12-28)

- **Python 3.14 + `pygame>=2.6` source build failure**: pygame 2.6.1 publishes no `cp314` wheels, so pip falls back to `pygame-2.6.1.tar.gz` (and tries to download SDL2 dev archives during build), failing with `ModuleNotFoundError: No module named 'setuptools._distutils.msvccompiler'`. Because pip installs dependencies before the project itself, an aborted dependency build leaves `chess-puzzles` uninstalled (`No module named 'chess_puzzles'`). Fix: `pyproject.toml` uses markers — `pygame-ce>=2.5.9; python_version >= '3.14'` (prebuilt `cp314` wheel providing the `pygame` module) and `pygame>=2.6; python_version < '3.14'`. To verify wheel resolution without building: `python -m pip install --dry-run --ignore-installed --no-deps -v pygame-ce` and check for a `.whl` (not `.tar.gz`).
- **Shared `.venv` overwritten by worktree editable installs**: running `pip install -e .` inside a git worktree that shares a `.venv` rewrites `__editable__.chess_puzzles-*.pth` to `<worktree>\src`. After the worktree is deleted, Python's `site` module silently skips the missing path, so `import chess_puzzles` raises `ModuleNotFoundError` even though `pip list` still lists `chess-puzzles`. In worktrees use `PYTHONPATH=src` with the shared venv or create a dedicated venv. To repair a shared venv, run `<shared-venv>\Scripts\python -m pip install -e ".[dev]"` from the main checkout. `scripts\check_env.py` flags broken `.pth` paths.
- **No `setuptools` in Python 3.12+ venvs by default**: `python -m venv` only seeds `pip`. Standard `pip install -e .` uses build isolation (installs `setuptools>=68` into an isolated env); `--no-build-isolation` fails with `Cannot import 'setuptools.build_meta'` unless you first `pip install setuptools` into the venv.

Legacy web UI (optional): `.\.venv\Scripts\python -m chess_puzzles.web`

POSIX equivalent: use `.venv/bin/python` instead of `.venv\Scripts\python`.

Targeted run, e.g. one feature area:

```text
.\.venv\Scripts\python -m pytest tests/core -q
```

Smoke check while the server runs: open `http://127.0.0.1:8000/health` and expect `{"status":"ok"}`, then `http://127.0.0.1:8000/` for the dashboard. The automated `tests/test_smoke.py` runs as part of the full pytest command: it starts from a fresh temporary database, loads the real committed 50,000-puzzle bundle, creates a set, solves a puzzle over HTTP, and checks the session summary and stats pages. It needs no network or manual import.

From a clean checkout, these commands must work as written. Keep this section in sync with the root `README.md`.

## Conventions to follow

- One test file per module or feature area; test names state the behaviour, not the implementation.
- Deterministic tests: seed any randomness, pass time/step counts explicitly, and record the seed in failure notes.
- Use small CSV fixtures in `tests/fixtures/` for data/core tests; never depend on a network download in tests.
- Prefer testing pure logic over UI, network, or rendering. Use a headless/dummy mode only for integration checks.
- Use the standard logging facility (`logging.getLogger(__name__)`); configure handlers in one place at web startup, not inside individual modules.
- Log levels: `DEBUG` for detailed state useful when reproducing a bug, `INFO` for significant events, `WARNING` for recoverable problems, `ERROR` for failures. Avoid `print()` in committed code.
- Include relevant state (for example seed and current step) in debug logs so a failure can be replayed as a test.
- Debug overlays and verbose logging must be toggleable and must not change product rules.

## Maintenance rule

- Any agent can add a task for test/log/debug improvements; treat it as high-priority work, not optional polish.
- When improving the environment: add or update tests, update this document and root `README.md` if commands change, update the related milestone's task list, then commit.
- Keep this document accurate: if a command or convention stops working, fix it in the same task.

## Changelog

- 2026. 12. 29. — Task 023: added release builds; `--smoke` now also fails when piece sprites are missing.
- 2026. 12. 28. — Task 022: added a stub UCI engine for analysis tests.
- 2026. 12. 28. — Task 019: bundle grown to 50,000 puzzles; existing databases import a changed bundle on start (`PRAGMA user_version` holds its checksum).
- 2026. 12. 28. — Task 018: added event-driven headless desktop UI tests and documented how to capture desktop screenshots.
- 2026. 12. 28. — Task 017: Python 3.14 uses `pygame-ce` wheel instead of source-building `pygame`; added `scripts/check_env.py` environment doctor, `python -m chess_puzzles.desktop --smoke` headless smoke command, and documented shared-venv `.pth` pitfalls.
- 2026. 12. 28. — Refreshed committed bundle to 10,000 curated Lichess CC0 puzzles (task 015), with >= 1,500 each of `mateIn2`, `fork`, `pin`, `skewer`; smoke test asserts `>= 5000` loaded puzzles instead of an exact size.
- 2026. 11. 29. — Version 3: documented the automated real-bundle end-to-end smoke test and confirmed the committed bundle contains 5,000 puzzles.
- 2026. 11. 29. — Version 2: Python/pytest/ruff commands, venv setup, and TestClient-based headless verification documented.
- 2026. 11. 29. — Version 1: template placeholder created.
