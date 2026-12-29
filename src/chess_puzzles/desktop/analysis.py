"""Post-puzzle analysis: move navigation model and its pygame screen."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import chess

from chess_puzzles.desktop.engine import ENGINE_DIR, EngineAnalyzer, find_engine
from chess_puzzles.desktop.widgets import Button, theme_label

LINE_LABELS = {"solution": "Solution", "played": "Your moves"}
MOVE_ROWS = 6


@dataclass
class AnalysisState:
    """A start position plus one editable line of moves and a cursor into it.

    ``index`` counts the moves already made. Index 1 is the puzzle's start for
    the player, because the first move is the opponent's lead-in.
    """

    fen: str
    lines: dict[str, list[chess.Move]]
    orientation: chess.Color
    line: str | None = "solution"
    moves: list[chess.Move] = field(default_factory=list)
    index: int = 1
    selected_square: int | None = None
    drag_from: int | None = None
    drag_pos: tuple[int, int] | None = None
    pending_promotion: tuple[int, int] | None = None
    puzzle: dict[str, Any] | None = None
    origin: str = "solve"  # the screen to return to

    def __post_init__(self) -> None:
        self.load_line(self.line or "solution")

    def board(self) -> chess.Board:
        board = chess.Board(self.fen)
        for move in self.moves[: self.index]:
            board.push(move)
        return board

    @property
    def last_move(self) -> chess.Move | None:
        return self.moves[self.index - 1] if self.index else None

    def load_line(self, name: str) -> None:
        self.line = name
        self.moves = list(self.lines[name])
        self.go(1)

    def go(self, index: int) -> None:
        self.index = max(0, min(len(self.moves), index))
        self.selected_square = None
        self.drag_from = None
        self.drag_pos = None
        self.pending_promotion = None

    def play(self, move: chess.Move) -> None:
        """Follow the current line, or branch off it from the current position."""
        if move not in self.board().legal_moves:
            return
        if self.index >= len(self.moves) or self.moves[self.index] != move:
            self.moves = [*self.moves[: self.index], move]
            self.line = None
        self.go(self.index + 1)

    def labels(self) -> list[str]:
        """SAN for every move, numbered for White and at the start of the line."""
        board = chess.Board(self.fen)
        labels = []
        for index, move in enumerate(self.moves):
            number = ""
            if board.turn == chess.WHITE or index == 0:
                number = f"{board.fullmove_number}{'.' if board.turn == chess.WHITE else '...'} "
            labels.append(number + board.san(move))
            board.push(move)
        return labels


class AnalysisView:
    """Analysis screen methods mixed into ``DesktopApp``."""

    analysis: AnalysisState | None
    engine: EngineAnalyzer | None

    def _open_analysis(self) -> None:
        solve = self.solve
        if solve is None or solve.puzzle is None or not solve.awaiting_next:
            return
        self._start_analysis(solve.puzzle, solve.move_entries)

    def _start_analysis(self, puzzle: dict[str, Any], played_entries: list[dict[str, str]]) -> None:
        solution = [chess.Move.from_uci(uci) for uci in puzzle["moves_uci"]]
        played = [chess.Move.from_uci(entry["uci"]) for entry in played_entries]
        lines = {"solution": solution}
        if played != solution[: len(played)]:
            lines["played"] = played
        start = chess.Board(puzzle["fen"])
        # The opponent makes the first move, so the player has the other colour.
        self.analysis = AnalysisState(
            puzzle["fen"], lines, not start.turn, puzzle=puzzle, origin=self.screen_name
        )
        if self.engine is None:
            path = find_engine()
            self.engine = EngineAnalyzer(str(path)) if path else None
        self._eval_share = 0.5
        self.screen_name = "analysis"
        self._analyse_current()

    def _leave_analysis(self) -> None:
        if self.engine:
            self.engine.set_position(None)
        self.screen_name = self.analysis.origin
        self.analysis = None

    def _analyse_current(self) -> None:
        if self.engine and self.analysis:
            self.engine.set_position(self.analysis.board())

    def _analysis_go(self, index: int) -> None:
        before = self.analysis.index
        self.analysis.go(index)
        if self.analysis.index != before:
            self._analyse_current()

    def _analysis_play(self, move: chess.Move) -> None:
        self.analysis.play(move)
        self._analyse_current()

    def _draw_analysis(self) -> list[Button]:
        import pygame

        analysis = self.analysis
        board = analysis.board()
        puzzle, details = analysis.puzzle, ""
        if puzzle:
            themes = ", ".join(theme_label(t) for t in puzzle["themes"])
            details = f"Rating {puzzle['rating']}  ·  {themes}  ·  Lichess puzzle {puzzle['puzzle_id']}"
        self._draw_header("Analysis", details)

        report = self.engine.report if self.engine else None
        if report and report.fen != board.fen():
            report = None  # still showing the previous position's result
        if board.is_checkmate():
            self._eval_share = 0.0 if board.turn == chess.WHITE else 1.0
        elif board.is_game_over():
            self._eval_share = 0.5
        elif report:
            self._eval_share = report.lines[0].share

        self._render_board(board, analysis.orientation, analysis.last_move, analysis)
        if report and not board.is_game_over() and analysis.drag_from is None:
            self._draw_arrow(report.lines[0].move, analysis.orientation)
        if self.engine:
            self._draw_eval_bar(analysis.orientation)

        px, width = 724, 492
        small, muted = self.font_small, self._color("muted")
        self._draw_panel((700, 108, 540, 644))
        buttons = []
        x = px
        for name in analysis.lines:
            button = Button(LINE_LABELS[name], (x, 124, 130, 40), f"line:{name}", primary=analysis.line == name)
            buttons.append(button)
            x += 140
        if analysis.line is None:
            self._draw_text("Your own line", (x + 6, 133), font=small, color=muted)

        # Moves, wrapped into rows; each one is a link to its position.
        rows: list[list[tuple[int, str, int, int]]] = [[]]
        x, current_row = px, 0
        for index, label in enumerate(analysis.labels(), start=1):
            label_w = small.size(label)[0] + 14
            if x + label_w > px + width:
                rows.append([])
                x = px
            rows[-1].append((index, label, x, label_w))
            if index == analysis.index:
                current_row = len(rows) - 1
            x += label_w + 2
        first = max(0, min(current_row - MOVE_ROWS // 2, len(rows) - MOVE_ROWS))
        for offset, row in enumerate(rows[first : first + MOVE_ROWS]):
            for index, label, x, label_w in row:
                rect = pygame.Rect(x, 178 + offset * 32, label_w, 29)
                current = index == analysis.index
                if current or rect.collidepoint(self._mouse()):
                    fill = self._color("accent" if current else "hover")
                    self.screen.rect(fill, rect, border_radius=6)
                color = (255, 255, 255) if current else self._color("text")
                self._draw_text(label, rect.center, font=small, color=color, center=True)
                buttons.append(Button("", tuple(rect), f"move:{index}"))

        for i, (label, target) in enumerate(
            [("Start", 0), ("Previous", analysis.index - 1), ("Next", analysis.index + 1), ("End", len(analysis.moves))]
        ):
            enabled = 0 <= target <= len(analysis.moves) and target != analysis.index
            buttons.append(Button(label, (px + i * 124, 384, 118, 40), f"move:{target}", enabled=enabled))

        self._draw_engine_panel(board, report, px, width)
        self._draw_text(
            "+ is better for White, - for Black. Move any piece to try your own ideas.",
            (px, 652),
            font=self.font_tiny,
            color=muted,
        )
        back = {"solve": "Back to puzzle", "stats": "Back to stats"}.get(analysis.origin, "Back")
        buttons.append(Button(back, (px, 684, 150, 44), "analysis_back"))
        if analysis.origin == "solve":
            label = "Finish" if self._session_complete() else "Next puzzle"
            buttons.append(Button(label, (px + 342, 684, 150, 44), "next", primary=True))
        for button in buttons:
            if button.label:
                self._draw_button(button)
        if analysis.pending_promotion:
            self._draw_promotion_overlay()
        return buttons

    def _draw_engine_panel(self, board: chess.Board, report, px: int, width: int) -> None:
        small, muted = self.font_small, self._color("muted")
        engine = self.engine
        title = (engine.name if engine else "") or "Engine"
        rect = self._draw_text(title, (px, 444), max_width=330)
        status = ""
        if board.is_checkmate():
            status = "Checkmate."
        elif board.is_game_over():
            status = "Drawn position."
        elif engine is None:
            status = f"No engine found. Put Stockfish in {ENGINE_DIR} and reopen the analysis."
        elif engine.error:
            status = f"The engine stopped: {engine.error}. Step to another move to restart it."
        elif report is None:
            status = "Thinking..."
        if status:
            self._draw_wrapped(status, (px, 482), width, small, muted)
            return
        self._draw_text(f"depth {report.depth}", (rect.right + 12, 449), font=small, color=muted)
        for i, line in enumerate(report.lines):
            y = 482 + i * 50
            self._draw_text(line.score, (px, y), font=self.font)
            self._draw_text(line.text, (px + 78, y + 4), font=small, color=muted, max_width=width - 78)

    def _draw_eval_bar(self, orientation: chess.Color) -> None:
        import pygame

        _, top, size, _ = self._board_rect()
        bar = pygame.Rect(12, top, 16, size)
        white_h = round(size * self._eval_share)
        self.screen.rect((56, 60, 68), bar)
        y = bar.bottom - white_h if orientation == chess.WHITE else bar.y
        self.screen.rect((238, 238, 238), (bar.x, y, bar.width, white_h))
        self.screen.lines(self._color("accent"), [(bar.x, bar.centery), (bar.right - 1, bar.centery)], 2)
        self.screen.rect(self._color("border"), bar, 1)

    def _draw_arrow(self, move: chess.Move, orientation: chess.Color) -> None:
        import pygame

        start = pygame.Vector2(self._square_center(move.from_square, orientation))
        end = pygame.Vector2(self._square_center(move.to_square, orientation))
        direction = (end - start).normalize()
        side = pygame.Vector2(-direction.y, direction.x)
        neck = end - direction * 30
        points = [
            start + side * 7,
            neck + side * 7,
            neck + side * 20,
            end,
            neck - side * 20,
            neck - side * 7,
            start - side * 7,
        ]
        self.screen.polygon((40, 140, 90, 190), points)

    def _handle_analysis_key(self, key: int) -> None:
        import pygame

        analysis = self.analysis
        targets = {
            pygame.K_LEFT: analysis.index - 1,
            pygame.K_RIGHT: analysis.index + 1,
            pygame.K_HOME: 0,
            pygame.K_END: len(analysis.moves),
        }
        if key == pygame.K_ESCAPE:
            if analysis.pending_promotion:
                analysis.pending_promotion = None
            else:
                self._leave_analysis()
        elif key in targets:
            self._analysis_go(targets[key])
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and analysis.origin == "solve":
            self._handle_action("next")
