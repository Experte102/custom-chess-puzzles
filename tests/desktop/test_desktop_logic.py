"""Helper-logic tests for desktop app (no real display)."""

from __future__ import annotations

import os
from pathlib import Path

import chess

# Ensure pygame can import in headless CI/dev environments without opening a window.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from chess_puzzles.data.repository import Database
from chess_puzzles.desktop.app import (
    DesktopApp,
    board_orientation_for_puzzle,
    build_set_spec,
    legal_moves_for_square,
    move_list_entries,
    parse_theme_text,
    position_after_correct_moves,
    reset_set_progress,
    square_from_mouse,
    square_to_rect,
)


def test_parse_theme_text_splits_commas_and_whitespace():
    assert parse_theme_text("fork, pin  skewer,,endgame fork") == [
        "fork",
        "pin",
        "skewer",
        "endgame",
    ]


def test_build_set_spec_validates_and_normalizes():
    spec = build_set_spec(
        {
            "name": "  My set  ",
            "count": "12",
            "rating_min": "1000",
            "rating_max": "1400",
            "themes": "mateIn1, fork",
            "seed": "99",
            "mastery_target": "2",
        }
    )
    assert spec["name"] == "My set"
    assert spec["count"] == 12
    assert spec["rating_min"] == 1000
    assert spec["rating_max"] == 1400
    assert spec["themes_any"] == ["mateIn1", "fork"]
    assert spec["seed"] == 99
    assert spec["mastery_target"] == 2


def test_board_orientation_after_lead_in():
    # after lead-in it's Black to move, so player is black and board should show black at bottom.
    puzzle = {
        "fen": "6k1/5ppp/8/8/8/8/5PPP/5RK1 w - - 0 1",
        "moves_uci": ["f1e1", "g8f8"],
    }
    assert board_orientation_for_puzzle(puzzle) == chess.BLACK


def test_square_mouse_mapping_round_trip_white_orientation():
    rect = (10, 20, 640, 640)
    # a1 is bottom-left when white at bottom
    a1 = chess.square(0, 0)
    r = square_to_rect(a1, rect, chess.WHITE)
    assert square_from_mouse((r[0] + 5, r[1] + 5), rect, chess.WHITE) == a1
    # h8 top-right
    h8 = chess.square(7, 7)
    r2 = square_to_rect(h8, rect, chess.WHITE)
    assert square_from_mouse((r2[0] + 5, r2[1] + 5), rect, chess.WHITE) == h8


def test_legal_moves_for_selected_piece_only():
    board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/5RK1 b - - 0 1")
    king = chess.G8
    moves = legal_moves_for_square(board, king)
    assert moves
    assert all(m.from_square == king for m in moves)
    assert legal_moves_for_square(board, chess.E1) == []


def test_position_after_correct_moves_replays_auto_reply():
    puzzle = {
        "fen": "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
        "moves_uci": ["g8f6", "f3g5", "d7d5", "e4d5", "f6d5"],
    }
    board = position_after_correct_moves(puzzle, 1)
    # after first correct player move f3g5 and auto reply d7d5, it's White to move
    assert board.turn == chess.WHITE
    # move list includes lead-in and played moves
    entries = move_list_entries(puzzle, ["f3g5"], replies_after=1)
    assert [e["uci"] for e in entries] == ["g8f6", "f3g5", "d7d5"]


def test_reset_set_progress_keeps_past_results(tmp_path: Path):
    db = Database(tmp_path / "puzzles.db")
    try:
        db.initialize()
        spec = db.save_set(
            {
                "name": "s",
                "rating_min": None,
                "rating_max": None,
                "themes_any": [],
                "count": 1,
                "seed": 1,
                "mastery_target": 1,
            }
        )
        session = db.save_session(
            {
                "session_id": None,
                "set_id": spec["set_id"],
                "started_at": "2026-01-01T00:00:00Z",
                "finished_at": "2026-01-01T00:00:00Z",
                "puzzles_attempted": 1,
                "solved": 1,
                "failed": 0,
                "accuracy": 1.0,
                "duration_ms": 100,
            }
        )
        db.save_session_state(session["session_id"], {"k": "v"})
        db.save_progress(
            {
                "set_id": spec["set_id"],
                "puzzle_id": "00008",
                "correct_streak": 1,
                "graduated": True,
                "attempts": 1,
                "last_attempt_at": "2026-01-01T00:00:00Z",
            }
        )
        db.save_attempt(
            {
                "attempt_id": None,
                "set_id": spec["set_id"],
                "session_id": session["session_id"],
                "puzzle_id": "00008",
                "solved": True,
                "moves_played": ["e2e4"],
                "duration_ms": 100,
                "occurred_at": "2026-01-01T00:00:00Z",
            }
        )

        reset_set_progress(db, spec["set_id"])

        assert db.get_progress(spec["set_id"]) == []
        assert len(db.get_attempts(spec["set_id"])) == 1
        assert len(db.list_sessions(spec["set_id"])) == 1
        assert db.load_session_state(session["session_id"]) is None
        # set itself remains
        assert db.get_set(spec["set_id"]) is not None
    finally:
        db.close()


def test_desktop_app_constructs_without_display(tmp_path: Path):
    # no pygame display init; just object wiring
    app = DesktopApp(db_path=tmp_path / "p.db")
    try:
        app.init_db()
        assert app.screen_name == "home"
    finally:
        app.close()

