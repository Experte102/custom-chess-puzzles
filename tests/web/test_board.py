"""HTTP tests for the solve board's rendering and interaction (M5.1–M5.3)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
import zstandard as zstd
from fastapi.testclient import TestClient

from chess_puzzles.data import repository
from chess_puzzles.web.app import create_app

CSV_HEADER = (
    "PuzzleId,FEN,Moves,Rating,RatingDeviation,Popularity,NbPlays,"
    "Themes,GameUrl,OpeningTags,DailyDate"
)
OPENING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
PUZZLES = (
    ("board-black", OPENING_FEN, "e2e4 e7e5 g1f3 b8c6", 1200),
    ("board-check", "4k3/8/8/8/8/8/4p3/4R2K w - - 0 1", "e1e2 e8f8", 1300),
    (
        "board-promotion",
        "k7/6P1/8/8/8/8/8/7K b - - 0 1",
        "a8a7 g7g8q",
        1400,
    ),
)
SPRITE_CODES = {
    f"{color}{piece}"
    for color in ("w", "b")
    for piece in ("p", "r", "n", "b", "q", "k")
}
STATIC_DIR = Path(__file__).resolve().parents[2] / "src" / "chess_puzzles" / "web" / "static"


@pytest.fixture
def board_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Serve three small local puzzles with distinct ratings."""
    bundle = tmp_path / "board_puzzles.csv.zst"
    rows = [CSV_HEADER]
    for puzzle_id, fen, moves, rating in PUZZLES:
        rows.append(
            f'{puzzle_id},{fen},"{moves}",{rating},50,80,1000,test,/,local,'
        )
    with zstd.open(bundle, "wt", encoding="utf-8", newline="") as stream:
        stream.write("\n".join(rows) + "\n")
    monkeypatch.setattr(repository, "bundle_path", lambda: bundle)

    with TestClient(create_app(db_path=tmp_path / "puzzles.db")) as client:
        client.app.state.clock = lambda: "2026-11-29T12:00:00Z"
        yield client


