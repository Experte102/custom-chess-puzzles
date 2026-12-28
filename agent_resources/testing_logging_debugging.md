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

Legacy web UI (optional): `.\.venv\Scripts\python -m chess_puzzles.web`

POSIX equivalent: use `.venv/bin/python` instead of `.venv\Scripts\python`.

Targeted run, e.g. one feature area:

```text
.\.venv\Scripts\python -m pytest tests/core -q
```

Smoke check while the server runs: open `http://127.0.0.1:8000/health` and expect `{"status":"ok"}`, then `http://127.0.0.1:8000/` for the dashboard. The automated `tests/test_smoke.py` runs as part of the full pytest command: it starts from a fresh temporary database, loads the real committed 10,000-puzzle bundle, creates a set, solves a puzzle over HTTP, and checks the session summary and stats pages. It needs no network or manual import.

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

- 2026. 12. 28. — Refreshed committed bundle to 10,000 curated Lichess CC0 puzzles (task 015), with >= 1,500 each of `mateIn2`, `fork`, `pin`, `skewer`; smoke test asserts `>= 5000` loaded puzzles instead of an exact size.
- 2026. 11. 29. — Version 3: documented the automated real-bundle end-to-end smoke test and confirmed the committed bundle contains 5,000 puzzles.
- 2026. 11. 29. — Version 2: Python/pytest/ruff commands, venv setup, and TestClient-based headless verification documented.
- 2026. 11. 29. — Version 1: template placeholder created.
