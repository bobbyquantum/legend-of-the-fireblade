#!/usr/bin/env python3
"""Painted gates: the things Kaela breaks open (rooms.py X crate, Z thorns, K cracked wall, Q wall of fire), cut from
the generated painting art/scenery/src/gates.png (ElevenLabs, Dec 17: a stack of crates, a bramble pillar and a
cracked stone pillar with embers in the crack, on magenta) into 16x16 tiles in each region's 16 playfield colours,
and a wall of living fire painted the way tools/art/fire/flames.py paints flames, four frames that loop.

    python3 tools/art/scenery/gate_kit.py [PREVIEW.png]

Writes art/tiles/kits/<theme>_gates.png (128x80) and pastes it into art/tiles/<theme>.png as positions 128-167
(tools/art/tiles/make_tiles.py does the same when it redraws the sheets). Positions (offsets from FIRST, mirrored in
tools/assets/build_assets.py GATE_KIT, a1200/src/main.c and godot/scripts/main.gd):
    0-3    crates (one crate a tile, four of them, picked by the cell)
    4-7    thorns: top, middle A, middle B, foot
    8-11   cracked wall: top, middle A, middle B, foot
    12-15  wall of fire, top, frames 0-3
    16-31  wall of fire, middle A-D (4 * tile + frame)
    32-35  wall of fire, foot, frames 0-3
A column of gate tiles is drawn top / A B A B ... / foot (the fire: A B C D ...; one tile alone: its top). The
fire's tiles flicker through their frames as the flames do (main.c animate_tiles, main.gd).
"""
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.scenery.kits import KITS, cut, quantise  # noqa: E402
from tools.art.palettes import rgb  # noqa: E402
from tools.art.fire.flames import BAYER4, value_noise  # noqa: E402

FIRST = 128
COUNT = 40
THEMES = ["village", "forest", "cave", "mountain", "city", "ice", "keep"]
USE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15]     # not 13 (the sky-blue the HUD and water keep)


