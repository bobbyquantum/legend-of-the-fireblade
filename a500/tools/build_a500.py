#!/usr/bin/env python3
"""The A500 version's art, made from the same sources as the A1200's (tools/assets/build_assets.py, whose level and sound data
it uses as they are). An A500 shows 7 + 7 colours on two playfields and 15 on sprites, out of 4096, so:

  - each region's tiles, enemies and boss (4 bitplanes on the A1200) are brought down to 7 colours, chosen for that
    region from everything it shows;
  - the backdrop gets 7 colours too, but the copper changes them on the way down the screen: every strip of a few lines
    has its own (backdrops only scroll sideways, so a line keeps its colours);
  - the sky behind it is a 12-bit gradient, dithered between lines;
  - Kaela keeps her 15 colours: each frame is cut into 16 px wide pieces for the 8 sprites (kaela_pieces).

Usage: build_a500.py OUTDIR    writes gfx500.c, gfx500.h and the disk's files (*.bin)
"""
import json, os, struct, sys
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.art.dither import BAYER
from tools.assets.amiga_art import pack_file
from tools.assets.backdrops import band_palettes, load_backdrops, sky24
from tools.assets.campaign import GATE_NAMES, load_campaign, load_level
from tools.assets.encode import amiga_rgb, c_array, deflate, hex12, rgb24
from tools.assets.kaela import FB_FRAMES, FB_PNG, FB_W, FX_JSON, FX_PNG, KAELA_CELL_H, KAELA_SETS, kaela_cells
from tools.assets.paths import ART, BACKDROPS, COMMON
from tools.assets.sheets import (
    BOSS_ART, BOSS_ORDER, ENEMY_SHEETS, SHEETS, cell_size, enemy_sheet_table, npc_sheet_table, sheet_image,
    sheet_index, sheet_offset, shot_tables)
from tools.assets.tiles import GATE_KIT, GATE_KIT_N, TILE_POSITIONS, gfx_map, theme_tiles

FIRST_LINE = 16                 # the playfield starts under the HUD
STRIP = 8                       # lines sharing the backdrop's 7 colours
LUMA = np.sqrt(np.array([3.0, 6.0, 1.6]))


def rgb(v):
    return np.array([v >> 16 & 255, v >> 8 & 255, v & 255], float)


def snap(p):
    """To the nearest of the OCS chips' 4096 colours."""
    return np.clip(np.round(np.asarray(p, float) / 17), 0, 15) * 17


def rgb12(p):
    r, g, b = (int(round(v / 17)) for v in p)
    return r << 8 | g << 4 | b


def nearest(px, pal):
    return (((px[:, None] - pal[None]) * LUMA) ** 2).sum(2).argmin(1)


def pick_colours(px, weight, k, start=None, tries=6, rounds=25, pinned=()):
    """k colours for the weighted pixels (k-means, from the best of a few starts), as 12-bit ones. With `start` (the
    strip above's colours) that is one of the starts, so that neighbouring strips tend to share. `pinned` colours are
    among the k whatever the pixels say."""
    u, inv = np.unique(px, axis=0, return_inverse=True)
    w = np.bincount(inv.ravel(), weight)
    if len(u) <= k:
        return snap(np.concatenate([u, np.repeat(u[-1:], k - len(u), 0)]))
    x = u * LUMA
    rng = np.random.default_rng(1)
    best = None
    for t in range(tries):
        if t == 0 and start is not None:
            c = start * LUMA
        else:
            c = [p * LUMA for p in pinned] or [x[rng.choice(len(x), p=w / w.sum())]]
            while len(c) < k:
                d = np.min([((x - q) ** 2).sum(1) for q in c], 0) * w
                c.append(x[rng.choice(len(x), p=d / d.sum())])
        c = np.array(c, float)
        for _ in range(rounds):
            a = ((x[:, None] - c[None]) ** 2).sum(2).argmin(1)
            for j in range(len(pinned), k):
                m = a == j
                if m.any():
                    c[j] = (x[m] * w[m, None]).sum(0) / w[m].sum()
        s = snap(c / LUMA)
        e = ((((x[:, None] - (s * LUMA)[None]) ** 2).sum(2).min(1)) * w).sum()
        if best is None or e < best[0]:
            best = (e, s)
    return best[1]


