#!/usr/bin/env python3
"""The doors at the levels' ways out (art/gates/src.png, generated: an exit doorway left, a boss gate right, on a
see-through background) cut, shrunk and mapped onto the palette roles (tools/art/palettes.py), so each region
shows them in its own colours as it does its tiles.

    python3 tools/art/gates.py [preview.png]    writes art/gates/exit.png and boss.png (indexed, roles 0-15)
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.art.palettes import rgb
from tools.assets.campaign import GATE_NAMES, GATE_SIZES, load_campaign

GATES = os.path.join(ROOT, "art", "gates")
# a colour for each role the doors use (0 see-through; the foliage roles 5-7 vary too much between regions)
ROLE_RGB = {1: "000000", 2: "2a1a10", 3: "5a3a20", 4: "8a6038", 8: "3c3c44", 9: "6c6c74", 10: "a4a4ac",
            11: "1c1418", 12: "d02020", 13: "6884a4", 14: "e8a040", 15: "fff4d8"}


def objects(im):
    a = np.array(im)[:, :, 3] > 128
    cols = np.where(a.any(0))[0]
    segs, s, p = [], cols[0], cols[0]
    for c in cols[1:]:
        if c > p + 5:
            segs.append((s, p))
            s = c
        p = c
    segs.append((s, p))
    out = []
    for x0, x1 in segs:
        rows = np.where(a[:, x0:x1 + 1].any(1))[0]
        out.append(im.crop((x0, rows[0], x1 + 1, rows[-1] + 1)))
    return out


def to_roles(im, size):
    w, h = size
    s = min(w / im.width, h / im.height)
    nw, nh = max(1, round(im.width * s)), max(1, round(im.height * s))
    small = im.resize((nw, nh), Image.BOX)
    a = np.array(small).astype(np.float32)
    roles = sorted(ROLE_RGB)
    ref = np.array([rgb(ROLE_RGB[r]) for r in roles], np.float32)
    px = a[:, :, :3] / np.maximum(a[:, :, 3:4] / 255, 1e-3)          # un-premultiply the soft edges
    d = ((px[:, :, None, :] - ref[None, None]) ** 2).sum(-1)
    idx = np.array(roles, np.uint8)[d.argmin(-1)]
    idx[a[:, :, 3] < 128] = 0
    for _ in range(2):                           # lone pixels between two alike: the neighbours' (packs smaller)
        l, r = np.roll(idx, 1, 1), np.roll(idx, -1, 1)
        idx = np.where((idx != l) & (idx != r) & (l == r) & (l != 0), l, idx)
    out = np.zeros((h, w), np.uint8)
    ox = (w - nw) // 2
    out[h - nh:, ox:ox + nw] = idx
    return out


def main():
    src = Image.open(os.path.join(GATES, "src.png")).convert("RGBA")
    pal = [v for r in range(16) for v in rgb(ROLE_RGB.get(r, "ff00ff"))]
    made = {}
    for name, im in zip(GATE_NAMES, objects(src)):
        px = to_roles(im, GATE_SIZES[name])
        out = Image.fromarray(px, "P")
        out.putpalette(pal + [0] * (768 - len(pal)))
        out.save(os.path.join(GATES, name + ".png"), transparency=0)
        made[name] = px
    if len(sys.argv) > 1:                       # each region's colours, 3x
        camp = load_campaign()
        themes = [t for t in camp["theme_order"] if t != "card"]
        sheet = Image.new("RGB", (len(themes) * 190, 120), (40, 40, 60))
        for k, t in enumerate(themes):
            flat = [v for c in camp["themes"][t]["palette"] for v in rgb(c)]
            x = k * 190
            for name, ox in (("exit", 2), ("boss", 88)):
                im = Image.fromarray(made[name], "P")
                im.putpalette(flat + [0] * (768 - len(flat)))
                m = Image.fromarray(((made[name] > 0) * 255).astype(np.uint8), "L")
                sheet.paste(im.convert("RGB"), (x + ox, 120 - im.height), m)
        sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST)
        sheet.save(sys.argv[1])


if __name__ == "__main__":
    main()
