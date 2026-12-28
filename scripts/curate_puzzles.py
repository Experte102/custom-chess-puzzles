"""Build the curated puzzle bundle committed at ``data/puzzles.csv.zst``.

Source: https://database.lichess.org/lichess_db_puzzle.csv.zst (CC0, published
by Lichess). The raw source is downloaded once by the operator into a local
file; this script only reads that local copy and never downloads anything at
build time or runtime. No puzzles are generated.

Algorithm (deterministic, seed 20261129):
  1. Stream-decompress the source CSV with zstandard and parse it with csv.
  2. Bucket rows by rating band: 0-1199, 1200-1599, 1600-1999, 2000+.
     Target sizes are 2000/3000/3000/2000 (10,000 puzzles total).
  3. Rank candidates by SHA-256 of ``<seed>:<PuzzleId>`` (independent of
     source row order and Python hash randomization) and keep bounded pools
     of the best-ranked valid rows: a general pool per band plus one pool per
     band for each tracked theme. A row is valid when it has at least two
     moves and passes ``validate_puzzle`` (legal FEN and legal UCI moves).
  4. Select without duplicates in three quota passes, then fill each band to
     its exact target from its general pool:
       a. Global priority theme minimums (unique puzzles carrying the literal
          Lichess tag): ``mateIn2``, ``fork``, ``pin``, ``skewer`` >= 1500 each.
          Draws are balanced across bands proportionally to band targets.
       b. Global secondary theme minimums: ``mateIn3`` >= 600 and
          ``discoveredAttack`` >= 600 unique puzzles.
       c. Per-band major-theme minimums (``THEME_SLOTS_PER_BAND_THEME`` each of
          fork, pin, skewer, discovery, mate, advantage, middlegame, endgame)
          so every major theme appears in every band. Lichess names discovery
          ``discoveredAttack``/``discoveredCheck``; those aliases count towards
          ``discovery`` during selection and verification.
     Quota picks that are already selected are skipped and do not double-count;
     each new unique selection updates global and per-band theme counters.
  5. Write the original CSV header and all original fields unchanged in
     band/puzzle-ID order, then re-read and verify validity, uniqueness, band
     counts, and theme minimums (counting literal tags for specific themes and
     canonical aliases for ``discovery``).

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
LICENSE = "CC0 (Lichess open puzzle database)"
SEED = 20261129

BAND_TARGETS = {
    "0-1199": 2000,
    "1200-1599": 3000,
    "1600-1999": 3000,
    "2000+": 2000,
}
PRIORITY_THEME_MINIMUMS = {
    "mateIn2": 1500,
    "fork": 1500,
    "pin": 1500,
    "skewer": 1500,
}
SECONDARY_THEME_MINIMUMS = {
    "mateIn3": 600,
    "discoveredAttack": 600,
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
THEME_SLOTS_PER_BAND_THEME = 50
TRACKED_THEMES = tuple(
    dict.fromkeys(
        (
            *PRIORITY_THEME_MINIMUMS,
            *SECONDARY_THEME_MINIMUMS,
            *MAJOR_THEMES,
        )
    )
)
THEME_POOL_SIZE = 6000
GENERAL_POOL_EXTRA = 2000
THEME_ALIASES = {
    "discovery": ("discoveredAttack", "discoveredCheck"),
}

DEFAULT_SOURCE = Path(tempfile.gettempdir()) / "opencode" / "lichess_db_puzzle.csv.zst"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "puzzles.csv.zst"

PoolItem = tuple[int, str, dict[str, str]]
BandPools = dict[str, list[PoolItem]]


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
    heap: list[PoolItem],
    capacity: int,
    rank: int,
    puzzle_id: str,
    row: dict[str, str],
    validity: dict[str, bool],
) -> None:
    """Keep a bounded pool of the lowest-ranked (best hash) valid rows.

    Heaps are min-heaps keyed by ``-rank``, so ``heap[0]`` holds the largest
    rank (worst kept candidate). Returned/sorted items are read back ordered
    by ``-rank`` ascending, i.e. best rank first.
    """
    key = -rank
    if len(heap) >= capacity and key >= heap[0][0]:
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
    item = (key, puzzle_id, row)
    if len(heap) < capacity:
        heapq.heappush(heap, item)
    else:
        heapq.heapreplace(heap, item)


def _collect_pools(
    source: Path, seed: int
) -> dict[str, dict[str, list[PoolItem]]]:
    pools: dict[str, dict[str, list[PoolItem]]] = {}
    for band in BAND_TARGETS:
        pools[band] = {"general": []}
        for theme in TRACKED_THEMES:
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
            _consider(
                pools[band]["general"],
                BAND_TARGETS[band] + GENERAL_POOL_EXTRA,
                rank,
                puzzle_id,
                row,
                validity,
            )
            themes = canonical_themes((row.get("Themes") or "").split())
            for theme in TRACKED_THEMES:
                if theme in themes:
                    _consider(
                        pools[band][theme],
                        THEME_POOL_SIZE,
                        rank,
                        puzzle_id,
                        row,
                        validity,
                    )
    logger.info(
        "Scanned %d source rows; validated %d distinct candidates",
        scanned,
        len(validity),
    )
    pool_totals = {
        theme: sum(len(pools[band][theme]) for band in BAND_TARGETS)
        for theme in TRACKED_THEMES
    }
    logger.info("Tracked theme pool totals: %s", pool_totals)
    return pools


class _Selector:
    """Deterministic quota-first selection over pre-sorted candidate pools."""

    def __init__(self, pools: dict[str, dict[str, list[PoolItem]]]) -> None:
        self.sorted_pools: dict[str, dict[str, list[PoolItem]]] = {
            band: {
                key: sorted(items, key=lambda item: (item[0], item[1]))
                for key, items in band_pools.items()
            }
            for band, band_pools in pools.items()
        }
        self.cursors: dict[str, dict[str, int]] = {
            band: {key: 0 for key in band_pools}
            for band, band_pools in self.sorted_pools.items()
        }
        self.band_order = {band: index for index, band in enumerate(BAND_TARGETS)}
        self.selected_by_band: dict[str, dict[str, dict[str, str]]] = {
            band: {} for band in BAND_TARGETS
        }
        self.selected_ids: set[str] = set()
        self.theme_counts: Counter[str] = Counter()
        self.band_theme_counts: dict[str, Counter[str]] = {
            band: Counter() for band in BAND_TARGETS
        }

    def _add(self, band: str, puzzle_id: str, row: dict[str, str]) -> bool:
        if puzzle_id in self.selected_ids:
            return False
        self.selected_ids.add(puzzle_id)
        self.selected_by_band[band][puzzle_id] = row
        raw_themes = (row.get("Themes") or "").split()
        canonical = canonical_themes(raw_themes)
        self.theme_counts.update(canonical)
        self.band_theme_counts[band].update(canonical)
        return True

    def _draw(self, band: str, theme: str) -> bool:
        pool = self.sorted_pools[band][theme]
        cursor = self.cursors[band][theme]
        while cursor < len(pool) and pool[cursor][1] in self.selected_ids:
            cursor += 1
        if cursor >= len(pool):
            self.cursors[band][theme] = cursor
            return False
        _, puzzle_id, row = pool[cursor]
        self.cursors[band][theme] = cursor + 1
        return self._add(band, puzzle_id, row)

    def _bands_by_fill_ratio(self) -> list[str]:
        return sorted(
            (
                band
                for band in BAND_TARGETS
                if len(self.selected_by_band[band]) < BAND_TARGETS[band]
            ),
            key=lambda band: (
                len(self.selected_by_band[band]) * 10000 // BAND_TARGETS[band],
                self.band_order[band],
            ),
        )

    def fill_global_theme_minimum(self, theme: str, minimum: int) -> None:
        while self.theme_counts[theme] < minimum:
            progressed = False
            for band in self._bands_by_fill_ratio():
                if self._draw(band, theme):
                    progressed = True
                    break
            if not progressed:
                logger.warning(
                    "Theme %s pool exhausted at %d (< %d global minimum)",
                    theme,
                    self.theme_counts[theme],
                    minimum,
                )
                break
        logger.info(
            "Theme %-16s global unique count %d (minimum %d)",
            theme,
            self.theme_counts[theme],
            minimum,
        )

    def fill_band_major_theme_minimums(self) -> None:
        for band, target in BAND_TARGETS.items():
            for theme in MAJOR_THEMES:
                while (
                    self.band_theme_counts[band][theme]
                    < THEME_SLOTS_PER_BAND_THEME
                    and len(self.selected_by_band[band]) < target
                ):
                    if not self._draw(band, theme):
                        logger.warning(
                            "Band %s theme %s pool exhausted at %d",
                            band,
                            theme,
                            self.band_theme_counts[band][theme],
                        )
                        break

    def fill_general(self) -> list[dict[str, str]]:
        for band, target in BAND_TARGETS.items():
            for _, puzzle_id, row in self.sorted_pools[band]["general"]:
                if len(self.selected_by_band[band]) >= target:
                    break
                self._add(band, puzzle_id, row)
            if len(self.selected_by_band[band]) < target:
                raise RuntimeError(
                    f"only {len(self.selected_by_band[band])} valid puzzles found for {band}"
                )
            logger.info("Band %-9s selected %d puzzles", band, len(self.selected_by_band[band]))

        ordered: list[dict[str, str]] = []
        for band in BAND_TARGETS:
            ordered.extend(
                self.selected_by_band[band][puzzle_id]
                for puzzle_id in sorted(self.selected_by_band[band])
            )
        return ordered


def _select_rows(
    pools: dict[str, dict[str, list[PoolItem]]],
) -> list[dict[str, str]]:
    selector = _Selector(pools)
    for theme, minimum in PRIORITY_THEME_MINIMUMS.items():
        selector.fill_global_theme_minimum(theme, minimum)
    for theme, minimum in SECONDARY_THEME_MINIMUMS.items():
        selector.fill_global_theme_minimum(theme, minimum)
    selector.fill_band_major_theme_minimums()
    return selector.fill_general()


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
    literal_themes: Counter[str] = Counter()
    canonical_theme_counts: Counter[str] = Counter()
    band_canonical: dict[str, set[str]] = {band: set() for band in BAND_TARGETS}
    for puzzle in iter_bundle_puzzles(output):
        validate_puzzle(puzzle)
        if puzzle["puzzle_id"] in seen:
            raise ValueError(f"duplicate puzzle id {puzzle['puzzle_id']}")
        seen.add(puzzle["puzzle_id"])
        band = rating_band(puzzle["rating"])
        bands[band] += 1
        literal_themes.update(puzzle["themes"])
        canonical = canonical_themes(puzzle["themes"])
        canonical_theme_counts.update(canonical)
        band_canonical[band].update(canonical)

    missing = set(MAJOR_THEMES) - set(canonical_theme_counts)
    if missing:
        raise ValueError(f"major themes missing from bundle: {sorted(missing)}")
    for band, target in BAND_TARGETS.items():
        if bands[band] != target:
            raise ValueError(
                f"band {band} has {bands[band]} puzzles (expected {target})"
            )
        missing_in_band = set(MAJOR_THEMES) - band_canonical[band]
        if missing_in_band:
            raise ValueError(
                f"major themes {sorted(missing_in_band)} missing from band {band}"
            )
    for theme, minimum in {
        **PRIORITY_THEME_MINIMUMS,
        **SECONDARY_THEME_MINIMUMS,
    }.items():
        if literal_themes[theme] < minimum:
            raise ValueError(
                f"theme {theme} has {literal_themes[theme]} puzzles (< {minimum})"
            )
    logger.info("Verified %d unique puzzles across bands %s", len(seen), dict(bands))
    summary_themes = [
        "mateIn2",
        "fork",
        "pin",
        "skewer",
        "mateIn3",
        "mateIn1",
        "discoveredAttack",
        "endgame",
        "middlegame",
        "mate",
        "advantage",
    ]
    logger.info(
        "Literal theme counts: %s",
        {theme: literal_themes[theme] for theme in summary_themes},
    )
    logger.info(
        "Canonical discovery count: %d",
        canonical_theme_counts["discovery"],
    )


def curate(source: Path, output: Path, seed: int = SEED) -> int:
    """Curate, write, and verify the bundle; return the puzzle count."""
    logger.info("Source %s (%s, seed %d)", SOURCE_URL, LICENSE, seed)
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
