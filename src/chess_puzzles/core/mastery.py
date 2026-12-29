"""Pure Woodpecker-style mastery scheduling.

State is a plain, JSON-serializable dict with keys ``set_id``,
``mastery_target``, ``seed``, ``queue``, ``index``, ``progress``, ``attempts``,
``started_at``, and ``finished_at``. ``queue[index]`` is the puzzle being
attempted. All functions return new objects and never mutate their inputs.

A persisted state may carry a ``session_id``; ``session_summary`` uses ``0``
when it is absent, because IDs are assigned by the data layer.
"""

from __future__ import annotations

import copy
import logging
import random
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

logger = logging.getLogger(__name__)


def _default_progress(puzzle_id: str, set_id: int | None) -> dict[str, Any]:
    return {
        "puzzle_id": puzzle_id,
        "set_id": set_id,
        "correct_streak": 0,
        "graduated": False,
        "attempts": 0,
        "last_attempt_at": None,
    }


def create_session(
    set_id: int,
    mastery_target: int,
    puzzle_ids: Sequence[str],
    seed: int,
    started_at: str,
    progress: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Create a session with not-yet-graduated puzzles in seeded order."""
    prior_progress = copy.deepcopy(progress) if progress is not None else {}
    unique_ids = list(dict.fromkeys(puzzle_ids))

    progress_state: dict[str, dict[str, Any]] = {}
    for puzzle_id in unique_ids:
        saved = prior_progress.get(puzzle_id)
        entry = (
            dict(saved)
            if saved is not None
            else _default_progress(puzzle_id, set_id)
        )
        entry.setdefault("puzzle_id", puzzle_id)
        entry.setdefault("set_id", set_id)
        entry.setdefault("correct_streak", 0)
        entry.setdefault("graduated", False)
        entry.setdefault("attempts", 0)
        entry.setdefault("last_attempt_at", None)
        progress_state[puzzle_id] = entry

    ordered_ids = list(unique_ids)
    random.Random(seed).shuffle(ordered_ids)
    queue = [pid for pid in ordered_ids if not progress_state[pid]["graduated"]]

    state: dict[str, Any] = {
        "set_id": set_id,
        "mastery_target": mastery_target,
        "seed": seed,
        "queue": queue,
        "index": 0,
        "progress": progress_state,
        "attempts": [],
        "started_at": started_at,
        "finished_at": None,
    }
    logger.debug(
        "created session set_id=%s seed=%s target=%s queue=%s",
        set_id,
        seed,
        mastery_target,
        queue,
    )
    return state


def is_complete(state: Mapping[str, Any]) -> bool:
    """Return True once every queued puzzle has been attempted."""
    return int(state.get("index", 0)) >= len(state.get("queue", []))


def submit_attempt(
    state: Mapping[str, Any],
    puzzle_id: str,
    solved: bool,
    moves_played: Sequence[str],
    duration_ms: int,
    occurred_at: str,
) -> dict[str, Any]:
    """Apply one attempt and return a new state.

    A correct attempt raises the streak and graduates at the target. Any non-
    graduating attempt requeues the puzzle once at the end of the queue.
    """
    next_state = copy.deepcopy(dict(state))
    set_id = next_state.get("set_id")
    target = int(next_state.get("mastery_target", 1))

    progress_map = next_state.setdefault("progress", {})
    entry = progress_map.get(puzzle_id)
    if entry is None:
        entry = _default_progress(puzzle_id, set_id)
        progress_map[puzzle_id] = entry

    entry["attempts"] = int(entry.get("attempts", 0)) + 1
    entry["last_attempt_at"] = occurred_at
    if solved:
        entry["correct_streak"] = int(entry.get("correct_streak", 0)) + 1
        entry["graduated"] = entry["correct_streak"] >= target
    else:
        entry["correct_streak"] = 0
        entry["graduated"] = False

    attempt = {
        "attempt_id": None,
        "set_id": set_id,
        "session_id": next_state.get("session_id", 0),
        "puzzle_id": puzzle_id,
        "solved": bool(solved),
        "moves_played": list(moves_played),
        "duration_ms": duration_ms,
        "occurred_at": occurred_at,
    }
    next_state.setdefault("attempts", []).append(attempt)

    queue = list(next_state.get("queue", []))
    next_index = int(next_state.get("index", 0)) + 1
    remaining = [pid for pid in queue[next_index:] if pid != puzzle_id]
    next_state["queue"] = queue[:next_index] + remaining
    next_state["index"] = next_index
    if not entry["graduated"]:
        next_state["queue"].append(puzzle_id)

    if is_complete(next_state) and next_state.get("finished_at") is None:
        next_state["finished_at"] = occurred_at

    logger.debug(
        "submitted attempt puzzle_id=%s solved=%s streak=%s index=%s queue=%s",
        puzzle_id,
        solved,
        entry["correct_streak"],
        next_index,
        next_state["queue"],
    )
    return next_state


def overall_progress(
    progress: Iterable[Mapping[str, Any]], target: int, total: int
) -> dict[str, int]:
    """Measure a collection as solves in a row, which every correct solve raises.

    ``needed`` stays fixed during a run. A mistake takes back only that
    puzzle's own solves.
    """
    solves = mastered = 0
    for item in progress:
        if item.get("graduated"):
            mastered += 1
            solves += target
        else:
            solves += min(int(item.get("correct_streak", 0)), target)
    return {"solves": solves, "needed": total * target, "mastered": mastered, "total": total}


def session_summary(state: Mapping[str, Any]) -> dict[str, Any]:
    """Summarize the session in the SessionSummary contract shape."""
    attempts = list(state.get("attempts", []))
    solved = sum(1 for attempt in attempts if attempt.get("solved"))
    failed = len(attempts) - solved
    accuracy = solved / len(attempts) if attempts else 0.0
    duration_ms = sum(int(attempt.get("duration_ms", 0)) for attempt in attempts)

    finished_at = state.get("finished_at")
    if finished_at is None:
        finished_at = (
            attempts[-1].get("occurred_at", "")
            if attempts and is_complete(state)
            else ""
        )

    return {
        "session_id": int(state.get("session_id", 0)),
        "set_id": state.get("set_id"),
        "started_at": state.get("started_at"),
        "finished_at": finished_at,
        "puzzles_attempted": len(attempts),
        "solved": solved,
        "failed": failed,
        "accuracy": accuracy,
        "duration_ms": duration_ms,
    }
