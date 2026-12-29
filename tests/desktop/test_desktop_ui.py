"""Event-driven desktop UI tests using the SDL dummy driver."""

from __future__ import annotations

import os
import shutil

import chess
import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"
pygame = pytest.importorskip("pygame")

from chess_puzzles.core import validation
from chess_puzzles.desktop import app as desktop_app
from chess_puzzles.desktop.analysis import AnalysisState
from chess_puzzles.desktop.app import (
    DROPDOWN_FIELD,
    DROPDOWN_ROW_H,
    DesktopApp,
    square_from_mouse,
    square_to_rect,
)
from chess_puzzles.desktop.sprites import PIECE_SYMBOLS, PieceSprites
from chess_puzzles.desktop.widgets import (
    TextEditor,
    ThemeDropdown,
    ThemeOption,
    fit_text,
)


@pytest.fixture(scope="module")
def seeded_db(tmp_path_factory):
    """Import the bundle once; each test works on its own copy."""
    path = tmp_path_factory.mktemp("seed") / "ui.db"
    app = DesktopApp(path)
    app.init_db()
    app.close()
    return path


@pytest.fixture
def app(tmp_path, seeded_db, monkeypatch):
    monkeypatch.setenv("CHESS_PUZZLES_ENGINE", str(tmp_path / "no-engine"))
    app = DesktopApp(shutil.copy(seeded_db, tmp_path / "ui.db"))
    app.init_db()
    app._init_pygame()
    app._draw()
    yield app
    app.close()
    pygame.quit()


def key(app, code, mod=0):
    app._handle_event(pygame.event.Event(pygame.KEYDOWN, key=code, mod=mod, unicode=""))
    app._draw()


def type_text(app, text):
    app._handle_event(pygame.event.Event(pygame.TEXTINPUT, text=text))
    app._draw()


def click(app, pos):
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        app._handle_event(pygame.event.Event(kind, button=1, pos=pos))
    app._draw()


def click_button(app, action):
    button = next(b for b in app._active_buttons if b.action == action)
    click(app, pygame.Rect(button.rect).center)


def start_set(app, count="3"):
    app.new_form.update(count=count, seed="1")
    app.create_collection()
    app._draw()


def wrong_move(app):
    solution = app.solve.puzzle["moves_uci"][1]
    return next(m for m in app.current_board().legal_moves if m.uci() != solution)


def test_key_repeat_enabled_and_held_backspace_deletes(app):
    assert pygame.key.get_repeat()[1] > 0
    click_button(app, "new")
    key(app, pygame.K_END)
    for _ in range(4):  # a held key arrives as repeated KEYDOWN events
        key(app, pygame.K_BACKSPACE)
    assert app.new_form["name"] == "Woodpecker"


def test_text_input_click_selection_and_numeric_filter(app):
    click_button(app, "new")
    type_text(app, "Forks")  # replaces the preselected default
    assert app.new_form["name"] == "Forks"
    x, y, _, h = app._text_rects["name"]
    click(app, (x + 13, y + h // 2))
    type_text(app, "My ")
    assert app.new_form["name"] == "My Forks"
    key(app, pygame.K_TAB)
    type_text(app, "2a5")
    assert app.new_form["count"] == "25"


def test_theme_dropdown_mouse_and_keyboard(app):
    click_button(app, "new")
    click(app, pygame.Rect(DROPDOWN_FIELD).center)
    assert app.theme_dropdown.is_open
    x, y, _, _ = app._dropdown_rects()["list"]
    click(app, (x + 20, y + DROPDOWN_ROW_H // 2))
    assert app.new_form["themes"] == app.theme_dropdown.options[0].slug
    click(app, (x + 20, y + DROPDOWN_ROW_H // 2))
    assert app.new_form["themes"] == ""

    type_text(app, "skew")
    key(app, pygame.K_RETURN)
    assert app.new_form["themes"] == "skewer"
    key(app, pygame.K_ESCAPE)
    assert not app.theme_dropdown.is_open
    assert app.screen_name == "new"

    click_button(app, "create_set")
    assert app.screen_name == "solve"
    assert "skewer" in app.solve.puzzle["themes"]


def test_theme_chip_removes_theme(app):
    app.new_form["themes"] = "fork,pin"
    click_button(app, "new")
    app._draw()
    click_button(app, "theme_remove:fork")
    assert app.new_form["themes"] == "pin"


def test_next_puzzle_shows_its_own_position(app):
    start_set(app)
    app.play_move(wrong_move(app))
    app._draw()
    assert [e["actor"] for e in app.solve.move_entries] == ["opponent", "player"]
    first = app.solve.puzzle["puzzle_id"]
    click_button(app, "next")
    assert app.solve.puzzle["puzzle_id"] != first
    assert app.current_board().fen() == validation.player_start_fen(app.solve.puzzle)


def test_finished_puzzle_cannot_be_submitted_twice(app):
    start_set(app)
    app.play_move(wrong_move(app))
    app.play_move(next(iter(app.current_board().legal_moves)))
    assert len(app.solve.state["attempts"]) == 1


@pytest.mark.parametrize("black", [False, True])
def test_drag_correct_move(app, black):
    start_set(app, "40")
    want = chess.BLACK if black else chess.WHITE
    for _ in range(40):
        solution = chess.Move.from_uci(app.solve.puzzle["moves_uci"][1])
        if app.current_board().turn == want and solution.promotion is None:
            break
        app.play_move(wrong_move(app))
        app.advance_after_attempt()
    rects = [
        pygame.Rect(square_to_rect(s, app._board_rect(), want))
        for s in (solution.from_square, solution.to_square)
    ]
    app._handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rects[0].center))
    app._handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=rects[1].center))
    app._draw()
    app._handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=rects[1].center))
    assert app.solve.feedback_title in ("Solved", "Correct so far")


