# Bundle/theme coverage for collections

- Created at: 2026. 11. 29.
- Status: Backlog
- Updated at: 2026. 11. 29.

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

- 2026. 11. 29. [Comment] Task created from M6 planning.

## Comments

- 
