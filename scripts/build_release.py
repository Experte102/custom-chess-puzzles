"""Build the desktop app, its archive and its installer for the current operating system.

PyInstaller cannot cross-compile, so each system builds its own archive; see
``.github/workflows/release.yml``. Install the tools with ``pip install -e ".[build]"``
in a dedicated environment. The Windows installer also needs Inno Setup 6. Output goes to ``dist/release``.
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
BUNDLED_PACKAGES = ("certifi", "chess", "pygame-ce", "zstandard", "pyinstaller")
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
        # Dragging the app onto the Applications link installs it.
        (folder / "Applications").symlink_to("/Applications")
        archive = folder.with_name(f"{folder.name}.dmg")
        subprocess.run(
            ["hdiutil", "create", "-volname", "Chess Puzzles", "-srcfolder", folder]
            + ["-format", "UDZO", archive],
            check=True,
        )
        return archive
    kind = "zip" if sys.platform == "win32" else "gztar"
    return Path(shutil.make_archive(str(folder), kind, folder.parent, folder.name))


def check_archive(archive: Path) -> None:
    """Extract the finished archive elsewhere and run its smoke check."""
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / archive.name.removesuffix(".gz").rsplit(".", 1)[0]
        if sys.platform == "darwin":
            mount = Path(temp) / "mount"
            mount.mkdir()
            folder.mkdir()
            attach = ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount, archive]
            subprocess.run(attach, check=True)
            try:
                subprocess.run(
                    ["ditto", mount / f"{APP}.app", folder / f"{APP}.app"], check=True
                )
            finally:
                subprocess.run(["hdiutil", "detach", "-force", mount], check=True)
        elif sys.platform == "win32":
            shutil.unpack_archive(archive, temp)
        else:
            shutil.unpack_archive(archive, temp, filter="data")
        program = {
            "win32": folder / f"{APP}.exe",
            "darwin": folder / f"{APP}.app" / "Contents" / "MacOS" / APP,
        }.get(sys.platform, folder / APP)
        env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
        subprocess.run([program, "--smoke"], cwd=temp, env=env, check=True, timeout=300)
        # Shows that the packaged certificates work; an offline build may skip it.
        checked = subprocess.run([program, "--check-update"], cwd=temp, env=env, check=False, timeout=120)
        if checked.returncode:
            message = "The packaged app could not reach the update information"
            if os.environ.get("CI"):
                raise SystemExit(message)
            print(f"WARNING: {message}")


def find_inno_setup() -> str | None:
    on_path = shutil.which("ISCC")
    default = Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe"
    return on_path or (str(default) if default.is_file() else None)


def make_windows_installer(folder: Path, version: str, icon: Path) -> Path | None:
    from PIL import Image

    compiler = find_inno_setup()
    if compiler is None:
        if os.environ.get("CI"):
            raise SystemExit("Inno Setup 6 is required to build the Windows installer")
        print("Skipping the Windows installer: Inno Setup 6 is not installed")
        return None
    ico = icon.with_suffix(".ico")
    with Image.open(icon) as image:
        image.save(ico, sizes=[(size, size) for size in (16, 24, 32, 48, 64, 128, 256)])
    name = f"{folder.name}-setup"
    values = {
        "Version": version,
        "Icon": ico,
        "Source": folder,
        "Output": folder.parent,
        "Name": name,
    }
    subprocess.run(
        [compiler, "/Qp"]
        + [f"/D{key}={value}" for key, value in values.items()]
        + [REPO_ROOT / "release" / "windows.iss"],
        check=True,
    )
    return folder.parent / f"{name}.exe"


def make_deb(folder: Path, version: str, icon: Path, work: Path) -> Path:
    from PIL import Image

    root = work / "deb"
    shutil.copytree(folder, root / "opt" / "chess-puzzles", symlinks=True)
    for path in ("DEBIAN", "usr/bin", "usr/share/applications"):
        (root / path).mkdir(parents=True)
    (root / "usr/bin/chess-puzzles").symlink_to(f"/opt/chess-puzzles/{APP}")
    shutil.copy(REPO_ROOT / "release" / "chess-puzzles.desktop", root / "usr/share/applications")
    for size in (48, 128, 256, 512):
        target = root / f"usr/share/icons/hicolor/{size}x{size}/apps/chess-puzzles.png"
        target.parent.mkdir(parents=True)
        with Image.open(icon) as image:
            image.resize((size, size), Image.Resampling.LANCZOS).save(target)
    machine = {"x64": "amd64"}.get(folder.name.rsplit("-", 1)[1], "arm64")
    installed = sum(path.lstat().st_size for path in root.rglob("*") if path.is_file())
    libc = platform.libc_ver()[1]
    (root / "DEBIAN" / "control").write_text(
        "Package: chess-puzzles\n"
        f"Version: {version}\n"
        f"Architecture: {machine}\n"
        "Section: games\n"
        "Priority: optional\n"
        f"Installed-Size: {installed // 1024}\n"
        f"Depends: libc6 (>= {libc})\n"
        "Maintainer: RedBlue-Games <noreply@chess-puzzles.invalid>\n"
        "Homepage: https://github.com/RedBlue-Games/custom-chess-puzzles\n"
        "Description: Offline chess tactics trainer\n"
        " Repeat collections of chess puzzles until every one is solved.\n",
        encoding="utf-8",
    )
    package = folder.with_name(f"{folder.name}.deb")
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", root, package], check=True)
    return package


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
    installer = None
    if sys.platform == "win32":
        installer = make_windows_installer(folder, version, icon)
    elif sys.platform == "linux":
        installer = make_deb(folder, version, icon, work)
    shutil.rmtree(folder)
    for path in filter(None, (archive, installer)):
        print(f"RELEASE OK: {path} ({path.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
