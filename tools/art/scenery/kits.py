#!/usr/bin/env python3
"""Painted scenery kits: the village's burning houses and the forest's trees, cut from generated paintings
(art/scenery/src/house.png, tree.png) into 16x16 tiles in the region's 16 playfield colours.

    python3 tools/art/scenery/kits.py [PREVIEW.png]

Writes art/tiles/kits/<theme>.png (128x64: 32 tile positions, index 0 see-through) and pastes each into its
region's tile sheet art/tiles/<theme>.png as positions 56-87 (tools/art/tiles/make_tiles.py does the same when it
redraws the sheets). tools/assets/build_assets.py gfx_map picks the pieces for each house (map 'W' walls under an 'R'
roof) and tree ('L' leaves, 'T' trunk) from its neighbours; only drawing uses them, collisions are unchanged.

House kit: a wall is two-tile bays (window halves M1|M2, timber posts at the seams) between corner tiles, a
plain timber column P and a door column; storeys are two rows (T1 T2 upstairs, B1 B2 downstairs with the stone
footing), stacked from the bottom. Tree kit: canopy pieces picked from the painted canopy's own edges (so the
leafy outline is the painting's), bark, the fork under the canopy and the root flare at the foot.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.palettes import rgb, to_lab  # noqa: E402

SRC = os.path.join(ROOT, "art", "scenery", "src")
TILES = os.path.join(ROOT, "art", "tiles")
KITS = os.path.join(TILES, "kits")

FIRST = 56          # the kit's first position in a region's sheet (build_assets.TILE_POSITIONS covers it)
COUNT = 32

# house kit positions (offsets from FIRST); build_assets.gfx_map uses the same numbers
H_ROOF = 0          # L, M1, M2, R
H_WALL = 4          # + row * 4 + col; rows T1 T2 B1 B2, cols L M1 M2 R
H_PUP = 20          # plain column, upstairs T1, T2
H_DOOR = 22         # door column, B1, B2
H_PDOWN = 24        # plain column, downstairs B1, B2

# tree kit positions
C_TL, C_T, C_TR, C_L, C_M, C_R, C_BL, C_B, C_BR = range(9)
C_M2, C_M3, C_T2, C_B2, C_CAPL, C_CAP, C_CAPR, C_BTRUNK = range(9, 17)
K_T1, K_T2, K_FORK, K_BASE, K_ROOTL, K_ROOTR = range(17, 23)


def load(name):
    return Image.open(os.path.join(SRC, name)).convert("RGBA")


def cut(im, box, size):
    """Resample a box of the painting to size (w, h): premultiplied, so the see-through edge stays clean."""
    a = np.array(im.crop(box)).astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    out = []
    for c in range(4):
        out.append(np.array(Image.fromarray(a[..., c]).resize(size, Image.LANCZOS)))
    o = np.dstack(out)
    al = np.clip(o[..., 3], 0, 255)
    rgbv = np.where(al[..., None] > 1, o[..., :3] * 255 / np.maximum(al[..., None], 1), 0)
    return np.dstack([np.clip(rgbv, 0, 255), al]).astype(np.float32)


def quantise(a, palette, use=None, alpha=128, contrast=1.0, gain=1.0):
    """RGBA float array -> palette indices (0 where see-through), nearest colour in OKLab among `use`."""
    cols = np.array([rgb(c) for c in palette])
    idxs = list(use) if use else list(range(1, 16))
    lab = to_lab(cols[idxs])
    px = np.clip(a[..., :3].reshape(-1, 3) * gain, 0, 255)
    if contrast != 1.0:
        m = px.mean(0)
        px = np.clip((px - m) * contrast + m, 0, 255)
    d = ((to_lab(px)[:, None, :] - lab[None, :, :]) ** 2).sum(-1)
    idx = np.array(idxs)[d.argmin(1)].reshape(a.shape[:2])
    idx[a[..., 3] < alpha] = 0
    return idx.astype(np.uint8)


# --- houses ---------------------------------------------------------------------------------------------------------

HOUSE_COLOURS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]     # the village's browns, fire and ash; not its skin, steel or white


# The painted house is burning; elsewhere it is whole: its plaster panels (in the painting) are laid on again in clean
# colours, (body, shade, light) of the region's own.
PANELS = [(74, 150, 145, 344), (555, 150, 607, 344), (640, 150, 702, 344), (918, 150, 961, 344), (984, 298, 1081, 344),
          (1104, 150, 1174, 344), (74, 386, 145, 560), (357, 386, 474, 560), (918, 386, 943, 560),
          (918, 386, 1079, 405), (1077, 386, 1079, 560), (918, 545, 1079, 560), (1104, 386, 1174, 560)]
PLASTER = {"forest": (10, 14, 10), "cave": (14, 10, 14), "mountain": (4, 3, 4), "city": (14, 7, 14), "ice": (5, 9, 4),
           "keep": (10, 9, 10)}


def replaster(q, mask, theme):
    """Panels in `mask` in the region's plaster: shaded under the beam above and down the left, a few cracks."""
    body, shade, light = PLASTER[theme]
    h, w = q.shape
    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            c = body
            if y == 0 or not mask[y - 1, x] or x == 0 or not mask[y, x - 1]:
                c = shade
            elif (x * 7 + y * 13 + (x * y) % 5) % 23 == 0:
                c = shade
            q[y, x] = c
    return q


