"""Smoke tests for the web shell, dashboard, and local assets (M3.1)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from chess_puzzles.web.app import create_app


@pytest.fixture(scope="module")
def db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("web_shell") / "puzzles.db"


@pytest.fixture(scope="module")
def client(db_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(db_path=db_path)) as test_client:
        yield test_client


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_startup_initializes_the_database_at_the_requested_path(
    client: TestClient, db_path: Path
) -> None:
    assert db_path.is_file()
    assert client.get("/sets").status_code == 200


def test_dashboard_renders_with_set_count_and_links(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Dashboard" in response.text
    assert "<strong>0</strong> saved sets" in response.text
    assert "/sets/new" in response.text
    assert "/sets" in response.text


def test_new_set_form_renders_every_required_field(client: TestClient) -> None:
    response = client.get("/sets/new")
    assert response.status_code == 200
    for field in (
        "name",
        "count",
        "rating_min",
        "rating_max",
        "themes",
        "seed",
        "mastery_target",
    ):
        assert f'name="{field}"' in response.text


@pytest.mark.parametrize("path", ["/", "/sets/new", "/sets"])
def test_pages_reference_only_local_assets(client: TestClient, path: str) -> None:
    html = client.get(path).text.lower()
    assert "/static/style.css" in html
    assert "cdn" not in html
    assert "https://" not in html
    assert "http://" not in html


def test_static_stylesheet_is_served_locally(client: TestClient) -> None:
    response = client.get("/static/style.css")
    assert response.status_code == 200
    assert "font-family" in response.text
