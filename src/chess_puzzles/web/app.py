"""FastAPI application shell, training loop, and review pages."""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs

import chess
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from chess_puzzles.core import mastery, validation
from chess_puzzles.core import stats as stats_core
from chess_puzzles.data.repository import Database

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = Path.home() / ".chess_puzzles" / "puzzles.db"
FORM_DEFAULTS: dict[str, str | int] = {
    "name": "",
    "count": 10,
    "rating_min": "",
    "rating_max": "",
    "themes": "",
    "seed": 0,
    "mastery_target": 3,
}
PIECE_NAMES = {
    "K": "king",
    "Q": "queen",
    "R": "rook",
    "B": "bishop",
    "N": "knight",
    "P": "pawn",
}
UCI_PATTERN = re.compile(r"[a-h][1-8][a-h][1-8][qrbn]?", re.IGNORECASE)
FILE_LABELS = tuple("abcdefgh")
ALL_PUZZLES_COUNT = 10**6

_logging_configured = False


def _utc_now() -> str:
    """Return the current UTC timestamp in the contract's ISO-8601 format."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clock(request: Request) -> str:
    """Use the injected test clock when present, otherwise wall-clock UTC."""
    clock = getattr(request.app.state, "clock", None)
    return clock() if callable(clock) else _utc_now()


def _elapsed_ms(started_at: str | None, finished_at: str) -> int:
    """Return whole milliseconds between two ISO timestamps, never negative."""
    if not started_at:
        return 0
    try:
        start = datetime.fromisoformat(started_at)
        end = datetime.fromisoformat(finished_at)
    except ValueError:
        return 0
    return max(0, int((end - start).total_seconds() * 1000))


def _player_color(fen: str) -> str:
    """Return the side to move; the solve view always shows that side."""
    return "white" if fen.split()[1] == "w" else "black"


def _board_rows(fen: str, last_move_uci: str | None = None) -> list[dict]:
    """Build board squares from the player's perspective, with play hints."""
    board = chess.Board(fen)
    player_color = _player_color(fen)
    ranks = range(8) if player_color == "black" else range(7, -1, -1)
    files = range(7, -1, -1) if player_color == "black" else range(8)

    legal_by_square: dict[int, list[str]] = {}
    promotion_targets: set[int] = set()
    for move in board.legal_moves:
        if board.color_at(move.from_square) == board.turn:
            legal_by_square.setdefault(move.from_square, []).append(move.uci())
            if move.promotion is not None:
                promotion_targets.add(move.to_square)

    last_move = None
    if last_move_uci:
        try:
            candidate = chess.Move.from_uci(last_move_uci)
        except ValueError:
            candidate = None
        if candidate is not None:
            last_move = candidate
    check_square = board.king(board.turn) if board.is_check() else None

    rows = []
    for rank in ranks:
        squares = []
        for file_index in files:
            square = chess.square(file_index, rank)
            piece = board.piece_at(square)
            symbol = piece.symbol() if piece else ""
            moves = legal_by_square.get(square, [])
            squares.append(
                {
                    "name": chess.square_name(square),
                    "sprite": (
                        ("w" if piece.color else "b") + symbol.lower()
                        if piece
                        else ""
                    ),
                    "piece_name": (
                        f"{'white' if piece.color else 'black'} "
                        f"{PIECE_NAMES[symbol.upper()]}"
                        if piece
                        else ""
                    ),
                    "occupied": piece is not None,
                    "color": ("white" if piece.color else "black") if piece else "",
                    "tone": "light" if (file_index + rank) % 2 == 1 else "dark",
                    "moves": moves,
                    "last_move": bool(
                        last_move
                        and square in (last_move.from_square, last_move.to_square)
                    ),
                    "in_check": square == check_square,
                    "promotion": square in promotion_targets
                    or any(len(uci) == 5 for uci in moves),
                }
            )
        rows.append({"rank": rank + 1, "squares": squares})
    return rows


