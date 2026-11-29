from __future__ import annotations

import copy

import pytest
from _fixtures import core_puzzles

from chess_puzzles.core.stats import RATING_BANDS, build_stats, per_puzzle_history

TODAY = "2026-11-29"


def _attempt(
    puzzle_id: str, solved: bool, occurred_at: str, duration_ms: int
) -> dict[str, object]:
    return {
        "attempt_id": None,
        "set_id": 1,
        "session_id": 1,
        "puzzle_id": puzzle_id,
        "solved": solved,
        "moves_played": ["e7e5"],
        "duration_ms": duration_ms,
        "occurred_at": occurred_at,
    }


ATTEMPTS = [
    _attempt("mate_in_one", True, "2026-11-29T09:00:00Z", 700),
    _attempt("opening_line", False, "2026-11-28T11:00:00Z", 2000),
    _attempt("low_band_fork", True, "2026-11-27T10:00:00Z", 1500),
    _attempt("high_band_endgame", True, "2026-11-29T10:00:00Z", 1100),
    _attempt("opening_line", True, "2026-11-28T10:00:00Z", 900),
    _attempt("low_band_fork", False, "2026-11-29T11:00:00Z", 3000),
    _attempt("low_band_fork", True, "2026-11-26T08:00:00Z", 2500),
]

SESSIONS = [
    {
        "session_id": 1,
        "set_id": 1,
        "started_at": "2026-11-26T08:00:00Z",
        "finished_at": "2026-11-28T11:00:00Z",
        "puzzles_attempted": 4,
        "solved": 3,
        "failed": 1,
        "accuracy": 0.75,
        "duration_ms": 7000,
    },
    {
        "session_id": 2,
        "set_id": 1,
        "started_at": "2026-11-29T09:00:00Z",
        "finished_at": "2026-11-29T10:00:00Z",
        "puzzles_attempted": 5,
        "solved": 4,
        "failed": 1,
        "accuracy": 0.8,
        "duration_ms": 9000,
    },
    {
        "session_id": 3,
        "set_id": 1,
        "started_at": "2026-11-29T11:00:00Z",
        "finished_at": "2026-11-29T11:00:00Z",
        "puzzles_attempted": 0,
        "solved": 0,
        "failed": 0,
        "accuracy": 0.0,
        "duration_ms": 0,
    },
]


def test_build_stats_aggregates_every_snapshot_field() -> None:
    puzzles = core_puzzles(
        "opening_line", "mate_in_one", "low_band_fork", "high_band_endgame"
    )

    stats = build_stats(puzzles, ATTEMPTS, SESSIONS, TODAY)

    assert set(stats) == {
        "total_puzzles",
        "total_attempts",
        "total_solved",
        "overall_accuracy",
        "current_daily_streak",
        "longest_daily_streak",
        "longest_solve_streak",
        "best_session_accuracy",
        "fastest_solve_ms",
        "by_theme",
        "by_rating_band",
    }
    assert stats["total_puzzles"] == 4
    assert stats["total_attempts"] == 7
    assert stats["total_solved"] == 5
    assert stats["overall_accuracy"] == pytest.approx(5 / 7)
    assert stats["current_daily_streak"] == 4
    assert stats["longest_daily_streak"] == 4
    assert stats["longest_solve_streak"] == 3
    assert stats["best_session_accuracy"] == pytest.approx(0.8)
    assert stats["fastest_solve_ms"] == 700

    assert list(stats["by_rating_band"]) == list(RATING_BANDS)
    assert stats["by_rating_band"]["0-1199"]["attempts"] == 3
    assert stats["by_rating_band"]["0-1199"]["solved"] == 2
    assert stats["by_rating_band"]["0-1199"]["accuracy"] == pytest.approx(2 / 3)
    assert stats["by_rating_band"]["1200-1599"] == {
        "attempts": 2,
        "solved": 1,
        "accuracy": 0.5,
    }
    assert stats["by_rating_band"]["1600-1999"] == {
        "attempts": 1,
        "solved": 1,
        "accuracy": 1.0,
    }
    assert stats["by_rating_band"]["2000+"] == {
        "attempts": 1,
        "solved": 1,
        "accuracy": 1.0,
    }

    assert stats["by_theme"]["fork"] == {
        "attempts": 5,
        "solved": 3,
        "accuracy": pytest.approx(3 / 5),
    }
    assert stats["by_theme"]["opening"] == {
        "attempts": 2,
        "solved": 1,
        "accuracy": 0.5,
    }
    assert stats["by_theme"]["mateInOne"]["solved"] == 1
    assert stats["by_theme"]["backRankMate"]["accuracy"] == 1.0
    assert stats["by_theme"]["endgame"] == {
        "attempts": 1,
        "solved": 1,
        "accuracy": 1.0,
    }


def test_build_stats_uses_empty_defaults_without_records() -> None:
    assert build_stats({}, [], [], TODAY) == {
        "total_puzzles": 0,
        "total_attempts": 0,
        "total_solved": 0,
        "overall_accuracy": 0.0,
        "current_daily_streak": 0,
        "longest_daily_streak": 0,
        "longest_solve_streak": 0,
        "best_session_accuracy": 0.0,
        "fastest_solve_ms": None,
        "by_theme": {},
        "by_rating_band": {
            "0-1199": {"attempts": 0, "solved": 0, "accuracy": 0.0},
            "1200-1599": {"attempts": 0, "solved": 0, "accuracy": 0.0},
            "1600-1999": {"attempts": 0, "solved": 0, "accuracy": 0.0},
            "2000+": {"attempts": 0, "solved": 0, "accuracy": 0.0},
        },
    }


def test_daily_streak_can_end_yesterday_when_today_has_no_attempt() -> None:
    puzzles = core_puzzles("opening_line")
    attempts = [
        _attempt("opening_line", True, "2026-11-27T10:00:00Z", 100),
        _attempt("opening_line", True, "2026-11-28T10:00:00Z", 200),
    ]

    stats = build_stats(puzzles, attempts, [], TODAY)

    assert stats["current_daily_streak"] == 2
    assert stats["longest_daily_streak"] == 2


def test_per_puzzle_history_orders_attempts_and_adds_unknown_puzzles() -> None:
    puzzles = core_puzzles(
        "opening_line", "mate_in_one", "low_band_fork", "high_band_endgame"
    )
    attempts = [
        _attempt("low_band_fork", True, "2026-11-27T10:00:00Z", 1500),
        _attempt("missing", False, "2026-11-29T10:00:00Z", 900),
        _attempt("low_band_fork", False, "2026-11-29T11:00:00Z", 3000),
        _attempt("low_band_fork", True, "2026-11-26T08:00:00Z", 2500),
    ]
    attempts_before = copy.deepcopy(attempts)

    history = per_puzzle_history(attempts, puzzles)

    assert set(history) == set(puzzles) | {"missing"}
    assert [item["occurred_at"] for item in history["low_band_fork"]["history"]] == [
        "2026-11-26T08:00:00Z",
        "2026-11-27T10:00:00Z",
        "2026-11-29T11:00:00Z",
    ]
    assert history["low_band_fork"]["attempts"] == 3
    assert history["low_band_fork"]["solved"] == 2
    assert history["low_band_fork"]["accuracy"] == pytest.approx(2 / 3)
    assert history["mate_in_one"] == {
        "puzzle_id": "mate_in_one",
        "attempts": 0,
        "solved": 0,
        "accuracy": 0.0,
        "history": [],
    }
    assert history["missing"]["attempts"] == 1
    assert history["missing"]["accuracy"] == 0.0
    assert attempts == attempts_before