def reduce_to(rgbim, pal, spread=0.0):
    """Each pixel's nearest colour in pal, after an ordered dither of `spread` (in 0-255 steps)."""
    h, w = rgbim.shape[:2]
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None] * spread
    return nearest((rgbim + t).reshape(-1, 3), pal).reshape(h, w)


def nibbles(a):
    """Rows of pixels, two a byte: packs smaller than bitplanes; the game turns it into planes."""
    a = a.astype(np.uint8)
    return ((a[:, 0::2] << 4) | a[:, 1::2]).tobytes()


# ---- a region's front playfield ----
def theme_sheets(theme):
    """The bob sheets a region uses: (index in SHEETS, sheet)."""
    out = []
    for i, sh in enumerate(SHEETS):
        n = sh["name"]
        if n == "projectiles" or n in ENEMY_SHEETS.get(theme, ()) or (n in BOSS_ART and BOSS_ART[n][1] == theme) \
                or sh.get("region") == theme or n == f"villagers_{theme}":
            out.append((i, sh))
    return out


# what the 7 colours are picked from: how much each kind of picture counts
WEIGHTS = {"tiles": 1.0, "mob": 0.45, "boss": 0.7, "npc": 0.2, "projectiles": 0.25, "shots": 0.35, "other": 0.12}
# colours a region can't be itself without, though they cover too little to be picked
PINNED = {"forest": ["#682", "#d32"], "mountain": ["#579", "#9bb"], "keep": ["#412", "#111"]}


