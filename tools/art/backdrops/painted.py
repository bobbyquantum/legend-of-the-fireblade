#!/usr/bin/env python3
"""Turns painted art (one picture per depth layer) into a region's backdrop: art/backdrops/painted/<region>/spec.json.

The Amiga shows a backdrop as horizontal bands, each scrolling at its own rate and each with 15 colours of its own
(24-bit, loaded by the copper just above the band). So a painting is built as a stack of layers, back to front, each
cut to its band:

  {
    "sky": "sky.png",                         picture of the sky: its colours per line become the copper gradient,
    "sky_rate": 1,                            and what stands out from that gradient (clouds, smoke) in the lines
    "clouds": [16, 60],                       given becomes band 0, at sky_rate
    "layers": [                               back to front
      {"file": "far.png", "y0": 60, "y1": 156, "rate": 2, "bottom": 150, "width": 384},
      ...
    ]
  }

Options: "sky_fill": {"file", "crop", "bottom", "extend_up", "parts"}: band 0 is that picture, opaque, not the
gradient and clouds; "sky_crop": [top, bottom] fractions of the sky picture to use; a layer's "parts": more pictures
({"file", "bottom", "width"}) composited behind its own, at the same rate; a layer's "pin": colours (#rrggbb) it keeps
at indices 15, 14, ... (fire ramps for animated flames and palette effects).

"glow": [[line, "#rrggbb"], ...]: between the layers the sky shows through (colour 0, the copper's gradient, free of
the bands' 15 colours) in these colours: mist, firelight, dusk. The first stop is where band 0 has faded into its haze.
Without it those stretches are the one flat haze colour.

A layer's picture (magenta #FF00FF = nothing) is scaled to `width` px across (384 = once per period; 192 = twice) with
its bottom on line `bottom` (default y1), made to wrap seamlessly, and cut to its band, lines y0..y1. Where the
picture is empty the band shows what lies behind it: the sky for the first layer, else the band above's haze, the
flat colour its last lines fade into (so the seams between bands, which slide past each other, can't be seen). The
last band reaches line 255.

Each band's colours are picked by k-means (15, less the band above's haze, which it keeps at the same index so the
copper can load the rest while the band above shows only that haze) and the picture is ordered-dithered to them.
"""
import json
import os

import numpy as np
from PIL import Image

