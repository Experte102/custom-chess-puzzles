# Architecture overview

Python 3.11+ application with a pure core, SQLite-backed persistence, and a server-rendered FastAPI UI. Puzzles are a curated, compressed Lichess dataset committed to the repository; the app loads them into a local SQLite database on first launch. Keep the separation between pure rules/state and side-effectful adapters.

## Module boundaries

| Layer | Location | Responsibility | Depends on |
| --- | --- | --- | --- |
| Core logic | `src/chess_puzzles/core/` | Puzzle line validation, mastery/session state transitions, stats computation | stdlib + `python-chess`; never UI, DB, or network |
| Data adapters | `src/chess_puzzles/data/` | Bundle loading, SQLite schema and repositories, deterministic set queries | core contracts, `sqlite3`, `zstandard` |
| Web adapters | `src/chess_puzzles/web/` | FastAPI routes, Jinja2 templates, static assets, health check | core + data, `fastapi`/`jinja2` |
| Tooling | `tests/`, `scripts/` | Verification, dataset curation, QA harnesses | as needed |

Plain dictionaries matching the shapes in [contracts.md](contracts.md) are used at module boundaries; no ORM objects or framework models cross into core logic.

## Data flow

`bundled CSV.zst -> data loader -> SQLite puzzles table -> deterministic set query -> core session/mastery transitions -> web render -> attempt/session persistence -> stats aggregation -> web render`

Rules:

- Core rules must not depend on UI or external services; this keeps them testable headlessly.
- Time and randomness are injected explicitly (timestamp strings, `seed`) so tests are deterministic.
- Rendering, logging, and debug overlays must not change rules or state.
- Lichess quirk: a puzzle's `moves_uci[0]` is the opponent's lead-in. The player sees the board **after** that move; the solution starts at `moves_uci[1]`. Opponent replies between player moves are applied automatically.

## Extension points

- New puzzle sources: produce the same `PuzzleRecord` shape and re-run curation.
- New set filters or scheduling strategies: add data-driven configuration without changing core signatures.
- New adapters (CLI, desktop shell): reuse core logic; only the rendering/persistence layer changes.
- Larger bundled dataset: replace `data/puzzles.csv.zst`; no schema or contract change.

## Logging and debugging

Configure logging once at web startup; modules use module-scoped loggers. Verbose/toggleable debug output must never alter game or mastery rules. See [../testing_logging_debugging.md](../testing_logging_debugging.md).