def front_colours(theme, camp, tiles, used, sheets, fire):
    pal15 = np.array([rgb(rgb24(c)) for c in camp["themes"][theme]["palette"]])
    weight = np.zeros(16)

    def add(counts, share):
        counts = counts.astype(float)
        counts[0] = 0
        if counts.sum():
            counts /= counts.sum()
            weight[:] += (counts * 0.75 + np.sqrt(counts) / np.sqrt(counts).sum() * 0.25) * share
    cols = tiles.shape[1] // 16
    c = np.zeros(16)
    for t, n in used.items():
        c += np.bincount((tiles[t // cols * 16:t // cols * 16 + 16, t % cols * 16:t % cols * 16 + 16] & 15).ravel(), minlength=16) * n
    add(c, WEIGHTS["tiles"])
    for i, sh, im in sheets:
        kind = "projectiles" if sh["name"] == "projectiles" else "boss" if sh["name"] in BOSS_ART else \
            "npc" if sh["name"].startswith("villagers") else "mob" if sh["name"] in ENEMY_SHEETS.get(theme, ()) else \
            "shots" if sh["name"].startswith("shots_") else "other"
        add(np.bincount((im & 15).ravel(), minlength=16), WEIGHTS[kind])
    px, w = [pal15[1:]], [weight[1:]]
    f = fire.reshape(-1, 3)
    px.append(f)
    w.append(np.full(len(f), 0.12 / len(f)))
    pinned = [np.array([int(d, 16) * 17 for d in c[1:]], float) for c in PINNED.get(theme, ())]
    return pal15, np.concatenate([[np.zeros(3)], pick_colours(np.concatenate(px), np.concatenate(w) + 1e-9, 7, pinned=pinned)])


def bob_frames(ims):
    """Frames (arrays of 0-7) each cut to what it uses: (chunky bytes, [x, y, words, height] each)."""
    data, info = bytearray(), []
    for a in ims:
        ys, xs = np.nonzero(a.any(1))[0], np.nonzero(a.any(0))[0]
        if not len(ys):
            info.append([0, 0, 0, 0])
            continue
        x, y, h = int(xs[0]), int(ys[0]), int(ys[-1] - ys[0] + 1)
        words = (int(xs[-1]) - x + 16) // 16
        cut = np.zeros((h, words * 16), np.uint8)
        part = a[y:y + h, x:x + words * 16]
        cut[:, :part.shape[1]] = part
        data += nibbles(cut)
        info.append([x, y, words, h])
    return bytes(data), info


# ---- the backdrop ----
def sky_moves(theme, bd, camp):
    """The copper's changes of the sky's colour, dithered between lines a 12-bit step apart."""
    sky = [rgb(c) for c in sky24(camp, bd, theme)]
    moves, prev = [], None
    for y in range(FIRST_LINE, 256):
        k = (y - 14) / 2
        lo = min(int(k), len(sky) - 1)
        hi = min(lo + 1, len(sky) - 1)
        c = sky[lo] + (sky[hi] - sky[lo]) * (k - int(k))
        c = rgb12(np.clip(np.floor(c / 17 + (0.25 if y & 1 else 0.75)), 0, 15) * 17)
        if c != prev:
            moves.append((y, 0, c))
            prev = c
    return moves


def flame_rects(b, theme):
    """The backdrop's flames: (their picture, [(x, y, words, height, phase, their first row in it)], how many frames)."""
    fl = b.get("flames")
    if not fl:
        return None, [], 0
    rects, y = [], 0
    for x0, y0, words, h, phase in fl["rects"]:
        rects.append((x0, y0, words, h, phase, y))
        y += h * fl["frames"]
    return np.array(Image.open(os.path.join(BACKDROPS, theme + "_flames.png")), np.uint8), rects, fl["frames"]


def load_registers(pal, have, y):
    """Puts a strip's colours into the registers that already hold them, or nearly: the copper's moves for the rest.
    `have`, the seven registers' colours, is brought up to date."""
    moves = []
    free, left = set(range(7)), list(range(len(pal)))
    d = np.abs(pal[:, None] - have[None]).sum(2)
    for i, r in sorted(((i, r) for i in range(len(pal)) for r in range(7)), key=lambda t: d[t]):
        if i in left and r in free:
            left.remove(i)
            free.discard(r)
            if d[i, r] > 17:
                moves.append((y, 9 + r, rgb12(pal[i])))
                have[r] = pal[i]
    return moves


def strip_pixels(px, y, pal, have):
    """Rows from line y on, of a picture whose colours are pal, in the registers' seven (1-7; 0 stays see-through)."""
    t = np.tile(BAYER, (3, 97))[[(y + k) % 4 for k in range(px.shape[0])], :px.shape[1], None] * 20
    q = nearest((pal[px] + t).reshape(-1, 3), np.where(have < 0, 1e6, have)).reshape(px.shape) + 1
    return np.where(px > 0, q, 0)


def backdrop(theme, bd, camp):
    """The backdrop in 7 colours a strip: (384x240 array of 0-7, copper colours [(line, register, colour)], bands, flames)."""
    moves = sky_moves(theme, bd, camp)
    b = bd.get(theme)
    if not b:
        return None, moves, [[FIRST_LINE, 0]], []
    im = np.array(Image.open(os.path.join(BACKDROPS, theme + ".png")), np.uint8)
    pals = band_palettes(bd, theme)
    bands = [[max(x[0], FIRST_LINE), x[1]] for x in b["bands"]]
    flame_src, rects, frames = flame_rects(b, theme)
    out = np.zeros((240, 384), np.uint8)
    flame_out = np.zeros_like(flame_src) if rects else None
    have = np.full((7, 3), -1000.0)
    y = FIRST_LINE
    while y < 256:
        bi = max(i for i, x in enumerate(bands) if x[0] <= y)
        end = min(256, (y // STRIP + 1) * STRIP, *[x[0] for x in bands if x[0] > y] or [256])
        P = np.array([rgb(c) for c in pals[bi]])
        rows = im[y:end]
        px = P[rows[rows > 0]]
        wt = np.ones(len(px))
        parts = []
        for x0, y0, words, h, phase, sy in rects:      # the flames' pictures in these lines
            a, e = max(y, y0), min(end, y0 + h)
            for f in range(frames) if a < e else ():
                at = sy + f * h + a - y0
                p = flame_src[at:at + e - a, :words * 16]
                parts.append((at, a, p))
                q = P[p[p > 0]]
                px = np.concatenate([px, q]) if len(px) else q
                wt = np.concatenate([wt, np.full(len(q), 0.6)])
        if len(px):
            n = min(7, len(np.unique(px, axis=0)))
            pal = pick_colours(px, wt, n, start=have[:n] if have.min() >= 0 and n == 7 else None, tries=4, rounds=12)
            moves += load_registers(np.unique(pal, axis=0), have, y)
            out[y - FIRST_LINE:end - FIRST_LINE] = strip_pixels(rows, y, P, have)
            for at, a, p in parts:
                flame_out[at:at + p.shape[0], :p.shape[1]] = strip_pixels(p, a, P, have)
        y = end
    flames = [(x0, y0, words, h, phase, flame_out[sy:sy + h * frames, :words * 16]) for x0, y0, words, h, phase, sy in rects]
    moves.sort(key=lambda m: (m[0], m[1] == 0))
    return out, moves, bands, flames


# ---- Kaela ----
def cover_rows(a, r0, r1):
    """The 4 or fewer 16 px columns that show most of rows r0..r1: (pixels missed, [x])."""
    n = a[r0:r1].sum(0)
    w = len(n)
    cs = np.concatenate([[0], np.cumsum(n)])
    # from the right: best[x][k] = pixels shown of columns x.. with k pieces
    f = np.zeros((5, w + 17), int)
    pick = np.zeros((5, w + 17), bool)
    for k in range(1, 5):
        for x in range(w - 1, -1, -1):
            take = cs[min(w, x + 16)] - cs[x] + f[k - 1][x + 16]
            f[k][x] = max(f[k][x + 1], take)
            pick[k][x] = take > f[k][x + 1]
    xs, x, k = [], 0, 4
    while x < w and k:
        if f[k][x] == 0:
            break
        if pick[k][x]:
            xs.append(x)
            x += 16
            k -= 1
        else:
            x += 1
    return int(cs[-1] - f[4][0]), xs


def kaela_pieces(fr):
    """A frame (rows of 0-15) cut for four pairs of attached sprites, 15 colours: [(pair, x, y, h)]. A pair can be used
    again further down (a line's gap to load its new place), so a slash wider than the 64 px of all four side by side
    is cut across into rows with columns of their own. Returns the pieces and the pixels lost."""
    a = (np.array(fr) > 0).astype(int)
    ys = np.nonzero(a.any(1))[0]
    if not len(ys):
        return [], 0
    top, bot = int(ys[0]), int(ys[-1]) + 1
    miss, xs = cover_rows(a, top, bot)
    cuts = [(top, bot, xs)]
    if miss:                                    # one or two cuts across, where it loses least
        rows = list(range(top, bot + 1, 3))
        if rows[-1] != bot:
            rows[-1] = bot
        cost = {}
        for i, r0 in enumerate(rows):
            for r1 in rows[i + 1:]:
                cost[r0, r1] = cover_rows(a, r0, r1)
        gap = {r: int(a[r - 1].sum()) for r in rows[1:]}
        best = (miss, cuts)
        for r in rows[1:-1]:
            m = cost[top, r][0] + cost[r, bot][0] + gap[r]
            if m < best[0]:
                best = (m, [(top, r - 1, cost[top, r][1]), (r, bot, cost[r, bot][1])])
            for s in rows[1:-1]:
                if s > r:
                    m = cost[top, r][0] + cost[r, s][0] + cost[s, bot][0] + gap[r] + gap[s]
                    if m < best[0]:
                        best = (m, [(top, r - 1, cost[top, r][1]), (r, s - 1, cost[r, s][1]), (s, bot, cost[s, bot][1])])
        miss, cuts = best
    out = []
    seen = np.zeros_like(a)
    for r0, r1, xs in cuts:
        for pair, x in enumerate(xs):
            cell = a[r0:r1, x:x + 16] * (1 - seen[r0:r1, x:x + 16])
            yy = np.nonzero(cell.any(1))[0]
            if len(yy):
                out.append((pair, x, r0 + int(yy[0]), int(yy[-1] - yy[0]) + 1))
                seen[r0 + yy[0]:r0 + yy[-1] + 1, x:x + 16] = 1
    return out, int((a * (1 - seen)).sum())


def word(px):
    v = 0
    for p in px:
        v = v << 1 | int(p)
    return v


def kaela_set(path):
    """A sword's frames as sprite lists, ready for the hardware but for their places on the screen: per frame a block of
    8 lists (each piece: 2 control words, left 0, and 2 words a line; 2 zero words end it), the lists' offsets and the
    pieces' table. Facing left the game reverses every word's bits. Rows: (offset, bytes, first piece, pieces, 8 list
    offsets) per frame, (x, y, h, offset of the even sprite's control words, of the odd one's) per piece."""
    blob, frames, pieces, lost = bytearray(), [], [], 0
    for fr in kaela_cells(path):
        ps, miss = kaela_pieces(fr)
        lost += miss
        fr = np.array(fr)
        used = np.zeros_like(fr)
        start = len(blob)
        first, lists = len(pieces), []
        ctl = {}
        cells = {}
        for p in ps:
            pair, x, y, h = p
            c = np.zeros((h, 16), int)
            part = fr[y:y + h, x:x + 16] * (1 - used[y:y + h, x:x + 16])
            c[:, :part.shape[1]] = part
            used[y:y + h, x:x + 16] = 1
            cells[p] = c
        for spr in range(8):
            lists.append(len(blob) - start)
            for p in ps:
                if p[0] != spr >> 1:
                    continue
                ctl.setdefault(p, []).append(len(blob) - start)
                blob += bytes(4)
                for row in cells[p]:
                    for plane in (0, 1):
                        blob += struct.pack(">H", word(row >> (plane + 2 * (spr & 1)) & 1))
            blob += bytes(4)
        for p in ps:
            pieces.append([p[1], p[2], p[3], *ctl[p]])
        frames.append([start, len(blob) - start, first, len(ps), *lists])
    return bytes(blob), frames, pieces, lost


# ---- everything ----
PK_TILES, PK_BACKDROP, PK_FLAMES, PK_SHEET, PK_DOOR = range(5)
SH_FIREBALL, SH_FX = 60, 61              # after SHEETS: sheets of our own: Kaela's fireball and the combat effects (sprites on the A1200)


class Out:
    """gfx500.c, a table at a time."""

    def __init__(self):
        self.c = ["/* generated by a500/tools/build_a500.py */", '#include "gfx500.h"']

    def array(self, name, ctype, values, *per_line):
        self.c.append(c_array(name, ctype, values, *per_line))

    def structs(self, name, ctype, rows, per_line):
        self.array(name, ctype, ["{%s}" % ",".join(map(str, r)) for r in rows], per_line)


def indexed_art(path):
    """A picture of Kaela's fire: (its colours 0-15, its pixels)."""
    im = Image.open(path)
    return np.array(im.getpalette()[:48], float).reshape(16, 3), np.array(im) & 15


def rooms_use(camp):
    """What each region's rooms draw: {region: {tile: how often}}, {region: its doors (1, 2)}."""
    used, doors = ({t: kind() for t in camp["theme_order"]} for kind in (dict, set))
    for name in camp["levels"]:
        m, tl, actors, coll, props = load_level(name)
        t = props.get("theme", "forest")
        for g in gfx_map(tl["data"], tl["width"], tl["height"], coll, t, letters=props.get("letters")):
            if g:
                used[t][g - 1] = used[t].get(g - 1, 0) + 1
        if int(props.get("gate", 0)):
            doors[t].add(int(props["gate"]))
    return used, doors


def tile_bytes(q, used):
    """The region's tiles: 0 empty, then the sheet's (q); the unused ones blank."""
    cols = q.shape[1] // 16
    raw = bytearray(128)
    for t in range(TILE_POSITIONS):
        ox, oy = t % cols * 16, t // cols * 16
        if GATE_KIT + 12 <= t < GATE_KIT + GATE_KIT_N:          # the wall of fire: four pictures for each
            on = t - (t - GATE_KIT) % 4 in used
        elif 48 <= t <= 50:                                     # the torch's other pictures
            on = 14 in used
        else:
            on = t in used
        raw += nibbles(q[oy:oy + 16, ox:ox + 16]) if on and oy < q.shape[0] else bytes(128)
    return bytes(raw)


def region_bobs(sheets, look, fire, fx, fxinfo, pal):
    """The region's bobs in its 7 colours, as {sheet: (cell width, offset, frames, bytes)}: its own sheets, then Kaela's
    fireball and the effects, which have colours of their own."""
    out = {}
    for i, sh, im in sheets:
        cw, ch = cell_size(sh)
        a = look(im & 15, 0)
        data, info = bob_frames([a[:, k * cw:(k + 1) * cw] for k in range(im.shape[1] // cw)])
        out[i] = (cw, *sheet_offset(sh), info, data)

    def own(art):
        colours, px = art
        return np.where(px > 0, reduce_to(colours[px], pal[1:]) + 1, 0)
    q = own(fire)
    data, info = bob_frames([q[:, k * FB_W:(k + 1) * FB_W] for k in range(FB_FRAMES)])
    out[SH_FIREBALL] = (FB_W, 0, 0, info, data)
    q = own(fx)
    hs = {c: h for f, n, h in fxinfo for c in range(f, f + n)}
    data, info = bob_frames([q[:hs[c], c * 32:(c + 1) * 32] for c in range(q.shape[1] // 32)])
    out[SH_FX] = (32, 0, 0, info, data)
    return out


def build_regions(out, O, camp, fxinfo):
    """A file for each region (its tiles, bobs, doors, backdrop) and the tables that say what is in them. Returns how many
    rows the sheets' table has and the most bytes a region's flames take."""
    bd, themes = load_backdrops(), camp["theme_order"]
    used, doors = rooms_use(camp)
    fire, fx = indexed_art(FB_PNG), indexed_art(FX_PNG)
    fire_pixels = fire[0][fire[1][fire[1] > 0]]
    fronts, sheet_rows, frame_rows, cmoves, cfirst, bandrows, flamerows, nflames, flame_bytes = [], [], [], [], [0], [], [], [], []
    for theme in themes:
        tim = np.array(theme_tiles(theme), np.uint8) & 15
        sheets = [(i, sh, np.array(sheet_image(sh), np.uint8)) for i, sh in theme_sheets(theme)]
        pal15, pal = front_colours(theme, camp, tim, used[theme], sheets, fire_pixels)
        fronts += [rgb12(c) for c in pal]

        def look(a, spread):
            return np.where(a > 0, reduce_to(pal15[a], pal[1:], spread) + 1, 0)
        entries, bobs = [], {}
        if used[theme]:
            entries.append((PK_TILES, 0, tile_bytes(look(tim, 14), used[theme])))
            bobs = region_bobs(sheets, look, fire, fx, fxinfo, pal)
        for i, (cw, ox, oy, info, data) in bobs.items():
            entries.append((PK_SHEET, i, data))
            sheet_rows.append([themes.index(theme), i, cw, ox, oy, len(info), len(frame_rows)])
            frame_rows += info
        for k in sorted(doors[theme]):
            a = np.array(Image.open(gate_png(GATE_NAMES[k - 1])), np.uint8) & 15
            entries.append((PK_DOOR, k - 1, nibbles(look(a, 0))))
        back, moves, bands, flames = backdrop(theme, bd, camp)
        cmoves += moves
        cfirst.append(len(cmoves))
        assert len(bands) <= 8, theme
        bandrows += [v for x in bands for v in x] + [0, 0] * (8 - len(bands))
        if back is not None:
            entries.append((PK_BACKDROP, 0, nibbles(back)))
        flamerows += [v for f in flames for v in f[:5]] + [0] * (40 - 5 * len(flames))
        nflames.append(len(flames))
        data = b"".join(nibbles(f[5]) for f in flames)
        flame_bytes.append(len(data) // 4 * 3)
        if flames:
            entries.append((PK_FLAMES, 0, data))
        path = os.path.join(out, f"r_{theme}.bin")
        with open(path, "wb") as f:
            f.write(pack_file(entries))
        print(f"{theme}: file {os.path.getsize(path)}, copper moves {len(moves)}, sheets " + ", ".join(
            f"{SHEETS[i]['name'] if i < SH_FIREBALL else i}:{sum(w * 2 * h * 6 * 2 for x, y, w, h in b[3])}" for i, b in bobs.items()))
    O.array("front_colours", "unsigned short", fronts, 8)
    O.structs("sheet_rows", "SheetRow", sheet_rows, 4)
    O.structs("frame_rows", "FrameRow", frame_rows, 8)
    O.array("copper_moves", "CopperMove", ["{%d,%d,0x%03x}" % m for m in cmoves], 8)
    O.array("copper_first", "short", cfirst)
    O.array("band_rows", "short", bandrows)
    O.array("flame_rects", "short", flamerows, 40)
    O.array("flame_count", "unsigned char", nflames)
    O.array("flame_bytes", "unsigned short", flame_bytes)
    return len(sheet_rows), max(flame_bytes)


def gate_png(name):
    return os.path.join(ART, "gates", name + ".png")


def build_kaela(out, O):
    """A file for each sword. Returns the most bytes a frame takes, and a set."""
    colours, rows, pieces, sizes, biggest = [], [], [], [], 0
    for k, path in enumerate(KAELA_SETS):
        blob, frames, own, lost = kaela_set(path)
        with open(os.path.join(out, f"kaela{k}.bin"), "wb") as f:
            f.write(deflate(blob))
        rows += [[r[0], r[1], r[2] + len(pieces), *r[3:]] for r in frames]
        pieces += own
        biggest = max(biggest, max(r[1] for r in frames))
        sizes.append(len(blob))
        pal = Image.open(path).getpalette()
        colours += [amiga_rgb(pal[i * 3:i * 3 + 3]) for i in range(16)]
        print(f"kaela{k}: {len(blob)} bytes a side, biggest frame {biggest}, {lost} pixels lost, most pieces {max(r[3] for r in frames)}")
    O.array("kaela_colours", "unsigned short", colours)
    O.array("kaela_frames", "KaelaFrame", ["{%d,%d,%d,%d,{%s}}" % (*r[:4], ",".join(map(str, r[4:]))) for r in rows], 4)
    O.structs("kaela_pieces", "KaelaPiece", pieces, 8)
    O.array("kaela_bytes", "unsigned long", sizes)
    return biggest, max(sizes)


def sheet_tables(O, camp):
    """Which sheet each region's enemies, bosses and shots are on."""
    themes = camp["theme_order"]
    O.array("boss_sheet", "short", [sheet_index(b) for b in BOSS_ORDER])
    for k, nm in enumerate(("walker_a_sheet", "walker_b_sheet", "flyer_sheet")):
        O.array(nm, "short", enemy_sheet_table(themes, k))
    O.array("npc_sheet", "short", npc_sheet_table(themes))
    O.array("shrine_sheet", "short", [-1] + [sheet_index(n) for n in ("fireblade_altar", "scroll_shrine", "tome_shrine")])
    O.c.append("const short rock_chunk_sheet = %d;" % sheet_index("rock_chunks"))
    shots, sframes = shot_tables(themes)
    O.array("shots_sheet", "short", shots)
    O.array("shots_frame", "signed char", sframes)


def screen_tables(O, camp):
    """The cards' colours, the font and the HUD, as the A1200 build has them (4 bitplanes: the HUD's lines show one
    playfield of 16 colours)."""
    O.array("card_colours", "unsigned short", [hex12(c) for c in camp["themes"]["card"]["palette"]])
    fnt = np.array(Image.open(os.path.join(COMMON, "font.png")))
    O.array("font_data", "unsigned char", [word(fnt[y, c * 8:c * 8 + 8] > 0) for c in range(95) for y in range(13)], 26)
    hud = np.array(Image.open(os.path.join(ART, "hud", "hud.png")))
    with open(os.path.join(ART, "hud", "hud.json")) as f:
        hj = json.load(f)

    def byte(x, y, p):
        return word(hud[y, x:x + 8] >> p & 1)
    O.array("hud_colours", "unsigned short", [rgb12(snap(rgb(rgb24(c)))) for c in hj["palette"]])
    O.array("hud_art", "unsigned char", [byte(x, y, p) for y in range(16) for p in range(4) for x in range(0, 320, 8)], 40)
    O.array("hud_hearts", "unsigned short", [byte(k * 16, 16 + y, p) << 8 | byte(k * 16 + 8, 16 + y, p)
                                             for k in range(3) for y in range(16) for p in range(4)])
    O.array("hud_ice_icon", "unsigned char", [byte(112 + 8 * b, 16 + y, p) for y in range(14) for p in range(4) for b in range(2)], 8)
    O.array("hud_bar_rows", "unsigned char", hj["bar_fill"]["magic"] + hj["bar_fill"]["boss"] + hj["bar_empty"])
    O.array("hud_layout", "short", [hj["hearts"]["x"], hj["hearts"]["pitch"], hj["bar_y"], *hj["magic"]["region"],
                                    *hj["magic"]["bar"], *hj["boss"]["region"], *hj["boss_row"]["bar"], hj["boss_row"]["icon"],
                                    *(hj["lives"][k] for k in ("right", "pitch", "tight_right", "tight", "gold"))])


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    camp, O = load_campaign(), Out()
    with open(FX_JSON) as f:
        fxinfo = json.load(f)
    num_rows, flame_max = build_regions(out, O, camp, fxinfo)
    O.array("fx_cells", "short", [v for t in fxinfo for v in t])
    O.array("door_size", "short", [v for n in GATE_NAMES for v in Image.open(gate_png(n)).size])
    frame_max, set_max = build_kaela(out, O)
    sheet_tables(O, camp)
    screen_tables(O, camp)
    with open(os.path.join(out, "gfx500.c"), "w") as f:
        f.write("\n".join(O.c) + "\n")
    with open(os.path.join(out, "gfx500.h"), "w") as f:
        f.write(header(num_rows, flame_max, frame_max, set_max, len(camp["theme_order"])))


def header(num_rows, flame_max, frame_max, set_max, num_themes):
    return f"""/* generated by a500/tools/build_a500.py */
#ifndef GFX500_H
#define GFX500_H
typedef struct {{ unsigned char theme, sheet; short fw, ox, oy, n, first; }} SheetRow;       /* a region's sheet: frame_rows[first..] */
typedef struct {{ unsigned char x, y, words, h; }} FrameRow;                                /* what a frame uses of its cell */
typedef struct {{ unsigned char line, reg; unsigned short colour; }} CopperMove;
typedef struct {{ unsigned long off; unsigned short bytes, first, n, list[8]; }} KaelaFrame;
typedef struct {{ unsigned char x, y, h; unsigned short even, odd; }} KaelaPiece;
#define NUM_SHEET_ROWS {num_rows}
#define SHEET_PROJECTILES {sheet_index("projectiles")}
#define SHEET_FIREBALL {SH_FIREBALL}
#define SHEET_FX {SH_FX}
#define NUM_SHEETS {SH_FX + 1}
#define KAELA_MAX_BYTES {frame_max}
#define KAELA_CELL_H {KAELA_CELL_H}              /* rows of her body cells, her feet on the last */
#define KAELA_SET_BYTES {set_max}
#define TILE_COUNT {TILE_POSITIONS + 1}
#define FLAME_MAX_BYTES {flame_max}
#define NUM_THEMES {num_themes}
extern const unsigned short front_colours[], card_colours[], kaela_colours[], hud_colours[], hud_hearts[], flame_bytes[];
extern const SheetRow sheet_rows[];
extern const FrameRow frame_rows[];
extern const CopperMove copper_moves[];
extern const short copper_first[], band_rows[], flame_rects[], fx_cells[], door_size[];
extern const unsigned char flame_count[], font_data[], hud_art[], hud_ice_icon[], hud_bar_rows[];
extern const KaelaFrame kaela_frames[];
extern const KaelaPiece kaela_pieces[];
extern const unsigned long kaela_bytes[];
extern const short boss_sheet[], walker_a_sheet[], walker_b_sheet[], flyer_sheet[], npc_sheet[], shrine_sheet[], shots_sheet[], rock_chunk_sheet;
extern const signed char shots_frame[];     /* [region * NUM_SF + SF_*]: its place in the region's sheet, or -1 */
extern const short hud_layout[];
#endif
"""


if __name__ == "__main__":
    main()
