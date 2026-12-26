#!/usr/bin/env python3
"""The A500 version's full-screen pictures, from the same sources as the A1200's (tools/assets/cutscenes.py, art/map).

The title and the story panels are HAM (hold and modify) pictures, 320x160: each pixel is either one of 16 colours or its
left neighbour's with one of red, green and blue changed, so all of the chipset's 4096 colours can be there at once.
What HAM can't do is change all three in one step, so the 15 free colours of the 16 are chosen anew for every STRIP lines
(the copper loads them), and each line's pixels are found by a beam search over the whole line.

The world map is a half-brite picture (32 colours and the same ones at half brightness), because the route is drawn on it
as Kaela travels.

Files, before deflating: the colours as big-endian words (a picture's 20 palettes of 16; the map's 32), then a byte a pixel
(its value times 4), which packs a tenth smaller than bitplanes do. main.c turns them into planes (start.S chunky6).

Usage: pictures.py OUTDIR    writes <ID>.bin for each, map.bin and map500.h
"""
import os, struct, sys
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.art.dither import BAYER
from tools.assets.encode import deflate
from tools.assets.world_map import (
    MAP_CUR, MAP_CUR_HI, MAP_FUTURE, MAP_FUTURE_HI, MAP_HALO, MAP_PATH, MAP_PATH_DARK, MAP_PULSE_TO, MAP_TRAIL,
    MAP_VISITED, MAP_VISITED_HI, map_assets)
from tools.assets import cutscenes

STRIP = 8
BEAM = 12
W3 = np.array([3.0, 6.0, 1.6]) / 10.6


def strip_palette(px, k, seed=1):
    """k colours (0-15 a channel) for a strip's pixels: k-means, a few starts"""
    x = px.reshape(-1, 3) * np.sqrt(W3)
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(3):
        c = [x[rng.integers(len(x))]]
        for _ in range(k - 1):
            d = np.min([((x - v) ** 2).sum(1) for v in c], 0)
            c.append(x[rng.choice(len(x), p=d / d.sum())] if d.sum() > 0 else x[0])
        c = np.array(c)
        for _ in range(12):
            d = ((x[:, None] - c[None]) ** 2).sum(2)
            a = d.argmin(1)
            n = np.bincount(a, minlength=k)
            for ch in range(3):
                s = np.bincount(a, x[:, ch], minlength=k)
                c[:, ch] = np.where(n, s / np.maximum(n, 1), c[:, ch])
        e = d.min(1).sum()
        if best is None or e < best[0]:
            best = (e, c / np.sqrt(W3))
    return np.clip(np.round(best[1]), 0, 15)


