"""Run the desktop app with ``python -m chess_puzzles.desktop``."""

from __future__ import annotations

import argparse
import logging
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path

from .app import DesktopApp, missing_pygame_message, pygame_available, run
from .sprites import PIECE_SYMBOLS
from .update import fetch_update

logger = logging.getLogger(__name__)


def _smoke(db_path: Path | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    if not pygame_available():
        message = missing_pygame_message()
        logger.error(message)
        print(message)
        return 1

    import pygame

    resolved_db: Path | None = db_path
    try:
        with ExitStack() as stack:
            if resolved_db is None:
                tmp = stack.enter_context(tempfile.TemporaryDirectory())
                resolved_db = Path(tmp) / "smoke.db"
            app = DesktopApp(db_path=resolved_db)
            stack.callback(pygame.quit)
            stack.callback(app.close)
            app.init_db()
            app._init_pygame()
            app.refresh_sets()
            app._draw()
            for piece_type in PIECE_SYMBOLS:
                for color in (True, False):
                    if app.sprites.get(piece_type, color, 60) is None:
                        raise FileNotFoundError("piece sprites are missing")
            pygame.display.flip()
    except Exception as exc:
        logger.exception("Desktop smoke failed")
        print(f"SMOKE FAIL: {type(exc).__name__}: {exc}")
        return 1

    print(f"SMOKE OK: desktop app initialized and rendered one frame (db={resolved_db})")
    return 0


def _check_update() -> int:
    for _ in range(3):
        try:
            update = fetch_update()
        except (OSError, ValueError, TypeError) as exc:
            print(f"UPDATE CHECK FAILED: {exc}")
        else:
            print(f"UPDATE AVAILABLE: {update.version}" if update else "UP TO DATE")
            return 0
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chess Puzzles desktop app")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run headless smoke check (init DB + pygame + render one frame) and exit",
    )
    parser.add_argument(
        "--check-update", action="store_true", help="Print whether a newer release exists and exit"
    )
    parser.add_argument("--db", type=Path, default=None, help="Optional SQLite DB path")
    args = parser.parse_args(argv)
    if args.check_update:
        return _check_update()
    if args.smoke:
        return _smoke(db_path=args.db)
    return run(db_path=args.db)


if __name__ == "__main__":
    raise SystemExit(main())