def _move_list(
    puzzle: Mapping,
    player_moves: list[str],
    *,
    replies_after: int | None = None,
    text_tail: str | None = None,
) -> list[dict]:
    """Return SAN entries for the line played, marking the most recent move."""
    board = chess.Board(puzzle["fen"])
    line = list(puzzle["moves_uci"])
    entries: list[dict] = []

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
    if text_tail:
        entries.append({"san": text_tail, "uci": "", "actor": "player"})
    if entries:
        entries[-1]["latest"] = True
    return entries


def _parse_move(raw: str, fen: str) -> chess.Move | None:
    """Accept UCI or SAN text against the board the player currently sees."""
    candidate = raw.strip()
    if not candidate:
        return None
    board = chess.Board(fen)
    try:
        if UCI_PATTERN.fullmatch(candidate):
            move = chess.Move.from_uci(candidate.lower())
        else:
            move = board.parse_san(candidate)
    except (ValueError, chess.InvalidMoveError):
        return None
    return move if move in board.legal_moves else None


def _position_after_correct_moves(puzzle: Mapping, correct_moves: int) -> chess.Board:
    """Replay correct player moves and the stored automatic opponent replies."""
    line = list(puzzle["moves_uci"])
    board = chess.Board(puzzle["fen"])
    board.push_uci(line[0])
    for turn in range(correct_moves):
        board.push_uci(line[2 * turn + 1])
        reply = 2 * turn + 2
        if reply < len(line):
            board.push_uci(line[reply])
    return board


def _solution_san(puzzle: Mapping) -> list[str]:
    """Return the stored line in SAN for readable feedback."""
    board = chess.Board(puzzle["fen"])
    result = []
    for uci in puzzle["moves_uci"]:
        move = chess.Move.from_uci(uci)
        result.append(board.san(move))
        board.push(move)
    return result


def _all_puzzles(db: Database) -> dict[str, dict]:
    """Return every stored puzzle, keyed by ID, for stats aggregation."""
    records = db.find_puzzles({"count": ALL_PUZZLES_COUNT, "seed": 0})
    return {record["puzzle_id"]: record for record in records}


def _active_puzzle(db: Database, state: Mapping) -> dict | None:
    """Return the puzzle at the session's current queue position."""
    if mastery.is_complete(state):
        return None
    puzzle_id = state["queue"][int(state.get("index", 0))]
    return db.get_puzzle(puzzle_id)


def _prepare_state(db: Database, state: dict) -> dict | None:
    """Fill in derived display fields for an active session state."""
    puzzle = _active_puzzle(db, state)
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


