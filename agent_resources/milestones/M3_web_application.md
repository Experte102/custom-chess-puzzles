# M3 — Local web application

- Status: Done
- Goal: A basic browser UI to build sets, solve puzzles in sessions, and review results.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- **[Done] M3.1 — App shell.** A FastAPI app starts with `python -m chess_puzzles.web`, initializes the local database automatically, serves a dashboard and a `/health` endpoint, and uses simple server-rendered templates with minimal local JavaScript.
  - Acceptance: `TestClient` smoke test checks `/health` and `/`; no CDN assets are referenced.
- **[Done] M3.2 — Set builder.** A form creates a training set from count, rating range, themes, seed, and mastery target; saved sets are listed with their progress.
  - Acceptance: integration test creates a set through the HTTP layer and verifies it appears in the list.
- **[Done] M3.3 — Solve view.** A click-to-move board shows the position after the opponent lead-in, applies opponent replies automatically, gives immediate feedback, reveals the solution after a mistake, and shows progress toward mastery. A SAN/text move entry is available as a fallback.
  - Acceptance: integration test solves a known fixture puzzle through the HTTP layer and observes correct feedback and streak change.
- **[Done] M3.4 — Session summary.** Finishing a session shows attempts, solved/failed counts, accuracy, duration, and graduated puzzles.
  - Acceptance: integration test checks the summary page after a solved attempt.
- **[Done] M3.5 — Stats dashboard.** Pages show per-puzzle history, session history, theme/rating breakdown, streaks, and personal bests from the core stats snapshot.
  - Acceptance: integration test with seeded records verifies values rendered on the stats page.

## Related tasks

- [004_web_shell_and_set_builder.md](../tasks/004_web_shell_and_set_builder.md) — M3.1–M3.2.
- [005_solving_and_stats_ui.md](../tasks/005_solving_and_stats_ui.md) — M3.3–M3.5.

## Out of scope

- Accounts, multiplayer, remote deployment, puzzle generation, and fancy graphics.

## Changelog

- 2026. 11. 29. — Version 1: requirements created from the agreed local-web-app direction.
- 2026. 11. 29. — M3.1 and M3.2 accepted with task 004 HTTP tests; M3.3–M3.5 remain for task 005.
- 2026. 11. 29. — M3.3–M3.5 accepted with task 005 HTTP tests covering the solve loop, summary, and stats; M3 status Done.
