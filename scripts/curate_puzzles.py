"""Build the curated puzzle bundle committed at ``data/puzzles.csv.zst``.

Source: https://database.lichess.org/lichess_db_puzzle.csv.zst (CC0).
The raw source is downloaded once by the operator into the approved temp
folder; this script only reads that local copy and never downloads anything.

Algorithm (deterministic, seed 20261129):
  1. Stream-decompress the source CSV with zstandard and parse it with csv.
  2. Bucket rows by rating band: 0-1199, 1200-1599, 1600-1999, 2000+.
  3. Rank every candidate by SHA-256 of ``<seed>:<PuzzleId>`` (independent of
     source row order). Keep the top-ranked valid rows in a general pool per
     band and in a small pool for each major theme.
  4. Reserve slots for fork, pin, skewer, discovery, mate, advantage,
     middlegame, and endgame in every band, then fill the remaining slots from
     the general pool. Exact targets are 1000/1500/1500/1000 puzzles. Lichess
     names discovery as ``discoveredAttack``/``discoveredCheck``; those aliases
     count towards discovery during selection and verification, but the raw
     Themes field is written unchanged.
  5. Write the original CSV header and all original fields in band/puzzle-ID
     order, then re-read and validate the written bundle.

No network access, wall clock, or Python hash randomization affects selection.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import logging
import tempfile
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import zstandard as zstd

from chess_puzzles.data.bundle import (
    CSV_HEADER,
    iter_bundle_puzzles,
    parse_puzzle_row,
    validate_puzzle,
)

logger = logging.getLogger(__name__)

SOURCE_URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
SEED = 20261129
BAND_TARGETS = {
    "0-1199": 1000,
    "1200-1599": 1500,
    "1600-1999": 1500,
    "2000+": 1000,
}
MAJOR_THEMES = (
    "fork",
    "pin",
    "skewer",
    "discovery",
    "mate",
    "advantage",
    "middlegame",
    "endgame",
)
THEME_SLOTS_PER_BAND_THEME = 25
THEME_POOL_SIZE = 100
GENERAL_POOL_EXTRA = 2000
THEME_ALIASES = {
    "discovery": ("discoveredAttack", "discoveredCheck"),
}

DEFAULT_SOURCE = Path(tempfile.gettempdir()) / "opencode" / "lichess_db_puzzle.csv.zst"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "puzzles.csv.zst"


def canonical_themes(themes: Iterable[str]) -> set[str]:
    """Map Lichess theme aliases onto the documented major-theme names."""
    result = set(themes)
    for canonical, aliases in THEME_ALIASES.items():
        if result.intersection(aliases):
            result.add(canonical)
    return result


def rating_band(rating: int) -> str:
    """Map a Lichess rating into one of the four curated bands."""
    if rating < 1200:
        return "0-1199"
    if rating < 1600:
        return "1200-1599"
    if rating < 2000:
        return "1600-1999"
    return "2000+"


def _rank(puzzle_id: str, seed: int) -> int:
    digest = hashlib.sha256(f"{seed}:{puzzle_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def _consider(
    heap: list[tuple[int, str, dict[str, str]]],
    capacity: int,
    rank: int,
    puzzle_id: str,
    row: dict[str, str],
    validity: dict[str, bool],
) -> None:
    """Keep a bounded top-ranked pool of valid rows."""
    if len(heap) >= capacity and rank >= heap[0][0]:
        return
    if puzzle_id not in validity:
        try:
            validate_puzzle(parse_puzzle_row(row))
        except (KeyError, TypeError, ValueError):
            logger.debug("Skipping invalid source puzzle %s", puzzle_id)
            validity[puzzle_id] = False
        else:
            validity[puzzle_id] = True
    if not validity[puzzle_id]:
        return
    item = (rank, puzzle_id, row)
    if len(heap) < capacity:
        heapq.heappush(heap, item)
    else:
        heapq.heapreplace(heap, item)


def _collect_pools(
    source: Path, seed: int
) -> dict[str, dict[str, list[tuple[int, str, dict[str, str]]]]]:
    pools: dict[str, dict[str, list[tuple[int, str, dict[str, str]]]]] = {}
    for band, target in BAND_TARGETS.items():
        pools[band] = {"general": []}
        for theme in MAJOR_THEMES:
            pools[band][theme] = []
    validity: dict[str, bool] = {}

    with zstd.open(source, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or "PuzzleId" not in reader.fieldnames:
            raise ValueError(f"source {source} has no usable CSV header")
        scanned = 0
        for row in reader:
            scanned += 1
            puzzle_id = row.get("PuzzleId") or ""
            if not puzzle_id:
                continue
            try:
                rating = int(row["Rating"])
            except (KeyError, TypeError, ValueError):
                continue
            if len((row.get("Moves") or "").split()) < 2:
                continue

            band = rating_band(rating)
            rank = _rank(puzzle_id, seed)
            target = BAND_TARGETS[band]
            _consider(
                pools[band]["general"],
                target + GENERAL_POOL_EXTRA,
                rank,
                puzzle_id,
                row,
                validity,
            )
            themes = canonical_themes((row.get("Themes") or "").split())
            for theme in MAJOR_THEMES:
                if theme in themes:
                    _consider(
                        pools[band][theme],
                        THEME_POOL_SIZE,
                        rank,
                        puzzle_id,
                        row,
                        validity,
                    )
    logger.info("Scanned %d source rows; validated %d candidates", scanned, len(validity))
    return pools


def _select_rows(
    pools: dict[str, dict[str, list[tuple[int, str, dict[str, str]]]]]
) -> list[dict[str, str]]:
    selected_by_band: dict[str, dict[str, dict[str, str]]] = {}
    for band, target in BAND_TARGETS.items():
        selected = selected_by_band[band] = {}
        for theme in MAJOR_THEMES:
            themed = sorted(pools[band][theme], key=lambda item: item[0])
            for _, puzzle_id, row in themed[:THEME_SLOTS_PER_BAND_THEME]:
                selected.setdefault(puzzle_id, row)
        for _, puzzle_id, row in sorted(pools[band]["general"], key=lambda i: i[0]):
            if len(selected) >= target:
                break
            selected.setdefault(puzzle_id, row)
        if len(selected) < target:
            raise RuntimeError(f"only {len(selected)} valid puzzles found for {band}")
        logger.info("Band %-9s selected %d puzzles", band, len(selected))

    ordered: list[dict[str, str]] = []
    for band in BAND_TARGETS:
        ordered.extend(
            selected_by_band[band][puzzle_id]
            for puzzle_id in sorted(selected_by_band[band])
        )
    return ordered


def _write_bundle(output: Path, rows: Iterable[dict[str, str]]) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with zstd.open(output, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_HEADER, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
            written += 1
    return written


def _verify_bundle(output: Path) -> None:
    seen: set[str] = set()
    bands: Counter[str] = Counter()
    themes: set[str] = set()
    for puzzle in iter_bundle_puzzles(output):
        validate_puzzle(puzzle)
        if puzzle["puzzle_id"] in seen:
            raise ValueError(f"duplicate puzzle id {puzzle['puzzle_id']}")
        seen.add(puzzle["puzzle_id"])
        bands[rating_band(puzzle["rating"])] += 1
        themes.update(canonical_themes(puzzle["themes"]))
    missing = set(MAJOR_THEMES) - themes
    if missing:
        raise ValueError(f"major themes missing from bundle: {sorted(missing)}")
    for band, target in BAND_TARGETS.items():
        if bands[band] < target:
            raise ValueError(f"band {band} has only {bands[band]} puzzles")
    logger.info("Verified %d unique puzzles across bands %s", len(seen), dict(bands))


def curate(source: Path, output: Path, seed: int = SEED) -> int:
    """Curate, write, and verify the bundle; return the puzzle count."""
    logger.info("Source %s (seed %d)", SOURCE_URL, seed)
    if not source.is_file():
        raise FileNotFoundError(
            f"download {SOURCE_URL} once to {source} before curating"
        )
    pools = _collect_pools(source, seed)
    rows = _select_rows(pools)
    written = _write_bundle(output, rows)
    _verify_bundle(output)
    logger.info("Wrote %s with %d puzzles (%d bytes)", output, written, output.stat().st_size)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    curate(args.source, args.output, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
