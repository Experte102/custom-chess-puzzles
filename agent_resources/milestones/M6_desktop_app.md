# M6 — Desktop app pivot

- Status: Done
- Goal: Deliver a local Python desktop (pygame) puzzle trainer that reuses the existing core/data layers and supports Woodpecker-style collection solving.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- **M6.1 — Desktop shell and board.** A pygame desktop app launches locally (`python -m chess_puzzles.desktop`) and renders a readable chess board from FEN with local piece assets (no CDN), player-side orientation, coordinates, previous-move highlight, check highlight, and legal-move indicators.
  - Acceptance: app launches with documented command; board/helper logic has automated tests for orientation, last-move/check markers, and legal targets; no network/CDN assets.
- **M6.2 — Solve interaction.** The player can enter moves by click and drag-drop; promotions are selectable; illegal moves are blocked with clear feedback; opponent replies auto-play; correct/incorrect results update mastery/progress and persist attempts/session state via existing core/data APIs.
  - Acceptance: automated tests cover move application/feedback/progress persistence for solve flows; manual smoke path documented.
- **M6.3 — Collections and repetition.** Users can create named collections (count, rating min/max, themes, seed/random), save them, list/open them, continue unfinished work, and restart/run a mastered collection again (fresh mastery pass). Theme filters cover common tactic goals including mate-in-2, fork, skewer, and pin.
  - Acceptance: tests cover collection creation/filtering/restart behavior using existing DB/contracts; UI exposes the controls.
- **M6.4 — Stats and review.** The desktop app shows session summary and stats/history (overall, streaks, theme/rating breakdown, per-puzzle history) using existing stats/data records.
  - Acceptance: tests cover stats rendering helpers/data wiring; stats view reachable from the app.
- **M6.5 — Verification and docs.** Automated tests and lint pass; README/testing docs describe desktop run/test commands and data attribution.
  - Acceptance: `python -m pytest` and `python -m ruff check .` pass; docs updated.
- **M6.6 — Engine analysis.** After an attempt, the user can analyse the puzzle with a local UCI engine: step through the solution or their own moves, try moves for either side, and see an evaluation bar, top lines, and best-move arrow.
  - Acceptance: analysis never changes training data; the UI stays responsive; the app works without an engine; tests need no installed engine.
- **M6.7 — Packaged releases.** The desktop app can be distributed for Windows, Linux, and macOS without a Python installation, using installers that add a menu entry.
  - Acceptance: every archive passes `--smoke` after extraction and includes a README and third-party licenses.
- **M6.8 — Feedback.** Users can report problems, ideas, and puzzles through pre-filled GitHub issues.
  - Acceptance: the app sends nothing by itself; the user reviews and submits the issue in the browser.
- [Done] **M6.9 — Timed rounds.** A collection can be practised in Woodpecker rounds: every puzzle once per round in the same order, with half the previous round's solving time as the target.
  - Acceptance: tests cover order, misses, targets, continuing, and starting a round over; collections from older versions keep working unchanged.

## Related tasks

- [013_desktop_pivot_plan.md](../tasks/013_desktop_pivot_plan.md) — M6 planning/docs.
- [014_desktop_app.md](../tasks/014_desktop_app.md) — M6.1-M6.4 implementation.
- [015_bundle_and_theme_coverage.md](../tasks/015_bundle_and_theme_coverage.md) — bundle/theme coverage for collection goals.
- [016_desktop_verification_docs.md](../tasks/016_desktop_verification_docs.md) — M6.5 final verification/docs.
- [017_desktop_launch_fix.md](../tasks/017_desktop_launch_fix.md) — M6.1/M6.5 Python 3.14 install/launch fix and diagnostics.
- [018_desktop_ux_controls_sprites.md](../tasks/018_desktop_ux_controls_sprites.md) — M6.1-M6.3, M6.5 textbox editing/key-repeat, theme dropdown, piece sprites, and UI/orientation fixes.
- [019_larger_bundle_and_upgrade.md](../tasks/019_larger_bundle_and_upgrade.md) — M6.3/M6.5 50,000-puzzle bundle and upgrade of existing databases.
- [020_delete_collection.md](../tasks/020_delete_collection.md) — M6.3 delete a collection.
- [021_confirm_restart.md](../tasks/021_confirm_restart.md) — M6.3 confirm before restarting a collection.
- [022_engine_analysis.md](../tasks/022_engine_analysis.md) — M6.6 engine analysis.
- [023_release_builds.md](../tasks/023_release_builds.md) — M6.7 packaged releases.
- [024_installers.md](../tasks/024_installers.md) — M6.7 installers with menu entries.
- [025_github_feedback.md](../tasks/025_github_feedback.md) — M6.8 feedback through GitHub issues.
- [026_fullscreen_progress_ux.md](../tasks/026_fullscreen_progress_ux.md) — M6.1-M6.3, M6.6 full screen, progress tracking, and UX review.
- [027_release_0_2_0.md](../tasks/027_release_0_2_0.md) — M6.7 release 0.2.0.
- [028_update_check.md](../tasks/028_update_check.md) — M6.7 update notice and save protection.
- [029_release_0_3_0.md](../tasks/029_release_0_3_0.md) — M6.7 release 0.3.0.
- [030_timed_rounds.md](../tasks/030_timed_rounds.md) — M6.9 timed Woodpecker rounds.

## Out of scope

- Puzzle generation, bundling an engine, online play, accounts, multiplayer.
- Web UI feature parity work (web remains legacy/untouched unless needed).
- Runtime puzzle downloads.

## Changelog

- 2026. 11. 29. — Version 1: created for pygame desktop pivot (user request: local desktop app, Woodpecker-style collections, open-source puzzles, previous-move/legal-move indicators).
- 2026. 12. 28. — Version 2 (task 017): on Python 3.14+ install `pygame-ce` (drop-in `pygame` module with prebuilt wheels) instead of source-building `pygame`; keep `pygame` on 3.11–3.13. Document `--smoke` headless launch check and `scripts/check_env.py` install/editable-path doctor for M6.1/M6.5.
- 2026. 12. 28. — Version 3 (task 018): refine M6.1-M6.3 desktop UX to require local piece sprites (not text letters), working textbox editing with key auto-repeat, and list dropdown selection for puzzle themes.
- 2026. 12. 28. — Version 4 (task 019): bundle grown to 50,000 puzzles; existing databases receive new bundles while saved collections keep their puzzles.
- 2026. 12. 28. — Version 5 (task 020): collections can be deleted, after a confirmation dialog.
- 2026. 12. 28. — Version 6 (task 021): restarting a collection that has attempts asks for confirmation.
- 2026. 12. 28. — Version 7 (task 022): added M6.6 engine analysis on user request (previously out of scope).
- 2026. 12. 29. — Version 8 (task 023): added M6.7 packaged releases on user request.
- 2026. 12. 29. — Version 9 (task 024): M6.7 includes installers.
- 2026. 12. 29. — Version 10 (task 025): added M6.8 feedback on user request.
- 2026. 12. 29. — Version 11 (task 026): the window scales and has full screen; progress counts solves in a row; starting over keeps past results; past puzzles open for analysis.
- 2026. 12. 29. — Version 12 (task 028): update notice, backups before a new version uses the progress, and a save format number.
- 2026. 12. 31. — Version 13 (task 030): added M6.9 timed rounds as a second way to repeat a collection.
