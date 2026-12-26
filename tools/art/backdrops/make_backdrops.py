#!/usr/bin/env python3
"""Paints the parallax backdrop for each region: art/backdrops/<theme>.png and art/backdrops/backdrops.json.

    python3 tools/art/backdrops/make_backdrops.py            (from the repo root)

The backdrop is the Amiga's second playfield: 384 px wide (it repeats), 256 lines, 15 colours of its own plus colour 0,
which is see-through to the copper sky gradient. A region's backdrop is a stack of bands (clouds, far, mid, near): the
copper re-points the backdrop and sets its scroll at the first line of each band, so each band has its own scroll rate.
Nothing may cross a line where a band starts: whatever straddles it would be torn in two as the bands slide past each
other (check_bands below refuses to write such a backdrop).

Everything is drawn from periodic noise (it wraps at 384 px) as a shade value per pixel on a colour ramp, then ordered
(Bayer) dithering picks between the ramp's colours, the way Amiga artists shaded with few colours. Lines 0-15 are under
the HUD and stay blank.
"""
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.backdrops import painted
from tools.art.fire import flames

OUT = os.path.join(ROOT, "art", "backdrops")
W, H = 384, 256
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16.0
YY, XX = np.mgrid[0:H, 0:W]
DITHER = BAYER[YY % 4, XX % 4]


# --- periodic noise -------------------------------------------------------------------------------------------------------

def _lattice(seed, nx, ny):
    return np.random.default_rng(seed).random((ny, nx))


def noise1(x, cell, seed):
    """Smooth value noise along x, period W; `cell` must divide W."""
    n = W // cell
    g = np.random.default_rng(seed).random(n)
    f = np.asarray(x, float) / cell
    i = np.floor(f).astype(int)
    t = f - i
    t = t * t * (3 - 2 * t)
    return g[i % n] * (1 - t) + g[(i + 1) % n] * t


def fbm1(x, seed, cells=(96, 48, 24, 12, 6), gain=0.5):
    tot, amp, norm = 0.0, 1.0, 0.0
    for k, c in enumerate(cells):
        tot = tot + amp * noise1(x, c, seed * 31 + k)
        norm += amp
        amp *= gain
    return tot / norm


def noise2(cell, seed, celly=None):
    """2D value noise over the whole canvas, periodic in x."""
    cy = celly or cell
    nx, ny = W // cell, H // cy + 2
    g = _lattice(seed, nx, ny)
    fx, fy = XX / cell, YY / cy
    ix, iy = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = g[iy, ix % nx] * (1 - tx) + g[iy, (ix + 1) % nx] * tx
    b = g[iy + 1, ix % nx] * (1 - tx) + g[iy + 1, (ix + 1) % nx] * tx
    return a * (1 - ty) + b * ty


def fbm2(seed, cells=(48, 24, 12, 6, 3), gain=0.55, stretch=1.0):
    tot, amp, norm = 0.0, 1.0, 0.0
    for k, c in enumerate(cells):
        tot = tot + amp * noise2(c, seed * 17 + k, max(1, int(c / stretch)))
        norm += amp
        amp *= gain
    return tot / norm


# --- canvas: indices, painted back to front -------------------------------------------------------------------------------

class Canvas:
    def __init__(self):
        self.a = np.zeros((H, W), np.uint8)
        self.flames = []                  # (centre x, base y, height, half width, seed): animated (see FLAMES)
        self.flame_ramp = None

    def shade(self, mask, t, ramp, dither=True):
        """Paint `mask` with ramp colours picked by shade t in 0..1 (array or scalar), ordered-dithered."""
        t = np.clip(np.broadcast_to(t, (H, W)), 0, 0.999)
        v = t * (len(ramp) - 1)
        if dither:
            v = v + DITHER - 0.5
        k = np.clip(np.floor(v + 0.5), 0, len(ramp) - 1).astype(int)
        idx = np.array(ramp, np.uint8)[k]
        self.a[mask] = idx[mask]

    def fill(self, mask, c):
        self.a[mask] = c

    def rows(self, y0, y1, c):
        self.a[y0:y1] = c


def wrapx(x):
    """Distance in x on the wrapping canvas, from a column (or array of columns) to every column."""
    d = (XX - x) % W
    return np.where(d > W / 2, d - W, d)


def ridge(seed, base, amp, cells=(96, 48, 24, 12, 6), gain=0.5, sharp=0.0):
    """A skyline: the y of the top edge at each column (array of W). `sharp` > 0 makes peaky ridges."""
    x = np.arange(W)
    f = fbm1(x, seed, cells, gain)
    if sharp:
        f = 1 - np.abs(f * 2 - 1) ** (1 + sharp)
        f = (f - f.min()) / (f.max() - f.min())
    return base - amp * f


def below(top):
    return YY >= np.asarray(top)[None, :]


def smooth(v, sigma):
    """Gaussian blur of a periodic row of W values."""
    k = np.exp(-0.5 * (np.arange(-3 * sigma, 3 * sigma + 1) / sigma) ** 2)
    k /= k.sum()
    out = np.zeros(W)
    for i, w in enumerate(k):
        out += w * np.roll(v, i - 3 * sigma)
    return out


def slope_light(top, k=1.6, sigma=3):
    """Light from the upper left: faces whose skyline rises to the right are lit. Per column, -1..1."""
    t = smooth(top, sigma)
    d = np.roll(t, 1) - np.roll(t, -1)
    return np.tanh(d * k / 2)


def mountains(cv, seed, base, amp, ramp, y1, snow_ramp=None, snow_depth=12, sharp=0.9, cells=(96, 48, 24, 12, 6),
              haze=None, detail=0.18):
    """A mountain range: its skyline, faces lit from the left and shaded on the right by the smoothed slope, gullies
    from stretched 2D noise, snow on the tops, and haze (a darker/flatter shade) toward its foot at y1."""
    top = ridge(seed, base, amp, cells=cells, sharp=sharp)
    m = below(top) & (YY < y1)
    lit = slope_light(top, 2.0, 4)[None, :]
    gully = fbm2(seed + 5, (24, 12, 6, 3), stretch=0.35)      # tall thin streaks
    depth = np.clip((YY - top[None, :]) / max(8, (y1 - top.min())), 0, 1)
    t = 0.5 + 0.38 * lit + detail * (gully - 0.5) * 2 - (0.25 * depth if haze is None else 0)
    cv.shade(m, t, ramp)
    if snow_ramp:
        sn = m & (YY < top[None, :] + snow_depth * (0.5 + fbm2(seed + 6, (12, 6, 3)))) & (gully > 0.35)
        cv.shade(sn, 0.5 + 0.5 * lit, snow_ramp)
    if haze is not None:
        hz = m & (DITHER < (depth - 0.45) * 2)
        cv.fill(hz, haze)
    return top


