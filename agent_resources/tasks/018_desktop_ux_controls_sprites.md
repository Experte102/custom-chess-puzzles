# Desktop usability fixes: textbox key repeat/cursor, theme dropdown, piece sprites, layout polish

- Created at: 2026. 12. 28.
- Status: Finished
- Updated at: 2026. 12. 28.

## Short description

Address user feature/bug list on the pygame desktop app: holding Backspace only deletes one character, themes are chosen by raw comma text instead of a dropdown list, board pieces are rendered as ASCII letters instead of sprites, and overall UI polish is rough.

## Long description

User report:
1. "Working textboxes. e.g. Deleting by holding down backspace does not work, it only deletes 1 character."
2. "Choosing from list drop down menu when choosing themes or types of puzzles."
3. "No sprites for the pieces on the board? I can't use it in this state. Should i download an asset set for you or you can generate/get one?"
4. "Overall the UI feels like it had been made by a 5 year old with a pencil but it works i guess, so thats not the biggest problem for now"

Root causes found in `src/chess_puzzles/desktop/app.py`:
- `pygame.key.set_repeat(...)` was never called, so SDL emits one `KEYDOWN` for a held key. Text editing also lacked cursor position, selection, click-to-cursor, Delete/Home/End/arrows, and clipboard support.
- Theme input was a plain text field expecting comma-separated raw slugs (`THEME_SUGGESTIONS` text line).
- Pieces were drawn by rendering ASCII letters (`PIECE_LETTERS`) with a system font, and promotion/drag pieces also used letters.
- Additional layout/coordinate bugs found while reading code:
  - `_draw_board` computed `actual_square = chess.square(7 - file_idx, 7 - rank)` for Black orientation, inconsistent with `square_from_mouse` and `square_to_rect` (which put rank 1 at top / h-file at left for Black) and coordinate labels (`"hgfedcba"`, `"12345678"`). Pieces/highlights were mirrored vertically relative to mouse clicks and coordinate labels on Black-to-move puzzles.
  - Long metadata strings overflow home rows and solve header; button text contrast poor (dark text on blue/grey without consistent styling).

Planned solution:
- Enable `pygame.key.set_repeat(380, 32)` on pygame init (cleared by `pygame.quit()`). Implement cursor/selection-aware text editing (pure helpers in `desktop/widgets.py`, unit-testable without display): hold Backspace/Delete/arrows via repeat `KEYDOWN`s, Left/Right/Home/End (+Shift selection), Ctrl+A/C/V/X via `pygame.scrap`, click-to-position cursor, blinking caret, horizontal scroll to keep caret visible, numeric-only filtering on numeric fields.
- Theme dropdown (multi-select, checkbox rows) on New collection screen: shows human-readable labels and bundle puzzle counts for genuine themes/tactics/endgames (derived from bundled puzzles via existing `find_puzzles`, cached once; length/source tags such as `short`/`long`/`master` are listed last under "Puzzle tags"); search filter textbox inside dropdown with working key-repeat editing; mouse wheel + scrollbar + Up/Down/Enter/Esc keyboard navigation; removable selected-theme chips; "Any of selected themes" hint and "Clear" action. Keeps `new_form["themes"]` synced so `build_set_spec` is unchanged.
- Piece sprites: generate 180x180 PNGs offline from classic Cburnett vector shapes (already bundled in installed `python-chess` as `chess.svg.PIECES`, multi-licensed incl. BSD 3-Clause — chosen license BSD 3-Clause, attribution + full license text in `desktop/assets/pieces/NOTICE.txt` and README) using a committed reproducible script `scripts/build_desktop_sprites.py` that rasterizes via pygame's SDL2_image SVG loader (no new runtime dependencies, no runtime network). Load PNGs via `pygame.image.load` + `convert_alpha`, cache `smoothscale` per square size; use sprites on board, dragged piece, and promotion chooser (with graceful letter fallback if PNG missing).
- Visual polish pass: cohesive dark slate theme with readable button contrast, primary/secondary button styles, text clipping so labels never overlap buttons, cleaner two-column New collection form, consistent square coordinate labels, fix Black-orientation board cell mapping to match `square_from_mouse`/`square_to_rect` (add round-trip tests for Black orientation too).

User answer on assets: no download from user needed — assets generated offline from vectors available locally / bundled in python-chess and committed to repo.

## Milestone requirements

Implements/fixes [M6_desktop_app.md](../milestones/M6_desktop_app.md) requirements:
- **M6.1** ("board/helper logic has automated tests for orientation, last-move/check markers, and legal targets"; readable board) — fix Black orientation consistency, real piece sprites, legible board labels.
- **M6.2** ("The player can enter moves by click and drag-drop; promotions are selectable") — sprite-based drag and promotion chooser.
- **M6.3** ("Users can create named collections (count, rating min/max, themes, seed/random)") — working textboxes and dropdown theme picker make collection creation actually usable.
- **M6.5** ("`python -m pytest` and `python -m ruff check .` pass; docs updated") — tests, README/testing doc updates, headless smoke + screenshot verification.

## Acceptance criteria

- Holding Backspace works: key repeat is enabled after `_init_pygame()` (`pygame.key.get_repeat()` nonzero interval), and repeated `KEYDOWN` Backspace events delete successive characters from cursor position.
- Textboxes support cursor placement (click, Left/Right/Home/End), Delete, Backspace, selection replace/delete, Ctrl+A and Ctrl+V paste, numeric filtering on numeric fields.
- Theme dropdown opens on click, lists searchable theme options with labels/counts from real bundle, toggles multi-selection, updates `new_form["themes"]`, supports mouse and keyboard (Up/Down/Enter/Esc), and creates a filtered collection with selected `themes_any`.
- All 12 piece sprites are loaded from committed local PNGs and drawn on board, drag, and promotion overlay (verified by pixel/non-text rendering checks and saved screenshots inspected visually).
- Black and White board orientation mappings round-trip correctly between `square_from_mouse` and `square_to_rect` and match `_draw_board` cell placement.
- `pytest -q` and `ruff check .` pass; `python -m chess_puzzles.desktop --smoke` passes; README and testing docs updated.

## Logs

- 2026. 12. 28. [Status, Backlog -> In progress] Created task from user feature/bug report; reproduced root causes by code inspection (no key repeat, letter-based pieces, raw theme textbox, Black-orientation mismatch).
- 2026. 12. 28. Wired the widget models and sprites into `app.py`; restyled all desktop screens.
- 2026. 12. 28. Found and fixed two gameplay bugs: "Next puzzle" kept the previous puzzle's position on the board, and a finished puzzle could be submitted again. Also: Black-side square highlights were vertically mirrored (pieces were not), the attempted move is now shown on the board, and stats history lists practised puzzles only.
- 2026. 12. 28. [Status, In progress -> Finished] Verification: pytest 117 passed, `ruff check .` clean, `--smoke` OK, screenshots of every screen inspected. Not checked: a real window with a physical keyboard (tests use the SDL dummy driver).
