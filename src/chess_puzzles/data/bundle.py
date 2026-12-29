"""Read and validate the committed, compressed puzzle bundle.

Runtime code only reads ``data/puzzles.csv.zst``; the raw Lichess source is
never downloaded or consulted here.
"""

from __future__ import annotations

import csv
import logging
import sys
from collections.abc import Iterator
from pathlib import Path

import chess
import zstandard as zstd

logger = logging.getLogger(__name__)

CSV_HEADER = (
    "PuzzleId",
    "FEN",
    "Moves",
    "Rating",
    "RatingDeviation",
    "Popularity",
    "NbPlays",
    "Themes",
    "GameUrl",
    "OpeningTags",
    "DailyDate",
)


def bundle_path() -> Path:
    """Return the path of the curated bundle committed with the project."""
    if getattr(sys, "frozen", False):
        # Packaged app: see release/chess_puzzles.spec.
        return Path(sys._MEIPASS) / "data" / "puzzles.csv.zst"
    return Path(__file__).resolve().parents[3] / "data" / "puzzles.csv.zst"


def _split_field(value: str | None) -> list[str]:
    return value.split() if value else []


def parse_puzzle_row(row: dict[str, str]) -> dict:
    """Convert one raw CSV row into a PuzzleRecord-shaped dictionary."""
    return {
        "puzzle_id": row["PuzzleId"],
        "fen": row["FEN"],
        "moves_uci": _split_field(row.get("Moves")),
        "rating": int(row["Rating"]),
        "rating_deviation": int(row["RatingDeviation"]),
        "popularity": int(row["Popularity"]),
        "plays": int(row["NbPlays"]),
        "themes": _split_field(row.get("Themes")),
        "game_url": row.get("GameUrl") or "",
        "opening_tags": _split_field(row.get("OpeningTags")),
    }


def iter_bundle_puzzles(path: Path | str | None = None) -> Iterator[dict]:
    """Yield PuzzleRecord dictionaries from the committed compressed bundle."""
    target = Path(path) if path is not None else bundle_path()
    logger.debug("Reading puzzle bundle from %s", target)
    with zstd.open(target, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("puzzle bundle has no CSV header")
        for row in reader:
            yield parse_puzzle_row(row)


def validate_puzzle(puzzle: dict) -> None:
    """Raise ValueError when a PuzzleRecord violates its contract."""
    puzzle_id = puzzle.get("puzzle_id")
    if not isinstance(puzzle_id, str) or not puzzle_id.strip():
        raise ValueError("puzzle has no valid puzzle_id")

    fen = puzzle.get("fen")
    if not isinstance(fen, str):
        raise TypeError(f"puzzle {puzzle_id} has no valid FEN")
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise ValueError(f"puzzle {puzzle_id} has malformed FEN {fen!r}") from exc
    if not board.is_valid():
        raise ValueError(f"puzzle {puzzle_id} has illegal FEN {fen!r}")

    moves = puzzle.get("moves_uci")
    if not isinstance(moves, (list, tuple)) or len(moves) < 2:
        raise ValueError(f"puzzle {puzzle_id} needs at least two moves")

    for index, uci in enumerate(moves):
        if not isinstance(uci, str):
            raise TypeError(f"puzzle {puzzle_id} move {index} is not a UCI string")
        try:
            move = chess.Move.from_uci(uci)
        except ValueError as exc:
            raise ValueError(
                f"puzzle {puzzle_id} has malformed UCI move {uci!r} at {index}"
            ) from exc
        if move not in board.legal_moves:
            raise ValueError(
                f"puzzle {puzzle_id} has illegal move {uci!r} at {index}"
            )
        board.push(move)
