"""HTTP integration tests for set creation, listing, and progress (M3.2)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from chess_puzzles.web.app import create_app

VALID_FORM = {
    "name": "Endgame drills",
    "count": "5",
    "rating_min": "1200",
    "rating_max": "1800",
    "themes": "fork, pin fork",
    "seed": "42",
    "mastery_target": "3",
}


@pytest.fixture(scope="module")
def db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("web_sets") / "puzzles.db"


@pytest.fixture(scope="module")
def client(db_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(db_path=db_path)) as test_client:
        yield test_client


def _get_set(client: TestClient, set_id: int) -> dict | None:
    assert client.portal is not None
    return client.portal.call(client.app.state.db.get_set, set_id)


def _list_sets(client: TestClient) -> list[dict]:
    assert client.portal is not None
    return client.portal.call(client.app.state.db.list_sets)


def _save_progress(client: TestClient, progress: dict) -> None:
    assert client.portal is not None
    client.portal.call(client.app.state.db.save_progress, progress)


def _post_set(client: TestClient, **overrides: str) -> int:
    form = {**VALID_FORM, **overrides}
    response = client.post("/sets/new", data=form, follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert "/sets/" in location
    return int(location.rsplit("/", 1)[1])


def test_created_set_appears_in_list_and_detail(client: TestClient) -> None:
    set_id = _post_set(client, name="Tactics mix")

    saved = _get_set(client, set_id)
    assert saved is not None
    assert saved["set_id"] == set_id
    assert saved["name"] == "Tactics mix"
    assert saved["rating_min"] == 1200
    assert saved["rating_max"] == 1800
    assert saved["themes_any"] == ["fork", "pin"]
    assert saved["count"] == 5
    assert saved["seed"] == 42
    assert saved["mastery_target"] == 3
    assert saved["created_at"]

    detail = client.get(f"/sets/{set_id}")
    assert detail.status_code == 200
    assert "Tactics mix" in detail.text
    assert "1200" in detail.text and "1800" in detail.text
    assert "fork, pin" in detail.text
    assert "3</dd>" in detail.text

    listing = client.get("/sets")
    assert listing.status_code == 200
    assert "Tactics mix" in listing.text
    assert "/sets/1" in listing.text


def test_optional_fields_get_safe_defaults(client: TestClient) -> None:
    set_id = _post_set(
        client,
        name="",
        rating_min="",
        rating_max="",
        themes="",
    )
    saved = _get_set(client, set_id)
    assert saved is not None
    assert saved["name"] == "Untitled set"
    assert saved["rating_min"] is None
    assert saved["rating_max"] is None
    assert saved["themes_any"] == []


def test_progress_is_shown_on_detail_and_list(client: TestClient) -> None:
    set_id = _post_set(client, name="Progress set")
    _save_progress(
        client,
        {
            "puzzle_id": "puzzle-1",
            "set_id": set_id,
            "correct_streak": 3,
            "graduated": True,
            "attempts": 4,
            "last_attempt_at": "2026-11-29T12:05:00Z",
        },
    )

    detail = client.get(f"/sets/{set_id}")
    assert detail.status_code == 200
    assert "puzzle-1" in detail.text
    assert "3 / 3" in detail.text
    assert "2026-11-29T12:05:00Z" in detail.text
    assert "1</strong> of 1 recorded puzzles graduated" in detail.text

    listing = client.get("/sets")
    assert "1/1 graduated" in listing.text


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"count": "0"}, "count must be at least 1"),
        ({"count": "abc"}, "count must be an integer"),
        ({"mastery_target": "0"}, "mastery target must be at least 1"),
        ({"mastery_target": "abc"}, "mastery_target must be an integer"),
        ({"seed": "not-a-number"}, "seed must be an integer"),
        ({"rating_min": "abc"}, "rating_min must be an integer"),
        ({"rating_max": "abc"}, "rating_max must be an integer"),
        (
            {"rating_min": "1800", "rating_max": "1200"},
            "rating minimum must not exceed rating maximum",
        ),
    ],
)
def test_invalid_form_input_is_rejected_without_saving(
    client: TestClient, overrides: dict[str, str], message: str
) -> None:
    before = _list_sets(client)
    response = client.post("/sets/new", data={**VALID_FORM, **overrides})
    assert response.status_code == 400
    assert message in response.text
    assert _list_sets(client) == before


def test_unknown_set_returns_404(client: TestClient) -> None:
    assert client.get("/sets/999999").status_code == 404
