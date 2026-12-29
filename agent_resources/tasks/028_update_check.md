# Update notice and save protection

- Created at: 2026. 12. 29.
- Status: Finished
- Updated at: 2026. 12. 29.

## Short description

Tell users when a newer release exists, and keep saved progress safe across versions.

## Long description

User request: check for updates, notify, or update automatically, without harming saves on older versions, or warn if that happens.

- The desktop app reads `update.json` of the latest published release on a background thread at start (can be turned off) or on request, and opens the download page. Failures of the automatic check stay silent.
- No automatic installation: the builds are not code-signed, and each system installs differently (Inno Setup, disk image, deb).
- The database records the save format and the app version. A new version first copies a database with collections to `backups/` (newest three kept). An unknown newer format is refused without changes.

## Acceptance criteria

- A newer release is shown on the home screen with a warning when it changes the save format.
- Databases of v0.1.0 work in this version and the other way around.
- Pytest and ruff pass; the packaged app can check for updates.

## Logs

- 2026. 12. 29. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 29. [Comment] Checked with the real v0.1.0 code: solving alternately in v0.1.0 and this version on one database kept every attempt.
- 2026. 12. 29. [Status, In progress -> Finished] Tests, lint, and the packaged Windows build pass. Not released; `update.json` first appears with the next release.