def flame(cv, cx, base, h, w, ramp, seed):
    """A tongue of fire rising from (cx, base), hot at the bottom middle."""
    r = random.Random(seed)
    dx = wrapx(cx)
    y = (base - YY) / h                                     # 0 at the base, 1 at the tip
    wob = 0.18 * np.sin(YY * 0.45 + r.random() * 6) + 0.12 * np.sin(YY * 1.1 + r.random() * 6)
    width = w * np.clip(1 - y, 0, 1) ** 0.7 * (1 + 0.3 * np.sin(y * 7 + r.random() * 6))
    m = (y >= 0) & (y <= 1) & (np.abs(dx / max(1, w) - wob * y) * w <= width)
    heat = (1 - y) * (1 - np.abs(dx) / (width + 1))
    cv.shade(m, np.clip(heat * 1.3, 0, 1), ramp)


def glow(cv, cx, cy, rx, ry, ramp, strength=1.0, under=None):
    """Light thrown on what's already painted: re-shades pixels of the colours in `under` near (cx, cy)."""
    d = np.sqrt((wrapx(cx) / rx) ** 2 + ((YY - cy) / ry) ** 2)
    t = np.clip(1 - d, 0, 1) * strength
    m = t > 0.02
    if under is not None:
        m &= np.isin(cv.a, under)
    cv.shade(m, t, ramp)


