"""Validation of the committed bundle and the PuzzleRecord boundary."""

from __future__ import annotations

from collections import Counter

import pytest

from chess_puzzles.data.bundle import bundle_path, iter_bundle_puzzles, validate_puzzle

MAJOR_THEMES = {
    "fork",
    "pin",
    "skewer",
    "discovery",
    "mate",
    "advantage",
    "middlegame",
    "endgame",
}
MINIMUM_BANDS = {
    "0-1199": 10000,
    "1200-1599": 15000,
    "1600-1999": 15000,
    "2000+": 10000,
}
DISCOVERY_ALIASES = {"discoveredAttack", "discoveredCheck"}


def _canonical(themes: list[str]) -> set[str]:
    result = set(themes)
    if result & DISCOVERY_ALIASES:
        result.add("discovery")
    return result


def _band(rating: int) -> str:
    if rating < 1200:
        return "0-1199"
    if rating < 1600:
        return "1200-1599"
    if rating < 2000:
        return "1600-1999"
    return "2000+"


def test_committed_bundle_contains_unique_valid_puzzles() -> None:
    assert bundle_path().is_file()

    seen: set[str] = set()
    bands: Counter[str] = Counter()
    themes: set[str] = set()
    for puzzle in iter_bundle_puzzles():
        validate_puzzle(puzzle)  # reports the offending row when invalid
        puzzle_id = puzzle["puzzle_id"]
        assert puzzle_id not in seen, f"duplicate puzzle id {puzzle_id}"
        seen.add(puzzle_id)
        bands[_band(puzzle["rating"])] += 1
        themes.update(_canonical(puzzle["themes"]))

    assert len(seen) >= 50000
    for band, minimum in MINIMUM_BANDS.items():
        assert bands[band] >= minimum, f"{band} has only {bands[band]} puzzles"
    assert MAJOR_THEMES <= themes


def test_committed_bundle_covers_woodpecker_theme_goals() -> None:
    theme_counts: Counter[str] = Counter()
    for puzzle in iter_bundle_puzzles():
        theme_counts.update(puzzle["themes"])

    for theme in ("mateIn2", "fork", "pin", "skewer"):
        assert theme_counts[theme] >= 7500, (
            f"{theme} has only {theme_counts[theme]} puzzles (need >= 7500)"
        )
    for theme, minimum in {
        "mateIn3": 3000,
        "discoveredAttack": 3000,
        "endgame": 1000,
        "middlegame": 1000,
    }.items():
        assert theme_counts[theme] >= minimum, (
            f"{theme} has only {theme_counts[theme]} puzzles (need >= {minimum})"
        )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("puzzle_id", "", "puzzle_id"),
        ("fen", "not a fen", "FEN"),
        ("moves_uci", ["e2e4"], "at least two moves"),
        ("moves_uci", ["z9z9", "z9z9"], "malformed UCI"),
    ],
)
def test_validate_puzzle_rejects_invalid_rows(field: str, value: object, message: str) -> None:
    valid = next(iter_bundle_puzzles())
    candidate = dict(valid)
    candidate[field] = value
    with pytest.raises(ValueError, match=message):
        validate_puzzle(candidate)
