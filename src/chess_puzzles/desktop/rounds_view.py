"""Desktop texts and drawing for collections practised in timed rounds."""

from __future__ import annotations

from typing import Any

from chess_puzzles.core import rounds
from chess_puzzles.desktop.widgets import Button, format_duration_ms

ROUNDS_SHOWN = 7  # the latest rounds listed on the summary


class RoundsView:
    """Timed-round methods mixed into ``DesktopApp``."""

    def _round_history(self, training_set: dict[str, Any]) -> list[dict[str, Any]]:
        return rounds.round_history(self.db.list_sessions(training_set["set_id"]), training_set["count"])

    def _rounds_entry(self, spec: dict[str, Any]) -> dict[str, Any]:
        """Describe a collection for the list on the first screen."""
        sessions = self.db.list_sessions(spec["set_id"])
        history = self._round_history(spec)
        progress = self.db.get_progress(spec["set_id"])
        total = spec["count"]
        done = sum(1 for item in progress if item["attempts"])
        solved = sum(1 for item in progress if item["graduated"])
        number = len(history) + 1
        if done >= total:  # the last round is finished, so the next one starts from zero
            done = solved = 0
        if done:
            text = f"Round {number}: {done} of {total} puzzles"
        elif history:
            last = history[-1]
            text = (
                f"Round {last['round']} done in {format_duration_ms(last['duration_ms'])}, "
                f"{last['accuracy'] * 100:.0f}% right"
            )
        else:
            text = "Timed rounds"
        return {
            "spec": spec,
            "progress": {"solves": done, "needed": total, "mastered": solved, "total": total},
            "round": number,
            "text": text,
            "last": max(
                (s["finished_at"] or s["started_at"] for s in sessions if s["puzzles_attempted"]), default=""
            ),
        }

    def _round_feedback(self, state: dict[str, Any], solved: bool) -> str:
        progress = rounds.round_progress(state)
        left = progress["total"] - progress["done"]
        if not left:
            rest = f"That was the last puzzle of round {progress['round']}."
        else:
            rest = f"{left} {'puzzle' if left == 1 else 'puzzles'} left in this round."
        return rest if solved else f"Have a look at the solution below. {rest}"

    def _mode_buttons(self) -> list[Button]:
        self._draw_text("How to repeat", (64, 512), font=self.font_small, color=self._color("muted"))
        in_rounds = rounds.is_rounds(self.new_form)
        return [
            Button("Until mastered", (64, 540, 262, 40), f"mode:{rounds.MODE_MASTERY}", primary=not in_rounds),
            Button("Timed rounds", (342, 540, 262, 40), f"mode:{rounds.MODE_ROUNDS}", primary=in_rounds),
        ]

    def _draw_rounds_help(self) -> None:
        self._draw_wrapped(
            "You solve the whole collection once per round. The first round has no time limit; "
            "after that, each round aims for half the time of the one before.",
            (64, 432),
            540,
            self.font_small,
            self._color("muted"),
        )

    def _draw_round_progress(self, state: dict[str, Any], x: int, width: int) -> None:
        import pygame

        small, muted = self.font_small, self._color("muted")
        progress = rounds.round_progress(state)
        self._draw_text(f"Round {progress['round']}", (x, 118))
        bar = {
            "solves": progress["done"],
            "needed": progress["total"],
            "mastered": progress["solved"],
            "total": progress["total"],
        }
        self._draw_progress_bar(pygame.Rect(x, 152, width, 12), bar)
        text = f"{progress['done']} of {progress['total']} puzzles  ·  {progress['solved']} right"
        self._draw_text(text, (x, 172), font=small, color=muted, max_width=width)
        target = progress["target_ms"]
        if target is None:
            self._draw_text("No time limit in the first round.", (x, 200), font=small, color=muted)
            return
        each = format_duration_ms(target // progress["total"])
        label = self._draw_text(
            f"Target {format_duration_ms(target)}, {each} per puzzle", (x, 200), font=small, color=muted
        )
        ahead = progress["ahead_ms"]
        if ahead is not None:
            self._draw_text(
                f"{format_duration_ms(abs(ahead))} {'ahead' if ahead >= 0 else 'behind'}",
                (label.right + 18, 200),
                font=small,
                color=self._color("ok" if ahead >= 0 else "warn"),
            )

    def _draw_round_summary(self, summary: dict[str, Any], training_set: dict[str, Any]) -> list[Button]:
        small, muted = self.font_small, self._color("muted")
        history = self._round_history(training_set)
        last = history[-1]
        target = last["target_ms"]
        self._draw_header(f"Round {last['round']} finished", training_set["name"])
        self._draw_tiles(
            [
                ("Solved", f"{last['solved']} of {training_set['count']}"),
                ("Accuracy", f"{last['accuracy'] * 100:.0f}%"),
                ("Solving time", format_duration_ms(last["duration_ms"])),
                ("Target", format_duration_ms(target) if target else "None in round 1"),
            ],
            110,
        )
        next_round = last["round"] + 1
        goal = rounds.next_target_ms(last["duration_ms"], training_set["count"])
        buttons = [
            Button("Back to collections", (40, 224, 190, 44), "back_home", primary=True),
            Button(f"Start round {next_round}", (242, 224, 150, 44), f"open:{summary['set_id']}"),
            Button("Stats", (404, 224, 100, 44), "stats"),
        ]
        for button in buttons:
            self._draw_button(button)
        self._draw_text(
            f"Target for round {next_round}: {format_duration_ms(goal)}", (524, 233), font=small, color=muted
        )

        missed = self.summary["hardest"]
        self._draw_panel((40, 292, 1200, 314))
        if missed:
            self._draw_text("Missed in this round", (58, 304))
            self._draw_text("Click a puzzle to review it.", (290, 307), font=small, color=muted)
            buttons += self._draw_cards(missed, 346)
        else:
            self._draw_text("A perfect round: every puzzle solved.", (640, 449), color=muted, center=True)

        self._draw_panel((40, 622, 1200, 142))
        self._draw_text("Rounds", (58, 634))
        for index, entry in enumerate(history[-ROUNDS_SHOWN:]):
            x = 58 + index * 166
            self._draw_text(f"Round {entry['round']}", (x, 670), font=small, color=muted)
            in_time = entry["target_ms"] is None or entry["duration_ms"] <= entry["target_ms"]
            color = self._color("text" if entry["target_ms"] is None else "ok" if in_time else "warn")
            self._draw_text(format_duration_ms(entry["duration_ms"]), (x, 696), font=small, color=color)
            self._draw_text(f"{entry['accuracy'] * 100:.0f}% right", (x, 722), font=small)
        return buttons