@pytest.mark.parametrize("orientation", [chess.WHITE, chess.BLACK])
def test_square_mapping_round_trip(orientation):
    board_rect = (40, 110, 640, 640)
    for square in chess.SQUARES:
        x, y, w, h = square_to_rect(square, board_rect, orientation)
        assert square_from_mouse((x + w // 2, y + h // 2), board_rect, orientation) == square


def test_all_sprites_load_with_transparency(app):
    sprites = PieceSprites()
    for color in chess.COLORS:
        for piece_type in PIECE_SYMBOLS:
            surface = sprites.get(piece_type, color, 80)
            assert surface is not None
            assert surface.get_size() == (80, 80)
            assert surface.get_at((0, 0)).a == 0
            assert surface.get_bounding_rect().height > 40


def test_board_highlight_matches_piece_square_for_black(app):
    start_set(app, "40")
    while app.current_board().turn != chess.BLACK:
        app.play_move(wrong_move(app))
        app.advance_after_attempt()
    app.solve.state["last_move_uci"] = None
    square = next(s for s, p in app.current_board().piece_map().items() if p.color == chess.BLACK)
    rect = pygame.Rect(square_to_rect(square, app._board_rect(), chess.BLACK))
    corner = (rect.right - 3, rect.y + 3)
    app._draw()
    before = app.screen.get_at(corner)
    app.solve.selected_square = square
    app._draw()
    assert app.screen.get_at(corner) != before


def test_editor_word_delete_selection_and_limits():
    editor = TextEditor(max_length=12)
    editor.insert("one two three four")
    assert editor.value == "one two thre"
    editor.backspace(word=True)
    assert editor.value == "one two "
    editor.move_home()
    editor.delete(word=True)
    assert editor.value == " two "
    editor.select_all()
    editor.insert("x")
    assert editor.value == "x"


def test_dropdown_keyboard_scroll_stays_in_view():
    options = [ThemeOption(f"t{i}", f"T{i}", 1, "Tactics") for i in range(30)]
    dropdown = ThemeDropdown(options=options)
    dropdown.open()
    dropdown.move_highlight(100, 10)
    assert (dropdown.highlight, dropdown.scroll) == (29, 20)


def test_fit_text_adds_ellipsis():
    assert fit_text("short", 10, len) == "short"
    assert fit_text("much too long", 6, len) == "much…"


def test_delete_collection_asks_then_removes_only_that_set(app):
    for _ in range(2):
        start_set(app)
        app.play_move(wrong_move(app))
    kept, doomed = (entry["spec"]["set_id"] for entry in app.sets)
    key(app, pygame.K_ESCAPE)

    click_button(app, f"delete:{doomed}")
    key(app, pygame.K_ESCAPE)
    assert app.pending_confirm is None
    click_button(app, f"delete:{doomed}")
    click_button(app, "cancel_confirm")
    click_button(app, f"delete:{doomed}")
    click(app, (5, 5))
    assert app.pending_confirm is None
    assert len(app.sets) == 2

    click_button(app, f"delete:{doomed}")
    click_button(app, "confirm")
    assert [entry["spec"]["set_id"] for entry in app.sets] == [kept]
    assert app.selected_set_id == kept
    connection = app.db._require_connection()
    for table in ("attempts", "sessions", "progress"):
        owners = {row[0] for row in connection.execute(f"SELECT set_id FROM {table}")}
        assert owners == {kept}, table
    assert connection.execute("SELECT COUNT(*) FROM session_state").fetchone()[0] == 1
    assert app.db.find_puzzles({"count": 1, "seed": 0})


def test_restart_asks_only_when_there_is_progress_to_lose(app):
    start_set(app)
    set_id = app.solve.set_id
    click_button(app, f"restart:{set_id}")
    assert app.pending_confirm is None

    app.play_move(wrong_move(app))
    app._draw()
    click_button(app, f"restart:{set_id}")
    click_button(app, "cancel_confirm")
    assert len(app.db.get_attempts(set_id)) == 1
    click_button(app, f"restart:{set_id}")
    click_button(app, "confirm")
    assert app.db.get_attempts(set_id) == []
    assert app.screen_name == "solve"


def open_analysis(app):
    start_set(app)
    app.play_move(wrong_move(app))
    app._draw()
    click_button(app, "analyze")
    assert app.screen_name == "analysis"


def test_analysis_only_offered_after_attempt(app):
    start_set(app)
    assert not any(b.action == "analyze" for b in app._active_buttons)
    app._handle_action("analyze")
    assert app.screen_name == "solve"


def test_analysis_steps_through_solution_and_played_moves(app):
    open_analysis(app)
    puzzle = app.solve.puzzle
    assert app.current_board().fen() == validation.player_start_fen(puzzle)
    key(app, pygame.K_END)
    assert app.analysis.index == len(puzzle["moves_uci"])
    key(app, pygame.K_HOME)
    assert app.current_board().fen() == chess.Board(puzzle["fen"]).fen()
    click_button(app, "move:1")
    click_button(app, "line:played")
    key(app, pygame.K_RIGHT)
    assert app.analysis.last_move.uci() == app.solve.state["attempts"][-1]["moves_played"][0]


def test_analysis_moves_for_both_sides_leave_training_untouched(app):
    open_analysis(app)
    attempts = app.db.get_attempts()
    progress = app.db.get_progress(app.solve.set_id)
    for _ in range(2):
        board = app.current_board()
        move = next(m for m in board.legal_moves if m.promotion is None)
        for square in (move.from_square, move.to_square):
            click(app, app._square_center(square, app.analysis.orientation))
        assert app.analysis.last_move == move
    assert app.analysis.index == 3
    assert app.db.get_attempts() == attempts
    assert app.db.get_progress(app.solve.set_id) == progress

    first = app.solve.puzzle["puzzle_id"]
    key(app, pygame.K_ESCAPE)
    assert app.screen_name == "solve"
    assert app.solve.awaiting_next
    click_button(app, "analyze")
    key(app, pygame.K_RETURN)
    assert app.screen_name == "solve"
    assert app.solve.puzzle["puzzle_id"] != first


def test_analysis_promotion_choice(app):
    open_analysis(app)
    app.analysis = AnalysisState("7k/P7/8/8/8/8/8/K7 w - - 0 1", {"solution": []}, chess.WHITE)
    app._draw()
    for square in (chess.A7, chess.A8):
        click(app, app._square_center(square, chess.WHITE))
    assert app.analysis.pending_promotion == (chess.A7, chess.A8)
    click(app, pygame.Rect(app._promotion_rects()[chess.KNIGHT]).center)
    assert app.analysis.last_move == chess.Move.from_uci("a7a8n")


def test_feedback_buttons_open_prefilled_issues(app, monkeypatch):
    opened = []
    monkeypatch.setattr(desktop_app, "open_url", lambda url: opened.append(url) or True)
    click_button(app, "feedback")
    start_set(app)
    assert "report_puzzle" not in [b.action for b in app._active_buttons]
    puzzle_id, move = app.solve.puzzle["puzzle_id"], wrong_move(app)
    app.play_move(move)
    app._draw()
    click_button(app, "report_puzzle")
    assert "template=feedback.yml" in opened[0]
    assert puzzle_id in opened[1]
    assert app.solve.state["attempts"][-1]["moves_played"][-1] in opened[1]
    assert app.solve.awaiting_next


def test_feedback_link_is_copied_when_the_browser_fails(app, monkeypatch):
    copied = []
    monkeypatch.setattr(desktop_app, "open_url", lambda url: False)
    monkeypatch.setattr(desktop_app, "clipboard_put", copied.append)
    click_button(app, "feedback")
    assert "template=feedback.yml" in copied[0]
    assert app.message_kind == "error"
