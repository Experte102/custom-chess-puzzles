# Make set builder selection-based

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Replace free-text-only theme entry with a checkbox list of real bundled themes, add rating-band and count presets, and add a seed randomizer so users can create a set without guessing input formats.

## Long description

Related milestone: [M5_usability_and_interaction.md](../milestones/M5_usability_and_interaction.md), requirement M5.4. Acceptance criterion quoted from the milestone:

- "HTTP test checks that theme options come from bundled data, that a submitted form with checkboxes creates the expected set, and that non-numeric/invalid input still renders a clear error."

Implementation guidance:

- Do NOT change `src/chess_puzzles/web/app.py` or any Python route: keep the existing field names (`name`, `count`, `rating_min`, `rating_max`, `themes`, `seed`, `mastery_target`) and validation behavior. Use a hidden `themes` input that local JS fills from checked theme boxes, plus a `<noscript>` hint and a visible text fallback if JS is disabled.
- Present common themes as checkboxes using names/values that actually occur in the committed bundle (examples from the 5,000-puzzle bundle: `fork`, `pin`, `skewer`, `discoveredAttack`, `discoveredCheck`, `mate`, `mateIn1`, `mateIn2`, `advantage`, `crushing`, `endgame`, `middlegame`, `sacrifice`, `deflection`, `attraction`, `advancedPawn`, `promotion`, `zugzwang`, `intermezzo`, `quietMove`, `hangingPiece`, `backRankMate`, `kingsideAttack`, `queensideAttack`). Add a test that reads the real bundle and asserts every advertised option exists.
- Rating presets: Any, Beginner (<1200), Club (1200–1599), Intermediate (1600–1999), Advanced (2000+); selecting a preset fills `rating_min`/`rating_max` while keeping manual inputs available.
- Count presets: e.g. 10, 25, 50, 100; mastery target presets 1/2/3/5. Provide a "Random seed" button that fills the seed input.
- Group fields into clear sections with helpful hints; keep error display (`class="error"`, `role="alert"`) and existing form semantics.
- Put new CSS/JS in `static/set_form.css` and `static/set_form.js`, linked from `set_form.html` using the `{% block head %}` hook in `base.html`. Do not edit `base.html`, `style.css`, or app code.

## Acceptance criteria

- `python -m pytest` passes, including a new `tests/web/test_set_form.py` that checks option values against the real bundle and posts a valid selection through the HTTP layer.
- `python -m ruff check .` passes.
- Existing set-builder tests and the end-to-end smoke test remain green.
- No external assets.

## Logs

- 2026. 11. 29. [Comment] Task created by the UX planning task 008.
- 2026. 11. 29. [In progress] Claimed in worktree `wt-task010` (`task/010-set-builder-ux`). Implementing M5.4 set builder UX: theme checkboxes from real bundle, presets, seed randomizer, local JS/CSS, and web tests.
- 2026. 11. 29. [Finished] Implemented M5.4 in `set_form.html`, `static/set_form.css`, and `static/set_form.js`. Theme checkboxes are sourced from a 24-theme list verified against the real committed bundle; JS populates the hidden `themes` field and merges optional custom themes, while `<noscript>` keeps a direct text `themes` input fallback. Added rating/count/mastery presets, manual inputs, and a local random-seed button. Added `tests/web/test_set_form.py` covering bundle-backed theme options, rendered controls, valid checkbox-based POST creating the expected set, and invalid numeric input returning HTTP 400 with clear error markup. Verification: `.\.venv\Scripts\python -m pytest` (71 passed, 1 dependency warning), `.\.venv\Scripts\python -m ruff check .` (clean). No app.py/base.html/style.css/board/contract changes.
