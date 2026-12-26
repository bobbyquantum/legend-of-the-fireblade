#!/usr/bin/env python3
"""Looping flame animations, painted offline the way shader fire is: a teardrop of heat whose edges are eaten by
turbulence that rises through it. The turbulence is value noise scrolled upward; two copies a period apart are
cross-faded so frame N wraps seamlessly to frame 0. Each pixel's heat picks a colour from a ramp (dark red to white),
ordered-dithered, the way Amiga artists shade with few colours.

    flame_frames(w, h, n, seed) -> list of n float arrays (h x w), heat 0..1 (0 = nothing)
    to_indices(heat, ramp) -> index array (0 = see-through)
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from tools.art.dither import ORDER

BAYER4 = (ORDER + 0.5) / 16


def _lattice(rng, nx, ny):
    return rng.random((ny + 1, nx + 1))


def value_noise(w, h, cell, rng, wrap_y):
    """Smooth value noise, w x h px, `cell` px cells; tiles every wrap_y px vertically (a multiple of cell)."""
    nx, ny = -(-w // cell) + 1, wrap_y // cell
    lat = rng.random((ny, nx + 1))
    y = np.arange(h)[:, None] / cell
    x = np.arange(w)[None, :] / cell
    y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = y - y0, x - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = lat[y0 % ny, x0]; b = lat[y0 % ny, x0 + 1]
    c = lat[(y0 + 1) % ny, x0]; d = lat[(y0 + 1) % ny, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def flame_frames(w, h, n=8, seed=1, rise=None, lean=0.0, tongues=1.0, fat=1.0):
    """n frames of a flame filling w x h (base at the bottom middle). rise: px the turbulence climbs per frame."""
    rng = np.random.default_rng(seed)
    rise = rise or max(2, h // 6)
    period = rise * n                                         # the noise scrolls exactly one period per loop
    cells = [max(2, w // 3), max(2, w // 6), max(2, w // 12)]
    span = h + period * 2
    octaves = []
    for k, c in enumerate(cells):
        wrap = (period // c + 1) * c * 2
        octaves.append((value_noise(w, span, c, rng, wrap), 0.5 ** k, wrap))
    yy, xx = np.mgrid[0:h, 0:w]
    u = (xx + 0.5 - w / 2) / (w / 2)                          # -1..1 across
    v = 1 - (yy + 0.5) / h                                    # 0 at the base, 1 at the top
    frames = []
    for t in range(n):
        def turb(off):
            tot, norm = 0, 0
            for noise, amp, wrap in octaves:
                o = (off * 1) % wrap
                rows = (np.arange(h) + o) % noise.shape[0]
                tot = tot + noise[rows] * amp
                norm += amp
            return tot / norm
        # the turbulence rises: sample it lower down as time goes on (two copies a period apart, cross-faded)
        f = t / n
        n1 = turb(period - t * rise + period)
        n2 = turb(2 * period - t * rise + period)
        tb = n1 * (1 - f) + n2 * f
        sway = (tb - 0.5) * 0.9 * v * tongues + lean * v * v
        width = (1 - v) ** 0.6 * np.clip(0.55 + v * 3, 0, 1) * 0.8 * fat   # rounded at the base, a point at the top
        body = 1 - np.abs(u - sway) / np.maximum(width, 1e-3)
        heat = np.clip(body, 0, 1) ** 0.8 * (1.05 - v * 0.95) - (tb - 0.45) * 1.1 * (0.25 + v)
        heat = np.clip(heat * 1.1, 0, 1)
        heat[heat < 0.1] = 0
        frames.append(heat)
    return frames


def to_indices(heat, ramp, cut=0.12, dither=True):
    """Heat -> ramp index (into `ramp`, a list of palette indices, coolest first); below `cut` see-through (0)."""
    h, w = heat.shape
    t = (heat - cut) / (1 - cut)
    if dither:
        t = t + (BAYER4[np.arange(h)[:, None] % 4, np.arange(w)[None, :] % 4] - 0.5) / len(ramp)
    k = np.clip(np.floor(t * len(ramp)), 0, len(ramp) - 1).astype(int)
    out = np.array(ramp)[k]
    out[heat < cut] = 0
    return out


def despeckle(idx):
    """Drops lone pixels (no lit neighbour among the 8): at small sizes they read as noise, not sparks."""
    lit = np.pad(idx > 0, 1)
    n = sum(np.roll(np.roll(lit, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)[1:-1, 1:-1]
    out = idx.copy()
    out[n == 0] = 0
    return out


if __name__ == "__main__":
    from PIL import Image
    ramp_rgb = [(0, 0, 0), (90, 10, 8), (170, 30, 10), (230, 80, 16), (255, 150, 30), (255, 210, 80), (255, 250, 200)]
    if len(sys.argv) not in (2, 4):
        sys.exit("flames.py OUT.gif [WIDTH HEIGHT]: a flame to look at (and its frames side by side in OUT.png)")
    path, w, h = sys.argv[1], *(int(v) for v in sys.argv[2:4] or (32, 48))
    fr = flame_frames(w, h, 8, 3)
    imgs = []
    for f in fr:
        idx = to_indices(f, [1, 2, 3, 4, 5, 6])
        rgb = np.array(ramp_rgb, np.uint8)[idx]
        rgb[idx == 0] = (20, 10, 30)
        imgs.append(Image.fromarray(rgb).resize((w * 6, h * 6), Image.NEAREST))
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=80, loop=0)
    strip = Image.new("RGB", (w * 6 * len(imgs), h * 6))
    for i, im in enumerate(imgs):
        strip.paste(im, (i * w * 6, 0))
    strip.save(os.path.splitext(path)[0] + ".png")
