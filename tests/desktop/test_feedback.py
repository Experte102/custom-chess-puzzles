"""Tests for the pre-filled GitHub issue links."""

from __future__ import annotations

import re
import sys
import tomllib
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from chess_puzzles import __version__
from chess_puzzles.desktop import feedback

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_version_matches_pyproject():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["version"] == __version__


@pytest.mark.parametrize(
    "url", [feedback.feedback_url(), feedback.puzzle_report_url("00abc", ["e2e4", "d2d4"])]
)
def test_links_fill_in_fields_of_an_existing_issue_form(url):
    query = {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}
    form = REPO_ROOT / ".github" / "ISSUE_TEMPLATE" / query.pop("template")
    ids = set(re.findall(r"^    id: (\w+)$", form.read_text(encoding="utf-8"), re.MULTILINE))
    assert query["version"] == __version__
    assert set(query) - {"title"} <= ids
    if "puzzle" in query:
        assert query["puzzle"].endswith("/00abc")
        assert query["moves"] == "e2e4 d2d4"


def test_packaged_linux_app_opens_browser_without_its_libraries(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/chess-puzzles")
    monkeypatch.setattr(feedback.subprocess, "Popen", lambda args, **kw: calls.append((args, kw)))
    assert feedback.open_url("https://example.com")
    ((args, options),) = calls
    assert args == ["xdg-open", "https://example.com"]
    assert "LD_LIBRARY_PATH" not in options["env"]


def test_browser_failure_is_reported(monkeypatch):
    def fail(_url):
        raise webbrowser.Error("no browser")

    monkeypatch.setattr(webbrowser, "open", fail)
    assert not feedback.open_url("https://example.com")
