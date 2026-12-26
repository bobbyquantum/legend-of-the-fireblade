#!/usr/bin/env python3
"""The Neo Geo version's pictures: everything the sprites and the fix layer show, made from the same sources as the Amiga's
(art/, levels/), but from the full-colour paintings: a sprite tile may have any of 256 palettes of 15 colours.

    python3 neogeo/tools/build_art.py OUTDIR [--preview]

writes c1.bin, c2.bin (the C ROMs: 16x16 tiles), s1.bin (the fix layer's 8x8 ones), gfx.h and gfx.c (maps, palettes and
tables for the game), and with --preview preview_*.png: screens put together from those files alone, to check them by eye.

Palettes: 0-15 fix layer, 16 Kaela, 18 fire and effects, 19 shots, 24-31 the logo and big letters, 32-63 what moves in a
region, 64 its level tiles, 80-254 its backdrop; a full-screen picture has 32-254 to itself.

Each picture is worked out on its own, in parallel, and kept in OUTDIR/cache until its sources or this code change.
"""
import glob
import hashlib
import json
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
import numpy as np
from PIL import Image, ImageFilter
import art_core as A
import art_text as T
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.backdrops import WEATHER_HASH, WEATHER_SWAY, load_backdrops
from tools.assets.campaign import GATE_NAMES, GATE_SIZES, load_campaign, load_level
from tools.assets.encode import c_array, rgb24
from tools.assets.kaela import (
    FB_FRAMES, FB_H, FB_PNG, FB_W, FX_JSON, FX_PNG, KAELA_CELL_H, KAELA_FRAMES, KAELA_SETS, climb_tops, kaela_cells)
from tools.assets.sheets import (
    BOSS_ART, BOSS_ORDER, SHEETS, SHOT_THEMES, cell_size, enemy_sheet_table, npc_sheet_table, sheet_index,
    sheet_offset, shot_tables)
from tools.assets.tiles import TILE_POSITIONS, gfx_map, theme_tiles
from tools.assets.world_map import (
    MAP_CUR, MAP_CUR_HI, MAP_FUTURE, MAP_FUTURE_HI, MAP_HALO, MAP_OUTLINE, MAP_PATH, MAP_PATH_DARK, MAP_PULSE_TO,
    MAP_RESERVED, MAP_TRAIL, MAP_VISITED, MAP_VISITED_HI, map_assets)
from tools.assets import cutscenes
from tools.art.fire import flames
from tools.art.backdrops import painted

ART = os.path.join(ROOT, "art")
PAL_KAELA, PAL_FX, PAL_SHOTS, PAL_BOSS_SHOTS, PAL_BIG, PAL_REGION, PAL_TILES, PAL_BACK, PAL_PICTURE = 16, 18, 19, 21, 24, 32, 64, 80, 32
PAL_END = 255
LAYER_W = 480                                   # px a backdrop layer repeats after
CAMP = load_campaign()
THEMES = CAMP["theme_order"]
FLAME_GFX = [15, 49, 50, 51]                    # level cells (gfx_map values): the torch's four pictures
FIRE_GFX0, FIRE_GFX1 = 141, 161                 # ...and the wall of fire's, four each


# ---------------------------------------------------------------- objects
def frames_of(cells, off, npal, box_w, seed=1):
    """cells: (rgb, mask) of each frame -> a sheet: each cut to what it uses, all sharing npal palettes"""
    tiles, frames = [], []
    for rgb, mask in cells:
        b = A.box(mask)
        if b is None:
            frames.append([0, 0, 0, 0, len(tiles)])
            continue
        x0, y0, x1, y1 = b
        w, h = (x1 - x0 + 15) // 16, (y1 - y0 + 15) // 16
        frames.append([x0 + off[0], y0 + off[1], w, h, len(tiles)])
        tiles += A.cut(rgb, mask, x0, y0, w, h)
    words, pal, idx = A.quantise(tiles, npal, seed, rounds=12, tries=3)
    return dict(frames=[(x, y, w, h, [(idx[f + i], int(pal[f + i])) for i in range(w * h)]) for x, y, w, h, f in frames],
                words=words.tolist(), box_w=box_w)


def indexed(cells, off, pal, box_w):
    """the same for pictures that have their 15 colours already (0 see-through)"""
    frames = []
    for a in cells:
        a = np.asarray(a, np.uint8)
        b = A.box(a > 0)
        if b is None:
            frames.append((0, 0, 0, 0, []))
            continue
        x0, y0, x1, y1 = b
        w, h = (x1 - x0 + 15) // 16, (y1 - y0 + 15) // 16
        big = np.zeros((h * 16, w * 16), np.uint8)
        part = a[y0:y1, x0:x1]
        big[:part.shape[0], :part.shape[1]] = part
        frames.append((x0 + off[0], y0 + off[1], w, h, [(big[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16].ravel(), 0)
                                                        for cx in range(w) for cy in range(h)]))
    return dict(frames=frames, words=[[0x8000] + A.to_word(pal[1:]).tolist()], box_w=box_w)


NPAL = {"boss": 8, "golem": 7, "mob": 4, "npc": 3, "rock_chunks": 3, "shrine": 3, "door": 2}


def sheet_npal(sh):
    n = sh["name"]
    return NPAL["golem"] if n == "rock_monster" else NPAL["boss"] if n in BOSS_ART else NPAL["rock_chunks"] if n == "rock_chunks" \
        else NPAL["shrine"] if "region" in sh else NPAL["npc"] if n.startswith("villagers") else NPAL["mob"]


def mob_sheet(art, off, box_w, cw, npal):
    a = np.array(Image.open(os.path.join(ART, "mobs", art + ".png")).convert("RGBA"))
    cells = [(a[:, k:k + cw, :3].astype(np.float32), a[:, k:k + cw, 3] >= 128) for k in range(0, a.shape[1], cw)]
    return frames_of(cells, off, npal, box_w)


# her enemies' shots are what she has to see: a bright rim round them and a dark one round that. Kaela's own and the pickups
# only have the dark one.
SHOT_RIM = {1: "e8fbff", 2: "ffd890", 3: "ffffff", 4: "ffffb0", 5: "e8fbff", 6: "ffe060", 7: "ffd040", 8: "f0ffa0", 10: "ffffff", 11: "ffe890"}


