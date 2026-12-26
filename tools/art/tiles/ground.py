"""The hand-finished ground: rock and earth, turf, flagstones, walls and platforms, drawn as pieces that fit together.

tools/art/tiles/make_tiles.py calls finish(theme, sheet) last, over the older flat tiles. Everything here is clean clusters
of a region's own 15 colours, not dither: it reads better on a real screen and packs smaller on the disk.

How the pieces fit. The rock is stones packed round fixed points (a Voronoi pattern). The points near a tile's top and
bottom edge are the same in every tile, and those near its sides repeat every second tile, so any piece meets any other
as long as its column has the right parity (build_assets.gfx_map picks by x & 1 and y & 1). Loose earth lies over the
same stones: a piece where earth turns to bedrock is that pattern with some of the stones laid bare, and a ragged edge
is one with its outermost stones missing. Nothing here changes what is solid.
"""
import os
import random

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Positions of the pieces that the sheets had no room for in their first 56 (offsets into extra(theme))
(X_DEEP3, X_LEFT, X_RIGHT, X_TOPL, X_TOPR, X_UNDER, X_WALL3, X_PLAT_L, X_PLAT_R, X_A, X_B, X_C) = range(12)
FLAG_THEMES = ("city", "ice", "keep")            # floors are flagstones: slots 1, 16, 19, 20 hold them (no turf there)


def extra(theme):
    """The sheet positions of X_*: places of kits the region has none of (X_A.. : forest roots, the cave's flagstones)."""
    if theme == "forest":                          # its kits are full of trees, houses and credits: the gates it has none of
        return [132, 133, 134, 135, 136, 137, 138, 139, 125, 126, 127, 124]
    first = 96 if theme == "village" else 56
    return list(range(first, first + 12))


# crevice, joint, shade, body, light; stone: what is bedded in a region's loose earth (None: it stands on bare rock)
STYLE = {
    "village": dict(fill=(2, 11, 11, 8, 3), deep=(1, 2, 2, 11, 8), stone=(2, 11, 8, 9)),
    "forest": dict(fill=(11, 2, 2, 3, 14), deep=(1, 8, 8, 11, 2), stone=(11, 2, 9, 9)),
    "cave": dict(fill=(1, 2, 3, 9, 4), deep=(1, 2, 2, 11, 3), stone=None),
    "mountain": dict(fill=(11, 8, 8, 2, 9), deep=(11, 8, 8, 8, 2), stone=None),
    "city": dict(fill=(1, 11, 2, 3, 4), deep=(1, 11, 11, 2, 3), stone=None),
    "ice": dict(fill=(11, 11, 2, 8, 3), deep=(1, 11, 11, 2, 8), stone=None),
    "keep": dict(fill=(1, 2, 2, 8, 9), deep=(1, 1, 2, 2, 8), stone=None),
}
WALL = {   # mortar, shade, body, light, glint
    "village": (1, 8, 9, 10, 15), "forest": (8, 11, 9, 14, 10), "cave": (2, 8, 9, 4, 10), "mountain": (11, 8, 2, 9, 10),
    "city": (11, 2, 3, 4, 10), "ice": (11, 8, 3, 9, 10), "keep": (2, 8, 9, 10, 14),
}
SEEDS = {"village": 11, "forest": 5, "cave": 8, "mountain": 21, "city": 34, "ice": 3, "keep": 17}


# --- the rock ---------------------------------------------------------------------------------------------------------

def points(theme):
    """The stones on a 32 px wide strip: [(x, y, size, tone)] of those on the seam between two rows, and inside each of
    the two kinds of row."""
    r = random.Random(SEEDS[theme])

    def stone(x, y, jx, jy):
        return x + r.uniform(-jx, jx), y + r.uniform(-jy, jy), r.uniform(-9, 9), r.choice((0, 0, 1, -1))
    seam = [stone(x, 0, 1.5, 2) for x in (4, 15, 25.5)]
    return seam, [[stone(x, 8, 2.5, 1.5) for x in xs] for xs in ((9.5, 20.5, 31), (0, 11, 20.5))]


