"""Timed rounds in the desktop app, driven through real pygame events."""

from __future__ import annotations

import chess
import pytest

pytest.importorskip("pygame")

import pygame
from test_desktop_ui import app, click_button, key, seeded_db, wrong_move  # noqa: F401

from chess_puzzles.data.repository import Database
from chess_puzzles.desktop import app as desktop_app


@pytest.fixture
def clock(monkeypatch):
    """Move time by hand; every call returns the current second."""
    now = {"s": 0}
    monkeypatch.setattr(
        desktop_app, "utc_now", lambda: f"2026-12-31T10:{now['s'] // 60:02d}:{now['s'] % 60:02d}Z"
    )
    return now


def start_rounds(app, count="3"):  # noqa: F811
    click_button(app, "new")
    click_button(app, "mode:rounds")
    app.new_form.update(count=count, seed="1")
    click_button(app, "create_set")
    return app.solve.set_id


def solve_puzzle(app, clock, seconds, *, miss=False):  # noqa: F811
    clock["s"] += seconds
    if miss:
        app.play_move(wrong_move(app))
    while not app.solve.awaiting_next:
        turn = len(app.solve.state["player_moves"])
        app.play_move(chess.Move.from_uci(app.solve.puzzle["moves_uci"][2 * turn + 1]))
    app._draw()


def test_rounds_run_through_the_same_puzzles_with_a_halved_target(app, clock):  # noqa: F811
    set_id = start_rounds(app)
    order = list(app.solve.state["queue"])
    for miss in (True, False, False):
        solve_puzzle(app, clock, 40, miss=miss)
        key(app, pygame.K_RETURN)
    assert app.screen_name == "summary"
    assert app.summary["hardest"] == [order[0]]

    click_button(app, f"open:{set_id}")
    state = app.solve.state
    assert (state["round"], state["target_ms"], state["queue"]) == (2, 60_000, order)
    assert state["attempts"] == []


def test_a_round_continues_after_closing_the_app(app, clock):  # noqa: F811
    set_id = start_rounds(app)
    solve_puzzle(app, clock, 10, miss=True)
    app.solve = None
    app.refresh_sets()
    assert app.sets[0]["text"] == "Round 1: 1 of 3 puzzles"
    app.open_set(set_id)
    assert (app.solve.state["round"], app.solve.state["index"]) == (1, 1)


def test_starting_over_repeats_only_the_current_round(app, clock):  # noqa: F811
    set_id = start_rounds(app, "2")
    for _ in range(2):
        solve_puzzle(app, clock, 15)
        key(app, pygame.K_RETURN)
    click_button(app, "back_home")
    assert app.sets[0]["text"] == "Round 1 done in 30.0s, 100% right"

    app.open_set(set_id)
    solve_puzzle(app, clock, 5)
    key(app, pygame.K_ESCAPE)
    click_button(app, f"restart:{set_id}")
    click_button(app, "confirm")
    assert (app.solve.state["round"], app.solve.state["index"]) == (2, 0)
    assert len(app.db.get_attempts(set_id)) == 3


def test_rounds_hide_the_solves_in_a_row_field(app):  # noqa: F811
    click_button(app, "new")
    assert "mastery_target" in app._text_rects
    click_button(app, "mode:rounds")
    assert "mastery_target" not in app._text_rects
    app._focus("count")
    key(app, pygame.K_TAB)
    assert app.form_focus == "rating_min"
    click_button(app, "mode:mastery")
    assert "mastery_target" in app._text_rects


def test_collections_from_older_versions_stay_in_mastery_mode(tmp_path, app):  # noqa: F811
    connection = app.db._require_connection()
    connection.execute("ALTER TABLE sets DROP COLUMN mode")
    connection.execute(
        "INSERT INTO sets (name, themes_any, count, seed, mastery_target, created_at) "
        "VALUES ('Old', '[]', 3, 1, 3, '2026-12-01T10:00:00Z')"
    )
    connection.commit()
    db = Database(app.db_path)
    db.initialize()
    assert [s["mode"] for s in db.list_sets()] == ["mastery"]
    db.close()
