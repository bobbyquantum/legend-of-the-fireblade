#!/usr/bin/env python3
"""The bosses' shots: art/mobs/shots_<region>.png and .json, one sheet a region, in its colours.

  python3 tools/art/mobs/shots.py [--preview FILE.png]

Drawn by hand as shapes, at eight times the size, then brought down to pixels (each takes the colour most of it has), so
a line stays a line. All of them are about 22 px across where the hit box is 12 (game.h SHOT_W): easy to see, and kind to
a player who cuts it fine. Two rules make them stand out from any backdrop: a black outline all round, and a core that is
white or close to it. What has to be told apart has its own shape as well as its own colour.

A cell is 32 px wide; the box's middle is the middle of the cell. What runs along the ground sits on the box's foot.
Frames: game.h SF_*. A region has only those its boss throws; game_shot_frame picks one, build_assets.py finds it here.
"""
import argparse, json, math, os
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "art", "mobs")
S = 8                       # drawn this many times bigger
W, H, BOX = 32, 32, 12      # the cell and the hit box
FOOT = H // 2 + BOX // 2    # the box's lower edge
VINE_H = 72                 # the forest's cells are taller: a root's tip is the box's top, VINE_TOP down
VINE_TOP = 10
VINE_STEP = 14              # game.h SHOT_VINE_STEP: a taller root for every so many px it has risen


def cell(h=H):
    im = Image.new("L", (W * S, h * S), 0)
    return im, ImageDraw.Draw(im)


def pts(*xy):
    return [(x * S, y * S) for x, y in xy]


def down(im):
    """Pixels: the colour most of each has (0 see-through if at least half of it is)."""
    a = np.asarray(im)
    h, w = a.shape[0] // S, a.shape[1] // S
    b = a.reshape(h, S, w, S).transpose(0, 2, 1, 3).reshape(h, w, S * S)
    counts = np.stack([(b == c).sum(2) for c in range(16)], 2)
    solid = S * S - counts[:, :, 0]
    counts[:, :, 0] = 0
    return np.where(solid * 2 > S * S, counts.argmax(2), 0).astype(np.uint8)


def outline(a, colour=1):
    """One pixel of outline round everything drawn."""
    p = np.pad(a, 1) > 0
    near = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return np.where((a == 0) & near, colour, a).astype(np.uint8)


def turned(points, deg, cx=W / 2, cy=H / 2, k=0.84):
    """Points about the middle, turned; k: long ones no longer than 24 px, or the A1200 can't draw eight at once in time."""
    c, s = k * math.cos(math.radians(deg)), k * math.sin(math.radians(deg))
    return pts(*[(cx + x * c - y * s, cy + x * s + y * c) for x, y in points])


# ---- the light, laid on pixel by pixel once a shape is down

def facets(a, ramp, n, seed):
    """Broken rock: the shape split into n faces, each as bright as it is turned to the light (above left), with a dark
    crease between two faces and the lit edges caught."""
    rnd = np.random.default_rng(seed)
    ys, xs = np.nonzero(a > 1)
    cy, cx = ys.mean(), xs.mean()
    r = max(ys.max() - ys.min(), xs.max() - xs.min()) / 2 + 0.5
    seeds = []
    while len(seeds) < n:                                   # spread out: the best of a few tries each time
        k = rnd.integers(0, len(ys), 12)
        seeds.append(max(((ys[i], xs[i]) for i in k), key=lambda q: min([np.hypot(q[0] - v, q[1] - u) for v, u in seeds] or [0])))
    out = a.copy()
    near = {}
    for y, x in zip(ys, xs):
        near[y, x] = min(range(n), key=lambda i: np.hypot(y - seeds[i][0], x - seeds[i][1]))
    for (y, x), i in near.items():
        v, u = (seeds[i][0] - cy) / r, (seeds[i][1] - cx) / r
        lit = -0.62 * u - 0.78 * v + 0.10 * ((x + y) % 2) - 0.35 * (((y - cy) / r) + ((x - cx) / r)) * 0.5
        c = 3 if lit > 0.80 else 2 if lit > 0.05 else 1 if lit > -0.80 else 0
        if near.get((y + 1, x), i) != i or near.get((y, x + 1), i) != i:
            c = max(0, c - 1)
        elif near.get((y - 1, x), i) != i and lit > 0:
            c = min(3, c + 1)
        out[y, x] = ramp[c]
    return out


def ball(a, ramp, cx, cy, r, power=1.0):
    """A round thing lit from above left, dithered between its colours (dark to light)."""
    out = a.copy()
    for y, x in zip(*np.nonzero(a > 1)):
        v, u = (y + 0.5 - cy) / r, (x + 0.5 - cx) / r
        z = math.sqrt(max(0.0, 1 - u * u - v * v))
        lit = max(0.0, -0.48 * u - 0.60 * v + 0.64 * z) ** power
        t = lit * len(ramp) + ((x + y) % 2) * 0.35 - 0.17
        out[y, x] = ramp[int(min(max(t, 0), len(ramp) - 1))]
    return out


