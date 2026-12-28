"""Offline piece sprite loading and per-size caching for the pygame board."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import chess

logger = logging.getLogger(__name__)

SPRITES_DIR = Path(__file__).resolve().parent / "assets" / "pieces"

PIECE_SYMBOLS = {
    chess.PAWN: "p",
    chess.KNIGHT: "n",
    chess.BISHOP: "b",
    chess.ROOK: "r",
    chess.QUEEN: "q",
    chess.KING: "k",
}


def sprite_filename(piece_type: int, color: bool) -> str:
    symbol = PIECE_SYMBOLS[piece_type]
    prefix = "w" if color == chess.WHITE else "b"
    return f"{prefix}{symbol}.png"


class PieceSprites:
    """Loads committed PNG sprites once and caches smooth-scaled surfaces."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = Path(directory) if directory is not None else SPRITES_DIR
        self._base: dict[str, Any] = {}
        self._scaled: dict[tuple[str, int], Any] = {}
        self._warned: set[str] = set()

    def _load_base(self, filename: str) -> Any:
        if filename in self._base:
            return self._base[filename]
        import pygame

        path = self.directory / filename
        surface = None
        try:
            surface = pygame.image.load(str(path)).convert_alpha()
        except (pygame.error, FileNotFoundError, OSError) as exc:
            if filename not in self._warned:
                logger.warning("Piece sprite unavailable (%s): %s", path, exc)
                self._warned.add(filename)
        self._base[filename] = surface
        return surface

    def get(self, piece_type: int, color: bool, size: int) -> Any:
        """Return an RGBA surface of ``size`` x ``size``, or None if missing."""
        size = max(1, int(size))
        filename = sprite_filename(piece_type, color)
        key = (filename, size)
        if key in self._scaled:
            return self._scaled[key]
        base = self._load_base(filename)
        surface = None
        if base is not None:
            import pygame

            surface = pygame.transform.smoothscale(base, (size, size))
        self._scaled[key] = surface
        return surface

    def clear_cache(self) -> None:
        self._scaled.clear()
