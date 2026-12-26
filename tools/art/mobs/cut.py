#!/usr/bin/env python3
"""Cuts the generated enemy sprite sheets into game frames.

    python3 tools/art/mobs/cut.py [--preview FILE.png] name ...      (from the repo root)

Each art/mobs/src/<name>.png is a picture made with an image model (see art/mobs/README.md): the creature on a
transparent background in two rows, a six-frame walk (or wing-beat) cycle on top and, below, two attack frames, a hurt
frame and two death frames. This finds the frames, lines them up (feet on the bottom line for walkers, the body's middle
for flyers, the body's middle column for both), scales them to the game's size and writes art/mobs/<name>.png: the 11
frames side by side in cells of the sheet's size, true colour with alpha. tools/assets/build_assets.py turns them into each
region's 15 colours.

Not every sheet in art/mobs comes out the same if it is cut again (orc_warlord.png doesn't): compare before you commit one.
That is why it wants names, and has no "all of them".

MOBS below gives each one's height in the game (walkers: the walk frames' height in pixels, flyers: their width) and its cell.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "art", "mobs", "src")
OUT = os.path.join(ROOT, "art", "mobs")
FRAMES = ["walk0", "walk1", "walk2", "walk3", "walk4", "walk5", "attack0", "attack1", "hurt", "die0", "die1"]
# bosses (game.h BF_*): two rows of six, a four-frame walk, a roar, hurt; two attacks (wind-up, blow), beaten, dead
BOSS_FRAMES = ["walk0", "walk1", "walk2", "walk3", "roar", "hurt", "wind_a", "hit_a", "wind_b", "hit_b", "down", "dead"]

# name: (kind, size in the game, cell w, cell h)
MOBS = {
    "orc":         ("walker", 58, 64, 64),
    "bandit":      ("walker", 52, 64, 64),
    "sprout":      ("walker", 42, 64, 48),
    "beetle":      ("walker", 26, 64, 48),
    "raider":      ("walker", 56, 64, 64),
    "thug":        ("walker", 56, 64, 64),
    "frost_guard": ("walker", 58, 64, 64),
    "cultist":     ("walker", 54, 64, 64),
    "bat":         ("flyer", 48, 64, 64),
    "hawk":        ("flyer", 46, 64, 64),
    "spark":       ("flyer", 40, 64, 56),
    "frost_wisp":  ("flyer", 34, 64, 48),
    "imp":         ("flyer", 42, 64, 64),
    # bosses: kind "boss" (feet on the bottom line, scaled by the walk frames' height)
    "orc_warlord": ("boss", 88, 128, 120),
    "treant":      ("boss", 96, 128, 120),
    "golem":       ("boss", 88, 128, 128),
    "wind_harpy":  ("boss_fly", 72, 144, 128),    # boss_fly: centred in its cell, like a flyer
    "storm_lord":  ("boss_fly", 84, 128, 112),
    "sister":      ("boss", 62, 112, 80),
    "warlock":     ("boss", 82, 128, 112),
}


def runs(mask1d, gap):
    """Runs of True in a 1-D mask, joined across gaps shorter than `gap`."""
    idx = np.flatnonzero(mask1d)
    if not len(idx):
        return []
    out = [[idx[0], idx[0]]]
    for i in idx[1:]:
        if i - out[-1][1] <= gap:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [(a, b + 1) for a, b in out]


def segment(alpha, n, drop=0.0):
    """n frames from left to right in a band: column runs, the smallest merged into a neighbour (bits of effect or
    debris) until there are n, the widest split at its thinnest column if there are too few."""
    cols = alpha.sum(0)
    segs = runs(cols > 0, 3)
    if drop:                                # loose projectiles (a thrown orb, spat seeds): the game draws its own
        big = max(cols[a:b].sum() for a, b in segs)
        while len(segs) > n:
            mass = [cols[a:b].sum() for a, b in segs]
            i = int(np.argmin(mass))
            if mass[i] >= drop * big:
                break
            del segs[i]
    while len(segs) > n:
        mass = [cols[a:b].sum() for a, b in segs]
        i = int(np.argmin(mass))
        if i == 0:
            j = 1
        elif i == len(segs) - 1:
            j = i - 1
        else:
            j = i - 1 if segs[i][0] - segs[i - 1][1] <= segs[i + 1][0] - segs[i][1] else i + 1
        a, b = min(i, j), max(i, j)
        segs[a:b + 1] = [(segs[a][0], segs[b][1])]
    while len(segs) < n:
        i = int(np.argmax([b - a for a, b in segs]))
        a, b = segs[i]
        m = a + (b - a) // 4 + int(np.argmin(cols[a + (b - a) // 4:b - (b - a) // 4]))
        segs[i:i + 1] = [(a, m), (m, b)]
    return segs


def label(mask, step=4):
    """Connected pieces of a mask (on a coarse grid, so near-touching bits join): a label per pixel, 0 = empty."""
    from collections import deque
    h, w = mask.shape
    g = mask[:h - h % step, :w - w % step].reshape(h // step, step, w // step, step).any((1, 3))
    lab = np.zeros(g.shape, np.int32)
    n = 0
    for y, x in zip(*np.nonzero(g)):
        if lab[y, x]:
            continue
        n += 1
        lab[y, x] = n
        q = deque([(y, x)])
        while q:
            cy, cx = q.popleft()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < g.shape[0] and 0 <= nx < g.shape[1] and g[ny, nx] and not lab[ny, nx]:
                        lab[ny, nx] = n
                        q.append((ny, nx))
    full = np.zeros((h, w), np.int32)
    full[:h - h % step, :w - w % step] = np.repeat(np.repeat(lab, step, 0), step, 1)
    return full * mask, n


def by_piece(mk, y0, y1, n):
    """Frames of a boss row as connected pieces: the n biggest are the poses (left to right); smaller bits go to
    the pose whose width they sit over (debris, a bolt, a staff tip), loose ones in between (a thrown boulder,
    an orb, seeds) are dropped, as the game draws its own shots. None if the poses don't come apart."""
    lab, cnt = label(mk[y0:y1] > 0, 2)
    if cnt < n:
        return None
    mass = np.bincount(lab.ravel(), minlength=cnt + 1)
    mass[0] = 0
    order = np.argsort(-mass)
    poses = order[:n]
    if mass[poses[-1]] < 0.2 * mass[poses[0]]:
        return None
    span = {}
    for c in poses:
        xs = np.nonzero(lab == c)[1]
        span[c] = (xs.min(), xs.max())
    poses = sorted(poses, key=lambda c: span[c][0])
    own = {c: [c] for c in poses}
    for c in order[n:]:
        if not mass[c]:
            break
        xs = np.nonzero(lab == c)[1]
        cx = xs.mean()
        best = [p for p in poses if span[p][0] <= cx <= span[p][1]]
        if best:
            own[min(best, key=lambda p: abs((span[p][0] + span[p][1]) / 2 - cx))].append(c)
    out = []
    for p in poses:
        pm = np.zeros(mk.shape, np.int32)
        pm[y0:y1] = np.isin(lab, own[p]) & (mk[y0:y1] > 0)
        out.append(pm)
    return out


