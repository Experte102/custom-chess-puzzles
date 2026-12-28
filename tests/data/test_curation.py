"""The curation pools must sample by hash rank, not by source order."""

from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "curate_puzzles.py"


def test_pool_keeps_lowest_ranks_regardless_of_source_order():
    spec = importlib.util.spec_from_file_location("curate_puzzles", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    ids = [f"p{i}" for i in range(100)]
    ranked = sorted(ids, key=lambda pid: script._rank(pid, 1))
    for order in (ids, ids[::-1]):
        heap: list = []
        for pid in order:
            script._consider(heap, 10, script._rank(pid, 1), pid, {}, dict.fromkeys(ids, True))
        assert {item[1] for item in heap} == set(ranked[:10])
