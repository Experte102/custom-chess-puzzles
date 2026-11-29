"""Small, deterministic bundle fixture for data-layer repository tests."""

from __future__ import annotations

import csv
import itertools
from pathlib import Path

import pytest
import zstandard as zstd

from chess_puzzles.data.bundle import CSV_HEADER, iter_bundle_puzzles

BAND_RATINGS = (1100, 1300, 1700, 2100)
BAND_THEMES = ("fork", "pin", "mate", "endgame")


@pytest.fixture
def small_bundle_path(tmp_path: Path) -> Path:
    records = list(itertools.islice(iter_bundle_puzzles(), 16))
    assert len(records) == 16

    rows = []
    for index, puzzle in enumerate(records):
        band = index // 4
        rows.append(
            {
                "PuzzleId": puzzle["puzzle_id"],
                "FEN": puzzle["fen"],
                "Moves": " ".join(puzzle["moves_uci"]),
                "Rating": str(BAND_RATINGS[band] + index),
                "RatingDeviation": str(puzzle["rating_deviation"]),
                "Popularity": str(puzzle["popularity"]),
                "NbPlays": str(puzzle["plays"]),
                "Themes": BAND_THEMES[band],
                "GameUrl": puzzle["game_url"],
                "OpeningTags": " ".join(puzzle["opening_tags"]),
                "DailyDate": "",
            }
        )

    path = tmp_path / "small_bundle.csv.zst"
    with zstd.open(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_HEADER)
        writer.writeheader()
        writer.writerows(rows)
    return path
