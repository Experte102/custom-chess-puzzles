"""Stats screen and the puzzle cards that open a past puzzle for review."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import chess

from chess_puzzles.core import stats as stats_core
from chess_puzzles.core import validation
from chess_puzzles.desktop.widgets import (
    Button,
    format_duration_ms,
    theme_category,
    theme_label,
)

CARDS_PER_PAGE = 6
CARD_BOARD = 168


def local_time(timestamp: str) -> datetime:
    """Convert a stored UTC timestamp to the user's time zone."""
    return datetime.fromisoformat(timestamp).astimezone()


def describe_day(timestamp: str, now: datetime | None = None) -> str:
    when = local_time(timestamp)
    days = ((now or datetime.now().astimezone()).date() - when.date()).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    return f"{when.day} {when:%b %Y}"


def main_theme(themes: list[str]) -> str:
    """Pick the most telling theme: a named mate or tactic before phases and tags."""

    def rank(slug: str) -> int:
        if slug == "mate":
            return 2
        return {"Mates": 0, "Tactics": 1, "Endgames": 3}.get(theme_category(slug), 4)

    return theme_label(min(themes, key=rank)) if themes else "Puzzle"


class StatsView:
    """Stats methods mixed into ``DesktopApp``."""

    def show_stats(self) -> None:
        attempts = self.db.get_attempts()
        self.puzzle_attempts: dict[str, list[dict[str, Any]]] = {}
        for attempt in attempts:
            self.puzzle_attempts.setdefault(attempt["puzzle_id"], []).append(attempt)
        puzzles = {pid: self.db.get_puzzle(pid) for pid in self.puzzle_attempts}
        sessions = self.db.list_sessions()
        # Days are counted in local time, so late-evening practice lands on the right day.
        local = [{**a, "occurred_at": local_time(a["occurred_at"]).isoformat()} for a in attempts]
        self.stats_snapshot = stats_core.build_stats(
            {pid: puzzle for pid, puzzle in puzzles.items() if puzzle},
            local,
            sessions,
            datetime.now().astimezone(),
        )
        names = {spec["set_id"]: spec["name"] for spec in self.db.list_sets()}
        self.stats_sessions = [
            (f"{names.get(s['set_id'], 'Collection')}, {describe_day(s['started_at'])}", s)
            for s in reversed(sessions)
            if s["puzzles_attempted"]
        ]
        if self.screen_name != "stats":
            self._stats_origin = self.screen_name if self.screen_name in ("solve", "summary") else "home"
        self.cards_page = 0
        self.screen_name = "stats"

    def _leave_stats(self) -> None:
        if self._stats_origin == "home":
            self._handle_action("back_home")
        else:
            self.screen_name = self._stats_origin

    def _recent_puzzles(self) -> list[str]:
        """Practised puzzles, most recent first, optionally only those missed last time."""
        by_time = sorted(self.puzzle_attempts, key=lambda p: self.puzzle_attempts[p][-1]["attempt_id"], reverse=True)
        if self.cards_missed_only:
            return [pid for pid in by_time if not self.puzzle_attempts[pid][-1]["solved"]]
        return by_time

    def _draw_tiles(self, tiles: list[tuple[str, str]], y: int) -> None:
        gap = 16
        width = (1200 - gap * (len(tiles) - 1)) // len(tiles)
        for index, (label, value) in enumerate(tiles):
            x = 40 + index * (width + gap)
            self._draw_panel((x, y, width, 92))
            self._draw_text(label, (x + 18, y + 12), font=self.font_small, color=self._color("muted"), max_width=width - 30)
            self._draw_text(value, (x + 18, y + 42), font=self.font_mid, max_width=width - 30)

    def _draw_stats(self) -> list[Button]:
        snap = self.stats_snapshot or {}
        small, muted = self.font_small, self._color("muted")
        attempts = snap.get("total_attempts", 0)
        self._draw_header("Stats", f"{len(self.puzzle_attempts)} different puzzles practised, {attempts} attempts in total")
        fastest = snap.get("fastest_solve_ms")
        self._draw_tiles(
            [
                ("Correct attempts", f"{snap.get('total_solved', 0)} of {attempts}"),
                ("Accuracy", f"{snap.get('overall_accuracy', 0.0) * 100:.0f}%" if attempts else "-"),
                ("Days in a row", f"{snap.get('current_daily_streak', 0)} (best {snap.get('longest_daily_streak', 0)})"),
                ("Most correct in a row", str(snap.get("longest_solve_streak", 0))),
                ("Fastest solve", format_duration_ms(fastest) if fastest is not None else "-"),
            ],
            104,
        )

        def bucket_text(bucket) -> str:
            if not bucket["attempts"]:
                return "-"
            return f"{bucket['solved']}/{bucket['attempts']}  ({bucket['accuracy'] * 100:.0f}%)"

        by_theme = sorted((snap.get("by_theme") or {}).items(), key=lambda kv: (-kv[1]["attempts"], kv[0]))
        columns = [
            ("Most practised themes", [(theme_label(t), bucket_text(b)) for t, b in by_theme if b["attempts"]]),
            ("Puzzle rating", [(band, bucket_text(b)) for band, b in (snap.get("by_rating_band") or {}).items()]),
            (
                "Recent runs",
                [
                    (label, f"{s['solved']}/{s['puzzles_attempted']}  ({s['accuracy'] * 100:.0f}%)")
                    for label, s in self.stats_sessions
                ],
            ),
        ]
        for index, (title, rows) in enumerate(columns):
            x = 40 + index * 405
            self._draw_panel((x, 212, 390, 222))
            self._draw_text(title, (x + 18, 222))
            for row, (label, value) in enumerate(rows[:6] or [("Nothing yet", "")]):
                y = 258 + row * 27
                self._draw_text(label, (x + 18, y), font=small, color=muted, max_width=230)
                self._draw_text(value, (x + 372 - small.size(value)[0], y), font=small)

        self._draw_panel((40, 450, 1200, 314))
        self._draw_text("Recent puzzles", (58, 462))
        puzzle_ids = self._recent_puzzles()
        pages = max(1, -(-len(puzzle_ids) // CARDS_PER_PAGE))
        self.cards_page = min(self.cards_page, pages - 1)
        first = self.cards_page * CARDS_PER_PAGE
        buttons = [
            Button("Back", (1074, 26, 110, 40), "stats_back"),
            Button("All", (230, 459, 70, 34), "cards:all", primary=not self.cards_missed_only),
            Button("Missed last time", (308, 459, 150, 34), "cards:missed", primary=self.cards_missed_only),
            Button("Newer", (1024, 459, 90, 34), f"cards_page:{self.cards_page - 1}", enabled=self.cards_page > 0),
            Button("Older", (1122, 459, 100, 34), f"cards_page:{self.cards_page + 1}", enabled=self.cards_page < pages - 1),
        ]
        for button in buttons:
            self._draw_button(button)
        if puzzle_ids:
            self._draw_text("Click a puzzle to review it.", (478, 465), font=small, color=muted)
            buttons += self._draw_cards(puzzle_ids[first : first + CARDS_PER_PAGE], 504)
        else:
            note = "No missed puzzles. Well done!" if self.puzzle_attempts else "Puzzles you practise will show up here."
            self._draw_text(note, (640, 620), color=muted, center=True)
        return buttons

    def _card_puzzle(self, puzzle_id: str) -> dict[str, Any] | None:
        if puzzle_id not in self._card_cache:
            puzzle = self.db.get_puzzle(puzzle_id)
            if puzzle:
                puzzle["board"] = chess.Board(validation.player_start_fen(puzzle))
            self._card_cache[puzzle_id] = puzzle
        return self._card_cache[puzzle_id]

    def _draw_cards(self, puzzle_ids: list[str], y: int) -> list[Button]:
        """Draw one row of small boards; each opens its puzzle for review."""
        import pygame

        small, tiny, muted = self.font_small, self.font_tiny, self._color("muted")
        buttons = []
        for index, puzzle_id in enumerate(puzzle_ids):
            puzzle = self._card_puzzle(puzzle_id)
            attempts = self.puzzle_attempts.get(puzzle_id)
            if puzzle is None or not attempts:
                continue
            card = pygame.Rect(54 + index * 197, y, 188, 250)
            hover = card.collidepoint(self._mouse())
            self.screen.rect(self._color("hover" if hover else "panel2"), card, border_radius=8)
            board, size = puzzle["board"], CARD_BOARD // 8
            for square in chess.SQUARES:
                file, rank = chess.square_file(square), chess.square_rank(square)
                if board.turn == chess.WHITE:
                    rank = 7 - rank
                else:
                    file = 7 - file
                rect = pygame.Rect(card.x + 10 + file * size, card.y + 10 + rank * size, size, size)
                light = (chess.square_file(square) + chess.square_rank(square)) % 2 == 1
                self.screen.rect(self._color("light" if light else "dark"), rect)
                piece = board.piece_at(square)
                if piece:
                    self._draw_piece(piece, rect)
            solved = sum(1 for a in attempts if a["solved"])
            last = attempts[-1]
            result, color = ("Solved", "ok") if last["solved"] else ("Missed", "err")
            self._draw_text(result, (card.x + 10, card.y + 182), font=small, color=self._color(color))
            count = f"{solved} of {len(attempts)} right"
            self._draw_text(count, (card.right - 10 - tiny.size(count)[0], card.y + 185), font=tiny, color=muted)
            self._draw_text(main_theme(puzzle["themes"]), (card.x + 10, card.y + 205), font=tiny, max_width=168)
            footer = f"Rating {puzzle['rating']}, {describe_day(last['occurred_at'])}"
            self._draw_text(footer, (card.x + 10, card.y + 225), font=tiny, color=muted, max_width=168)
            buttons.append(Button("", tuple(card), f"review:{puzzle_id}"))
        return buttons
