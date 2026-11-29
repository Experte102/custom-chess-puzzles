"""End-to-end smoke test against the committed puzzle bundle (M4.1)."""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from chess_puzzles.core.validation import player_start_fen, solution_player_moves
from chess_puzzles.data.bundle import bundle_path, iter_bundle_puzzles
from chess_puzzles.data.repository import Database
from chess_puzzles.web.app import create_app

START = "2026-11-29T12:00:00Z"
SET_FORM = {
    "name": "Smoke set",
    "count": "1",
    "rating_min": "",
    "rating_max": "",
    "themes": "",
    "seed": "17",
    "mastery_target": "1",
}


def _clock(*timestamps: str) -> Callable[[], str]:
    """Advance through fixed timestamps, holding the final value."""
    values = list(timestamps)
    cursor = itertools.chain(values, itertools.repeat(values[-1]))
    return lambda: next(cursor)


def _session_and_puzzle(html: str) -> tuple[int, str]:
    session = re.search(r'data-session-id="(\d+)"', html)
    puzzle = re.search(r"data-puzzle-id>([^<]+)</strong>", html)
    assert session is not None
    assert puzzle is not None
    return int(session.group(1)), puzzle.group(1)


def test_end_to_end_smoke_uses_real_bundle(tmp_path: Path) -> None:
    """Fresh DB -> set -> real puzzle -> solve -> summary -> stats."""
    source = bundle_path()
    assert source.is_file()
    bundle = {item["puzzle_id"]: item for item in iter_bundle_puzzles()}
    assert len(bundle) == 5000

    db_path = tmp_path / "smoke" / "puzzles.db"
    assert not db_path.exists()

    with TestClient(create_app(db_path=db_path)) as client:
        client.app.state.clock = _clock(
            START, "2026-11-29T12:00:01Z", "2026-11-29T12:00:03Z"
        )

        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        created = client.post("/sets/new", data=SET_FORM, follow_redirects=False)
        assert created.status_code == 303
        assert created.headers["location"].endswith("/sets/1")

        detail = client.get("/sets/1")
        assert detail.status_code == 200
        assert "<h1>Smoke set</h1>" in detail.text
        assert "<dt>Puzzle count</dt><dd>1</dd>" in detail.text
        assert "<dt>Seed</dt><dd>17</dd>" in detail.text

        solve = client.get("/sets/1/solve")
        assert solve.status_code == 200
        session_id, puzzle_id = _session_and_puzzle(solve.text)
        assert session_id == 1
        assert puzzle_id in bundle
        puzzle = bundle[puzzle_id]
        assert f'data-fen="{player_start_fen(puzzle)}"' in solve.text

        solution = solution_player_moves(puzzle)
        assert solution
        for index, uci in enumerate(solution):
            response = client.post(
                "/sets/1/solve/move",
                data={"session_id": str(session_id), "move": uci},
            )
            assert response.status_code == 200
            if index < len(solution) - 1:
                assert 'data-feedback="info"' in response.text
                assert "Correct so far" in response.text
            else:
                assert 'data-feedback="success"' in response.text
                assert "Solved!" in response.text
                assert "View session summary" in response.text

        expected_duration = 1000 if len(solution) == 1 else 3000
        assert client.portal is not None
        attempts = client.portal.call(client.app.state.db.get_attempts, 1)
        assert len(attempts) == 1
        assert attempts[0]["puzzle_id"] == puzzle_id
        assert attempts[0]["solved"] is True
        assert attempts[0]["moves_played"] == solution
        assert attempts[0]["duration_ms"] == expected_duration

        summary = client.get(f"/sessions/{session_id}/summary")
        assert summary.status_code == 200
        assert 'data-summary="puzzles_attempted">1<' in summary.text
        assert 'data-summary="solved">1<' in summary.text
        assert 'data-summary="failed">0<' in summary.text
        assert 'data-summary="accuracy">100.0%<' in summary.text
        assert f'data-summary="duration_ms">{expected_duration} ms<' in summary.text
        assert f'href="/stats/puzzles/{puzzle_id}"' in summary.text

        stats = client.get("/stats")
        assert stats.status_code == 200
        assert f'data-stat="total_puzzles">{len(bundle)}<' in stats.text
        assert 'data-stat="total_attempts">1<' in stats.text
        assert 'data-stat="total_solved">1<' in stats.text
        assert 'data-stat="overall_accuracy">100.0%<' in stats.text
        assert f'href="/stats/puzzles/{puzzle_id}"' in stats.text

    check = Database(db_path)
    try:
        persisted = check.get_attempts()
        assert len(persisted) == 1
        assert persisted[0]["puzzle_id"] == puzzle_id
        assert persisted[0]["solved"] is True
    finally:
        check.close()
