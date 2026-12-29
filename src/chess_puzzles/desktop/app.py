"""Simple pygame desktop trainer using existing core/data layers."""

from __future__ import annotations

import logging
import random
import re
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import chess

from chess_puzzles.core import mastery, validation
from chess_puzzles.core import stats as stats_core
from chess_puzzles.data.repository import Database
from chess_puzzles.desktop.analysis import AnalysisState, AnalysisView
from chess_puzzles.desktop.engine import EngineAnalyzer
from chess_puzzles.desktop.feedback import feedback_url, open_url, puzzle_report_url
from chess_puzzles.desktop.sprites import SPRITES_DIR, PieceSprites, sprite_filename
from chess_puzzles.desktop.widgets import (
    Button,
    TextEditor,
    ThemeDropdown,
    build_theme_options,
    count_matching_puzzles,
    cursor_index_for_x,
    fit_text,
    format_duration_ms,
    theme_label,
)

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path.home() / ".chess_puzzles" / "puzzles.db"
ALL_PUZZLES_COUNT = 10**6
FORM_FIELDS = ("name", "count", "mastery_target", "rating_min", "rating_max", "seed")
KEY_REPEAT_MS = (380, 32)  # delay before repeating, then interval
TEXT_PAD = 12
CONFIRM_DIALOG = (380, 290, 520, 232)
CONFIRM_TEXT = {  # action: (title, body, button label)
    "delete": (
        "Delete collection?",
        "Its progress and history are deleted too, also from your stats. This cannot be undone.",
        "Delete",
    ),
    "restart": (
        "Start over?",
        "Its progress and history are cleared, also from your stats. This cannot be undone.",
        "Start over",
    ),
}
DROPDOWN_FIELD = (676, 158, 540, 42)
DROPDOWN_ROWS = 12
DROPDOWN_ROW_H = 34
COLORS = {
    "bg": (24, 27, 33),
    "panel": (34, 39, 47),
    "panel2": (45, 51, 61),
    "field": (20, 23, 28),
    "hover": (60, 69, 83),
    "border": (66, 75, 89),
    "text": (236, 240, 245),
    "muted": (160, 170, 184),
    "accent": (47, 111, 196),
    "accent_hover": (62, 130, 220),
    "selection": (42, 88, 148),
    "ok": (96, 200, 130),
    "err": (240, 120, 120),
    "warn": (240, 200, 90),
    "danger": (178, 58, 58),
    "danger_hover": (204, 74, 74),
    "light": (240, 217, 181),
    "dark": (181, 136, 99),
}


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def elapsed_ms(started_at: str | None, finished_at: str) -> int:
    if not started_at:
        return 0
    try:
        start = datetime.fromisoformat(started_at)
        end = datetime.fromisoformat(finished_at)
    except ValueError:
        return 0
    return max(0, int((end - start).total_seconds() * 1000))


def parse_theme_text(text: str) -> list[str]:
    tokens = [token for token in re.split(r"[\s,]+", text.strip()) if token]
    return list(dict.fromkeys(tokens))


def parse_optional_int(text: str, field: str) -> int | None:
    raw = text.strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc


def parse_required_int(text: str, field: str, *, minimum: int = 1) -> int:
    raw = text.strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc
    if value < minimum:
        raise ValueError(f"{field} must be at least {minimum}")
    return value


def build_set_spec(form: dict[str, str]) -> dict[str, Any]:
    count = parse_required_int(form.get("count", ""), "count", minimum=1)
    mastery_target = parse_required_int(
        form.get("mastery_target", ""), "mastery target", minimum=1
    )
    seed = parse_required_int(form.get("seed", "0"), "seed", minimum=0)
    rating_min = parse_optional_int(form.get("rating_min", ""), "rating min")
    rating_max = parse_optional_int(form.get("rating_max", ""), "rating max")
    if rating_min is not None and rating_max is not None and rating_min > rating_max:
        raise ValueError("rating min must not exceed rating max")
    return {
        "name": form.get("name", "").strip() or "Untitled set",
        "rating_min": rating_min,
        "rating_max": rating_max,
        "themes_any": parse_theme_text(form.get("themes", "")),
        "count": count,
        "seed": seed,
        "mastery_target": mastery_target,
    }


def player_color(fen: str) -> chess.Color:
    return chess.WHITE if chess.Board(fen).turn == chess.WHITE else chess.BLACK


def board_orientation_for_puzzle(puzzle: dict[str, Any]) -> chess.Color:
    # Player is side to move after the lead-in move.
    return player_color(validation.player_start_fen(puzzle))


