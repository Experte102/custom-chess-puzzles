"""Tests for scripts/check_env.py diagnostics."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("check_env", REPO_ROOT / "scripts" / "check_env.py")
assert _spec is not None and _spec.loader is not None
check_env = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_env)


def test_check_env_cli_json_passes_in_test_env():
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "check_env.py"), "--json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    names = {item["name"] for item in payload["checks"]}
    assert {"module:chess_puzzles", "module:pygame", "editable_pth_targets"} <= names


def test_check_pth_targets_detects_deleted_worktree(tmp_path):
    existing = tmp_path / "existing_src"
    existing.mkdir()
    missing = tmp_path / "removed_worktree" / "src"
    pth = tmp_path / "__editable__.chess_puzzles-0.1.0.pth"
    pth.write_text(f"import __editable___chess_puzzles\n{existing}\n{missing}\n", encoding="utf-8")

    result = check_env.check_pth_targets(purelib=tmp_path)
    assert result["ok"] is False
    assert str(missing) in result["detail"]
    assert str(existing) not in result["detail"]
    assert "pip install -e" in result["fix"]


def test_check_pth_targets_ignores_import_lines_and_comments(tmp_path):
    pth = tmp_path / "example.pth"
    pth.write_text("# comment\nimport sys; sys.path.append('x')\n", encoding="utf-8")
    result = check_env.check_pth_targets(purelib=tmp_path)
    assert result["ok"] is True


def test_check_bundle_detects_missing_file(tmp_path):
    result = check_env.check_bundle(repo_root=tmp_path)
    assert result["ok"] is False
    assert result["fix"]
