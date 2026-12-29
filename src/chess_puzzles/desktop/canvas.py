"""Draws the fixed 1280x820 layout sharply at any window size.

All screens use layout coordinates. The canvas scales them to real pixels and
centres the layout, so nothing is stretched or blurred.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

WIDTH, HEIGHT = 1280, 820
MIN_SCALE = 0.3


class ScaledFont:
    """A font rendered at the real size but measured in layout units."""

    def __init__(self, load: Callable[..., Any], size: int, scale: float, *, bold: bool = False) -> None:
        self.scale = scale
        self.real = load(max(6, round(size * scale)), bold=bold)

    def size(self, text: str) -> tuple[float, float]:
        width, height = self.real.size(text)
        return width / self.scale, height / self.scale

    def get_height(self) -> float:
        return self.real.get_height() / self.scale

    def get_linesize(self) -> float:
        return self.real.get_linesize() / self.scale


class Canvas:
    def __init__(self, surface: Any) -> None:
        self.surface = surface
        width, height = surface.get_size()
        self.window_size = (width, height)
        self.scale = max(MIN_SCALE, min(width / WIDTH, height / HEIGHT))
        self.left = (width - WIDTH * self.scale) / 2
        self.top = (height - HEIGHT * self.scale) / 2

    # ---------------------- coordinates ----------------------
    def point(self, pos) -> tuple[int, int]:
        return round(self.left + pos[0] * self.scale), round(self.top + pos[1] * self.scale)

    def layout_point(self, pos) -> tuple[int, int]:
        return (
            round((pos[0] - self.left) / self.scale),
            round((pos[1] - self.top) / self.scale),
        )

    def real_rect(self, rect) -> Any:
        import pygame

        # Rounding both corners keeps neighbouring rectangles free of gaps.
        x, y, w, h = rect
        left, top = self.point((x, y))
        right, bottom = self.point((x + w, y + h))
        return pygame.Rect(left, top, right - left, bottom - top)

    def _length(self, value: float) -> int:
        return max(1, round(value * self.scale)) if value else 0

    # ---------------------- drawing ----------------------
    def fill(self, color) -> None:
        self.surface.fill(color)

    def dim(self, alpha: int) -> None:
        """Darken the whole window behind a dialog."""
        import pygame

        layer = pygame.Surface(self.window_size, pygame.SRCALPHA)
        layer.fill((0, 0, 0, alpha))
        self.surface.blit(layer, (0, 0))

    def set_clip(self, rect) -> None:
        self.surface.set_clip(self.real_rect(rect) if rect is not None else None)

    def _shape(self, color, bounds, draw: Callable[[Any, tuple[int, int]], None]) -> None:
        """Run ``draw`` on the window, or on a blended layer for translucent colors."""
        import pygame

        if len(color) < 4 or color[3] == 255:
            draw(self.surface, (0, 0))
            return
        if bounds.width <= 0 or bounds.height <= 0:
            return
        layer = pygame.Surface(bounds.size, pygame.SRCALPHA)
        draw(layer, bounds.topleft)
        self.surface.blit(layer, bounds.topleft)

    def rect(self, color, rect, width: int = 0, border_radius: int = 0) -> None:
        import pygame

        real = self.real_rect(rect)

        def draw(target, offset) -> None:
            pygame.draw.rect(
                target,
                color,
                real.move(-offset[0], -offset[1]),
                self._length(width),
                border_radius=self._length(border_radius),
            )

        self._shape(color, real, draw)

    def circle(self, color, center, radius: float, width: int = 0) -> None:
        import pygame

        x, y = self.point(center)
        r = self._length(radius)

        def draw(target, offset) -> None:
            pygame.draw.circle(target, color, (x - offset[0], y - offset[1]), r, self._length(width))

        self._shape(color, pygame.Rect(x - r, y - r, 2 * r + 1, 2 * r + 1), draw)

    def polygon(self, color, points) -> None:
        import pygame

        real = [self.point(p) for p in points]
        xs, ys = [p[0] for p in real], [p[1] for p in real]
        bounds = pygame.Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)

        def draw(target, offset) -> None:
            pygame.draw.polygon(target, color, [(px - offset[0], py - offset[1]) for px, py in real])

        self._shape(color, bounds, draw)

    def lines(self, color, points, width: int = 1) -> None:
        import pygame

        pygame.draw.lines(self.surface, color, False, [self.point(p) for p in points], self._length(width))

    def text(self, font: ScaledFont, text: str, color, pos, *, center: bool = False) -> Any:
        """Draw text and return its rectangle in layout units."""
        import pygame

        rendered = font.real.render(text, True, color)
        width, height = rendered.get_width() / self.scale, rendered.get_height() / self.scale
        x, y = (pos[0] - width / 2, pos[1] - height / 2) if center else pos
        self.surface.blit(rendered, self.point((x, y)))
        return pygame.Rect(round(x), round(y), round(width), round(height))
