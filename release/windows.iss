; Inno Setup script; scripts/build_release.py passes the paths and version.
[Setup]
AppId={{7E0B2C1D-5B0A-4C52-9C36-2D6D0A5C8F41}
AppName=Chess Puzzles
AppVersion={#Version}
AppPublisherURL=https://github.com/RedBlue-Games/custom-chess-puzzles
; Installs for the current user, so no administrator rights are needed.
PrivilegesRequired=lowest
DefaultDirName={autopf}\Chess Puzzles
DisableProgramGroupPage=yes
DisableDirPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\ChessPuzzles.exe
WizardStyle=modern
SolidCompression=yes
OutputDir={#Output}
OutputBaseFilename={#Name}

[Tasks]
Name: desktopicon; Description: "Create a &desktop icon"

[InstallDelete]
; An update must not leave files of the previous version behind.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Chess Puzzles"; Filename: "{app}\ChessPuzzles.exe"
Name: "{autodesktop}\Chess Puzzles"; Filename: "{app}\ChessPuzzles.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ChessPuzzles.exe"; Description: "Start Chess Puzzles"; Flags: nowait postinstall skipifsilent
