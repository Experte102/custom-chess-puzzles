"""Build, archive and check the desktop app for the current operating system.

PyInstaller cannot cross-compile, so each system builds its own archive; see
``.github/workflows/release.yml``. Install the tools with ``pip install -e ".[build]"``
in a dedicated environment. Output goes to ``dist/release``.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
from importlib import metadata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
APP = "ChessPuzzles"
PIECES = REPO_ROOT / "src" / "chess_puzzles" / "desktop" / "assets" / "pieces"
BUNDLED_PACKAGES = ("chess", "pygame-ce", "zstandard", "pyinstaller")
SYSTEMS = {"win32": "windows", "darwin": "macos", "linux": "linux"}
MACHINES = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}


def project_version() -> str:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["project"]["version"]


def archive_stem(version: str, system: str = sys.platform, machine: str | None = None) -> str:
    machine = (machine or platform.machine()).lower()
    return f"{APP}-{version}-{SYSTEMS[system]}-{MACHINES.get(machine, machine)}"


def make_icon(target: Path) -> None:
    from PIL import Image, ImageDraw

    icon = Image.new("RGBA", (1024, 1024))
    ImageDraw.Draw(icon).rounded_rectangle((64, 64, 960, 960), radius=190, fill=(92, 139, 84, 255))
    with Image.open(PIECES / "wn.png") as source:
        knight = source.convert("RGBA").resize((760, 760), Image.Resampling.LANCZOS)
    icon.alpha_composite(knight, (132, 126))
    icon.save(target)


def copy_licenses(target: Path) -> None:
    """Copy the license files of everything the archive redistributes."""
    shutil.copytree(REPO_ROOT / "release" / "licenses", target)
    shutil.copy(REPO_ROOT / "LICENSE", target / "chess-puzzles.txt")
    shutil.copy(PIECES / "NOTICE.txt", target / "chess-pieces.txt")
    for package in BUNDLED_PACKAGES:
        found = [
            file
            for file in metadata.files(package) or []
            if (".dist-info" in str(file) or package == "pygame-ce")
            and file.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "LGPL"))
        ]
        if not found:
            raise SystemExit(f"No license file found for {package}")
        for index, file in enumerate(found):
            suffix = f"-{index + 1}" if index else ""
            shutil.copy(file.locate(), target / f"{package}{suffix}.txt")
    candidates = [
        Path(sys.base_prefix) / "LICENSE.txt",
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
    ]
    python_license = next((path for path in candidates if path.is_file()), None)
    if python_license is None:
        raise SystemExit("No Python license file found")
    shutil.copy(python_license, target / "python.txt")


def make_archive(folder: Path) -> Path:
    if sys.platform == "darwin":
        # ditto keeps the symlinks and signature inside the .app intact.
        archive = folder.with_name(f"{folder.name}.zip")
        subprocess.run(["ditto", "-c", "-k", "--keepParent", folder, archive], check=True)
        return archive
    kind = "zip" if sys.platform == "win32" else "gztar"
    return Path(shutil.make_archive(str(folder), kind, folder.parent, folder.name))


def check_archive(archive: Path) -> None:
    """Extract the finished archive elsewhere and run its smoke check."""
    with tempfile.TemporaryDirectory() as temp:
        if sys.platform == "darwin":
            subprocess.run(["ditto", "-x", "-k", archive, temp], check=True)
        elif sys.platform == "win32":
            shutil.unpack_archive(archive, temp)
        else:
            shutil.unpack_archive(archive, temp, filter="data")
        (folder,) = Path(temp).iterdir()
        program = {
            "win32": folder / f"{APP}.exe",
            "darwin": folder / f"{APP}.app" / "Contents" / "MacOS" / APP,
        }.get(sys.platform, folder / APP)
        env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
        subprocess.run([program, "--smoke"], cwd=temp, env=env, check=True, timeout=300)


def main() -> int:
    version = project_version()
    work = REPO_ROOT / "build" / "release"
    output = REPO_ROOT / "dist" / "release"
    for path in (work, output):
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True)

    icon = work / "icon.png"
    make_icon(icon)
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean"]
        + ["--distpath", work / "app", "--workpath", work / "pyinstaller"]
        + [REPO_ROOT / "release" / "chess_puzzles.spec"],
        env={**os.environ, "CHESS_PUZZLES_ICON": str(icon), "CHESS_PUZZLES_VERSION": version},
        check=True,
    )

    folder = output / archive_stem(version)
    if sys.platform == "darwin":
        folder.mkdir()
        name = f"{APP}.app"
        shutil.copytree(work / "app" / name, folder / name, symlinks=True)
    else:
        shutil.copytree(work / "app" / APP, folder, symlinks=True)
    copy_licenses(folder / "licenses")
    repository = os.environ.get("GITHUB_REPOSITORY")
    source = f"Source code: https://github.com/{repository}" if repository else ""
    readme = (REPO_ROOT / "release" / "README.txt").read_text(encoding="utf-8")
    (folder / "README.txt").write_text(
        readme.format(version=version, source=source).rstrip() + "\n", encoding="utf-8"
    )

    archive = make_archive(folder)
    check_archive(archive)
    shutil.rmtree(folder)
    print(f"RELEASE OK: {archive} ({archive.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