def pine(cv, cx, base, h, w, ramp_dark, ramp_light, seed, snow=None):
    """A fir tree: stacked tiers, the left side lit, a few pixels of snow if given."""
    r = random.Random(seed)
    tiers = max(3, int(h / 7))
    for k in range(tiers):
        ty = base - h + k * h / tiers * 0.85
        th = h / tiers * 1.6
        dx = wrapx(cx)
        y = (YY - ty) / th
        half = w * (0.25 + 0.75 * (k + 1) / tiers) * np.clip(y, 0, 1)
        jag = 0.8 * np.sin(XX * 1.7 + k * 3 + r.random()) * (y > 0.8)
        m = (y >= 0) & (y <= 1) & (np.abs(dx) <= half + jag)
        t = np.clip(0.55 - dx / (2 * w + 1) - y * 0.25, 0, 1)
        cv.shade(m, t, ramp_light if k < tiers else ramp_dark)
        if snow is not None:
            cv.fill(m & (y < 0.35) & (dx < half * 0.3) & ((XX + YY + k) % 3 != 0), snow)
    trunk = (np.abs(wrapx(cx)) <= max(1, w // 6)) & (YY >= base - 3) & (YY < base + 2)
    cv.fill(trunk, ramp_dark[0])


def window_lights(cv, mask, period_x, period_y, cols, seed, rate=0.35):
    """Lit windows (2x2 or 2x3) scattered over `mask`, wherever the mask fully covers them."""
    r = random.Random(seed)
    for y in range(0, H - 3, period_y):
        for x in range(0, W, period_x):
            if r.random() > rate:
                continue
            xx, yy = (x + r.randrange(period_x)) % W, y + r.randrange(max(1, period_y - 3))
            hh = r.choice((2, 3))
            if yy + hh >= H:
                continue
            xs = [(xx + i) % W for i in range(2)]
            if all(mask[yy + j, xi] for j in range(-1, hh + 1) for xi in xs):
                c = r.choice(cols)
                for j in range(hh):
                    for xi in xs:
                        cv.a[yy + j, xi] = c
                cv.a[yy, xs[1]] = cols[0] if len(cols) > 1 else c   # a darker corner pixel


def stars(cv, n, y0, y1, c, seed):
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.randrange(W), r.randrange(y0, y1)
        if cv.a[y, x] == 0:
            cv.a[y, x] = c


def clouds(cv, y0, y1, ramp, seed, density=0.55, stretch=4.0, lit_from_below=False):
    """Soft banks of cloud between y0 and y1 (flat bottoms, lumpy tops), shaded by height in the bank."""
    n = fbm2(seed, cells=(96, 48, 24, 12, 6), stretch=stretch)
    band = np.clip(1 - np.abs((YY - (y0 + y1) / 2) / ((y1 - y0) / 2)), 0, 1)
    v = n * 0.9 + band * 0.6 - (1 - density)
    m = (v > 0.55) & (YY >= y0) & (YY < y1)
    inner = np.clip((v - 0.55) * 4, 0, 1)
    rel = (YY - y0) / max(1, (y1 - y0))
    t = inner * 0.6 + (rel if lit_from_below else (1 - rel)) * 0.4
    cv.shade(m, t, ramp)


# --- the regions ----------------------------------------------------------------------------------------------------------
# Each returns (canvas, palette of 16 '#rgb' with [0] unused, bands: [first line, scroll rate in 1/16ths of the camera]).

def village():
    """The burning town: smoke lit red from below, black hills, the town's rooftops ablaze, charred fences close by."""
    pal = ["#000",
           "#100", "#311", "#522", "#743",          # 1-4 smoke, dark to lit
           "#201", "#402",                          # 5-6 far hills
           "#100", "#321", "#753",                  # 7-9 town: walls, roofs, fire-lit roof edges
           "#a10", "#e40", "#f80", "#fd4",          # 10-13 fire
           "#000", "#410"]                          # 14 black, 15 near haze
    cv = Canvas()
    clouds(cv, 22, 100, [1, 2, 3], 11, density=0.62, stretch=3.5, lit_from_below=True)
    mountains(cv, 12, 132, 40, [5, 6, 2], 144, sharp=0.5, cells=(192, 96, 48, 24, 12), detail=0.1)
    cv.fill((YY >= 138) & (YY < 144), 5)
    # the town, rows 9-11: gabled houses and the odd tower, on the hills' colour
    cv.fill((YY >= 144) & (YY < 192), 5)
    r = random.Random(13)
    roofs, x = [], 0
    while x < W - 20:
        w = r.choice((20, 24, 30, 36))
        tall = r.random() < 0.15
        eave = 186 - r.choice((10, 14, 18)) - (16 if tall else 0)
        peak = eave - (w * 0.5 if not tall else w * 0.9)
        roofs.append((x, w, eave, peak))
        x += w + r.choice((1, 3, 6))
    line = np.full(W, 192.0)
    wall = np.zeros((H, W), bool)
    for (x0, w, eave, peak) in roofs:
        for i in range(-1, w + 1):
            xi = (x0 + i) % W
            pk = peak + abs(i - w / 2) * (eave + 2 - peak) / (w / 2)
            line[xi] = min(line[xi], pk)
            if 0 <= i < w:
                wall[:, xi] |= YY[:, xi] >= eave + 2
    m = below(line) & (YY >= 144)
    cv.fill(m, 8)
    cv.fill(m & wall, 7)
    cv.fill(m & ~wall & ((XX + YY) % 4 == 0), 7)                                     # roof shingles
    cv.fill(m & (YY - line[None, :] < 2), 9)                                          # lit ridges
    cv.fill(m & wall & (XX % 9 == 0), 14)                                             # timber posts
    window_lights(cv, m & wall, 8, 7, [10, 11, 12], 14, rate=0.55)
    for k, (x0, w, eave, peak) in enumerate(roofs):
        if k % 3 != 1:
            cx = x0 + w // 2 + r.randint(-3, 3)
            glow(cv, cx, peak - 10, 34, 44, [2, 3, 4], 0.9, under=[1, 2, 3])
            cv.flames.append((cx, int(peak) + 10, r.choice((22, 28, 34)), r.choice((7, 9, 11)), 100 + k))
    cv.fill((YY >= 186) & (YY < 192), 7)
    # near, rows 12-15: smoky haze with a charred fence and burnt trees in silhouette
    cv.fill(YY >= 192, 7)
    cv.fill((YY >= 192) & (YY < 200) & (DITHER < (YY - 192) / 8), 15)
    cv.fill(YY >= 200, 15)
    near = np.full(W, 228.0) - 6 * fbm1(np.arange(W), 15, (48, 24, 12))
    cv.fill(below(near) & (YY >= 192), 14)
    for x in range(0, W, 10):
        h = 12 + (x * 7) % 7
        cv.fill((np.abs(wrapx(x)) <= 1) & (YY >= near[x] - h) & (YY < near[x] + 1), 14)
        cv.fill((wrapx(x) == 0) & (YY == int(near[x] - h)), 11)                        # ember tips
    for dy in (9, 4):
        cv.fill((YY == (near[None, :] - dy).astype(int)) & (fbm2(16, (24, 12)) > 0.35), 14)
    for i, cx in enumerate((50, 170, 300)):
        b0 = int(near[cx])
        def branch(x, y, ang, ln, wd, depth):
            ex, ey = x + math.cos(ang) * ln, y - math.sin(ang) * ln
            for t in np.linspace(0, 1, int(ln * 2)):
                px, py = x + (ex - x) * t, y + (ey - y) * t
                for j in range(-int(wd), int(wd) + 1):
                    if 192 <= int(py) < H:
                        cv.a[int(py), int(px + j) % W] = 14
            if depth > 0:
                branch(ex, ey, ang + r.uniform(0.3, 0.7), ln * 0.68, max(0, wd - 1), depth - 1)
                branch(ex, ey, ang - r.uniform(0.3, 0.7), ln * 0.68, max(0, wd - 1), depth - 1)
        branch(cx, b0, math.pi / 2 + r.uniform(-0.2, 0.2), 16, 2, 3)
    cv.flame_ramp = [3, 10, 11, 12, 13]                 # lit smoke, then the fire's colours, coolest first
    stars(cv, 80, 20, 200, 12, 18)                                                    # sparks in the air
    stars(cv, 40, 20, 200, 13, 19)
    bands = [[16, 1], [92, 2], [188, 8]]
    return cv, pal, bands


def forest():
    """Blue mountains with snow, two hazy ranks of firs, the dark forest edge close by."""
    pal = ["#000",
           "#bcd", "#eef",                          # 1-2 cloud
           "#57a", "#79b", "#9bd", "#eff",          # 3-6 far range: shadow, mid, lit, snow
           "#467", "#589",                          # 7-8 nearer range
           "#365", "#487", "#5a8",                  # 9-11 far firs (hazy)
           "#132", "#254", "#386",                  # 12-14 near firs
           "#9c6"]                                  # 15 sunlit tips
    cv = Canvas()
    clouds(cv, 20, 80, [1, 2], 21, density=0.5, stretch=5)
    mountains(cv, 22, 136, 78, [3, 4, 5], 160, snow_ramp=[5, 6], snow_depth=14, sharp=0.7, cells=(192, 96, 48, 24, 12, 6))
    mountains(cv, 28, 156, 34, [7, 8, 4], 160, sharp=0.3, cells=(96, 48, 24, 12))
    cv.fill((YY >= 154) & (YY < 160), 7)
    # far firs, rows 10-11, on colour 7
    r = random.Random(25)
    cv.fill((YY >= 160) & (YY < 192), 7)
    cv.fill((YY >= 160) & (YY < 168) & (DITHER < (YY - 160) / 8), 9)
    cv.fill((YY >= 168) & (YY < 192), 9)
    for i in range(60):
        x = r.randrange(W)
        pine(cv, x, 178 + r.randrange(10), r.randrange(14, 24), r.randrange(4, 7), [9, 10], [9, 10, 11], 200 + i)
    cv.fill((YY >= 186) & (YY < 192), 9)
    # near forest edge, rows 12-15, on colour 9
    cv.fill(YY >= 192, 9)
    cv.fill((YY >= 200), 12)
    cv.fill((YY >= 192) & (YY < 200) & (DITHER < (YY - 192) / 8), 12)
    xs = sorted(r.randrange(W) for _ in range(26))
    for i, x in enumerate(xs):
        pine(cv, x, 244 + r.randrange(10), r.randrange(40, 56), r.randrange(10, 14), [12, 13], [12, 13, 14, 15], 300 + i)
    fl = (fbm2(27, (6, 3)) > 0.7) & (YY > 236) & (cv.a == 12) & (XX % 2 == 0)
    cv.fill(fl, 11)
    bands = [[16, 1], [41, 2], [155, 4], [188, 8]]
    return cv, pal, bands


def cave():
    """A cavern: a stalactite ceiling, far pillars in the gloom lit by glowing crystals, rubble close by."""
    pal = ["#000",
           "#101", "#212", "#323", "#434",          # 1-4 rock
           "#011", "#122",                          # 5-6 far gloom
           "#033", "#065", "#2a8", "#8fd",          # 7-10 crystal glow
           "#102", "#203",                          # 11-12 near rock
           "#312", "#000", "#fff"]
    cv = Canvas()
    # ceiling: rock from line 16 down to a jagged edge with stalactites
    edge = ridge(31, 64, 30, cells=(48, 24, 12, 6))
    x = np.arange(W)
    spikes = np.zeros(W)
    r = random.Random(32)
    for i in range(26):
        cx, ln, w = r.randrange(W), r.randrange(12, 40), r.randrange(3, 8)
        d = np.abs(((x - cx + W // 2) % W) - W // 2)
        spikes = np.maximum(spikes, ln * np.clip(1 - d / w, 0, 1) ** 1.5)
    edge2 = edge + spikes
    rock = (YY < edge2[None, :]) & (YY >= 16)
    tex = fbm2(33, (24, 12, 6, 3))
    cv.shade(rock, 0.15 + 0.6 * tex * np.clip(1 - (edge2[None, :] - YY) / 50, 0.2, 1), [1, 2, 3, 4])
    # far pillars and floor in the gloom, rows 6-11, bottom flat
    cv.fill((YY >= 96) & (YY < 192) & (cv.a == 0), 0)
    for i in range(8):
        cx, w = (i * 48 + r.randrange(-10, 10)) % W, r.randrange(11, 18)
        dx = wrapx(cx)
        # a column: narrowest in its middle (where stalactite meets stalagmite), ribbed, lit from the left
        waist = 0.45 + 0.55 * np.abs((YY - 120) / 70.0) ** 1.4
        wob = 2.0 * np.sin(YY * 0.21 + i * 2) + 1.2 * np.sin(YY * 0.57 + i)
        half = w * np.clip(waist, 0.5, 1.3) + wob * 0.5
        m = (np.abs(dx) <= half) & (YY >= 20) & (YY < 192) & np.isin(cv.a, [0])
        rib = 0.18 * np.sin(dx * 1.3 + i)
        cv.shade(m, 0.55 - 0.45 * dx / (half + 1) + rib + 0.2 * (tex - 0.5), [5, 6, 2, 3])
    floor = ridge(34, 176, 20, cells=(96, 48, 24))
    m = below(floor) & (YY < 192)
    cv.shade(m, 0.3 + 0.3 * tex, [5, 6])
    cv.fill((YY >= 184) & (YY < 192), 5)
    # crystals: clusters on the far floor and pillars, with glow
    for i in range(7):
        cx = r.randrange(W)
        cy = int(floor[cx]) + 2
        glow(cv, cx, cy - 6, 36, 26, [6, 7, 8], 0.8, under=[5, 6, 2, 1])
        for k in range(4):
            ox, h, lean = r.randint(-6, 6), r.randint(6, 16), r.uniform(-0.4, 0.4)
            y = cy - YY
            m = (y >= 0) & (y <= h) & (np.abs(wrapx(cx + ox) - lean * y) <= np.clip((h - y) / 3, 0, 2.5))
            cv.shade(m, 0.4 + 0.6 * (1 - y / max(1, h)) - 0.2 * (wrapx(cx + ox) > 0), [8, 9, 10])
    # near rubble and rock, rows 12-15
    cv.fill(YY >= 192, 5)
    near = ridge(35, 224, 26, cells=(48, 24, 12, 6))
    m = below(near) & (YY >= 192)
    cv.shade(m, 0.3 + 0.5 * slope_light(near)[None, :] * 0.5 + 0.4 * (tex - 0.5), [11, 12, 13])
    stars(cv, 40, 70, 180, 9, 36)                                                     # floating motes
    bands = [[16, 2], [190, 7]]
    return cv, pal, bands


def mountain():
    """Cliff tops above the clouds: high cirrus, snowy peaks, nearer crags, a sea of cloud below."""
    pal = ["#000",
           "#cdf", "#eef",                          # 1-2 cloud
           "#79b", "#9bd", "#bce", "#eff",          # 3-6 far peaks: shadow, rock, lit, snow
           "#568", "#78a", "#9ac",                  # 7-9 mid crags
           "#346",                                  # 10 crag shadow
           "#9bd", "#bde", "#def", "#fff",          # 11-14 cloud sea
           "#acd"]                                  # 15 haze
    cv = Canvas()
    clouds(cv, 20, 64, [1, 2], 41, density=0.4, stretch=8)
    mountains(cv, 42, 144, 84, [3, 4, 5], 160, snow_ramp=[5, 6], snow_depth=18, sharp=0.6, cells=(192, 96, 48, 24, 12, 6))
    cv.fill((YY >= 140) & (YY < 160) & (cv.a != 0) & (DITHER < (YY - 140) / 20), 15)
    cv.fill((YY >= 154) & (YY < 160), 15)
    # mid crags rising out of the cloud sea, rows 10-12, on haze
    cv.fill((YY >= 160) & (YY < 208), 15)
    mountains(cv, 45, 206, 46, [10, 7, 8, 9], 208, sharp=0.5, cells=(96, 48, 24, 12, 6), detail=0.25)
    mist = fbm2(47, (48, 24, 12), stretch=4)
    cv.shade((YY >= 180) & (YY < 208) & (cv.a != 15) & (mist + (YY - 180) / 30 > 1.05), 0.4, [11, 12])
    cv.fill((YY >= 202) & (YY < 208), 11)
    # cloud sea, rows 13-15
    cv.fill(YY >= 208, 11)
    puff = fbm2(48, (48, 24, 12, 6), stretch=3)
    ctop = 214 + 12 * fbm1(np.arange(W), 49, (48, 24, 12))
    m = below(ctop) & (YY >= 208)
    cv.shade(m, 0.35 + 0.75 * puff - (YY - ctop[None, :]) / 70, [11, 12, 13, 14])
    bands = [[16, 1], [46, 2], [156, 5], [204, 10]]
    return cv, pal, bands


def city():
    """The dark city outskirts at dusk: a far skyline of spires with lit windows, nearer rooftops, a wall with lamps."""
    pal = ["#000",
           "#ffe",                                  # 1 moon
           "#324", "#435",                          # 2-3 far skyline
           "#213", "#324",                          # 4-5 mid roofs
           "#102", "#203",                          # 6-7 near wall
           "#a83", "#fd6", "#ff9",                  # 8-10 windows, lamps
           "#546", "#657",                          # 11-12 dusk cloud
           "#101", "#ec8", "#b9a"]                  # 13 black, 14 lamp glow, 15 moon shade
    cv = Canvas()
    clouds(cv, 30, 90, [11, 12], 51, density=0.4, stretch=7, lit_from_below=True)
    moon = (wrapx(300) ** 2 + (YY - 50) ** 2) <= 81
    cv.fill(moon, 1)
    cv.fill(moon & ((wrapx(297) ** 2 + (YY - 48) ** 2) > 49), 15)
    # far skyline: towers and spires, rows 5-9
    r = random.Random(52)
    sky = np.full(W, 152.0)
    x = 0
    while x < W:
        w = r.choice((8, 10, 14, 18, 24))
        h = r.choice((20, 28, 36, 44, 60))
        xs = (np.arange(w) + x) % W
        sky[xs] = np.minimum(sky[xs], 152 - h)
        if r.random() < 0.35:                         # spire
            for i in range(w):
                sky[(x + i) % W] = min(sky[(x + i) % W], 152 - h - (w / 2 - abs(i - w / 2)) * 2.2)
        x += w + r.choice((0, 0, 2, 4))
    m = below(sky) & (YY < 160)
    cv.shade(m, 0.35 + 0.25 * (XX % 6 == 0) + 0.3 * (YY - sky[None, :] < 2), [2, 3])
    window_lights(cv, m, 5, 6, [8, 9], 53, rate=0.25)
    cv.fill((YY >= 152) & (YY < 160), 2)
    # mid roofs and chimneys, rows 10-11
    cv.fill((YY >= 160) & (YY < 192), 2)
    roof = np.full(W, 192.0)
    x = 0
    while x < W:
        w = r.choice((20, 26, 32))
        eave = 192 - r.choice((14, 18, 22))
        for i in range(w):
            roof[(x + i) % W] = min(roof[(x + i) % W], eave - (w / 2 - abs(i - w / 2)) * 0.8)
        if r.random() < 0.6:
            cx = (x + r.randrange(4, w - 4)) % W
            for i in range(3):
                roof[(cx + i) % W] = min(roof[(cx + i) % W], eave - w * 0.4 - 6)
        x += w + r.choice((0, 3))
    m = below(roof) & (YY >= 160)
    cv.shade(m, 0.3 + 0.4 * ((YY - roof[None, :]) < 2) + 0.2 * ((XX + YY) % 5 == 0), [4, 5])
    window_lights(cv, m, 8, 7, [8, 9], 54, rate=0.2)
    cv.fill((YY >= 188) & (YY < 192), 4)
    # near: a wall with lamp posts, rows 12-15
    cv.fill(YY >= 192, 4)
    wall = (YY >= 214)
    cv.fill(wall, 6)
    cv.fill(wall & ((YY - 214) % 6 == 5), 13)
    cv.fill(wall & ((XX + ((YY - 214) // 6) * 8) % 16 == 0), 13)
    cv.fill((YY >= 210) & (YY < 214) & ((XX // 4) % 2 == 0), 7)                     # crenels
    for x in range(20, W, 64):
        glow(cv, x, 196, 24, 20, [4, 5, 14], 0.8, under=[4, 5, 6, 7])
        post = (np.abs(wrapx(x)) <= 0) & (YY >= 196) & (YY < 214)
        cv.fill(post, 13)
        lamp = (np.abs(wrapx(x)) <= 1) & (YY >= 193) & (YY < 197)
        cv.fill(lamp, 9)
        cv.fill((np.abs(wrapx(x)) <= 0) & (YY == 194), 10)
    bands = [[16, 1], [70, 2], [154, 4]]
    return cv, pal, bands


def ice():
    """The frozen tower's land: an aurora night, icy peaks with the far tower, snow-laden firs, drifts close by."""
    pal = ["#000",
           "#2a8", "#4d9", "#9fd",                  # 1-3 aurora
           "#246", "#468", "#8ac", "#cef",          # 4-7 far ice peaks
           "#135", "#357", "#69b",                  # 8-9 mid firs, 10 their snow
           "#bdf", "#def", "#fff",                  # 11-13 drifts
           "#ade", "#fff"]                          # 14 tower ice light, 15 stars
    cv = Canvas()
    # aurora curtains, rows 1-4
    x = np.arange(W)
    wave = 34 + 14 * np.sin(x * 2 * math.pi / 192) + 10 * fbm1(x, 61, (48, 24))
    curtain = 0.6 * fbm1(x, 62, (96, 48, 24)) + 0.4 * fbm1(x, 68, (6, 3))
    d = (YY - wave[None, :]) / 44                           # 0 at the curtain's top edge, 1 at its foot
    prof = np.where(d < 0, 0, np.where(d < 0.15, d / 0.15, np.clip(1 - (d - 0.15) / 0.85, 0, 1) ** 1.5))
    t = prof * np.clip(curtain[None, :] * 1.6 - 0.35, 0, 1)
    cv.shade((t > 0.1) & (YY < 120), t * 1.2, [4, 1, 2, 3])
    stars(cv, 90, 18, 140, 15, 63)
    # far peaks with the tower, rows 5-9
    top = ridge(64, 152, 70, sharp=0.6, cells=(192, 96, 48, 24, 12, 6))
    # the frozen tower: a tall thin spire on one peak
    tx = int(np.argmin(top))
    for i in range(-7, 8):
        xx = (tx + i) % W
        top[xx] = min(top[xx], top[tx] - 50 + abs(i) * (1.5 if abs(i) < 4 else 6))
    m = below(top) & (YY < 160)
    lit = slope_light(top, 2.0, 4)[None, :]
    gully = fbm2(69, (24, 12, 6, 3), stretch=0.35)
    cv.shade(m, 0.45 + 0.4 * lit + 0.3 * (gully - 0.5), [4, 5, 6])
    cv.shade(m & (YY < top[None, :] + 10 + 10 * gully) & (gully > 0.35), 0.6 + 0.4 * lit, [6, 7])
    towerm = m & (np.abs(wrapx(tx)) <= 7) & (YY < top[tx] + 70)
    cv.shade(towerm, 0.5 - wrapx(tx) / 16, [5, 6, 14])
    cv.fill(towerm & (np.abs(wrapx(tx)) <= 0) & ((YY - int(top[tx])) % 9 == 4), 3)  # glowing slits
    glow(cv, tx, top[tx] - 46, 30, 24, [1, 2], 0.7, under=[0])
    cv.fill((YY >= 152) & (YY < 160), 4)
    # mid snowy firs, rows 10-12
    cv.fill((YY >= 160) & (YY < 208), 4)
    r = random.Random(66)
    for i in range(28):
        pine(cv, r.randrange(W), 198 + r.randrange(8), r.randrange(22, 34), r.randrange(8, 11), [8, 9], [8, 9, 10], 600 + i,
             snow=11)
    cv.fill((YY >= 200) & (YY < 208), 9)
    # drifts, rows 13-15
    cv.fill(YY >= 208, 9)
    dr = 220 + 10 * fbm1(np.arange(W), 67, (96, 48, 24))
    m = below(dr) & (YY >= 208)
    cv.shade(m, 0.85 - (YY - dr[None, :]) / 30 + 0.3 * slope_light(dr)[None, :], [9, 10, 11, 12, 13])
    bands = [[16, 1], [154, 4], [202, 8]]
    return cv, pal, bands


def keep():
    """The dark keep: a red moon behind storm cloud, the keep's towers far off, ruined arches, dead trees close by."""
    pal = ["#000",
           "#d44", "#f86",                          # 1-2 red moon
           "#213", "#324", "#536",                  # 3-5 storm cloud
           "#204", "#316",                          # 6-7 far keep
           "#e22", "#f64",                          # 8-9 keep windows, fire
           "#102", "#213", "#324",                  # 10-12 ruins
           "#000", "#324", "#fff"]                  # 13 black, 14 lightning (cloud colour until it flashes), 15 white
    cv = Canvas()
    moon = (wrapx(110) ** 2 + (YY - 56) ** 2) <= 22 ** 2
    cv.shade(moon, 0.3 + 0.7 * np.clip(1 - np.sqrt(wrapx(104) ** 2 + (YY - 50) ** 2) / 26, 0, 1), [1, 2])
    clouds(cv, 24, 104, [3, 4, 5], 71, density=0.55, stretch=4)
    # lightning fork
    r = random.Random(72)
    x, y = 260, 30
    while y < 120:
        nx, ny = x + r.randint(-4, 4), y + r.randint(2, 5)
        for t in np.linspace(0, 1, 8):
            cv.a[int(y + (ny - y) * t), int(x + (nx - x) * t) % W] = 14
        x, y = nx, ny
    # the keep, rows 5-9: curtain wall with battlements, towers with pointed roofs, lit windows
    sky = np.full(W, 160.0)
    wall_top = 128
    for x in range(W):
        sky[x] = wall_top - (3 if (x // 4) % 2 == 0 else 0)
    towers = ((30, 16, 100, 1), (64, 10, 80, 1), (120, 24, 112, 1), (150, 12, 70, 0), (196, 14, 92, 1), (250, 20, 66, 0),
              (300, 12, 88, 1), (344, 18, 74, 1))
    roofs = np.zeros((H, W), bool)
    for (cx, w, top_y, spire) in towers:
        for i in range(-w // 2, w // 2 + 1):
            xx = (cx + i) % W
            sky[xx] = min(sky[xx], top_y)
            if spire:
                rt = top_y - (w / 2 + 2 - abs(i)) * 2.2
                roofs[int(rt):top_y, xx] = True
                sky[xx] = min(sky[xx], rt)
            elif (i // 2) % 2 == 0:
                sky[xx] = min(sky[xx], top_y - 3)
    m = below(sky) & (YY < 160)
    cv.shade(m, 0.25 + 0.35 * ((XX + 3 * (YY // 6)) % 8 == 0) + 0.25 * (YY - sky[None, :] < 2), [6, 7])
    cv.shade(m & roofs, 0.35 + 0.4 * (np.roll(roofs, 1, axis=1) & ~np.roll(roofs, -1, axis=1)), [6, 7, 5])
    window_lights(cv, m & ~roofs & (YY > 70), 6, 8, [8, 9], 74, rate=0.3)
    for (cx, w, top_y, spire) in towers[::3]:
        glow(cv, cx, top_y - 30, 26, 30, [3, 4], 0.6, under=[3, 4, 5])
    cv.fill((YY >= 152) & (YY < 160), 6)
    # ruined arches, rows 10-11
    cv.fill((YY >= 160) & (YY < 192), 6)
    for cx in range(0, W, 48):
        if cx in (144, 288):
            continue
        dx = wrapx(cx + 24)
        arch = (YY >= 160) & (np.abs(dx) <= 22) & ~((dx ** 2 / 15 ** 2 + (YY - 182) ** 2 / 14 ** 2) < 1) & ~((np.abs(dx) < 15) & (YY > 182))
        top_y = 164 + (np.abs(dx) < 4) * 0 + ((cx * 7) % 13)
        cv.shade(arch & (YY >= top_y), 0.3 + 0.4 * (dx < -16), [10, 11, 12])
    cv.fill((YY >= 188) & (YY < 192), 10)
    # near: dead trees and graves, rows 12-15
    cv.fill(YY >= 192, 10)
    gr = ridge(75, 228, 12, cells=(96, 48, 24))
    cv.fill(below(gr) & (YY >= 192), 13)
    for i, cx in enumerate(range(30, W, 96)):
        base = int(gr[cx])
        def branch(x, y, ang, ln, wd, depth):
            ex, ey = x + math.cos(ang) * ln, y - math.sin(ang) * ln
            for t in np.linspace(0, 1, int(ln * 2)):
                px, py = x + (ex - x) * t, y + (ey - y) * t
                for j in range(-int(wd), int(wd) + 1):
                    if 0 <= int(py) < H:
                        cv.a[int(py), int(px + j) % W] = 13
            if depth > 0 and ey > 194:
                branch(ex, ey, ang + r.uniform(0.3, 0.7), ln * 0.7, max(0, wd - 1), depth - 1)
                branch(ex, ey, ang - r.uniform(0.3, 0.7), ln * 0.7, max(0, wd - 1), depth - 1)
        branch(cx, base, math.pi / 2 + r.uniform(-0.2, 0.2), 14, 2, 3)
        for g in range(3):
            gx = (cx + 30 + g * 14) % W
            stone = (np.abs(wrapx(gx)) <= 2) & (YY >= base - 7) & (YY < base + 1)
            cv.fill(stone, 12)
            cv.fill(stone & (wrapx(gx) == 2), 11)
            cv.fill((np.abs(wrapx(gx)) <= 0) & (YY == base - 5), 11)
    bands = [[16, 1], [154, 3], [228, 8]]
    return cv, pal, bands


# 24-bit sky gradients behind each backdrop (the copper sets colour 0 every 2 lines): [line, colour] stops
SKIES = {
    "village": [[16, "#14040a"], [60, "#3c0c12"], [110, "#80240e"], [150, "#c85418"], [190, "#f09a38"], [255, "#ffd070"]],
    "forest": [[16, "#0a1a38"], [70, "#285886"], [130, "#68a0c8"], [180, "#b4d6e6"], [255, "#e6f0e4"]],
    "cave": [[16, "#000000"], [120, "#06121a"], [255, "#122430"]],
    "mountain": [[16, "#1a4494"], [100, "#4888d0"], [170, "#9ac6ee"], [255, "#eaf4ff"]],
    "city": [[16, "#0a0616"], [80, "#281a40"], [140, "#56284e"], [190, "#88404e"], [255, "#c27050"]],
    "ice": [[16, "#020814"], [90, "#0a2040"], [170, "#184870"], [255, "#3a7aa0"]],
    "keep": [[16, "#050008"], [90, "#1a0520"], [160, "#380a30"], [220, "#5e0a28"], [255, "#801830"]],
}

# Living backdrops: colour effects the Amiga runs on the copper each frame (update_fx in main.c, mirrored in main.gd).
FX = {
    "village": [dict(kind="flicker", index=10, to="#e83010", phase=5), dict(kind="flicker", index=11, to="#ffa040"),
                dict(kind="flicker", index=12, to="#ffe080", phase=9), dict(kind="flicker", index=13, to="#ffffff", phase=17),
                dict(kind="pulse", index=4, to="#a85030", period=90), dict(kind="pulse", index=3, to="#783018", period=70, phase=5)],
    "cave": [dict(kind="pulse", index=8, to="#30e0a0", period=100), dict(kind="pulse", index=9, to="#a0fff0", period=100, phase=6),
             dict(kind="pulse", index=10, to="#ffffff", period=70), dict(kind="pulse", index=7, to="#108060", period=100, phase=3)],
    "mountain": [dict(kind="pulse", index=13, to="#ffffff", period=160), dict(kind="pulse", index=2, to="#ffffff", period=200, phase=9)],
    "forest": [dict(kind="pulse", index=15, to="#d0f080", period=120)],
    "city": [dict(kind="flicker", index=9, to="#fff0a0", phase=3), dict(kind="flicker", index=8, to="#503010", phase=11),
             dict(kind="pulse", index=14, to="#fff0c0", period=60), dict(kind="pulse", index=10, to="#ffffff", period=50, phase=4)],
    "ice": [dict(kind="pulse", index=1, to="#40e0b0", period=120), dict(kind="pulse", index=2, to="#a0ffd0", period=120, phase=8),
            dict(kind="pulse", index=3, to="#ffffff", period=90, phase=3), dict(kind="pulse", index=14, to="#ffffff", period=80)],
    "keep": [dict(kind="flicker", index=8, to="#ff8040"), dict(kind="flicker", index=9, to="#ffd080", phase=7),
             dict(kind="flash", index=14, to="#ffffff", period=230, len=10),
             dict(kind="flash", index=5, to="#c0a0f0", period=230, len=10),
             dict(kind="flash", index=4, to="#806090", period=230, len=10),
             dict(kind="flash", index=3, to="#503060", period=230, len=10)],
}
FLASH_SKY = {"keep": "#d0b0ff"}


# Ambient particles on the spare hardware sprite 4, in front of the level (update_weather in main.c, mirrored in
# weather.gd). A region's particles are `strips` strips (even) spaced evenly over lines 16-255, each a 64 px wide
# pattern of h lines in 3 colours; even strips use pattern 0, odd ones pattern 1. vy, vx: 1/16 px per tick; sway:
# amplitude in px of a slow sine wobble; rate: parallax in 1/16ths of the camera.
def _particles(seed, h, n, shape, margin):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, 64), np.uint8)
    xs = rng.permutation(np.arange(2, 60, 3))[:n]
    ys = rng.permutation(np.arange(0, max(1, h - margin), 2))
    for i, x in enumerate(xs):
        shape(a, int(x), int(ys[i % len(ys)]), rng)
    return ["".join(str(v) for v in row) for row in a]


def _put(a, x, y, v):
    if 0 <= y < a.shape[0] and 0 <= x < 64:
        a[y, x] = max(a[y, x], v)


def ember(a, x, y, rng):
    _put(a, x, y, 3)
    if rng.random() < 0.6:
        _put(a, x, y + 1, 2)
        _put(a, x + (1 if rng.random() < 0.5 else -1), y + 2, 1)


def spark(a, x, y, rng):
    _put(a, x, y, int(rng.integers(1, 4)))


def leaf(a, x, y, rng):
    v = int(rng.integers(1, 4))
    for dx, dy in ((0, 0), (1, 0), (1, 1), (2, 1)) if rng.random() < 0.5 else ((1, 0), (2, 0), (0, 1), (1, 1)):
        _put(a, x + dx, y + dy, v)
    _put(a, x + 1, y + (0 if v == 3 else 1), 3 if v < 3 else 2)


def mote(a, x, y, rng):
    y += 1
    _put(a, x, y, 3)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        _put(a, x + dx, y + dy, 1)


def flake(a, x, y, rng):
    if rng.random() < 0.5:
        _put(a, x, y, 3)
        _put(a, x + 1, y, 2)
        _put(a, x, y + 1, 2)
        _put(a, x + 1, y + 1, 1)
    else:
        _put(a, x, y + 1, 3)
        for dx, dy in ((1, 1), (-1, 1), (0, 0), (0, 2)):
            _put(a, x + dx, y + dy, 2)


def streak(slant, length):
    def draw(a, x, y, rng):
        n = length - int(rng.integers(0, 3))
        for i in range(n):
            _put(a, x + (i * slant) // n, y + i, 1 if i < n // 3 else (2 if i < n - 2 else 3))
    return draw


WEATHER = {
    "village": dict(cols=["#a02008", "#f07018", "#ffe070"], vy=-10, vx=5, sway=10, rate=16, n=8, shape=ember, m=3),
    "forest": dict(cols=["#3a5a18", "#8aa828", "#e8d040"], vy=8, vx=-4, sway=14, rate=16, n=5, shape=leaf, m=2),
    "cave": dict(cols=["#10604a", "#30c090", "#c0fff0"], vy=-3, vx=1, sway=8, rate=16, n=6, shape=mote, m=3),
    "mountain": dict(cols=["#9ab8d8", "#d0e4f4", "#ffffff"], vy=12, vx=-28, sway=6, rate=16, n=8, shape=flake, m=3),
    "city": dict(cols=["#3a3c58", "#6a7090", "#b0b8d0"], vy=72, vx=-14, sway=0, rate=16, n=12, shape=streak(-2, 8), m=8),
    "ice": dict(cols=["#88a8c8", "#c8e0f0", "#ffffff"], vy=10, vx=-3, sway=14, rate=16, n=9, shape=flake, m=3),
    "keep": dict(cols=["#3a2848", "#6a5078", "#b8a0d0"], vy=88, vx=-20, sway=0, rate=16, n=12, shape=streak(-2, 10), m=10),
}
WEATHER_STRIPS, WEATHER_H = 8, 28


def weather(name, seed):
    w = WEATHER.get(name)
    if not w:
        return None
    pats = [_particles(seed * 7 + k, WEATHER_H, w["n"], w["shape"], w["m"]) for k in range(2)]
    return {k: w[k] for k in ("cols", "vy", "vx", "sway", "rate")} | {"strips": WEATHER_STRIPS, "h": WEATHER_H,
                                                                       "rows": pats}


REGIONS = {"village": village, "forest": forest, "cave": cave, "mountain": mountain, "city": city, "ice": ice,
           "keep": keep}


def rgb(c):
    c = c.lstrip("#")
    if len(c) == 6:
        return [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    return [int(c[0], 16) * 17, int(c[1], 16) * 17, int(c[2], 16) * 17]


BAND_LOAD_LINES = 4      # the copper loads a band's own colours over the 4 lines before it (build_copper_body in main.c)


# Animated flames (animate_flames in main.c, flames in backdrop.gd): each flame is a word-aligned rectangle of the
# backdrop, FLAME_FRAMES pictures of it with the flame (tools/art/fire/flames.py) over what's behind it, blitted into the
# backdrop's bitmap in turn, one every FLAME_TICKS ticks. Stored in <region>_flames.png, rectangle after rectangle, each
# one's frames one under the other.
FLAME_FRAMES, FLAME_TICKS, FLAMES_MAX = 6, 3, 5


def animate_flames(cv):
    """Paints frame 0 of each flame into the canvas; returns (rects [x0, y0, words, h, phase], frames image)."""
    if not cv.flames:
        return [], None
    base = cv.a.copy()
    rects, pics, taken = [], [], np.zeros((H, W), bool)
    order = sorted(range(len(cv.flames)), key=lambda i: cv.flames[i][0])
    pick = {order[round(k * (len(order) - 1) / max(1, FLAMES_MAX - 1))] for k in range(min(FLAMES_MAX, len(order)))}
    for i, (cx, by, h, hw, seed) in enumerate(cv.flames):
        if i not in pick:                 # the rest stand still (frame 0), flickering with the palette
            fw, fh = hw * 2 + 6, h + 4
            idx = flames.to_indices(flames.flame_frames(fw, fh, 1, seed)[0], cv.flame_ramp)
            for yy in range(fh):
                for xx in range(fw):
                    if idx[yy, xx] and 16 <= by - fh + yy < H:
                        cv.a[by - fh + yy, (int(cx) - fw // 2 + xx) % W] = idx[yy, xx]
            continue
        # two words across: the flame moves to the middle of its 32 px (Chip RAM: FLAMES_MAX of them)
        fw, fh = min(hw * 2 + 6, 30), h + 4
        x0 = int(round((cx - 16) / 16)) * 16
        x1 = x0 + 32
        cx = x0 + 16
        y0 = by - fh
        if len(rects) >= FLAMES_MAX or x0 < 0 or x1 > W or y0 < 16 or taken[y0:by, x0:x1].any():
            continue                      # too many, across the wrap, or over another flame: left out
        taken[y0:by, x0:x1] = True
        heat = flames.flame_frames(fw, fh, FLAME_FRAMES, seed, rise=max(2, fh // 6))
        frames = []
        for f in range(FLAME_FRAMES):
            pic = base[y0:by, x0:x1].copy()
            idx = flames.to_indices(heat[f], cv.flame_ramp)
            ox = int(cx) - fw // 2 - x0
            sub = pic[:, ox:ox + fw]
            sub[idx > 0] = idx[idx > 0]
            frames.append(pic)
        cv.a[y0:by, x0:x1] = frames[0]
        rects.append([x0, y0, (x1 - x0) // 16, fh, len(rects) * 5 % FLAME_FRAMES])
        pics.append(np.concatenate(frames, 0))
    wmax = max(r[2] for r in rects) * 16
    strip = np.concatenate([np.pad(p, ((0, 0), (0, wmax - p.shape[1]))) for p in pics], 0)
    return rects, strip


def check_bands(name, a, bands, pal):
    """Each band's first line must be cut cleanly from the line above it: either line all see-through, or both lines
    one flat colour each. Anything else straddles the cut and would tear when the bands scroll apart. A band with
    colours of its own ([line, rate, palette]) may not have the band above show the colours it changes in its last
    BAND_LOAD_LINES lines, while the copper is loading them."""
    assert bands[0][0] == 16 and len(bands) <= 16, name
    cur = pal
    for k, ((y, rate, *own), (y0, *_)) in enumerate(zip(bands[1:], bands), 1):
        assert y0 < y < H, (name, y)
        above, here = set(a[y - 1].tolist()), set(a[y].tolist())
        if not (above == {0} or here == {0} or (len(above) == 1 and len(here) == 1)):
            raise SystemExit(f"{name}: scenery straddles the band starting on line {y}")
        if own:
            assert len(own[0]) == 16, name
            changed = {i for i in range(1, 16) if rgb(own[0][i]) != rgb(cur[i])}
            assert y - BAND_LOAD_LINES > y0 + 1 or not changed, (name, y)
            shown = set(a[y - BAND_LOAD_LINES:y].ravel().tolist())
            if changed & shown:
                raise SystemExit(f"{name}: lines {y - BAND_LOAD_LINES}-{y - 1} show colours {sorted(changed & shown)} "
                                 f"that the band from line {y} changes")
            cur = own[0]


def main():
    os.makedirs(OUT, exist_ok=True)
    meta = {}
    for name, fn in REGIONS.items():
        sky, fx = SKIES[name], FX.get(name, [])
        src = os.path.join(OUT, "painted", name)
        if os.path.exists(os.path.join(src, "spec.json")):
            # painted art, one picture per layer (tools/art/backdrops/painted.py)
            a, pal, bands, sky = painted.build(src)
            spec = json.load(open(os.path.join(src, "spec.json")))
            fx = spec.get("fx", [])
            cv = Canvas()
            cv.a[:] = a
            cv.flames = [tuple(f) for f in spec.get("flames", [])]       # [centre x, base y, height, half width, seed]
            cv.flame_ramp = spec.get("flame_ramp")
        else:
            cv, pal, bands = fn()
        pal = list(pal)
        cv.a[:16] = 0
        rects, strip = animate_flames(cv)
        check_bands(name, cv.a, bands, pal)
        fpath = os.path.join(OUT, name + "_flames.png")
        if strip is not None:
            fim = Image.fromarray(strip.astype(np.uint8), "P")
            fim.putpalette(sum((rgb(c) for c in pal), []) + [0] * (768 - 48))
            fim.save(fpath, transparency=0)
        elif os.path.exists(fpath):
            os.remove(fpath)
        im = Image.fromarray(cv.a, "P")
        im.putpalette(sum((rgb(c) for c in pal), []) + [0] * (768 - 48))
        im.save(os.path.join(OUT, name + ".png"), transparency=0)
        meta[name] = {"palette": pal, "bands": bands, "sky": sky, "fx": fx}
        meta[name]["weather"] = weather(name, list(REGIONS).index(name) + 1)
        if rects:
            meta[name]["flames"] = {"frames": FLAME_FRAMES, "ticks": FLAME_TICKS, "rects": rects}
        if name in FLASH_SKY:
            meta[name]["flash_sky"] = FLASH_SKY[name]
    with open(os.path.join(OUT, "backdrops.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print("wrote", ", ".join(meta))


if __name__ == "__main__":
    main()