def shots_sheet():
    sh = SHEETS[sheet_index("projectiles")]
    im = Image.open(sh["src"])
    pal = np.array(im.getpalette()[:48], int).reshape(16, 3)
    a = np.array(im) & 15
    c = cell_size(sh)[0]
    cells = []

    def grow(m):
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        return g
    for k, (r, q) in enumerate(sh["frames"]):
        t = np.pad(a[r * c:r * c + c, q * c:q * c + c], 2)
        rgb, on = pal[t].astype(np.float32), t > 0
        if k in SHOT_RIM:
            g = grow(on)
            rgb[g & ~on] = [int(SHOT_RIM[k][i:i + 2], 16) for i in (0, 2, 4)]
            on = g
        g = grow(on)
        rgb[g & ~on] = (16, 8, 20)
        cells.append((rgb, g))
    ox, oy = sheet_offset(sh)
    return frames_of(cells, (ox - 2, oy - 2), 2, 12)


def kaela_sheet(k):
    path = KAELA_SETS[k]
    pal = np.array(Image.open(path).getpalette()[:48]).reshape(16, 3)
    cells = [np.array(c, np.uint8) & 15 for c in kaela_cells(path)]
    n0, n1 = KAELA_FRAMES, len(climb_tops())
    body = indexed(cells, (-23, -KAELA_CELL_H), pal, 18)
    climb = indexed(cells, (-36, -60), pal, 18)
    body["frames"][n0:n0 + n1] = climb["frames"][n0:n0 + n1]
    return body


