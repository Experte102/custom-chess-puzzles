"""HTTP integration tests for the solve loop and session summary (M3.3–M3.4)."""

from __future__ import annotations

import chess
from fastapi.testclient import TestClient

from chess_puzzles.core.validation import player_start_fen
from tests.web.conftest import FIXED_NOW, sequence_clock

SET_FORM = {
    "name": "Fixture set",
    "count": "1",
    "rating_min": "1200",
    "rating_max": "1200",
    "themes": "",
    "seed": "0",
    "mastery_target": "2",
}


def _create_set(client: TestClient, **overrides: str) -> int:
    response = client.post(
        "/sets/new", data={**SET_FORM, **overrides}, follow_redirects=False
    )
    assert response.status_code == 303
    return int(response.headers["location"].rsplit("/", 1)[1])


def _session_id(client: TestClient, set_id: int) -> int:
    assert client.get(f"/sets/{set_id}/solve").status_code == 200
    assert client.portal is not None
    sessions = client.portal.call(client.app.state.db.list_sessions, set_id)
    assert sessions
    return sessions[-1]["session_id"]


def _post_move(client: TestClient, set_id: int, session_id: int, **data: str):
    return client.post(
        f"/sets/{set_id}/solve/move",
        data={"session_id": str(session_id), **data},
    )


def test_solve_view_shows_board_after_lead_in_and_progress(
    web_client: TestClient,
) -> None:
    set_id = _create_set(web_client, mastery_target="3")
    response = web_client.get(f"/sets/{set_id}/solve")

    assert response.status_code == 200
    expected_fen = player_start_fen(
        {
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "moves_uci": ["e2e4", "e7e5", "g1f3", "b8c6"],
        }
    )
    assert f'data-fen="{expected_fen}"' in response.text
    assert "web-line" in response.text
    assert 'data-streak>0</strong>' in response.text
    assert "/ 3" in response.text
    assert 'data-player-color="black"' in response.text
    assert 'data-color="black"' in response.text
    assert "/static/board.js" in response.text
    assert "cdn" not in response.text.lower()


