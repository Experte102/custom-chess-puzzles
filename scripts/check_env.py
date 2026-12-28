"""Diagnose local install/import problems without importing chess_puzzles.

Run with the interpreter that fails, even when ``chess_puzzles`` is not importable:

    .venv\\Scripts\\python scripts\\check_env.py
    .venv\\Scripts\\python scripts\\check_env.py --json
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import os
import sys
import sysconfig
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]


def _pygame_install_hint() -> str:
    if sys.version_info >= (3, 14):
        return f'{sys.executable} -m pip install pygame-ce'
    return f"{sys.executable} -m pip install pygame"


def check_python_version() -> dict[str, Any]:
    ok = sys.version_info >= (3, 11)
    return {
        "name": "python_version",
        "ok": ok,
        "detail": f"{sys.version.split()[0]} ({sys.executable})",
        "fix": "" if ok else "Use Python 3.11 or newer (requires-python >= 3.11).",
    }


def check_pth_targets(purelib: Path | None = None) -> dict[str, Any]:
    purelib = purelib or Path(sysconfig.get_path("purelib"))
    broken: list[str] = []
    checked = 0
    if purelib.is_dir():
        for pth in sorted(purelib.glob("*.pth")):
            try:
                lines = pth.read_text(encoding="utf-8").splitlines()
            except OSError as exc:
                broken.append(f"{pth.name}: unreadable ({exc})")
                continue
            for raw in lines:
                line = raw.strip()
                if not line or line.startswith(("#", "import ")):
                    continue
                candidate = Path(line)
                if not candidate.is_absolute():
                    candidate = (pth.parent / candidate).resolve()
                checked += 1
                if not candidate.exists():
                    broken.append(f"{pth.name} -> {line} (path does not exist)")
    return {
        "name": "editable_pth_targets",
        "ok": not broken,
        "detail": "all .pth path targets exist" if not broken else "; ".join(broken),
        "fix": (
            ""
            if not broken
            else (
                "Stale editable install (often from a removed git worktree). Reinstall from this checkout: "
                f'{sys.executable} -m pip install -e "{REPO_ROOT}[dev]"'
            )
        ),
        "checked_paths": checked,
    }


def check_module(module_name: str, fix_hint: str | None = None) -> dict[str, Any]:
    try:
        spec = importlib.util.find_spec(module_name)
    except (ImportError, ValueError) as exc:
        spec = None
        detail = f"error locating {module_name}: {exc}"
    else:
        detail = (
            f"found at {spec.origin}"
            if spec is not None and spec.origin
            else ("namespace package" if spec is not None else "NOT FOUND")
        )
    ok = spec is not None
    fix = fix_hint or f'{sys.executable} -m pip install -e "{REPO_ROOT}[dev]"'
    return {
        "name": f"module:{module_name}",
        "ok": ok,
        "detail": detail,
        "fix": "" if ok else fix,
    }


def check_pygame() -> dict[str, Any]:
    result = check_module("pygame", fix_hint=_pygame_install_hint())
    if result["ok"]:
        dists = importlib.metadata.packages_distributions().get("pygame", [])
        versions = []
        for dist in dists:
            try:
                versions.append(f"{dist}=={importlib.metadata.version(dist)}")
            except importlib.metadata.PackageNotFoundError:
                versions.append(dist)
        suffix = f" [{', '.join(versions)}]" if versions else ""
        result["detail"] += suffix
        result["name"] = "module:pygame"
    return result


def _active_repo_root() -> Path:
    try:
        spec = importlib.util.find_spec("chess_puzzles.data.bundle")
    except (ImportError, ValueError):
        spec = None
    if spec is not None and spec.origin:
        # Mirrors chess_puzzles.data.bundle.bundle_path(): parents[3] of data/bundle.py
        return Path(spec.origin).resolve().parents[3]
    return REPO_ROOT


def check_bundle(repo_root: Path | None = None) -> dict[str, Any]:
    bundle = (repo_root or _active_repo_root()) / "data" / "puzzles.csv.zst"
    ok = bundle.is_file() and bundle.stat().st_size > 0
    return {
        "name": "bundled_puzzles",
        "ok": ok,
        "detail": str(bundle) if ok else f"missing or empty: {bundle}",
        "fix": "" if ok else "Restore data/puzzles.csv.zst from git (`git checkout -- data/puzzles.csv.zst`).",
    }


def run_checks() -> list[dict[str, Any]]:
    return [
        check_python_version(),
        check_pth_targets(),
        check_module("chess_puzzles"),
        check_module("chess", fix_hint=f"{sys.executable} -m pip install python-chess"),
        check_module("zstandard", fix_hint=f"{sys.executable} -m pip install zstandard"),
        check_pygame(),
        check_bundle(),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check chess-puzzles local environment health")
    parser.add_argument("--json", action="store_true", help="Print checks as JSON")
    args = parser.parse_args(argv)
    checks = run_checks()
    ok = all(c["ok"] for c in checks)
    if args.json:
        print(json.dumps({"ok": ok, "checks": checks}, indent=2))
    else:
        print(f"Python executable: {sys.executable}")
        print(f"Working directory: {os.getcwd()}")
        for item in checks:
            status = "OK" if item["ok"] else "FAIL"
            print(f"[{status}] {item['name']}: {item['detail']}")
            if not item["ok"] and item["fix"]:
                print(f"       fix: {item['fix']}")
        print("RESULT:", "ENV OK" if ok else "ENV FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
