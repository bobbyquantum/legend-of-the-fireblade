#!/usr/bin/env python3
"""Kaela's fireball: FRAMES looping pictures of a ball of fire streaming flame behind it, W x H, flying right (the core
at column CORE_X, row H / 2), in Kaela's sprite palette (art/kaela: 3, 4, 7, 9, 12, 13, 15 are a fire ramp, tools/art/kaela/cut.py). The game
shows it on her second sprite pair (sprites.inc.c update_sprites, main.gd draw_fireball). Writes art/fx/fireball.png, the
frames side by side.  python3 tools/art/fire/fireball.py"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.fire import flames

FRAMES, W, H, CORE_X = 6, 40, 20, 31
RAMP = [3, 4, 7, 9, 12, 13, 15]


def frames():
    # an upward flame, turned so its base is the front: rot90 puts the bottom row on the right
    heat = flames.flame_frames(H, W, FRAMES, seed=11, rise=7, fat=1.5, tongues=1.1)
    yy, xx = np.mgrid[0:H, 0:W]
    core = np.clip(1.15 - np.sqrt(((xx - CORE_X) / 6.5) ** 2 + ((yy - (H - 1) / 2) / 6.0) ** 2), 0, 1)
    # the trail tapers to a point behind; nothing outside this teardrop
    envelope = np.clip(1.6 - np.sqrt(((xx - CORE_X + 2) / (CORE_X + 2)) ** 2 + ((yy - (H - 1) / 2) / (H / 2 + 1)) ** 2) * 1.6
                       - np.clip((CORE_X - xx) / CORE_X, 0, 1) * np.abs(yy - (H - 1) / 2) / (H / 2) * 0.9, 0, 1)
    out = []
    for f in range(FRAMES):
        h = np.rot90(heat[f], 1)
        h = np.roll(h, CORE_X + 2 - W, 1)              # the flame's base just behind the core
        h[:, CORE_X + 2:] = 0
        h = h ** 1.3 * envelope
        h = np.maximum(h, core * (0.92 + 0.08 * np.cos(f * 2 * np.pi / FRAMES)))
        out.append(flames.despeckle(flames.to_indices(h, RAMP, cut=0.14)))
    return out


def main():
    pal = Image.open(os.path.join(ROOT, "art", "kaela", "kaela.png")).getpalette()[:48]
    strip = np.concatenate(frames(), 1).astype(np.uint8)
    im = Image.fromarray(strip, "P")
    im.putpalette(pal + [0] * (768 - 48))
    im.save(os.path.join(ROOT, "art", "fx", "fireball.png"), transparency=0)


if __name__ == "__main__":
    main()