def field(theme, row):
    """For the 32x16 strip of row kind `row`: which stone each pixel is of, how far it is from the next, the stones."""
    seam, rows = points(theme)
    st = [(x + dx, y + dy, s, t) for x, y, s, t in seam for dx in (-32, 0, 32) for dy in (0, 16)]
    st += [(x + dx, y, s, t) for x, y, s, t in rows[row] for dx in (-32, 0, 32)]
    yy, xx = np.mgrid[0:16, 0:32] + 0.5
    P = np.array(st)
    d = (xx[..., None] - P[:, 0]) ** 2 * 0.8 + (yy[..., None] - P[:, 1]) ** 2 * 1.35 - P[:, 2]
    o = np.argsort(d, -1)
    near, nxt = o[..., 0], o[..., 1]
    gap = np.hypot(P[near, 0] - P[nxt, 0], P[near, 1] - P[nxt, 1])
    edge = (np.take_along_axis(d, o[..., 1:2], -1) - np.take_along_axis(d, o[..., :1], -1))[..., 0] / (2 * gap)
    third = (np.take_along_axis(d, o[..., 2:3], -1) - np.take_along_axis(d, o[..., :1], -1))[..., 0] / (2 * gap)
    return near, edge, third, st


def rock(theme, ramp, row, bare=None, under=None):
    """The strip as stones in `ramp` (crevice, joint, shade, body, light); bare(cx, cy): only the stones for which it
    holds, over `under` (an array)."""
    who, edge, third, st = field(theme, row)
    crevice, joint, shade, body, light = ramp
    a = np.zeros((16, 32), np.uint8) if under is None else under.copy()
    yy, xx = np.mgrid[0:16, 0:32] + 0.5
    for i, (cx, cy, size, tone) in enumerate(st):
        m = who == i
        if not m.any() or (bare and not bare(cx, cy)):
            continue
        k = ((xx - cx) * 0.5 + (yy - cy) * 0.95) / (5.2 + size / 9)     # lit from the upper left
        c = np.where(k < -0.62 - 0.12 * tone, light, np.where(k > 0.42 - 0.12 * tone, shade, body))
        if tone > 0:
            c = np.where(c == light, body, c)
        c = np.where(edge < 0.62, joint, c)
        c = np.where((third < 1.5) & (edge < 0.75), crevice, c)
        a[m] = c[m]
    return a


# --- loose earth ------------------------------------------------------------------------------------------------------

def smooth(r, nx, ny, w=32, h=16):
    """Smooth noise that wraps both ways."""
    g = np.array([[r.random() for _ in range(nx)] for _ in range(ny)])
    out = np.zeros((h, w))
    for y in range(h):
        for x in range(w):
            fx, fy = x * nx / w, y * ny / h
            ix, iy = int(fx), int(fy)
            tx, ty = fx - ix, fy - iy
            tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
            lo = g[iy] if iy < ny else g[0]
            hi = g[iy + 1] if iy + 1 < ny else g[0]
            out[y, x] = (lo[ix] * (1 - tx) + lo[(ix + 1) % nx] * tx) * (1 - ty) + (hi[ix] * (1 - tx) + hi[(ix + 1) % nx] * tx) * ty
    return out


def pebble(a, x, y, w, h, ramp):
    """A rounded stone bedded in the earth: lit above, dark under, wrapped in x."""
    gap, shade, body, light = ramp
    for j in range(h + 1):
        for i in range(w):
            if (j in (0, h - 1)) and i in (0, w - 1) and h > 2:
                continue
            c = gap if j == h else light if j == 0 or (i == 0 and j < h - 1) else shade if j == h - 1 or i == w - 1 else body
            if j == h and i in (0, w - 1):
                continue
            if 0 <= y + j < 16:
                a[y + j, (x + i) % a.shape[1]] = c


