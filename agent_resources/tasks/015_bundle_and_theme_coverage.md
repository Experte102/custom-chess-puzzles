# Bundle/theme coverage for collections

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

Ensure bundled open-source puzzles cover common collection goals (especially mate-in-2, fork, skewer, pin) with a reproducible build path.

## Long description

Related milestone: [M6_desktop_app.md](../milestones/M6_desktop_app.md) (M6.3, M6.5).

Current bundle: 5000 puzzles (mateIn2 561, fork 613, skewer 133, pin 330). User wants to pick collections like 1000 mate-in-2 or fork/skewer. Add a reproducible script to build/refresh a curated Lichess CC0 bundle (offline after build) and commit the resulting bundle/attribution. Keep runtime app offline.

## Acceptance criteria

- Reproducible script documents source/license and builds curated bundle.
- Committed bundle includes sufficient themed puzzles for requested defaults (or documented caps).
- `data` loader/tests pass with the refreshed bundle.

## Logs

- 2026. 11. 29. [Status, Backlog -> In progress] Started implementation.
- 2026. 11. 29. [Comment] Task created from M6 planning.
- 2026. 12. 28. [Comment] Rebuilt bundle from local Lichess CC0 source (seed 20261129): 10000 puzzles; mateIn2 1890, fork 1977, pin 1741, skewer 1550, mateIn3 707, discoveredAttack 772.
- 2026. 12. 28. [Status, In progress -> Finished] Script/docs/tests updated; pytest 82 passed, ruff clean (PYTHONPATH=src in worktree).
- 2026. 12. 28. [Implementation] Updated `scripts/curate_puzzles.py` (seed kept `20261129`, source `https://database.lichess.org/lichess_db_puzzle.csv.zst` CC0, no runtime download/generation, original CSV header/fields preserved). Selection is now quota-first and deduplicated over SHA-256-ranked pools: global minimums `mateIn2`/`fork`/`pin`/`skewer` >= 1500 each and `mateIn3`/`discoveredAttack` >= 600 each, per-band major-theme minimum 50, then general fill to exact band targets 2000/3000/3000/2000 (10,000 total). `_verify_bundle` re-reads and checks FEN/move legality, unique IDs, exact band counts, and literal theme minimums.
- 2026. 12. 28. [Data] Rebuilt `data/puzzles.csv.zst` from the completed 311,006,374-byte raw Lichess export (6,217,718 rows, zstd stream verified) -> 10,000 unique valid puzzles, 680,884 bytes compressed. Literal theme counts: `mateIn2` 1,890, `fork` 1,977, `pin` 1,741, `skewer` 1,550, `mateIn3` 707, `discoveredAttack` 772, `endgame` 4,839, `middlegame` 4,779. SHA-256 `742DB8B1064E94275E40A6037A14B6F8925142D9FF87851DFAB89A43F8C4C4E1`, byte-identical across three runs.
- 2026. 12. 28. [Tests & docs] Added theme-goal test in `tests/data/test_bundle.py`; relaxed `tests/test_smoke.py` bundle size check to `>= 5000`; updated `data/README.md` (source/license/seed/algorithm/counts/repro command), `README.md`, and `agent_resources/testing_logging_debugging.md`. Verified end-to-end via `Database.initialize()` + `find_puzzles` that `count=1000` returns 1000 matching unique puzzles for `mateIn2`, `fork`, `pin`, `skewer` individually and `fork, skewer` combined. Commands (with shared venv and `PYTHONPATH=src`): `pytest tests/data -q` -> 14 passed; full `pytest -q` -> 82 passed (1 Starlette/httpx deprecation warning); `ruff check scripts/curate_puzzles.py tests/` -> clean. Left uncommitted per subagent instruction; ready for lead commit.

## Comments

- 
