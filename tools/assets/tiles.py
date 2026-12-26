"""Which tile each cell of a room is drawn with, and the tiles made here: grip marks, broken edges, the credits' letters."""
import os
from functools import lru_cache

from PIL import Image
import numpy as np

from tools.art.tiles import ground
from tools.levels import credits
from tools.assets.campaign import load_campaign, load_level
from tools.assets.encode import rgb24
from tools.assets.paths import COMMON, TILES

# A region's tile sheet, by position:
#     0-15   what the maps are made of (the gameplay slots)
#    16-39   variants, 40-47 props, 48-50 the flames' other frames
#    52-55   the deep earth's broken edges; its other pieces are where ground.py extra() says
#    56-87   a painted scenery kit (tools/art/scenery/kits.py: KIT_THEMES)
#    88-95   ledge corners with grip marks (theme_tiles)
#    96-127  the house kit (HOUSE_KIT_THEMES)
#   128-167  the painted gates (tools/art/scenery/gate_kit.py)
#   168-219  the credits' letters (letter_slots)
TILE_POSITIONS = 220                     # at most 220: the A500 makes 34 more of a door

# The look of each map cell (its position+1 in the region's tile sheet; 0 = nothing), picked from its neighbours so the
# ground has ends, a shadowed band under the top, darker soil deeper down and a few random variants. Only drawing uses it.
T_GRASS, T_DIRT, T_BRICK, T_DIRT_DARK = 1, 2, 3, 11
P_TOP_VAR, P_TOP_L, P_TOP_R, P_FILL_VAR, P_UNDER = 16, 19, 20, 21, 24
P_SIDE_L, P_SIDE_R, P_DEEP_VAR, P_WALL_VAR, P_DEEP_TOP, P_PROP = 26, 27, 28, 30, 32, 40
KIT = 56                        # tools/art/scenery/kits.py FIRST
KIT_THEMES = {"village": "house", "forest": "tree"}
HOUSE_KIT = 96                  # tools/art/scenery/kits.py HOUSE_FIRST: the house kit of the regions below
HOUSE_KIT_THEMES = ("forest", "cave", "mountain", "city", "ice", "keep")
T_TRUNK, T_LEAVES, T_WALL, T_ROOF = 9, 10, 12, 13
GRIP_FIRST, GRIP_MAX = 88, 8     # tile positions 88-95: a region's ledge corners with grip marks (theme_tiles)
P_RIM = 52                   
GATE_KIT = 128                  # tools/art/scenery/gate_kit.py FIRST; the front ends' GATE_GFX
GATE_KIT_N = 40
_grips = {}


def tile_sheet(theme):
    """The region's tileset, or the plain one (the story cards have no region)."""
    p = os.path.join(TILES, theme + ".png")
    return p if os.path.exists(p) else os.path.join(COMMON, "playfield.png")