def earth(theme, row):
    """Loose earth: the same stones as clods, their joints worn half away, with a pebble or two bedded in it."""
    ramp = STYLE[theme]["fill"]
    crevice, joint, shade, body, light = ramp
    a = rock(theme, ramp, row)
    r = random.Random(SEEDS[theme] * 31 + row)
    v = smooth(r, 8, 4)
    a[((a == joint) | (a == crevice)) & (v < 0.42)] = body
    a[(a == light) & (v > 0.7)] = body
    a[(a == body) & (v > 0.74)] = joint
    if row:
        pebble(a, 5, 6, 6, 4, STYLE[theme]["stone"])
        pebble(a, 23, 9, 3, 2, STYLE[theme]["stone"])
    else:
        pebble(a, 18, 5, 4, 3, STYLE[theme]["stone"])
    return a


def fill(theme, row):
    st = STYLE[theme]
    a = earth(theme, row) if st["stone"] else rock(theme, st["fill"], row)
    r = random.Random(SEEDS[theme] * 53 + row)
    if theme == "cave":                                  # crystals in the cracks
        for _ in range(2):
            x, y = r.randrange(1, 31), r.randrange(3, 13)
            a[y - 1, x], a[y, x], a[y + 1, x], a[y, x + 1] = 7, 6, 5, 5
    if theme == "ice":                                   # frost lying in the upper joints
        for x in range(32):
            for y in range(1, 16):
                if a[y, x] == 3 and a[y - 1, x] == 11 and r.random() < 0.55:
                    a[y, x] = 14
    if theme == "village":                               # embers still glowing
        for _ in range(2):
            x, y = r.randrange(1, 31), r.randrange(3, 13)
            a[y, x], a[y, (x + 1) % 32] = 6, 5
    return a


def deep(theme, row):
    return rock(theme, STYLE[theme]["deep"], row)


# --- pieces ------------------------------------------------------------------------------------------------------------

def shadow(a, theme, depths):
    """The lip's shadow over the first lines under a top."""
    st = STYLE[theme]
    ramp = st["fill"][1:]
    down = {ramp[3]: ramp[2], ramp[2]: ramp[1], ramp[1]: ramp[0]}
    for x in range(a.shape[1]):
        for y in range(depths[x % len(depths)]):
            a[y, x] = down.get(a[y, x], a[y, x])


def strand(a, r, x, y0, n, c, d=None):
    """A thin root wandering down."""
    for y in range(y0, min(16, y0 + n)):
        a[y, x % a.shape[1]] = c
        if d is not None and y < y0 + n - 2:
            a[y, (x + 1) % a.shape[1]] = d
        x += r.choice((-1, 0, 0, 0, 1))


def under_top(theme):
    a = fill(theme, 0)
    r = random.Random(SEEDS[theme] * 71)
    if theme == "forest":
        for x, n in ((4, 10), (12, 5), (22, 8)):
            strand(a, r, x, 0, n, 14, 11)
    if theme == "cave":
        for x, n in ((6, 5), (17, 8), (27, 4)):
            strand(a, r, x, 0, n, 5)
    return a


ROOTS = (    # under the tree's left side, its trunk, its right side: (x, y, thickness, length, lean) of each root
    ((13, 0, 3, 12, -0.35), (6, 0, 2, 8, -0.5), (15, 3, 2, 12, 0.0)),
    ((3, 0, 3, 15, -0.12), (8, 0, 4, 16, 0.08), (12, 0, 2, 11, 0.3)),
    ((2, 0, 3, 12, 0.35), (9, 0, 2, 8, 0.5), (0, 3, 2, 12, 0.0)),
)


def root_ground(a, which):
    """A tree's roots gone into the earth: down through the grass, thinning out, lit on their left."""
    a = a.copy()
    for x, y0, thick, n, lean in ROOTS[which]:
        for i in range(n):
            y = y0 + i
            if y > 15:
                break
            w = max(1, round(thick * (1 - i / n) + 0.2))
            cx = x + lean * i + 0.8 * np.sin(i * 0.9 + x)
            for k in range(-1, w + 1):
                xx = int(round(cx)) + k
                if 0 <= xx < 16:
                    c = 8 if k in (-1, w) else 14 if k == 0 and w > 1 else 3 if w > 2 and k == 1 else 2 if w > 1 else 14
                    if k in (-1, w) and (y < 2 or a[y, xx] in (14,)):
                        continue
                    a[y, xx] = c
    for x, h in enumerate((1, 0, 2, 1, 0, 0, 3, 1, 0, 2, 0, 1, 0, 0, 2, 1)):       # grass in front of them
        if h:
            a[:h, x] = 6
            a[0, x] = 7
    return a