def house_kit(palette, theme=None):
    im = load("house.png")          # 1246x679: thatch eave 0-150, upstairs 150-385, downstairs 385-585, stone to 679
    up, down = (150, 385), (385, 679)
    bay = (885, 1175)               # a window bay, both storeys, posts at both ends
    lcol, rcol = (40, 185), (1060, 1205)
    pcol_up, pcol_down = (555, 700), (330, 475)
    door = (540, 710)
    tiles = [None] * COUNT

    panels = np.zeros((im.height, im.width, 4), np.uint8)
    for x0, y0, x1, y1 in PANELS:
        panels[y0:y1, x0:x1] = 255
    panels = Image.fromarray(panels, "RGBA")

    def piece(x0, x1, ys, w):
        a = cut(im, (x0, ys[0], x1, ys[1]), (w, 32))
        a[..., 3] = np.where(cut(panels, (x0, ys[0], x1, ys[1]), (w, 32))[..., 3] > 120, 254, 255)     # 254: plaster
        return a

    # roof: the eave row, ends with the thatch's own rounded corners
    roof = (20, 158)
    tiles[H_ROOF + 0] = cut(im, (0, roof[0], 145, roof[1]), (16, 16))
    mid = cut(im, (300, roof[0], 590, roof[1]), (32, 16))
    tiles[H_ROOF + 1], tiles[H_ROOF + 2] = mid[:, :16], mid[:, 16:]
    tiles[H_ROOF + 3] = cut(im, (1101, roof[0], 1246, roof[1]), (16, 16))
    for s, ys in enumerate((up, down)):
        L = piece(*lcol, ys, 16)
        B = piece(*bay, ys, 32)
        R = piece(*rcol, ys, 16)
        for half in range(2):
            row = s * 2 + half
            sl = slice(half * 16, half * 16 + 16)
            tiles[H_WALL + row * 4 + 0] = L[sl]
            tiles[H_WALL + row * 4 + 1] = B[sl, :16]
            tiles[H_WALL + row * 4 + 2] = B[sl, 16:]
            tiles[H_WALL + row * 4 + 3] = R[sl]
    P = piece(*pcol_up, up, 16)
    tiles[H_PUP], tiles[H_PUP + 1] = P[:16], P[16:]
    D = piece(*door, down, 16)
    tiles[H_DOOR], tiles[H_DOOR + 1] = D[:16], D[16:]
    Q = piece(*pcol_down, down, 16)
    tiles[H_PDOWN], tiles[H_PDOWN + 1] = Q[:16], Q[16:]
    out = []
    for t in tiles:
        if t is None:
            out.append(np.zeros((16, 16), np.uint8))
            continue
        q = quantise(t, palette, HOUSE_COLOURS, contrast=1.1)
        out.append(replaster(q, t[..., 3] == 254, theme) if theme else q)
    # the roof's ends and top keep the thatch's ragged outline; the walls are solid
    for k in (H_ROOF, H_ROOF + 1, H_ROOF + 2, H_ROOF + 3):
        out[k] = quantise(tiles[k], palette, HOUSE_COLOURS, contrast=1.1)
        if theme == "ice":                               # snow lying on the thatch
            for x in range(16):
                rows = np.flatnonzero(out[k][:, x])
                n = (4, 5, 5, 6, 5, 4, 4, 3, 4, 5, 7, 6, 5, 5, 4, 3)[x]
                for i, y in enumerate(rows[:n]):
                    out[k][y, x] = 15 if i == 0 else 6 if i == n - 1 else 7
    return out


# --- trees ----------------------------------------------------------------------------------------------------------

