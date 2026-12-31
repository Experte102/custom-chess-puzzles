from __future__ import annotations

import pytest

from chess_puzzles.core import mastery, rounds

NOW = "2026-12-31T10:00:00Z"


def play(state, results, ms=10_000):
    for solved in results:
        puzzle_id = state["queue"][state["index"]]
        state = rounds.submit_attempt(state, puzzle_id, solved, ["e2e4"], ms, NOW)
    return state


def test_each_puzzle_comes_once_in_a_fixed_order_even_after_a_miss():
    state = rounds.create_round(1, ["c", "a", "b"], [], NOW)
    assert state["queue"] == ["c", "a", "b"]
    state = play(state, [False, True])
    assert not mastery.is_complete(state)
    assert state["finished_at"] is None
    state = play(state, [False])
    assert mastery.is_complete(state)
    assert state["finished_at"] == NOW
    assert [a["puzzle_id"] for a in state["attempts"]] == ["c", "a", "b"]


def test_mastery_sessions_still_repeat_a_missed_puzzle():
    state = mastery.create_session(1, 1, ["a", "b"], 0, NOW)
    first = state["queue"][0]
    state = play(state, [False])
    assert state["queue"][-1] == first
    assert len(state["queue"]) == 3


def test_target_is_half_the_previous_round_but_never_unreasonable():
    assert rounds.next_target_ms(600_000, 10) == 300_000
    assert rounds.next_target_ms(40_000, 10) == 10 * rounds.MIN_PUZZLE_MS


def session(attempted, ms, solved=None):
    solved = attempted if solved is None else solved
    return {
        "puzzles_attempted": attempted,
        "duration_ms": ms,
        "solved": solved,
        "accuracy": solved / attempted if attempted else 0.0,
    }


def test_history_leaves_out_rounds_that_were_not_finished():
    history = rounds.round_history(
        [session(0, 0), session(10, 400_000, 7), session(4, 9_000), session(10, 150_000)], 10
    )
    assert [(r["round"], r["duration_ms"], r["target_ms"]) for r in history] == [
        (1, 400_000, None),
        (2, 150_000, 200_000),
    ]
    assert history[0]["accuracy"] == pytest.approx(0.7)


def test_progress_compares_the_time_used_with_the_target():
    first = rounds.create_round(1, ["a", "b"], [], NOW)
    assert rounds.round_progress(play(first, [True]))["ahead_ms"] is None

    history = rounds.round_history([session(2, 60_000)], 2)
    second = rounds.create_round(1, ["a", "b"], history, NOW)
    assert (second["round"], second["target_ms"]) == (2, 30_000)
    assert rounds.round_progress(second)["ahead_ms"] is None
    assert rounds.round_progress(play(second, [True], 10_000))["ahead_ms"] == 5_000
    assert rounds.round_progress(play(second, [True], 20_000))["ahead_ms"] == -5_000
