# Installers with menu entries and desktop icon

- Created at: 2026. 12. 29.
- Status: Finished
- Updated at: 2026. 12. 29.

## Short description

Give each system a one-file download that installs the app and adds it to the menu.

## Long description

User request: "is there an installer? Or some easy download option for anyone that creates a desktop icon and/or a start menu entry". Follows [task 023](023_release_builds.md) and implements M6.7.

- Windows: `release/windows.iss` (Inno Setup), per user without administrator rights; Start menu entry and optional desktop icon.
- macOS: `.dmg` with an Applications link; replaces the `.zip`.
- Linux: `.deb` with a menu entry and icons.
- The Windows `.zip` and Linux `.tar.gz` stay as portable downloads.

## Acceptance criteria

- The release workflow installs, starts, and removes the Windows and Linux packages, and starts the app from the disk image.
- Uninstalling or updating keeps the user's progress.

## Logs

- 2026. 12. 29. [Status, Backlog -> In progress] Created from user request.
- 2026. 12. 29. [Status, In progress -> Finished] GitHub installed, started, and removed the Windows and Linux packages and started the app from both macOS disk images. The first macOS run failed in the disk image check; fixed.