def square_from_mouse(
    pos: tuple[int, int],
    board_rect: tuple[int, int, int, int],
    orientation: chess.Color,
) -> int | None:
    x, y = pos
    left, top, size, _ = board_rect
    if not (left <= x < left + size and top <= y < top + size):
        return None
    file_idx = int((x - left) * 8 // size)
    rank_idx_from_top = int((y - top) * 8 // size)
    if not (0 <= file_idx <= 7 and 0 <= rank_idx_from_top <= 7):
        return None
    if orientation == chess.WHITE:
        file_index = file_idx
        rank_index = 7 - rank_idx_from_top
    else:
        file_index = 7 - file_idx
        rank_index = rank_idx_from_top
    return chess.square(file_index, rank_index)


def square_to_rect(
    square: int,
    board_rect: tuple[int, int, int, int],
    orientation: chess.Color,
) -> tuple[int, int, int, int]:
    left, top, size, _ = board_rect
    sq = size // 8
    file_index = chess.square_file(square)
    rank_index = chess.square_rank(square)
    if orientation == chess.WHITE:
        col = file_index
        row = 7 - rank_index
    else:
        col = 7 - file_index
        row = rank_index
    return (left + col * sq, top + row * sq, sq, sq)


def legal_moves_for_square(board: chess.Board, square: int | None) -> list[chess.Move]:
    if square is None:
        return []
    piece = board.piece_at(square)
    if piece is None or piece.color != board.turn:
        return []
    return [move for move in board.legal_moves if move.from_square == square]


def move_to_san(board: chess.Board, move: chess.Move) -> str:
    try:
        return board.san(move)
    except (ValueError, chess.IllegalMoveError, chess.AmbiguousMoveError):
        return move.uci()


def position_after_correct_moves(puzzle: dict[str, Any], correct_moves: int) -> chess.Board:
    line = list(puzzle["moves_uci"])
    board = chess.Board(puzzle["fen"])
    board.push_uci(line[0])
    for turn in range(correct_moves):
        board.push_uci(line[2 * turn + 1])
        reply = 2 * turn + 2
        if reply < len(line):
            board.push_uci(line[reply])
    return board


def solution_san(puzzle: dict[str, Any]) -> list[str]:
    board = chess.Board(puzzle["fen"])
    result = []
    for uci in puzzle["moves_uci"]:
        move = chess.Move.from_uci(uci)
        result.append(board.san(move))
        board.push(move)
    return result


def move_list_entries(
    puzzle: dict[str, Any],
    player_moves: list[str],
    *,
    replies_after: int | None = None,
) -> list[dict[str, str]]:
    board = chess.Board(puzzle["fen"])
    line = list(puzzle["moves_uci"])
    entries: list[dict[str, str]] = []

    def add(uci: str, actor: str) -> bool:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            return False
        if move not in board.legal_moves:
            return False
        san = board.san(move)
        board.push(move)
        entries.append({"san": san, "uci": move.uci(), "actor": actor})
        return True

    if line:
        add(line[0], "opponent")
    reply_limit = len(player_moves) if replies_after is None else replies_after
    for turn, uci in enumerate(player_moves):
        if not add(uci, "player"):
            continue
        reply_index = 2 * turn + 2
        if turn < reply_limit and reply_index < len(line):
            add(line[reply_index], "opponent")
    return entries


def status_for_state(state: dict[str, Any], target: int) -> dict[str, int | bool]:
    queue = list(state.get("queue") or [])
    index = int(state.get("index", 0))
    progress = state.get("progress", {})
    graduated = sum(1 for item in progress.values() if item.get("graduated"))
    return {
        "queue_total": len(queue),
        "position": min(index + 1, len(queue)) if queue else 0,
        "graduated": graduated,
        "attempts": len(state.get("attempts") or []),
        "complete": mastery.is_complete(state),
        "target": target,
    }


def reset_set_progress(db: Database, set_id: int) -> None:
    """Clear progress/session state for a set so it can be run again."""
    connection = db._require_connection()
    with connection:
        session_ids = [
            row["session_id"]
            for row in connection.execute(
                "SELECT session_id FROM sessions WHERE set_id = ?", (set_id,)
            ).fetchall()
        ]
        if session_ids:
            placeholders = ",".join("?" for _ in session_ids)
            connection.execute(
                f"DELETE FROM session_state WHERE session_id IN ({placeholders})",
                session_ids,
            )
        connection.execute("DELETE FROM attempts WHERE set_id = ?", (set_id,))
        connection.execute("DELETE FROM sessions WHERE set_id = ?", (set_id,))
        connection.execute("DELETE FROM progress WHERE set_id = ?", (set_id,))
    logger.info("Reset progress for set %s", set_id)

@dataclass
class SolveState:
    set_id: int
    session_id: int
    state: dict[str, Any]
    puzzle: dict[str, Any] | None = None
    feedback_kind: str = "info"
    feedback_title: str = ""
    feedback_detail: str = ""
    show_solution: bool = False
    solution_reveal_from: int = 0
    move_entries: list[dict[str, str]] = field(default_factory=list)
    selected_square: int | None = None
    drag_from: int | None = None
    drag_pos: tuple[int, int] | None = None
    pending_promotion: tuple[int, int] | None = None  # (from, to)
    awaiting_next: bool = False


class DesktopApp(AnalysisView):
    """Stateful pygame UI over the existing puzzle core/data layers."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        self.db = Database(self.db_path)
        self.screen_name = "home"
        self.running = False
        self.width = 1280
        self.height = 820
        self.screen = None
        self.clock = None
        self.font = None
        self.font_small = None
        self.font_big = None
        self.font_mid = None
        self.font_tiny = None
        self.sprites = PieceSprites()
        self.message = ""
        self.message_kind = "info"
        self.sets: list[dict[str, Any]] = []
        self.selected_set_id: int | None = None
        self.new_form = self._default_form()
        self.form_focus: str | None = "name"
        self.editors = {
            name: TextEditor(numeric=name != "name", max_length=80 if name == "name" else 9)
            for name in FORM_FIELDS
        }
        self.editors["theme_search"] = TextEditor(max_length=40)
        self.theme_dropdown = ThemeDropdown()
        self._puzzle_index: list[tuple[int, frozenset[str]]] = []
        self._match_cache: tuple[Any, int] | None = None
        self._text_rects: dict[str, tuple[int, int, int, int]] = {}
        self._text_drag: str | None = None
        self._dropdown_drag = False
        self._caret_reset = 0
        self._active_buttons: list[Button] = []
        self.pending_confirm: tuple[str, dict[str, Any]] | None = None  # (action, set)
        self.solve: SolveState | None = None
        self.analysis: AnalysisState | None = None
        self.engine: EngineAnalyzer | None = None
        self._eval_share = 0.5
        self.summary: dict[str, Any] | None = None
        self.stats_snapshot: dict[str, Any] | None = None
        self.stats_sessions: list[dict[str, Any]] = []
        self.history_puzzle: dict[str, Any] | None = None
        self.history_record: dict[str, Any] | None = None
        self.history_ids: list[str] = []
        self.scroll_y = 0

    def _default_form(self) -> dict[str, str]:
        return {
            "name": "Woodpecker set",
            "count": "10",
            "rating_min": "",
            "rating_max": "",
            "themes": "",
            "seed": str(random.randint(0, 999999)),
            "mastery_target": "3",
        }

    def init_db(self) -> None:
        self.db.initialize(self._draw_loading if self.screen else None)
        self.refresh_sets()

    def close(self) -> None:
        if self.engine:
            self.engine.close()
            self.engine = None
        self.db.close()

    def refresh_sets(self) -> None:
        entries = []
        for spec in self.db.list_sets():
            progress = self.db.get_progress(spec["set_id"])
            entries.append(
                {
                    "spec": spec,
                    "progressed": len(progress),
                    "graduated": sum(1 for item in progress if item.get("graduated")),
                    "sessions": len(self.db.list_sessions(spec["set_id"])),
                }
            )
        self.sets = entries
        if self.selected_set_id is None and entries:
            self.selected_set_id = entries[0]["spec"]["set_id"]

    def set_message(self, text: str, kind: str = "info") -> None:
        self.message = text
        self.message_kind = kind
        logger.info("[%s] %s", kind, text)

    # ---------------------- session/solve logic ----------------------
    def _all_puzzles(self) -> dict[str, dict[str, Any]]:
        records = self.db.find_puzzles({"count": ALL_PUZZLES_COUNT, "seed": 0})
        return {record["puzzle_id"]: record for record in records}

    def _active_puzzle(self, state: dict[str, Any]) -> dict[str, Any] | None:
        if mastery.is_complete(state):
            return None
        puzzle_id = state["queue"][int(state.get("index", 0))]
        return self.db.get_puzzle(puzzle_id)

    def _prepare_state(self, state: dict[str, Any]) -> dict[str, Any] | None:
        puzzle = self._active_puzzle(state)
        state.setdefault("player_moves", [])
        state.setdefault("attempt_started_at", state.get("started_at"))
        state.setdefault("last_move_at", None)
        if puzzle is None:
            state["board_fen"] = None
            state["last_move_uci"] = None
        elif not state.get("board_fen"):
            state["board_fen"] = validation.player_start_fen(puzzle)
            state["last_move_uci"] = puzzle["moves_uci"][0]
        else:
            state.setdefault("last_move_uci", puzzle["moves_uci"][0])
        return puzzle

    def _load_or_create_session(self, set_id: int) -> SolveState:
        training_set = self.db.get_set(set_id)
        if training_set is None:
            raise ValueError("Collection not found")
        state: dict[str, Any] | None = None
        for session in reversed(self.db.list_sessions(set_id)):
            candidate = self.db.load_session_state(session["session_id"])
            if candidate is not None and not mastery.is_complete(candidate):
                state = candidate
                break
        if state is None:
            now = utc_now()
            puzzles = self.db.find_puzzles(training_set)
            if not puzzles:
                raise ValueError("No puzzles match this collection's filters.")
            prior = {item["puzzle_id"]: item for item in self.db.get_progress(set_id)}
            state = mastery.create_session(
                set_id=set_id,
                mastery_target=training_set["mastery_target"],
                puzzle_ids=[puzzle["puzzle_id"] for puzzle in puzzles],
                seed=training_set["seed"],
                started_at=now,
                progress=prior,
            )
            state["player_moves"] = []
            state["attempt_started_at"] = now
            summary = mastery.session_summary(state)
            summary["session_id"] = None
            saved = self.db.save_session(summary)
            state["session_id"] = saved["session_id"]
            self.db.save_session_state(saved["session_id"], state)
        puzzle = self._prepare_state(state)
        solve = SolveState(
            set_id=set_id,
            session_id=int(state["session_id"]),
            state=state,
            puzzle=puzzle,
            move_entries=move_list_entries(puzzle, state.get("player_moves") or []) if puzzle else [],
        )
        if mastery.is_complete(state):
            solve.feedback_kind = "info"
            solve.feedback_title = "Session complete"
            solve.feedback_detail = "All queued puzzles were attempted."
            solve.awaiting_next = False
        return solve

    def open_set(self, set_id: int) -> None:
        try:
            self.solve = self._load_or_create_session(set_id)
            self.selected_set_id = set_id
            self.screen_name = "solve"
            self.set_message("")
        except (ValueError, RuntimeError, OSError) as exc:
            self.set_message(str(exc), "error")

    def restart_set(self, set_id: int) -> None:
        try:
            reset_set_progress(self.db, set_id)
            self.refresh_sets()
            self.solve = self._load_or_create_session(set_id)
            self.selected_set_id = set_id
            self.screen_name = "solve"
            self.set_message("Collection progress reset. New run started.", "info")
        except (ValueError, RuntimeError, OSError) as exc:
            self.set_message(str(exc), "error")

    def continue_or_summary(self) -> None:
        if self.solve is None:
            self.screen_name = "home"
            return
        if mastery.is_complete(self.solve.state):
            self.show_summary()
        else:
            self.screen_name = "solve"

    def show_summary(self) -> None:
        if self.solve is None:
            return
        summary = mastery.session_summary(self.solve.state)
        saved = self.db.get_session(self.solve.session_id)
        self.summary = {
            "summary": summary,
            "session": saved,
            "training_set": self.db.get_set(self.solve.set_id),
            "graduated": [
                item for item in self.solve.state.get("progress", {}).values() if item.get("graduated")
            ],
        }
        self.screen_name = "summary"

    def create_collection(self) -> None:
        try:
            spec = build_set_spec(self.new_form)
            puzzles = self.db.find_puzzles(spec)
            if not puzzles:
                raise ValueError("No puzzles match these filters.")
            saved = self.db.save_set(spec)
            self.refresh_sets()
            self.selected_set_id = saved["set_id"]
            self.set_message(f"Created collection '{saved['name']}'.", "success")
            self.open_set(saved["set_id"])
        except (ValueError, RuntimeError, OSError) as exc:
            self.set_message(str(exc), "error")

    def show_stats(self) -> None:
        puzzle_map = self._all_puzzles()
        sessions = self.db.list_sessions()
        self.stats_snapshot = stats_core.build_stats(puzzle_map, self.db.get_attempts(), sessions, utc_now())
        self.stats_sessions = list(reversed(sessions))[:10]
        # Practised puzzles only, most recent first.
        self.history_ids = list(
            dict.fromkeys(a["puzzle_id"] for a in reversed(self.db.get_attempts()))
        )
        if self.history_ids:
            self.load_history(self.history_ids[0])
        else:
            self.history_puzzle = None
            self.history_record = None
        self.screen_name = "stats"
        self.scroll_y = 0

    def load_history(self, puzzle_id: str) -> None:
        puzzle = self.db.get_puzzle(puzzle_id)
        if puzzle is None:
            self.history_puzzle = None
            self.history_record = None
            return
        attempts = [a for a in self.db.get_attempts() if a["puzzle_id"] == puzzle_id]
        history = stats_core.per_puzzle_history(attempts, {puzzle_id: puzzle})[puzzle_id]
        self.history_puzzle = puzzle
        self.history_record = history

    # ---------------------- move handling ----------------------
    def _session_complete(self) -> bool:
        return self.solve is not None and mastery.is_complete(self.solve.state)

    def _board_ui(self) -> SolveState | AnalysisState | None:
        """Return the state that board input applies to, or None if it is locked."""
        if self.screen_name == "analysis":
            return self.analysis
        if self.screen_name == "solve" and self.solve and self.solve.puzzle and not self.solve.awaiting_next:
            return self.solve
        return None

    def _orientation(self) -> chess.Color:
        if self.screen_name == "analysis":
            return self.analysis.orientation
        return board_orientation_for_puzzle(self.solve.puzzle)

    def _commit_move(self, move: chess.Move) -> None:
        if self.screen_name == "analysis":
            self._analysis_play(move)
        else:
            self.play_move(move)

    def current_board(self) -> chess.Board | None:
        if self.screen_name == "analysis":
            return self.analysis.board()
        if self.solve is None or not self.solve.state.get("board_fen"):
            return None
        return chess.Board(self.solve.state["board_fen"])

    def try_select_or_move(self, square: int) -> None:
        if self.solve is None or self.solve.awaiting_next or self.solve.pending_promotion:
            return
        board = self.current_board()
        puzzle = self.solve.puzzle
        if board is None or puzzle is None:
            return
        selected = self.solve.selected_square
        if selected is None:
            piece = board.piece_at(square)
            if piece and piece.color == board.turn:
                self.solve.selected_square = square
            return
        if square == selected:
            self.solve.selected_square = None
            return
        # if clicked own piece, switch selection
        piece = board.piece_at(square)
        if piece and piece.color == board.turn:
            self.solve.selected_square = square
            return
        # attempt move
        candidates = [m for m in legal_moves_for_square(board, selected) if m.to_square == square]
        if not candidates:
            self.solve.selected_square = None
            self.solve.feedback_kind = "error"
            self.solve.feedback_title = "Illegal move"
            self.solve.feedback_detail = "Choose a highlighted legal destination."
            return
        promotions = [m for m in candidates if m.promotion is not None]
        if promotions:
            self.solve.pending_promotion = (selected, square)
            return
        self.play_move(candidates[0])

    def play_move(self, move: chess.Move) -> None:
        if self.solve is None or self.solve.puzzle is None or self.solve.awaiting_next:
            return
        state = self.solve.state
        puzzle = self.solve.puzzle
        board = chess.Board(state["board_fen"])
        if move not in board.legal_moves:
            self.solve.feedback_kind = "error"
            self.solve.feedback_title = "Illegal move"
            self.solve.feedback_detail = "That move is not legal."
            return
        now = utc_now()
        state["last_move_at"] = now
        player_moves = list(state.get("player_moves") or [])
        player_moves.append(move.uci())
        result = validation.evaluate_attempt(puzzle, player_moves)
        if result["reason"] == validation.REASON_INCOMPLETE:
            state["player_moves"] = player_moves
            state["board_fen"] = position_after_correct_moves(puzzle, len(player_moves)).fen()
            line = list(puzzle["moves_uci"])
            reply_index = 2 * len(player_moves)
            state["last_move_uci"] = line[reply_index] if reply_index < len(line) else move.uci()
            self.db.save_session_state(self.solve.session_id, state)
            self.solve.puzzle = self._prepare_state(state)
            self.solve.move_entries = move_list_entries(puzzle, player_moves)
            self.solve.selected_square = None
            self.solve.drag_from = None
            self.solve.pending_promotion = None
            self.solve.feedback_kind = "info"
            self.solve.feedback_title = "Correct so far"
            self.solve.feedback_detail = "Opponent replied automatically. Keep going."
            self.solve.show_solution = False
            return

        solved = bool(result["solved"])
        duration_ms = elapsed_ms(state.get("attempt_started_at") or state.get("started_at"), now)
        next_state = mastery.submit_attempt(
            state, puzzle["puzzle_id"], solved, player_moves, duration_ms, now
        )
        next_state["player_moves"] = []
        next_state["attempt_started_at"] = now
        next_state["board_fen"] = None
        for item in next_state.get("progress", {}).values():
            self.db.save_progress(item)
        self.db.save_attempt(next_state["attempts"][-1])
        self.db.save_session(mastery.session_summary({**next_state, "session_id": self.solve.session_id}))
        self.db.save_session_state(self.solve.session_id, next_state)

        # Keep showing the attempted puzzle until the user advances.
        board.push(move)
        attempted_fen = board.fen()
        last_uci = move.uci()
        self.solve.state = next_state
        self.solve.state["board_fen"] = attempted_fen
        self.solve.state["last_move_uci"] = last_uci
        self.solve.puzzle = puzzle
        self.solve.selected_square = None
        self.solve.drag_from = None
        self.solve.pending_promotion = None
        self.solve.awaiting_next = True
        self.solve.show_solution = not solved
        reveal_from = max(0, len(player_moves) - 1) if not solved else 0
        self.solve.solution_reveal_from = reveal_from
        # The opponent never answers a failed move.
        replies = len(player_moves) - (0 if solved else 1)
        self.solve.move_entries = move_list_entries(puzzle, player_moves, replies_after=replies)
        if solved:
            self.solve.feedback_kind = "success"
            self.solve.feedback_title = "Solved"
            self.solve.feedback_detail = "Correct. Press Enter or Next puzzle to go on."
        else:
            self.solve.feedback_kind = "error"
            self.solve.feedback_title = "Not quite"
            reason = str(result["reason"]).replace("_", " ")
            self.solve.feedback_detail = f"{reason.capitalize()}. The solution is shown below."
        if mastery.is_complete(next_state):
            self.solve.feedback_detail += " Session complete."
        self.refresh_sets()

    def advance_after_attempt(self) -> None:
        if self.solve is None:
            return
        if mastery.is_complete(self.solve.state):
            self.show_summary()
            self.refresh_sets()
            return
        # The attempted position was kept only for review; reset to the next puzzle's start.
        self.solve.state["board_fen"] = None
        puzzle = self._prepare_state(self.solve.state)
        self.solve.puzzle = puzzle
        self.solve.move_entries = move_list_entries(puzzle, []) if puzzle else []
        self.solve.awaiting_next = False
        self.solve.show_solution = False
        self.solve.selected_square = None
        self.solve.pending_promotion = None
        self.solve.feedback_kind = "info"
        self.solve.feedback_title = "Your move"
        self.solve.feedback_detail = "Solve the position."
        self.db.save_session_state(self.solve.session_id, self.solve.state)

    # ---------------------- pygame UI ----------------------
    def _init_pygame(self) -> None:
        import os

        os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
        import pygame

        pygame.init()
        pygame.display.set_caption("Chess Puzzles - Woodpecker Trainer")
        pygame.display.set_icon(pygame.image.load(str(SPRITES_DIR / sprite_filename(chess.KNIGHT, chess.WHITE))))
        self.screen = pygame.display.set_mode((self.width, self.height))
        self.clock = pygame.time.Clock()
        self.font = ui_font(22)
        self.font_small = ui_font(18)
        self.font_tiny = ui_font(15)
        self.font_mid = ui_font(28, bold=True)
        self.font_big = ui_font(34, bold=True)
        # Without this SDL reports a held key only once.
        pygame.key.set_repeat(*KEY_REPEAT_MS)

    def run(self) -> int:
        try:
            # The window comes first so the initial puzzle import is visible.
            self._init_pygame()
            self.init_db()
        except Exception:
            logger.exception("Failed to start the desktop app")
            self.close()
            raise
        import pygame

        self.running = True
        while self.running:
            self.clock.tick(60)
            for event in pygame.event.get():
                self._handle_event(event)
            self._draw()
            pygame.display.flip()
        pygame.quit()
        self.close()
        return 0

    def _draw_loading(self, loaded: int) -> None:
        import pygame

        pygame.event.pump()  # keeps the window responsive; events stay queued
        self.screen.fill(self._color("bg"))
        center = (self.width // 2, self.height // 2)
        self._draw_text("Preparing puzzles…", center, font=self.font_mid, center=True)
        self._draw_text(
            f"{loaded:,} ready. This only happens after an install or update.",
            (center[0], center[1] + 40),
            font=self.font_small,
            color=self._color("muted"),
            center=True,
        )
        pygame.display.flip()

    # ---------------------- draw helpers ----------------------
    def _color(self, name: str):
        return COLORS[name]

    def _draw_text(self, text: str, pos, font=None, color=None, center=False, max_width=None):
        font = font or self.font
        text = str(text)
        if max_width is not None:
            text = fit_text(text, max_width, lambda t: font.size(t)[0])
        surf = font.render(text, True, color or self._color("text"))
        rect = surf.get_rect()
        if center:
            rect.center = pos
        else:
            rect.topleft = pos
        self.screen.blit(surf, rect)
        return rect

    def _draw_button(self, button: Button) -> None:
        import pygame

        rect = pygame.Rect(button.rect)
        hover = button.enabled and rect.collidepoint(pygame.mouse.get_pos())
        if not button.enabled:
            fill, text_color = self._color("panel2"), self._color("muted")
        elif button.danger:
            fill = self._color("danger_hover") if hover else self._color("danger")
            text_color = (255, 255, 255)
        elif button.primary:
            fill = self._color("accent_hover") if hover else self._color("accent")
            text_color = (255, 255, 255)
        else:
            fill = self._color("hover") if hover else self._color("panel2")
            text_color = self._color("text")
        pygame.draw.rect(self.screen, fill, rect, border_radius=8)
        if not button.primary:
            pygame.draw.rect(self.screen, self._color("border"), rect, 1, border_radius=8)
        self._draw_text(
            button.label,
            rect.center,
            font=self.font_small,
            color=text_color,
            center=True,
            max_width=rect.width - 12,
        )

    def _draw_panel(self, rect, color=None):
        import pygame

        pygame.draw.rect(self.screen, color or self._color("panel"), rect, border_radius=12)
        pygame.draw.rect(self.screen, self._color("border"), rect, 1, border_radius=12)

    def _draw_header(self, title: str, subtitle: str) -> None:
        self.screen.fill(self._color("bg"))
        self._draw_text(title, (40, 18), font=self.font_big, max_width=1040)
        self._draw_text(
            subtitle, (40, 64), font=self.font_small, color=self._color("muted"), max_width=1040
        )

    def _button_hit(self, buttons: list[Button], pos) -> Button | None:
        import pygame

        for button in buttons:
            if button.enabled and pygame.Rect(button.rect).collidepoint(pos):
                return button
        return None

    def _draw_home(self) -> list[Button]:
        import pygame

        self._draw_header(
            "Chess Puzzles", "Pick a collection, create a new one, or review your stats."
        )
        buttons = [
            Button("New collection", (40, 106, 170, 42), "new", primary=True),
            Button("Stats", (222, 106, 110, 42), "stats"),
            Button("Send feedback", (344, 106, 150, 42), "feedback"),
            Button("Quit", (506, 106, 100, 42), "quit"),
        ]
        for button in buttons:
            self._draw_button(button)

        region = pygame.Rect(40, 172, 1200, self.height - 172 - 48)
        row_h, gap = 84, 12
        content_h = len(self.sets) * (row_h + gap) - gap
        self.scroll_y = max(0, min(self.scroll_y, content_h - region.height))
        if not self.sets:
            self._draw_panel(region.move(0, 0))
            self._draw_text(
                "No collections yet. Create one to start training.",
                region.center,
                color=self._color("muted"),
                center=True,
            )

        self.screen.set_clip(region)
        y = region.y - self.scroll_y
        for entry in self.sets:
            spec = entry["spec"]
            rect = pygame.Rect(region.x, y, region.width - 14, row_h)
            y += row_h + gap
            visible = rect.clip(region)
            if visible.height <= 0:
                continue
            selected = spec["set_id"] == self.selected_set_id
            self._draw_panel(rect, self._color("panel2") if selected else None)
            if selected:
                pygame.draw.rect(self.screen, self._color("accent"), rect, 2, border_radius=12)
            themes = ", ".join(theme_label(t) for t in spec.get("themes_any") or []) or "Any theme"
            low, high = spec.get("rating_min"), spec.get("rating_max")
            rating = "Any rating" if low is None and high is None else f"Rating {low or 0}-{high or 'max'}"
            text_w = 770
            self._draw_text(spec["name"], (rect.x + 18, rect.y + 8), max_width=text_w)
            self._draw_text(
                f"{spec['count']} puzzles  ·  {rating}  ·  {themes}",
                (rect.x + 18, rect.y + 36),
                font=self.font_small,
                color=self._color("muted"),
                max_width=text_w,
            )
            total = max(1, int(spec["count"]))
            bar = pygame.Rect(rect.x + 18, rect.bottom - 18, 260, 6)
            pygame.draw.rect(self.screen, self._color("border"), bar, border_radius=3)
            done = bar.copy()
            done.width = int(bar.width * min(1.0, entry["graduated"] / total))
            if done.width:
                pygame.draw.rect(self.screen, self._color("ok"), done, border_radius=3)
            self._draw_text(
                f"{entry['graduated']}/{spec['count']} mastered  ·  {entry['sessions']} session{'' if entry['sessions'] == 1 else 's'}",
                (bar.right + 14, bar.centery - 10),
                font=self.font_tiny,
                color=self._color("muted"),
            )
            row_buttons = [
                Button("Continue", (rect.right - 376, rect.y + 21, 130, 42), f"open:{spec['set_id']}", primary=True),
                Button("Run again", (rect.right - 236, rect.y + 21, 120, 42), f"restart:{spec['set_id']}"),
                Button("Delete", (rect.right - 106, rect.y + 21, 90, 42), f"delete:{spec['set_id']}"),
            ]
            for button in row_buttons:
                self._draw_button(button)
                hit = pygame.Rect(button.rect).clip(region)
                if hit.height > 0:
                    buttons.append(Button(button.label, tuple(hit), button.action))
            buttons.append(Button("", tuple(visible), f"select:{spec['set_id']}"))
        self.screen.set_clip(None)
        if content_h > region.height:
            self._draw_scrollbar(
                pygame.Rect(region.right - 6, region.y, 6, region.height),
                self.scroll_y,
                region.height,
                content_h,
            )
        self._draw_message()
        return buttons

    def _draw_scrollbar(self, track, offset, page, total) -> None:
        import pygame

        pygame.draw.rect(self.screen, self._color("panel2"), track, border_radius=3)
        thumb_h = max(24, int(track.height * page / total))
        travel = track.height - thumb_h
        thumb_y = track.y + int(travel * offset / max(1, total - page))
        pygame.draw.rect(
            self.screen, self._color("muted"), (track.x, thumb_y, track.width, thumb_h), border_radius=3
        )

    def _ask_confirm(self, action: str, set_id: int) -> None:
        training_set = self.db.get_set(set_id)
        if training_set:
            self.pending_confirm = (action, training_set)

    def _draw_confirm_dialog(self) -> list[Button]:
        import pygame

        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))
        action, training_set = self.pending_confirm
        title, body, label = CONFIRM_TEXT[action]
        x, y, w, h = CONFIRM_DIALOG
        self._draw_panel(CONFIRM_DIALOG, self._color("panel2"))
        self._draw_text(title, (x + 24, y + 18), font=self.font_mid)
        self._draw_text(training_set["name"], (x + 24, y + 62), max_width=w - 48)
        self._draw_wrapped(
            body,
            (x + 24, y + 98),
            w - 48,
            self.font_small,
            self._color("muted"),
        )
        buttons = [
            Button("Cancel", (x + w - 254, y + h - 66, 110, 44), "cancel_confirm"),
            Button(label, (x + w - 134, y + h - 66, 110, 44), "confirm", danger=True),
        ]
        for button in buttons:
            self._draw_button(button)
        return buttons

    def _open_feedback(self, url: str) -> None:
        if open_url(url):
            self.set_message("Opened GitHub in your browser. Nothing is sent until you submit it.")
        else:
            clipboard_put(url)
            self.set_message("Could not open your browser. The link was copied instead.", "error")

    def _run_confirmed(self) -> None:
        if self.pending_confirm is None:
            return
        (action, spec), self.pending_confirm = self.pending_confirm, None
        if action == "restart":
            self.restart_set(spec["set_id"])
        else:
            self._delete_set(spec)

    def _delete_set(self, spec: dict[str, Any]) -> None:
        try:
            self.db.delete_set(spec["set_id"])
        except sqlite3.Error as exc:
            logger.exception("Deleting set %s failed", spec["set_id"])
            self.set_message(f"Could not delete the collection: {exc}", "error")
            return
        if self.solve and self.solve.set_id == spec["set_id"]:
            self.solve = None
        if self.selected_set_id == spec["set_id"]:
            self.selected_set_id = None
        self.refresh_sets()
        self.set_message(f"Deleted collection '{spec['name']}'.", "success")

    # ---------------------- new collection form ----------------------
    def _open_new_form(self) -> None:
        if not self.theme_dropdown.options:
            counts: Counter[str] = Counter()
            self._puzzle_index = []
            for puzzle in self._all_puzzles().values():
                themes = frozenset(puzzle["themes"])
                counts.update(themes)
                self._puzzle_index.append((int(puzzle["rating"]), themes))
            self.theme_dropdown.options = build_theme_options(counts)
        self.theme_dropdown.close()
        self.theme_dropdown.set_selected(parse_theme_text(self.new_form.get("themes", "")))
        for name in FORM_FIELDS:
            self.editors[name].set_value(self.new_form.get(name, ""))
        self.screen_name = "new"
        self._focus("name")
        self.set_message("")

    def _focus(self, name: str | None, *, select: bool = True) -> None:
        self.form_focus = name
        editor = self.editors.get(name or "")
        if editor and select:
            editor.select_all()

    def _sync_form(self) -> None:
        for name in FORM_FIELDS:
            self.new_form[name] = self.editors[name].value
        self.new_form["themes"] = ",".join(self.theme_dropdown.selected)
        self.theme_dropdown.set_query(self.editors["theme_search"].value)

    def _open_dropdown(self) -> None:
        self.theme_dropdown.open()
        self.editors["theme_search"].set_value("")
        self._focus("theme_search")

    def _close_dropdown(self) -> None:
        self.theme_dropdown.close()
        self.editors["theme_search"].set_value("")
        self._focus("themes")

    def _match_count(self) -> int:
        def number(name: str) -> int | None:
            value = self.new_form.get(name, "")
            return int(value) if value else None

        key = (self.new_form["themes"], number("rating_min"), number("rating_max"))
        if self._match_cache is None or self._match_cache[0] != key:
            count = count_matching_puzzles(
                self._puzzle_index, self.theme_dropdown.selected, key[1], key[2]
            )
            self._match_cache = (key, count)
        return self._match_cache[1]

    def _draw_text_input(self, name: str, rect, placeholder: str = "") -> None:
        import pygame

        rect = pygame.Rect(rect)
        self._text_rects[name] = tuple(rect)
        editor = self.editors[name]
        active = self.form_focus == name
        font = self.font_small
        pygame.draw.rect(self.screen, self._color("field"), rect, border_radius=8)
        pygame.draw.rect(
            self.screen,
            self._color("accent") if active else self._color("border"),
            rect,
            2 if active else 1,
            border_radius=8,
        )
        inner = rect.inflate(-2 * TEXT_PAD, -12)

        def measure(text: str) -> int:
            return font.size(text)[0]

        caret = measure(editor.value[: editor.cursor])
        if caret - editor.scroll_x > inner.width - 2:
            editor.scroll_x = caret - inner.width + 2
        editor.scroll_x = min(editor.scroll_x, caret, max(0, measure(editor.value) - inner.width + 2))
        text_y = inner.centery - font.get_height() // 2

        self.screen.set_clip(inner)
        if active and editor.has_selection():
            start, end = editor.selection_bounds()
            x1 = inner.x - editor.scroll_x + measure(editor.value[:start])
            x2 = inner.x - editor.scroll_x + measure(editor.value[:end])
            pygame.draw.rect(self.screen, self._color("selection"), (x1, inner.y, x2 - x1, inner.height))
        if editor.value:
            self._draw_text(editor.value, (inner.x - editor.scroll_x, text_y), font=font)
        elif placeholder:
            self._draw_text(placeholder, (inner.x, text_y), font=font, color=self._color("muted"))
        blink_on = (pygame.time.get_ticks() - self._caret_reset) % 1000 < 550
        if active and blink_on:
            x = inner.x - editor.scroll_x + caret
            pygame.draw.line(self.screen, self._color("text"), (x, inner.y + 2), (x, inner.bottom - 3), 2)
        self.screen.set_clip(None)

    def _draw_new(self) -> list[Button]:
        import pygame

        self._draw_header("New collection", "Choose what to practise. Leave a filter empty to include everything.")
        self._draw_panel((40, 106, 1200, 490))
        fields = [
            ("name", "Name", (64, 158, 540, 42), ""),
            ("count", "Number of puzzles", (64, 246, 262, 42), ""),
            ("mastery_target", "Solves in a row to master", (342, 246, 262, 42), ""),
            ("rating_min", "Minimum rating", (64, 334, 262, 42), "Any"),
            ("rating_max", "Maximum rating", (342, 334, 262, 42), "Any"),
            ("seed", "Shuffle seed", (64, 422, 262, 42), ""),
        ]
        for name, label, rect, placeholder in fields:
            self._draw_text(label, (rect[0], rect[1] - 27), font=self.font_small, color=self._color("muted"))
            self._draw_text_input(name, rect, placeholder)

        matches = self._match_count()
        wanted = int(self.new_form["count"] or 0)
        if matches == 0:
            note, color = "No puzzles match these filters.", self._color("err")
        elif matches < wanted:
            note, color = f"Only {matches:,} puzzles match these filters.", self._color("warn")
        else:
            note, color = f"{matches:,} puzzles match these filters.", self._color("ok")
        self._draw_text(note, (64, 500), font=self.font_small, color=color)

        buttons = [
            Button("Randomise", (342, 422, 130, 42), "random_seed"),
            Button("Create and start", (40, 620, 180, 46), "create_set", primary=True),
            Button("Back", (232, 620, 110, 46), "back_home"),
        ]

        # Themes: a select-style field with removable chips underneath.
        dropdown = self.theme_dropdown
        field_rect = pygame.Rect(DROPDOWN_FIELD)
        self._draw_text(
            "Themes / puzzle types",
            (field_rect.x, field_rect.y - 27),
            font=self.font_small,
            color=self._color("muted"),
        )
        active = dropdown.is_open or self.form_focus == "themes"
        pygame.draw.rect(self.screen, self._color("field"), field_rect, border_radius=8)
        pygame.draw.rect(
            self.screen,
            self._color("accent") if active else self._color("border"),
            field_rect,
            2 if active else 1,
            border_radius=8,
        )
        summary = ", ".join(theme_label(slug) for slug in dropdown.selected) or "Any theme"
        self._draw_text(
            summary,
            (field_rect.x + TEXT_PAD, field_rect.centery - self.font_small.get_height() // 2),
            font=self.font_small,
            max_width=field_rect.width - 60,
        )
        cx, cy = field_rect.right - 22, field_rect.centery
        tip = -4 if dropdown.is_open else 4
        pygame.draw.polygon(
            self.screen, self._color("muted"), [(cx - 7, cy - tip), (cx + 7, cy - tip), (cx, cy + tip)]
        )
        buttons.append(Button("", tuple(field_rect), "theme_dropdown"))

        if dropdown.selected:
            x, y = field_rect.x, field_rect.bottom + 14
            chips = [(f"{theme_label(s)}  ×", f"theme_remove:{s}") for s in dropdown.selected]
            chips.append(("Clear all", "theme_clear"))
            for index, (label, action) in enumerate(chips):
                w = self.font_small.size(label)[0] + 26
                if x + w > field_rect.right:
                    x, y = field_rect.x, y + 42
                if y > 500 and index < len(chips) - 1:
                    self._draw_text(f"+{len(chips) - 1 - index} more (open the list to edit)", (x, y), font=self.font_small)
                    break
                buttons.append(Button(label, (x, y, w, 34), action))
                x += w + 8
        else:
            self._draw_text(
                "Click to pick from the list. Puzzles with any chosen theme are included.",
                (field_rect.x, field_rect.bottom + 12),
                font=self.font_small,
                color=self._color("muted"),
                max_width=field_rect.width,
            )
        for button in buttons:
            if button.label:
                self._draw_button(button)
        self._draw_message()
        if dropdown.is_open:
            self._draw_dropdown()
        return buttons

    def _dropdown_rects(self) -> dict[str, tuple[int, int, int, int]]:
        x, y, w, h = DROPDOWN_FIELD
        top = y + h + 6
        list_h = DROPDOWN_ROWS * DROPDOWN_ROW_H
        return {
            "popup": (x, top, w, list_h + 66),
            "search": (x + 10, top + 10, w - 20, 38),
            "list": (x + 10, top + 56, w - 34, list_h),
            "track": (x + w - 20, top + 56, 10, list_h),
        }

    def _dropdown_row_at(self, pos) -> int | None:
        x, y, w, h = self._dropdown_rects()["list"]
        if not (x <= pos[0] < x + w and y <= pos[1] < y + h):
            return None
        index = self.theme_dropdown.scroll + (pos[1] - y) // DROPDOWN_ROW_H
        return index if index < len(self.theme_dropdown.filtered()) else None

    def _draw_dropdown(self) -> None:
        import pygame

        dropdown = self.theme_dropdown
        rects = self._dropdown_rects()
        popup = pygame.Rect(rects["popup"])
        shadow = pygame.Surface((popup.width + 16, popup.height + 16), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=16)
        self.screen.blit(shadow, (popup.x - 8, popup.y - 4))
        self._draw_panel(popup, self._color("panel2"))
        self._draw_text_input("theme_search", rects["search"], "Type to search themes")
        items = dropdown.filtered()
        x, y, w, _ = rects["list"]
        if not items:
            self._draw_text("No matching themes.", (x + 8, y + 8), font=self.font_small, color=self._color("muted"))
        for offset, option in enumerate(items[dropdown.scroll : dropdown.scroll + DROPDOWN_ROWS]):
            row = pygame.Rect(x, y + offset * DROPDOWN_ROW_H, w, DROPDOWN_ROW_H)
            if dropdown.scroll + offset == dropdown.highlight:
                pygame.draw.rect(self.screen, self._color("hover"), row, border_radius=6)
            box = pygame.Rect(row.x + 8, row.centery - 9, 18, 18)
            if option.slug in dropdown.selected:
                pygame.draw.rect(self.screen, self._color("accent"), box, border_radius=4)
                points = [(box.x + 4, box.y + 9), (box.x + 8, box.y + 13), (box.x + 14, box.y + 5)]
                pygame.draw.lines(self.screen, (255, 255, 255), False, points, 2)
            else:
                pygame.draw.rect(self.screen, self._color("muted"), box, 1, border_radius=4)
            text_y = row.centery - self.font_small.get_height() // 2
            self._draw_text(option.label, (row.x + 36, text_y), font=self.font_small, max_width=250)
            self._draw_text(
                option.category, (row.x + 300, text_y), font=self.font_small, color=self._color("muted"), max_width=140
            )
            count = f"{option.count:,}"
            self._draw_text(
                count,
                (row.right - 8 - self.font_small.size(count)[0], text_y),
                font=self.font_small,
                color=self._color("muted"),
            )
        if len(items) > DROPDOWN_ROWS:
            self._draw_scrollbar(pygame.Rect(rects["track"]), dropdown.scroll, DROPDOWN_ROWS, len(items))

    def _scroll_dropdown_to(self, y: int) -> None:
        _, top, _, height = self._dropdown_rects()["track"]
        rows = max(0, len(self.theme_dropdown.filtered()) - DROPDOWN_ROWS)
        fraction = max(0.0, min(1.0, (y - top) / height))
        self.theme_dropdown.scroll = round(rows * fraction)

    # ---------------------- board ----------------------
    def _board_rect(self):
        return (40, 110, 640, 640)

    def _draw_board(self) -> None:
        if self.solve is None or not self.solve.state.get("board_fen") or self.solve.puzzle is None:
            self._draw_panel(self._board_rect())
            self._draw_text("No active puzzle.", (70, 140), color=self._color("muted"))
            return
        last_uci = self.solve.state.get("last_move_uci")
        last_move = chess.Move.from_uci(last_uci) if last_uci else None
        self._render_board(
            chess.Board(self.solve.state["board_fen"]), self._orientation(), last_move, self.solve
        )

    def _square_center(self, square: int, orientation: chess.Color) -> tuple[int, int]:
        x, y, w, h = square_to_rect(square, self._board_rect(), orientation)
        return (x + w // 2, y + h // 2)

    def _render_board(
        self,
        board: chess.Board,
        orientation: chess.Color,
        last_move: chess.Move | None,
        ui: SolveState | AnalysisState,
    ) -> None:
        import pygame

        left, top, size, _ = self._board_rect()
        sq = size // 8
        selected = ui.selected_square
        check_square = board.king(board.turn) if board.is_check() else None

        def tint(rect, rgba) -> None:
            overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
            overlay.fill(rgba)
            self.screen.blit(overlay, rect.topleft)

        for square in chess.SQUARES:
            rect = pygame.Rect(square_to_rect(square, self._board_rect(), orientation))
            light = (chess.square_file(square) + chess.square_rank(square)) % 2 == 1
            pygame.draw.rect(self.screen, self._color("light" if light else "dark"), rect)
            if last_move and square in (last_move.from_square, last_move.to_square):
                tint(rect, (246, 236, 90, 120))
            if selected == square:
                tint(rect, (80, 170, 255, 130))
            if check_square == square:
                tint(rect, (235, 60, 60, 140))
            # Coordinates sit on the left and bottom edge squares.
            label_color = self._color("dark" if light else "light")
            if rect.x == left:
                self._draw_text(
                    chess.RANK_NAMES[chess.square_rank(square)], (rect.x + 4, rect.y + 1), self.font_tiny, label_color
                )
            if rect.bottom == top + size:
                name = chess.FILE_NAMES[chess.square_file(square)]
                self._draw_text(name, (rect.right - 13, rect.bottom - 21), self.font_tiny, label_color)

        dragging = ui.drag_from is not None and ui.drag_pos is not None
        for square, piece in board.piece_map().items():
            if not (dragging and square == ui.drag_from):
                self._draw_piece(piece, pygame.Rect(square_to_rect(square, self._board_rect(), orientation)))

        for target in {m.to_square for m in legal_moves_for_square(board, selected)}:
            rect = pygame.Rect(square_to_rect(target, self._board_rect(), orientation))
            marker = pygame.Surface((sq, sq), pygame.SRCALPHA)
            if board.piece_at(target) is not None:
                pygame.draw.circle(marker, (200, 50, 50, 170), (sq // 2, sq // 2), sq // 2 - 3, width=6)
            else:
                pygame.draw.circle(marker, (20, 20, 20, 90), (sq // 2, sq // 2), sq // 6)
            self.screen.blit(marker, rect.topleft)

        if dragging:
            piece = board.piece_at(ui.drag_from)
            if piece:
                rect = pygame.Rect(0, 0, sq, sq)
                rect.center = ui.drag_pos
                self._draw_piece(piece, rect)

        pygame.draw.rect(self.screen, self._color("border"), (left - 2, top - 2, size + 4, size + 4), 2)

    def _draw_piece(self, piece: chess.Piece, rect) -> None:
        sprite = self.sprites.get(piece.piece_type, piece.color, rect.width)
        if sprite is not None:
            self.screen.blit(sprite, rect.topleft)
            return
        # Fallback when a sprite file is missing: outlined letter.
        glyph = piece.symbol().upper()
        white = piece.color == chess.WHITE
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            self._draw_text(
                glyph,
                (rect.centerx + dx, rect.centery + dy),
                self.font_big,
                (20, 20, 20) if white else (235, 235, 235),
                center=True,
            )
        self._draw_text(glyph, rect.center, self.font_big, (250, 250, 250) if white else (25, 25, 25), center=True)

    def _draw_solve(self) -> list[Button]:
        if self.solve is None:
            self._draw_header("No session", "")
            button = Button("Back", (40, 106, 120, 42), "back_home")
            self._draw_button(button)
            return [button]
        training_set = self.db.get_set(self.solve.set_id) or {}
        puzzle = self.solve.puzzle
        state = self.solve.state
        target = training_set.get("mastery_target", 1)
        status = status_for_state(state, target)
        meta = "No active puzzle"
        if puzzle:
            themes = ", ".join(theme_label(t) for t in puzzle.get("themes") or [])
            meta = f"Puzzle {puzzle['puzzle_id']}  ·  Rating {puzzle.get('rating', '?')}  ·  {themes}"
        self._draw_header(training_set.get("name", "Collection"), meta)
        self._draw_board()

        px, width = 724, 492
        small, muted = self.font_small, self._color("muted")
        self._draw_panel((700, 108, 540, 644))

        attempts = state.get("attempts") or []
        solved = sum(1 for a in attempts if a.get("solved"))
        self._draw_text("Progress", (px, 122))
        complete = mastery.is_complete(state)
        # After an attempt the queue has advanced, but its puzzle is still on screen.
        position = status["position"] - int(self.solve.awaiting_next and not complete)
        lines = [
            f"Puzzle {position} of {status['queue_total']}  ·  {status['graduated']} mastered",
            f"{solved} solved  ·  {len(attempts) - solved} failed",
        ]
        if puzzle:
            streak = state.get("progress", {}).get(puzzle["puzzle_id"], {}).get("correct_streak", 0)
            lines.append(f"This puzzle: {streak} of {target} solves in a row")
        for index, line in enumerate(lines):
            self._draw_text(line, (px, 154 + index * 25), font=small, color=muted, max_width=width)

        side = "Your move"
        if puzzle and board_orientation_for_puzzle(puzzle) == chess.WHITE:
            side = "White to move"
        elif puzzle:
            side = "Black to move"
        kinds = {"success": "ok", "error": "err"}
        title = self.solve.feedback_title
        if not title or title == "Your move":
            title = side
        self._draw_text(
            title, (px, 252), font=self.font_mid, color=self._color(kinds.get(self.solve.feedback_kind, "text"))
        )
        self._draw_wrapped(
            self.solve.feedback_detail or "Click or drag a piece. Legal destinations are marked.",
            (px, 292),
            width,
            small,
            self._color("text"),
        )

        self._draw_text("Moves", (px, 386))
        entries = self.solve.move_entries or (
            move_list_entries(puzzle, state.get("player_moves") or []) if puzzle else []
        )
        self._draw_wrapped("  ".join(e["san"] for e in entries) or "None yet", (px, 416), width, small, muted)

        if self.solve.show_solution and puzzle:
            self._draw_text("Solution", (px, 506), color=self._color("warn"))
            # SAN of the full remaining line, including the opponent's replies.
            line = solution_san(puzzle)[2 * self.solve.solution_reveal_from + 1 :]
            self._draw_wrapped("  ".join(line), (px, 536), width, small, self._color("text"))

        buttons = [
            Button("Back", (px, 690, 90, 44), "back_home"),
            Button("Stats", (px + 100, 690, 90, 44), "stats"),
            Button("Restart run", (px + 200, 690, 126, 44), f"restart:{self.solve.set_id}"),
        ]
        if self.solve.awaiting_next or complete:
            label = "Summary" if complete else "Next puzzle"
            buttons.append(Button(label, (px + 342, 690, 150, 44), "next", primary=True))
        if self.solve.awaiting_next:
            buttons.append(Button("Report puzzle", (px + 200, 636, 132, 44), "report_puzzle"))
            buttons.append(Button("Analyze", (px + 342, 636, 150, 44), "analyze"))
        for button in buttons:
            self._draw_button(button)
        self._draw_message()
        if self.solve.pending_promotion and puzzle and state.get("board_fen"):
            self._draw_promotion_overlay()
        return buttons

    def _draw_wrapped(self, text, pos, max_width, font, color):
        x, y = pos
        line = ""
        for word in str(text).split(" "):
            test = f"{line} {word}" if line else word
            if line and font.size(test)[0] > max_width:
                self._draw_text(line, (x, y), font=font, color=color)
                y += font.get_linesize()
                line = word
            else:
                line = test
        if line:
            self._draw_text(line, (x, y), font=font, color=color)

    def _promotion_rects(self):
        pieces = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
        return {piece: (185 + i * 90, 400, 80, 80) for i, piece in enumerate(pieces)}

    def _draw_promotion_overlay(self):
        import pygame

        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 130))
        self.screen.blit(overlay, (0, 0))
        self._draw_panel((165, 346, 390, 154), self._color("panel2"))
        self._draw_text("Promote to", (360, 372), center=True)
        board = self.current_board()
        color = board.turn if board else chess.WHITE
        for piece_type, raw in self._promotion_rects().items():
            rect = pygame.Rect(raw)
            hover = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, self._color("light" if hover else "dark"), rect, border_radius=8)
            self._draw_piece(chess.Piece(piece_type, color), rect)

    # ---------------------- summary and stats ----------------------
    def _draw_tiles(self, tiles: list[tuple[str, str]], y: int) -> None:
        gap = 16
        width = (1200 - gap * (len(tiles) - 1)) // len(tiles)
        for index, (label, value) in enumerate(tiles):
            x = 40 + index * (width + gap)
            self._draw_panel((x, y, width, 92))
            self._draw_text(label, (x + 18, y + 12), font=self.font_small, color=self._color("muted"), max_width=width - 30)
            self._draw_text(value, (x + 18, y + 42), font=self.font_mid, max_width=width - 30)

    def _draw_summary(self) -> list[Button]:
        if not self.summary:
            self._draw_header("Session summary", "No summary available.")
            buttons = [Button("Back", (40, 106, 120, 42), "back_home")]
        else:
            summary = self.summary["summary"]
            tset = self.summary.get("training_set") or {}
            self._draw_header("Session complete", tset.get("name", ""))
            self._draw_tiles(
                [
                    ("Solved", f"{summary.get('solved', 0)} of {summary.get('puzzles_attempted', 0)}"),
                    ("Accuracy", f"{summary.get('accuracy', 0.0) * 100:.0f}%"),
                    ("Time", format_duration_ms(summary.get("duration_ms"))),
                    ("Puzzles mastered", str(len(self.summary.get("graduated") or []))),
                ],
                110,
            )
            set_id = summary.get("set_id")
            buttons = [
                Button("Next session", (40, 230, 150, 44), f"open:{set_id}", primary=True),
                Button("Run again", (202, 230, 130, 44), f"restart:{set_id}"),
                Button("Stats", (344, 230, 100, 44), "stats"),
                Button("Back to collections", (456, 230, 190, 44), "back_home"),
            ]
        for button in buttons:
            self._draw_button(button)
        self._draw_message()
        return buttons

    def _draw_stats(self) -> list[Button]:
        import pygame

        snap = self.stats_snapshot or {}
        small, muted = self.font_small, self._color("muted")
        self._draw_header("Stats", f"{snap.get('total_attempts', 0)} attempts so far")
        fastest = snap.get("fastest_solve_ms")
        self._draw_tiles(
            [
                ("Solved", f"{snap.get('total_solved', 0)} of {snap.get('total_attempts', 0)}"),
                ("Accuracy", f"{snap.get('overall_accuracy', 0.0) * 100:.0f}%"),
                ("Day streak", f"{snap.get('current_daily_streak', 0)} (best {snap.get('longest_daily_streak', 0)})"),
                ("Best solve streak", str(snap.get("longest_solve_streak", 0))),
                ("Fastest solve", format_duration_ms(fastest) if fastest is not None else "-"),
            ],
            104,
        )

        def bucket_text(bucket) -> str:
            return f"{bucket['solved']}/{bucket['attempts']}  ({bucket['accuracy'] * 100:.0f}%)"

        by_theme = sorted((snap.get("by_theme") or {}).items(), key=lambda kv: (-kv[1]["attempts"], kv[0]))
        columns = [
            ("Most practised themes", [(theme_label(t), bucket_text(b)) for t, b in by_theme if b["attempts"]]),
            ("By rating", [(band, bucket_text(b)) for band, b in (snap.get("by_rating_band") or {}).items()]),
            (
                "Recent sessions",
                [
                    (f"Session {s['session_id']}", f"{s['solved']}/{s['puzzles_attempted']}  ({s['accuracy'] * 100:.0f}%)")
                    for s in self.stats_sessions
                ],
            ),
        ]
        for index, (title, rows) in enumerate(columns):
            x = 40 + index * 405
            self._draw_panel((x, 212, 390, 256))
            self._draw_text(title, (x + 18, 222))
            for row, (label, value) in enumerate(rows[:8] or [("Nothing yet", "")]):
                y = 256 + row * 25
                self._draw_text(label, (x + 18, y), font=small, color=muted, max_width=210)
                self._draw_text(value, (x + 372 - small.size(value)[0], y), font=small)

        self._draw_panel((40, 484, 1200, 292))
        self._draw_text("Puzzle history", (58, 494))
        back = Button("Back", (1130, 28, 110, 42), "back_home")
        self._draw_button(back)
        buttons = [back]
        if not self.history_ids:
            self._draw_text("Puzzles you attempt will show up here.", (58, 530), font=small, color=muted)
        for index, pid in enumerate(self.history_ids[:24]):
            button = Button(pid, (58 + (index % 12) * 97, 530 + (index // 12) * 38, 90, 32), f"history:{pid}")
            self._draw_button(button)
            if self.history_puzzle and self.history_puzzle["puzzle_id"] == pid:
                pygame.draw.rect(self.screen, self._color("accent"), button.rect, 2, border_radius=8)
            buttons.append(button)
        if self.history_puzzle and self.history_record:
            rec = self.history_record
            self._draw_text(
                f"Puzzle {self.history_puzzle['puzzle_id']}  ·  Rating {self.history_puzzle.get('rating')}  ·  "
                f"{rec['solved']} of {rec['attempts']} solved",
                (58, 614),
                font=small,
            )
            for row, item in enumerate(reversed(rec.get("history", [])[-5:])):
                when = str(item.get("occurred_at", "")).replace("T", " ").rstrip("Z")
                self._draw_text(
                    f"{when}   {'Solved' if item.get('solved') else 'Failed'}   "
                    f"{format_duration_ms(item.get('duration_ms'))}   {' '.join(item.get('moves_played') or [])}",
                    (58, 642 + row * 25),
                    font=small,
                    color=muted,
                    max_width=1160,
                )
        self._draw_message()
        return buttons

    def _draw_message(self):
        if not self.message:
            return
        color = self._color({"error": "err", "success": "ok"}.get(self.message_kind, "warn"))
        self._draw_text(self.message, (40, self.height - 34), font=self.font_small, color=color, max_width=1200)

    def _draw(self):
        self._text_rects = {}
        screens = {
            "home": self._draw_home,
            "new": self._draw_new,
            "solve": self._draw_solve,
            "summary": self._draw_summary,
            "stats": self._draw_stats,
            "analysis": self._draw_analysis,
        }
        self._active_buttons = screens[self.screen_name]()
        if self.pending_confirm:
            # The dialog is modal: only its buttons stay active.
            self._active_buttons = self._draw_confirm_dialog()

    # ---------------------- events ----------------------
    def _handle_event(self, event) -> None:
        import pygame

        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self._handle_key(event)
        elif event.type == pygame.TEXTINPUT:
            self._handle_text(event.text)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self._handle_click(event.pos)
            elif event.button in (4, 5):
                self._handle_wheel(-1 if event.button == 4 else 1)
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                self._handle_mouse_up(event.pos)
        elif event.type == pygame.MOUSEMOTION:
            self._handle_mouse_motion(event.pos)

    def _handle_wheel(self, direction: int) -> None:
        if self.screen_name == "new" and self.theme_dropdown.is_open:
            self.theme_dropdown.scroll_by(direction * 3, DROPDOWN_ROWS)
        elif self.screen_name == "home":
            self.scroll_y = max(0, self.scroll_y + direction * 40)

    def _text_index_at(self, name: str, x: int) -> int:
        editor = self.editors[name]
        rel_x = x - self._text_rects[name][0] - TEXT_PAD + editor.scroll_x
        return cursor_index_for_x(editor.value, rel_x, lambda t: self.font_small.size(t)[0])

    def _click_text_input(self, pos) -> bool:
        import pygame

        for name, rect in self._text_rects.items():
            if self.theme_dropdown.is_open and name != "theme_search":
                continue
            if pygame.Rect(rect).collidepoint(pos):
                extend = self.form_focus == name and bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                self._focus(name, select=False)
                self.editors[name].move_to(self._text_index_at(name, pos[0]), extend)
                self._text_drag = name
                self._caret_reset = pygame.time.get_ticks()
                return True
        return False

    def _handle_click(self, pos):
        import pygame

        if self.pending_confirm:
            button = self._button_hit(self._active_buttons, pos)
            if button:
                self._handle_action(button.action)
            elif not pygame.Rect(CONFIRM_DIALOG).collidepoint(pos):
                self.pending_confirm = None
            return

        if self.screen_name == "new":
            if self._click_text_input(pos):
                return
            if self.theme_dropdown.is_open:
                rects = self._dropdown_rects()
                row = self._dropdown_row_at(pos)
                if row is not None:
                    self.theme_dropdown.highlight = row
                    self.theme_dropdown.activate_highlight()
                    self._sync_form()
                elif pygame.Rect(rects["track"]).collidepoint(pos):
                    self._dropdown_drag = True
                    self._scroll_dropdown_to(pos[1])
                elif not pygame.Rect(rects["popup"]).collidepoint(pos):
                    self._close_dropdown()
                return

        # promotion overlay
        ui = self._board_ui()
        if ui and ui.pending_promotion:
            frm, to = ui.pending_promotion
            ui.pending_promotion = None  # clicking outside cancels
            for piece, rect in self._promotion_rects().items():
                if pygame.Rect(rect).collidepoint(pos):
                    self._commit_move(chess.Move(frm, to, promotion=piece))
                    break
            return

        button = self._button_hit(self._active_buttons, pos)
        if button:
            self._handle_action(button.action)
            return
        if self.screen_name == "new":
            self._focus(None)

        # board click
        if ui:
            board = self.current_board()
            square = square_from_mouse(pos, self._board_rect(), self._orientation())
            if board is None or square is None:
                return
            piece = board.piece_at(square)
            if piece and piece.color == board.turn:
                ui.drag_from = square
                ui.selected_square = square
                ui.drag_pos = pos
            elif self.screen_name == "analysis":
                self._move_selected_to(ui, board, square)
            else:
                self.try_select_or_move(square)

    def _move_selected_to(self, ui: SolveState | AnalysisState, board: chess.Board, target: int) -> bool:
        """Play the selected piece to ``target`` if legal, asking for a promotion piece."""
        candidates = [m for m in legal_moves_for_square(board, ui.selected_square) if m.to_square == target]
        if not candidates:
            return False
        if candidates[0].promotion is not None:
            ui.pending_promotion = (ui.selected_square, target)
        else:
            self._commit_move(candidates[0])
        return True

    def _handle_mouse_motion(self, pos):
        if self.screen_name == "new":
            if self._text_drag in self._text_rects:
                self.editors[self._text_drag].move_to(self._text_index_at(self._text_drag, pos[0]), True)
            elif self._dropdown_drag:
                self._scroll_dropdown_to(pos[1])
            elif self.theme_dropdown.is_open:
                row = self._dropdown_row_at(pos)
                if row is not None:
                    self.theme_dropdown.highlight = row
        ui = self._board_ui()
        if ui and ui.drag_from is not None:
            ui.drag_pos = pos

    def _handle_mouse_up(self, pos):
        self._text_drag = None
        self._dropdown_drag = False
        ui = self._board_ui()
        if ui is None or ui.drag_from is None:
            return
        origin = ui.drag_from
        ui.drag_from = None
        ui.drag_pos = None
        board = self.current_board()
        target = square_from_mouse(pos, self._board_rect(), self._orientation())
        if board is None or target is None or target == origin:
            # treat as click selection
            return
        ui.selected_square = origin
        self._move_selected_to(ui, board, target)

    def _handle_text(self, text: str) -> None:
        editor = self.editors.get(self.form_focus or "")
        if self.screen_name == "new" and editor:
            import pygame

            editor.insert(text)
            self._caret_reset = pygame.time.get_ticks()
            self._sync_form()

    def _handle_key(self, event):
        import pygame

        if self.pending_confirm:
            if event.key == pygame.K_ESCAPE:
                self.pending_confirm = None
            return
        if self.screen_name == "new":
            self._handle_form_key(event)
            return
        if self.screen_name == "analysis":
            self._handle_analysis_key(event.key)
            return
        if event.key == pygame.K_ESCAPE:
            if self.screen_name == "solve" and self.solve and self.solve.pending_promotion:
                self.solve.pending_promotion = None
            elif self.screen_name != "home":
                self._handle_action("back_home")
        elif (
            self.screen_name == "solve"
            and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER)
            and self.solve
            and (self.solve.awaiting_next or mastery.is_complete(self.solve.state))
        ):
            self.advance_after_attempt()

    def _handle_form_key(self, event) -> None:
        import pygame

        key, mods = event.key, event.mod
        dropdown = self.theme_dropdown
        enter = key in (pygame.K_RETURN, pygame.K_KP_ENTER)
        if dropdown.is_open:
            steps = {
                pygame.K_UP: -1,
                pygame.K_DOWN: 1,
                pygame.K_PAGEUP: -DROPDOWN_ROWS,
                pygame.K_PAGEDOWN: DROPDOWN_ROWS,
            }
            if key in (pygame.K_ESCAPE, pygame.K_TAB):
                self._close_dropdown()
                return
            if key in steps:
                dropdown.move_highlight(steps[key], DROPDOWN_ROWS)
                return
            if enter:
                dropdown.activate_highlight()
                self._sync_form()
                return
        elif key == pygame.K_ESCAPE:
            self._handle_action("back_home")
            return
        elif key == pygame.K_TAB:
            order = [*FORM_FIELDS, "themes"]
            step = -1 if mods & pygame.KMOD_SHIFT else 1
            if self.form_focus in order:
                self._focus(order[(order.index(self.form_focus) + step) % len(order)])
            else:
                self._focus(order[0])
            return
        elif self.form_focus == "themes" and (enter or key in (pygame.K_SPACE, pygame.K_DOWN)):
            self._open_dropdown()
            # The Space that opened the list also arrives as text input; drop it.
            pygame.event.clear(pygame.TEXTINPUT)
            return
        elif enter:
            self.create_collection()
            return

        editor = self.editors.get(self.form_focus or "")
        if editor is None:
            return
        shift = bool(mods & pygame.KMOD_SHIFT)
        # AltGr reports as Ctrl+Alt on Windows and must keep typing characters.
        ctrl = bool(mods & (pygame.KMOD_CTRL | pygame.KMOD_META)) and not mods & pygame.KMOD_ALT
        if key == pygame.K_BACKSPACE:
            editor.backspace(word=ctrl)
        elif key == pygame.K_DELETE:
            editor.delete(word=ctrl)
        elif key == pygame.K_LEFT:
            editor.move_left(shift, word=ctrl)
        elif key == pygame.K_RIGHT:
            editor.move_right(shift, word=ctrl)
        elif key == pygame.K_HOME:
            editor.move_home(shift)
        elif key == pygame.K_END:
            editor.move_end(shift)
        elif ctrl and key == pygame.K_a:
            editor.select_all()
        elif ctrl and key in (pygame.K_c, pygame.K_x):
            if editor.has_selection():
                copied = clipboard_put(editor.selected_text())
                if key == pygame.K_x and copied:
                    editor.backspace()
        elif ctrl and key == pygame.K_v:
            editor.insert(clipboard_get())
        else:
            return
        self._caret_reset = pygame.time.get_ticks()
        self._sync_form()

    def _handle_action(self, action: str) -> None:
        name, _, arg = action.partition(":")
        if name == "quit":
            self.running = False
        elif name == "new":
            self._open_new_form()
        elif name == "stats":
            self.show_stats()
        elif name == "back_home":
            self.refresh_sets()
            self.set_message("")
            self.screen_name = "home"
        elif name == "random_seed":
            self.editors["seed"].set_value(str(random.randint(0, 999999)))
            self._sync_form()
        elif name == "create_set":
            self.create_collection()
        elif name == "theme_dropdown":
            self._open_dropdown()
        elif name == "theme_remove":
            self.theme_dropdown.remove(arg)
            self._sync_form()
        elif name == "theme_clear":
            self.theme_dropdown.clear()
            self._sync_form()
        elif name == "feedback":
            self._open_feedback(feedback_url())
        elif name == "report_puzzle":
            if self.solve and self.solve.awaiting_next and self.solve.puzzle:
                moves = self.solve.state["attempts"][-1]["moves_played"]
                self._open_feedback(puzzle_report_url(self.solve.puzzle["puzzle_id"], moves))
        elif name == "analyze":
            self._open_analysis()
        elif name == "analysis_back":
            self._leave_analysis()
        elif name == "line":
            self.analysis.load_line(arg)
            self._analyse_current()
        elif name == "move":
            self._analysis_go(int(arg))
        elif name == "next":
            if self.screen_name == "analysis":
                self._leave_analysis()
            self.advance_after_attempt()
        elif name == "select":
            self.selected_set_id = int(arg)
        elif name == "open":
            self.open_set(int(arg))
        elif name == "restart":
            if self.db.get_attempts(int(arg)):
                self._ask_confirm("restart", int(arg))
            else:
                self.restart_set(int(arg))
        elif name == "delete":
            self._ask_confirm("delete", int(arg))
        elif name == "cancel_confirm":
            self.pending_confirm = None
        elif name == "confirm":
            self._run_confirmed()
        elif name == "history":
            self.load_history(arg)


def ui_font(size: int, *, bold: bool = False) -> Any:
    import pygame

    path = pygame.font.match_font("segoeui", bold=bold)
    if path and Path(path).name.lower() == "segoeuil.ttf":
        # pygame can resolve "segoeui" to the thin Light face; prefer Regular beside it.
        regular = Path(path).with_name("segoeui.ttf")
        path = str(regular) if regular.is_file() else path
    return pygame.font.Font(path, size) if path else pygame.font.SysFont("arial", size, bold=bold)


def clipboard_get() -> str:
    """Return clipboard text, or an empty string when unavailable."""
    import pygame

    try:
        if hasattr(pygame.scrap, "get_text"):  # pygame-ce
            return pygame.scrap.get_text()
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        raw = pygame.scrap.get(pygame.SCRAP_TEXT)
        return raw.decode("utf-8", "ignore").rstrip("\0") if raw else ""
    except pygame.error as exc:
        logger.warning("Clipboard read failed: %s", exc)
        return ""


def clipboard_put(text: str) -> bool:
    import pygame

    try:
        if hasattr(pygame.scrap, "put_text"):  # pygame-ce
            pygame.scrap.put_text(text)
        else:
            if not pygame.scrap.get_init():
                pygame.scrap.init()
            pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
    except pygame.error as exc:
        logger.warning("Clipboard write failed: %s", exc)
        return False
    return True


def missing_pygame_message() -> str:
    exe = sys.executable or "python"
    return (
        f"Pygame is not installed for this Python interpreter ({exe}). "
        f'Run `"{exe}" -m pip install -e ".[dev]"` (installs pygame-ce on Python 3.14+ and '
        "pygame on Python 3.11-3.13), or install it directly with "
        f'`"{exe}" -m pip install pygame-ce` (Python 3.14+) or `"{exe}" -m pip install pygame`.'
    )


def pygame_available() -> bool:
    try:
        import pygame  # noqa: F401
    except ModuleNotFoundError as exc:
        if exc.name in ("pygame", "pygame_ce"):
            return False
        raise
    return True


def run(db_path: Path | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if not pygame_available():
        message = missing_pygame_message()
        logger.error(message)
        print(message)
        return 1
    app = DesktopApp(db_path=db_path)
    return app.run()
