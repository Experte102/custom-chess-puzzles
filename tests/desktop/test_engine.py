"""Background engine wrapper tests against a stub UCI engine."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import chess
import pytest
from chess.engine import Cp, Mate

from chess_puzzles.desktop import engine as engine_module
from chess_puzzles.desktop.engine import (
    EngineAnalyzer,
    find_engine,
    format_score,
    white_share,
)

STUB = [sys.executable, str(Path(__file__).resolve().parents[1] / "fixtures" / "stub_engine.py")]


def wait_for(condition, seconds=20):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.02)


def test_new_position_interrupts_running_search():
    analyzer = EngineAnalyzer(STUB, seconds=60)
    try:
        board = chess.Board()
        for uci in ("e2e4", "e7e5"):  # both sides to move
            board.push_uci(uci)
            analyzer.set_position(board)
            wait_for(lambda: analyzer.report and analyzer.report.fen == board.fen())
        assert analyzer.name == "Stub"
        assert analyzer.report.depth == 7
        assert analyzer.report.lines[0].move in board.legal_moves
        assert analyzer.report.lines[0].score == "+1.3"
    finally:
        analyzer.close()
    assert not analyzer._thread.is_alive()


def test_score_is_reported_from_whites_side():
    analyzer = EngineAnalyzer(STUB, seconds=60)
    try:
        analyzer.set_position(chess.Board("4k3/8/8/8/8/8/8/4K2R b K - 0 1"))
        wait_for(lambda: analyzer.report)
        assert analyzer.report.lines[0].score == "-1.3"
    finally:
        analyzer.close()


def test_engine_crash_is_reported_not_raised():
    analyzer = EngineAnalyzer([*STUB, "--crash"])
    try:
        analyzer.set_position(chess.Board())
        wait_for(lambda: analyzer.error)
        assert analyzer._thread.is_alive()
    finally:
        analyzer.close()


def test_score_formatting():
    assert [format_score(s) for s in (Cp(-40), Mate(3), Mate(-2))] == ["-0.4", "M3", "-M2"]
    assert white_share(Cp(0)) == pytest.approx(0.5)
    assert white_share(Mate(1)) == 1.0
    assert white_share(Mate(-1)) == 0.0


def test_find_engine_prefers_override_then_engine_folder(tmp_path, monkeypatch):
    exe = tmp_path / "sub" / "stockfish-test.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    monkeypatch.setattr(engine_module, "ENGINE_DIR", tmp_path)
    monkeypatch.delenv(engine_module.ENGINE_ENV, raising=False)
    assert find_engine() == exe
    monkeypatch.setenv(engine_module.ENGINE_ENV, str(tmp_path / "missing.exe"))
    assert find_engine() is None
