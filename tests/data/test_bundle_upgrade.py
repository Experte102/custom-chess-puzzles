"""Existing databases gain puzzles from a newer bundle without disturbing sets."""

from __future__ import annotations

import csv
import itertools
from pathlib import Path

import pytest
import zstandard as zstd

from chess_puzzles.data import repository as repository_module
from chess_puzzles.data.bundle import bundle_path
from chess_puzzles.data.repository import Database

SPEC = {"name": "s", "themes_any": [], "count": 5, "seed": 3, "mastery_target": 1}


def _write_bundle(path: Path, size: int) -> Path:
    with zstd.open(bundle_path(), "rt", encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        rows = list(itertools.islice(reader, size))
    with zstd.open(path, "wt", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=reader.fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _ids(puzzles: list[dict]) -> list[str]:
    return [puzzle["puzzle_id"] for puzzle in puzzles]


@pytest.fixture
def upgraded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    small = _write_bundle(tmp_path / "small.csv.zst", 20)
    large = _write_bundle(tmp_path / "large.csv.zst", 60)
    current = {"path": small}
    monkeypatch.setattr(repository_module, "bundle_path", lambda: current["path"])
    db = Database(tmp_path / "p.db")
    db.initialize()
    saved = db.save_set(SPEC)
    before = _ids(db.find_puzzles(saved))
    # Databases from older app versions carry no bundle checksum.
    db._require_connection().execute("PRAGMA user_version = 0")
    current["path"] = large
    db.initialize()
    yield db, saved, before
    db.close()


def test_upgrade_adds_missing_puzzles_once(upgraded):
    db, _, _ = upgraded
    everything = {"count": 1000, "seed": 0}
    assert len(db.find_puzzles(everything)) == 60
    db.initialize()
    assert len(db.find_puzzles(everything)) == 60


def test_upgrade_keeps_existing_set_puzzles_and_order(upgraded):
    db, saved, before = upgraded
    assert _ids(db.find_puzzles(db.get_set(saved["set_id"]))) == before
    # The same filters without the saved set sample from the larger pool.
    assert _ids(db.find_puzzles(SPEC)) != before


def test_editing_a_pinned_set_applies_new_filters(upgraded):
    db, saved, _ = upgraded
    edited = db.save_set({**saved, "count": 30})
    assert edited["set_id"] == saved["set_id"]
    assert len(db.find_puzzles(edited)) == 30
