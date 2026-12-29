"""Background UCI engine analysis (Stockfish or compatible) for the desktop app."""

from __future__ import annotations

import logging
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import chess
import chess.engine

logger = logging.getLogger(__name__)

ENGINE_ENV = "CHESS_PUZZLES_ENGINE"
ENGINE_DIR = Path.home() / ".chess_puzzles" / "engine"
LINES = 3
SECONDS_PER_POSITION = 20.0
PUBLISH_INTERVAL = 0.1
PV_PLIES = 10


def find_engine() -> Path | None:
    """Locate an engine: environment override, app engine folder, then PATH."""
    override = os.environ.get(ENGINE_ENV)
    if override:
        path = Path(override)
        return path if path.is_file() else None
    if ENGINE_DIR.is_dir():
        for path in sorted(ENGINE_DIR.rglob("stockfish*")):
            if path.is_file() and (path.suffix.lower() == ".exe" or os.access(path, os.X_OK)):
                return path
    on_path = shutil.which("stockfish")
    return Path(on_path) if on_path else None


def system_environment() -> dict[str, str]:
    """Return the environment for programs outside the app, such as the engine.

    A packaged Linux app points LD_LIBRARY_PATH at its own libraries, which
    other programs must not load.
    """
    env = dict(os.environ)
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
    return env


def format_score(score: chess.engine.Score) -> str:
    """Format a White-relative score: ``+1.3``, ``M3`` or ``-M3``."""
    mate = score.mate()
    if mate is not None:
        return f"-M{-mate}" if mate < 0 else f"M{mate}"
    return f"{score.score() / 100:+.1f}"


def white_share(score: chess.engine.Score) -> float:
    """Map a White-relative score to White's share (0-1) of the evaluation bar."""
    mate = score.mate()
    if mate is not None:
        return 1.0 if mate > 0 else 0.0
    return 1 / (1 + math.exp(-0.00368208 * score.score()))


@dataclass(frozen=True)
class EngineLine:
    score: str
    share: float
    move: chess.Move
    text: str


@dataclass(frozen=True)
class EngineReport:
    fen: str
    depth: int
    lines: tuple[EngineLine, ...]


class EngineAnalyzer:
    """Analyses the latest requested position on a worker thread.

    The UI thread calls :meth:`set_position` and reads :attr:`report`,
    :attr:`error` and :attr:`name`; it never waits for the engine.
    """

    def __init__(self, command: str | list[str], seconds: float = SECONDS_PER_POSITION) -> None:
        self.command = command
        self.seconds = seconds
        self.report: EngineReport | None = None
        self.error: str | None = None
        self.name = ""
        self._condition = threading.Condition()
        self._board: chess.Board | None = None
        self._version = 0
        self._closing = False
        self._current: chess.engine.SimpleAnalysisResult | None = None
        self._thread = threading.Thread(target=self._run, name="engine-analysis", daemon=True)
        self._thread.start()

    def set_position(self, board: chess.Board | None) -> None:
        """Analyse ``board``, replacing any running search; None pauses the engine."""
        with self._condition:
            self._board = board.copy(stack=False) if board is not None else None
            self._version += 1
            self._interrupt()

    def close(self) -> None:
        with self._condition:
            self._closing = True
            self._version += 1
            self._interrupt()
        self._thread.join(timeout=5)

    def _interrupt(self) -> None:
        if self._current is not None:
            self._current.stop()
        self._condition.notify()

    def _start_engine(self) -> chess.engine.SimpleEngine:
        engine = chess.engine.SimpleEngine.popen_uci(
            self.command,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env=system_environment(),
        )
        # Leave most of the machine free; analysis is background work.
        wanted = {"Threads": max(1, (os.cpu_count() or 2) // 4), "Hash": 128}
        engine.configure({key: value for key, value in wanted.items() if key in engine.options})
        self.name = engine.id.get("name", "Engine")
        logger.info("Started engine %s", self.name)
        return engine

    def _run(self) -> None:
        engine: chess.engine.SimpleEngine | None = None
        seen = 0
        try:
            while True:
                with self._condition:
                    while self._version == seen and not self._closing:
                        self._condition.wait()
                    if self._closing:
                        return
                    seen, board = self._version, self._board
                if board is None or board.is_game_over():
                    continue
                try:
                    if engine is None:
                        engine = self._start_engine()
                    self.error = None
                    self._analyse(engine, board, seen)
                except (chess.engine.EngineError, OSError, TimeoutError) as exc:
                    # Dropping the engine makes the next position start a fresh one.
                    logger.exception("Engine analysis failed")
                    self.error = str(exc) or type(exc).__name__
                    self._stop_engine(engine)
                    engine = None
        finally:
            self._stop_engine(engine)

    @staticmethod
    def _stop_engine(engine: chess.engine.SimpleEngine | None) -> None:
        if engine is None:
            return
        try:
            engine.quit()
        except (chess.engine.EngineError, OSError, TimeoutError):
            logger.debug("Engine did not quit cleanly", exc_info=True)
        finally:
            engine.close()

    def _analyse(self, engine: chess.engine.SimpleEngine, board: chess.Board, version: int) -> None:
        limit = chess.engine.Limit(time=self.seconds)
        with engine.analysis(board, limit, multipv=LINES) as analysis:
            with self._condition:
                self._current = analysis
                if self._version != version:
                    analysis.stop()
            try:
                published = 0.0
                for info in analysis:
                    now = time.monotonic()
                    if "pv" in info and now - published >= PUBLISH_INTERVAL:
                        self._publish(board, analysis.multipv)
                        published = now
                self._publish(board, analysis.multipv)
            finally:
                with self._condition:
                    self._current = None

    def _publish(self, board: chess.Board, infos: list[chess.engine.InfoDict]) -> None:
        lines = []
        for info in infos:
            pv, score = info.get("pv"), info.get("score")
            if not pv or score is None:
                continue
            white = score.white()
            lines.append(
                EngineLine(format_score(white), white_share(white), pv[0], board.variation_san(pv[:PV_PLIES]))
            )
        if lines:
            self.report = EngineReport(board.fen(), int(infos[0].get("depth", 0)), tuple(lines))
