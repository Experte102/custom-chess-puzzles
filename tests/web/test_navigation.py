"""HTTP tests for navigation, bounded stats review, and next actions (M5.5)."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from chess_puzzles.web import app as app_module

SET_FORM = {
    "name": "Navigation set",
    "count": "1",
    "rating_min": "",
    "rating_max": "",
    "themes": "",
    "seed": "7",
    "mastery_target": "1",
}


def _create_set_and_session(client: TestClient) -> tuple[int, int]:
    created = client.post("/sets/new", data=SET_FORM, follow_redirects=False)
    assert created.status_code == 303
    set_id = int(created.headers["location"].rsplit("/", 1)[1])
    assert client.get(f"/sets/{set_id}/solve").status_code == 200
    assert client.portal is not None
    sessions = client.portal.call(client.app.state.db.list_sessions, set_id)
    assert sessions
    return set_id, sessions[-1]["session_id"]


def test_main_navigation_includes_stats(web_client: TestClient) -> None:
    response = web_client.get("/")
    assert response.status_code == 200
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", response.text, re.DOTALL)
    assert nav is not None
    for path in ("/", "/sets", "/sets/new", "/stats"):
        assert f'href="{path}"' in nav.group(1)
    assert ">Stats</a>" in nav.group(1)
    assert 'href="/static/review.css"' in response.text


def test_stats_page_shows_bounded_filterable_puzzle_list(
    web_client: TestClient, monkeypatch
) -> None:
    def fake_all_puzzles(db: object) -> dict[str, dict]:
        return {
            f"puzzle-{index:04d}": {
                "puzzle_id": f"puzzle-{index:04d}",
                "fen": "",
                "moves_uci": [],
                "rating": 1000 + index % 1000,
                "themes": ["fork"] if index % 2 else [],
            }
            for index in range(5000)
        }

    monkeypatch.setattr(app_module, "_all_puzzles", fake_all_puzzles)
    response = web_client.get("/stats")
    assert response.status_code == 200
    html = response.text

    links = re.findall(r'href="/stats/puzzles/', html)
    assert 0 < len(links) < 100
    assert 'data-stat="total_puzzles">5000<' in html
    assert 'data-puzzle-filter' in html
    assert '<label for="puzzle-filter">Filter visible puzzles</label>' in html
    assert 'data-puzzle-list' in html
    assert '/static/review.css' in html
    assert "cdn" not in html.lower()


def test_set_and_summary_pages_offer_next_actions(web_client: TestClient) -> None:
    set_id, session_id = _create_set_and_session(web_client)

    detail = web_client.get(f"/sets/{set_id}")
    assert detail.status_code == 200
    assert f'href="/sets/{set_id}/solve"' in detail.text
    assert f'href="/sessions/{session_id}/summary"' in detail.text
    assert 'href="/sets"' in detail.text
    assert 'href="/stats"' in detail.text
    assert 'href="/static/review.css"' in detail.text

    summary = web_client.get(f"/sessions/{session_id}/summary")
    assert summary.status_code == 200
    assert f'href="/sets/{set_id}/solve?session_id={session_id}"' in summary.text
    assert f'href="/sets/{set_id}/solve"' in summary.text
    assert f'href="/sets/{set_id}"' in summary.text
    assert 'href="/sets"' in summary.text
    assert 'href="/stats"' in summary.text
    assert 'data-summary="puzzles_attempted"' in summary.text
    assert "/static/review.css" in summary.text
