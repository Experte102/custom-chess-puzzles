"""Pure aggregation of attempts, sessions, and puzzle metadata.

``build_stats`` returns exactly the StatsSnapshot shape from the architecture
contract. ``per_puzzle_history`` returns a mapping of puzzle ID to
``{"puzzle_id", "attempts", "solved", "accuracy", "history"}``, where
``history`` is the chronologically ordered list of attempt records.
"""

from __future__ import annotations

import copy
import logging
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from typing import Any

logger = logging.getLogger(__name__)

RATING_BANDS = ("0-1199", "1200-1599", "1600-1999", "2000+")


def _empty_bucket() -> dict[str, int | float]:
    return {"attempts": 0, "solved": 0, "accuracy": 0.0}


def _finalize_bucket(bucket: Mapping[str, int | float]) -> dict[str, int | float]:
    attempts = int(bucket["attempts"])
    solved = int(bucket["solved"])
    return {
        "attempts": attempts,
        "solved": solved,
        "accuracy": _accuracy(solved, attempts),
    }


def _accuracy(solved: int, attempts: int) -> float:
    if attempts <= 0:
        return 0.0
    return min(1.0, max(0.0, solved / attempts))


def _rating_band(rating: Any) -> str:
    value = int(rating)
    if value < 1200:
        return RATING_BANDS[0]
    if value < 1600:
        return RATING_BANDS[1]
    if value < 2000:
        return RATING_BANDS[2]
    return RATING_BANDS[3]


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _daily_streaks(
    attempts: Iterable[Mapping[str, Any]], today: Any
) -> tuple[int, int]:
    days = {
        _as_date(attempt["occurred_at"])
        for attempt in attempts
        if attempt.get("occurred_at")
    }
    today_date = _as_date(today)

    anchor: date | None = None
    if today_date in days:
        anchor = today_date
    elif today_date - timedelta(days=1) in days:
        anchor = today_date - timedelta(days=1)

    current = 0
    if anchor is not None:
        cursor = anchor
        while cursor in days:
            current += 1
            cursor -= timedelta(days=1)

    longest = 0
    run = 0
    previous: date | None = None
    for day in sorted(days):
        if previous is not None and day == previous + timedelta(days=1):
            run += 1
        else:
            run = 1
        longest = max(longest, run)
        previous = day
    return current, longest


def _longest_solve_streak(attempts: Iterable[Mapping[str, Any]]) -> int:
    longest = 0
    current = 0
    for attempt in sorted(attempts, key=lambda item: str(item.get("occurred_at", ""))):
        if attempt.get("solved"):
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return longest


def _best_session_accuracy(sessions: Iterable[Mapping[str, Any]]) -> float:
    best = 0.0
    for session in sessions:
        attempted = int(
            session.get(
                "puzzles_attempted",
                int(session.get("solved", 0)) + int(session.get("failed", 0)),
            )
        )
        if attempted > 0:
            accuracy = _accuracy(int(session.get("solved", 0)), attempted)
        else:
            accuracy = min(1.0, max(0.0, float(session.get("accuracy", 0.0))))
        best = max(best, accuracy)
    return best


def build_stats(
    puzzles_by_id: Mapping[str, Mapping[str, Any]],
    attempts: Iterable[Mapping[str, Any]],
    sessions: Iterable[Mapping[str, Any]],
    today: Any,
) -> dict[str, Any]:
    """Build the StatsSnapshot for the given fixed set of records."""
    puzzle_map = dict(puzzles_by_id)
    attempt_list = list(attempts)
    solved_count = sum(1 for attempt in attempt_list if attempt.get("solved"))
    total_attempts = len(attempt_list)

    theme_buckets: dict[str, dict[str, int | float]] = defaultdict(_empty_bucket)
    for puzzle in puzzle_map.values():
        for theme in puzzle.get("themes") or []:
            theme_buckets.setdefault(theme, _empty_bucket())

    band_buckets: dict[str, dict[str, int | float]] = {
        band: _empty_bucket() for band in RATING_BANDS
    }
    for attempt in attempt_list:
        puzzle = puzzle_map.get(attempt.get("puzzle_id"))
        if puzzle is None:
            continue
        solved = int(bool(attempt.get("solved")))
        for theme in puzzle.get("themes") or []:
            bucket = theme_buckets.setdefault(theme, _empty_bucket())
            bucket["attempts"] = int(bucket["attempts"]) + 1
            bucket["solved"] = int(bucket["solved"]) + solved
        band = _rating_band(puzzle.get("rating", 0))
        bucket = band_buckets[band]
        bucket["attempts"] = int(bucket["attempts"]) + 1
        bucket["solved"] = int(bucket["solved"]) + solved

    current_daily_streak, longest_daily_streak = _daily_streaks(attempt_list, today)
    solve_durations = [
        int(attempt.get("duration_ms", 0))
        for attempt in attempt_list
        if attempt.get("solved")
    ]
    fastest_solve_ms = min(solve_durations) if solve_durations else None

    stats: dict[str, Any] = {
        "total_puzzles": len(puzzle_map),
        "total_attempts": total_attempts,
        "total_solved": solved_count,
        "overall_accuracy": _accuracy(solved_count, total_attempts),
        "current_daily_streak": current_daily_streak,
        "longest_daily_streak": longest_daily_streak,
        "longest_solve_streak": _longest_solve_streak(attempt_list),
        "best_session_accuracy": _best_session_accuracy(sessions),
        "fastest_solve_ms": fastest_solve_ms,
        "by_theme": {
            theme: _finalize_bucket(bucket)
            for theme, bucket in sorted(theme_buckets.items())
        },
        "by_rating_band": {
            band: _finalize_bucket(band_buckets[band]) for band in RATING_BANDS
        },
    }
    logger.debug(
        "built stats attempts=%s solved=%s today=%s",
        total_attempts,
        solved_count,
        today,
    )
    return stats


def per_puzzle_history(
    attempts: Iterable[Mapping[str, Any]],
    puzzles_by_id: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Group attempts by puzzle with an accuracy summary per puzzle."""
    puzzle_map = dict(puzzles_by_id)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for attempt in sorted(attempts, key=lambda item: str(item.get("occurred_at", ""))):
        grouped[attempt.get("puzzle_id")].append(copy.deepcopy(dict(attempt)))

    history: dict[str, dict[str, Any]] = {}
    for puzzle_id in list(puzzle_map) + [
        pid for pid in grouped if pid not in puzzle_map
    ]:
        records = grouped.get(puzzle_id, [])
        solved = sum(1 for record in records if record.get("solved"))
        history[puzzle_id] = {
            "puzzle_id": puzzle_id,
            "attempts": len(records),
            "solved": solved,
            "accuracy": _accuracy(solved, len(records)),
            "history": records,
        }
    return history
