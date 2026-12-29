# PyInstaller spec; run it through scripts/build_release.py, which sets the paths used here.
import os
import sys
from pathlib import Path

root = Path(SPECPATH).parent
icon = os.environ["CHESS_PUZZLES_ICON"]
version = os.environ["CHESS_PUZZLES_VERSION"]

analysis = Analysis(
    [str(root / "release" / "launcher.py")],
    pathex=[str(root / "src")],
    datas=[
        (str(root / "data" / "puzzles.csv.zst"), "data"),
        (
            str(root / "src" / "chess_puzzles" / "desktop" / "assets" / "pieces"),
            "chess_puzzles/desktop/assets/pieces",
        ),
    ],
    excludes=["tkinter", "numpy", "PIL"],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="ChessPuzzles",
    icon=icon,
    console=False,
)
folder = COLLECT(exe, analysis.binaries, analysis.datas, name="ChessPuzzles")
if sys.platform == "darwin":
    app = BUNDLE(
        folder,
        name="ChessPuzzles.app",
        icon=icon,
        bundle_identifier="local.chess-puzzles.desktop",
        version=version,
        info_plist={"CFBundleDisplayName": "Chess Puzzles", "NSHighResolutionCapable": True},
    )
