#!/usr/bin/env python3
"""The swordmaster's tome (pickup C, game.h PU_SPIN, SH_TOME): cell 15 of art/common/projectiles.png, the
jewel (SH_GEM) after it. Role colours (tools/art/palettes.py): 1 outline, 3/4 leather, 11 dark, 12 red,
13 steel, 15 white.
    python3 tools/art/tome_icon.py"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PNG = os.path.join(ROOT, "art", "common", "projectiles.png")
CELL = 15

ART = [                    # . clear, o outline, L leather, l dark leather, p page, r red, s steel, w white
    "................",
    "..oooooooooooo..",
    ".oLLLLLLLLLLLLo.",
    ".oLLLLLLsLLLLLo.",
    ".oLLLrrrswrLLLo.",
    ".oLLrLLLswLrLLo.",
    ".oLrLLLLswLLrLo.",
    ".oLrLLLLswLLrLo.",
    ".oLrLLLLswLLrLo.",
    ".oLLrLLlsslrLLo.",
    ".oLLLrlsssslLLo.",
    ".oLLLLLLlLLLLLo.",
    ".olllllllllllloo",
    ".oppppppppppppo.",
    "..oooooooooooo..",
    "................",
]
COL = {".": 0, "o": 1, "L": 4, "l": 3, "p": 15, "r": 12, "s": 13, "w": 15}


def main():
    im = Image.open(PNG)
    for y, row in enumerate(ART):
        for x, c in enumerate(row):
            im.putpixel((CELL * 16 + x, y), COL[c])
    im.save(PNG)
    print(f"{PNG}: {im.size[0] // 16} cells")


if __name__ == "__main__":
    main()
