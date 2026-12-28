"""Simple pygame desktop trainer using existing core/data layers."""

from __future__ import annotations

import logging
import random
import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import chess

from chess_puzzles.core import mastery, validation
from chess_puzzles.core import stats as stats_core
from chess_puzzles.data.repository import Database

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path.home() / ".chess_puzzles" / "puzzles.db"
ALL_PUZZLES_COUNT = 10**6
THEME_SUGGESTIONS = [
    "mateIn1",
    "mateIn2",
    "mateIn3",
    "fork",
    "pin",
    "skewer",
    "discoveredAttack",
    "hangingPiece",
    "sacrifice",
    "endgame",
]
PIECE_LETTERS = {
    (chess.PAWN, True): "P",
    (chess.KNIGHT, True): "N",
    (chess.BISHOP, True): "B",
    (chess.ROOK, True): "R",
    (chess.QUEEN, True): "Q",
    (chess.KING, True): "K",
    (chess.PAWN, False): "p",
    (chess.KNIGHT, False): "n",
    (chess.BISHOP, False): "b",
    (chess.ROOK, False): "r",
    (chess.QUEEN, False): "q",
    (chess.KING, False): "k",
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
class Button:
    label: str
    rect: tuple[int, int, int, int]
    action: str
    enabled: bool = True


@dataclass
class TextInput:
    name: str
    label: str
    rect: tuple[int, int, int, int]
    value: str = ""
    placeholder: str = ""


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


class DesktopApp:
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
        self.font_piece = None
        self.message = ""
        self.message_kind = "info"
        self.sets: list[dict[str, Any]] = []
        self.selected_set_id: int | None = None
        self.new_form = self._default_form()
        self.form_focus: str | None = "name"
        self.solve: SolveState | None = None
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
        self.db.initialize()
        self.refresh_sets()

    def close(self) -> None:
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
        self.history_ids = sorted(puzzle_map.keys())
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
    def current_board(self) -> chess.Board | None:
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
        if self.solve is None or self.solve.puzzle is None:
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
        self.solve.move_entries = move_list_entries(puzzle, player_moves)
        if solved:
            self.solve.feedback_kind = "success"
            self.solve.feedback_title = "Solved"
            self.solve.feedback_detail = "Correct. Press Next/Continue."
        else:
            remaining = validation.solution_player_moves(puzzle)[reveal_from:]
            self.solve.feedback_kind = "error"
            self.solve.feedback_title = "Not quite"
            reason = str(result["reason"]).replace("_", " ")
            self.solve.feedback_detail = f"{reason}. Remaining: {' '.join(remaining) if remaining else '(none)'}"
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
        # move to next active puzzle display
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
        self.screen = pygame.display.set_mode((self.width, self.height))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("segoeui", 22) or pygame.font.Font(None, 22)
        self.font_small = pygame.font.SysFont("segoeui", 18) or pygame.font.Font(None, 18)
        self.font_big = pygame.font.SysFont("segoeui", 34, bold=True) or pygame.font.Font(None, 34)
        # piece font: try common symbol-capable fonts, fallback
        for name in ["segoeuisymbol", "dejavusans", "arialunicodeMS", "segoeui"]:
            f = pygame.font.SysFont(name, 54)
            if f is not None:
                self.font_piece = f
                break
        if self.font_piece is None:
            self.font_piece = pygame.font.Font(None, 54)

    def run(self) -> int:
        self.init_db()
        try:
            self._init_pygame()
        except Exception:
            # allow import/smoke environments without display support
            logger.exception("Failed to initialize pygame display")
            self.close()
            raise
        import pygame

        self.running = True
        while self.running:
            self.clock.tick(60)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_key(event)
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        self._handle_click(event.pos)
                    elif event.button == 4:
                        self.scroll_y = max(0, self.scroll_y - 30)
                    elif event.button == 5:
                        self.scroll_y += 30
                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1:
                        self._handle_mouse_up(event.pos)
                elif event.type == pygame.MOUSEMOTION:
                    self._handle_mouse_motion(event.pos)
            self._draw()
            pygame.display.flip()
        pygame.quit()
        self.close()
        return 0

    # ---------------------- draw helpers ----------------------
    def _color(self, name: str):
        colors = {
            "bg": (34, 39, 46),
            "panel": (45, 52, 61),
            "panel2": (57, 66, 78),
            "text": (236, 240, 245),
            "muted": (175, 184, 196),
            "accent": (88, 166, 255),
            "ok": (86, 196, 120),
            "err": (235, 111, 111),
            "warn": (242, 201, 76),
            "light": (240, 217, 181),
            "dark": (181, 136, 99),
            "select": (246, 246, 105),
            "dot": (60, 60, 60),
            "capture": (220, 90, 90),
            "last": (255, 255, 120),
        }
        return colors[name]

    def _draw_text(self, text: str, pos, font=None, color=None, center=False):
        font = font or self.font
        color = color or self._color("text")
        surf = font.render(str(text), True, color)
        rect = surf.get_rect()
        if center:
            rect.center = pos
        else:
            rect.topleft = pos
        self.screen.blit(surf, rect)
        return rect

    def _draw_button(self, button: Button) -> None:
        import pygame

        color = self._color("accent") if button.enabled else (90, 95, 100)
        rect = pygame.Rect(button.rect)
        pygame.draw.rect(self.screen, color, rect, border_radius=8)
        pygame.draw.rect(self.screen, (20, 20, 20), rect, 2, border_radius=8)
        self._draw_text(button.label, rect.center, font=self.font_small, color=(10, 10, 10), center=True)

    def _draw_panel(self, rect, color=None):
        import pygame

        pygame.draw.rect(self.screen, color or self._color("panel"), pygame.Rect(rect), border_radius=10)

    def _button_hit(self, buttons: list[Button], pos) -> Button | None:
        import pygame

        for button in buttons:
            if button.enabled and pygame.Rect(button.rect).collidepoint(pos):
                return button
        return None

    def _layout_home(self):
        buttons = []
        buttons.append(Button("New collection", (40, 120, 180, 40), "new"))
        buttons.append(Button("Stats", (240, 120, 120, 40), "stats"))
        buttons.append(Button("Quit", (380, 120, 100, 40), "quit"))
        y = 200 - self.scroll_y
        for entry in self.sets:
            spec = entry["spec"]
            rect = (40, y, 760, 72)
            buttons.append(Button("", rect, f"select:{spec['set_id']}", enabled=True))
            buttons.append(Button("Open/Continue", (820, y + 16, 150, 40), f"open:{spec['set_id']}"))
            buttons.append(Button("Run again", (990, y + 16, 120, 40), f"restart:{spec['set_id']}"))
            y += 84
        return buttons

    def _draw_home(self) -> list[Button]:
        import pygame

        self.screen.fill(self._color("bg"))
        self._draw_text("Chess Puzzles - Collections", (40, 30), font=self.font_big)
        self._draw_text("Pick a collection, create a new one, or review stats.", (40, 75), color=self._color("muted"))
        buttons = self._layout_home()
        # top buttons
        for b in buttons[:3]:
            self._draw_button(b)
        # list
        y = 200 - self.scroll_y
        for entry in self.sets:
            spec = entry["spec"]
            rect = pygame.Rect(40, y, 760, 72)
            selected = spec["set_id"] == self.selected_set_id
            pygame.draw.rect(self.screen, self._color("panel2") if selected else self._color("panel"), rect, border_radius=8)
            pygame.draw.rect(self.screen, self._color("accent") if selected else (80, 80, 80), rect, 2, border_radius=8)
            title = f"#{spec['set_id']} {spec['name']}"
            meta = f"count={spec['count']} rating={spec.get('rating_min') or '-'}-{spec.get('rating_max') or '-'} themes={','.join(spec.get('themes_any') or []) or 'any'} seed={spec['seed']} target={spec['mastery_target']}"
            progress = f"graduated {entry['graduated']}/{spec['count']} | practiced {entry['progressed']} | sessions {entry['sessions']}"
            self._draw_text(title, (56, y + 8), font=self.font)
            self._draw_text(meta, (56, y + 32), font=self.font_small, color=self._color("muted"))
            self._draw_text(progress, (56, y + 52), font=self.font_small, color=self._color("muted"))
            y += 84
        # action buttons for rows
        for b in buttons[3:]:
            if b.label:
                self._draw_button(b)
        self._draw_message()
        return buttons

    def _layout_new_form(self):
        labels = [
            ("name", "Name"),
            ("count", "Count (n)"),
            ("rating_min", "Rating min"),
            ("rating_max", "Rating max"),
            ("themes", "Themes (comma-separated)"),
            ("seed", "Seed"),
            ("mastery_target", "Mastery target"),
        ]
        inputs = []
        y = 120
        for name, label in labels:
            inputs.append(TextInput(name, label, (260, y, 520, 38), value=self.new_form.get(name, "")))
            y += 58
        buttons = [
            Button("Random seed", (800, 120 + 58 * 5, 140, 38), "random_seed"),
            Button("Create", (260, y + 20, 120, 42), "create_set"),
            Button("Back", (400, y + 20, 120, 42), "back_home"),
        ]
        return inputs, buttons

    def _draw_new(self):
        import pygame

        self.screen.fill(self._color("bg"))
        self._draw_text("New collection", (40, 30), font=self.font_big)
        self._draw_text("Set up n puzzles and start a Woodpecker run.", (40, 75), color=self._color("muted"))
        inputs, buttons = self._layout_new_form()
        for inp in inputs:
            self._draw_text(inp.label, (40, inp.rect[1] + 8), font=self.font_small)
            rect = pygame.Rect(inp.rect)
            active = self.form_focus == inp.name
            pygame.draw.rect(self.screen, (250, 250, 250), rect, border_radius=6)
            pygame.draw.rect(self.screen, self._color("accent") if active else (120, 120, 120), rect, 2, border_radius=6)
            value = inp.value or inp.placeholder
            color = (20, 20, 20) if inp.value else (110, 110, 110)
            self._draw_text(value, (rect.x + 10, rect.y + 8), font=self.font_small, color=color)
        self._draw_text("Theme suggestions: " + ", ".join(THEME_SUGGESTIONS), (40, 560), font=self.font_small, color=self._color("muted"))
        for b in buttons:
            self._draw_button(b)
        self._draw_message()
        return inputs, buttons

    def _board_rect(self):
        return (40, 110, 640, 640)

    def _draw_board(self) -> None:
        import pygame

        if self.solve is None or not self.solve.state.get("board_fen") or self.solve.puzzle is None:
            self._draw_panel((40, 110, 640, 640))
            self._draw_text("No active puzzle.", (70, 140), color=self._color("muted"))
            return
        board = chess.Board(self.solve.state["board_fen"])
        puzzle = self.solve.puzzle
        orientation = board_orientation_for_puzzle(puzzle)
        left, top, size, _ = self._board_rect()
        sq = size // 8
        last_uci = self.solve.state.get("last_move_uci")
        last_move = None
        if last_uci:
            try:
                last_move = chess.Move.from_uci(last_uci)
            except ValueError:
                last_move = None
        selected = self.solve.selected_square
        legal_targets = {m.to_square: m for m in legal_moves_for_square(board, selected)}
        check_square = board.king(board.turn) if board.is_check() else None

        for rank in range(8):
            for file_idx in range(8):
                square = chess.square(file_idx, rank) if orientation == chess.WHITE else chess.square(7 - file_idx, rank)
                # compute draw row/col
                if orientation == chess.WHITE:
                    col = file_idx
                    row = 7 - rank
                    actual_square = chess.square(file_idx, rank)
                else:
                    col = file_idx
                    row = rank
                    actual_square = chess.square(7 - file_idx, 7 - rank)
                rect = pygame.Rect(left + col * sq, top + row * sq, sq, sq)
                light = (chess.square_file(actual_square) + chess.square_rank(actual_square)) % 2 == 1
                color = self._color("light") if light else self._color("dark")
                pygame.draw.rect(self.screen, color, rect)
                if last_move and actual_square in (last_move.from_square, last_move.to_square):
                    overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
                    overlay.fill((246, 246, 105, 110))
                    self.screen.blit(overlay, rect.topleft)
                if selected == actual_square:
                    overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
                    overlay.fill((80, 180, 255, 110))
                    self.screen.blit(overlay, rect.topleft)
                if check_square == actual_square:
                    overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
                    overlay.fill((235, 80, 80, 120))
                    self.screen.blit(overlay, rect.topleft)

        # coordinates
        files = "abcdefgh" if orientation == chess.WHITE else "hgfedcba"
        ranks = "87654321" if orientation == chess.WHITE else "12345678"
        for i, f in enumerate(files):
            self._draw_text(f, (left + i * sq + 4, top + size - 20), font=self.font_small, color=(40, 40, 40))
        for i, r in enumerate(ranks):
            self._draw_text(r, (left + 4, top + i * sq + 2), font=self.font_small, color=(40, 40, 40))

        # pieces
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            if not piece:
                continue
            if self.solve.drag_from == square and self.solve.drag_pos is not None:
                continue
            self._draw_piece(piece, square, orientation)

        # legal move markers
        for target_sq, move in legal_targets.items():
            rect = pygame.Rect(square_to_rect(target_sq, self._board_rect(), orientation))
            center = rect.center
            if board.piece_at(target_sq) is not None or move.promotion:
                pygame.draw.circle(self.screen, self._color("capture"), center, sq // 2 - 6, width=5)
            else:
                pygame.draw.circle(self.screen, self._color("dot"), center, sq // 7)

        # dragged piece
        if self.solve.drag_from is not None and self.solve.drag_pos is not None:
            piece = board.piece_at(self.solve.drag_from)
            if piece:
                pos = self.solve.drag_pos
                glyph = PIECE_LETTERS[(piece.piece_type, piece.color)]
                color = (250, 250, 250) if piece.color == chess.WHITE else (25, 25, 25)
                outline = (20, 20, 20) if piece.color == chess.WHITE else (230, 230, 230)
                # simple text piece with outline
                surf = self.font_piece.render(glyph, True, color)
                rect = surf.get_rect(center=pos)
                shadow = self.font_piece.render(glyph, True, outline)
                for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    self.screen.blit(shadow, rect.move(dx, dy))
                self.screen.blit(surf, rect)

        # border
        pygame.draw.rect(self.screen, (20, 20, 20), pygame.Rect(left, top, size, size), 3)

    def _draw_piece(self, piece: chess.Piece, square: int, orientation: chess.Color) -> None:
        import pygame

        rect = pygame.Rect(square_to_rect(square, self._board_rect(), orientation))
        glyph = PIECE_LETTERS[(piece.piece_type, piece.color)]
        color = (252, 252, 252) if piece.color == chess.WHITE else (30, 30, 30)
        outline = (25, 25, 25) if piece.color == chess.WHITE else (235, 235, 235)
        surf = self.font_piece.render(glyph, True, color)
        text_rect = surf.get_rect(center=rect.center)
        shadow = self.font_piece.render(glyph, True, outline)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            self.screen.blit(shadow, text_rect.move(dx, dy))
        self.screen.blit(surf, text_rect)

    def _draw_solve(self):

        self.screen.fill(self._color("bg"))
        if self.solve is None:
            self._draw_text("No session.", (40, 40), font=self.font_big)
            return [Button("Back", (40, 100, 120, 40), "back_home")]
        training_set = self.db.get_set(self.solve.set_id)
        puzzle = self.solve.puzzle
        state = self.solve.state
        target = training_set["mastery_target"] if training_set else 1
        status = status_for_state(state, target)
        self._draw_text(f"Solving: {training_set['name'] if training_set else self.solve.set_id}", (40, 20), font=self.font_big)
        meta = "No active puzzle"
        if puzzle:
            meta = f"Puzzle {puzzle['puzzle_id']} | rating {puzzle.get('rating','?')} | themes {', '.join(puzzle.get('themes') or [])}"
        self._draw_text(meta, (40, 62), font=self.font_small, color=self._color("muted"))
        self._draw_board()

        # right panel
        px = 720
        self._draw_panel((700, 100, 540, 650), self._color("panel"))
        self._draw_text("Progress", (px, 120), font=self.font)
        self._draw_text(f"Queue: {status['position']}/{status['queue_total']}   Graduated: {status['graduated']}/{training_set['count'] if training_set else '?'}   Target: {target}", (px, 150), font=self.font_small)
        attempts = len(state.get("attempts") or [])
        solved = sum(1 for a in state.get("attempts") or [] if a.get("solved"))
        failed = attempts - solved
        self._draw_text(f"Attempts: {attempts}  Solved: {solved}  Failed: {failed}", (px, 175), font=self.font_small)
        if puzzle:
            prog = state.get("progress", {}).get(puzzle["puzzle_id"], {})
            self._draw_text(f"Current puzzle streak: {prog.get('correct_streak',0)} / {target}  attempts: {prog.get('attempts',0)}", (px, 200), font=self.font_small)

        # feedback
        fb_color = {"success": self._color("ok"), "error": self._color("err"), "info": self._color("warn")}.get(self.solve.feedback_kind, self._color("text"))
        self._draw_text(self.solve.feedback_title or "Your move", (px, 240), font=self.font, color=fb_color)
        self._draw_wrapped(self.solve.feedback_detail or "Click or drag a piece. Legal destinations are highlighted.", (px, 268), 500, self.font_small, self._color("text"))

        # move list
        self._draw_text("Moves", (px, 360), font=self.font)
        entries = self.solve.move_entries or (move_list_entries(puzzle, state.get("player_moves") or []) if puzzle else [])
        move_text = " ".join(e["san"] for e in entries) if entries else "(none)"
        self._draw_wrapped(move_text, (px, 388), 500, self.font_small, self._color("muted"))

        # solution
        if self.solve.show_solution and puzzle:
            sol = validation.solution_player_moves(puzzle)[self.solve.solution_reveal_from:]
            self._draw_text("Solution (remaining)", (px, 470), font=self.font_small, color=self._color("warn"))
            self._draw_wrapped(" ".join(sol) if sol else "(none)", (px, 495), 500, self.font_small, self._color("warn"))

        # controls
        buttons = [
            Button("Back", (720, 690, 100, 40), "back_home"),
            Button("Stats", (830, 690, 90, 40), "stats"),
            Button("Restart run", (930, 690, 130, 40), f"restart:{self.solve.set_id}"),
        ]
        if self.solve.awaiting_next or mastery.is_complete(state):
            label = "Summary" if mastery.is_complete(state) else "Next puzzle"
            buttons.append(Button(label, (1070, 690, 140, 40), "next"))
        for b in buttons:
            self._draw_button(b)

        # promotion chooser
        if self.solve.pending_promotion and puzzle and state.get("board_fen"):
            self._draw_promotion_overlay()
        self._draw_message()
        return buttons

    def _draw_wrapped(self, text, pos, max_width, font, color):
        words = str(text).split()
        if not words:
            return
        x, y = pos
        line = ""
        for word in words:
            test = (line + " " + word).strip()
            surf = font.render(test, True, color)
            if surf.get_width() > max_width and line:
                self.screen.blit(font.render(line, True, color), (x, y))
                y += font.get_linesize()
                line = word
            else:
                line = test
        if line:
            self.screen.blit(font.render(line, True, color), (x, y))

    def _promotion_rects(self):
        # center overlay
        base_x, base_y = 220, 330
        rects = {}
        for i, piece in enumerate([chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]):
            rects[piece] = (base_x + i * 90, base_y, 80, 80)
        return rects

    def _draw_promotion_overlay(self):
        import pygame

        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(190, 290, 420, 150)
        pygame.draw.rect(self.screen, self._color("panel2"), panel, border_radius=10)
        pygame.draw.rect(self.screen, self._color("accent"), panel, 2, border_radius=10)
        self._draw_text("Choose promotion", (260, 300), font=self.font, center=False)
        rects = self._promotion_rects()
        board = self.current_board()
        color = board.turn if board else chess.WHITE
        labels = {chess.QUEEN: "Q", chess.ROOK: "R", chess.BISHOP: "B", chess.KNIGHT: "N"}
        for piece, rect in rects.items():
            pygame.draw.rect(self.screen, (240, 240, 240), pygame.Rect(rect), border_radius=8)
            glyph = labels[piece].upper() if color == chess.WHITE else labels[piece].lower()
            self._draw_text(glyph, (rect[0] + 40, rect[1] + 40), font=self.font_piece, color=(20, 20, 20), center=True)

    def _draw_summary(self):
        self.screen.fill(self._color("bg"))
        self._draw_text("Session summary", (40, 30), font=self.font_big)
        if not self.summary:
            self._draw_text("No summary available.", (40, 90))
            return [Button("Back", (40, 140, 120, 40), "back_home")]
        summary = self.summary["summary"]
        tset = self.summary.get("training_set") or {}
        lines = [
            f"Collection: {tset.get('name', '')}",
            f"Attempted: {summary.get('puzzles_attempted', 0)}",
            f"Solved: {summary.get('solved', 0)}",
            f"Failed: {summary.get('failed', 0)}",
            f"Accuracy: {summary.get('accuracy', 0.0) * 100:.1f}%",
            f"Duration: {summary.get('duration_ms', 0)} ms",
            f"Graduated puzzles: {len(self.summary.get('graduated') or [])}",
        ]
        y = 100
        for line in lines:
            self._draw_text(line, (40, y), font=self.font)
            y += 34
        buttons = [
            Button("Back to collections", (40, y + 30, 190, 42), "back_home"),
            Button("Run again", (250, y + 30, 140, 42), f"restart:{summary.get('set_id')}") ,
            Button("Open collection", (410, y + 30, 160, 42), f"open:{summary.get('set_id')}") ,
            Button("Stats", (590, y + 30, 100, 42), "stats"),
        ]
        for b in buttons:
            self._draw_button(b)
        self._draw_message()
        return buttons

    def _draw_stats(self):
        import pygame

        self.screen.fill(self._color("bg"))
        self._draw_text("Stats", (40, 20), font=self.font_big)
        snap = self.stats_snapshot or {}
        left = 40
        top = 70 - self.scroll_y
        lines = [
            f"Total puzzles: {snap.get('total_puzzles', 0)}  Attempts: {snap.get('total_attempts', 0)}  Solved: {snap.get('total_solved', 0)}  Accuracy: {snap.get('overall_accuracy', 0.0)*100:.1f}%",
            f"Daily streak: {snap.get('current_daily_streak', 0)} (longest {snap.get('longest_daily_streak', 0)})  Longest solve streak: {snap.get('longest_solve_streak', 0)}",
            f"Best session accuracy: {snap.get('best_session_accuracy', 0.0)*100:.1f}%  Fastest solve: {snap.get('fastest_solve_ms')}",
        ]
        for line in lines:
            self._draw_text(line, (left, top), font=self.font_small)
            top += 28

        self._draw_text("By theme", (left, top + 8), font=self.font)
        top += 40
        for theme, bucket in list((snap.get("by_theme") or {}).items())[:10]:
            self._draw_text(f"{theme}: {bucket['solved']}/{bucket['attempts']} ({bucket['accuracy']*100:.0f}%)", (left, top), font=self.font_small, color=self._color("muted"))
            top += 22
        self._draw_text("By rating", (left + 420, 118 - self.scroll_y), font=self.font)
        ry = 150 - self.scroll_y
        for band, bucket in (snap.get("by_rating_band") or {}).items():
            self._draw_text(f"{band}: {bucket['solved']}/{bucket['attempts']} ({bucket['accuracy']*100:.0f}%)", (left + 420, ry), font=self.font_small, color=self._color("muted"))
            ry += 22

        self._draw_text("Recent sessions", (left + 420, ry + 10), font=self.font)
        ry += 42
        for s in self.stats_sessions[:6]:
            self._draw_text(f"#{s['session_id']} set {s['set_id']} acc {s['accuracy']*100:.0f}% solved {s['solved']}/{s['puzzles_attempted']}", (left + 420, ry), font=self.font_small, color=self._color("muted"))
            ry += 22

        # puzzle history selector
        hy = max(top + 20, ry + 20)
        self._draw_text("Puzzle history (click id)", (left, hy), font=self.font)
        hy += 34
        buttons = [Button("Back", (1120, 20, 100, 36), "back_home")]
        # show practiced puzzles first
        practiced = list(self.history_ids)
        x = left
        y = hy
        for pid in practiced[:30]:
            b = Button(pid, (x, y, 90, 28), f"history:{pid}")
            buttons.append(b)
            x += 96
            if x > 1000:
                x = left
                y += 34
        for b in buttons[1:]:
            # draw small buttons manually
            rect = pygame.Rect(b.rect)
            pygame.draw.rect(self.screen, self._color("panel2"), rect, border_radius=5)
            if self.history_puzzle and self.history_puzzle.get("puzzle_id") == b.action.split(":",1)[1]:
                pygame.draw.rect(self.screen, self._color("accent"), rect, 2, border_radius=5)
            self._draw_text(b.label, rect.center, font=self.font_small, center=True)
        y += 50
        if self.history_puzzle and self.history_record:
            self._draw_text(f"Puzzle {self.history_puzzle['puzzle_id']} rating {self.history_puzzle.get('rating')}", (left, y), font=self.font)
            y += 28
            rec = self.history_record
            self._draw_text(f"Attempts {rec['attempts']} solved {rec['solved']} accuracy {rec['accuracy']*100:.0f}%", (left, y), font=self.font_small, color=self._color("muted"))
            y += 24
            for item in rec.get("history", [])[-8:]:
                self._draw_text(f"{item.get('occurred_at','')} solved={item.get('solved')} ms={item.get('duration_ms')} moves={' '.join(item.get('moves_played') or [])}", (left, y), font=self.font_small, color=self._color("muted"))
                y += 22
        # top back button
        self._draw_button(buttons[0])
        self._draw_message()
        return buttons

    def _draw_message(self):
        if not self.message:
            return
        color = {"error": self._color("err"), "success": self._color("ok"), "info": self._color("warn")}.get(self.message_kind, self._color("text"))
        self._draw_text(self.message, (40, self.height - 34), font=self.font_small, color=color)

    def _draw(self):
        if self.screen_name == "home":
            self._active_buttons = self._draw_home()
            self._active_inputs = []
        elif self.screen_name == "new":
            inputs, buttons = self._draw_new()
            self._active_buttons = buttons
            self._active_inputs = inputs
        elif self.screen_name == "solve":
            self._active_buttons = self._draw_solve()
            self._active_inputs = []
        elif self.screen_name == "summary":
            self._active_buttons = self._draw_summary()
            self._active_inputs = []
        elif self.screen_name == "stats":
            self._active_buttons = self._draw_stats()
            self._active_inputs = []
        else:
            self.screen.fill(self._color("bg"))
            self._active_buttons = [Button("Home", (40, 40, 100, 40), "back_home")]
            self._active_inputs = []

    # ---------------------- events ----------------------
    def _handle_click(self, pos):
        # form focus
        for inp in getattr(self, "_active_inputs", []):
            import pygame

            if pygame.Rect(inp.rect).collidepoint(pos):
                self.form_focus = inp.name
                return
        # promotion overlay
        if self.screen_name == "solve" and self.solve and self.solve.pending_promotion:
            for piece, rect in self._promotion_rects().items():
                import pygame

                if pygame.Rect(rect).collidepoint(pos):
                    frm, to = self.solve.pending_promotion
                    move = chess.Move(frm, to, promotion=piece)
                    self.solve.pending_promotion = None
                    self.play_move(move)
                    return
            # click outside cancels
            self.solve.pending_promotion = None
            return

        button = self._button_hit(getattr(self, "_active_buttons", []), pos)
        if button:
            self._handle_action(button.action)
            return

        # board click
        if self.screen_name == "solve" and self.solve and self.solve.puzzle and self.solve.state.get("board_fen"):
            orientation = board_orientation_for_puzzle(self.solve.puzzle)
            square = square_from_mouse(pos, self._board_rect(), orientation)
            if square is not None:
                # begin drag selection
                board = self.current_board()
                if board:
                    piece = board.piece_at(square)
                    if piece and piece.color == board.turn:
                        self.solve.drag_from = square
                        self.solve.selected_square = square
                        self.solve.drag_pos = pos
                        return
                self.try_select_or_move(square)

    def _handle_mouse_motion(self, pos):
        if self.screen_name == "solve" and self.solve and self.solve.drag_from is not None:
            self.solve.drag_pos = pos

    def _handle_mouse_up(self, pos):
        if self.screen_name != "solve" or self.solve is None or self.solve.drag_from is None:
            return
        board = self.current_board()
        puzzle = self.solve.puzzle
        if not board or not puzzle:
            self.solve.drag_from = None
            self.solve.drag_pos = None
            return
        orientation = board_orientation_for_puzzle(puzzle)
        target = square_from_mouse(pos, self._board_rect(), orientation)
        origin = self.solve.drag_from
        self.solve.drag_from = None
        self.solve.drag_pos = None
        if target is None or target == origin:
            # treat as click selection
            return
        # drag move
        candidates = [m for m in legal_moves_for_square(board, origin) if m.to_square == target]
        if not candidates:
            self.solve.selected_square = origin
            return
        promotions = [m for m in candidates if m.promotion is not None]
        if promotions:
            self.solve.pending_promotion = (origin, target)
            self.solve.selected_square = origin
            return
        self.play_move(candidates[0])

    def _handle_key(self, event):
        import pygame

        if event.key == pygame.K_ESCAPE:
            if self.screen_name == "new" or self.screen_name in ("stats", "summary") or self.screen_name == "solve":
                self.screen_name = "home"
            return
        if self.screen_name == "new":
            if event.key == pygame.K_TAB:
                names = [i.name for i in getattr(self, "_active_inputs", [])]
                if not names:
                    return
                if self.form_focus not in names:
                    self.form_focus = names[0]
                else:
                    idx = (names.index(self.form_focus) + 1) % len(names)
                    self.form_focus = names[idx]
                return
            if event.key == pygame.K_RETURN:
                self.create_collection()
                return
            if self.form_focus:
                if event.key == pygame.K_BACKSPACE:
                    self.new_form[self.form_focus] = self.new_form.get(self.form_focus, "")[:-1]
                elif event.unicode and event.unicode.isprintable() and len(self.new_form.get(self.form_focus, "")) < 80:
                    self.new_form[self.form_focus] = self.new_form.get(self.form_focus, "") + event.unicode
            return
        if (
            self.screen_name == "solve"
            and event.key == pygame.K_RETURN
            and self.solve
            and (self.solve.awaiting_next or mastery.is_complete(self.solve.state))
        ):
            self.advance_after_attempt()

    def _handle_action(self, action: str) -> None:
        if action == "quit":
            self.running = False
        elif action == "new":
            self.screen_name = "new"
            self.set_message("")
        elif action == "stats":
            self.show_stats()
        elif action == "back_home":
            self.refresh_sets()
            self.screen_name = "home"
        elif action == "random_seed":
            self.new_form["seed"] = str(random.randint(0, 999999))
        elif action == "create_set":
            self.create_collection()
        elif action == "next":
            self.advance_after_attempt()
        elif action.startswith("select:"):
            self.selected_set_id = int(action.split(":", 1)[1])
        elif action.startswith("open:"):
            self.open_set(int(action.split(":", 1)[1]))
        elif action.startswith("restart:"):
            self.restart_set(int(action.split(":", 1)[1]))
        elif action.startswith("history:"):
            self.load_history(action.split(":", 1)[1])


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





