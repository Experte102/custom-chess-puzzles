"""Pre-filled GitHub issues; nothing is sent until the user submits the page."""

from __future__ import annotations

import logging
import platform
import subprocess
import sys
import webbrowser
from urllib.parse import urlencode

from chess_puzzles import __version__
from chess_puzzles.desktop.engine import system_environment

logger = logging.getLogger(__name__)

NEW_ISSUE_URL = "https://github.com/RedBlue-Games/custom-chess-puzzles/issues/new"


def _issue_url(template: str, **fields: str) -> str:
    # The field names are the ids in .github/ISSUE_TEMPLATE.
    system = f"{platform.system()} {platform.release()} ({platform.machine()})"
    query = {"template": template, **fields, "version": __version__, "system": system}
    return f"{NEW_ISSUE_URL}?{urlencode(query)}"


def feedback_url() -> str:
    return _issue_url("feedback.yml")


def puzzle_report_url(puzzle_id: str, moves: list[str]) -> str:
    return _issue_url(
        "puzzle.yml",
        title=f"Puzzle {puzzle_id}: ",
        puzzle=f"https://lichess.org/training/{puzzle_id}",
        moves=" ".join(moves),
    )


def open_url(url: str) -> bool:
    """Open ``url`` in the default browser; return False when that fails."""
    try:
        if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
            # The browser must not load the packaged app's libraries.
            subprocess.Popen(["xdg-open", url], env=system_environment(), start_new_session=True)
            return True
        return webbrowser.open(url)
    except (OSError, webbrowser.Error):
        logger.exception("Could not open the browser")
        return False
