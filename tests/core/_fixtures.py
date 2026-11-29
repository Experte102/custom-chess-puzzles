"""Small local puzzle fixtures used by the pure core tests."""

from __future__ import annotations

import copy
import csv
import json
from pathlib import Path
from typing import Any

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "core_puzzles.csv"


def load_core_puzzles() -> dict[str, dict[str, Any]]:
    """Read the CSV fixture rows into PuzzleRecord-shaped dicts."""
    with FIXTURE_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return {
        row["puzzle_id"]: {
            "puzzle_id": row["puzzle_id"],
            "fen": row["fen"],
            "moves_uci": json.loads(row["moves_uci"]),
            "rating": int(row["rating"]),
            "rating_deviation": int(row["rating_deviation"]),
            "popularity": int(row["popularity"]),
            "plays": int(row["plays"]),
            "themes": json.loads(row["themes"]),
            "game_url": row["game_url"],
            "opening_tags": json.loads(row["opening_tags"]),
        }
        for row in rows
    }


def core_puzzle(puzzle_id: str) -> dict[str, Any]:
    """Return one independent copy of a fixture puzzle."""
    return copy.deepcopy(load_core_puzzles()[puzzle_id])


def core_puzzles(*puzzle_ids: str) -> dict[str, dict[str, Any]]:
    """Return an id-keyed mapping of independent fixture puzzle copies."""
    return {puzzle_id: core_puzzle(puzzle_id) for puzzle_id in puzzle_ids}
