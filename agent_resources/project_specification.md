# Project specification

Version 2 (2026. 11. 29.). Product direction for this project. Update this document through a task when direction changes.

## Purpose

A local-first chess puzzle database for a single user who wants to drill tactics in repeated sets, Woodpecker-style: pick a batch of puzzles, solve them again and again until each one is mastered, and see past results and progress. Puzzles are collected from open sources; the app never generates them.

## Goals

- Ship with thousands of ready-to-solve puzzles so a fresh install needs no download, import, or account setup.
- Let the user choose a collection of *n* puzzles by rating range and themes, with a repeatable random seed, and repeat until each puzzle reaches a configurable consecutive-correct mastery threshold (Woodpecker-style). Collections can be continued and restarted for a fresh pass.
- Record attempts and sessions; show accuracy, per-puzzle history, theme/rating breakdown, daily streaks, and personal bests.
- Provide a basic, clear local desktop UI (pygame + python-chess) with click/drag moves, previous-move indicator, and legal-move indication.
- Qualities: pure and deterministic core rules, offline use after install, quick first launch, small readable codebase.

## Non-goals / constraints

- No puzzle generation, engine analysis, online play, accounts, or multi-user support in the MVP.
- No user-facing CSV import in the MVP; the curated dataset is fixed at build time.
- No CDN assets or runtime puzzle downloads. The desktop UI uses pygame; legacy web UI may remain in-tree but is not the primary interface.
- Python 3.11+, standard-library SQLite, and open-source dependencies only. Puzzles must come from a source whose license permits redistribution; the bundle must include attribution.
- Time and randomness are injected into core logic so behaviour can be tested deterministically.

## Direction and guiding principles

- Prefer plain state transitions with visible cause and effect: attempt → streak change → graduation → recorded stats.
- Keep rules in pure core modules; persistence and rendering are adapters that never change the rules.
- The user should be able to start solving within seconds of launching the app.
- Record direction changes here and in the relevant milestone changelog before implementing them.

## Where requirements live

Detailed, testable requirements live in the per-milestone files under [milestones/](milestones/), indexed by [milestones_specification.md](milestones_specification.md). This document gives the direction; milestone files give the acceptance criteria.

## Changelog

- 2026. 11. 29. ? Version 3: pivoted primary UI to local pygame desktop app (python-chess) per user request; kept core/data/DB/bundle contracts compatible. Web UI retained as legacy.


- 2026. 11. 29. — Version 2: product direction set (local web app, bundled Lichess puzzles, mastery-threshold repetition, four stat areas, single user).
- 2026. 11. 29. — Version 1: template placeholder created.
