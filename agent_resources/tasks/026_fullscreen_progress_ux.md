# Full screen, progress tracking, and UX review

- Created at: 2026. 12. 29.
- Status: Finished
- Updated at: 2026. 12. 29.

## Short description

Add full screen, make progress understandable, and fix the rough edges found in a review of every desktop screen.

## Long description

User request: "Full screen", "Better progress tracking. Now the puzzles to solve number increases as you go. The total solved is also weird. The progress bar [...] should start to increase for every solved puzzle", and "Do an overall ui/ux check [...] recent puzzles do nothing because the user can only see hashes. Some logs and texts are weird and show up in the wrong places. I leave it to you." No release until the user asks for one.

### Findings of the review

Window
1. Fixed 1280x820 window: no full screen, no resizing, and it does not fit a 1366x768 laptop.

Progress
2. "Puzzle x of y": y is the queue length, which grows whenever a puzzle must be repeated.
3. The bar only counts mastered puzzles, so it stays empty for most of a run.
4. "Solved" counts attempts, and is shown next to a number of puzzles.
5. Opening a mastered collection (also "Next session" on the summary) leads to an empty board.
6. A collection asking for more puzzles than match its filters can never fill its bar.
7. Time spent reviewing or away from the app counts towards the next puzzle's solve time.
8. "Run again" deletes the statistics of earlier runs, although repeating a set is the point of the method.

Texts and messages
9. Status messages stay at the bottom until something replaces them, for example "Collection progress reset" while solving.
10. Technical wording: "queued puzzles", "mastery target must be an integer", "Session 3", shuffle seed, UTC timestamps, UCI moves.
11. Clicking an empty square with a piece selected shows a large red "Illegal move".
12. The puzzle's themes are shown before solving, which gives away the idea.
13. Move lists have no move numbers.

Navigation
14. Recent puzzles are listed as IDs and cannot be opened.
15. Back from Stats always leads to the collections, also when opened from a puzzle.
16. "Restart run", which erases progress, sits beside the buttons used for every puzzle.
17. Selecting a collection row does nothing useful.
18. New collections reuse the previous seed and name, so equal settings give the same puzzles.
19. Opening Stats loads all 50,000 puzzles; every attempt saves each puzzle's progress in its own transaction.

### Plan

1. Draw through a scaling canvas (`desktop/canvas.py`), so every window size and full screen stay sharp (1).
2. Count progress as solves in a row over all puzzles, with mastered puzzles as a second colour (2-6), and fix timing and history (7, 8).
3. Recent puzzles as small boards that open in the analysis screen; texts, messages, navigation (9-19).
4. Look at every screen again at several sizes and refine.

## Milestone requirements

M6.1-M6.3 and M6.6 in [M6_desktop_app.md](../milestones/M6_desktop_app.md).

## Acceptance criteria

- F11 and an on-screen button toggle full screen; the window can be resized; clicks and drags match what is drawn at any size.
- The bar grows with every solve, and its total never changes during a run.
- Recent puzzles can be recognised and opened.
- `pytest` and `ruff check .` pass.

## Logs

- 2026. 12. 29. [Status, Backlog -> In progress] Created from user request after reviewing all screens.
- 2026. 12. 29. [Comment] First round: canvas, full screen, progress, cards, texts. Second round after viewing every screen: a clipped hint and uneven row buttons. Checked at 1280x820, 1366x700, and in a real full-screen window at 1920x1200 (60 fps, slowest frame 12 ms).
- 2026. 12. 29. [Status, In progress -> Finished] All 19 findings handled. Full screen always uses the primary monitor.
