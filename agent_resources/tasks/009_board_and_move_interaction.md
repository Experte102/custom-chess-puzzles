# Improve board readability and move interaction

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Replace hard-to-read Unicode board glyphs with clear local piece images, orient the board for the player, show the previous move and check, indicate legal moves, add drag-to-move and promotion, and display a SAN move list on the solve page.

## Long description

Related milestone: [M5_usability_and_interaction.md](../milestones/M5_usability_and_interaction.md), requirements M5.1–M5.3. Acceptance criteria quoted from the milestone:

- "HTTP tests verify orientation for a Black-to-play position, sprite paths/local assets, last-move and check markers; the page references no external URLs."
- "tests verify legal-target data and promotion marking in rendered HTML; static JS exposes drag handlers and updates the hidden move field; the existing solve-loop tests still pass."
- "HTTP test checks the rendered move list after a correct partial move and after feedback for a mistake."

Implementation guidance:

- Keep the existing solve loop, form field names (`session_id`, `move`, `text_move`), routes, and all `data-*` hooks used by `tests/test_smoke.py` (`data-session-id`, `data-puzzle-id`, `data-fen`, `data-feedback`, solution markers).
- Create simple, locally authored SVG piece images under `src/chess_puzzles/web/static/pieces/` (six piece types, two colors). No CDN or external assets; document any attribution in a short `pieces/README.md` if needed.
- Render squares from the player's perspective: reverse both ranks and files when the player is Black. Keep coordinates readable on both edges.
- Mark the previous move (opponent lead-in and any played moves/replies) with a visible class; mark a king in check.
- After selection or drag start, indicate legal destination squares. Compute legal moves server-side with `python-chess` and expose them as data attributes/classes; do not import a chess library into JavaScript.
- Support click-to-move and HTML5 drag-and-drop on the board; keep the SAN/UCI text fallback. Handle promotions by showing a small local chooser (queen/rook/bishop/knight) and appending the promotion suffix to the hidden move field.
- Build the SAN move list from the stored line and moves already played, with the latest move clearly marked.
- Add `{% block head %}` links in `solve.html` for any new CSS via the hook already present in `base.html`. Do not edit `base.html`.

## Acceptance criteria

- `python -m pytest` passes, including new board/orientation/legal-target/move-list tests.
- `python -m ruff check .` passes.
- No external URLs or CDNs in templates/static assets.
- Existing solve-loop and end-to-end smoke tests remain green.

## Logs

- 2026. 11. 29. [Comment] Task created by the UX planning task 008.
- 2026. 11. 29. [Comment] Task claimed in worktree `wt-task009` on branch `task/009-board-interaction`; implementing M5.1–M5.3.
- 2026. 11. 29. [Verification] Implemented M5.1–M5.3: local SVG sprites, player-oriented board with two-edge coordinates, last-move/check markers, server-computed legal targets and promotion destinations, click/drag/promotion handling with keyboard feedback, and SAN move history. Fresh `.venv`; `.\.venv\Scripts\python -m pytest` → 74 passed (67 pre-existing + 7 new; one non-blocking dependency deprecation warning); `.\.venv\Scripts\python -m ruff check .` clean. Existing smoke/solve-loop tests unchanged and green. Comms handoff posted; M5 requirement marking left to the lead.
