# M5 — Usability and interaction

- Status: Done
- Goal: Make the board understandable and the set builder easy to use, without adding product features outside the agreed scope.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- [Done] **M5.1 — Readable board.** The solve view uses clear, locally bundled piece images (no CDN, no hard-to-read Unicode glyphs), renders from the player's side (rotated for Black), shows rank/file coordinates, highlights the previous move, and marks a king in check.
  - Acceptance: HTTP tests verify orientation for a Black-to-play position, sprite paths/local assets, last-move and check markers; the page references no external URLs.
- [Done] **M5.2 — Move interaction.** Legal destination squares are indicated after selecting or dragging a piece; both click-to-move and drag-and-drop work; promotions are selectable; keyboard/SAN-UCI text entry remains available.
  - Acceptance: tests verify legal-target data and promotion marking in rendered HTML; static JS exposes drag handlers and updates the hidden move field; the existing solve-loop tests still pass.
- [Done] **M5.3 — Move history.** The solve view shows the played line in SAN (opponent lead-in, player moves, opponent replies) with the most recent move clearly marked.
  - Acceptance: HTTP test checks the rendered move list after a correct partial move and after feedback for a mistake.
- [Done] **M5.4 — Set builder.** Common themes are selected from a checkbox list sourced from real bundle themes, rating bands and puzzle counts offer presets, and the seed can be randomized; existing field names and validation semantics are preserved.
  - Acceptance: HTTP test checks that theme options come from bundled data, that a submitted form with checkboxes creates the expected set, and that non-numeric/invalid input still renders a clear error.
- [Done] **M5.5 — Navigation and review UX.** Stats are reachable from main navigation; puzzle history is filtered/limited instead of dumping thousands of links; session summary and set pages have clear next actions; layouts remain usable on a narrow screen.
  - Acceptance: HTTP tests check navigation links and a bounded puzzle list; templates use accessible labels and no CDN assets.
- [Done] **M5.6 — Verification.** All new behavior is covered by automated tests and the documented verification commands pass.
  - Acceptance: `python -m pytest` and `python -m ruff check .` exit successfully; the end-to-end smoke test still passes.

## Related tasks

- [008_ux_planning.md](../tasks/008_ux_planning.md) — M5.1–M5.6 planning and shared template hook.
- [009_board_and_move_interaction.md](../tasks/009_board_and_move_interaction.md) — M5.1–M5.3.
- [010_set_builder_ux.md](../tasks/010_set_builder_ux.md) — M5.4.
- [011_navigation_and_review_ux.md](../tasks/011_navigation_and_review_ux.md) — M5.5–M5.6.

## Out of scope

- New puzzle sources, puzzle generation, accounts, multiplayer, and changing the mastery or stats contracts.

## Changelog

- 2026. 11. 29. — M5.1–M5.6 accepted after merged tasks 009–011; full suite 81 passed, ruff clean, browser spot-check of the solve view confirmed player-side orientation, local sprites, and legal-move hints.
- 2026. 11. 29. — Version 1: requirements created from user UX feedback and a review of the current templates.