def _start(client: TestClient, rating: int) -> tuple[int, str]:
    created = client.post(
        "/sets/new",
        data={
            "name": "Board set",
            "count": "1",
            "rating_min": str(rating),
            "rating_max": str(rating),
            "themes": "",
            "seed": "0",
            "mastery_target": "3",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    set_id = int(created.headers["location"].rsplit("/", 1)[1])
    response = client.get(f"/sets/{set_id}/solve")
    assert response.status_code == 200
    return set_id, response.text


def _session_id(html: str) -> int:
    match = re.search(r'data-session-id="(\d+)"', html)
    assert match is not None
    return int(match.group(1))


def _square_tag(html: str, name: str) -> str:
    match = re.search(r'<button[^>]*data-square="' + name + r'"[^>]*>', html, re.DOTALL)
    assert match is not None
    return match.group(0)


def _move_entries(html: str) -> tuple[list[str], list[str]]:
    region = re.search(
        r'<ol class="move-list" data-move-list[^>]*>(.*?)</ol>', html, re.DOTALL
    )
    assert region is not None
    entries = re.findall(r'<li[^>]*data-san="([^"]+)"[^>]*>', region.group(1))
    tags = re.findall(r'<li[^>]*>', region.group(1), re.DOTALL)
    return entries, tags


def test_board_is_reversed_for_black_and_labeled_on_both_edges(
    board_client: TestClient,
) -> None:
    _, black_html = _start(board_client, 1200)
    rows = re.findall(
        r'<div class="board-row" data-rank="(\d)">(.*?)</div>', black_html, re.DOTALL
    )
    assert rows[0][0] == "1"
    assert re.findall(r'data-square="([a-h][1-8])"', rows[0][1]) == [
        "h1", "g1", "f1", "e1", "d1", "c1", "b1", "a1",
    ]
    assert 'data-player-color="black"' in black_html
    assert 'data-orientation="black"' in black_html
    file_rows = re.findall(r'<div class="board-row file-row file-row-top">(.*?)</div>', black_html, re.DOTALL)
    assert re.findall(r'<span class="file-label">([a-h])</span>', file_rows[0]) == [
        "h", "g", "f", "e", "d", "c", "b", "a",
    ]
    bottom_rows = re.findall(
        r'<div class="board-row file-row file-row-bottom">(.*?)</div>', black_html, re.DOTALL
    )
    assert re.findall(r'<span class="file-label">([a-h])</span>', bottom_rows[0]) == [
        "h", "g", "f", "e", "d", "c", "b", "a",
    ]
    assert re.findall(r'<span class="rank-label">(\d)</span>', rows[0][1]) == ["1", "1"]

    _, white_html = _start(board_client, 1400)
    white_rows = re.findall(
        r'<div class="board-row" data-rank="(\d)">(.*?)</div>', white_html, re.DOTALL
    )
    assert white_rows[0][0] == "8"
    assert re.findall(r'data-square="([a-h][1-8])"', white_rows[0][1])[0] == "a8"
    assert 'data-player-color="white"' in white_html


def test_sprites_are_local_and_labelled(board_client: TestClient) -> None:
    _, html = _start(board_client, 1200)
    codes = set(re.findall(r'/static/pieces/([a-z]{2})\.svg', html))
    assert codes == SPRITE_CODES
    images = re.findall(r'<img[^>]*>', html)
    assert images
    for image in images:
        assert '/static/pieces/' in image
        assert 'alt="' in image
        assert 'aria-label="' in image

    for code in sorted(SPRITE_CODES):
        response = board_client.get(f"/static/pieces/{code}.svg")
        assert response.status_code == 200
        assert "<svg" in response.text
        assert "http://" not in response.text
        assert "https://" not in response.text

    assert "/static/board.css" in html
    assert "/static/board.js" in html
    lowered = html.lower()
    assert "cdn" not in lowered
    assert "https://" not in lowered
    assert "http://" not in lowered
    for name in ("board.css", "board.js"):
        source = (STATIC_DIR / name).read_text(encoding="utf-8")
        assert "http://" not in source
        assert "https://" not in source


def test_last_move_is_lead_in_then_opponent_reply_and_check_is_marked(
    board_client: TestClient,
) -> None:
    set_id, html = _start(board_client, 1200)
    assert 'data-last-move="e2e4"' in html
    assert 'data-last-move="true"' in _square_tag(html, "e2")
    session_id = _session_id(html)

    reply = board_client.post(
        f"/sets/{set_id}/solve/move",
        data={"session_id": str(session_id), "move": "e7e5"},
    )
    assert reply.status_code == 200
    assert 'data-last-move="g1f3"' in reply.text
    assert 'data-last-move="true"' in _square_tag(reply.text, "g1")
    assert 'data-last-move="true"' in _square_tag(reply.text, "f3")

    resumed = board_client.get(f"/sets/{set_id}/solve?session_id={session_id}")
    assert 'data-last-move="g1f3"' in resumed.text

    _, check_html = _start(board_client, 1300)
    assert 'data-last-move="e1e2"' in check_html
    check_tag = _square_tag(check_html, "e8")
    assert 'data-check="true"' in check_tag
    assert "in-check" in check_tag


def test_legal_destinations_include_promotion_suffixes(
    board_client: TestClient,
) -> None:
    _, html = _start(board_client, 1200)
    black_pawn = _square_tag(html, "e7")
    assert "e7e5" in black_pawn
    assert "e7e6" in black_pawn
    assert 'data-moves=""' in _square_tag(html, "e2")
    assert 'data-promotion="true"' not in html

    _, promotion_html = _start(board_client, 1400)
    promotable = _square_tag(promotion_html, "g7")
    for suffix in ("q", "r", "b", "n"):
        assert f"g7g8{suffix}" in promotable
    assert 'data-promotion="true"' in _square_tag(promotion_html, "g8")
    for piece in ("q", "r", "b", "n"):
        assert f'data-promotion-piece="{piece}"' in promotion_html
    assert 'id="promotion-chooser"' in promotion_html


def test_static_script_wires_click_drag_and_hidden_move_field() -> None:
    source = (STATIC_DIR / "board.js").read_text(encoding="utf-8")
    assert 'addEventListener("click"' in source
    assert 'addEventListener("dragstart"' in source
    assert 'addEventListener("dragover"' in source
    assert 'addEventListener("drop"' in source
    assert 'addEventListener("dragend"' in source
    assert "moveInput.value = uci" in source
    assert "data-moves" in source
    assert "data-promotion-piece" in source


def test_move_list_tracks_lead_in_player_move_and_automatic_reply(
    board_client: TestClient,
) -> None:
    set_id, html = _start(board_client, 1200)
    entries, tags = _move_entries(html)
    assert entries == ["e4"]
    assert "data-latest-move" in tags[-1]

    session_id = _session_id(html)
    partial = board_client.post(
        f"/sets/{set_id}/solve/move",
        data={"session_id": str(session_id), "move": "e7e5"},
    )
    assert partial.status_code == 200
    entries, tags = _move_entries(partial.text)
    assert entries == ["e4", "e5", "Nf3"]
    assert "data-latest-move" in tags[-1]
    assert 'data-san="Nf3"' in tags[-1]
    assert tags[:-1].count("data-latest-move") == 0


def test_move_list_after_mistake_keeps_attempt_and_marks_wrong_move(
    board_client: TestClient,
) -> None:
    set_id, html = _start(board_client, 1200)
    session_id = _session_id(html)
    failed = board_client.post(
        f"/sets/{set_id}/solve/move",
        data={"session_id": str(session_id), "move": "e7e6"},
    )
    assert failed.status_code == 200
    assert 'data-feedback="error"' in failed.text
    entries, tags = _move_entries(failed.text)
    assert entries == ["e4", "e6"]
    assert 'data-san="e6"' in tags[-1]
    assert "data-latest-move" in tags[-1]
    assert 'data-solution-uci>e7e5 b8c6</span>' in failed.text
