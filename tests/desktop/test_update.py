from __future__ import annotations

import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from chess_puzzles import SAVE_FORMAT, __version__
from chess_puzzles.data import repository
from chess_puzzles.data.repository import Database, NewerSaveError
from chess_puzzles.desktop import update


def release(version: str, save_format: int = SAVE_FORMAT) -> str:
    return json.dumps({"version": version, "save_format": save_format})


def test_only_newer_versions_are_updates():
    assert update.parse_update(release(__version__)) is None
    assert update.parse_update(release("0.0.9")) is None
    found = update.parse_update(release("99.10.0"))
    assert found.version == "99.10.0"
    assert not found.changes_saves
    assert update.parse_update(release("99.0.0", SAVE_FORMAT + 1)).changes_saves
    assert update.version_key("0.10.0") > update.version_key("0.9.9")


@pytest.mark.parametrize("text", ["", "[]", "{}", "<html>", release("1.0.0; rm"), release("v2")])
def test_unexpected_answers_are_rejected(text):
    with pytest.raises(ValueError):
        update.parse_update(text)


@pytest.fixture
def server():
    answer = {"status": 200, "body": release("99.0.0")}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(answer["status"])
            self.end_headers()
            self.wfile.write(answer["body"].encode())

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    answer["url"] = f"http://127.0.0.1:{httpd.server_port}/update.json"
    yield answer
    httpd.shutdown()
    httpd.server_close()


def test_fetch_update(server):
    assert update.fetch_update(server["url"]).version == "99.0.0"
    server["status"] = 404
    assert update.fetch_update(server["url"]) is None
    server["status"] = 500
    with pytest.raises(OSError):
        update.fetch_update(server["url"])


def test_checker_reports_failure_quietly(monkeypatch):
    def offline():
        raise OSError("offline")

    monkeypatch.setattr(update, "fetch_update", offline)
    checker = update.UpdateChecker()
    checker._run()
    assert (checker.status, checker.update) == ("failed", None)


@pytest.fixture
def save(tmp_path, monkeypatch):
    """A small save with one collection; the puzzle import is skipped."""
    monkeypatch.setattr(Database, "_import_bundle", lambda self, connection, progress: None)
    path = tmp_path / "puzzles.db"
    db = Database(path)
    db.initialize()
    with sqlite3.connect(path) as raw:
        raw.execute("CREATE TABLE marker (value TEXT)")
    db.close()
    return path


def add_collection(path):
    raw = sqlite3.connect(path)
    columns = raw.execute("PRAGMA table_info(sets)").fetchall()
    values = [None if c[5] else (1 if "INT" in c[2] else "x") for c in columns]
    raw.execute(f"INSERT INTO sets VALUES ({','.join('?' * len(values))})", values)
    raw.commit()
    raw.close()


def reopen(path):
    db = Database(path)
    try:
        db.initialize()
    finally:
        db.close()


def backups(path):
    return sorted(p.name for p in path.parent.glob("backups/*"))


def test_backup_only_when_the_version_changes_and_there_is_progress(save, monkeypatch):
    monkeypatch.setattr(repository, "__version__", "50.0.0")
    reopen(save)
    assert backups(save) == []  # no collections yet
    add_collection(save)
    reopen(save)
    assert backups(save) == []  # same version
    for version in ("51.0.0", "52.0.0", "53.0.0", "54.0.0"):
        monkeypatch.setattr(repository, "__version__", version)
        reopen(save)
    names = backups(save)
    assert len(names) == repository.BACKUPS_KEPT
    assert names[-1] == "puzzles-from-53.0.0.db"
    copy = sqlite3.connect(save.parent / "backups" / names[-1])
    assert copy.execute("SELECT COUNT(*) FROM sets").fetchone()[0] == 1
    copy.close()


def test_a_newer_save_is_refused_unchanged(save, monkeypatch):
    add_collection(save)
    raw = sqlite3.connect(save)
    raw.execute("UPDATE app_meta SET value = ? WHERE key = 'save_format'", (str(SAVE_FORMAT + 1),))
    raw.execute("UPDATE app_meta SET value = '99.0.0' WHERE key = 'app_version'")
    raw.commit()
    raw.close()
    before = save.read_bytes()
    with pytest.raises(NewerSaveError, match=r"99\.0\.0"):
        reopen(save)
    assert save.read_bytes() == before
    assert backups(save) == []


def test_a_failed_backup_does_not_block_the_app(save, monkeypatch):
    add_collection(save)
    (save.parent / "backups").write_text("a file is in the way")
    monkeypatch.setattr(repository, "__version__", "50.0.0")
    reopen(save)
