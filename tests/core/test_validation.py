from __future__ import annotations

import copy

from _fixtures import core_puzzle

from chess_puzzles.core.validation import (
    REASON_EXTRA_MOVES,
    REASON_ILLEGAL_MOVE,
    REASON_INCOMPLETE,
    REASON_SOLVED,
    REASON_WRONG_MOVE,
    evaluate_attempt,
    player_start_fen,
    solution_player_moves,
)


def test_player_start_position_applies_opponent_lead_in() -> None:
    puzzle = core_puzzle("opening_line")

    assert player_start_fen(puzzle) == (
        "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    )
    assert solution_player_moves(puzzle) == ["e7e5", "b8c6"]


def test_normal_multi_move_solution_is_accepted() -> None:
    puzzle = core_puzzle("opening_line")

    result = evaluate_attempt(puzzle, ["e7e5", "b8c6"])

    assert result == {"solved": True, "reason": REASON_SOLVED}


def test_wrong_player_move_fails_immediately() -> None:
    puzzle = core_puzzle("opening_line")

    first_move = evaluate_attempt(puzzle, ["e7e6", "b8c6"])
    second_move = evaluate_attempt(puzzle, ["e7e5", "g8f6"])

    assert first_move == {"solved": False, "reason": REASON_WRONG_MOVE}
    assert second_move == {"solved": False, "reason": REASON_WRONG_MOVE}


def test_mate_in_one_accepts_any_delivered_checkmate() -> None:
    puzzle = core_puzzle("mate_in_one")
    assert solution_player_moves(puzzle) == ["a8a1"]

    canonical = evaluate_attempt(puzzle, ["a8a1"])
    alternative = evaluate_attempt(puzzle, ["b8b1"])

    assert canonical == {"solved": True, "reason": REASON_SOLVED}
    assert alternative == {"solved": True, "reason": REASON_SOLVED}


def test_mate_in_one_rejects_legal_non_mating_move() -> None:
    puzzle = core_puzzle("mate_in_one")

    result = evaluate_attempt(puzzle, ["a8a2"])

    assert result == {"solved": False, "reason": REASON_WRONG_MOVE}


def test_illegal_and_malformed_moves_fail() -> None:
    puzzle = core_puzzle("opening_line")

    occupied_square = evaluate_attempt(puzzle, ["e2e4", "b8c6"])
    malformed = evaluate_attempt(puzzle, ["e7e9"])

    assert occupied_square == {"solved": False, "reason": REASON_ILLEGAL_MOVE}
    assert malformed == {"solved": False, "reason": REASON_ILLEGAL_MOVE}


def test_incomplete_and_extra_lines_fail() -> None:
    puzzle = core_puzzle("opening_line")

    incomplete = evaluate_attempt(puzzle, ["e7e5"])
    extra = evaluate_attempt(puzzle, ["e7e5", "b8c6", "f8e7"])

    assert incomplete == {"solved": False, "reason": REASON_INCOMPLETE}
    assert extra == {"solved": False, "reason": REASON_EXTRA_MOVES}


def test_validation_does_not_mutate_inputs() -> None:
    puzzle = core_puzzle("opening_line")
    moves = ["e7e5", "b8c6"]
    puzzle_before = copy.deepcopy(puzzle)
    moves_before = list(moves)

    evaluate_attempt(puzzle, moves)

    assert puzzle == puzzle_before
    assert moves == moves_before
