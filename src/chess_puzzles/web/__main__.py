"""Run the local web app with ``python -m chess_puzzles.web``."""

from __future__ import annotations

import uvicorn

from .app import create_app


def main() -> None:
    """Serve the app on localhost only."""
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