def tree_kit(palette):
    im = load("tree.png")           # 1025x708: canopy to ~y 480, trunk 430-610 wide, roots 250-800 at the foot
    S = 12                          # canopy scale: leaf clumps of ~5 px
    small = cut(im, (0, 0, im.width, im.height), (im.width // S, im.height // S))
    al = small[..., 3] > 128
    h, w = al.shape
    # canopy only: leave out the trunk's columns below the crown's middle
    tx0, tx1, ty0 = 405 // S, 645 // S, 300 // S
    canopy = al.copy()
    canopy[ty0:, tx0:tx1] = False
    canopy[480 // S:, :] = False

    def score(x, y, want):
        """want: per side (top, bottom, left, right) True = that edge is open (see-through), False = leafy."""
        win = canopy[y:y + 16, x:x + 16]
        if win.shape != (16, 16):
            return None
        s = 0.0
        edges = {"t": win[0], "b": win[-1], "l": win[:, 0], "r": win[:, -1]}
        for k, op in want.items():
            e = edges[k]
            if op:
                s += e.mean() * 4           # want it see-through
            else:
                s += (1 - e.mean()) * 8     # must be full of leaves
        # the open sides should be mostly see-through near them, the inside leafy
        s += (1 - win[4:12, 4:12].mean()) * 6
        if not any(want.values()):
            s += (1 - win.mean()) * 10
        return s

    def best(want, avoid=()):
        cands = []
        for y in range(0, h - 15):
            for x in range(0, w - 15):
                sc = score(x, y, want)
                if sc is not None and all(abs(x - ax) + abs(y - ay) > 6 for ax, ay in avoid):
                    cands.append((sc, x, y))
        cands.sort()
        return cands[0][1], cands[0][2]


    def W(t=False, b=False, l=False, r=False):
        return {"t": t, "b": b, "l": l, "r": r}

    picks = {
        C_TL: W(t=True, l=True), C_T: W(t=True), C_TR: W(t=True, r=True),
        C_L: W(l=True), C_M: W(), C_R: W(r=True),
        C_BL: W(b=True, l=True), C_B: W(b=True), C_BR: W(b=True, r=True),
        C_CAPL: W(t=True, b=True, l=True), C_CAP: W(t=True, b=True), C_CAPR: W(t=True, b=True, r=True),
    }
    tiles = [None] * COUNT
    used = []
    for k, want in picks.items():
        x, y = best(want, used)
        used.append((x, y))
        tiles[k] = small[y:y + 16, x:x + 16].copy()
        tiles[k][..., 3] = np.where(canopy[y:y + 16, x:x + 16], tiles[k][..., 3], 0)
    for k, base in ((C_M2, C_M), (C_M3, C_M), (C_T2, C_T), (C_B2, C_B)):
        x, y = best(picks[base], used)
        used.append((x, y))
        tiles[k] = small[y:y + 16, x:x + 16].copy()
        tiles[k][..., 3] = np.where(canopy[y:y + 16, x:x + 16], tiles[k][..., 3], 0)
    # bark: the trunk at about 12 px wide in a 16 px tile, stretched a little upright
    tiles[K_T1] = cut(im, (405, 430, 645, 550), (16, 16))
    tiles[K_T2] = cut(im, (405, 490, 645, 610), (16, 16))
    tiles[K_FORK] = cut(im, (405, 300, 645, 440), (16, 16))
    tiles[K_BASE] = cut(im, (405, 560, 645, 708), (16, 16))
    tiles[K_ROOTL] = cut(im, (165, 560, 405, 708), (16, 16))
    tiles[K_ROOTR] = cut(im, (645, 560, 885, 708), (16, 16))
    # canopy bottom where the trunk comes out: the bottom piece with the fork's top half under it
    b = tiles[C_B].copy()
    fk = cut(im, (405, 330, 645, 450), (16, 16))
    m = (b[..., 3] < 128) & (fk[..., 3] >= 128)
    b[m] = fk[m]
    tiles[C_BTRUNK] = b
    # leaves in the forest's foliage colours and darks; the moonlit teal goes to the light greens
    leafy = [1, 2, 5, 6, 7, 8]
    bark = [1, 2, 3, 4, 5, 6, 8, 9, 11, 14]
    out = []
    for k, t in enumerate(tiles):
        if t is None:
            out.append(np.zeros((16, 16), np.uint8))
        elif k < K_T1:
            out.append(quantise(t, palette, leafy, contrast=1.15, gain=1.35))
        else:
            out.append(quantise(t, palette, bark, contrast=1.1))
    settle(out)
    return out


CROWN = [       # leaves hanging over the top of the trunk (8 dark, 5 shade, 6 leaf, 7 lit; dots leave the bark)
    "8558655856558658",
    "5665856585665565",
    "8576588568576588",
    ".855885.8855885.",
    "..88.85..858.88.",
    "......8...8.....",
]


def settle(tiles):
    """The tree's foot joined to the ground: roots carried down to the tile's last line, and grass grown up in front of
    them (tools/art/tiles/ground.py root_ground carries them on into the earth below)."""
    for k, left in ((C_BL, True), (C_BR, False)):       # the crown's lower corners rounded off
        for y in range(7, 16):
            n = (0, 1, 1, 2, 3, 3, 5, 7, 9)[y - 7]
            tiles[k][y, :n] = 0 if left else tiles[k][y, :n]
            if not left:
                tiles[k][y, 16 - n:] = 0
    fork = tiles[K_T1].copy()                            # the trunk's top: bark spreading a little, under the leaves
    fork[:6, 1] = np.where(fork[:6, 1] == 0, 8, fork[:6, 1])
    fork[:6, 14] = np.where(fork[:6, 14] == 0, 8, fork[:6, 14])
    for y, row in enumerate(CROWN):
        for x, c in enumerate(row):
            if c != ".":
                fork[y, x] = int(c)
            elif y < 5 and fork[y, x]:
                fork[y, x] = 8 if y < 4 else 11
    tiles[K_FORK] = fork
    for n, (k, blades) in enumerate(((K_ROOTL, "0010211002310121"), (K_BASE, "1203110021012011"), (K_ROOTR, "1210132001120100"))):
        t = tiles[k]
        for x in range(16):
            col = np.flatnonzero(t[:, x])
            if len(col) and col[-1] >= 10:
                t[col[-1]:, x] = t[col[-1], x] if col[-1] < 15 else t[15, x]
        near = [(t[8:, max(0, x - 1):x + 2] > 0).any() for x in range(16)]
        for x in range(16):
            h = int(blades[x])
            if h and near[x]:
                t[16 - h:, x] = 6
                t[16 - h, x] = 7 if (x + n) % 3 else 6


KITS_BY_THEME = {"village": house_kit, "forest": tree_kit}
# every other region with houses (its villages, the city's tenements, the keep's) gets the house kit too, in its own
# colours, at positions HOUSE_FIRST.. (after the grip corners): the forest's kit slot holds its trees
HOUSE_FIRST = 96
HOUSE_THEMES = ("forest", "cave", "mountain", "city", "ice", "keep")


def sheet_png(tiles, palette):
    a = np.zeros((COUNT // 8 * 16, 128), np.uint8)
    for n, t in enumerate(tiles):
        a[(n // 8) * 16:(n // 8) * 16 + 16, (n % 8) * 16:(n % 8) * 16 + 16] = t
    im = Image.fromarray(a, "P")
    flat = [v for c in palette for v in rgb(c)]
    im.putpalette(flat + [0] * (768 - len(flat)))
    return im


def paste_into_sheet(theme, name=None, first=FIRST):
    """Put art/tiles/kits/<name>.png into the region's sheet at positions first.. (grows the sheet to fit)."""
    kp = os.path.join(KITS, (name or theme) + ".png")
    sp = os.path.join(TILES, theme + ".png")
    if not os.path.exists(kp) or not os.path.exists(sp):
        return
    sheet = Image.open(sp)
    kit = np.array(Image.open(kp))
    a = np.array(sheet)
    rows = max(a.shape[0], (first + COUNT) // 8 * 16)
    b = np.zeros((rows, 128), np.uint8)
    b[:a.shape[0]] = a
    b[first // 8 * 16:(first + COUNT) // 8 * 16] = kit
    im = Image.fromarray(b, "P")
    im.putpalette(sheet.getpalette())
    im.save(sp, transparency=0)


def main():
    camp = json.load(open(os.path.join(ROOT, "levels", "campaign.json")))
    os.makedirs(KITS, exist_ok=True)
    previews = []
    for theme, fn in KITS_BY_THEME.items():
        pal = camp["themes"][theme]["palette"]
        tiles = fn(pal)
        im = sheet_png(tiles, pal)
        im.save(os.path.join(KITS, theme + ".png"), transparency=0)
        paste_into_sheet(theme)
        previews.append(im.convert("RGB").resize((512, 256), Image.NEAREST))
    for theme in HOUSE_THEMES:
        pal = camp["themes"][theme]["palette"]
        im = sheet_png(house_kit(pal, theme), pal)
        im.save(os.path.join(KITS, theme + "_house.png"), transparency=0)
        paste_into_sheet(theme, theme + "_house", HOUSE_FIRST)
        previews.append(im.convert("RGB").resize((512, 256), Image.NEAREST))
    if len(sys.argv) > 1:
        p = Image.new("RGB", (512, 256 * len(previews)))
        for i, im in enumerate(previews):
            p.paste(im, (0, 256 * i))
        p.save(sys.argv[1])
    print("kits", list(KITS_BY_THEME), "houses", list(HOUSE_THEMES))


if __name__ == "__main__":
    main()
