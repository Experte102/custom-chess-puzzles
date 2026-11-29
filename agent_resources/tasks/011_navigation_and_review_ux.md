# Improve navigation and review pages

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Make stats reachable from the main navigation, replace the raw 5,000-puzzle dump with a bounded/filterable list, and give sessions and sets clear next actions and readable responsive layouts. Finish milestone M5 verification.

## Long description

Related milestone: [M5_usability_and_interaction.md](../milestones/M5_usability_and_interaction.md), requirements M5.5–M5.6. Acceptance criteria quoted from the milestone:

- "HTTP tests check navigation links and a bounded puzzle list; templates use accessible labels and no CDN assets."
- "`python -m pytest` and `python -m ruff check .` exit successfully; the end-to-end smoke test still passes."

Implementation guidance:

- Add a Stats link to `base.html` navigation (the head block added by task 008 must remain).
- On `/stats`, replace the unfiltered list of all 5,000 puzzles with a bounded list (e.g. most-practiced puzzles) plus a simple local filter/search control, or link to a dedicated page; keep all existing `data-stat` attributes used by `tests/test_smoke.py` and `tests/web/test_stats.py`.
- Keep `data-summary` attributes in `session_summary.html` and all `data-*` hooks in `solve.html`; do not change route paths.
- Add clear next-action links on session summary and set detail pages (e.g. continue session, start new session, back to sets).
- Improve readability for narrow screens with a new `static/review.css` linked through the `{% block head %}` hook; do not edit `style.css` or `board.css` from task 009.
- Add `tests/web/test_navigation.py` covering nav links and the bounded puzzle list. Run the full suite and ruff; report results so the lead can mark M5.5/M5.6 done.

## Acceptance criteria

- `python -m pytest` passes with new navigation tests and all existing tests.
- `python -m ruff check .` passes.
- No external URLs/CDNs and no broken `data-*` hooks.

## Logs

- 2026. 11. 29. [Comment] Task created by the UX planning task 008.
- 2026. 11. 29. [Comment] Claimed task 011 in worktree `wt-task011` on branch `task/011-navigation-ux`; implementing M5.5 navigation, bounded stats review list, and next actions.
- 2026. 11. 29. [Verification] Implementation complete: Stats nav link, bounded/filterable stats puzzle list (top 25 practiced + sample), next-action links on set/summary pages, and responsive `review.css`. Full `python -m pytest`: 70 passed (including `tests/test_smoke.py` and new `tests/web/test_navigation.py`); `python -m ruff check .`: clean. The worktree has no local `.venv`, so verification used the shared project venv with `PYTHONPATH=src` to load worktree code. No contract changes; M5 requirement marking left to the lead.
