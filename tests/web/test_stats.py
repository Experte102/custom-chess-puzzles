"""HTTP integration tests for the stats dashboard and puzzle history (M3.5)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.web.conftest import FIXED_NOW


def _save_attempt(
    client: TestClient,
    puzzle_id: str,
    solved: bool,
    occurred_at: str,
    duration_ms: int,
    moves_played: list[str] | None = None,
) -> None:
    assert client.portal is not None
    client.portal.call(
        client.app.state.db.save_attempt,
        {
            "attempt_id": None,
            "set_id": 1,
            "session_id": 1,
            "puzzle_id": puzzle_id,
            "solved": solved,
            "moves_played": moves_played or ["e2e4"],
            "duration_ms": duration_ms,
            "occurred_at": occurred_at,
        },
    )


def _seed_records(client: TestClient) -> None:
    assert client.portal is not None
    _save_attempt(client, "web-low", True, "2026-11-27T10:00:00Z", 1000)
    _save_attempt(
        client,
        "web-line",
        False,
        "2026-11-28T10:00:00Z",
        2000,
        ["e7e5"],
    )
    _save_attempt(client, "web-mid", True, "2026-11-29T10:00:00Z", 3000)
    _save_attempt(client, "web-high", True, "2026-11-29T11:00:00Z", 4000)
    _save_attempt(client, "web-mate", True, "2026-11-29T12:00:00Z", 5000)
    client.portal.call(
        client.app.state.db.save_session,
        {
            "session_id": 1,
            "set_id": 1,
            "started_at": "2026-11-29T09:00:00Z",
            "finished_at": "2026-11-29T10:00:00Z",
            "puzzles_attempted": 3,
            "solved": 3,
            "failed": 0,
            "accuracy": 1.0,
            "duration_ms": 9000,
        },
    )


def test_stats_page_renders_every_snapshot_field(
    web_client: TestClient,
) -> None:
    web_client.app.state.clock = lambda: FIXED_NOW
    _seed_records(web_client)

    response = web_client.get("/stats")
    assert response.status_code == 200
    html = response.text

    assert 'data-stat="total_puzzles">5<' in html
    assert 'data-stat="total_attempts">5<' in html
    assert 'data-stat="total_solved">4<' in html
    assert 'data-stat="overall_accuracy">80.0%<' in html
    assert 'data-stat="current_daily_streak">3<' in html
    assert 'data-stat="longest_daily_streak">3<' in html
    assert 'data-stat="longest_solve_streak">3<' in html
    assert 'data-stat="best_session_accuracy">100.0%<' in html
    assert 'data-stat="fastest_solve_ms">1000 ms<' in html

    assert 'data-band="0-1199"' in html
    assert 'data-band="1200-1599"' in html
    assert 'data-band="1600-1999"' in html
    assert 'data-band="2000+"' in html
    assert 'data-theme="fork"' in html
    assert 'data-theme="mateInOne"' in html
    assert 'data-theme="pin"' in html
    assert 'data-session="1"' in html
    assert "web-line" in html
    assert "/stats/puzzles/web-line" in html
    assert "cdn" not in html.lower()


def test_puzzle_history_page_shows_seeded_attempts(web_client: TestClient) -> None:
    _seed_records(web_client)

    response = web_client.get("/stats/puzzles/web-line")
    assert response.status_code == 200
    html = response.text

    assert 'data-puzzle-rating>1200<' in html
    assert 'data-history="attempts">1<' in html
    assert 'data-history="solved">0<' in html
    assert 'data-history="accuracy">0.0%<' in html
    assert "2026-11-28T10:00:00Z" in html
    assert "e7e5" in html
    assert "2000 ms" in html
    assert "/stats" in html


def test_unknown_puzzle_returns_404(web_client: TestClient) -> None:
    assert web_client.get("/stats/puzzles/not-a-puzzle").status_code == 404
