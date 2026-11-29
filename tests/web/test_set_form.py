"""HTTP tests for the set builder UX (M5.4)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from chess_puzzles.data.bundle import iter_bundle_puzzles
from chess_puzzles.web.app import create_app

# Advertised in set_form.html; must exist in the committed bundle.
ADVERTISED_THEMES = [
    "fork",
    "pin",
    "skewer",
    "discoveredAttack",
    "discoveredCheck",
    "mate",
    "mateIn1",
    "mateIn2",
    "advantage",
    "crushing",
    "endgame",
    "middlegame",
    "sacrifice",
    "deflection",
    "attraction",
    "advancedPawn",
    "promotion",
    "zugzwang",
    "intermezzo",
    "quietMove",
    "hangingPiece",
    "backRankMate",
    "kingsideAttack",
    "queensideAttack",
]


def _bundle_theme_names() -> set[str]:
    themes: set[str] = set()
    for puzzle in iter_bundle_puzzles():
        themes.update(puzzle.get("themes", []))
    return themes


def test_advertised_theme_options_exist_in_real_bundle() -> None:
    bundle_themes = _bundle_theme_names()
    missing = [theme for theme in ADVERTISED_THEMES if theme not in bundle_themes]
    assert not missing, f"Advertised themes missing from committed bundle: {missing}"


def test_set_form_renders_controls_and_theme_options(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / "puzzles.db")) as client:
        response = client.get("/sets/new")

    assert response.status_code == 200
    html = response.text
    for field in (
        "name",
        "count",
        "rating_min",
        "rating_max",
        "themes",
        "seed",
        "mastery_target",
    ):
        assert f'name="{field}"' in html

    # Theme checkboxes are sourced from real bundled themes.
    for theme in ADVERTISED_THEMES:
        assert 'data-theme-checkbox' in html
        assert f'value="{theme}"' in html

    # Presets and accessibility/fallback hooks.
    assert 'data-preset-count="10"' in html
    assert 'data-preset-count="25"' in html
    assert 'data-preset-count="50"' in html
    assert 'data-preset-count="100"' in html
    assert 'data-rating-min="" data-rating-max="1199"' in html
    assert 'data-rating-min="1200" data-rating-max="1599"' in html
    assert 'data-rating-min="1600" data-rating-max="1999"' in html
    assert 'data-rating-min="2000" data-rating-max=""' in html
    assert 'data-preset-mastery="1"' in html
    assert 'data-preset-mastery="5"' in html
    assert "data-random-seed" in html
    assert "<noscript>" in html
    assert 'id="themes-fallback"' in html
    assert "/static/set_form.css" in html
    assert "/static/set_form.js" in html


def test_valid_checkbox_based_submission_creates_expected_set(tmp_path: Path) -> None:
    # Simulates the hidden themes field populated by local JS from checked boxes.
    form = {
        "name": "Checkbox tactics",
        "count": "25",
        "rating_min": "1200",
        "rating_max": "1599",
        "themes": "fork, pin, mateIn1",
        "seed": "12345",
        "mastery_target": "2",
    }

    with TestClient(create_app(db_path=tmp_path / "puzzles.db")) as client:
        response = client.post("/sets/new", data=form, follow_redirects=False)
        assert response.status_code == 303
        location = response.headers["location"]
        assert "/sets/" in location
        set_id = int(location.rsplit("/", 1)[1])

        assert client.portal is not None
        saved = client.portal.call(client.app.state.db.get_set, set_id)
        detail = client.get(f"/sets/{set_id}")

    assert saved is not None
    assert saved["name"] == "Checkbox tactics"
    assert saved["count"] == 25
    assert saved["rating_min"] == 1200
    assert saved["rating_max"] == 1599
    assert saved["themes_any"] == ["fork", "pin", "mateIn1"]
    assert saved["seed"] == 12345
    assert saved["mastery_target"] == 2
    assert detail.status_code == 200
    assert "Checkbox tactics" in detail.text
    assert "fork, pin, mateIn1" in detail.text


def test_invalid_numeric_input_returns_clear_error(tmp_path: Path) -> None:
    form = {
        "name": "Bad count",
        "count": "abc",
        "rating_min": "",
        "rating_max": "",
        "themes": "fork",
        "seed": "7",
        "mastery_target": "3",
    }

    with TestClient(create_app(db_path=tmp_path / "puzzles.db")) as client:
        before = client.portal.call(client.app.state.db.list_sets)
        response = client.post("/sets/new", data=form)
        after = client.portal.call(client.app.state.db.list_sets)

    assert response.status_code == 400
    assert "count must be an integer" in response.text
    assert 'class="error"' in response.text
    assert 'role="alert"' in response.text
    assert before == after