# ---- the shapes: colours are given from dark to light, as places in the region's palette

def stone(ramp, spots=(), cy=H / 2, seed=3, r=10.5):
    """A rough boulder, lit from above left, with a bright rim there."""
    rnd = np.random.default_rng(seed)
    im, d = cell()
    n = 11
    rad = [r * (0.88 + 0.14 * rnd.random()) for _ in range(n)]

    def ring(k, dx=0.0, dy=0.0):
        return pts(*[(W / 2 + dx + rad[i] * k * math.cos(2 * math.pi * i / n), cy + dy + rad[i] * k * math.sin(2 * math.pi * i / n))
                     for i in range(n)])
    d.polygon(ring(1), fill=ramp[3])
    a = facets(outline(down(im)), ramp, 9, seed)
    im, d = cell()
    for x, y, q, c in spots:
        d.polygon(pts((W / 2 + x, cy + y - q), (W / 2 + x + q * 0.7, cy + y), (W / 2 + x, cy + y + q), (W / 2 + x - q * 0.7, cy + y)), fill=c)
    gem = down(im)
    return np.where((gem > 0) & (a > 1), gem, a).astype(np.uint8)


def orb(ramp, cy=H / 2, rays=8, r=10.5):
    """A ball of power: a white heart, brighter to the middle, with points all round so it isn't taken for a stone."""
    im, d = cell()
    star = [(W / 2 + (r if i % 2 == 0 else r * 0.74) * math.cos(math.pi * i / rays), cy + (r if i % 2 == 0 else r * 0.74) * math.sin(math.pi * i / rays))
            for i in range(2 * rays)]
    d.polygon(pts(*star), fill=ramp[0])
    a = outline(down(im))
    out = a.copy()
    for y, x in zip(*np.nonzero(a > 1)):                    # streams of light winding out of the heart
        v, u = y + 0.5 - cy, x + 0.5 - W / 2
        q, t = math.hypot(u, v) / r, math.atan2(v, u)
        heat = 1.02 - q + 0.07 * math.sin(5 * t + q * 9 + 1) + 0.05 * ((x + y) % 2)
        out[y, x] = 15 if heat > 0.62 else ramp[2] if heat > 0.42 else ramp[1] if heat > 0.24 else ramp[0]
    return out


def feather(deg, body, shade, tip, under):
    """A long feather flying point first; its point is red-hot, to be told from the snow."""
    im, d = cell()
    d.polygon(turned([(-13, 0), (-9, -4.6), (2, -4.8), (9, -2.4), (14, 0), (9, 2.4), (2, 4.8), (-9, 4.6)], deg), fill=shade)
    d.polygon(turned([(-13, 0), (-9, -4.6), (2, -4.8), (9, -2.4), (14, 0)], deg), fill=body)
    d.polygon(turned([(5, -3.8), (9, -2.4), (14.4, 0), (9, 2.4), (5, 3.8)], deg), fill=tip)
    for x in (-8, -3):                      # the barbs' gaps
        d.polygon(turned([(x, 5), (x + 2.6, 1.6), (x + 1.2, 5)], deg), fill=0)
        d.polygon(turned([(x, -5), (x + 2.6, -1.6), (x + 1.2, -5)], deg), fill=0)
    for x in (-10, -6, -2, 2):                                  # and the barbs themselves, swept back from the shaft
        d.line(turned([(x + 3, 0), (x, -4.4)], deg), fill=shade, width=S - 3)
        d.line(turned([(x + 3, 0), (x, 4.4)], deg), fill=under, width=S - 3)
    d.line(turned([(-13, 0), (6, 0)], deg), fill=1, width=S - 2)
    d.line(turned([(7, -1.2), (11.5, -0.4)], deg), fill=15, width=S - 2)
    return outline(down(im))


def crystal(deg, light, mid, dark):
    """A splinter of ice: two lit faces and a dark one."""
    im, d = cell()
    d.polygon(turned([(-12, 0), (-6, -5.6), (6, -4.4), (14.5, 0), (6, 4.4), (-6, 5.6)], deg), fill=dark)
    d.polygon(turned([(-12, 0), (-6, -5.6), (6, -4.4), (14.5, 0), (-2, 1.2)], deg), fill=mid)
    d.polygon(turned([(-6, -5.6), (6, -4.4), (14.5, 0), (-1, -1.6)], deg), fill=light)
    d.line(turned([(-6, 5.6), (-2, 1.2), (6, 4.4)], deg), fill=mid, width=S - 3)          # the edges between its faces
    d.line(turned([(-6, -5.6), (-1, -1.6), (-12, 0)], deg), fill=dark, width=S - 4)
    d.line(turned([(1, 2.6), (8, 1.4)], deg), fill=light, width=S - 3)                      # a gleam from inside
    return outline(down(im))


