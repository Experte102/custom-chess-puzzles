"""Timed Woodpecker rounds: the whole set once per round, each round faster.

A round reuses the session state of :mod:`chess_puzzles.core.mastery` with a
mastery target of 1 and the extra keys ``mode``, ``round``, and ``target_ms``.
Unlike mastery sessions, a missed puzzle is not repeated within the round, and
every round keeps the same order. All functions are pure.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from chess_puzzles.core import mastery

MODE_MASTERY = "mastery"
MODE_ROUNDS = "rounds"
MIN_PUZZLE_MS = 5_000  # targets never ask for less than this per puzzle


def is_rounds(record: Mapping[str, Any]) -> bool:
    """Tell whether a training set or session state uses timed rounds."""
    return record.get("mode") == MODE_ROUNDS


def next_target_ms(previous_ms: int, puzzle_count: int) -> int:
    """Half the previous round's solving time, within reason."""
    return max(previous_ms // 2, puzzle_count * MIN_PUZZLE_MS)


def round_history(sessions: Iterable[Mapping[str, Any]], puzzle_count: int) -> list[dict[str, Any]]:
    """Return the finished rounds of a set, oldest first.

    Rounds that were started over never reach ``puzzle_count`` and are left out.
    """
    history: list[dict[str, Any]] = []
    for session in sessions:
        if puzzle_count < 1 or int(session["puzzles_attempted"]) < puzzle_count:
            continue
        target = next_target_ms(history[-1]["duration_ms"], puzzle_count) if history else None
        history.append(
            {
                "round": len(history) + 1,
                "duration_ms": int(session["duration_ms"]),
                "target_ms": target,
                "solved": int(session["solved"]),
                "accuracy": float(session["accuracy"]),
            }
        )
    return history


def create_round(
    set_id: int,
    puzzle_ids: Sequence[str],
    history: Sequence[Mapping[str, Any]],
    started_at: str,
) -> dict[str, Any]:
    """Create the session state of the round after ``history``."""
    state = mastery.create_session(set_id, 1, puzzle_ids, 0, started_at)
    state["queue"] = list(dict.fromkeys(puzzle_ids))
    state["mode"] = MODE_ROUNDS
    state["round"] = len(history) + 1
    state["target_ms"] = (
        next_target_ms(int(history[-1]["duration_ms"]), len(state["queue"])) if history else None
    )
    return state


def submit_attempt(
    state: Mapping[str, Any],
    puzzle_id: str,
    solved: bool,
    moves_played: Sequence[str],
    duration_ms: int,
    occurred_at: str,
) -> dict[str, Any]:
    """Apply one attempt by the rules of the state's mode and return a new state."""
    next_state = mastery.submit_attempt(state, puzzle_id, solved, moves_played, duration_ms, occurred_at)
    if is_rounds(state):
        next_state["queue"] = list(state["queue"])  # a miss waits for the next round
        if mastery.is_complete(next_state):
            next_state["finished_at"] = occurred_at
    return next_state


def round_progress(state: Mapping[str, Any]) -> dict[str, Any]:
    """Measure a running round.

    ``ahead_ms`` compares the time used with the target's share for the puzzles
    done so far; it is negative when behind and None without a target or attempt.
    """
    attempts = list(state.get("attempts", []))
    done, total = len(attempts), len(state["queue"])
    elapsed = sum(int(attempt["duration_ms"]) for attempt in attempts)
    target = state.get("target_ms")
    return {
        "round": int(state.get("round", 1)),
        "done": done,
        "solved": sum(1 for attempt in attempts if attempt["solved"]),
        "total": total,
        "elapsed_ms": elapsed,
        "target_ms": target,
        "ahead_ms": target * done // total - elapsed if target and done else None,
    }
