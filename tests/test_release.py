"""Tests for running as a packaged app and for the release script."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from chess_puzzles.data import repository
from chess_puzzles.data.bundle import bundle_path
from chess_puzzles.desktop import engine

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    return tmp_path


def test_packaged_app_reads_its_own_bundle(frozen):
    assert bundle_path() == frozen / "data" / "puzzles.csv.zst"


@pytest.mark.parametrize("original", [None, "/usr/lib/custom"])
def test_packaged_linux_app_hides_its_libraries_from_the_engine(frozen, monkeypatch, original):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("LD_LIBRARY_PATH", str(frozen))
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    if original:
        monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", original)
    assert engine.engine_environment().get("LD_LIBRARY_PATH") == original


def test_first_import_reports_progress(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "bundle_path", lambda: REPO_ROOT / "tests/fixtures/core_puzzles.csv")
    monkeypatch.setattr(repository, "iter_bundle_puzzles", lambda _: ({**PUZZLE, "puzzle_id": str(i)} for i in range(5)))
    monkeypatch.setattr(repository, "PROGRESS_EVERY", 2)
    seen: list[int] = []
    database = repository.Database(tmp_path / "test.db")
    database.initialize(seen.append)
    database.initialize(seen.append)
    database.close()
    assert seen == [0, 2, 4]


PUZZLE = {
    "fen": "6k1/5ppp/8/8/8/8/5PPP/R5K1 b - - 0 1",
    "moves_uci": ["h7h6", "a1a8"],
    "rating": 1000,
    "rating_deviation": 80,
    "popularity": 90,
    "plays": 10,
    "themes": ["fork"],
    "game_url": "",
    "opening_tags": [],
}


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("win32", "AMD64", "ChessPuzzles-1.2.3-windows-x64"),
        ("linux", "x86_64", "ChessPuzzles-1.2.3-linux-x64"),
        ("darwin", "arm64", "ChessPuzzles-1.2.3-macos-arm64"),
    ],
)
def test_archive_names(system, machine, expected):
    path = REPO_ROOT / "scripts" / "build_release.py"
    spec = importlib.util.spec_from_file_location("build_release", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.archive_stem("1.2.3", system, machine) == expected
