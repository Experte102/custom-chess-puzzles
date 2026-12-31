# Contracts

Stable interfaces and data shapes shared across modules or teams. Add an entry here when two agents depend on the same shape; post the change in [../comms/channel.md](../comms/channel.md) when it lands.

All shapes are plain JSON-serializable dictionaries. Timestamps are ISO-8601 UTC strings, e.g. `2026-11-29T12:00:00Z`. `None` means absent/not yet assigned. Consumers must tolerate missing optional fields while contracts evolve.

## PuzzleRecord

- **Owner:** data adapter (task 002)
- **Shape:** `{"puzzle_id": str, "fen": str, "moves_uci": list[str], "rating": int, "rating_deviation": int, "popularity": int, "plays": int, "themes": list[str], "game_url": str, "opening_tags": list[str]}`
- **Guarantees:** `puzzle_id` unique; `fen` parses as a chess position; `moves_uci` has at least two legal UCI moves; element 0 is the opponent lead-in, elements 1+ alternate player/opponent moves ending with a player move; `themes` and `opening_tags` may be empty.
- **Consumers:** core line validation, web rendering, stats aggregation.

## TrainingSet

- **Owner:** data adapter (task 002); created by web adapter (task 004)
- **Shape:** `{"set_id": int | None, "name": str, "rating_min": int | None, "rating_max": int | None, "themes_any": list[str], "count": int, "seed": int, "mastery_target": int, "created_at": str, "mode": "mastery" | "rounds"}`
- **Guarantees:** `mode` defaults to `"mastery"`; `"rounds"` sets have `mastery_target` 1; `count >= 1`, `mastery_target >= 1`, `seed` always present; `set_id` is `None` before persistence. Same spec over the same bundle yields the same puzzle selection.
- **Consumers:** set builder, session start, stats.

## PuzzleProgress

- **Owner:** core logic (task 003); persisted by data adapter (task 002)
- **Shape:** `{"puzzle_id": str, "set_id": int, "correct_streak": int, "graduated": bool, "attempts": int, "last_attempt_at": str | None}`
- **Guarantees:** `correct_streak >= 0`; `graduated` is true exactly when `correct_streak >= mastery_target`; a failed attempt resets `correct_streak` to 0 and leaves `graduated` false.
- **Consumers:** session scheduler, web progress display.

## AttemptRecord

- **Owner:** core logic (task 003); persisted by data adapter (task 002)
- **Shape:** `{"attempt_id": int | None, "set_id": int, "session_id": int, "puzzle_id": str, "solved": bool, "moves_played": list[str], "duration_ms": int, "occurred_at": str}`
- **Guarantees:** `duration_ms >= 0`; `moves_played` contains only the player's UCI moves; `solved` is true only when the full solution line was played correctly.
- **Consumers:** session summaries, per-puzzle history, streak calculation.

## SessionSummary

- **Owner:** core logic (task 003); persisted by data adapter (task 002)
- **Shape:** `{"session_id": int, "set_id": int, "started_at": str, "finished_at": str, "puzzles_attempted": int, "solved": int, "failed": int, "accuracy": float, "duration_ms": int}`
- **Guarantees:** `puzzles_attempted = solved + failed`; `accuracy` in `[0.0, 1.0]`, with `0.0` when nothing was attempted; `duration_ms >= 0`.
- **Consumers:** session summary page, personal bests.

## StatsSnapshot

- **Owner:** core logic (task 003); rendered by web adapter (task 005)
- **Shape:** `{"total_puzzles": int, "total_attempts": int, "total_solved": int, "overall_accuracy": float, "current_daily_streak": int, "longest_daily_streak": int, "longest_solve_streak": int, "best_session_accuracy": float, "fastest_solve_ms": int | None, "by_theme": dict[str, dict], "by_rating_band": dict[str, dict]}` where each band/theme value is `{"attempts": int, "solved": int, "accuracy": float}`.
- **Guarantees:** rating band keys are exactly `0-1199`, `1200-1599`, `1600-1999`, `2000+`; all accuracies in `[0.0, 1.0]`; `fastest_solve_ms` is `None` when no successful solve exists; a daily streak counts consecutive calendar days with at least one attempt ending today or yesterday.
- **Consumers:** stats dashboard.

## Solving semantics (shared rule)

- Apply `moves_uci[0]` to `fen` to get the player's starting position; the player then plays `moves_uci[1]`, `moves_uci[3]`, ... while the app applies `moves_uci[2]`, `moves_uci[4]`, ... automatically.
- A puzzle is solved only if every player move matches the solution, except that for a mate-in-one any delivered checkmate counts as correct.
- Any other player move is a failed attempt: reveal the solution, reset the correct streak to 0, and requeue the puzzle for a later point in the session.
- In a timed round (`core/rounds.py`, set mode `"rounds"`) each puzzle comes once in a fixed order, so a failed puzzle is not requeued. One session is one round; a session with at least `count` attempts is a finished round. The round number and target time are derived from the finished sessions and copied to the session state as `round` and `target_ms`.

## Repository API (`src/chess_puzzles/data/repository.py`)

- **Owner:** data adapter (task 002)
- **Shape:** `class Database` constructed with `db_path: Path`; methods `initialize()`, `close()`, `find_puzzles(spec) -> list[dict]`, `get_puzzle(puzzle_id) -> dict | None`, `save_set(spec) -> dict`, `get_set(set_id) -> dict | None`, `list_sets() -> list[dict]`, `delete_set(set_id) -> None` (also deletes the set's progress, attempts, and sessions), `save_progress(progress) -> None`, `get_progress(set_id) -> list[dict]`, `save_attempt(attempt) -> dict`, `get_attempts(set_id=None) -> list[dict]`, `save_session(session) -> dict`, `get_session(session_id) -> dict | None`, `save_session_state(session_id, state) -> None`, `load_session_state(session_id) -> dict | None`, `list_sessions(set_id=None) -> list[dict]`.
- **Guarantees:** `initialize()` is idempotent and imports each bundle version only once, adding missing puzzles to existing databases; sets saved before such an upgrade keep their puzzles (`set_puzzles`), which `find_puzzles` returns when given their `set_id`; `save_*` assigns and returns integer IDs where the input has `None`; all inputs/outputs are plain dicts matching the contracts above; session state is stored as JSON.
- **Consumers:** web app factory and routes (tasks 004, 005), smoke test (task 006).

## Notes

- Prefer plain data structures at boundaries.
- Additive-only changes are safer: keep existing field names when adding new ones.
- Consumers should handle missing optional fields defensively when contracts are still evolving.