def test_solving_fixture_puzzle_updates_feedback_and_streak(
    web_client: TestClient,
) -> None:
    web_client.app.state.clock = sequence_clock(
        FIXED_NOW, "2026-11-29T12:00:01Z", "2026-11-29T12:00:03Z"
    )
    set_id = _create_set(web_client)
    session_id = _session_id(web_client, set_id)

    first = _post_move(web_client, set_id, session_id, move="e7e5")
    assert first.status_code == 200
    assert 'data-feedback="info"' in first.text
    assert "Correct so far" in first.text
    assert 'data-streak>0</strong>' in first.text
    board = chess.Board(
        "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    )
    board.push_uci("e7e5")
    board.push_uci("g1f3")
    assert f'data-fen="{board.fen()}"' in first.text

    second = _post_move(web_client, set_id, session_id, move="b8c6")
    assert second.status_code == 200
    assert 'data-feedback="success"' in second.text
    assert "Solved!" in second.text
    assert 'data-streak>1</strong>' in second.text

    assert web_client.portal is not None
    attempts = web_client.portal.call(web_client.app.state.db.get_attempts, set_id)
    assert len(attempts) == 1
    assert attempts[0]["solved"] is True
    assert attempts[0]["moves_played"] == ["e7e5", "b8c6"]
    assert attempts[0]["duration_ms"] == 3000
    progress = web_client.portal.call(web_client.app.state.db.get_progress, set_id)
    assert progress[0]["correct_streak"] == 1
    assert progress[0]["graduated"] is False


def test_mistake_reveals_solution_resets_streak_and_requeues(
    web_client: TestClient,
) -> None:
    set_id = _create_set(web_client)
    session_id = _session_id(web_client, set_id)

    failed = _post_move(web_client, set_id, session_id, move="e7e6")
    assert failed.status_code == 200
    assert 'data-feedback="error"' in failed.text
    assert "wrong move" in failed.text.lower()
    assert 'data-solution-uci>e7e5 b8c6</span>' in failed.text
    assert 'data-streak>0</strong>' in failed.text

    assert web_client.portal is not None
    attempts = web_client.portal.call(web_client.app.state.db.get_attempts, set_id)
    assert len(attempts) == 1
    assert attempts[0]["solved"] is False

    first_correct = _post_move(web_client, set_id, session_id, move="e7e5")
    assert "Correct so far" in first_correct.text
    solved = _post_move(web_client, set_id, session_id, move="b8c6")
    assert 'data-streak>1</strong>' in solved.text
    attempts = web_client.portal.call(web_client.app.state.db.get_attempts, set_id)
    assert [attempt["solved"] for attempt in attempts] == [False, True]


def test_mistake_after_partial_line_reveals_only_remaining_move(
    web_client: TestClient,
) -> None:
    set_id = _create_set(web_client)
    session_id = _session_id(web_client, set_id)
    _post_move(web_client, set_id, session_id, move="e7e5")

    failed = _post_move(web_client, set_id, session_id, move="g8f6")
    assert failed.status_code == 200
    assert 'data-solution-uci>b8c6</span>' in failed.text
    assert 'data-streak>0</strong>' in failed.text


def test_text_fallback_accepts_san_moves(web_client: TestClient) -> None:
    set_id = _create_set(web_client)
    session_id = _session_id(web_client, set_id)

    first = _post_move(web_client, set_id, session_id, text_move="e5")
    assert "Correct so far" in first.text
    second = _post_move(web_client, set_id, session_id, text_move="Nc6")
    assert "Solved!" in second.text

    assert web_client.portal is not None
    attempts = web_client.portal.call(web_client.app.state.db.get_attempts, set_id)
    assert attempts[0]["moves_played"] == ["e7e5", "b8c6"]


def test_incomplete_session_is_resumed(web_client: TestClient) -> None:
    set_id = _create_set(web_client)
    session_id = _session_id(web_client, set_id)
    _post_move(web_client, set_id, session_id, move="e7e5")

    resumed = web_client.get(f"/sets/{set_id}/solve")
    assert resumed.status_code == 200
    assert f'data-session-id="{session_id}"' in resumed.text
    assert "Correct so far" not in resumed.text
    board = chess.Board(
        "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    )
    board.push_uci("e7e5")
    board.push_uci("g1f3")
    assert f'data-fen="{board.fen()}"' in resumed.text

    explicit = web_client.get(f"/sets/{set_id}/solve?session_id={session_id}")
    assert explicit.status_code == 200
    assert f'data-session-id="{session_id}"' in explicit.text


def test_summary_page_after_solved_attempt(web_client: TestClient) -> None:
    web_client.app.state.clock = sequence_clock(
        FIXED_NOW, "2026-11-29T12:00:01Z", "2026-11-29T12:00:03Z"
    )
    set_id = _create_set(web_client, mastery_target="1")
    session_id = _session_id(web_client, set_id)
    _post_move(web_client, set_id, session_id, move="e7e5")
    finished = _post_move(web_client, set_id, session_id, move="b8c6")
    assert "View session summary" in finished.text

    summary = web_client.get(f"/sessions/{session_id}/summary")
    assert summary.status_code == 200
    assert 'data-summary="puzzles_attempted">1<' in summary.text
    assert 'data-summary="solved">1<' in summary.text
    assert 'data-summary="failed">0<' in summary.text
    assert 'data-summary="accuracy">100.0%<' in summary.text
    assert 'data-summary="duration_ms">3000 ms<' in summary.text
    assert 'data-graduated' in summary.text
    assert "web-line" in summary.text


def test_unknown_resources_and_missing_move_are_rejected(
    web_client: TestClient,
) -> None:
    assert web_client.get("/sets/999/solve").status_code == 404
    assert web_client.get("/sessions/999/summary").status_code == 404

    set_id = _create_set(web_client)
    missing = web_client.post(
        f"/sets/{set_id}/solve/move", data={"session_id": "1"}
    )
    assert missing.status_code == 404

    session_id = _session_id(web_client, set_id)
    no_move = _post_move(web_client, set_id, session_id)
    assert no_move.status_code == 400
    assert "No move entered" in no_move.text