def keyed(path):
    """The painting with its magenta made see-through."""
    a = np.array(Image.open(path).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mag = (r > 170) & (b > 170) & (g < 110) & (abs(r - b) < 90)
    alpha = np.where(mag, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([a.astype(np.uint8), alpha]), "RGBA")


def columns(im):
    """The three pillars' boxes, left to right."""
    al = np.array(im)[..., 3] > 0
    xs = al.sum(0) > al.shape[0] * 0.25
    boxes, x = [], 0
    while x < len(xs):
        if xs[x]:
            x0 = x
            while x < len(xs) and xs[x]:
                x += 1
            ys = np.nonzero(al[:, x0:x].any(1))[0]
            boxes.append((x0, int(ys[0]), x, int(ys[-1]) + 1))
        x += 1
    assert len(boxes) == 3, boxes
    return boxes


def pillar(im, box, inset=0):
    """A pillar scaled to 16 px across (its core: `inset` px of the painting off each side), as an RGBA float array."""
    x0, y0, x1, y1 = box
    x0, x1 = x0 + inset, x1 - inset
    h = round((y1 - y0) * 16 / (x1 - x0))
    return cut(im, (x0, y0, x1, y1), (16, h))


def painted(im, pal):
    boxes = columns(im)
    tiles = []
    x0, y0, x1, y1 = boxes[0]                       # crates: five stacked, one a tile
    ch = (y1 - y0) / 5
    for k in range(4):
        t = cut(im, (x0, round(y0 + k * ch), x1, round(y0 + (k + 1) * ch)), (16, 16))
        t[..., 3] = 255
        tiles.append(quantise(t, pal, USE, contrast=1.15))
    for k, inset in ((1, 22), (2, 6)):              # thorns (spikes reach out: take the core), the cracked wall
        p = pillar(im, boxes[k], inset)
        h = p.shape[0]
        m = h // 2 - 16
        parts = [p[:16], p[m:m + 16], p[m + 16:m + 32], p[h - 16:]]
        for t in parts:
            t = t.copy()
            if k == 2:
                t[..., 3] = 255                     # the wall is solid stone
            tiles.append(quantise(t, pal, USE, alpha=110, contrast=1.15))
    return tiles


# --- the wall of fire -----------------------------------------------------------------------------------------------

FIRE_RAMPS = {                                      # dark to white-hot, as the region's own flames (make_tiles.py region_fire)
    "village": [11, 5, 6, 7, 15], "keep": [11, 5, 4, 7, 14, 15], "ice": [8, 3, 13, 7, 15],
}
DEFAULT_RAMP = [11, 3, 12, 15]


def fire_frames(theme, n=4, seed=3, rise=4):
    """The wall of fire: tongues of flame climbing a 16 px curtain, painted as heat (value noise stretched up and
    rising, over a few swaying standing tongues) shaded through the region's fire colours. The middle tiles A-D
    repeat every 64 px. The noise climbs `rise` px a frame; each frame is cross-faded with the same field one loop
    lower down (as tools/art/fire/flames.py does), so frame n-1 runs on into frame 0."""
    rng = np.random.default_rng(seed)
    P = 64                                          # px the middle repeats in
    octs = [(value_noise(16, P // 2, c, rng, P // 2), a) for c, a in ((4, 1.0), (2, 0.55), (1, 0.25))]
    ramp = FIRE_RAMPS.get(theme, DEFAULT_RAMP)
    H = 16 + P + 16                                 # top, middle A-D, foot
    yy, xx = np.mgrid[0:H, 0:16]
    u = np.abs(xx + 0.5 - 8) / 8
    my = np.where(yy < 16, yy + P - 16, np.where(yy >= 16 + P, yy - P, yy - 16)) % P   # top, foot: as the middle's ends

    def field(off):
        rows = ((my + off) % P) // 2                # stretched x2 up the screen
        return sum(nz[rows, xx] * a for nz, a in octs) / 1.8

    def sway(off):
        return 0.12 * np.sin(2 * np.pi * (my + off) / P) + 0.08 * np.sin(2 * np.pi * (2 * (my + off) / P + xx / 16))

    out = [[] for _ in range(6)]
    for t in range(n):
        f = t / n
        off = t * rise
        tb = field(off) * (1 - f) + field(off - n * rise) * f        # rising: sample further down as time goes on
        sw = sway(off) * (1 - f) + sway(off - n * rise) * f
        tongue = 0.5 + 0.5 * np.cos(2 * np.pi * (xx / 16 * 1.5 + sw + 0.2))
        heat = np.clip(0.3 + 0.4 * tongue * (1 - u * 0.4) + (tb - 0.5) * 1.6, 0, 1)
        v = np.clip(1 - (yy + 0.5) / 16, 0, 1)      # the top tile: tongues licking up out of the curtain
        heat = np.where(yy < 16, np.clip(heat * (1.25 - v) - v * 0.3, 0, 1), heat)
        heat = np.clip(heat + np.clip((yy - (16 + P)) / 16, 0, 1) * 0.35, 0, 1)   # white-hot at the ground
        d = heat + (BAYER4[yy % 4, xx % 4] - 0.5) / len(ramp) * 0.6
        k = np.clip(np.floor(d * len(ramp)), 0, len(ramp) - 1).astype(int)
        idx = np.array(ramp)[k].astype(np.uint8)
        idx[(yy < 16) & (heat < 0.14)] = 0          # the top's tips are ragged; the curtain has no holes
        for part in range(6):
            out[part].append(idx[part * 16:part * 16 + 16])
    top, foot = out[0], out[5]
    mid = [out[1 + m][t] for m in range(4) for t in range(n)]           # (tile m, frame t) at 4 * m + t
    return top + mid + foot


def sheet_png(tiles, palette):
    a = np.zeros((COUNT // 8 * 16, 128), np.uint8)
    for n, t in enumerate(tiles):
        a[(n // 8) * 16:(n // 8) * 16 + 16, (n % 8) * 16:(n % 8) * 16 + 16] = t
    im = Image.fromarray(a, "P")
    flat = [v for c in palette for v in rgb(c)]
    im.putpalette(flat + [0] * (768 - len(flat)))
    return im


def paste_into_sheet(theme):
    """Put art/tiles/kits/<theme>_gates.png into the region's sheet at positions FIRST.. (grows the sheet to fit)."""
    kp = os.path.join(KITS, theme + "_gates.png")
    sp = os.path.join(ROOT, "art", "tiles", theme + ".png")
    if not os.path.exists(kp) or not os.path.exists(sp):
        return
    sheet = Image.open(sp)
    kit = np.array(Image.open(kp))
    a = np.array(sheet)
    rows = max(a.shape[0], (FIRST + COUNT) // 8 * 16)
    b = np.zeros((rows, 128), np.uint8)
    b[:a.shape[0]] = a
    b[FIRST // 8 * 16:(FIRST + COUNT) // 8 * 16] = kit
    out = Image.fromarray(b, "P")
    out.putpalette(sheet.getpalette())
    out.save(sp, transparency=0)


def kit(theme, pal, im):
    tiles = painted(im, pal) + fire_frames(theme)
    return tiles + [np.zeros((16, 16), np.uint8)] * (COUNT - len(tiles))


def main():
    camp = json.load(open(os.path.join(ROOT, "levels", "campaign.json")))
    im = keyed(os.path.join(ROOT, "art", "scenery", "src", "gates.png"))
    os.makedirs(KITS, exist_ok=True)
    previews = []
    for theme in THEMES:
        pal = camp["themes"][theme]["palette"]
        sh = sheet_png(kit(theme, pal, im), pal)
        sh.save(os.path.join(KITS, theme + "_gates.png"), transparency=0)
        paste_into_sheet(theme)
        previews.append(sh.convert("RGB").resize((512, 320), Image.NEAREST))
    if len(sys.argv) > 1:
        p = Image.new("RGB", (512, 320 * len(previews)))
        for i, pv in enumerate(previews):
            p.paste(pv, (0, 320 * i))
        p.save(sys.argv[1])
    print("gate kits", THEMES)


if __name__ == "__main__":
    main()