def flame(ramp):
    """A tongue of fire running along the ground."""
    im, d = cell()
    y = FOOT
    d.polygon(pts((5, y), (6, y - 9), (9, y - 6), (11, y - 16), (15, y - 10), (18, y - 21), (21, y - 11), (24, y - 14), (26, y - 6), (27, y)), fill=ramp[0])
    d.polygon(pts((8, y), (9, y - 5), (12, y - 11), (15, y - 7), (18, y - 16), (20, y - 8), (23, y - 9), (24, y)), fill=ramp[1])
    d.polygon(pts((11, y), (13, y - 6), (15, y - 4), (17.5, y - 10), (19, y - 5), (21, y)), fill=ramp[2])
    d.polygon(pts((14, y), (17, y - 5), (19, y)), fill=15)
    return outline(down(im))


def gust(ramp):
    """A cutting blade of wind, its edge the way it flies."""
    im, d = cell()
    d.polygon(pts((10, 4), (18, 5.5), (24, 10.5), (26.5, 16), (24, 21.5), (18, 26.5), (10, 28), (16, 23), (18.5, 16), (16, 9)), fill=ramp[0])
    d.polygon(pts((14, 5), (20, 8), (24.5, 13), (26, 16), (24.5, 19), (20, 24), (14, 27), (20, 21), (21.6, 16), (20, 11)), fill=15)
    d.polygon(pts((4, 9), (9, 10.5), (12.5, 16), (9, 21.5), (4, 23), (7.5, 16)), fill=ramp[1])
    return outline(down(im))


def bolt(edge):
    """Lightning: as tall as the cell, so that from one tick to the next it is one bolt."""
    im, d = cell()
    z = [(19, 1), (12, 13), (17, 14), (11, 31)]
    for fork in ([(12, 13), (7, 17), (6, 21)], [(17, 14), (22, 19), (22, 23)]):
        d.line(pts(*fork), fill=edge, width=2 * S, joint="curve")
    d.line(pts(*z), fill=edge, width=7 * S, joint="curve")
    d.line(pts(*z), fill=15, width=3 * S, joint="curve")
    return outline(down(im))


def warning(sky):
    """Something is coming, here: a red sign with a white stroke, pointing down from the sky or up from the ground."""
    im, d = cell()
    if sky:
        y = 7
        d.polygon(pts((7, y), (25, y), (16, y + 17)), fill=12)
        d.polygon(pts((14.2, y + 3), (17.8, y + 3), (16.8, y + 9.5), (15.2, y + 9.5)), fill=15)
        d.ellipse([14.8 * S, (y + 10.4) * S, 17.2 * S, (y + 12.8) * S], fill=15)
    else:
        y = FOOT
        d.polygon(pts((16, y - 18), (25, y - 1), (7, y - 1)), fill=12)
        d.polygon(pts((14.2, y - 13), (17.8, y - 13), (16.8, y - 6.5), (15.2, y - 6.5)), fill=15)
        d.ellipse([14.8 * S, (y - 5.4) * S, 17.2 * S, (y - 3) * S], fill=15)
    return outline(down(im))


def root(rise, ramp, thorn, bark):
    """A thorny root coming up: its tip where the box is, its foot in the ground, longer the higher it has come."""
    im, d = cell(VINE_H)
    top, foot = VINE_TOP, VINE_TOP + BOX + rise
    n = 24

    def x(t):
        return 16 + 2.6 * math.sin(t * 5.2) * t
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        y, w = top + (foot - top) * t, 0.6 + 6.2 * min(1.0, t * (0.55 + rise / 60)) ** 0.8
        left.append((x(t) - w, y)); right.append((x(t) + w, y))
    d.polygon(pts(*(left + right[::-1])), fill=ramp[0])
    d.polygon(pts(*(left + [(a + (b - a) * 0.72, y) for (a, y), (b, _) in zip(left, right)][::-1])), fill=ramp[1])
    d.polygon(pts(*(left + [(a + (b - a) * 0.36, y) for (a, y), (b, _) in zip(left, right)][::-1])), fill=ramp[2])
    for q, dark in ((0.2, 0), (0.52, 0), (0.8, 1)):            # the grain of the bark, winding a little, broken here and there
        line = [(a + (b - a) * (q + 0.07 * math.sin(y * 0.55 + q * 9)), y) for (a, y), (b, _) in zip(left, right)]
        for i in range(3, n - 1):
            if (i + int(q * 10)) % 5 and right[i][0] - left[i][0] > 5:
                d.line(pts(line[i], line[i + 1]), fill=bark if dark else ramp[0], width=S - 3)
    for k, t in enumerate(np.arange(0.2, 0.96, 13 / max(foot - top, 13))):
        i = int(t * n)
        s = 1 if k % 2 else -1
        bx, y = (right if s > 0 else left)[i]
        d.polygon(pts((bx - s, y - 2.4), (bx + s * 5, y - 5), (bx - s, y + 2.4)), fill=thorn)
    d.polygon(pts((16, top - 0.5), (19.4, top + 9), (16, top + 7), (12.6, top + 9)), fill=15)
    return outline(down(im))


