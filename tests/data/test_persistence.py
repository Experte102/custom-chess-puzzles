"""Regression test: writes survive closing and reopening the database."""

from __future__ import annotations

from pathlib import Path

import pytest

from chess_puzzles.data import repository as repository_module
from chess_puzzles.data.repository import Database


def test_writes_survive_close_and_reopen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, small_bundle_path: Path
) -> None:
    monkeypatch.setattr(repository_module, "bundle_path", lambda: small_bundle_path)
    db_path = tmp_path / "persisted.sqlite3"

    first = Database(db_path)
    first.initialize()
    saved_set = first.save_set(
        {
            "set_id": None,
            "name": "Persisted practice",
            "rating_min": None,
            "rating_max": None,
            "themes_any": ["pin"],
            "count": 3,
            "seed": 7,
            "mastery_target": 2,
            "created_at": "2026-11-29T13:00:00Z",
        }
    )
    puzzle_id = first.find_puzzles(
        {
            "rating_min": None,
            "rating_max": None,
            "themes_any": [],
            "count": 1,
            "seed": 7,
        }
    )[0]["puzzle_id"]
    progress = {
        "puzzle_id": puzzle_id,
        "set_id": saved_set["set_id"],
        "correct_streak": 1,
        "graduated": False,
        "attempts": 2,
        "last_attempt_at": "2026-11-29T13:05:00Z",
    }
    first.save_progress(progress)
    session = first.save_session(
        {
            "session_id": None,
            "set_id": saved_set["set_id"],
            "started_at": "2026-11-29T13:00:00Z",
            "finished_at": "2026-11-29T13:10:00Z",
            "puzzles_attempted": 1,
            "solved": 1,
            "failed": 0,
            "accuracy": 1.0,
            "duration_ms": 600000,
        }
    )
    attempt = first.save_attempt(
        {
            "attempt_id": None,
            "set_id": saved_set["set_id"],
            "session_id": session["session_id"],
            "puzzle_id": puzzle_id,
            "solved": True,
            "moves_played": ["e2e4", "d7d5"],
            "duration_ms": 1234,
            "occurred_at": "2026-11-29T13:01:00Z",
        }
    )
    state = {"queue": [puzzle_id], "index": 0, "active": True}
    first.save_session_state(session["session_id"], state)
    first.close()

    second = Database(db_path)
    second.initialize()
    assert second.get_set(saved_set["set_id"]) == saved_set
    assert second.list_sets() == [saved_set]
    assert second.get_progress(saved_set["set_id"]) == [progress]
    assert second.get_attempts() == [attempt]
    assert second.get_session(session["session_id"]) == session
    assert second.list_sessions() == [session]
    assert second.load_session_state(session["session_id"]) == state
    second.close()