def _configure_logging() -> None:
    """Configure the root logger once, when the application starts."""
    global _logging_configured
    if _logging_configured:
        return
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("chess_puzzles").setLevel(logging.INFO)
    _logging_configured = True


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open and initialize the local database for the application lifetime."""
    _configure_logging()
    database = Database(app.state.db_path)
    database.initialize()
    app.state.db = database
    logger.info("Web app ready with database at %s", database.db_path)
    try:
        yield
    finally:
        database.close()


def _required_int(form: Mapping[str, str], field: str) -> int:
    raw = (form.get(field) or "").strip()
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc


def _optional_int(form: Mapping[str, str], field: str) -> int | None:
    raw = (form.get(field) or "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc


def _form_values(body: bytes) -> dict[str, str]:
    """Parse a standard urlencoded form without extra dependencies."""
    parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True)
    return {key: values[-1] for key, values in parsed.items()}


def _set_spec(form: Mapping[str, str]) -> dict:
    """Validate a submitted form and return a TrainingSet-shaped dict."""
    count = _required_int(form, "count")
    if count < 1:
        raise ValueError("count must be at least 1")
    mastery_target = _required_int(form, "mastery_target")
    if mastery_target < 1:
        raise ValueError("mastery target must be at least 1")
    seed = _required_int(form, "seed")
    rating_min = _optional_int(form, "rating_min")
    rating_max = _optional_int(form, "rating_max")
    if (
        rating_min is not None
        and rating_max is not None
        and rating_min > rating_max
    ):
        raise ValueError("rating minimum must not exceed rating maximum")

    themes = (
        token
        for token in re.split(r"[,\s]+", (form.get("themes") or "").strip())
        if token
    )
    return {
        "name": (form.get("name") or "").strip() or "Untitled set",
        "rating_min": rating_min,
        "rating_max": rating_max,
        "themes_any": list(dict.fromkeys(themes)),
        "count": count,
        "seed": seed,
        "mastery_target": mastery_target,
    }


def create_app(db_path: Path | None = None) -> FastAPI:
    """Build the FastAPI app; the database is initialized at startup."""
    app = FastAPI(title="Chess Puzzles", lifespan=lifespan)
    app.state.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH

    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")
    app.mount(
        "/static",
        StaticFiles(directory=PACKAGE_DIR / "static"),
        name="static",
    )

    def database(request: Request) -> Database:
        return request.app.state.db

    def render(
        request: Request,
        name: str,
        context: dict,
        status_code: int = 200,
    ) -> Response:
        return templates.TemplateResponse(
            request=request,
            name=name,
            context=context,
            status_code=status_code,
        )

    def solve_page(
        request: Request,
        training_set: dict,
        state: dict,
        *,
        feedback: dict | None = None,
        show_solution: bool = False,
        reveal_from: int = 0,
        move_list: list[dict] | None = None,
        status_code: int = 200,
    ) -> Response:
        puzzle = _prepare_state(database(request), state)
        progress = {}
        solution_uci: list[str] = []
        solution_san: list[str] = []
        if puzzle is not None:
            progress = state.get("progress", {}).get(puzzle["puzzle_id"], {})
            solution_uci = validation.solution_player_moves(puzzle)[reveal_from:]
            solution_san = [
                value
                for index, value in enumerate(_solution_san(puzzle))
                if index % 2 == 1 and index // 2 >= reveal_from
            ]
            if move_list is None:
                move_list = _move_list(puzzle, state.get("player_moves") or [])
        fen = state.get("board_fen")
        player_color = _player_color(fen) if fen else "white"
        display_labels = (
            FILE_LABELS if player_color == "white" else tuple(reversed(FILE_LABELS))
        )
        return render(
            request,
            "solve.html",
            {
                "training_set": training_set,
                "session_id": state.get("session_id"),
                "state": state,
                "puzzle": puzzle,
                "fen": fen,
                "board_rows": (
                    _board_rows(fen, state.get("last_move_uci")) if fen else []
                ),
                "file_labels": FILE_LABELS,
                "display_file_labels": display_labels,
                "player_color": player_color,
                "last_move_uci": state.get("last_move_uci"),
                "move_list": move_list or [],
                "progress": progress,
                "target": training_set["mastery_target"],
                "move_count": len(state.get("player_moves") or []),
                "feedback": feedback,
                "show_solution": show_solution,
                "solution_uci": solution_uci,
                "solution_san": solution_san,
                "complete": mastery.is_complete(state),
                "graduated": [
                    item
                    for item in state.get("progress", {}).values()
                    if item.get("graduated")
                ],
            },
            status_code=status_code,
        )

    # Database connections are opened in the lifespan thread, so routes are
    # async to keep every repository call on that same thread.
    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    async def dashboard(request: Request) -> Response:
        sets = database(request).list_sets()
        return render(
            request,
            "dashboard.html",
            {"set_count": len(sets), "latest_sets": sets[:3]},
        )

    @app.get("/sets/new", response_class=HTMLResponse)
    async def new_set_form(request: Request) -> Response:
        return render(
            request,
            "set_form.html",
            {"error": None, "values": FORM_DEFAULTS, "defaults": FORM_DEFAULTS},
        )

    @app.post("/sets/new")
    async def create_set(request: Request) -> Response:
        form = _form_values(await request.body())
        try:
            spec = _set_spec(form)
        except ValueError as exc:
            return render(
                request,
                "set_form.html",
                {
                    "error": str(exc),
                    "values": form,
                    "defaults": FORM_DEFAULTS,
                },
                status_code=400,
            )
        saved = database(request).save_set(spec)
        logger.info("Created set %s (%s)", saved["set_id"], saved["name"])
        return RedirectResponse(
            url=request.url_for("set_detail", set_id=saved["set_id"]),
            status_code=303,
        )

    @app.get("/sets", response_class=HTMLResponse)
    async def list_sets(request: Request) -> Response:
        db = database(request)
        entries = []
        for training_set in db.list_sets():
            progress = db.get_progress(training_set["set_id"])
            entries.append(
                {
                    "spec": training_set,
                    "graduated": sum(1 for item in progress if item["graduated"]),
                    "progressed": len(progress),
                }
            )
        return render(request, "set_list.html", {"entries": entries})

    @app.get("/sets/{set_id}", response_class=HTMLResponse)
    async def set_detail(request: Request, set_id: int) -> Response:
        db = database(request)
        training_set = db.get_set(set_id)
        if training_set is None:
            raise HTTPException(status_code=404, detail="Set not found")
        progress = db.get_progress(set_id)
        return render(
            request,
            "set_detail.html",
            {
                "training_set": training_set,
                "progress": progress,
                "graduated_count": sum(1 for item in progress if item["graduated"]),
                "sessions": db.list_sessions(set_id),
            },
        )

    @app.get("/sets/{set_id}/solve", response_class=HTMLResponse)
    async def solve_set(
        request: Request, set_id: int, session_id: int | None = None
    ) -> Response:
        db = database(request)
        training_set = db.get_set(set_id)
        if training_set is None:
            raise HTTPException(status_code=404, detail="Set not found")

        state: dict | None = None
        if session_id is not None:
            state = db.load_session_state(session_id)
            if state is None or int(state.get("set_id", -1)) != set_id:
                raise HTTPException(status_code=404, detail="Session not found")
        else:
            for session in reversed(db.list_sessions(set_id)):
                candidate = db.load_session_state(session["session_id"])
                if candidate is not None and not mastery.is_complete(candidate):
                    state = candidate
                    break

        if state is None:
            now = _clock(request)
            puzzles = db.find_puzzles(training_set)
            prior = {item["puzzle_id"]: item for item in db.get_progress(set_id)}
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
            summary["session_id"] = None  # let the repository assign a real ID
            saved = db.save_session(summary)
            state["session_id"] = saved["session_id"]
            db.save_session_state(saved["session_id"], state)
            logger.info(
                "Started session %s for set %s with %s queued puzzles",
                saved["session_id"],
                set_id,
                len(state["queue"]),
            )
        return solve_page(request, training_set, state)

    @app.post("/sets/{set_id}/solve/move", response_class=HTMLResponse)
    async def submit_move(request: Request, set_id: int) -> Response:
        db = database(request)
        training_set = db.get_set(set_id)
        if training_set is None:
            raise HTTPException(status_code=404, detail="Set not found")
        form = _form_values(await request.body())
        session_id = _optional_int(form, "session_id")
        if session_id is None:
            raise HTTPException(status_code=400, detail="session_id is required")
        state = db.load_session_state(session_id)
        if state is None or int(state.get("set_id", -1)) != set_id:
            raise HTTPException(status_code=404, detail="Session not found")
        if mastery.is_complete(state):
            return solve_page(
                request,
                training_set,
                state,
                feedback={
                    "kind": "info",
                    "title": "Session complete",
                    "detail": "Open the summary to review your results.",
                },
            )

        puzzle = _active_puzzle(db, state)
        if puzzle is None:
            raise HTTPException(status_code=404, detail="Puzzle not found")
        _prepare_state(db, state)
        assert state["board_fen"] is not None
        raw = (form.get("move") or "").strip() or (form.get("text_move") or "").strip()
        if not raw:
            return solve_page(
                request,
                training_set,
                state,
                feedback={
                    "kind": "error",
                    "title": "No move entered",
                    "detail": "Click a piece then a destination, or type a move.",
                },
                status_code=400,
            )

        now = _clock(request)
        state["last_move_at"] = now
        move = _parse_move(raw, state["board_fen"])
        partial_moves = list(state.get("player_moves") or [])
        player_moves = list(partial_moves)
        if move is None:
            player_moves.append(raw)
            result = {
                "solved": False,
                "reason": validation.REASON_ILLEGAL_MOVE,
            }
        else:
            player_moves.append(move.uci())
            result = validation.evaluate_attempt(puzzle, player_moves)

        if result["reason"] == validation.REASON_INCOMPLETE:
            state["player_moves"] = player_moves
            state["board_fen"] = _position_after_correct_moves(
                puzzle, len(player_moves)
            ).fen()
            reply_index = 2 * len(player_moves)
            line = list(puzzle["moves_uci"])
            state["last_move_uci"] = (
                line[reply_index]
                if reply_index < len(line)
                else player_moves[-1]
            )
            db.save_session_state(session_id, state)
            return solve_page(
                request,
                training_set,
                state,
                feedback={
                    "kind": "info",
                    "title": "Correct so far",
                    "detail": "The opponent replied automatically. Play your next move.",
                },
            )

        solved = bool(result["solved"])
        duration_ms = _elapsed_ms(
            state.get("attempt_started_at") or state.get("started_at"), now
        )
        next_state = mastery.submit_attempt(
            state,
            puzzle["puzzle_id"],
            solved,
            player_moves,
            duration_ms,
            now,
        )
        next_state["player_moves"] = []
        next_state["attempt_started_at"] = now
        next_state["board_fen"] = None
        for item in next_state.get("progress", {}).values():
            db.save_progress(item)
        db.save_attempt(next_state["attempts"][-1])
        summary = mastery.session_summary(next_state)
        db.save_session({**summary, "session_id": session_id})
        db.save_session_state(session_id, next_state)
        logger.info(
            "Recorded attempt session=%s puzzle=%s solved=%s",
            session_id,
            puzzle["puzzle_id"],
            solved,
        )

        attempted_moves = list(partial_moves)
        text_tail = None
        if move is not None:
            attempted_moves.append(move.uci())
        else:
            text_tail = raw
        played_line = _move_list(
            puzzle,
            attempted_moves,
            replies_after=len(partial_moves),
            text_tail=text_tail,
        )

        if solved:
            feedback = {
                "kind": "success",
                "title": "Solved!",
                "detail": f"You played {', '.join(player_moves)}.",
            }
        else:
            feedback = {
                "kind": "error",
                "title": "Not quite",
                "detail": str(result["reason"]).replace("_", " ").capitalize()
                + ". The remaining solution is shown below.",
            }
        return solve_page(
            request,
            training_set,
            next_state,
            feedback=feedback,
            show_solution=not solved,
            reveal_from=min(
                len(partial_moves), len(validation.solution_player_moves(puzzle))
            ),
            move_list=played_line,
        )

    @app.get("/sessions/{session_id}/summary", response_class=HTMLResponse)
    async def session_summary_page(request: Request, session_id: int) -> Response:
        db = database(request)
        state = db.load_session_state(session_id)
        if state is None:
            raise HTTPException(status_code=404, detail="Session not found")
        summary = mastery.session_summary(state)
        saved = db.get_session(session_id)
        return render(
            request,
            "session_summary.html",
            {
                "summary": summary,
                "session": saved,
                "graduated": [
                    item
                    for item in state.get("progress", {}).values()
                    if item.get("graduated")
                ],
                "training_set": db.get_set(int(state.get("set_id", 0))),
            },
        )

    @app.get("/stats", response_class=HTMLResponse)
    async def stats_dashboard(request: Request) -> Response:
        db = database(request)
        puzzle_map = _all_puzzles(db)
        sessions = db.list_sessions()
        snapshot = stats_core.build_stats(
            puzzle_map, db.get_attempts(), sessions, _clock(request)
        )
        return render(
            request,
            "stats.html",
            {
                "stats": snapshot,
                "sessions": sessions,
                "puzzles": [puzzle_map[key] for key in sorted(puzzle_map)],
            },
        )

    @app.get("/stats/puzzles/{puzzle_id}", response_class=HTMLResponse)
    async def puzzle_history(request: Request, puzzle_id: str) -> Response:
        db = database(request)
        puzzle = db.get_puzzle(puzzle_id)
        if puzzle is None:
            raise HTTPException(status_code=404, detail="Puzzle not found")
        history = stats_core.per_puzzle_history(
            db.get_attempts(), {puzzle_id: puzzle}
        )[puzzle_id]
        return render(
            request,
            "puzzle_history.html",
            {
                "puzzle": puzzle,
                "history": history,
                "solution_san": _solution_san(puzzle),
            },
        )

    return app