GRASS = {"forest": (7, 6, 5, 8), "mountain": (7, 6, 5, 11), "cave": (7, 6, 5, 2)}


def turf(theme, a, seed):
    """Grass over the strip's top: a lit edge, tufts of blades hanging over the lip, their shadow under them."""
    lit, mid, dark, sh = GRASS[theme]
    w = a.shape[1]
    r = random.Random(seed)
    hang = []
    while len(hang) < w:                                 # clumps: long in the middle, short at their ends
        n = r.choice((5, 6, 7, 8))
        top = r.choice((5, 6, 7))
        hang += [max(3, top - abs(i - n // 2)) for i in range(n)]
    hang = hang[:w]
    for x in range(w):
        h = hang[x]
        a[h:h + 2, x] = sh
        a[:h, x] = mid
        a[0, x] = lit
        if hang[(x - 1) % w] < h:                         # a clump's left side catches the light
            a[1:h - 1, x] = lit if r.random() < 0.5 else mid
        if hang[(x + 1) % w] < h or h == 3:
            a[2:h, x] = dark
        a[h - 1, x] = dark
        if r.random() < 0.3:
            a[1, x] = lit
    return a


def cobbles(a, seed):
    """The burnt village's street: a course of rounded stones, ash in the joints."""
    w = a.shape[1]
    r = random.Random(seed)
    widths = []
    while sum(widths) < w - 9:
        widths.append(r.choice((6, 7, 8, 9)))
    widths.append(w - sum(widths))
    x = 0
    a[:7] = 2
    for n in widths:
        h = r.choice((4, 5, 6, 6))
        for i in range(n - 1):
            for j in range(h):
                if i in (0, n - 2) and j in (0, h - 1):
                    if j:
                        continue
                c = 10 if j == 0 or (i == 0 and j < h - 1) else 8 if j >= h - 2 or i == n - 2 else 9
                a[j, x + i] = c
        x += n
    a[0][a[0] == 2] = 8
    a[7, :] = np.where(a[7] == 4, 3, a[7])
    return a


def flags(theme, seed, w=32):
    """A paved floor: a worn slab course with a lit edge over a course of blocks, and what lies on it in this region."""
    mo, sh, body, li, gl = WALL[theme]
    r = random.Random(seed)
    a = np.full((16, w), mo, np.uint8)

    def course(y0, y1, joints):
        joints = sorted(joints)
        for x in range(w):
            left = max([j for j in joints if j <= x], default=joints[-1] - w)
            right = min([j for j in joints if j > x], default=joints[0] + w)
            for y in range(y0, y1):
                c = body
                if y == y0 or x == left:
                    c = li
                if y == y1 - 1 or x == right - 2:
                    c = sh
                if x == right - 1:
                    c = mo
                a[y, x] = c
    course(0, 6, (0, 13, 23) if w == 32 else (0,))
    course(7, 15, (5, 18) if w == 32 else (7,))
    a[6] = a[15] = mo
    for _ in range(3):                                   # wear along the lower edges
        x, y = r.randrange(1, w - 3), r.choice((4, 12))
        for i in range(r.choice((2, 3, 4))):
            if a[y, (x + i) % w] == body:
                a[y, (x + i) % w] = sh
    if theme == "city":
        a[0] = np.where(a[0] == mo, sh, gl)
    elif theme == "keep":
        a[0] = np.where(a[0] == mo, li, gl)
    elif theme == "cave":
        depth = [r.choice((2, 2, 3, 3, 4)) for _ in range(w)]
        for x in range(w):
            d = depth[x]
            a[0:d, x] = 6
            a[0, x] = 7
            a[d - 1, x] = 5
        for x in (3, 11, 18, 26) if w == 32 else (6,):   # moss hanging down the stones
            n = r.choice((3, 5, 6))
            a[depth[x] - 1:depth[x] - 1 + n, x] = 5
            a[depth[x] - 1:depth[x] + n - 3, x] = 6
    elif theme == "ice":
        depth = []
        while len(depth) < w:
            n = r.choice((4, 5, 6))
            depth += [r.choice((3, 4, 5))] * n
        for x in range(w):
            d = depth[x]
            a[0:d, x] = 7
            a[0, x] = 15
            a[d - 1, x] = 6
            a[d, x] = sh
        for x in (4, 14, 22, 29) if w == 32 else (4,):   # icicles
            n = r.choice((3, 4, 5))
            a[depth[x]:depth[x] + n, x] = 10
            a[depth[x], x + 1] = 10
    return a


def end(a, side, theme):
    """A piece's outer end: the corner rounded off, a lit rim on the left or a dark one on the right."""
    st = STYLE[theme]
    ramp = st["fill"][1:]
    a = a.copy()
    for y in range(16):
        cut = (3, 2, 1, 1)[y] if y < 4 else (0, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 0)[y - 4]
        for i in range(cut):
            a[y, i if side == 0 else 15 - i] = 0
        x = cut if side == 0 else 15 - cut
        if y >= 1:
            a[y, x] = ramp[0]
        if side == 0 and y >= 5 and a[y, x + 1] != ramp[0]:
            a[y, x + 1] = ramp[3]
    return a


SIDE_CUT = (0, 1, 1, 0, 0, 1, 2, 2, 1, 1, 0, 0, 0, 1, 1, 0)


def side(a, s, ramp):
    """An outer face: its edge worn uneven by up to two pixels, outlined, lit on the left."""
    a = a.copy()
    for y in range(16):
        c = SIDE_CUT[y]
        for i in range(c):
            a[y, i if s == 0 else 15 - i] = 0
        a[y, c if s == 0 else 15 - c] = ramp[0]
        x = c + 1 if s == 0 else 14 - c
        if a[y, x] != ramp[0]:
            a[y, x] = ramp[3] if s == 0 else ramp[1]
    return a


def hanging(a, theme, ramp, seed):
    """An underside: broken off in lumps, outlined, a little light caught just above the edge; roots or icicles."""
    a = a.copy()
    w = a.shape[1]
    r = random.Random(seed)
    cut = []
    while len(cut) < w:
        n, d = r.choice((4, 5, 6, 7)), r.choice((0, 1, 1, 2))
        cut += [d + (2 if i == 0 else 1 if i == n - 1 else 0) for i in range(n)]
    cut = cut[:w]
    for x in range(w):
        c = cut[x]
        a[16 - c:, x] = 0
        a[15 - c, x] = ramp[0]
        a[14 - c, x] = ramp[1]
        if cut[(x - 1) % w] > c and a[13 - c, x] != ramp[0]:
            a[11 - c:14 - c, x] = ramp[3]
    return a


def wall(theme):
    """32x32 of masonry: courses of blocks of different lengths, chipped and stained."""
    mo, sh, body, li, gl = WALL[theme]
    r = random.Random(SEEDS[theme] * 97)
    a = np.zeros((32, 32), np.uint8)
    for y0, hgt, js in ((0, 9, (3, 20)), (9, 7, (12, 27)), (16, 9, (0, 15)), (25, 7, (8, 22))):
        for b, j in enumerate(js):
            n = (js[(b + 1) % 2] - j) % 32
            dark = r.random() < 0.3
            for i in range(n):
                for y in range(hgt):
                    c = sh if dark and y > hgt // 2 else body
                    if y == 0 or i == 0:
                        c = li
                    if y == hgt - 2 or i == n - 2:
                        c = sh
                    if y == hgt - 1 or i == n - 1:
                        c = mo
                    a[y0 + y, (j + i) % 32] = c
            a[y0 + 1, (j + 1) % 32] = gl
            if r.random() < 0.4:                         # a corner knocked off
                a[y0 + hgt - 3:y0 + hgt - 1, (j + n - 2) % 32] = mo
                a[y0 + hgt - 2, (j + n - 3) % 32] = mo
            x, y = r.randrange(3, n - 4), y0 + r.randrange(2, hgt - 3)      # a pit
            a[y, (j + x) % 32] = a[y, (j + x + 1) % 32] = sh
    grow = {"forest": (6, 5), "cave": (6, 5), "city": (5, 5)}.get(theme)
    if grow:
        for k in (8, 15, 24):                            # moss along some joints, creeping down
            x0 = r.randrange(32)
            for i in range(r.randrange(4, 9)):
                x = (x0 + i) % 32
                a[k, x] = grow[1]
                a[k + 1, x] = grow[0]
                if r.random() < 0.35:
                    a[k + 2, x] = grow[1]
    if theme == "ice":
        for k in (0, 16):                                # frost on the ledges of the courses
            for x in range(32):
                if r.random() < 0.5 and a[k, x] == li:
                    a[k, x] = 6
    if theme == "village":                               # soot
        for _ in range(26):
            x, y = r.randrange(32), r.randrange(32)
            if a[y, x] == body:
                a[y, x] = sh
    return a


# --- platforms: left end, middle, right end ---------------------------------------------------------------------------

def art(rows, key):
    return np.array([[key[c] for c in row.ljust(48, ".")[:48]] for row in rows], np.uint8)


PLANK = [   # l light, m body, d shade, k outline, n nail; dots are see-through
    "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk",
    "klllllllllllllkkllllllllllllllkkllllllllllllllkk",
    "kmnmmmmmmmmmnmdkmnmmmddmmmmmnmdkmnmmmmmmmmmmnmdk",
    "kmmmmddddmmmmmdkmmmmmmmmmmdddmdkmmmmmdddmmmmmmdk",
    "kddddddddddddddkddddddddddddddddddddddddddddddkk",
    ".kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk.",
    "...kmmdk............kmdk............kmmdk.......",
    "...kmmdk............kkkk............kmmdk.......",
    "....kmdk.............................kmdk.......",
    "....kkk...............................kkk.......",
]
ICE = [
    ".oooooooooooooooooooooooooooooooooooooooooooooo.",
    "oowwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwoo",
    "owwwwwwllwwwwwwwwwwllllwwwwwwwwwwwwwllwwwwwwwwwo",
    "bllwllllllllwwllllllllllllwwwllllllllllllllllllb",
    ".bllbbllllbbllbbbblllbbllllbbbllllbbblllbblllbb.",
    "..bbd.bllb.dbbd..dbllb.dbbd..dbllb...dbbd.bbd...",
    "..bd..blb..dbd....dblb..dbd...dblb....dbd..bd...",
    "...d...bb...bd.....blb..dbd....dbb.....bd..d....",
    ".......bd...d......db....bd.....bd.....d........",
    "....................b....d......d...............",
]
CLOUD = [
    "....wwww....................www.................",
    "..wwwwwwww...wwwww.......wwwwwwww....wwwwww.....",
    ".wwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww..",
    "wwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww",
    "wwwwwllwwwwwwwwwwwwllllwwwwwwwwwwwwwwllllwwwwwww",
    "lwwwllllwwwwwlllwwllllllwwwwwlllwwwwllllllwwwwwl",
    "llllllllllwwlllllllllllllllwlllllllllllllllllll.",
    ".lbblllllllllllbbbllllllllllllllbbbbllllllllbl..",
    "...bbblllllllbbb.bbbblllllllbbbbb..bbbbllllbb...",
    ".....bbbbbbbb.......bbbbbbbb..........bbbbb.....",
]
PLATFORM = {
    "village": (PLANK, dict(l=4, m=3, d=8, k=2, n=9)), "forest": (PLANK, dict(l=4, m=3, d=2, k=8, n=10)),
    "cave": (PLANK, dict(l=10, m=4, d=3, k=2, n=14)), "city": (PLANK, dict(l=14, m=7, d=9, k=11, n=10)),
    "keep": (PLANK, dict(l=10, m=9, d=8, k=2, n=14)), "ice": (ICE, dict(o=15, w=7, l=6, b=10, d=14)),
    "mountain": (CLOUD, dict(w=15, l=10, b=9)),
}


def platform(theme):
    rows, key = PLATFORM[theme]
    a = np.zeros((16, 48), np.uint8)
    b = art(rows, {**key, ".": 0})
    a[:len(rows)] = b
    return a


PILLAR_COLOURS = {"keep": (2, 8, 9, 10, 14, 4), "city": (11, 2, 3, 4, 10, 14)}      # k d m l h v
PILLAR = [      # capital, shaft, foot (k outline, d dark, m stone, l lit, h glint, v violet or brass)
    "khhhhhhhhhhhhhhk", "klmmmmmmmmmmmmdk", "kkddddddddddddkk", ".klmmmmmmmmmmdk.", ".kkddddddddddkk.", "..klvvmmmmvvdk..",
    "..kkddddddddkk..", "...klmmdmmmddk..", "...klmmdmmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..",
    "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..",

    "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...kllmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..",
    "...klmddlmmddk..", "...kmmddlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmdddk..", "...klmmdlmmddk..",
    "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..",

    "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdlmmddk..", "...klmmdmmmddk..", "...klmmdmmmddk..",
    "..kkddddddddkk..", "..klmmmmmmmmdk..", "..klvvmmmmvvdk..", ".kkddddddddddkk.", ".klmmmmmmmmmmdk.", ".klmmmmmmmmmmdk.",
    "kkddddddddddddkk", "klmmmmmmmmmmmmdk", "klmmmmmdmmmmmmdk", "kddddddddddddddk",
]


CRACK = [8, 7, 7, 6, 7, 8, 9, 9, 8, 7, 6, 6, 7, 8, 8, 8, 9, 10, 9, 8, 7, 7, 8, 9, 10, 10, 9, 8, 7, 6, 7, 8]     # its middle, by row


def cracked(theme):
    """The wall that breaks (gate_kit.py's third gate): the region's own masonry, paler, split from top to bottom with
    bricks knocked out and heat showing through. Four tiles down: top, two for the middle, foot."""
    ramp = WALL[theme]
    paler = {ramp[1]: ramp[2], ramp[2]: ramp[3], ramp[3]: ramp[4]}
    w = wall(theme)[:, :16]
    a = np.concatenate([w, w])
    a = np.vectorize(lambda c: paler.get(c, c))(a).astype(np.uint8)
    r = random.Random(SEEDS[theme])

    def split(x, y, wide):
        for i in range(-wide, wide + 1):
            if 0 <= x + i < 16 and 0 <= y < 64:
                a[y, x + i] = 1
        if 0 <= x - wide - 1 < 16 and 0 <= y < 64:
            a[y, x - wide - 1] = ramp[1]                     # the lit side's broken edge in shade, the far one catching light
        if 0 <= x + wide + 1 < 16 and 0 <= y < 64:
            a[y, x + wide + 1] = ramp[4]

    for y in range(64):
        x = CRACK[y % 32]
        for start, way in ((4, 1), (13, -1), (21, 1), (28, -1)):          # the side cracks, running down and out
            k = y % 32 - start
            if 0 <= k < 5:
                split(x + way * (k + 2), y, 0)
    for y in range(64):
        x = CRACK[y % 32]
        split(x, y, 1 if y % 32 % 11 < 7 else 0)
        if y % 32 % 11 < 6:
            a[y, x] = 12
    for y0, x0 in ((9, 1), (24, 12), (41, 1), (56, 12)):                  # a brick gone here and there
        a[y0:y0 + 3, x0:x0 + 3] = ramp[0]
        a[y0 + 3, x0:x0 + 3] = ramp[4]
    for x in range(16):                                                  # a broken top, rubble at the foot
        d = (1, 0, 0, 2, 3, 2, 1, 4, 5, 3, 2, 0, 1, 1, 0, 2)[x]
        a[:d, x] = 0
        a[d, x] = ramp[4]
        u = (4, 5, 4, 3, 2, 1, 1, 0, 0, 1, 2, 4, 5, 5, 4, 3)[x]
        if u:
            a[64 - u:, x] = ramp[2]
            a[64 - u, x] = ramp[4]
            a[63, x] = ramp[1]
        if u > 2 and r.random() < 0.4:
            a[62, x] = ramp[0]
    return [a[:16], a[16:32], a[32:48], a[48:]]


# --- putting them in a sheet -------------------------------------------------------------------------------------------

def finish(theme, sheet):
    """sheet: the region's tile sheet as an index array 128 px wide; returned with the finished pieces in."""
    st = STYLE[theme]
    xs = extra(theme)
    seed = SEEDS[theme] * 1009
    rows = max(sheet.shape[0], (max(xs) // 8 + 1) * 16)
    out = np.zeros((rows, 128), np.uint8)
    out[:sheet.shape[0]] = sheet

    def put(pos, a):
        out[pos // 8 * 16:pos // 8 * 16 + 16, pos % 8 * 16:pos % 8 * 16 + 16] = a

    def strip(poss, a):
        for i, p in enumerate(poss):
            put(p, a[:, i * 16:i * 16 + 16])

    fr = st["fill"][1:]
    dr, dr4 = st["deep"], st["deep"][1:]
    F = [fill(theme, 0), fill(theme, 1)]
    D = [deep(theme, 0), deep(theme, 1)]
    strip((2, 21), F[0])
    strip((22, 23), F[1])
    strip((11, 28), D[0])
    strip((29, xs[X_DEEP3]), D[1])
    strip((24, 25), under_top(theme))
    strip((32, 33), rock(theme, dr, 0, lambda x, y: y > 6, F[0]))
    put(xs[X_LEFT], rock(theme, dr, 0, lambda x, y: 7 < x < 24, F[0])[:, :16])
    put(xs[X_RIGHT], rock(theme, dr, 0, lambda x, y: x < 9 or x > 26, F[0])[:, :16])
    put(xs[X_TOPL], rock(theme, dr, 0, lambda x, y: y > 6 and 7 < x < 24 and x + y > 19, F[0])[:, :16])
    put(xs[X_TOPR], rock(theme, dr, 0, lambda x, y: y > 6 and (x < 9 or x > 26) and x - y < 0, F[0])[:, :16])
    put(26, side(F[0][:, :16], 0, fr))
    put(27, side(F[0][:, :16], 1, fr))
    strip((52, 53), hanging(D[0], theme, dr4, seed + 1))
    put(54, side(D[0][:, :16], 0, dr4))
    put(55, side(D[0][:, :16], 1, dr4))
    put(xs[X_UNDER], hanging(F[0], theme, fr, seed + 1)[:, :16])
    W = wall(theme)
    strip((3, 30), W[:16])
    strip((31, xs[X_WALL3]), W[16:])
    P = platform(theme)
    put(15 if theme == "mountain" else 5, P[:, 16:32])
    put(xs[X_PLAT_L], P[:, :16])
    put(xs[X_PLAT_R], P[:, 32:])
    if theme not in FLAG_THEMES:
        T = np.concatenate([fill(theme, 0)] * 2, 1)
        shadow(T, theme, [9])
        T = cobbles(T, seed) if theme == "village" else turf(theme, T, seed)
        strip((1, 16, 17, 18), T)
        if theme == "forest":
            for i in range(3):
                put(xs[X_A + i], root_ground(T[:, i * 16:i * 16 + 16], i))
        put(19, end(T[:, :16], 0, theme))
        put(20, end(T[:, 48:], 1, theme))
    if theme not in ("village", "forest"):                    # they have none, and the forest's ground sits there
        for i, t in enumerate(cracked(theme)):
            put(136 + i, t)
    if theme in PILLAR_COLOURS:
        look = dict(zip(".kdmlhv", (0,) + PILLAR_COLOURS[theme]))
        P = np.array([[look[c] for c in row] for row in PILLAR], np.uint8)
        for i in range(3):
            put(xs[X_A + i], P[i * 16:i * 16 + 16])
    if theme in FLAG_THEMES or theme == "cave":
        A = flags(theme, seed + 3)
        a, b, l, r = (1, 16, 19, 20) if theme in FLAG_THEMES else (4, *xs[X_A:X_A + 3])
        strip((a, b), A)
        put(l, end(A[:, :16], 0, theme))
        put(r, end(A[:, 16:], 1, theme))
    return out
