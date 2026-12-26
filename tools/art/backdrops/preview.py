#!/usr/bin/env python3
"""Renders a region's backdrop as the Amiga shows it at camera x = 0 (sky gradient, per-band palettes, parallax off):
python3 tools/art/backdrops/preview.py REGION OUT.png [CAMX]"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BD = os.path.join(ROOT, "art", "backdrops")


def rgb(c):
    c = c.lstrip("#")
    if len(c) == 3:
        return [int(ch * 2, 16) for ch in c]
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def render(name, camx=0):
    meta = json.load(open(os.path.join(BD, "backdrops.json")))[name]
    a = np.asarray(Image.open(os.path.join(BD, name + ".png")))
    out = np.zeros((256, 320, 3), np.uint8)
    stops = meta["sky"]
    for y in range(256):                       # gradient between stops (the copper steps every 2 lines)
        yy = y & ~1
        for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
            if y0 <= yy <= y1:
                t = (yy - y0) / max(1, y1 - y0)
                out[y] = np.round(np.array(rgb(c0)) * (1 - t) + np.array(rgb(c1)) * t)
                break
    pal = [rgb(c) for c in meta["palette"]]
    bands = meta["bands"]
    for k, (y0, rate, *own) in enumerate(bands):
        if own:
            pal = [rgb(c) for c in own[0]]
        y1 = bands[k + 1][0] if k + 1 < len(bands) else 256
        sx = (camx * rate // 16) % 384
        for y in range(y0, y1):
            row = np.roll(a[y], -sx)[:320]
            m = row > 0
            out[y][m] = np.array(pal)[row[m]]
    out[:16] = 0
    return out


if __name__ == "__main__":
    cam = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    Image.fromarray(render(sys.argv[1], cam)).resize((640, 512), Image.NEAREST).save(sys.argv[2])