W, H = 384, 256
BAYER8 = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
                   [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
                   [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                   [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64.0 + 1 / 128
HAZE_LINES = 10          # a layer's last lines fade into its haze...
FLAT_LINES = 4           # ...and the last of them are that flat colour (BAND_LOAD_LINES in make_backdrops.py)
MAGENTA = np.array([255, 0, 255], float)


def load_rgba(path):
    """RGB plus coverage: magenta (and colours close to it) is empty; edge pixels part magenta are unmixed."""
    a = np.asarray(Image.open(path).convert("RGB"), float)
    d = np.sqrt(((a - MAGENTA) ** 2).sum(-1))
    alpha = np.clip((d - 60) / 120, 0, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rgb = np.where(alpha[..., None] > 0.02, (a - (1 - alpha[..., None]) * MAGENTA) / alpha[..., None], 0)
    return np.clip(rgb, 0, 255), alpha


def resize_premul(rgb, alpha, w, h):
    """Box-filtered resize that doesn't bleed the empty area's colour into the edges."""
    pm = np.dstack([rgb * alpha[..., None], alpha * 255]).astype(np.float32)
    chans = [np.asarray(Image.fromarray(pm[..., c], "F").resize((w, h), Image.BOX)) for c in range(4)]
    a = chans[3] / 255
    with np.errstate(divide="ignore", invalid="ignore"):
        rgb = np.where(a[..., None] > 1e-3, np.dstack(chans[:3]) / a[..., None], 0)
    return np.clip(rgb, 0, 255), np.clip(a, 0, 1)


def wrap(rgb, alpha, width, overlap):
    """A picture scaled to width + overlap px, its right end cross-faded over its left, so it tiles at `width`."""
    out_rgb, out_a = rgb[:, :width].copy(), alpha[:, :width].copy()
    t = (np.arange(overlap) + 0.5) / overlap                  # 0: right end's colour, 1: the left's own
    tail_rgb, tail_a = rgb[:, width:width + overlap], alpha[:, width:width + overlap]
    pa = out_a[:, :overlap] * t + tail_a * (1 - t)
    with np.errstate(divide="ignore", invalid="ignore"):
        pr = np.where(pa[..., None] > 1e-3, (out_rgb[:, :overlap] * (out_a[:, :overlap] * t)[..., None]
                                              + tail_rgb * (tail_a * (1 - t))[..., None]) / pa[..., None], 0)
    out_rgb[:, :overlap], out_a[:, :overlap] = pr, pa
    return out_rgb, out_a


def layer_strip(path, width, bottom, y0, y1, crop=None, extend_up=False):
    """The layer's picture placed on the 384 x 256 canvas: (rgb, alpha) arrays, empty outside it. crop: [top, bottom]
    fractions of the picture to use; extend_up: its first line carries on up (a sky)."""
    rgb, alpha = load_rgba(path)
    if crop:
        t, b = round(crop[0] * alpha.shape[0]), round(crop[1] * alpha.shape[0])
        rgb, alpha = rgb[t:b], alpha[t:b]
    h0, w0 = alpha.shape
    ov = max(16, width // 6)
    h = max(1, round(h0 * (width + ov) / w0))
    rgb, alpha = resize_premul(rgb, alpha, width + ov, h)
    rgb, alpha = wrap(rgb, alpha, width, ov)
    reps = -(-W // width)
    rgb, alpha = np.tile(rgb, (1, reps, 1))[:, :W], np.tile(alpha, (1, reps))[:, :W]
    crgb, ca = np.zeros((H, W, 3)), np.zeros((H, W))
    top = bottom - h
    for y in range(max(top, 0), min(bottom, H)):
        crgb[y], ca[y] = rgb[y - top], alpha[y - top]
    if bottom < y1:
        # Below the picture (seen only down pits): its last line sinks into one dark flat colour over a few
        # lines. Carried straight on down it made vertical streaks.
        solid = alpha[-1] > 0.5
        flat = np.median(rgb[-1][solid], 0) * 0.45 if solid.any() else np.zeros(3)
        for y in range(bottom, min(y1, H)):
            k = min(1.0, (y - bottom + 1) / 8.0)
            crgb[y] = rgb[-1] * (1 - k) + flat * k
            ca[y] = alpha[-1] if not solid.mean() > 0.5 else np.maximum(alpha[-1], k)
    if extend_up and top > y0:                                # flat: its first line's median colour
        crgb[y0:top], ca[y0:top] = np.median(rgb[0], 0), np.median(alpha[0])
    return crgb, ca


def kmeans(px, k, fixed, seed=1, iters=12):
    """k colours for the pixels (N x 3), counting the `fixed` colours among them but not moving them."""
    rng = np.random.default_rng(seed)
    if len(px) > 20000:
        px = px[rng.choice(len(px), 20000, replace=False)]
    lum = np.array([0.30, 0.59, 0.11]) * 3                     # weigh green most, as the eye does
    centres = [np.asarray(c, float) for c in fixed]
    free = k - len(centres)
    if free <= 0:
        return np.array(centres[:k])
    # k-means++ seeding
    cur = [px[rng.integers(len(px))]] if not centres else []
    while len(cur) + len(centres) < k:
        allc = np.array(centres + cur)
        d = (((px[:, None, :] - allc[None]) ** 2) * lum).sum(-1).min(1)
        if d.sum() <= 0:
            break
        cur.append(px[rng.choice(len(px), p=d / d.sum())])
    for _ in range(iters):
        allc = np.array(centres + cur)
        lab = (((px[:, None, :] - allc[None]) ** 2) * lum).sum(-1).argmin(1)
        for j in range(len(cur)):
            sel = px[lab == len(centres) + j]
            if len(sel):
                cur[j] = sel.mean(0)
    return np.array(centres + cur)


def dither(rgb, pal, spread=28.0):
    """Ordered dithering: each pixel nudged by the 8x8 Bayer threshold, then the nearest colour (index into pal)."""
    yy, xx = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]]
    t = (BAYER8[yy % 8, xx % 8] - 0.5)[..., None] * spread
    lum = np.array([0.30, 0.59, 0.11]) * 3
    v = rgb + t
    d = (((v[..., None, :] - pal[None, None]) ** 2) * lum).sum(-1)
    return d.argmin(-1)


def hexc(c):
    c = np.clip(np.round(c), 0, 255).astype(int)
    return "#%02x%02x%02x" % tuple(c)


def build(src_dir):
    """Returns (indexed 256 x 384 array, band-0 palette, bands, sky stops) for the region painted in src_dir."""
    spec = json.load(open(os.path.join(src_dir, "spec.json")))
    out = np.zeros((H, W), np.uint8)
    bands, palettes = [], []

    # the sky: its colour per line (median across) becomes the copper gradient, stops every 8 lines
    sky = np.asarray(Image.open(os.path.join(src_dir, spec["sky"])).convert("RGB"), float)
    if "sky_crop" in spec:
        t, b = spec["sky_crop"]
        sky = sky[round(t * sky.shape[0]):round(b * sky.shape[0])]
    sh, sw = sky.shape[:2]
    scale = max(W / sw, (H - 16) / sh)
    sk = np.asarray(Image.fromarray(sky.astype(np.uint8)).resize((round(sw * scale), round(sh * scale)), Image.LANCZOS), float)
    x0 = (sk.shape[1] - W) // 2
    sk = sk[:H - 16, x0:x0 + W]
    grad = np.median(sk, axis=1)
    stops = [[16 + y, hexc(grad[min(y + 3, len(grad) - 1)])] for y in range(0, H - 16, 8)] + [[255, hexc(grad[-1])]]

    glow = spec.get("glow")
    glow_rgb = None
    if glow:                    # colour 0 per line, as build_assets.sky24 has it: stops of the picture above, then the glow
        stops = [st for st in stops if st[0] < glow[0][0] - 1] + [[y, c] for y, c in glow] + \
            ([[255, glow[-1][1]]] if glow[-1][0] < 255 else [])
        ys = [y for y, _ in glow]
        cs = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for _, c in glow], float)
        glow_rgb = np.array([[np.interp(y, ys, cs[:, i]) for i in range(3)] for y in range(H)])

    # band 0: whatever in the sky picture stands out from its gradient (clouds, smoke), lines y0..y1
    cy0, cy1 = spec.get("clouds", [16, 16])
    first_y = spec["layers"][0]["y0"]
    canvas_rgb = np.zeros((H, W, 3))
    canvas_a = np.zeros((H, W))
    if cy1 > cy0:
        part = sk[cy0 - 16:cy1 - 16]
        diff = np.sqrt(((part - grad[cy0 - 16:cy1 - 16, None]) ** 2).sum(-1))
        a = np.clip((diff - spec.get("cloud_cut", 14)) / 20, 0, 1)
        canvas_rgb[cy0:cy1], canvas_a[cy0:cy1] = part, a
    if "sky_fill" in spec:      # the sky band is the sky picture itself (opaque), with "parts" over it
        specs = [dict(y0=16, rate=spec.get("sky_rate", 1), **spec["sky_fill"])] + spec["layers"]
    else:
        specs = [dict(y0=16, y1=first_y, rate=spec.get("sky_rate", 1), sky=True)] + spec["layers"]
    haze_idx, haze_rgb = 0, None
    for k, L in enumerate(specs):
        y0, y1 = L["y0"], (specs[k + 1]["y0"] if k + 1 < len(specs) else H)
        if L.get("sky"):
            rgb, a = canvas_rgb[y0:y1], canvas_a[y0:y1]
            behind = None
        else:
            crgb, ca = np.zeros((H, W, 3)), np.zeros((H, W))
            for P in L.get("parts", []) + [L]:                  # back to front, "over"
                prgb, pa = layer_strip(os.path.join(src_dir, P["file"]), P.get("width", W), P.get("bottom", y1), y0, y1,
                                      P.get("crop"), P.get("extend_up", False))
                na = pa + ca * (1 - pa)
                with np.errstate(divide="ignore", invalid="ignore"):
                    crgb = np.where(na[..., None] > 1e-3, (prgb * pa[..., None] + crgb * (ca * (1 - pa))[..., None])
                                    / na[..., None], 0)
                ca = na
            rgb, a = crgb[y0:y1], ca[y0:y1]
            behind = haze_rgb                                  # None: the sky shows through
            if behind is not None:
                if glow:
                    behind = glow_rgb[y0:y1, None]
                    a[:2] = 0
                empty = a < 0.35
                rgb = rgb * a[..., None] + behind * (1 - a[..., None])
                a = np.ones_like(a)
                if glow:
                    a[empty] = 0
                else:
                    rgb[:2] = behind                          # a clean seam with the band above
            if L.get("tint"):
                t = np.array([int(L["tint"][i:i + 2], 16) for i in (1, 3, 5)], float)
                rgb = rgb * (1 - L.get("tint_k", 0.3)) + t * L.get("tint_k", 0.3)
        h = y1 - y0
        last = k + 1 == len(specs)
        # the band's own haze: the colour its last lines fade into (not for the last band, nor a sky band that
        # ends in sky, which needs none)
        opaque_bottom = a[-1].mean() > 0.5
        my_haze = None
        if not last and opaque_bottom:
            if isinstance(L.get("haze"), str):
                my_haze = np.array([int(L["haze"][i:i + 2], 16) for i in (1, 3, 5)], float)
            else:
                my_haze = rgb[-HAZE_LINES:][a[-HAZE_LINES:] > 0.5].mean(0)
            if glow:
                my_haze = glow_rgb[y1 - 1]
            lines = L.get("fade", HAZE_LINES)
            for j in range(lines):
                y = h - lines + j
                f = min(1, (j + 1) / (lines - FLAT_LINES + 1))
                rgb[y] = rgb[y] * (1 - f) + my_haze * f
                a[y] = 1
        elif not last:
            a[-FLAT_LINES:] = 0                               # ends in sky: its last lines see-through
        # colours: the band above's haze stays at its index; the rest by k-means
        mask = a > 0.5
        fixed = [haze_rgb] if haze_rgb is not None else []
        if my_haze is not None:
            fixed.append(my_haze)
        pins = [np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float) for c in L.get("pin", [])]
        nfix = len(fixed)
        fixed = fixed + pins
        px = rgb[mask]
        cols = kmeans(px, 15, fixed) if len(px) else np.zeros((1, 3))
        cols = np.round(np.clip(cols, 0, 255))
        # palette order: index haze_idx keeps the band above's haze; this band's haze at the other of 1, 2
        pal = np.zeros((16, 3))
        my_idx = 2 if haze_idx == 1 else 1
        order = list(range(len(cols)))
        slots = [i for i in range(1, 16)]
        assign = {}
        if haze_rgb is not None:
            assign[haze_idx] = 0
            order.remove(0)
        if my_haze is not None:
            j = nfix - 1
            assign[my_idx] = j
            order.remove(j)
        for n in range(len(pins)):
            assign[15 - n] = nfix + n
            order.remove(nfix + n)
        for s in slots:
            if s not in assign and order:
                assign[s] = order.pop(0)
        for s, j in assign.items():
            pal[s] = cols[j]
        idxs = sorted(assign)
        sub = np.array([pal[s] for s in idxs])
        q = np.array(idxs)[dither(rgb, sub, 14)]
        if my_haze is not None:
            q[h - FLAT_LINES:] = 0 if glow else my_idx
        if haze_rgb is not None and not glow:
            q[:2] = haze_idx
        q[~mask] = 0
        out[y0:y1] = q
        bands.append([y0, L["rate"]])
        palettes.append(["#000"] + [hexc(c) for c in pal[1:]])
        if my_haze is not None:
            haze_idx, haze_rgb = my_idx, pal[my_idx]
        else:
            haze_idx, haze_rgb = 0, None
    # band 0's palette is the region's; later bands carry their own
    for k in range(1, len(bands)):
        bands[k].append(palettes[k])
    return out, palettes[0], bands, stops
