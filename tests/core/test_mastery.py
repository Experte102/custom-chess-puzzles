from __future__ import annotations

import copy

from chess_puzzles.core.mastery import (
    create_session,
    is_complete,
    session_summary,
    submit_attempt,
)

STARTED_AT = "2026-11-29T09:00:00Z"


def test_create_session_orders_puzzles_with_injected_seed() -> None:
    puzzle_ids = ["p1", "p2", "p3", "p4"]
    before = list(puzzle_ids)

    state = create_session(1, 2, puzzle_ids, 7, STARTED_AT)

    assert state["queue"] == ["p4", "p2", "p1", "p3"]
    assert state["index"] == 0
    assert state["attempts"] == []
    assert state["finished_at"] is None
    assert state["progress"]["p1"] == {
        "puzzle_id": "p1",
        "set_id": 1,
        "correct_streak": 0,
        "graduated": False,
        "attempts": 0,
        "last_attempt_at": None,
    }
    assert puzzle_ids == before


def test_create_session_preserves_progress_and_skips_graduated() -> None:
    progress = {
        "p1": {
            "puzzle_id": "p1",
            "set_id": 1,
            "correct_streak": 1,
            "graduated": False,
            "attempts": 3,
            "last_attempt_at": "2026-11-28T12:00:00Z",
        },
        "p4": {
            "puzzle_id": "p4",
            "set_id": 1,
            "correct_streak": 2,
            "graduated": True,
            "attempts": 4,
            "last_attempt_at": "2026-11-28T13:00:00Z",
        },
    }
    before = copy.deepcopy(progress)

    state = create_session(
        1, 2, ["p1", "p2", "p3", "p4"], 7, STARTED_AT, progress=progress
    )

    assert state["queue"] == ["p2", "p1", "p3"]
    assert state["progress"]["p1"] == progress["p1"]
    assert state["progress"]["p4"]["graduated"] is True
    assert progress == before


def test_correct_attempts_increment_streak_and_graduate() -> None:
    state = create_session(1, 2, ["solo"], 7, STARTED_AT)

    after_first = submit_attempt(
        state, "solo", True, ["e7e5"], 1000, "2026-11-29T09:05:00Z"
    )
    after_second = submit_attempt(
        after_first, "solo", True, ["b8c6"], 1500, "2026-11-29T09:10:00Z"
    )

    assert after_first["progress"]["solo"]["correct_streak"] == 1
    assert after_first["progress"]["solo"]["graduated"] is False
    assert after_first["queue"] == ["solo", "solo"]
    assert after_first["finished_at"] is None

    assert after_second["progress"]["solo"]["correct_streak"] == 2
    assert after_second["progress"]["solo"]["graduated"] is True
    assert after_second["progress"]["solo"]["attempts"] == 2
    assert after_second["index"] == 2
    assert is_complete(after_second) is True
    assert after_second["finished_at"] == "2026-11-29T09:10:00Z"
    assert after_second["attempts"][1] == {
        "attempt_id": None,
        "set_id": 1,
        "session_id": 0,
        "puzzle_id": "solo",
        "solved": True,
        "moves_played": ["b8c6"],
        "duration_ms": 1500,
        "occurred_at": "2026-11-29T09:10:00Z",
    }


def test_wrong_attempt_resets_streak_and_requeues_for_later() -> None:
    progress = {
        "p1": {
            "puzzle_id": "p1",
            "set_id": 1,
            "correct_streak": 1,
            "graduated": False,
            "attempts": 3,
            "last_attempt_at": "2026-11-28T12:00:00Z",
        }
    }
    state = create_session(1, 2, ["p1", "p2"], 1, STARTED_AT, progress=progress)

    after_p2 = submit_attempt(
        state, "p2", True, ["e7e5"], 500, "2026-11-29T10:01:00Z"
    )
    after_p1 = submit_attempt(
        after_p2, "p1", False, ["e7e6"], 700, "2026-11-29T10:02:00Z"
    )

    assert after_p2["queue"] == ["p2", "p1", "p2"]
    assert after_p1["progress"]["p1"]["correct_streak"] == 0
    assert after_p1["progress"]["p1"]["graduated"] is False
    assert after_p1["progress"]["p1"]["attempts"] == 4
    assert after_p1["progress"]["p1"]["last_attempt_at"] == "2026-11-29T10:02:00Z"
    assert after_p1["queue"] == ["p2", "p1", "p2", "p1"]
    assert after_p1["index"] == 2


def test_session_completes_when_every_puzzle_graduates() -> None:
    state = create_session(3, 1, ["p1", "p2"], 1, "2026-11-29T11:00:00Z")

    after_p2 = submit_attempt(
        state, "p2", True, ["e7e5"], 800, "2026-11-29T11:01:00Z"
    )
    after_p1 = submit_attempt(
        after_p2, "p1", True, ["e7e5"], 1200, "2026-11-29T11:02:00Z"
    )

    assert is_complete(state) is False
    assert is_complete(after_p2) is False
    assert is_complete(after_p1) is True
    assert session_summary(after_p1) == {
        "session_id": 0,
        "set_id": 3,
        "started_at": "2026-11-29T11:00:00Z",
        "finished_at": "2026-11-29T11:02:00Z",
        "puzzles_attempted": 2,
        "solved": 2,
        "failed": 0,
        "accuracy": 1.0,
        "duration_ms": 2000,
    }


def test_session_summary_defaults_and_uses_persisted_session_id() -> None:
    state = create_session(1, 2, ["p1", "p2"], 7, "2026-11-29T12:00:00Z")

    assert session_summary(state) == {
        "session_id": 0,
        "set_id": 1,
        "started_at": "2026-11-29T12:00:00Z",
        "finished_at": "",
        "puzzles_attempted": 0,
        "solved": 0,
        "failed": 0,
        "accuracy": 0.0,
        "duration_ms": 0,
    }

    after_fail = submit_attempt(
        state, "p2", False, ["e7e6"], 400, "2026-11-29T12:05:00Z"
    )
    after_fail["session_id"] = 99
    summary = session_summary(after_fail)

    assert summary["session_id"] == 99
    assert summary["finished_at"] == ""
    assert summary["solved"] == 0
    assert summary["failed"] == 1
    assert summary["puzzles_attempted"] == 1
    assert summary["accuracy"] == 0.0
    assert summary["duration_ms"] == 400


def test_submit_attempt_never_mutates_inputs() -> None:
    state = create_session(1, 2, ["p1", "p2"], 7, STARTED_AT)
    before = copy.deepcopy(state)
    moves = ["e7e5"]

    result = submit_attempt(state, "p2", True, moves, 600, "2026-11-29T13:00:00Z")

    assert state == before
    assert moves == ["e7e5"]
    assert result["progress"] is not state["progress"]
    assert result["queue"] is not state["queue"]
    assert result["attempts"] is not state["attempts"]