def lift(im):
    """Bosses come out dark and muddy in a region's 15 colours: lift the mid-tones, more colour and contrast first."""
    from PIL import ImageEnhance
    a = im.astype(np.float32)
    a[..., :3] = 255 * (a[..., :3] / 255) ** 0.8
    rgb = Image.fromarray(a[..., :3].astype(np.uint8))
    rgb = ImageEnhance.Contrast(ImageEnhance.Color(rgb).enhance(1.4)).enhance(1.1)
    return np.dstack([np.array(rgb), im[..., 3]])


def cut(name):
    kind, size, cw, ch = MOBS[name]
    im = np.array(Image.open(os.path.join(SRC, name + ".png")).convert("RGBA"))
    boss = kind.startswith("boss")
    if boss:
        im = lift(im)
    alpha = (im[..., 3] > 100).astype(np.int32)
    bands = runs(alpha.sum(1) > 0, 10)
    bands = sorted(bands, key=lambda r: -alpha[r[0]:r[1]].sum())[:2]
    bands.sort()
    masks = [alpha, alpha]
    if len(bands) == 1:
        # the rows overlap (a raised staff, a bolt): split at the emptiest middle line, then give each separate
        # piece to the row that holds most of it, so a staff tip poking up from row 2 stays in row 2
        y0, y1 = bands[0]
        rows = alpha[y0:y1].sum(1)
        a, b = (y1 - y0) // 3, 2 * (y1 - y0) // 3
        m = y0 + a + int(np.argmin(rows[a:b]))
        lab, n = label(alpha > 0)
        top = np.zeros(n + 1, bool)
        for c in range(1, n + 1):
            ys = np.nonzero(lab == c)[0]
            top[c] = (ys < m).sum() * 2 > len(ys)
        masks = [alpha * top[lab], alpha * (~top[lab] & (lab > 0))]
        bands = []
        for mk in masks:
            r = np.flatnonzero(mk.sum(1))
            bands.append((r[0], r[-1] + 1))
    assert len(bands) == 2, (name, bands)
    names = BOSS_FRAMES if boss else FRAMES
    frames, fmask = [], []
    for (y0, y1), n, mk in zip(bands, (6, 6) if boss else (6, 5), masks):
        pieces = by_piece(mk, y0, y1, n) if boss else None
        if pieces:
            for pm in pieces:
                ys, xs = np.nonzero(pm)
                frames.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
                fmask.append(pm)
            continue
        for x0, x1 in segment(mk[y0:y1], n, 0.12 if boss else 0.0):
            a = mk[y0:y1, x0:x1]
            rows = np.flatnonzero(a.sum(1))
            frames.append((x0, y0 + rows[0], x1, y0 + rows[-1] + 1))
            fmask.append(mk)
    # scale from the walk frames: walkers by height, flyers by width
    walk = frames[:4] if boss else frames[:6]
    ref = np.median([(f[3] - f[1]) if kind != "flyer" else (f[2] - f[0]) for f in walk])
    k = size / ref
    out = Image.new("RGBA", (cw * len(names), ch), (0, 0, 0, 0))
    info = []
    for i, (x0, y0, x1, y1) in enumerate(frames):
        a = fmask[i][y0:y1, x0:x1]
        # middle column: the mass of the body's middle rows (the weapon is thin and is left out by the weighting)
        h = y1 - y0
        band = a[int(h * 0.3):int(h * 0.75)] if (kind == "walker" and i < 9) or (kind == "boss" and i < 10) else a
        colmass = band.sum(0).astype(float) ** 2
        cx = (colmass * np.arange(len(colmass))).sum() / max(1, colmass.sum())
        if kind in ("flyer", "boss_fly"):
            rowmass = a.sum(1).astype(float) ** 2
            cy = (rowmass * np.arange(len(rowmass))).sum() / max(1, rowmass.sum())
        crop = im[y0:y1, x0:x1].copy()
        if fmask[i] is not alpha:
            crop[..., 3] = np.where(a > 0, crop[..., 3], 0)
        piece = Image.fromarray(crop)
        w2, h2 = max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))
        # premultiplied resize so the edges don't pick up the transparent colour
        p = np.array(piece).astype(np.float32)
        p[..., :3] *= p[..., 3:4] / 255
        pr = np.array(Image.fromarray(p.astype(np.uint8)).resize((w2, h2), Image.LANCZOS)).astype(np.float32)
        pa = pr[..., 3:4]
        pr[..., :3] = np.where(pa > 0, pr[..., :3] * 255 / np.maximum(pa, 1), 0)
        pr[..., 3] = np.where(pa[..., 0] >= 110, 255, 0)
        piece = Image.fromarray(np.clip(pr, 0, 255).astype(np.uint8))
        px = round(cw // 2 - cx * k)
        py = ch - h2 if kind not in ("flyer", "boss_fly") else round(ch // 2 - cy * k)
        cell = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        cell.paste(piece, (px, py))
        out.paste(cell, (i * cw, 0))
        info.append({"frame": names[i], "clipped": px < 0 or px + w2 > cw or py < 0 or py + h2 > ch})
    out.save(os.path.join(OUT, name + ".png"))
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump({"kind": kind, "cell": [cw, ch], "frames": names, "scale": round(k, 4),
                   "clipped": [d["frame"] for d in info if d["clipped"]]}, f, indent=1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", nargs="+", choices=MOBS, metavar="name", help=", ".join(MOBS))
    ap.add_argument("--preview", metavar="FILE.png", help="also all of these, one under the other, at twice the size")
    a = ap.parse_args()
    sheets = [cut(n) for n in a.name]
    if a.preview:
        preview(sheets).save(a.preview)


def preview(sheets):
    w = max(s.size[0] for s in sheets)
    prev = Image.new("RGBA", (w, sum(s.size[1] for s in sheets)), (40, 44, 60, 255))
    y = 0
    for s in sheets:
        prev.paste(s, (0, y), s)
        y += s.size[1]
    return prev.resize((prev.size[0] * 2, prev.size[1] * 2), Image.NEAREST)


if __name__ == "__main__":
    main()