def wall_column_roles(n):
    """A wall row of n tiles: 'L', then two-tile window bays ('M1', 'M2') with a door column ('D') and, for an even
    count, a plain column ('P') so the bays never end on half a window, then 'R'."""
    if n <= 1:
        return ["D"] * n
    m = n - 2
    if m % 2:
        a = m // 2
        left = a if a % 2 == 0 else a - 1
        mids = ["M1", "M2"] * (left // 2) + ["D"] + ["M1", "M2"] * ((m - 1 - left) // 2)
    elif m == 0:
        mids = []
    else:
        x = (m - 2) // 2
        x -= x % 2
        mids = ["M1", "M2"] * (x // 2) + ["D"] + ["M1", "M2"] * ((m - 2 - x) // 2) + ["P"]
    return ["L"] + mids + ["R"]


def kit_cells(data, w, h, coll, kind, base=KIT):
    """{(x, y): sheet position} for the painted house or tree pieces (tools/art/scenery/kits.py)."""
    from tools.art.scenery import kits as sk
    out = {}

    def slot(x, y):
        if x < 0 or x >= w or y < 0 or y >= h:
            return -1
        g = data[y * w + x]
        return g - 1 if g else -1

    def solid(x, y):
        sl = slot(x, y)
        return sl >= 0 and coll[sl + 1] == 1

    if kind == "house":
        for y in range(h):
            x = 0
            while x < w:
                s = slot(x, y)
                if s not in (T_WALL, T_ROOF):
                    x += 1
                    continue
                x1 = x
                while x1 < w and slot(x1, y) == s:
                    x1 += 1
                n = x1 - x
                if s == T_ROOF:
                    for i in range(n):
                        k = 0 if i == 0 else 3 if i == n - 1 else 1 + (i - 1) % 2
                        out[(x + i, y)] = base + sk.H_ROOF + k
                else:
                    roles = wall_column_roles(n)
                    feet = []                                    # rows down to the wall's foot; the storeys go by most columns'
                    for i in range(n):
                        db = 0
                        while slot(x + i, y + db + 1) == T_WALL:
                            db += 1
                        feet.append(db)
                    db = max(sorted(set(feet)), key=feet.count)
                    # no door that opens on a roof; no window cut in half by the eaves
                    on_roof = slot(x, y + feet[0] + 1) == T_ROOF
                    half = db >= 2 and db % 2 == 0 and slot(x, y - 1) != T_WALL
                    for i in range(n):
                        row = 3 if db == 0 else 2 if db == 1 else (1 if (db - 2) % 2 == 0 else 0)
                        r = roles[i]
                        if (on_roof and r == "D") or (half and r in ("M1", "M2")):
                            r = "P"
                        if r == "D":
                            k = sk.H_DOOR + row - 2 if row >= 2 else sk.H_PUP + row
                        elif r == "P":
                            k = sk.H_PDOWN + row - 2 if row >= 2 else sk.H_PUP + row
                        else:
                            k = sk.H_WALL + row * 4 + {"L": 0, "M1": 1, "M2": 2, "R": 3}[r]
                        out[(x + i, y)] = base + k
                x = x1
        return out

    def leafy(x, y):
        s = slot(x, y)
        return s == T_LEAVES or (s == T_TRUNK and (slot(x - 1, y) == T_LEAVES or slot(x + 1, y) == T_LEAVES))

    for y in range(h):
        for x in range(w):
            r = ((x * 73856093) ^ (y * 19349663)) & 0xffff
            r = (r * 2654435761 >> 7) & 0xff
            if leafy(x, y):
                t, b = not leafy(x, y - 1), not leafy(x, y + 1)
                l, rr = not leafy(x - 1, y), not leafy(x + 1, y)
                if slot(x, y) == T_TRUNK or slot(x, y + 1) == T_TRUNK:
                    k = sk.C_BTRUNK
                elif t and b:
                    k = sk.C_CAPL if l else sk.C_CAPR if rr else sk.C_CAP
                elif t:
                    k = sk.C_TL if l else sk.C_TR if rr else [sk.C_T, sk.C_T2][r & 1]
                elif b:
                    k = sk.C_BL if l else sk.C_BR if rr else [sk.C_B, sk.C_B2][r & 1]
                else:
                    k = sk.C_L if l else sk.C_R if rr else [sk.C_M, sk.C_M2, sk.C_M3][r % 3]
                out[(x, y)] = KIT + k
            elif slot(x, y) == T_TRUNK:
                if leafy(x, y - 1):
                    k = sk.K_FORK
                elif solid(x, y + 1):
                    k = sk.K_BASE
                    for dx, kk in ((-1, sk.K_ROOTL), (1, sk.K_ROOTR)):
                        if slot(x + dx, y) < 0 and solid(x + dx, y + 1):
                            out[(x + dx, y)] = KIT + kk
                else:
                    k = [sk.K_T1, sk.K_T2][y & 1]
                out[(x, y)] = KIT + k
    return out


def grip_corners(data, w, h, coll):
    """{(x, y): side} of the ledge corners worth hanging from: a solid tile Kaela can grab (game.c: nothing above it
    for four tiles, her side of it open, not in the room's rows 1-3) at the top of a wall at least two tiles high.
    side 1: the wall faces right (she hangs on its right), -1: left."""
    def c(x, y):
        if x < 0 or x >= w or y < 0 or y >= h:
            return 1 if 0 <= y < h else 0
        g = data[y * w + x]
        return coll[g] if g else 0
    out = {}
    for y in range(h):
        if y <= 3:                                      # (row 0 hides under the HUD)
            continue
        for x in range(w):
            g = data[y * w + x]
            if c(x, y) != 1 or g in (17, 18, 19, 20) or any(c(x, y - k) != 0 for k in range(1, 5)):
                continue
            for side in (-1, 1):
                if c(x + side, y) == 0 and c(x + side, y - 1) == 0 and c(x, y + 1) == 1 and c(x + side, y + 1) == 0:
                    out[(x, y)] = side
    return out


def grip_slots(theme):
    """[(tile position, side)] of a region's grip-marked tiles, in order (slot i is position GRIP_FIRST + i): the
    commonest corner looks of the region's rooms, at most GRIP_MAX."""
    if theme in _grips:
        return _grips[theme]
    from collections import Counter
    count = Counter()
    for n in load_campaign()["levels"]:
        m, tl, actors, coll, props = load_level(n)
        if props.get("theme") != theme:
            continue
        gm = gfx_map(tl["data"], tl["width"], tl["height"], coll, theme, grips=False)
        for (x, y), side in grip_corners(tl["data"], tl["width"], tl["height"], coll).items():
            if gm[y * tl["width"] + x]:
                count[(gm[y * tl["width"] + x] - 1, side)] += 1
    _grips[theme] = [k for k, n in sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))[:GRIP_MAX]]
    return _grips[theme]


