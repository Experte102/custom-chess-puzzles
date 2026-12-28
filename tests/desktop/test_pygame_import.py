"""Pygame can import in this environment (smoke for test setup)."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")


def test_pygame_imports():
    pygame = pytest.importorskip("pygame")
    assert pygame is not None