def pod(ramp):
    """A seed the tree spits: a green burr with a pale eye."""
    im, d = cell()
    burr = [(16 + (11 if i % 2 == 0 else 7.6) * math.cos(math.pi * i / 9), 16 + (11 if i % 2 == 0 else 7.6) * math.sin(math.pi * i / 9)) for i in range(18)]
    d.polygon(pts(*burr), fill=ramp[1])
    a = ball(outline(down(im)), (8, *ramp, ramp[2]), 16, 16, 11.5, 0.8)
    for i in range(9):                                      # the spines' dark seams, turning about it
        t = 2 * math.pi * i / 9
        for q in (5.5, 6.5, 7.5):
            y, x = int(16 + q * math.sin(t + q * 0.12)), int(16 + q * math.cos(t + q * 0.12))
            if a[y, x] > 1:
                a[y, x] = ramp[0]
    a[10:13, 11:15] = a[11:12, 10:16] = 15
    return a


def tall(a):
    """A 32 px frame in the forest's taller cell, where the box is as far from the top (VINE_TOP)."""
    b = np.zeros((VINE_H, W), np.uint8)
    b[:H] = a
    return b


LOW = FOOT - 11             # middle of a round thing that rolls
DIRS = {"shard": 0, "shard_down": 35, "shard_up": -35, "shard_fall": 90, "shard_rise": -90}


def sheets():
    keep_orb = (4, 7, 14)
    return {
        "village": {"fire": flame((12, 6, 7)), "rock": stone((11, 12, 6, 7), seed=5)},
        "forest": {"rock": pod((5, 6, 7)), "mark": warning(False), **{f"vine{k}": root(k * VINE_STEP, (3, 4, 10), 7, 2) for k in range(5)}},
        "cave": {"rock": stone((3, 10, 14, 15), ((4, 5, 3.4, 7),)), "roll": stone((3, 10, 14, 15), ((4, 5, 3.4, 7),), cy=LOW)},
        "mountain": {k: feather(a, 15, 10, 12, 9) for k, a in DIRS.items()},
        "city": {"bolt": bolt(13), "mark_sky": warning(True), "orb": orb((13, 6, 6)), "orb_low": orb((13, 6, 6), cy=LOW)},
        "ice": {k: crystal(a, 15, 13, 3) for k, a in DIRS.items()},
        "keep": {"orb": orb(keep_orb), "wind": gust((13, 7)), "bolt": bolt(7), "mark_sky": warning(True),
                 **{k: crystal(a, 15, 13, 4) for k, a in DIRS.items() if k in ("shard", "shard_down", "shard_up")}},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--preview")
    a = ap.parse_args()
    themes = json.load(open(os.path.join(ROOT, "levels", "campaign.json")))["themes"]
    rows = []
    for name, frames in sheets().items():
        pal = []
        for c in themes[name]["palette"]:
            c = c.lstrip("#")
            c = "".join(x * 2 for x in c) if len(c) == 3 else c
            pal.append([int(c[i:i + 2], 16) for i in (0, 2, 4)])
        h = VINE_H if name == "forest" else H
        im = Image.new("P", (W * len(frames), h), 0)
        im.putpalette([v for c in pal for v in c] + [0] * (768 - 48))
        for i, (k, f) in enumerate(frames.items()):
            im.paste(Image.fromarray(f if f.shape[0] == h else tall(f), "P"), (i * W, 0))
        im.info["transparency"] = 0
        im.save(os.path.join(OUT, f"shots_{name}.png"), transparency=0)
        js = {"kind": "shots", "cell": [W, h], "frames": list(frames)}
        json.dump(js, open(os.path.join(OUT, f"shots_{name}.json"), "w"))
        open(os.path.join(OUT, f"shots_{name}.json"), "a").write("\n")
        rows.append(im.convert("RGBA"))
        print(name, " ".join(frames))
    if a.preview:
        out = Image.new("RGBA", (W * 9 * 3, sum(r.height for r in rows) * 3), (70, 90, 130, 255))
        y = 0
        for r in rows:
            r = r.resize((r.width * 3, r.height * 3), 0)
            out.alpha_composite(r, (0, y))
            y += r.height
        out.save(a.preview)


if __name__ == "__main__":
    main()