def ham_lines(t, pal):
    """t: lines x 320 x 3 wanted colours (0-15, not whole); pal: 16 x 3. The lines' 6-bit HAM codes and what they show."""
    n, w = t.shape[:2]
    r = np.arange(n)[:, None]
    cost = np.full((n, BEAM), 1e9)
    cost[:, 0] = 0
    col = np.zeros((n, BEAM, 3)) + pal[0]
    parents, codes, cols = [], [], []
    for x in range(w):
        want = t[:, x]                                              # n x 3
        ep = (((want[:, None] - pal[None]) ** 2) * W3).sum(2)       # n x 16
        b0 = cost.argmin(1)
        cp = cost[np.arange(n), b0][:, None] + ep
        v = np.clip(np.round(want), 0, 15)
        e = ((want[:, None] - col) ** 2) * W3                       # n x BEAM x 3
        ev = ((want - v) ** 2) * W3                                 # n x 3
        cm = cost[:, :, None] + e.sum(2)[:, :, None] - e + ev[:, None]          # n x BEAM x 3
        allc = np.concatenate([cp, cm.reshape(n, -1)], 1)
        pick = np.argpartition(allc, BEAM, 1)[:, :BEAM]
        cost = allc[r, pick]
        isp = pick < 16
        m = np.where(isp, 0, pick - 16)
        par = np.where(isp, b0[:, None], m // 3)
        ch = m % 3
        nc = col[r, par].copy()
        val = v[r, ch]
        for c in range(3):
            nc[:, :, c] = np.where(isp, pal[np.where(isp, pick, 0), c], np.where(ch == c, val, nc[:, :, c]))
        code = np.where(isp, pick, np.array([0x20, 0x30, 0x10])[ch] | val.astype(int))      # red 10, green 11, blue 01
        col = nc
        parents.append(par); codes.append(code); cols.append(nc)
    out = np.zeros((n, w), np.uint8)
    shown = np.zeros((n, w, 3))
    b = cost.argmin(1)
    i = np.arange(n)
    for x in range(w - 1, -1, -1):
        out[:, x] = codes[x][i, b]
        shown[:, x] = cols[x][i, b]
        b = parents[x][i, b]
    return out, shown


def rgb12(c):
    return int(c[0]) << 8 | int(c[1]) << 4 | int(c[2])


def panel(cid):
    """the source picture at 320x160, as the A1200's converter crops it"""
    return cutscenes.title_panel() if cid == cutscenes.TITLE_ID else \
        cutscenes.crop_panel(Image.open(os.path.join(cutscenes.SRC, cid + ".png")))


def ham(im, dither=0.25):
    """the picture's file, and how it looks"""
    a = np.asarray(im, float) / 17
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    t = np.clip(a + (BAYER[y & 3, x & 3] * dither)[..., None], 0, 15)
    idx, shown, pals = np.zeros((h, w), np.uint8), np.zeros((h, w, 3)), []
    for s in range(0, h, STRIP):
        pal = np.concatenate([np.zeros((1, 3)), strip_palette(a[s:s + STRIP], 15)])
        idx[s:s + STRIP], shown[s:s + STRIP] = ham_lines(t[s:s + STRIP], pal)
        pals += [rgb12(c) for c in pal]
    return struct.pack(f">{len(pals)}H", *pals) + (idx << 2).tobytes(), Image.fromarray((shown * 17).astype(np.uint8))


# the map's own colours for the route and the stops
ROUTE = [("TRAIL", MAP_TRAIL), ("PATH_DARK", MAP_PATH_DARK), ("PATH", MAP_PATH), ("VISITED", MAP_VISITED),
         ("VISITED_HI", MAP_VISITED_HI), ("FUTURE", MAP_FUTURE), ("FUTURE_HI", MAP_FUTURE_HI), ("CUR", MAP_CUR),
         ("CUR_HI", MAP_CUR_HI), ("HALO", MAP_HALO)]
ROUTE0 = 32 - len(ROUTE)


def map_picture():
    """(colours, pixels, look): ROUTE0 colours for the picture, and the same at half brightness from 32 on"""
    idx, pal24, info, marker = map_assets()
    pal = np.array([[c >> 16 & 255, c >> 8 & 255, c & 255] for c in pal24], float) / 17
    a = pal[np.frombuffer(idx, np.uint8).reshape(256, 320)]
    x = a.reshape(-1, 3)
    sub = x[np.random.default_rng(2).choice(len(x), 12000, False)]
    c = np.concatenate([np.zeros((1, 3)), strip_palette(sub, ROUTE0 - 1)])
    for _ in range(30):                                             # k-means where each colour stands for its half too
        both = np.concatenate([c, c / 2])
        k = (((sub[:, None] - both[None]) ** 2) * W3).sum(2).argmin(1)
        for i in range(1, ROUTE0):
            p = np.concatenate([sub[k == i], sub[k == i + ROUTE0] * 2])
            wt = np.concatenate([np.ones((k == i).sum()), np.full((k == i + ROUTE0).sum(), 0.25)])
            if len(p):
                c[i] = np.clip((p * wt[:, None]).sum(0) / wt.sum(), 0, 15)
            else:
                c[i] = sub[(((sub[:, None] - both[None]) ** 2) * W3).sum(2).min(1).argmax()]
    c = np.round(c)
    both = np.concatenate([c, np.floor(c / 2)])
    codes = np.concatenate([np.arange(ROUTE0), 32 + np.arange(ROUTE0)])
    want = a.copy()
    out = np.zeros((256, 320), np.uint8)
    look = np.zeros((256, 320, 3))
    err = np.zeros((258, 322, 3))
    for y in range(256):                                            # Floyd-Steinberg, a little under full strength
        for xx in range(320):
            t = want[y, xx] + err[y, xx + 1] * 0.8
            k = int((((t - both) ** 2) * W3).sum(1).argmin())
            e = np.clip(t - both[k], -2, 2)
            err[y, xx + 2] += e * 7 / 16
            err[y + 1, xx] += e * 3 / 16; err[y + 1, xx + 1] += e * 5 / 16; err[y + 1, xx + 2] += e / 16
            out[y, xx] = codes[k]; look[y, xx] = both[k]
    cols = [rgb12(v) for v in c] + [rgb12(np.round(pal[i])) for _, i in ROUTE]
    return struct.pack(">32H", *cols) + (out << 2).tobytes(), Image.fromarray((look * 17).astype(np.uint8)), info, marker


def header(info, marker):
    to12 = lambda v: (v >> 20 & 15) << 8 | (v >> 12 & 15) << 4 | (v >> 4 & 15)
    arr = lambda t, n, v: f"static const {t} {n}[{len(v)}] = {{ {', '.join(map(str, v))} }};\n"
    s = "/* generated by a500/tools/pictures.py: the world map's route (main.c show_map) */\n"
    s += "enum { " + ", ".join(f"MC_{n} = {ROUTE0 + i}" for i, (n, _) in enumerate(ROUTE)) + ", MC_OUTLINE = MC_PATH_DARK };\n"
    s += arr("u16", "map_pulse_to", [to12(c) for c in MAP_PULSE_TO])
    s += arr("u16", "map_path", [v for xy in info["path"] for v in xy])
    s += arr("short", "map_stops", info["stops"])
    s += arr("u8", "map_marker", [v for r in marker for v in r])
    return s


def one(job):
    out, cid = job
    if cid == "map":
        raw, look, info, marker = map_picture()
        with open(os.path.join(out, "map500.h"), "w") as f:
            f.write(header(info, marker))
    else:
        raw, look = ham(panel(cid))
    data = deflate(raw)
    with open(os.path.join(out, cid + ".bin"), "wb") as f:
        f.write(data)
    look.save(os.path.join(out, cid + ".png"))
    return f"{cid} {len(data)}"


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    out = sys.argv[1]
    ids = sys.argv[2:] or ["map", cutscenes.TITLE_ID] + [c[1] for c in cutscenes.CARD_CUTS]
    os.makedirs(out, exist_ok=True)
    with ProcessPoolExecutor() as ex:
        print("pictures:", ", ".join(ex.map(one, [(out, i) for i in ids])))
