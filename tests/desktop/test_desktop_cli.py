"""Tests for the desktop CLI entrypoint, smoke mode, and Python 3.14 packaging markers."""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from chess_puzzles.desktop import __main__ as cli
from chess_puzzles.desktop import app as desktop_app

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_pyproject_selects_pygame_ce_on_python_314():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    deps = data["project"]["dependencies"]
    ce_deps = [d for d in deps if d.startswith("pygame-ce")]
    pygame_deps = [d for d in deps if d.startswith(("pygame>", "pygame="))]
    assert len(ce_deps) == 1
    assert "python_version >= '3.14'" in ce_deps[0].replace('"', "'")
    assert len(pygame_deps) == 1
    assert "python_version < '3.14'" in pygame_deps[0].replace('"', "'")


@pytest.mark.skipif(
    not desktop_app.pygame_available(), reason="pygame not installed"
)
def test_smoke_in_process(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    db_file = tmp_path / "smoke.db"
    assert cli.main(["--smoke", "--db", str(db_file)]) == 0
    assert db_file.is_file()


@pytest.mark.skipif(
    not desktop_app.pygame_available(), reason="pygame not installed"
)
def test_smoke_default_temp_db_closes_before_cleanup(monkeypatch):
    # Regression: on Windows the temp dir cleanup fails with PermissionError if the
    # SQLite connection is still open when TemporaryDirectory exits.
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    assert cli.main(["--smoke"]) == 0


def test_smoke_without_pygame_prints_actionable_message(monkeypatch, capsys):
    monkeypatch.setattr(cli, "pygame_available", lambda: False)
    assert cli.main(["--smoke"]) == 1
    out = capsys.readouterr().out
    assert "Pygame is not installed" in out
    assert "pygame-ce" in out


def test_run_without_pygame_returns_1_without_traceback(monkeypatch, capsys):
    monkeypatch.setattr(desktop_app, "pygame_available", lambda: False)
    assert desktop_app.run(db_path=None) == 1
    out = capsys.readouterr().out
    assert "pip install" in out
    assert "Traceback" not in out


def test_pygame_available_reraises_unrelated_missing_module(monkeypatch):
    real_import = __import__

    def fake_import(name, *args, **kwargs):
        if name == "pygame":
            raise ModuleNotFoundError("No module named 'chess'", name="chess")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", fake_import)
    with pytest.raises(ModuleNotFoundError, match="chess"):
        desktop_app.pygame_available()


def test_module_smoke_subprocess_from_outside_repo(tmp_path):
    if not desktop_app.pygame_available():
        pytest.skip("pygame not installed")
    env = dict(os.environ)
    src_dir = str(REPO_ROOT / "src")
    env["PYTHONPATH"] = src_dir + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "chess_puzzles.desktop",
            "--smoke",
            "--db",
            str(tmp_path / "subprocess.db"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    combined = proc.stdout + proc.stderr
    assert proc.returncode == 0, combined
    assert "SMOKE OK" in combined
