#!/usr/bin/env python3
"""Cuts the villagers (art/mobs/src/villagers.png: six figures in a row on magenta, made with an image model, see
art/mobs/README.md) into art/mobs/villagers.png + .json: 6 cells of 64x64, feet on the bottom line, facing right:
the shopkeeper, the old man, the young woman, each in two breathing poses (game.h NPC_*, Enemy.frame).

    python3 tools/art/mobs/villagers.py [--preview FILE.png]
"""
import argparse
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "art", "mobs", "src", "villagers.png")
OUT = os.path.join(ROOT, "art", "mobs")
HEIGHT, CELL = 54, (64, 64)
FRAMES = ["shop0", "shop1", "old0", "old1", "young0", "young1"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preview", metavar="FILE.png", help="also the six at three times the size")
    args = ap.parse_args()
    a = np.array(Image.open(SRC).convert("RGB")).astype(int)
    key = (a[..., 0] - a[..., 1] > 90) & (a[..., 2] - a[..., 1] > 90)     # magenta, and the pink fringe round it
    solid = ~key
    cols = solid.sum(0) > 2
    runs, x = [], 0
    while x < len(cols):
        if cols[x]:
            x0 = x
            while x < len(cols) and cols[x]:
                x += 1
            if x - x0 > 20:
                runs.append((x0, x))
        x += 1
    counts = solid.sum(0)
    while len(runs) < 6:                           # figures that touch: split the widest run at its thinnest column
        k = max(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        x0, x1 = runs[k]
        m = x0 + 40 + int(np.argmin(counts[x0 + 40:x1 - 40]))
        runs[k:k + 1] = [(x0, m), (m, x1)]
    assert len(runs) == 6, runs
    figs = []
    for x0, x1 in runs:
        rows = np.flatnonzero(solid[:, x0:x1].sum(1) > 0)
        figs.append((x0, x1, rows[0], rows[-1] + 1))
    tall = max(y1 - y0 for _, _, y0, y1 in figs)
    s = HEIGHT / tall                              # one scale for all: they keep their heights
    sheet = Image.new("RGBA", (CELL[0] * 6, CELL[1]), (0, 0, 0, 0))
    rgba = np.dstack([a, np.where(solid, 255, 0)]).astype(np.uint8)
    for i, (x0, x1, y0, y1) in enumerate(figs):
        im = Image.fromarray(rgba[y0:y1, x0:x1], "RGBA")
        w, h = max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))
        im = im.resize((w, h), Image.LANCZOS)
        al = np.array(im)
        al[..., 3] = np.where(al[..., 3] >= 140, 255, 0)
        im = Image.fromarray(al, "RGBA")
        sheet.paste(im, (i * CELL[0] + (CELL[0] - w) // 2, CELL[1] - h), im)
    sheet.save(os.path.join(OUT, "villagers.png"))
    json.dump({"kind": "npc", "cell": list(CELL), "frames": FRAMES, "scale": round(s, 4)},
              open(os.path.join(OUT, "villagers.json"), "w"), indent=1)
    if args.preview:
        sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(args.preview)


if __name__ == "__main__":
    main()
