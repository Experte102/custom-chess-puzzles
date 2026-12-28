"""Build committed desktop chess piece PNG sprites offline.

Uses the classic Cburnett vector shapes bundled in python-chess (``chess.svg.PIECES``)
and rasterizes them at native 180x180 resolution with SDL2_image via pygame.
No network or external binary assets are needed.

Artwork: Colin M. L. Burnett ("Cburnett"), 3-clause BSD license (see
``src/chess_puzzles/desktop/assets/pieces/NOTICE.txt``).
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "src" / "chess_puzzles" / "desktop" / "assets" / "pieces"
SPRITE_PX = 180

NOTICE_TEXT = """Chess piece sprites
===================

Rasterized PNG sprites in this directory are derived from the classic "Cburnett"
chess piece vector shapes created by Colin M. L. Burnett (User:Cburnett), as
distributed with python-chess (`chess/svg.py`, PIECES dictionary) and published on
Wikimedia Commons (for example https://commons.wikimedia.org/wiki/File:Chess_kdt45.svg
and the other standard piece files on User:Cburnett's chess set).

Cburnett publishes these chess piece icons under multiple licenses and states:
"You may select the license of your choice." For this project, the 3-clause BSD
license is selected.

Modifications: vector groups were rasterized to 180x180 PNG images by
`scripts/build_desktop_sprites.py`. Vector geometry is unchanged.

Copyright (C) 2006-2007 Colin M.L. Burnett (Cburnett)
Source: https://commons.wikimedia.org/wiki/User:Cburnett

BSD 3-Clause License:

Redistribution and use in source and binary forms, with or without modification,
are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this
   list of conditions and the following disclaimer in the documentation and/or
   other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may
   be used to endorse or promote products derived from this software without
   specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN
IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""


def build_sprites(out_dir: Path = OUT_DIR) -> list[Path]:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import chess
    import chess.svg
    import pygame

    pygame.init()
    try:
        pygame.display.set_mode((32, 32))
        out_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for symbol, group_svg in chess.svg.PIECES.items():
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" '
                f'width="{SPRITE_PX}" height="{SPRITE_PX}" viewBox="0 0 45 45">'
                f"{group_svg}</svg>"
            )
            svg_path = out_dir / f".tmp_{symbol}.svg"
            # Piece keys in chess.svg are 'P'..'K' for white and 'p'..'k' for black.
            prefix = "w" if symbol.isupper() else "b"
            png_path = out_dir / f"{prefix}{symbol.lower()}.png"
            try:
                svg_path.write_text(svg, encoding="utf-8")
                surface = pygame.image.load(str(svg_path)).convert_alpha()
                if surface.get_size() != (SPRITE_PX, SPRITE_PX):
                    surface = pygame.transform.smoothscale(surface, (SPRITE_PX, SPRITE_PX))
                pygame.image.save(surface, str(png_path))
            finally:
                svg_path.unlink(missing_ok=True)
            written.append(png_path)
        (out_dir / "NOTICE.txt").write_text(NOTICE_TEXT, encoding="utf-8")
    finally:
        pygame.quit()
    return sorted(written)


if __name__ == "__main__":
    files = build_sprites()
    print(f"Wrote {len(files)} sprites to {OUT_DIR}")
