# Larger puzzle bundle and upgrade of existing databases

- Created at: 2026. 12. 28.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

Grow the bundled puzzle set from 10,000 to 50,000 and make existing local databases receive new bundles.

## Long description

User request: "can you add more puzzles to the database?"

Finding: `Database.initialize()` skipped the import whenever any puzzle existed, so databases created before task 015 still had 5,000 puzzles. Growing the bundle alone would not reach existing users.

Collections store filters and a seed, not puzzle IDs. Adding puzzles would therefore change which puzzles a saved collection samples, which breaks Woodpecker repetition.

Plan:
- Raise band targets to 10,000/15,000/15,000/10,000 and scale theme minimums by five, using the same Lichess CC0 export and seed.
- Record the imported bundle's checksum in `PRAGMA user_version`; when it differs, add the missing puzzles.
- Before adding puzzles, pin each existing collection's current puzzles in a new `set_puzzles` table that `find_puzzles` honours.

## Milestone requirements

Extends [M6_desktop_app.md](../milestones/M6_desktop_app.md) **M6.3** (collections, repetition, theme coverage) and **M6.5** (tests and docs).

## Acceptance criteria

- The bundle has 50,000 unique valid puzzles and passes the curation script's verification.
- An older database gains the new puzzles on launch, without losing sets, progress, attempts, or sessions.
- Saved collections keep exactly the same puzzles, in the same order, after an upgrade.
- `pytest` and `ruff check .` pass; docs updated.

## Logs

- 2026. 12. 28. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 28. Found and fixed an inverted comparison in `scripts/curate_puzzles.py`: pools kept mostly the first source rows instead of the best hash ranks, so earlier bundles were not evenly sampled. Added a regression test and rebuilt.
- 2026. 12. 28. [Status, In progress -> Finished] Verified the upgrade on a copy of a real 5,000-puzzle database: 54,854 puzzles afterwards, all sets/sessions/attempts/progress kept, collections unchanged, about 6 s once. Full pytest and ruff pass.
