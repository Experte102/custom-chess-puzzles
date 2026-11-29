# M1 — Bundled puzzle data and storage

- Status: Done
- Goal: A fresh install has thousands of solvable puzzles available locally with no user import step.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- [Done] **M1.1 — Curated bundled dataset.** A deterministic curation script selects about 5,000 puzzles from the CC0 Lichess puzzle database, spread across rating bands and major themes, and commits a compressed bundle at `data/puzzles.csv.zst` with attribution in the README.
  - Acceptance: bundle exists; loader reports at least 5,000 unique puzzle IDs; curation is reproducible from a recorded seed; no network access is needed at runtime.
- [Done] **M1.2 — Automatic first-launch initialization.** The app creates its local SQLite database and loads the bundle automatically on first use; later launches do not duplicate rows.
  - Acceptance: a test with a temporary database path loads twice and the puzzle count stays unchanged.
- [Done] **M1.3 — Deterministic set query.** Given a `TrainingSet` spec, the data layer returns that many `PuzzleRecord` dictionaries filtered by rating range and themes, sampled with the set's seed; empty results return an empty list.
  - Acceptance: tests prove identical results for identical specs, filter correctness, and no matches behaviour.
- [Done] **M1.4 — Bundle validation.** Every bundled puzzle has a legal FEN, legal UCI moves, unique ID, and at least one player move after the opponent lead-in.
  - Acceptance: a test validates the entire committed bundle and reports any invalid row.

## Related tasks

- [002_bundled_puzzle_dataset.md](../tasks/002_bundled_puzzle_dataset.md) — M1.1–M1.4.

## Out of scope

- User-facing CSV import, puzzle generation, engine analysis, and online downloads.

## Changelog

- 2026. 11. 29. — Version 1: requirements created from user decision to ship puzzles ready to solve.
- 2026. 11. 29. — M1.1–M1.4 completed in task 002; all acceptance criteria verified by tests. Lichess' `discoveredAttack`/`discoveredCheck` are counted as the discovery theme without changing the stored raw `Themes` values.