def fire_sheets():
    """(fireball, effects), sharing one palette"""
    fb, fx = Image.open(FB_PNG), Image.open(FX_PNG)
    cols, both = [(0, 0, 0)], []
    for im in (fb, fx):
        a, p = np.array(im) & 15, im.getpalette()
        m = np.zeros(16, np.uint8)
        for i in np.unique(a[a > 0]):
            c = tuple(p[i * 3:i * 3 + 3])
            if c not in cols:
                cols.append(c)
            m[i] = cols.index(c)
        both.append(m[a])
    assert len(cols) <= 16, "the fire and the effects have more than 15 colours"
    pal = np.array(cols + [(0, 0, 0)] * (16 - len(cols)))
    f, x = both
    ball = indexed([f[:, k * FB_W:(k + 1) * FB_W] for k in range(FB_FRAMES)], (6 - 31, 6 - FB_H // 2), pal, 13)
    info = json.load(open(FX_JSON))
    hs = {c: h for first, n, h in info for c in range(first, first + n)}
    cells = [x[:hs[c], c * 32:c * 32 + 32] for c in range(x.shape[1] // 32)]
    out = indexed(cells, (0, 0), pal, 0)
    out["frames"] = [(fx_ - 16, fy - hs[c] // 2, w, h, t) for c, (fx_, fy, w, h, t) in enumerate(out["frames"])]
    return ball, out


def door_sheet(k):
    """a way out (tools/art/gates.py), from the painting's own colours"""
    from tools.art import gates
    src = Image.open(os.path.join(ART, "gates", "src.png")).convert("RGBA")
    im = gates.objects(src)[k]
    w, h = GATE_SIZES[GATE_NAMES[k]]
    s = min(w / im.width, h / im.height)
    nw, nh = round(im.width * s), round(im.height * s)
    a = np.array(im, np.float32)
    a[..., :3] *= a[..., 3:] / 255
    ch = [np.asarray(Image.fromarray(a[..., c], "F").resize((nw, nh), Image.BOX)) for c in range(4)]
    rgb = np.clip(np.dstack(ch[:3]) / np.maximum(ch[3][..., None] / 255, 1e-3), 0, 255)
    rgb = sharpen(rgb, 60)
    R, M = np.zeros((h, w, 3), np.float32), np.zeros((h, w), bool)
    ox = (w - nw) // 2
    R[h - nh:, ox:ox + nw], M[h - nh:, ox:ox + nw] = rgb, ch[3] >= 128
    return frames_of([(R, M)], (0, 0), NPAL["door"], w)


def sharpen(rgb, percent):
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.UnsharpMask(radius=1, percent=percent, threshold=2)), np.float32)


def weather_sheet(theme):
    w = load_backdrops()[theme]["weather"]
    pal = np.zeros((16, 3), int)
    for i, c in enumerate(w["cols"]):
        pal[i + 1] = [rgb24(c) >> s & 255 for s in (16, 8, 0)]
    out = indexed([[[int(ch) for ch in r] for r in pat] for pat in w["rows"]], (0, 0), pal, 64)
    return out


def big_sheet(kind):
    if kind == "digits":
        cells = [T.fiery(T.letter_mask(c, 32, 48, 6.6)) for c in "0123456789"]
        return frames_of(cells, (0, 0), 4, 32)
    if kind == "words":
        cells = [T.fiery(T.word(t, 26, 32, 5.2)) for t in WORDS]
        out = frames_of(cells, (0, 0), 4, 0)
        out["frames"] = [(-(c.shape[1] // 2) + x, y, w, h, t) for (c, m), (x, y, w, h, t) in zip(cells, out["frames"])]
        return out
    if kind == "alpha":
        cells = [T.fiery(T.letter_mask(c, 16, 24, 3.2)) if c != " " else (np.zeros((24, 16, 3)), np.zeros((24, 16), bool)) for c in ALPHA]
        return frames_of(cells, (0, 0), 4, 16)


WORDS = ["CONTINUE?", "GAME OVER", "STAGE CLEAR", "WARNING"]
ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.-',"


def logo_sheet():
    """The logo off its black background, big: it is drawn over the title picture and can be zoomed in."""
    im = Image.open(os.path.join(ART, "title", "T02.png")).convert("RGB")
    a = np.asarray(im, float)
    v = a.max(2)
    alpha = np.clip((v - 16) / 40, 0, 1)
    ys, xs = np.nonzero(alpha > 0.4)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    w = 272
    h = round((y1 - y0) * w / (x1 - x0))
    rgb, al = painted.resize_premul(a[y0:y1, x0:x1], alpha[y0:y1, x0:x1], w, h)
    # what is dark inside the letters is the logo's, not a hole in it: only black joined to the outside is see-through
    solid = al > 0.42
    out = np.zeros_like(solid)
    out[0], out[-1], out[:, 0], out[:, -1] = ~solid[0], ~solid[-1], ~solid[:, 0], ~solid[:, -1]
    while True:
        g = out.copy()
        g[1:] |= out[:-1]; g[:-1] |= out[1:]; g[:, 1:] |= out[:, :-1]; g[:, :-1] |= out[:, 1:]
        g &= ~solid
        if (g == out).all():
            break
        out = g
    mask = ~out
    r = frames_of([(sharpen(rgb, 70), mask)], (0, 0), 8, w)
    r["size"] = (w, h)
    return r


# the map's route: Kaela's stops and the dots between them
def map_sheet():
    marker = map_assets()[3]
    c = lambda v: (v >> 16 & 255, v >> 8 & 255, v & 255)
    R = MAP_RESERVED
    pal = [(0, 0, 0), c(R[MAP_OUTLINE]), c(R[MAP_VISITED]), c(R[MAP_VISITED_HI]), c(R[MAP_FUTURE]), c(R[MAP_FUTURE_HI]),
           c(R[MAP_CUR]), c(R[MAP_CUR_HI]), c(R[MAP_HALO]), *[c(v) for v in MAP_PULSE_TO], c(R[MAP_PATH]), c(R[MAP_PATH_DARK]),
           c(R[MAP_TRAIL]), (255, 255, 255)]
    m = np.array(marker)
    look = lambda t: np.array(t, np.uint8)[m]
    dot = [[0, 13, 13, 0], [13, 12, 12, 13], [13, 12, 12, 13], [0, 13, 13, 0]]
    trail = [[14, 14], [14, 14]]
    cells = [look([0, 1, 2, 3, 0]), look([0, 1, 6, 7, 8]), look([0, 1, 9, 10, 11]), look([0, 1, 4, 5, 0])]
    s = indexed(cells, (-4, -4), np.array(pal), 1)
    s["frames"] += indexed([dot], (-1, -1), np.array(pal), 1)["frames"] + indexed([trail], (0, 0), np.array(pal), 1)["frames"]
    return s


# ---------------------------------------------------------------- a region's level tiles
def tiles_job(theme):
    a = np.array(theme_tiles(theme), np.uint8) & 15
    cols = a.shape[1] // 16
    pal = [[rgb24(c) >> s & 255 for s in (16, 8, 0)] for c in CAMP["themes"][theme]["palette"]]

    def tile(g):                                # g: a cell's value, its position in the sheet + 1
        t = g - 1
        if g == 0 or t // cols * 16 >= a.shape[0]:
            return np.zeros(256, np.uint8)
        return a[t // cols * 16:t // cols * 16 + 16, t % cols * 16:t % cols * 16 + 16].ravel()
    out = [tile(g) for g in range(TILE_POSITIONS + 1)]
    flame = [out[g] for g in FLAME_GFX]
    for g in FLAME_GFX:
        out[g] = flame
    for g0 in range(FIRE_GFX0, FIRE_GFX1 + 1, 4):
        f = out[g0:g0 + 4]
        for g in range(g0, g0 + 4):
            out[g] = f
    return dict(tiles=out, words=[0x8000] + A.to_word(pal[1:]).tolist())


# ---------------------------------------------------------------- backdrops
# Back to front. The paintings are pixel art at three times the size, so a third of them (480x160) shows every pixel as it
# was painted. bottom: the screen line (0-255) under the picture's last; what's below it sinks into a dark flat colour.
LAYERS = {
    "village": [("sky", 176, 1), ("mid", 214, 3), ("near", 224, 6)],
    "forest": [("sky", 176, 1), ("mid", 214, 3), ("near", 224, 6)],
    "cave": [("sky", 176, 1), ("mid", 214, 3), ("near", 224, 6)],
    "mountain": [("sky", 176, 1), ("far", 202, 2), ("near", 256, 5)],
    "city": [("sky", 176, 1), ("mid", 214, 3), ("near", 224, 6)],
    "ice": [("sky", 176, 1), ("mid", 214, 3), ("near", 224, 6)],
    "keep": [("sky", 176, 1), ("mid", 214, 3), ("near", 224, 6)],
}
KEYED = {("forest", "mid"), ("city", "mid")}     # these have a strip of sky of their own, cut off flat at the top


def flood(seed, may):
    """what of `may` hangs together with `seed` (across the ends too)"""
    on = seed & may
    while True:
        g = on.copy()
        g[1:] |= on[:-1]; g[:-1] |= on[1:]
        g |= np.roll(g, 1, 1) | np.roll(g, -1, 1)
        g &= may
        if (g == on).all():
            return on
        on = g


def drop_sky(theme, rgb, alpha):
    """Takes the picture's own strip of sky out of it, down to its skyline, so that the sky layer shows there."""
    H, W = alpha.shape
    none = alpha < 0.5
    if theme == "city":                         # the sunset's glow over purple roofs
        sky = (rgb[..., 0] > 176) & (rgb[..., 0] - rgb[..., 2] > 40) & (np.arange(H)[:, None] < 104)
        gone = flood(none, sky | none)
    else:                                       # the forest's: row by row what it is over the lake, where nothing stands before it
        foot = 125
        row = np.median(rgb[:, 256:284], 1)[:, None]
        sky = (np.abs(rgb - row).max(2) < 34) & ((rgb[..., 1] > 120) | (np.arange(H)[:, None] < 120)) & (np.arange(H)[:, None] < foot) & ~none
        seed = np.zeros_like(sky)
        seed[86:foot, 262:280] = True
        gone = flood(seed, sky) | none
        gone[116:foot, 250:300] |= rgb[116:foot, 250:300, 1] > 120      # the last of the glow, over the bridge
    # a lone pixel left hanging in it goes as well
    p = np.pad(gone, 1, mode="edge").astype(int)
    near = p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]
    gone |= near >= 4
    foot = np.zeros_like(gone)
    foot[-1] = True
    gone |= ~flood(foot, ~gone)                 # (and wisps of cloud: whatever does not stand on the ground)
    return np.where(gone, 0, alpha)


def layer_picture(theme, name):
    """(rgb, alpha) 480 x 160, its ends made to meet"""
    rgb, a = painted.load_rgba(os.path.join(ART, "backdrops", "painted", theme, name + ".png"))
    rgb, a = painted.resize_premul(rgb, a, LAYER_W, 160)
    if (theme, name) in KEYED:
        a = drop_sky(theme, rgb, (a > 0.5).astype(float))
    n = 14 if name != "sky" else 40
    t = 0.5 * (1 - (np.arange(n) + 0.5) / n)      # at the seam both sides are the mean of the two
    l, r = np.arange(n), LAYER_W - 1 - np.arange(n)
    if theme != "mountain" or name != "sky":
        L, R, la, ra = rgb[:, l].copy(), rgb[:, r].copy(), a[:, l].copy(), a[:, r].copy()
        for own, oth, oa, xa, at in ((L, R, la, ra, l), (R, L, ra, la, r)):
            wo, wx = oa * (1 - t), xa * t
            s = np.maximum(wo + wx, 1e-3)[..., None]
            rgb[:, at] = (own * wo[..., None] + oth * wx[..., None]) / s
            a[:, at] = wo + wx
    return rgb, a


FLAME_RAMP = [(74, 20, 8), (150, 30, 6), (214, 62, 8), (246, 120, 18), (255, 184, 52), (255, 232, 130), (255, 250, 214)]
# fires on the village's burning roofs: middle, foot, height, half width (in the picture)
FLAMES = [(31, 53, 17, 6), (45, 70, 18, 8), (142, 108, 26, 10), (192, 87, 19, 7), (360, 93, 27, 11), (437, 73, 27, 12), (201, 131, 11, 4),
          (314, 134, 13, 6)]


def flat_tail(rgb, a, lines):
    last, solid = rgb[-1], a[-1] > 0.5
    flat = np.median(last[solid], 0) * 0.45 if solid.any() else np.zeros(3)
    k = np.minimum(1, (np.arange(lines) + 1) / 8.0)[:, None, None]
    return np.concatenate([rgb, last[None] * (1 - k) + flat * k]), np.concatenate([a, np.ones((lines, a.shape[1]))])


def backdrop_job(theme):
    spec = LAYERS[theme]
    stack = []
    for i, (name, bottom, rate) in enumerate(spec):
        rgb, a = layer_picture(theme, name)
        if i == len(spec) - 1 and bottom < 256:
            rgb, a = flat_tail(rgb, a, 256 - bottom)
        stack.append([bottom - 160, rate, rgb, a > 0.5, None])
    if theme == "village":
        for s in stack[1:]:                     # the paintings' purple fringe round the branches
            v = s[2]
            v[..., 2] = np.where((v[..., 2] > v[..., 1] + 8) & (v[..., 0] < 100), v[..., 1], v[..., 2])
        village_fires(stack[1])
        fell_trees(stack[1], stack[2])
    # the back one ends where the front one begins: what still shows of it past there goes into the middle one's holes
    (y0, _, back, _, _), (y1, _, mid, m1, anim), (y2, _, _, m2, _) = stack
    y2 += int(np.nonzero(m2.any(1))[0][0])
    if y0 + len(back) > y2 and anim is None:
        n = y2 - y1
        hole = ~m1[n:y0 + len(back) - y1]
        mid[n:n + len(hole)][hole] = back[y2 - y0:][hole]
        m1[n:] = True
    # each layer from its first line with anything in it to where the ones in front hide it
    cut = []
    for i, (y, rate, rgb, m, anim) in enumerate(stack):
        end = min(y + len(m), 256)
        for y2, _, _, m2, _ in stack[i + 1:]:
            full = m2.all(1)
            k = len(full)
            while k and full[k - 1]:
                k -= 1
            if y2 + k <= end:                   # (it is solid from there to its foot, where the next one takes over)
                end = y2 + k
        top = max(y + int(np.nonzero(m.any(1))[0][0]), 20)      # (the view never goes above line 20)
        rows = -(-(end - top) // 16)
        if i == 0:
            top = end - rows * 16               # its tiles end where it does: three layers on a line would be a lot of the
                                                # 96 sprites the machine draws there
        cut.append((top, rows))
    tiles, where = [], []
    for (y, rate, rgb, m, anim), (top, rows) in zip(stack, cut):
        n0 = len(tiles)
        if anim is None:
            tiles += A.cut(rgb, m, 0, top - y, LAYER_W // 16, rows)
            where.append((n0, 1))
        else:
            each = [A.cut(r, k, 0, top - y, LAYER_W // 16, rows) for r, k in anim]
            for t in zip(*each):
                if all((p[0] == t[0][0]).all() and (p[1] == t[0][1]).all() for p in t):
                    tiles.append(t[0])
                else:
                    tiles.append((np.concatenate([p[0] for p in t]), np.concatenate([p[1] for p in t])))
            where.append((n0, 8))
    words, pal, idx = A.quantise(tiles, PAL_END - PAL_BACK, 3, rounds=8)
    layers = []
    for (n0, f), (y, rate, *_), (top, rows) in zip(where, stack, cut):
        ent = []
        for i in range(n0, n0 + LAYER_W // 16 * rows):
            t = idx[i]
            ent.append(([t[k:k + 256] for k in range(0, len(t), 256)] if len(t) > 256 else t, int(pal[i])))
        layers.append((top, rows, LAYER_W // 16, rate, ent))
    # behind everything: the last layer's foot, for a line no layer reaches
    return dict(layers=layers, words=words.tolist(), back=int(A.to_word(stack[-1][2][-1].mean(0))[0]))


def fell_trees(mid, near, ground=118):
    """What stands tall in the near layer goes over to the one behind it: three layers on a line leave too few sprites for the
    rest. Only the rubble stays, with a ragged edge."""
    solid, dy = near[3], near[0] - mid[0]
    yy = np.arange(len(solid))[:, None]
    rnd = np.random.default_rng(7)
    edge = np.zeros(LAYER_W, int)
    x, h = 0, 0
    while x < LAYER_W:                          # stones: a few columns wide, round on top
        w = int(rnd.integers(5, 15))
        h = int(rnd.integers(-2, 7))
        c = (np.arange(w) - (w - 1) / 2) / (w / 2)
        edge[x:x + w] = np.round(ground + h + 3 * c * c)[:LAYER_W - x]
        x += w
    ys, xs = np.nonzero(solid & (yy < 160 - dy) & (yy < ground + 14))
    for pic, m in [(mid[2], mid[3]), *mid[4]]:
        pic[ys + dy, xs], m[ys + dy, xs] = near[2][ys, xs], True
    keep = solid & (yy >= edge[None])
    foot = np.zeros_like(keep)
    foot[-1] = True
    near[3][:] = flood(foot, keep)
    y = near[3].argmax(0)
    near[2][y, np.arange(LAYER_W)] = near[2][y, np.arange(LAYER_W)] * 0.5 + np.array([70, 26, 14]) * 0.5     # the fires' light on their tops


def village_fires(layer):
    y, rate, rgb, m, _ = layer
    out = []
    ramp = np.array(FLAME_RAMP, float)
    sets = [(x, foot, h, w, flames.flame_frames(2 * w, h, 8, 300 + i)) for i, (x, foot, h, w) in enumerate(FLAMES)]
    for f in range(8):
        r, k = rgb.copy(), m.copy()
        for x, foot, h, w, fr in sets:
            q = flames.to_indices(fr[f], list(range(1, len(ramp) + 1)), dither=False)
            yy, xx = np.nonzero(q)
            px, py = (xx + x - w) % LAYER_W, yy + foot - h
            r[py, px] = ramp[q[yy, xx] - 1]
            k[py, px] = True
        out.append((r, k))
    layer[4] = out


# ---------------------------------------------------------------- full-screen pictures
def picture(rgb, slots):
    h, w = rgb.shape[:2]
    tiles = A.cut(np.asarray(rgb, np.float32), np.ones((h, w), bool), 0, 0, w // 16, h // 16)
    words, pal, idx = A.quantise(tiles, slots, 5, rounds=8)
    return dict(cols=w // 16, rows=h // 16, ent=[(t, int(p)) for t, p in zip(idx, pal)], words=words.tolist())


def cut_job(cid):
    if cid == cutscenes.TITLE_ID:
        im = cutscenes.title_panel()
    elif cid == "G01":
        im = cutscenes.crop_panel(Image.open(os.path.join(ART, "title", "G01.png")))
    else:
        im = cutscenes.crop_panel(Image.open(os.path.join(cutscenes.SRC, cid + ".png")))
    return picture(np.asarray(im, float), 200)


def title_job():
    """Kaela over the burning town, the whole screen high: the painting's empty sky carried on up for the logo, her head clear of it."""
    src = Image.open(os.path.join(ART, "title", "T03.png")).convert("RGB")
    w, h = 416, round(src.size[1] * 416 / src.size[0])
    im = np.asarray(src.resize((w, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2)), float)
    x0, up = 0, 224 - h + 2
    im = im[2:, x0:x0 + 320]
    sky = im[:1].mean(1, keepdims=True)
    k = np.linspace(0.55, 1, up)[:, None, None]
    top = np.broadcast_to(sky, (up, 320, 3)) * k
    blend = np.linspace(0, 1, 16)[:, None, None]
    im = im.copy()
    im[:16] = np.broadcast_to(sky, (16, 320, 3)) * (1 - blend) + im[:16] * blend
    return picture(np.concatenate([top, im])[:224], PAL_END - PAL_PICTURE)


def map_job():
    idx, pal24, info, marker = map_assets()
    pal = np.array([[c >> 16 & 255, c >> 8 & 255, c & 255] for c in pal24], float)
    return picture(pal[np.frombuffer(idx, np.uint8).reshape(256, 320)], PAL_END - PAL_PICTURE)


# ---------------------------------------------------------------- the jobs, and what they've done before
def cut_ids():
    out = []
    for s in CAMP["stages"]:
        out += s.get("cut", [])
    return out


def job_list():
    J = {}
    for i, sh in enumerate(SHEETS):
        if "mob" in sh:
            J[f"mob {sh['mob']} {sheet_npal(sh)}"] = (mob_sheet, (sh["mob"], sheet_offset(sh), sh["box"][0], cell_size(sh)[0], sheet_npal(sh)),
                                                      [f"mobs/{sh['mob']}.png", f"mobs/{sh['mob']}.json"])
    for t in SHOT_THEMES:                     # the bosses' shots
        sh = SHEETS[sheet_index(f"shots_{t}")]
        J[f"shots {t}"] = (mob_sheet, (f"shots_{t}", sheet_offset(sh), 12, cell_size(sh)[0], 1), [f"mobs/shots_{t}.png", f"mobs/shots_{t}.json"])
    J["shots"] = (shots_sheet, (), ["common/projectiles.png"])
    for k, p in enumerate(KAELA_SETS):
        J[f"kaela{k}"] = (kaela_sheet, (k,), [q for n in ("kaela", "kaela_wood", "kaela_dual") for q in (f"kaela/{n}.png", f"kaela/{n}_climb.png")])
    J["fire"] = (fire_sheets, (), ["fx/fireball.png", "fx/fx.png", "fx/fx.json"])
    for k in range(2):
        J[f"door{k}"] = (door_sheet, (k,), ["gates/src.png"])
    for t in THEMES:
        J[f"tiles {t}"] = (tiles_job, (t,), None)
        if t in LAYERS:
            J[f"weather {t}"] = (weather_sheet, (t,), ["backdrops/backdrops.json"])
            J[f"backdrop {t}"] = (backdrop_job, (t,), [f"backdrops/painted/{t}/{n}.png" for n, _, _ in LAYERS[t]])
    for k in ("digits", "words", "alpha"):
        J[k] = (big_sheet, (k,), [])
    J["logo"] = (logo_sheet, (), ["title/T02.png"])
    J["mapsheet"] = (map_sheet, (), ["map/path.json"])
    for c in [*cut_ids(), "G01"]:
        J[f"cut {c}"] = (cut_job, (c,), ["title/T01.png", "title/T02.png"] if c == cutscenes.TITLE_ID else
                         ["title/G01.png"] if c == "G01" else [f"cuts/{c}.png"])
    J["title"] = (title_job, (), ["title/T03.png"])
    J["map"] = (map_job, (), ["map/map.png", "map/path.json"])
    return J


def run(job):
    name, cache = job
    fn, args, files = job_list()[name]
    h = hashlib.sha1(repr((name, args)).encode())
    code = [os.path.join(HERE, "art_core.py"), os.path.abspath(__file__),
            *sorted(glob.glob(os.path.join(ROOT, "tools", "assets", "*.py")))]
    if fn is big_sheet:
        code.append(os.path.join(HERE, "art_text.py"))
    if files is None:                           # the level tiles: whatever build_assets reads for them
        files = [os.path.join("tiles", f) for f in sorted(os.listdir(os.path.join(ART, "tiles"))) if f.endswith(".png")]
        code += [p for p in sorted(glob.glob(os.path.join(ROOT, "levels", "*.*")) + glob.glob(os.path.join(ROOT, "levels", "rooms", "*")))]
    for f in code + [os.path.join(ART, f) for f in files]:
        h.update(open(f, "rb").read())
    path = os.path.join(cache, name.replace(" ", "_") + ".pkl")
    key = h.hexdigest()
    if os.path.exists(path):
        try:
            with open(path, "rb") as f:
                k, v = pickle.load(f)
            if k == key:
                return name, v
        except Exception:                       # a half-written one
            pass
    v = fn(*args)
    with open(path + f".{os.getpid()}", "wb") as f:
        pickle.dump((key, v), f)
    os.replace(path + f".{os.getpid()}", path)
    return name, v


# ---------------------------------------------------------------- putting it all together
class Out:
    def __init__(self):
        self.bank = A.Bank()
        self.map = []                           # ng_map
        self.at = {}
        self.colours = {}                       # palettes: their words -> the array's name
        self.c = ["/* generated by neogeo/tools/build_art.py */", '#include "gfx.h"']

    def array(self, ctype, name, v, per=16, static=False):
        self.c.append(("static " if static else "") + c_array(name, ctype, v, per))

    def entries(self, ent, base):
        out = []
        for t, p in ent:
            out += self.bank.entry(t, base + p if (np.asarray(t) > 0).any() else 0)
        return out

    def place(self, words):
        k = tuple(words)
        if k not in self.at:
            self.at[k] = len(self.map) // 2
            self.map += words
        return self.at[k]

    def words(self, name, words):
        """The array of these palettes (each once): its name."""
        key = json.dumps(words)
        if key not in self.colours:
            name = "pal_" + "".join(c if c.isalnum() else "_" for c in name)
            self.colours[key] = name
            self.array("u16", name, [f"0x{w:04x}" for p in words for w in p], 16, True)
        return self.colours[key]

    def picture(self, name, r):
        """A full-screen picture: its NgPicture."""
        self.array("u16", f"pm_{name}", self.entries(r["ent"], PAL_PICTURE), 20, True)
        return f"{{ {r['cols']}, {r['rows']}, {len(r['words'])}, pm_{name}, {self.words('pic_' + name, r['words'])} }}"


def do_jobs(cache):
    jobs = job_list()
    # the long ones first
    order = sorted(jobs, key=lambda n: (not n.startswith(("backdrop", "map", "title", "logo", "mob golem")), n))
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 0)) or None) as ex:
        return dict(ex.map(run, [(n, cache) for n in order]))


def mob_job(sh):
    return f"mob {sh['mob']} {sheet_npal(sh)}"


def region_slots(done):
    """{(sheet, region) or sheet: its first palette}: what moves in each region has its own from PAL_REGION on; the doors and
    the weather are at the same slots everywhere."""
    slot = {}
    for t in THEMES:
        at = PAL_REGION
        for k in range(2):
            slot[f"door{k}", t] = at
            at += len(done[f"door{k}"]["words"]) if t in LAYERS else 0
        slot["weather", t] = at
        at += 1
        for sh in SHEETS:
            if "mob" in sh and sh.get("theme") == t:
                slot[sh["name"]] = at
                at += len(done[mob_job(sh)]["words"])
        assert at <= PAL_TILES, f"{t}: {at - PAL_REGION} palettes for what moves, there are {PAL_TILES - PAL_REGION}"
    return slot


def all_sheets(done, slot):
    """Every sheet in the order of ng_sheets, (name, job result, palette slot): first those of SHEETS, then our own, whose
    places are in names (NSHEET_*) and weather (a region's, or -1)."""
    empty = dict(frames=[], words=[], box_w=0)
    sheets, names = [], {}
    for sh in SHEETS:
        n = sh["name"]
        sheets.append((n, done["shots"], PAL_SHOTS) if n == "projectiles"
                      else (n, done["shots " + sh["region"]], PAL_BOSS_SHOTS) if n.startswith("shots_")
                      else (n, done[mob_job(sh)], slot[n]) if "mob" in sh else (n, empty, 0))

    def add(define, res, pal):
        names[define] = len(sheets)
        sheets.append((define, res, pal))
    for k in range(3):
        add(f"NSHEET_KAELA{k}", done[f"kaela{k}"], PAL_KAELA)
    add("NSHEET_FIREBALL", done["fire"][0], PAL_FX)
    add("NSHEET_FX", done["fire"][1], PAL_FX)
    for k in range(2):
        add(f"NSHEET_DOOR{k}", done[f"door{k}"], slot[f"door{k}", THEMES[0]])
    weather = []
    for t in THEMES:
        weather.append(len(sheets) if t in LAYERS else -1)
        if t in LAYERS:
            assert slot["weather", t] == slot["weather", THEMES[0]]
            sheets.append((f"weather_{t}", done[f"weather {t}"], slot["weather", t]))
    for define, job in (("LOGO", "logo"), ("DIGITS", "digits"), ("WORDS", "words"), ("ALPHA", "alpha"), ("MAP", "mapsheet")):
        add("NSHEET_" + define, done[job], PAL_BIG)
    return sheets, names, weather


def region_palettes(done, slot):
    """What each region loads: [(slot, palettes, name)], by slot."""
    out = {}
    for t in THEMES:
        own = []
        if t in LAYERS:
            own += [(slot[f"door{k}", t], done[f"door{k}"]["words"], f"door{k}") for k in range(2)]
            own += [(slot["weather", t], done[f"weather {t}"]["words"], f"weather_{t}"),
                    (PAL_BACK, done[f"backdrop {t}"]["words"], f"back_{t}")]
        for sh in SHEETS:
            if sh["name"] == f"shots_{t}":
                own.append((PAL_BOSS_SHOTS, done[f"shots {t}"]["words"], sh["name"]))
            elif "mob" in sh and sh["theme"] == t:
                own.append((slot[sh["name"]], done[mob_job(sh)]["words"], sh["name"]))
        own.append((PAL_TILES, [done[f"tiles {t}"]["words"]], f"tiles_{t}"))
        out[t] = sorted(own, key=lambda e: e[0])
    return out


def write_sheets(O, sheets):
    rows, framed = [], {}
    for name, r, pal in sheets:
        if not r["frames"]:
            rows.append(f"  {{ 0, 0, 0, 0, 0, 0 }},   /* {name} */")
            continue
        fr = [f"{{{x},{y},{w},{h},{O.place(O.entries(ent, 0)) if ent else 0}}}" for x, y, w, h, ent in r["frames"]]
        key = tuple(fr)
        if key not in framed:
            framed[key] = "fr_" + name.replace("NSHEET_", "").lower()
            O.array("NgFrame", framed[key], fr, 6, True)
        col = O.words(name, r["words"])
        rows.append(f"  {{ {framed[key]}, {len(fr)}, {r['box_w'] if r['box_w'] < 256 else 0}, {pal}, {len(r['words'])}, {col} }},   /* {len(rows)} {name} */")
    O.c.append("const NgSheet ng_sheets[] = {\n" + "\n".join(rows) + "\n};")


def write_levels(O, done):
    """The regions' tiles, and what each cell of each room shows."""
    def entry(x):
        return "{0x%04x,0x%04x}" % tuple(O.bank.entry(x, PAL_TILES if (np.asarray(x) > 0).any() else 0))
    rows = ["{ " + ",".join(entry(x) for x in done[f"tiles {t}"]["tiles"]) + " }," for t in THEMES]
    O.c.append("const u16 ng_tile[NUM_THEMES][NG_TILES][2] = {\n" + "\n".join(rows) + "\n};")
    for i, name in enumerate(CAMP["levels"]):
        m, L, actors, coll, props = load_level(name)
        O.array("u8", f"cells_{i}", gfx_map(L["data"], L["width"], L["height"], coll, props.get("theme"), letters=props.get("letters")), 40, True)
    O.c.append("const u8 *const ng_level_gfx[] = { " + ", ".join(f"cells_{i}" for i in range(len(CAMP["levels"]))) + " };")


def write_backdrops(O, done):
    rows = []
    for t in THEMES:
        if t not in LAYERS:
            rows.append("  { 0, 0x8000, 0 },")
            continue
        r = done[f"backdrop {t}"]
        ls = []
        for k, (y, nr, nc, rate, ent) in enumerate(r["layers"]):
            O.array("u16", f"back_{t}_{k}", O.entries(ent, PAL_BACK), 24, True)
            ls.append(f"{{ {y}, {nr}, {nc}, {rate}, back_{t}_{k} }}")
        O.c.append(f"static const NgLayer layers_{t}[] = {{ " + ", ".join(ls) + " };")
        rows.append(f"  {{ {len(ls)}, 0x{r['back']:04x}, layers_{t} }},   /* {t} */")
    O.c.append("const NgBackdrop ng_backdrops[NUM_THEMES] = {\n" + "\n".join(rows) + "\n};")


def write_region_palettes(O, region_pals):
    rows = []
    for t in THEMES:
        parts = [f"{{ {s}, {len(w)}, {O.words(n, w)} }}" for s, w, n in region_pals[t]]
        O.c.append(f"static const NgPalettes pals_{t}[] = {{ " + ", ".join(parts) + " };")
        rows.append(f"  {{ {len(parts)}, pals_{t} }},")
    O.c.append("const NgRegionPal ng_region_pal[NUM_THEMES] = {\n" + "\n".join(rows) + "\n};")


def write_pictures(O, done):
    cuts = [O.picture(c, done[f"cut {c}"]) for c in cut_ids()]
    O.c.append("const NgPicture ng_cuts[] = {\n" + "\n".join(f"  {c},   /* {i} {n} */" for i, (c, n) in enumerate(zip(cuts, cut_ids()))) + "\n};")
    for name, key in (("title", "title"), ("map", "map"), ("over", "cut G01")):
        O.c.append(f"const NgPicture ng_pic_{name} = {O.picture(name, done[key])};")


def write_tables(O, route, weather):
    """The map's route, which sheet each region's enemies, bosses and shots are on, the effects' cells, the weather."""
    O.array("u16", "map_path", [v for xy in route["path"] for v in xy])
    O.array("short", "map_stops", route["stops"])
    O.array("short", "boss_sheet", [sheet_index(b) for b in BOSS_ORDER])
    for k, nm in enumerate(("walker_a_sheet", "walker_b_sheet", "flyer_sheet")):
        O.array("short", nm, enemy_sheet_table(THEMES, k))
    for ty, nm, v in zip(("short", "signed char"), ("shots_sheet", "shots_frame"), shot_tables(THEMES)):
        O.array(ty, nm, v)                      # shots_frame: [theme * NUM_SF + SF_*] (game.h), its place in the sheet or -1
    O.array("short", "npc_sheet", npc_sheet_table(THEMES))
    O.array("short", "shrine_sheet", [-1] + [sheet_index(n) for n in ("fireblade_altar", "scroll_shrine", "tome_shrine")])
    O.c.append(f"const short rock_chunk_sheet = {sheet_index('rock_chunks')};")
    with open(FX_JSON) as f:
        O.array("short", "fx_cells", [v for t in json.load(f) for v in t])
    O.array("short", "weather_sheet", weather)
    bj = load_backdrops()
    O.c.append("const Weather weather_cfg[NUM_THEMES] = {\n" + "\n".join(
        "  { %d, %d, %d, %d, %d, %d }," % tuple(bj.get(t, {}).get("weather", {}).get(k, 0) for k in ("vy", "vx", "sway", "rate", "h", "strips"))
        for t in THEMES) + "\n};")
    O.array("short", "weather_hash", WEATHER_HASH)
    O.array("signed char", "weather_sway", WEATHER_SWAY)


def main():
    out = [a for a in sys.argv[1:] if not a.startswith("-")][0]
    cache = os.path.join(out, "cache")
    os.makedirs(cache, exist_ok=True)
    done = do_jobs(cache)
    slot = region_slots(done)
    sheets, names, weather = all_sheets(done, slot)
    route = map_assets()[2]
    O = Out()
    write_sheets(O, sheets)
    write_levels(O, done)
    write_backdrops(O, done)
    write_region_palettes(O, region_palettes(done, slot))
    write_pictures(O, done)
    write_tables(O, route, weather)
    srom, fpal = T.srom(ROOT)
    O.c.append("const u16 ng_fix_pal[16][16] = {\n" + "\n".join(
        "  { " + ",".join(f"0x{w:04x}" for w in A.to_word(p)) + f" }},   /* {i} {T.FIX_PALS[i].lower()} */" for i, p in enumerate(fpal)) + "\n};")
    O.c.insert(2, c_array("ng_map", "u16", O.map, 24))
    c1, c2 = O.bank.roms()
    for f, d in (("c1.bin", c1), ("c2.bin", c2), ("s1.bin", srom)):
        with open(os.path.join(out, f), "wb") as fh:
            fh.write(d)
    with open(os.path.join(out, "gfx.h"), "w") as f:
        f.write(header(names, sheets, done, route, len(O.map)))
    with open(os.path.join(out, "gfx.c"), "w") as f:
        f.write("\n".join(c for c in O.c if c) + "\n")
    print(f"C ROM: {len(O.bank.tiles)} tiles, 2 x {len(c1) // 1024} KB; sprite map {len(O.map) * 2 // 1024} KB")
    if "--preview" in sys.argv:
        import art_preview
        art_preview.main(out)


def header(names, sheets, done, info, nmap):
    d = "\n".join(f"#define {k} {v}" for k, v in names.items())
    fx = "\n".join(f"#define NFIX_{k} 0x{v:03x}" + (f"   /* {T.FIX_NOTES[k]} */" if k in T.FIX_NOTES else "") for k, v in T.FIX.items())
    fp = "\n".join(f"#define NPAL_{k} {i}" for i, k in enumerate(T.FIX_PALS) if not k.startswith("SPARE"))
    wd = "\n".join(f"#define NWORD_{''.join(c if c.isalpha() else '_' for c in w).strip('_')} {i}" for i, w in enumerate(WORDS))
    lw, lh = done["logo"]["size"]
    return f"""/* generated by neogeo/tools/build_art.py: the Neo Geo version's pictures, palettes and tables */
#ifndef GFX_H
#define GFX_H
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;

/* A sprite map entry is two words, as SCB1 takes them: the tile's low 16 bits, then
 * palette << 8 | tile bits 16-19 << 4 | 8 (8-frame autoanimation) | 4 (4-frame) | 2 (upside down) | 1 (mirrored).
 * In ng_map (frames) the palette counts from the sheet's `pal`; everywhere else it is the slot itself. */
typedef struct {{ short x, y; u8 w, h; u32 map; }} NgFrame;     /* its top left from the hit box's, facing right; columns and rows of
                                                               tiles; the first of its entries in ng_map (ng_map + map * 2), column
                                                               by column */
typedef struct {{ const NgFrame *f; u8 n, box_w, pal, npal; const u16 *colours; }} NgSheet;   /* facing left: x = box_w - f.x - f.w * 16, each
                                                               column from the other side with bit 0 of its attributes flipped */
extern const u16 ng_map[];                  /* {nmap} words */
extern const NgSheet ng_sheets[];           /* first those of tools/assets/sheets.py SHEETS, then: */
#define NUM_NSHEETS {len(sheets)}
#define NSHEET_PROJECTILES {sheet_index("projectiles")}
{d}
/* Kaela: frames KF_*; y is from her box's BOTTOM (b.y + b.h). Climb frames (KF_CLIMB_FRAME): from (ledge_x, ledge_y), box_w 1.
 * Fireball: from the shot's box. FX: from the effect's middle; cells as fx_cells. Doors: from Level.gate_x, gate_y.
 * Logo: {lw}x{lh}. Digits: 0-9, 32x48. Words: x from their middle, 32 high. Alpha: NG_ALPHA_CHARS, 16x24 each. */
#define KAELA_CLIMB_BOX_W 1
#define NG_LOGO_W {lw}
#define NG_LOGO_H {lh}
#define NG_ALPHA_CHARS "{ALPHA}"
{wd}
enum {{ NMAP_VISITED, NMAP_CUR, NMAP_CUR_BRIGHT, NMAP_FUTURE, NMAP_DOT, NMAP_TRAIL }};     /* NSHEET_MAP: markers and dots, from the point */

/* palette slots */
#define PAL_KAELA {PAL_KAELA}
#define PAL_FX {PAL_FX}
#define PAL_SHOTS {PAL_SHOTS}
#define PAL_BIG {PAL_BIG}
#define PAL_REGION {PAL_REGION}
#define PAL_TILES {PAL_TILES}
#define PAL_BACK {PAL_BACK}
#define PAL_PICTURE {PAL_PICTURE}

#define NUM_THEMES {len(THEMES)}
#define NG_TILES {TILE_POSITIONS + 1}
extern const u16 ng_tile[NUM_THEMES][NG_TILES][2];      /* a level cell's entry; flames and the wall of fire animate by themselves (4 frames) */
extern const u8 *const ng_level_gfx[];                  /* per level: w * h cells */

typedef struct {{ short y; u8 rows, cols, rate; const u16 *map; }} NgLayer;   /* screen line of its top (0-255); its period in tiles; 1/16ths
                                                                            of the camera; entries column by column */
typedef struct {{ u8 n; u16 back_colour; const NgLayer *l; }} NgBackdrop;     /* back to front */
extern const NgBackdrop ng_backdrops[NUM_THEMES];

typedef struct {{ u8 slot, count; const u16 *colours; }} NgPalettes;          /* count palettes of 16 words from slot on */
typedef struct {{ u8 n; const NgPalettes *p; }} NgRegionPal;
extern const NgRegionPal ng_region_pal[NUM_THEMES];     /* everything a region shows but Kaela, the fire and the shots */

typedef struct {{ u8 cols, rows, npal; const u16 *map; const u16 *colours; }} NgPicture;   /* palettes from PAL_PICTURE on */
extern const NgPicture ng_cuts[];                       /* as level_data.c's cut_names (stage_cut) */
extern const NgPicture ng_pic_title, ng_pic_map, ng_pic_over;    /* 320x224 without the logo; 320x256; 320x160 */
#define MAP_PATH_LEN {len(info["path"])}
#define MAP_NUM_STOPS {len(info["stops"])}
extern const u16 map_path[];                            /* x, y pairs */
extern const short map_stops[];

extern const short boss_sheet[], walker_a_sheet[], walker_b_sheet[], flyer_sheet[], npc_sheet[], shrine_sheet[], shots_sheet[], rock_chunk_sheet;
extern const signed char shots_frame[];
extern const short fx_cells[];                          /* per FX_*: first cell, count, height */
typedef struct {{ short vy, vx, sway, rate, h, strips; }} Weather;
extern const Weather weather_cfg[];
extern const short weather_sheet[];                     /* per theme: its sheet, two frames (even and odd strips); -1 none */
extern const short weather_hash[64];
extern const signed char weather_sway[32];

/* The fix layer. Text: 8x16 letters at NFIX_TEXT_TOP + c over NFIX_TEXT_BOTTOM + c, or 8x8 ones at c itself (32-126); colour 1 the
 * letter, 2 its shadow. */
#define NFIX_TEXT_TOP 0x{T.FIX_TEXT_TOP:03x}
#define NFIX_TEXT_BOTTOM 0x{T.FIX_TEXT_BOTTOM:03x}
{fx}
{fp}
extern const u16 ng_fix_pal[16][16];
#endif
"""


if __name__ == "__main__":
    main()
