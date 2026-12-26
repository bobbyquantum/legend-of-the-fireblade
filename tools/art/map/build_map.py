#!/usr/bin/env python3
"""World map: the painted map (art/map/source.png, 1040x832) into a
320x256, 240-colour picture with the painted path and markers taken out, and
the route as a list of pixels to draw natively (art/map/map.png and
art/map/path.json). Run by hand when the source changes; build_assets.py reads
the outputs.

  python3 tools/art/map/build_map.py [--debug out.png]

The route is traced from the red path in the source: rough waypoints (below,
in source pixels) are snapped to the centre of the red pixels near them, then
smoothed and resampled to an 8-connected line at 320x256. Gaps where the
painting hides the path (smoke, clouds, the bridge) keep the rough waypoints.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "art/map/source.png")
OUT_PNG = os.path.join(ROOT, "art/map/map.png")
OUT_TRUE = os.path.join(ROOT, "art/map/map_true.png")     # in true colour, for the A1200 (tools/assets/cutscenes.py)
OUT_JSON = os.path.join(ROOT, "art/map/path.json")
SCALE = 320 / 1040
NUM_IMAGE_COLOURS = 240     # 240-255 are the path, trail and marker colours

# Rough route in source pixels. A tuple with "*" is a stop (region marker).
ROUTE = [
    (175, 738, "*"),        # burning town
    (180, 700), (182, 660), (183, 630), (178, 605), (195, 588), (230, 578), (262, 565),
    (272, 540), (290, 515),
    (305, 497, "*"),        # forest
    (330, 478), (352, 455), (350, 425), (325, 405), (332, 385),
    (346, 373, "*"),        # caves
    (378, 380), (408, 386), (440, 384), (478, 388), (505, 368), (525, 340), (545, 326),
    (565, 323, "*"),        # cliff tops
    (595, 325), (625, 322), (655, 308), (683, 290), (683, 270),
    (667, 255, "*"),        # dark city
    (700, 262), (740, 262), (780, 258), (820, 255), (845, 256),
    (865, 255, "*"),        # frozen tower
    (893, 238), (915, 215), (925, 193), (915, 170), (918, 145), (933, 122),
    (943, 100, "*"),        # dark keep
]
STOP_NAMES = ["town", "forest", "cave", "mountain", "city", "ice", "keep"]


def path_masks(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = (r > 110) & (g < 70) & (b < 60) & (r > 2 * g)
    glow = (r > 190) & (g > 90) & (b < 130) & (r - b > 110)
    return red, glow


def snap(route, red):
    ys, xs = np.nonzero(red)
    out = []
    for p in route:
        x, y = p[0], p[1]
        if len(p) == 3:                     # stops stay where they are drawn
            out.append((float(x), float(y)))
            continue
        d = (xs - x) ** 2 + (ys - y) ** 2
        near = d < 16 ** 2
        if near.sum() > 25:
            out.append((float(xs[near].mean()), float(ys[near].mean())))
        else:
            out.append((float(x), float(y)))
    return out


def catmull(pts, steps=24):
    """Catmull-Rom through all points; returns (dense points, index of each input point)."""
    P = [pts[0]] + pts + [pts[-1]]
    dense, at = [], []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = (np.array(P[j]) for j in (i - 1, i, i + 1, i + 2))
        at.append(len(dense))
        for s in range(steps):
            t = s / steps
            dense.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    at.append(len(dense))
    dense.append(np.array(P[-2]))
    return dense, at


def rasterise(dense, at, stop_idx):
    """8-connected pixel line at 320x256; returns pixels and the pixel index of each stop."""
    pix, stop_pix = [], []
    want = {at[i]: k for k, i in enumerate(stop_idx)}
    for n, p in enumerate(dense):
        x, y = int(round(p[0] * SCALE)), int(round(p[1] * SCALE))
        if not pix or (x, y) != pix[-1]:
            # fill any jump so consecutive pixels touch (8-connected)
            while pix and max(abs(x - pix[-1][0]), abs(y - pix[-1][1])) > 1:
                px, py = pix[-1]
                pix.append((px + (x > px) - (x < px), py + (y > py) - (y < py)))
            pix.append((x, y))
        if n in want:
            stop_pix.append(len(pix) - 1)
    # drop corner pixels (an L step: a, b, c where a and c touch diagonally)
    clean = []
    for i, p in enumerate(pix):
        if clean and i + 1 < len(pix) and i not in stop_pix:
            a, c = clean[-1], pix[i + 1]
            if max(abs(a[0] - c[0]), abs(a[1] - c[1])) == 1:
                continue
        clean.append(p)
    stops = [clean.index(pix[s]) for s in stop_pix]
    return clean, stops


def paint_out(a, mask, iters=200):
    """Fill masked pixels from their neighbours (iterated averaging)."""
    a = a.astype(np.float64)
    known = ~mask
    a[mask] = 0
    w = known.astype(np.float64)
    for _ in range(iters):
        if known.all():
            break
        acc = np.zeros_like(a)
        cnt = np.zeros(w.shape)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                acc += np.roll(np.roll(a * w[..., None], dy, 0), dx, 1)
                cnt += np.roll(np.roll(w, dy, 0), dx, 1)
        fill = (~known) & (cnt > 2)
        a[fill] = acc[fill] / cnt[fill][:, None]
        w[fill] = 1
        known = known | fill
    return a


def dilate(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def main():
    debug = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    src = np.asarray(Image.open(SRC).convert("RGB")).astype(np.int32)
    H, W = src.shape[:2]
    red, glow = path_masks(src)
    route = snap(ROUTE, red)
    stop_idx = [i for i, p in enumerate(ROUTE) if len(p) == 3]
    dense, at = catmull(route)

    # what to paint out: red and marker glow near the route, plus the
    # stray bit of path leaving the town to the left
    band = np.zeros((H, W), bool)
    for p in dense:
        x, y = int(p[0]), int(p[1])
        band[max(0, y - 22):y + 23, max(0, x - 22):x + 23] = True
    for i in stop_idx:
        x, y = ROUTE[i][0], ROUTE[i][1]
        band[y - 34:y + 30, x - 24:x + 25] = True
    band[735:775, 110:180] = True
    mask = dilate((red | glow) & band, 3)
    # the town's fires are red and orange too: there, only the path's line
    town = np.zeros((H, W), bool)
    town[600:800, 0:300] = True
    tight = np.zeros((H, W), bool)
    for p in dense[:at[1] + 1]:
        x, y = int(p[0]), int(p[1])
        tight[y - 9:y + 10, x - 9:x + 10] = True
    tight[722:756, 158:192] = True
    tight[745:770, 110:180] = True
    mask = np.where(town, dilate((red | glow) & tight, 2), mask)
    clean = paint_out(src, mask)
    clean = np.clip(clean + 0.5, 0, 255).astype(np.uint8)

    small = Image.fromarray(clean).resize((320, 256), Image.LANCZOS)
    small.save(OUT_TRUE)
    q = small.quantize(colors=NUM_IMAGE_COLOURS, method=Image.Quantize.MEDIANCUT,
                       dither=Image.Dither.NONE)
    # darkest colour first: colour 0 is also the border and the blank screen
    pal = q.getpalette()[:NUM_IMAGE_COLOURS * 3]
    order = sorted(range(NUM_IMAGE_COLOURS),
                   key=lambda i: 299 * pal[i * 3] + 587 * pal[i * 3 + 1] + 114 * pal[i * 3 + 2])
    q = q.remap_palette(order)
    pal = q.getpalette()[:NUM_IMAGE_COLOURS * 3]
    pal += [0] * (NUM_IMAGE_COLOURS * 3 - len(pal))
    # reserved colours (set by the game): trail, path dark, path bright,
    # visited stop, unvisited stop, current stop pulse x3
    pal += [0] * ((256 - NUM_IMAGE_COLOURS) * 3)
    q.putpalette(pal)
    q.save(OUT_PNG, optimize=True)

    pix, stops = rasterise(dense, at, stop_idx)
    with open(OUT_JSON, "w") as f:
        json.dump({"stops": stops, "names": STOP_NAMES,
                   "path": [[x, y] for x, y in pix]}, f, separators=(",", ":"))
    print(f"map: {len(pix)} path pixels, stops at {stops}")

    if debug:
        dbg = np.asarray(q.convert("RGB")).copy()
        for x, y in pix:
            dbg[y, x] = (255, 40, 40)
        for s in stops:
            x, y = pix[s]
            dbg[y - 1:y + 2, x - 1:x + 2] = (255, 255, 0)
        Image.fromarray(dbg).resize((960, 768), Image.NEAREST).save(debug)
        Image.fromarray(clean).save(debug.replace(".png", "_clean.png"))


if __name__ == "__main__":
    main()
