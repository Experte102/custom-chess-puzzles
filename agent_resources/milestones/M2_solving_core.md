# M2 — Solving core logic

- Status: Done
- Goal: Pure, deterministic rules decide whether a solution is correct, when a puzzle is mastered, and what the stats are.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- [Done] **M2.1 — Line validation.** Applying Lichess move lines follows the shared rule in [contracts.md](../architecture/contracts.md): opponent lead-in first, then alternating player moves and automatic opponent replies. Any wrong player move fails the attempt; any checkmate counts for a mate-in-one.
  - Acceptance: unit tests cover a normal multi-move solution, a wrong move, a mate-in-one solved by a different mating move, and illegal moves.
- [Done] **M2.2 — Mastery scheduler.** A set session queues not-yet-graduated puzzles in seeded order; a correct attempt increments the consecutive streak and graduates at the target; a failed attempt resets the streak to zero and requeues the puzzle later in the session.
  - Acceptance: unit tests with injected seed and clock prove ordering, streak changes, graduation, requeue, and session completion.
- [Done] **M2.3 — Records and stats.** Pure functions build attempt records, session summaries, and a stats snapshot covering per-puzzle history/accuracy, session history, theme and rating-band breakdown, daily streaks, longest solve streak, and personal bests.
  - Acceptance: unit tests with fixed timestamps verify each statistic, including empty-data defaults.

## Related tasks

- [003_solving_core.md](../tasks/003_solving_core.md) — M2.1–M2.3.

## Out of scope

- UI, HTTP routes, SQLite persistence, and dataset curation.

## Changelog

- 2026. 11. 29. — Version 1: requirements created from the agreed mastery-threshold repetition model and four stat areas.
- 2026. 11. 29. — Version 2: M2.1–M2.3 implemented and marked Done after 22 passing tests and a clean ruff run.
