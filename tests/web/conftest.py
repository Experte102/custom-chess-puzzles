"""Small deterministic puzzle bundle and HTTP client for web integration tests."""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from pathlib import Path

import pytest
import zstandard as zstd
from fastapi.testclient import TestClient

from chess_puzzles.data import repository
from chess_puzzles.web.app import create_app

FIXTURE_CSV = Path(__file__).resolve().parents[1] / "fixtures" / "web_puzzles.csv"
FIXED_NOW = "2026-11-29T12:00:00Z"


def sequence_clock(*timestamps: str):
    """Return a clock that advances through timestamps and holds the last one."""
    values = list(timestamps) or [FIXED_NOW]
    cursor = itertools.chain(values, itertools.repeat(values[-1]))
    return lambda: next(cursor)


@pytest.fixture
def small_web_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Expose a five-puzzle fixture bundle to Database.initialize()."""
    target = tmp_path / "web_puzzles.csv.zst"
    with zstd.open(target, "wt", encoding="utf-8", newline="") as stream:
        stream.write(FIXTURE_CSV.read_text(encoding="utf-8"))
    monkeypatch.setattr(repository, "bundle_path", lambda: target)
    return target


@pytest.fixture
def web_client(
    tmp_path: Path, small_web_bundle: Path
) -> Iterator[TestClient]:
    """Serve the app with a temporary database and a fixed default clock."""
    with TestClient(create_app(db_path=tmp_path / "puzzles.db")) as client:
        client.app.state.clock = lambda: FIXED_NOW
        yield client
