# M4 — Verification and documentation

- Status: Done
- Goal: The finished app is verified end to end and easy for the user to start.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- **[Done] M4.1 — End-to-end smoke.** An automated smoke test starts from a fresh temporary database, creates a set from the real bundle, solves a puzzle, and confirms stats reflect the attempt.
  - Acceptance: the smoke test passes with the documented command and needs no network or manual import.
- **[Done] M4.2 — User documentation.** The root README gives a working quick start, verification commands, and dataset attribution; it states that puzzles are bundled and no import is needed.
  - Acceptance: commands in the README match `testing_logging_debugging.md` and were run successfully.
- **[Done] M4.3 — Full verification.** The complete pytest suite and ruff check pass from a clean checkout.
  - Acceptance: `python -m pytest` and `python -m ruff check .` both exit successfully.

## Related tasks

- [006_end_to_end_verification_and_docs.md](../tasks/006_end_to_end_verification_and_docs.md) — M4.1–M4.3.

## Out of scope

- New product features and changes to already accepted contracts.

## Changelog

- 2026. 11. 29. — M4.1–M4.3 accepted: real-bundle smoke test, README/testing doc alignment, 67 passing tests and clean ruff; M4 status Done.
- 2026. 11. 29. — Version 1: requirements created for final verification and handover.
