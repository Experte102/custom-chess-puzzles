# Fix desktop launch on Python 3.14 (pygame dependency and stale editable install)

- Created at: 2026. 12. 28.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

Fix user-reported `pip install -e ".[dev]"` and `python -m chess_puzzles.desktop` failure on Windows Python 3.14, and add reproducible environment/smoke diagnostic tools so agents can reproduce and fix this class of problem themselves.

## Long description

User-reported failure on Python 3.14.3 (Windows):
1. `python -m pip install -e ".[dev]"` failed while building `pygame==2.6.1` from source (`ModuleNotFoundError: No module named 'setuptools._distutils.msvccompiler'`).
2. `python -m chess_puzzles.desktop` then failed with `ModuleNotFoundError: No module named 'chess_puzzles'`.

Investigation (task 017, worktree `wt-task017`) found **three** concrete causes:
1. **Python 3.14 pygame sdist fallback**: `pygame>=2.6` resolves on Python 3.14 to `pygame-2.6.1.tar.gz` (no `cp314` wheels exist; confirmed via `pip install --dry-run -v`). Its `setup.py` downloads SDL2 archives and fails under setuptools 84 (`setuptools._distutils.msvccompiler` removed). pip installs dependencies before the project itself, so when pygame fails, `chess-puzzles` is never installed. By contrast, `pygame-ce>=2.5.9` resolves to `pygame_ce-2.5.9-cp314-cp314-win_amd64.whl` and provides the `pygame` import package (drop-in fork).
2. **Stale editable `.pth` from deleted worktree in shared `.venv`**: task 014 ran `pip install -e` from `wt-task014` into the shared `.venv`, rewriting `__editable__.chess_puzzles-0.1.0.pth` to `C:\Users\Boldi\Documents\wt-task014\src`. After `wt-task014` was removed at M6 close-out, Python's `site` silently skipped the missing `.pth` path, so `import chess_puzzles` failed even though `pip list` showed `chess-puzzles`. Repaired by running `pip install -e . --no-deps` from the main checkout (restoring `.pth` to `chess_puzzles\src`).
3. **No `setuptools` in Python 3.12+ venv by default**: `--no-build-isolation` fails with `Cannot import 'setuptools.build_meta'` unless `setuptools` is explicitly installed in the venv; standard build-isolated `pip install -e ".[dev]"` works fine.

Changes made:
- `pyproject.toml`: environment markers `pygame-ce>=2.5.9; python_version >= '3.14'` and `pygame>=2.6; python_version < '3.14'`.
- `python -m chess_puzzles.desktop`:
  - added `--smoke` (SDL dummy driver, real `DesktopApp.init_db` + `_init_pygame` + `_draw` + `pygame.display.flip`, clean DB close before temp-dir removal via `ExitStack`, exit 0 `SMOKE OK` or exit 1 `SMOKE FAIL` + logged traceback) and `--db PATH`.
  - normal `run()` checks `pygame_available()` and prints/logs an actionable message containing the exact `sys.executable` pip command, returning 1 without a traceback; non-pygame `ModuleNotFoundError` is re-raised rather than masked.
  - switched `font_big` to `pygame.font.SysFont("segoeui", 34, bold=True)` to eliminate a `segoeuibold` font warning surfaced by `--smoke`.
- `scripts/check_env.py` (stdlib-only, runnable even when `import chess_puzzles` fails): checks Python version, `.pth` entries pointing to nonexistent directories, `chess_puzzles`/`chess`/`zstandard`/`pygame` specs (plus pygame vs pygame-ce version metadata), and active checkout `data/puzzles.csv.zst`; supports `--json` and prints exact fix commands.
- Tests: `tests/desktop/test_desktop_cli.py`, `tests/test_check_env.py` (including Windows temp-DB cleanup regression and `pyproject.toml` marker guard).
- Docs: `README.md`, `agent_resources/testing_logging_debugging.md`, `AGENTS.md` (shared-venv editable `.pth` rule), `M6_desktop_app.md` changelog.

## Milestone requirements

M6.1, M6.5 in [M6_desktop_app.md](../milestones/M6_desktop_app.md) — desktop launches with documented command on supported Python (3.11–3.14+), docs and smoke commands accurate.

## Acceptance criteria

- `pip install -e ".[dev]"` succeeds on Python 3.14 Windows in a clean venv using `pygame-ce` wheel.
- `python -m chess_puzzles.desktop --smoke` exits 0 printing `SMOKE OK` both in the main `.venv` and a clean venv (no `PYTHONPATH` needed after install).
- `scripts/check_env.py` reports `RESULT: ENV OK` (exit 0) in a healthy env and flags stale `.pth`/missing pygame with fix commands.
- Missing pygame returns exit code 1 with actionable message and no traceback.
- Full `pytest -q` and `ruff check .` pass.

## Logs

- 2026. 12. 28. [Status, Backlog -> In progress] Reproduced from user log; fixing dependency markers and adding smoke mode.
- 2026. 12. 28. [Comment] Reproduced pip resolution: `pygame>=2.6` -> `pygame-2.6.1.tar.gz` sdist build (SDL downloads + distutils failure); `pygame-ce>=2.5.9` -> `pygame_ce-2.5.9-cp314-cp314-win_amd64.whl`.
- 2026. 12. 28. [Comment] Discovered shared `.venv` `__editable__.chess_puzzles-0.1.0.pth` pointed to deleted `wt-task014\src`; verified `import chess_puzzles` failed without `PYTHONPATH`. Repaired `.pth` to main checkout `src`.
- 2026. 12. 28. [Comment] Clean Python 3.14.3 venv E2E test caught Windows `PermissionError` on temp DB cleanup (`app.close()` ran after `TemporaryDirectory` exit); fixed with `ExitStack` and added regression test.
- 2026. 12. 28. [Comment] Verification before merge (worktree, shared `.venv` with `PYTHONPATH=src` and clean venv with pytest 9.2.0/ruff 0.17.8): `pytest -q` 102 passed (1 existing Starlette warning), `ruff check .` clean; clean venv `pip install -e ".[dev]"` exit 0, `check_env.py` exit 0, `--smoke` exit 0 (run outside repo without `PYTHONPATH`); blocked-`pygame` interpreter test returned exit 1 with actionable message for both normal and `--smoke` runs.

- 2026. 12. 28. [Comment] Post-merge verification on `master` (`863cc8a`) in main `.venv` with no `PYTHONPATH`: `pip install -e ".[dev]"` exit 0; `scripts/check_env.py` -> `RESULT: ENV OK`; `python -m chess_puzzles.desktop --smoke` -> `SMOKE OK` (exit 0); `pytest -q` 102 passed, 1 existing Starlette warning; `ruff check .` clean; real windowed `python -m chess_puzzles.desktop` stayed running cleanly (terminated after 6s smoke window). Worktree `wt-task017` and temporary clean-venv test env removed.
