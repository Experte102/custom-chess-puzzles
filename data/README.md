# Bundled puzzle data

`puzzles.csv.zst` is a curated, compressed subset of the
[Lichess puzzle database](https://database.lichess.org/lichess_db_puzzle.csv.zst),
published under **CC0** by Lichess. No network access is needed at runtime.

Regenerate it with the recorded seed `20261129`:

```text
.\.venv\Scripts\python scripts\curate_puzzles.py --source <local raw csv.zst>
```

The raw download is kept only in the approved temp folder and is never
committed. `scripts/curate_puzzles.py` documents the full selection algorithm;
it keeps the original CSV header and all fields, targets 1000/1500/1500/1000
puzzles in rating bands `0-1199`, `1200-1599`, `1600-1999`, `2000+`, and
reserves slots so the major themes appear in every band. Lichess spells
"discovery" as `discoveredAttack`/`discoveredCheck`; the alias is counted during
selection while the original `Themes` values are kept unchanged.
