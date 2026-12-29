"""Looks for a newer release; never downloads or installs anything itself."""

from __future__ import annotations

import json
import logging
import re
import ssl
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass

import certifi

from chess_puzzles import SAVE_FORMAT, __version__

logger = logging.getLogger(__name__)

RELEASES = "https://github.com/RedBlue-Games/custom-chess-puzzles/releases"
DOWNLOAD_PAGE = f"{RELEASES}/latest"
# Written by .github/workflows/release.yml; drafts are not visible here.
INFO_URL = f"{RELEASES}/latest/download/update.json"


@dataclass(frozen=True)
class Update:
    version: str
    save_format: int

    @property
    def changes_saves(self) -> bool:
        """True when older versions cannot open the progress after this update."""
        return self.save_format > SAVE_FORMAT


def version_key(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}", version):
        raise ValueError(f"Unexpected version {version[:40]!r}")
    return tuple(int(part) for part in version.split("."))


def parse_update(text: str) -> Update | None:
    """Return the published release when it is newer than this app."""
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Unexpected update information")  # noqa: TRY004
    update = Update(str(data.get("version")), int(data.get("save_format", 1)))
    return update if version_key(update.version) > version_key(__version__) else None


def fetch_update(url: str = INFO_URL, timeout: float = 10.0) -> Update | None:
    """Ask GitHub for the latest release; raises OSError or ValueError on failure."""
    context = ssl.create_default_context()
    # A packaged app on macOS or Linux may not find the system's certificates.
    context.load_verify_locations(certifi.where())
    request = urllib.request.Request(url, headers={"User-Agent": "chess-puzzles"})
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            return parse_update(response.read(10_000).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:  # the latest release predates update information
            return None
        raise


class UpdateChecker:
    """Checks on a background thread; the UI reads ``status`` and ``update``."""

    def __init__(self) -> None:
        self.status = "idle"  # idle, checking, current, available, failed
        self.update: Update | None = None

    def start(self) -> None:
        if self.status != "checking":
            self.status = "checking"
            threading.Thread(target=self._run, name="update-check", daemon=True).start()

    def _run(self) -> None:
        try:
            self.update = fetch_update()
        except (OSError, ValueError, TypeError) as exc:
            logger.info("Update check failed: %s", exc)
            self.status = "failed"
        else:
            self.status = "available" if self.update else "current"
