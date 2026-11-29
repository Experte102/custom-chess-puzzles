"""Validation of Lichess-style puzzle lines.

The stored line is ``[opponent_lead_in, player_move, opponent_reply, ...]`` and
always ends with a player move. Validation is pure: it copies the board state
and never writes to the puzzle or the submitted move list.

Failure reasons are stable strings: ``illegal_move``, ``wrong_move``,
``incomplete``, and ``extra_moves``. A successful attempt returns ``solved``.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import chess

logger = logging.getLogger(__name__)

REASON_SOLVED = "solved"
REASON_ILLEGAL_MOVE = "illegal_move"
REASON_WRONG_MOVE = "wrong_move"
REASON_INCOMPLETE = "incomplete"
REASON_EXTRA_MOVES = "extra_moves"


def player_start_fen(puzzle: Mapping[str, Any]) -> str:
    """Return the FEN the player sees, after the opponent's lead-in move."""
    board = chess.Board(puzzle["fen"])
    board.push_uci(puzzle["moves_uci"][0])
    return board.fen()


def solution_player_moves(puzzle: Mapping[str, Any]) -> list[str]:
    """Return the expected player moves from the stored line (indices 1, 3, ...)."""
    return list(puzzle["moves_uci"][1::2])


def _result(solved: bool, reason: str) -> dict[str, bool | str]:
    logger.debug("validated puzzle attempt: solved=%s reason=%s", solved, reason)
    return {"solved": solved, "reason": reason}


def _legal_move(board: chess.Board, uci: str) -> chess.Move | None:
    try:
        move = chess.Move.from_uci(uci)
    except (TypeError, ValueError):
        return None
    return move if move in board.legal_moves else None


def evaluate_attempt(
    puzzle: Mapping[str, Any], player_moves: list[str]
) -> dict[str, bool | str]:
    """Check a full player line against the puzzle solution.

    Opponent replies from the stored line are applied automatically after each
    correct player move. A mate-in-one accepts any legal checkmating move.
    """
    line = list(puzzle["moves_uci"])
    expected = solution_player_moves(puzzle)
    board = chess.Board(puzzle["fen"])
    board.push_uci(line[0])
    is_mate_in_one = len(expected) == 1
    solved_by_mate = False

    for turn, uci in enumerate(player_moves):
        if turn >= len(expected):
            return _result(False, REASON_EXTRA_MOVES)

        move = _legal_move(board, uci)
        if move is None:
            return _result(False, REASON_ILLEGAL_MOVE)

        board.push(move)
        if is_mate_in_one and board.is_checkmate():
            solved_by_mate = True
            continue
        if move.uci() != expected[turn]:
            return _result(False, REASON_WRONG_MOVE)

        opponent_index = 2 * turn + 2
        if opponent_index < len(line):
            board.push_uci(line[opponent_index])

    if solved_by_mate or len(player_moves) == len(expected):
        return _result(True, REASON_SOLVED)
    return _result(False, REASON_INCOMPLETE)
