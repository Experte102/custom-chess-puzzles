# Bundle the puzzle dataset and build local storage

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Curate thousands of puzzles from the open Lichess database into a committed compressed bundle, load it into SQLite automatically on first launch, and expose deterministic set queries. No user import step.

## Long description

Scope: M1.1–M1.4 in [M1_puzzle_data.md](../milestones/M1_puzzle_data.md). Acceptance criteria quoted from the milestone:

- "bundle exists; loader reports at least 5,000 unique puzzle IDs; curation is reproducible from a recorded seed; no network access is needed at runtime."
- "a test with a temporary database path loads twice and the puzzle count stays unchanged."
- "tests prove identical results for identical specs, filter correctness, and no matches behaviour."
- "a test validates the entire committed bundle and reports any invalid row."

Source: `https://database.lichess.org/lichess_db_puzzle.csv.zst` (~310 MB, CC0, verified accessible). Download it **once during this task** into the approved temp directory (`C:\Users\Boldi\AppData\Local\Temp\opencode`); never commit the raw source. Use `zstandard` to stream-decompress and `csv` to parse. Columns: `PuzzleId,FEN,Moves,Rating,RatingDeviation,Popularity,NbPlays,Themes,GameUrl,OpeningTags,DailyDate`.

Curation (record the algorithm in `scripts/curate_puzzles.py`, seed `20261129`): select 5,000+ unique puzzles with legal FENs and at least two moves; spread across rating bands `0-1199`, `1200-1599`, `1600-1999`, `2000+` (roughly 1000/1500/1500/1000); ensure major themes (fork, pin, skewer, discovery, mate, advantage, middlegame, endgame) appear. Write `data/puzzles.csv.zst` with the original CSV header and selected rows, preserving all fields.

Implement in `src/chess_puzzles/data/`:

- `bundle.py`: `bundle_path() -> Path`, `iter_bundle_puzzles(path=None) -> Iterator[dict]` yielding `PuzzleRecord` dicts from the committed bundle; `validate_puzzle(puzzle) -> None` raising on invalid data (legal FEN, legal moves, id, >= 2 moves).
- `repository.py`: `class Database` with `__init__(db_path: Path)`, `initialize()` (idempotent schema + bundle load), `close()`, and methods `find_puzzles(spec: dict) -> list[dict]`, `get_puzzle(puzzle_id) -> dict | None`, `save_set(spec) -> dict`, `get_set(set_id) -> dict | None`, `list_sets() -> list[dict]`, `save_progress(progress) -> None`, `get_progress(set_id) -> list[dict]`, `save_attempt(attempt) -> dict`, `get_attempts(set_id=None) -> list[dict]`, `save_session(session) -> dict`, `get_session(session_id) -> dict | None`, `save_session_state(session_id, state: dict) -> None`, `load_session_state(session_id) -> dict | None`, `list_sessions(set_id=None) -> list[dict]`.
- `find_puzzles` filters by `rating_min`/`rating_max` and `themes_any` (a puzzle matches if it has any requested theme), then samples `count` with `random.Random(spec["seed"])`; results are stable for the same spec and bundle.

All shapes follow [contracts.md](../architecture/contracts.md). Use plain dicts; no framework models in the data layer. Configure module loggers, no `print()`.

## Acceptance criteria

- `data/puzzles.csv.zst` exists with at least 5,000 unique valid puzzles and the curation script documents its seed and source URL.
- `python -m pytest tests/data -q` passes: full-bundle validation, idempotent initialization with a temp DB, filter/seed/no-match queries, and round-trip persistence for sets/progress/attempts/sessions.
- `python -m ruff check src/chess_puzzles/data scripts tests/data` passes.
- Runtime code never downloads or needs the source file.

## Logs

- 2026. 11. 29. [Comment] Task created by the planning agent.
- 2026. 11. 29. [Comment] Started in worktree `wt-task002` on branch `task/002-bundled-dataset`; implementing M1.1–M1.4.
- 2026. 11. 29. [Verification] Downloaded the CC0 source once to the approved temp folder; curated 5,000 unique valid puzzles (1000/1500/1500/1000 by rating band) into `data/puzzles.csv.zst` (337,311 bytes), with all original CSV fields preserved. Re-running `scripts/curate_puzzles.py` with seed 20261129 produced the identical SHA-256 (`AED118A54D73F547E3426724F037D4941CFD92022C3AA56C8993BE85F37D848E`). Lichess has no literal `discovery` theme; `discoveredAttack`/`discoveredCheck` are counted as discovery for selection and verification while raw theme values stay unchanged (documented in the script, `data/README.md`, and the M1 changelog).
- 2026. 11. 29. [Verification] In `.venv`: `python -m pytest` → 15 passed; `ruff check .` → all checks passed. Covers every committed puzzle, idempotent initialization, seeded/filter/no-match queries, and set/progress/attempt/session/session-state round-trips.

## Comments

- Coordinate through the comms channel before changing any contract shape.
- Work only in the task worktree; do not commit to master.