def theme_tiles(theme):
    """The region's tile sheet with its grip-marked corners added at positions GRIP_FIRST on: two worn, chalked
    hand holds at the top of the wall's edge, where both her hands go (Bobby, Dec 17: they also hint what to climb)."""
    src = Image.open(tile_sheet(theme))
    a = np.array(src, np.uint8)
    cols = a.shape[1] // 16
    rows = (GRIP_FIRST + GRIP_MAX + cols - 1) // cols
    if a.shape[0] < rows * 16:
        a = np.concatenate([a, np.zeros((rows * 16 - a.shape[0], a.shape[1]), np.uint8)])
    pal = [rgb24(c) for c in load_campaign()["themes"].get(theme, {}).get("palette", ["#000"] * 16)]
    lum = [((v >> 16) * 3 + (v >> 8 & 255) * 6 + (v & 255)) for v in pal]
    chalk = max(range(1, len(pal)), key=lambda i: lum[i]) if len(pal) > 1 else 15
    groove = min(range(2, len(pal)), key=lambda i: lum[i]) if len(pal) > 2 else 1
    for i, (pos, side) in enumerate(grip_slots(theme)):
        sx, sy = (pos % cols) * 16, (pos // cols) * 16
        t = a[sy:sy + 16, sx:sx + 16].copy()
        for k, d in enumerate((1, 4)):                  # two holds, a hand's width apart, from the wall's edge in
            x = d if side < 0 else 15 - d
            t[0, x] = groove                            # a notch worn into the lip...
            t[1:3, x] = chalk                           # ...and the chalk of many hands below it
            t[3, x] = groove
            t[1:3, x + (1 if side < 0 else -1)] = groove
        dx, dy = ((GRIP_FIRST + i) % cols) * 16, ((GRIP_FIRST + i) // cols) * 16
        a[dy:dy + 16, dx:dx + 16] = t
    for t, pos in letter_slots(theme).items():          # the credits' letters
        if a.shape[0] < (pos // cols + 1) * 16:
            a = np.concatenate([a, np.zeros(((pos // cols + 1) * 16 - a.shape[0], a.shape[1]), np.uint8)])
        a[pos // cols * 16:pos // cols * 16 + 16, pos % cols * 16:pos % cols * 16 + 16] = t
    im = Image.fromarray(a, "P")
    im.putpalette(src.getpalette())
    return im


def gfx_map(data, w, h, coll, theme=None, grips=True, letters=None):
    """The look of each of a room's cells (position + 1 in the region's sheet; 0: nothing), picked from its neighbours."""
    def slot(x, y):
        if x < 0 or x >= w:
            return -2                                       # off the map's ends: like solid ground
        if y < 0 or y >= h:
            return -1
        g = data[y * w + x]
        return g - 1 if g else -1

    def solid(x, y):
        sl = slot(x, y)
        return sl == -2 or (sl >= 0 and coll[sl + 1] == 1)

    g = ground
    X = g.extra(theme) if theme in g.STYLE else None
    flagged = theme in g.FLAG_THEMES
    earthy = (T_DIRT, T_DIRT_DARK)

    def air(x, y):
        return 0 <= y < h and not solid(x, y)

    def bedrock(x, y):
        """Deep earth that shows as bedrock: not beside a drop, where the looser earth goes on down the face."""
        return slot(x, y) == T_DIRT_DARK and not any(air(x + dx, y + dy) for dx in (-1, 1) for dy in (0, -2))

    out = []
    for y in range(h):
        for x in range(w):
            s = slot(x, y)
            r = ((x * 73856093) ^ (y * 19349663)) & 0xffff
            r = (r * 2654435761 >> 7) & 0xff
            p = s
            if s == T_GRASS or (s == 4 and X):
                tops = (T_GRASS, P_TOP_VAR, P_TOP_VAR + 1, P_TOP_VAR + 2) if s == T_GRASS and not flagged else \
                    (T_GRASS, P_TOP_VAR) if flagged else (4, X[g.X_A])
                ends = (X[g.X_B], X[g.X_C]) if s == 4 and not flagged else (P_TOP_L, P_TOP_R)
                if not solid(x - 1, y):
                    p = ends[0]
                elif not solid(x + 1, y):
                    p = ends[1]
                else:
                    p = tops[x % len(tops)]
            elif s in earthy and X:
                left, right = not solid(x - 1, y), not solid(x + 1, y)
                under = y < h - 1 and not solid(x, y + 1)
                above = slot(x, y - 1)
                if not bedrock(x, y):
                    if under:
                        p = X[g.X_UNDER]
                    elif above in (T_GRASS, 4):
                        p = P_UNDER + (x & 1)
                    elif left or right:
                        p = P_SIDE_L if left else P_SIDE_R
                    else:
                        p = (T_DIRT, P_FILL_VAR, P_FILL_VAR + 1, P_FILL_VAR + 2)[(x & 1) + 2 * (y & 1)]
                else:
                    top = above in earthy and not bedrock(x, y - 1)
                    sl = slot(x - 1, y) in earthy and not bedrock(x - 1, y)
                    sr = slot(x + 1, y) in earthy and not bedrock(x + 1, y)
                    if under:
                        p = P_RIM + (x & 1)
                    elif top:
                        p = X[g.X_TOPL] if sl and not sr else X[g.X_TOPR] if sr and not sl else P_DEEP_TOP + (x & 1)
                    elif left or right:
                        p = P_RIM + (2 if left else 3)
                    elif sl or sr:
                        p = X[g.X_LEFT if sl else g.X_RIGHT]
                    else:
                        p = (T_DIRT_DARK, P_DEEP_VAR, P_DEEP_VAR + 1, X[g.X_DEEP3])[(x & 1) + 2 * (y & 1)]
            elif s == T_BRICK and X:
                p = (T_BRICK, P_WALL_VAR, P_WALL_VAR + 1, X[g.X_WALL3])[(x & 1) + 2 * (y & 1)]
            elif s in (5, 15) and X:
                p = X[g.X_PLAT_L] if slot(x - 1, y) != s else X[g.X_PLAT_R] if slot(x + 1, y) != s else s
            elif 16 <= s <= 19:                              # the painted gates (tools/art/scenery/gate_kit.py)
                top, foot = slot(x, y - 1) != s, slot(x, y + 1) != s
                if s == 16:
                    p = GATE_KIT + r % 4                     # a crate
                elif s == 19:
                    p = GATE_KIT + (12 if top else 32 if foot else 16 + 4 * (y % 4))   # fire: frame 0 (animated)
                else:
                    p = GATE_KIT + 4 * (s - 16) + (0 if top else 3 if foot else 1 + (y & 1))
            if s < 0 and slot(x, y + 1) in (T_GRASS, 4) and 1 <= x < w - 1 and (r % 100) < 22:
                p = P_PROP + (r >> 3) % 8                   # set dressing on a ledge: drawn, not collided with
                s = 0
            out.append(p + 1 if s >= 0 else 0)
    if theme in KIT_THEMES:
        for (x, y), p in kit_cells(data, w, h, coll, KIT_THEMES[theme]).items():
            out[y * w + x] = p + 1
            if theme == "forest" and slot(x, y) == T_TRUNK and slot(x, y + 1) == T_GRASS:       # its roots in the ground
                for dx in (-1, 0, 1):
                    if slot(x + dx, y + 1) == T_GRASS and solid(x + dx - 1, y + 1) and solid(x + dx + 1, y + 1):
                        out[(y + 1) * w + x + dx] = X[g.X_B + dx] + 1
    if theme in HOUSE_KIT_THEMES:                            # the house kit after the grips (kits.py HOUSE_FIRST)
        for (x, y), p in kit_cells(data, w, h, coll, "house", HOUSE_KIT).items():
            out[y * w + x] = p + 1
    if theme in ("keep", "city"):                            # their vaults stand on pillars: a wall one tile wide
        for y in range(h):
            for x in range(w):
                if slot(x, y) == T_WALL and T_WALL not in (slot(x - 1, y), slot(x + 1, y)):
                    k = g.X_A if slot(x, y - 1) != T_WALL else g.X_C if slot(x, y + 1) != T_WALL else g.X_B
                    out[y * w + x] = X[k] + 1
    # a plank on the hidden top row (the room above's last one) can't be seen from here, under the HUD: it is drawn
    # again a row lower, so there is something to jump for (the front ends only draw this map; nothing is there)
    for x in range(w):
        if slot(x, 0) in (5, 15) and slot(x, 1) == -1:
            out[w + x] = out[x]
    if grips and theme:
        slots = grip_slots(theme)
        for (x, y), side in grip_corners(data, w, h, coll).items():
            k = (out[y * w + x] - 1, side)
            if out[y * w + x] and k in slots:
                out[y * w + x] = GRIP_FIRST + slots.index(k) + 1
    # the credits' letters (tools/levels/credits.py)
    if letters:
        slots = letter_slots(theme)
        for x0, y0, style, text in credits.parse_letters(letters):
            for i, r, t in credits.letter_cells(text, style, theme):
                out[(y0 + r) * w + x0 + i] = slots[t] + 1 if t else 0
    return out


@lru_cache(None)
def letter_slots(theme):
    """Where the letters the credits show in this region go in its tile sheet: {tile: position}. After the sheet's own
    positions, then in places of the scenery and house kits that none of the region's rooms uses."""
    used, props = set(), []
    for name in load_campaign()["levels"]:
        m, tl, actors, coll, p = load_level(name)
        if p.get("theme") == theme:
            used.update(g - 1 for g in gfx_map(tl["data"], tl["width"], tl["height"], coll, theme))
            if p.get("letters"):
                props.append(p["letters"])
    tiles = credits.letter_tiles(theme, props)
    free = [*range(GATE_KIT + GATE_KIT_N, TILE_POSITIONS)] + [i for i in (*range(34, 40), *range(52, 56), *range(56, 88), *range(96, 128), *range(GATE_KIT, GATE_KIT + 12))
                                                             if i not in used]
    if len(tiles) > len(free):
        raise SystemExit(f"{theme}: the credits need {len(tiles)} letter tiles, there is room for {len(free)}")
    return dict(zip(tiles, free))
