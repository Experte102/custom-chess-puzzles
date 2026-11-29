"""Database initialization, deterministic queries, and persistence round-trips."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from chess_puzzles.data import repository as repository_module
from chess_puzzles.data.repository import Database

SET_SPEC = {
    "set_id": None,
    "name": "Mixed practice",
    "rating_min": 1200,
    "rating_max": 1599,
    "themes_any": ["pin"],
    "count": 4,
    "seed": 42,
    "mastery_target": 3,
    "created_at": "2026-11-29T12:00:00Z",
}


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, small_bundle_path: Path):
    monkeypatch.setattr(repository_module, "bundle_path", lambda: small_bundle_path)
    database = Database(tmp_path / "puzzles.sqlite3")
    database.initialize()
    yield database
    database.close()


def _puzzle_count(db_path: Path) -> int:
    with sqlite3.connect(db_path) as connection:
        return connection.execute("SELECT COUNT(*) FROM puzzles").fetchone()[0]


def test_initialize_loads_bundle_once_and_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, small_bundle_path: Path
) -> None:
    monkeypatch.setattr(repository_module, "bundle_path", lambda: small_bundle_path)
    db_path = tmp_path / "fresh.sqlite3"

    first = Database(db_path)
    first.initialize()
    first.initialize()
    assert _puzzle_count(db_path) == 16
    first.close()

    second = Database(db_path)
    second.initialize()
    assert _puzzle_count(db_path) == 16
    second.close()


def test_find_puzzles_is_deterministic_and_filters_correctly(repository: Database) -> None:
    spec = {"rating_min": None, "rating_max": None, "themes_any": [], "count": 5, "seed": 7}
    first = repository.find_puzzles(spec)
    second = repository.find_puzzles(spec)
    assert [puzzle["puzzle_id"] for puzzle in first] == [
        puzzle["puzzle_id"] for puzzle in second
    ]
    assert len(first) == 5

    by_rating = repository.find_puzzles(
        {"rating_min": 1200, "rating_max": 1599, "themes_any": [], "count": 10, "seed": 1}
    )
    assert len(by_rating) == 4
    assert all(1200 <= puzzle["rating"] <= 1599 for puzzle in by_rating)

    by_theme = repository.find_puzzles(
        {"rating_min": None, "rating_max": None, "themes_any": ["pin", "endgame"], "count": 20, "seed": 2}
    )
    assert len(by_theme) == 8
    assert all(
        {"pin", "endgame"}.intersection(puzzle["themes"]) for puzzle in by_theme
    )

    combined = repository.find_puzzles(
        {"rating_min": 1200, "rating_max": 1599, "themes_any": ["pin"], "count": 20, "seed": 3}
    )
    assert len(combined) == 4
    assert all(
        1200 <= puzzle["rating"] <= 1599 and "pin" in puzzle["themes"]
        for puzzle in combined
    )


def test_find_puzzles_returns_empty_list_when_nothing_matches(
    repository: Database,
) -> None:
    assert repository.find_puzzles(
        {"rating_min": 3000, "rating_max": None, "themes_any": [], "count": 5, "seed": 1}
    ) == []
    assert repository.find_puzzles(
        {
            "rating_min": None,
            "rating_max": None,
            "themes_any": ["no-such-theme"],
            "count": 5,
            "seed": 1,
        }
    ) == []
    assert repository.find_puzzles(
        {
            "rating_min": None,
            "rating_max": None,
            "themes_any": [],
            "count": 100,
            "seed": 1,
        }
    ) == repository.find_puzzles(
        {
            "rating_min": None,
            "rating_max": None,
            "themes_any": [],
            "count": 100,
            "seed": 1,
        }
    )


def test_get_puzzle_returns_record_or_none(repository: Database) -> None:
    puzzle = repository.find_puzzles(
        {"rating_min": None, "rating_max": None, "themes_any": [], "count": 1, "seed": 9}
    )[0]
    assert repository.get_puzzle(puzzle["puzzle_id"]) == puzzle
    assert repository.get_puzzle("does-not-exist") is None


def test_set_and_progress_round_trip(repository: Database) -> None:
    saved = repository.save_set(SET_SPEC)
    assert isinstance(saved["set_id"], int)
    assert saved["set_id"] >= 1
    assert repository.get_set(saved["set_id"]) == saved
    assert saved in repository.list_sets()

    puzzle_id = repository.find_puzzles(
        {"rating_min": None, "rating_max": None, "themes_any": [], "count": 1, "seed": 11}
    )[0]["puzzle_id"]
    progress = {
        "puzzle_id": puzzle_id,
        "set_id": saved["set_id"],
        "correct_streak": 2,
        "graduated": False,
        "attempts": 3,
        "last_attempt_at": "2026-11-29T12:05:00Z",
    }
    repository.save_progress(progress)
    assert repository.get_progress(saved["set_id"]) == [progress]

    updated = {**progress, "correct_streak": 3, "graduated": True, "attempts": 4}
    repository.save_progress(updated)
    assert repository.get_progress(saved["set_id"]) == [updated]
    assert repository.get_progress(saved["set_id"] + 1) == []


def test_attempts_and_sessions_round_trip(repository: Database) -> None:
    first_set = repository.save_set(SET_SPEC)
    second_set = repository.save_set({**SET_SPEC, "set_id": None, "name": "Endgames"})

    session = repository.save_session(
        {
            "session_id": None,
            "set_id": first_set["set_id"],
            "started_at": "2026-11-29T12:00:00Z",
            "finished_at": "2026-11-29T12:10:00Z",
            "puzzles_attempted": 2,
            "solved": 1,
            "failed": 1,
            "accuracy": 0.5,
            "duration_ms": 600000,
        }
    )
    assert isinstance(session["session_id"], int)
    assert repository.get_session(session["session_id"]) == session
    assert repository.list_sessions() == [session]
    assert repository.list_sessions(first_set["set_id"]) == [session]
    assert repository.list_sessions(second_set["set_id"]) == []

    attempt = repository.save_attempt(
        {
            "attempt_id": None,
            "set_id": first_set["set_id"],
            "session_id": session["session_id"],
            "puzzle_id": "sample-puzzle",
            "solved": True,
            "moves_played": ["e2e4", "d7d5"],
            "duration_ms": 1234,
            "occurred_at": "2026-11-29T12:01:00Z",
        }
    )
    assert isinstance(attempt["attempt_id"], int)
    other_attempt = repository.save_attempt(
        {
            "attempt_id": None,
            "set_id": second_set["set_id"],
            "session_id": session["session_id"],
            "puzzle_id": "other-puzzle",
            "solved": False,
            "moves_played": ["e2e4"],
            "duration_ms": 500,
            "occurred_at": "2026-11-29T12:02:00Z",
        }
    )
    assert repository.get_attempts() == [attempt, other_attempt]
    assert repository.get_attempts(first_set["set_id"]) == [attempt]
    assert repository.get_attempts(second_set["set_id"]) == [other_attempt]


def test_session_state_round_trip(repository: Database) -> None:
    session = repository.save_session(
        {
            "session_id": None,
            "set_id": 1,
            "started_at": "2026-11-29T12:00:00Z",
            "finished_at": "2026-11-29T12:10:00Z",
            "puzzles_attempted": 0,
            "solved": 0,
            "failed": 0,
            "accuracy": 0.0,
            "duration_ms": 0,
        }
    )
    session_id = session["session_id"]
    assert repository.load_session_state(session_id) is None

    state = {"queue": ["p1", "p2"], "index": 0, "active": True}
    repository.save_session_state(session_id, state)
    assert repository.load_session_state(session_id) == state

    repository.save_session_state(session_id, {"queue": [], "index": 2, "active": False})
    assert repository.load_session_state(session_id) == {
        "queue": [],
        "index": 2,
        "active": False,
    }
