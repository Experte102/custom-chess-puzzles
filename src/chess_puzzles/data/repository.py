"""SQLite persistence for puzzles, sets, progress, attempts, and sessions."""

from __future__ import annotations

import json
import logging
import random
import sqlite3
import zlib
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

from chess_puzzles import SAVE_FORMAT, __version__

from .bundle import bundle_path, iter_bundle_puzzles, validate_puzzle

logger = logging.getLogger(__name__)

PROGRESS_EVERY = 500  # imported puzzles between progress reports
BACKUPS_KEPT = 3


class NewerSaveError(RuntimeError):
    """The database was written by a version whose save format is unknown here."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS puzzles (
    puzzle_id TEXT PRIMARY KEY,
    fen TEXT NOT NULL,
    moves_uci TEXT NOT NULL,
    rating INTEGER NOT NULL,
    rating_deviation INTEGER NOT NULL,
    popularity INTEGER NOT NULL,
    plays INTEGER NOT NULL,
    themes TEXT NOT NULL,
    game_url TEXT NOT NULL,
    opening_tags TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sets (
    set_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    rating_min INTEGER,
    rating_max INTEGER,
    themes_any TEXT NOT NULL,
    count INTEGER NOT NULL,
    seed INTEGER NOT NULL,
    mastery_target INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'mastery'
);
CREATE TABLE IF NOT EXISTS progress (
    set_id INTEGER NOT NULL,
    puzzle_id TEXT NOT NULL,
    correct_streak INTEGER NOT NULL,
    graduated INTEGER NOT NULL,
    attempts INTEGER NOT NULL,
    last_attempt_at TEXT,
    PRIMARY KEY (set_id, puzzle_id)
);
CREATE TABLE IF NOT EXISTS attempts (
    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    set_id INTEGER NOT NULL,
    session_id INTEGER NOT NULL,
    puzzle_id TEXT NOT NULL,
    solved INTEGER NOT NULL,
    moves_played TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    occurred_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    set_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    puzzles_attempted INTEGER NOT NULL,
    solved INTEGER NOT NULL,
    failed INTEGER NOT NULL,
    accuracy REAL NOT NULL,
    duration_ms INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS session_state (
    session_id INTEGER PRIMARY KEY,
    state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS set_puzzles (
    set_id INTEGER NOT NULL,
    position INTEGER NOT NULL,
    puzzle_id TEXT NOT NULL,
    PRIMARY KEY (set_id, position)
);
CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

PUZZLE_COLUMNS = (
    "puzzle_id",
    "fen",
    "moves_uci",
    "rating",
    "rating_deviation",
    "popularity",
    "plays",
    "themes",
    "game_url",
    "opening_tags",
)


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def _dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _load_list(value: str | None) -> list:
    loaded = json.loads(value) if value else []
    return loaded if isinstance(loaded, list) else []


class Database:
    """Own a local SQLite database and provide the repository API."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self._connection: sqlite3.Connection | None = None
        logger.debug("Database created for %s", self.db_path)

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(self.db_path)
            self._connection.row_factory = sqlite3.Row
            logger.debug("Opened database at %s", self.db_path)
        return self._connection

    def initialize(self, progress: Callable[[int], None] | None = None) -> None:
        """Create the schema and add puzzles from a new bundle; repeated calls are safe.

        ``PRAGMA user_version`` holds the checksum of the last imported bundle, so a
        database created with an older bundle gains the new puzzles on next start.
        ``progress`` receives the number of puzzles added so far during an import.

        Saved progress is backed up before another app version touches it, and
        ``NewerSaveError`` is raised, without changes, for an unknown save format.
        """
        connection = self._require_connection()
        self._protect_save(connection)
        connection.executescript(SCHEMA)
        self._add_set_mode(connection)
        self._import_bundle(connection, progress)
        with connection:
            connection.executemany(
                "INSERT OR REPLACE INTO app_meta (key, value) VALUES (?, ?)",
                [("save_format", str(SAVE_FORMAT)), ("app_version", __version__)],
            )

    @staticmethod
    def _add_set_mode(connection: sqlite3.Connection) -> None:
        """Databases from before timed rounds lack the column; older versions ignore it."""
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(sets)")}
        if "mode" not in columns:
            with connection:
                connection.execute("ALTER TABLE sets ADD COLUMN mode TEXT NOT NULL DEFAULT 'mastery'")

    def _protect_save(self, connection: sqlite3.Connection) -> None:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        meta: dict[str, str] = {}
        if "app_meta" in tables:
            meta = {row["key"]: row["value"] for row in connection.execute("SELECT key, value FROM app_meta")}
        version = meta.get("app_version")
        if int(meta.get("save_format", 1)) > SAVE_FORMAT:
            raise NewerSaveError(version or "a newer version")
        if version == __version__ or "sets" not in tables:
            return
        if connection.execute("SELECT 1 FROM sets LIMIT 1").fetchone():
            self._back_up(connection, version or "first-versions")

    def _back_up(self, connection: sqlite3.Connection, version: str) -> None:
        folder = self.db_path.parent / "backups"
        target = folder / f"{self.db_path.stem}-from-{version}.db"
        partial = target.with_suffix(".tmp")
        try:
            folder.mkdir(exist_ok=True)
            partial.unlink(missing_ok=True)
            copy = sqlite3.connect(partial)
            try:
                connection.backup(copy)
            finally:
                copy.close()
            partial.replace(target)
            backups = sorted(folder.glob(f"{self.db_path.stem}-from-*.db"), key=lambda p: p.stat().st_mtime)
            for old in backups[:-BACKUPS_KEPT]:
                old.unlink()
        except (OSError, sqlite3.Error):
            # Updates only add data, so a full disk must not block the app.
            logger.exception("Could not back up %s", self.db_path)
        else:
            logger.info("Backed up progress to %s", target)

    def _import_bundle(
        self, connection: sqlite3.Connection, progress: Callable[[int], None] | None
    ) -> None:
        source = bundle_path()
        version = (zlib.crc32(source.read_bytes()) & 0x7FFFFFFF) or 1
        if connection.execute("PRAGMA user_version").fetchone()[0] == version:
            logger.info("Puzzle bundle already loaded; skipping")
            return

        existing = {row[0] for row in connection.execute("SELECT puzzle_id FROM puzzles")}
        logger.info("Loading puzzle bundle from %s", source)
        insert = """
            INSERT OR IGNORE INTO puzzles (
                puzzle_id, fen, moves_uci, rating, rating_deviation, popularity,
                plays, themes, game_url, opening_tags
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        loaded = 0
        with connection:
            if existing:
                self._pin_set_puzzles(connection)
            for puzzle in iter_bundle_puzzles(source):
                if puzzle["puzzle_id"] in existing:
                    continue
                try:
                    validate_puzzle(puzzle)
                except ValueError:
                    logger.error("Invalid bundled puzzle %r", puzzle.get("puzzle_id"))
                    raise
                connection.execute(
                    insert,
                    (
                        puzzle["puzzle_id"],
                        puzzle["fen"],
                        _dump(puzzle["moves_uci"]),
                        puzzle["rating"],
                        puzzle["rating_deviation"],
                        puzzle["popularity"],
                        puzzle["plays"],
                        _dump(puzzle["themes"]),
                        puzzle["game_url"],
                        _dump(puzzle["opening_tags"]),
                    ),
                )
                if progress and loaded % PROGRESS_EVERY == 0:
                    progress(loaded)
                loaded += 1
            connection.execute(f"PRAGMA user_version = {version}")
        logger.info("Loaded %d puzzles into %s", loaded, self.db_path)

    def _pin_set_puzzles(self, connection: sqlite3.Connection) -> None:
        """Freeze which puzzles existing sets contain before the pool grows.

        Sets store filters and a seed, so sampling a larger pool would otherwise
        swap out the puzzles a user is repeating.
        """
        for training_set in self.list_sets():
            set_id = training_set["set_id"]
            if self._pinned_puzzle_ids(set_id):
                continue
            connection.executemany(
                "INSERT INTO set_puzzles (set_id, position, puzzle_id) VALUES (?, ?, ?)",
                [
                    (set_id, position, puzzle["puzzle_id"])
                    for position, puzzle in enumerate(self.find_puzzles(training_set))
                ],
            )

    def _pinned_puzzle_ids(self, set_id: int | None) -> list[str]:
        if set_id is None:
            return []
        rows = self._require_connection().execute(
            "SELECT puzzle_id FROM set_puzzles WHERE set_id = ? ORDER BY position", (set_id,)
        )
        return [row[0] for row in rows]

    def close(self) -> None:
        """Close the SQLite connection if it is open."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None
            logger.debug("Closed database at %s", self.db_path)

    @staticmethod
    def _puzzle_from_row(row: sqlite3.Row) -> dict:
        return {
            "puzzle_id": row["puzzle_id"],
            "fen": row["fen"],
            "moves_uci": _load_list(row["moves_uci"]),
            "rating": row["rating"],
            "rating_deviation": row["rating_deviation"],
            "popularity": row["popularity"],
            "plays": row["plays"],
            "themes": _load_list(row["themes"]),
            "game_url": row["game_url"],
            "opening_tags": _load_list(row["opening_tags"]),
        }

    def find_puzzles(self, spec: dict) -> list[dict]:
        """Filter puzzles by rating/themes and sample deterministically by seed.

        A saved set that predates a bundle upgrade returns its pinned puzzles.
        """
        connection = self._require_connection()
        pinned = self._pinned_puzzle_ids(spec.get("set_id"))
        if pinned:
            found = (self.get_puzzle(puzzle_id) for puzzle_id in pinned)
            return [puzzle for puzzle in found if puzzle is not None]
        rating_min = spec.get("rating_min")
        rating_max = spec.get("rating_max")
        themes_any = set(spec.get("themes_any") or [])

        matches: list[sqlite3.Row] = []
        rows = connection.execute(
            "SELECT * FROM puzzles ORDER BY puzzle_id"
        )
        for row in rows:
            if rating_min is not None and row["rating"] < rating_min:
                continue
            if rating_max is not None and row["rating"] > rating_max:
                continue
            if themes_any and not themes_any.intersection(_load_list(row["themes"])):
                continue
            matches.append(row)

        count = max(0, int(spec.get("count", 0)))
        sample_size = min(count, len(matches))
        rng = random.Random(spec.get("seed"))
        selected = [self._puzzle_from_row(row) for row in rng.sample(matches, sample_size)]
        logger.debug(
            "find_puzzles matched=%d selected=%d seed=%r",
            len(matches),
            sample_size,
            spec.get("seed"),
        )
        return selected

    def get_puzzle(self, puzzle_id: str) -> dict | None:
        """Return one puzzle by ID, or None when absent."""
        row = self._require_connection().execute(
            "SELECT * FROM puzzles WHERE puzzle_id = ?", (puzzle_id,)
        ).fetchone()
        return self._puzzle_from_row(row) if row is not None else None

    def save_set(self, spec: dict) -> dict:
        """Persist a TrainingSet spec and fill in its assigned set_id."""
        record = {
            "set_id": spec.get("set_id"),
            "name": spec.get("name", ""),
            "rating_min": spec.get("rating_min"),
            "rating_max": spec.get("rating_max"),
            "themes_any": list(spec.get("themes_any") or []),
            "count": int(spec.get("count", 1)),
            "seed": int(spec.get("seed", 0)),
            "mastery_target": int(spec.get("mastery_target", 1)),
            "created_at": spec.get("created_at") or _utc_now(),
            "mode": spec.get("mode") or "mastery",
        }
        connection = self._require_connection()
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO sets (
                    set_id, name, rating_min, rating_max, themes_any, count, seed,
                    mastery_target, created_at, mode
                ) VALUES (
                    :set_id, :name, :rating_min, :rating_max, :themes_any, :count,
                    :seed, :mastery_target, :created_at, :mode
                )
                ON CONFLICT(set_id) DO UPDATE SET
                    name = excluded.name,
                    rating_min = excluded.rating_min,
                    rating_max = excluded.rating_max,
                    themes_any = excluded.themes_any,
                    count = excluded.count,
                    seed = excluded.seed,
                    mastery_target = excluded.mastery_target,
                    created_at = excluded.created_at,
                    mode = excluded.mode
                """,
                {**record, "themes_any": _dump(record["themes_any"])},
            )
            if record["set_id"] is None:
                record["set_id"] = cursor.lastrowid
            else:
                # Changed filters must take effect, so drop any pinned puzzles.
                connection.execute(
                    "DELETE FROM set_puzzles WHERE set_id = ?", (record["set_id"],)
                )
        logger.debug("Saved set %s", record["set_id"])
        return record

    @staticmethod
    def _set_from_row(row: sqlite3.Row) -> dict:
        return {
            "set_id": row["set_id"],
            "name": row["name"],
            "rating_min": row["rating_min"],
            "rating_max": row["rating_max"],
            "themes_any": _load_list(row["themes_any"]),
            "count": row["count"],
            "seed": row["seed"],
            "mastery_target": row["mastery_target"],
            "created_at": row["created_at"],
            "mode": row["mode"],
        }

    def get_set(self, set_id: int) -> dict | None:
        """Return one set by ID, or None when absent."""
        row = self._require_connection().execute(
            "SELECT * FROM sets WHERE set_id = ?", (set_id,)
        ).fetchone()
        return self._set_from_row(row) if row is not None else None

    def list_sets(self) -> list[dict]:
        """Return all persisted sets in ID order."""
        rows = self._require_connection().execute(
            "SELECT * FROM sets ORDER BY set_id"
        ).fetchall()
        return [self._set_from_row(row) for row in rows]

    def delete_set(self, set_id: int) -> None:
        """Permanently delete a set with its progress, attempts, and sessions."""
        connection = self._require_connection()
        with connection:
            connection.execute(
                "DELETE FROM session_state WHERE session_id IN "
                "(SELECT session_id FROM sessions WHERE set_id = ?)",
                (set_id,),
            )
            for table in ("attempts", "sessions", "progress", "set_puzzles", "sets"):
                connection.execute(f"DELETE FROM {table} WHERE set_id = ?", (set_id,))
        logger.info("Deleted set %s", set_id)

    def save_progress(self, progress: dict) -> None:
        """Insert or replace progress for one puzzle in one set."""
        self.save_progress_many([progress])

    def save_progress_many(self, items: Iterable[dict]) -> None:
        """Insert or replace progress records in a single transaction."""
        records = [
            {
                "set_id": int(progress["set_id"]),
                "puzzle_id": progress["puzzle_id"],
                "correct_streak": int(progress.get("correct_streak", 0)),
                "graduated": int(bool(progress.get("graduated", False))),
                "attempts": int(progress.get("attempts", 0)),
                "last_attempt_at": progress.get("last_attempt_at"),
            }
            for progress in items
        ]
        connection = self._require_connection()
        with connection:
            connection.executemany(
                """
                INSERT INTO progress (
                    set_id, puzzle_id, correct_streak, graduated, attempts,
                    last_attempt_at
                ) VALUES (
                    :set_id, :puzzle_id, :correct_streak, :graduated, :attempts,
                    :last_attempt_at
                )
                ON CONFLICT(set_id, puzzle_id) DO UPDATE SET
                    correct_streak = excluded.correct_streak,
                    graduated = excluded.graduated,
                    attempts = excluded.attempts,
                    last_attempt_at = excluded.last_attempt_at
                """,
                records,
            )
        logger.debug("Saved progress of %d puzzles", len(records))

    @staticmethod
    def _progress_from_row(row: sqlite3.Row) -> dict:
        return {
            "puzzle_id": row["puzzle_id"],
            "set_id": row["set_id"],
            "correct_streak": row["correct_streak"],
            "graduated": bool(row["graduated"]),
            "attempts": row["attempts"],
            "last_attempt_at": row["last_attempt_at"],
        }

    def get_progress(self, set_id: int) -> list[dict]:
        """Return all progress records for a set in puzzle ID order."""
        rows = self._require_connection().execute(
            "SELECT * FROM progress WHERE set_id = ? ORDER BY puzzle_id", (set_id,)
        ).fetchall()
        return [self._progress_from_row(row) for row in rows]

    def save_attempt(self, attempt: dict) -> dict:
        """Persist an AttemptRecord and fill in its assigned attempt_id."""
        record = {
            "attempt_id": attempt.get("attempt_id"),
            "set_id": int(attempt["set_id"]),
            "session_id": int(attempt["session_id"]),
            "puzzle_id": attempt["puzzle_id"],
            "solved": int(bool(attempt["solved"])),
            "moves_played": _dump(list(attempt.get("moves_played") or [])),
            "duration_ms": int(attempt.get("duration_ms", 0)),
            "occurred_at": attempt.get("occurred_at") or _utc_now(),
        }
        connection = self._require_connection()
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO attempts (
                    attempt_id, set_id, session_id, puzzle_id, solved, moves_played,
                    duration_ms, occurred_at
                ) VALUES (
                    :attempt_id, :set_id, :session_id, :puzzle_id, :solved,
                    :moves_played, :duration_ms, :occurred_at
                )
                ON CONFLICT(attempt_id) DO UPDATE SET
                    set_id = excluded.set_id,
                    session_id = excluded.session_id,
                    puzzle_id = excluded.puzzle_id,
                    solved = excluded.solved,
                    moves_played = excluded.moves_played,
                    duration_ms = excluded.duration_ms,
                    occurred_at = excluded.occurred_at
                """,
                record,
            )
            attempt_id = cursor.lastrowid
        result = {**attempt, **record}
        result["attempt_id"] = attempt_id
        result["solved"] = bool(record["solved"])
        result["moves_played"] = _load_list(record["moves_played"])
        logger.debug("Saved attempt %s", result["attempt_id"])
        return result

    @staticmethod
    def _attempt_from_row(row: sqlite3.Row) -> dict:
        return {
            "attempt_id": row["attempt_id"],
            "set_id": row["set_id"],
            "session_id": row["session_id"],
            "puzzle_id": row["puzzle_id"],
            "solved": bool(row["solved"]),
            "moves_played": _load_list(row["moves_played"]),
            "duration_ms": row["duration_ms"],
            "occurred_at": row["occurred_at"],
        }

    def get_attempts(self, set_id: int | None = None) -> list[dict]:
        """Return attempts in ID order, optionally restricted to one set."""
        if set_id is None:
            rows = self._require_connection().execute(
                "SELECT * FROM attempts ORDER BY attempt_id"
            ).fetchall()
        else:
            rows = self._require_connection().execute(
                "SELECT * FROM attempts WHERE set_id = ? ORDER BY attempt_id",
                (set_id,),
            ).fetchall()
        return [self._attempt_from_row(row) for row in rows]

    def save_session(self, session: dict) -> dict:
        """Persist a SessionSummary and fill in its assigned session_id."""
        record = {
            "session_id": session.get("session_id"),
            "set_id": int(session["set_id"]),
            "started_at": session.get("started_at") or _utc_now(),
            "finished_at": session.get("finished_at") or _utc_now(),
            "puzzles_attempted": int(session.get("puzzles_attempted", 0)),
            "solved": int(session.get("solved", 0)),
            "failed": int(session.get("failed", 0)),
            "accuracy": float(session.get("accuracy", 0.0)),
            "duration_ms": int(session.get("duration_ms", 0)),
        }
        connection = self._require_connection()
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO sessions (
                    session_id, set_id, started_at, finished_at, puzzles_attempted,
                    solved, failed, accuracy, duration_ms
                ) VALUES (
                    :session_id, :set_id, :started_at, :finished_at,
                    :puzzles_attempted, :solved, :failed, :accuracy, :duration_ms
                )
                ON CONFLICT(session_id) DO UPDATE SET
                    set_id = excluded.set_id,
                    started_at = excluded.started_at,
                    finished_at = excluded.finished_at,
                    puzzles_attempted = excluded.puzzles_attempted,
                    solved = excluded.solved,
                    failed = excluded.failed,
                    accuracy = excluded.accuracy,
                    duration_ms = excluded.duration_ms
                """,
                record,
            )
            session_id = cursor.lastrowid
        result = {**session, **record}
        result["session_id"] = session_id
        logger.debug("Saved session %s", result["session_id"])
        return result

    @staticmethod
    def _session_from_row(row: sqlite3.Row) -> dict:
        return {
            "session_id": row["session_id"],
            "set_id": row["set_id"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "puzzles_attempted": row["puzzles_attempted"],
            "solved": row["solved"],
            "failed": row["failed"],
            "accuracy": row["accuracy"],
            "duration_ms": row["duration_ms"],
        }

    def get_session(self, session_id: int) -> dict | None:
        """Return one session by ID, or None when absent."""
        row = self._require_connection().execute(
            "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        return self._session_from_row(row) if row is not None else None

    def save_session_state(self, session_id: int, state: dict) -> None:
        """Store arbitrary session state as JSON."""
        connection = self._require_connection()
        with connection:
            connection.execute(
                """
                INSERT INTO session_state (session_id, state) VALUES (?, ?)
                ON CONFLICT(session_id) DO UPDATE SET state = excluded.state
                """,
                (session_id, _dump(state)),
            )
        logger.debug("Saved state for session %s", session_id)

    def load_session_state(self, session_id: int) -> dict | None:
        """Load session state previously written as JSON."""
        row = self._require_connection().execute(
            "SELECT state FROM session_state WHERE session_id = ?", (session_id,)
        ).fetchone()
        return json.loads(row["state"]) if row is not None else None

    def list_sessions(self, set_id: int | None = None) -> list[dict]:
        """Return sessions in ID order, optionally restricted to one set."""
        if set_id is None:
            rows = self._require_connection().execute(
                "SELECT * FROM sessions ORDER BY session_id"
            ).fetchall()
        else:
            rows = self._require_connection().execute(
                "SELECT * FROM sessions WHERE set_id = ? ORDER BY session_id",
                (set_id,),
            ).fetchall()
        return [self._session_from_row(row) for row in rows]
