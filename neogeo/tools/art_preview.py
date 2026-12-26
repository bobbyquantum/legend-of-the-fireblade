"""Screens put together from the built files alone (C ROM, S ROM, gfx.c's tables read back through the C compiler), as the
chips would: preview_<region>.png and all of them in preview_regions.png, preview_cuts.png, preview_screens.png, preview_fix.png,
preview_sheets.png."""
import ctypes
import os
import subprocess
import sys

import numpy as np
from PIL import Image

import art_core as A
import art_text as T
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.campaign import load_campaign, load_level
from tools.assets.sheets import BOSS_ART, ENEMY_SHEETS, SHEETS, sheet_index
from tools.assets.tiles import TILE_POSITIONS
from tools.assets.world_map import map_assets

BOTTOM = 24                                     # the first screen line shown


class Lib:
    def __init__(self, out):
        so = os.path.abspath(os.path.join(out, "gfx_host.so"))
        subprocess.check_call(["gcc", "-shared", "-fPIC", "-w", "-O0", "-o", so, os.path.join(out, "gfx.c")])
        self.l = ctypes.CDLL(so)
        self.c1, self.c2, self.s1 = (open(os.path.join(out, f), "rb").read() for f in ("c1.bin", "c2.bin", "s1.bin"))
        self.cache = {}
        self.pal = np.zeros((256, 16, 3), np.uint8)
        self.map = (ctypes.c_uint16 * (1 << 20)).in_dll(self.l, "ng_map")

    def tile(self, n):
        if n not in self.cache:
            self.cache[n] = A.decode(self.c1, self.c2, n)
        return self.cache[n]

    def draw(self, im, x, y, a, b, base=0, flip=0, frame=0):
        n = a | (b >> 4 & 15) << 16
        if b & 8:
            n = (n & ~7) | (n + frame) & 7
        elif b & 4:
            n = (n & ~3) | (n + frame) & 3
        t = self.tile(n)
        if b & 2:
            t = t[::-1]
        if (b ^ flip) & 1:
            t = t[:, ::-1]
        H, W = im.shape[:2]
        x0, x1, y0, y1 = max(x, 0), min(x + 16, W), max(y, 0), min(y + 16, H)
        if x0 >= x1 or y0 >= y1:
            return
        t = t[y0 - y:y1 - y, x0 - x:x1 - x]
        m = t > 0
        im[y0:y1, x0:x1][m] = self.pal[(b >> 8) + base & 255][t[m]]

    def palettes(self, slot, n, p):
        w = np.array(p[:n * 16]).reshape(n, 16)
        self.pal[slot:slot + n] = np.round(A.from_word(w)).astype(np.uint8)


class Frame(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short), ("w", ctypes.c_uint8), ("h", ctypes.c_uint8), ("map", ctypes.c_ulong)]


class Sheet(ctypes.Structure):
    _fields_ = [("f", ctypes.POINTER(Frame)), ("n", ctypes.c_uint8), ("box_w", ctypes.c_uint8), ("pal", ctypes.c_uint8), ("npal", ctypes.c_uint8),
                ("colours", ctypes.POINTER(ctypes.c_uint16))]


class Layer(ctypes.Structure):
    _fields_ = [("y", ctypes.c_short), ("rows", ctypes.c_uint8), ("cols", ctypes.c_uint8), ("rate", ctypes.c_uint8), ("map", ctypes.POINTER(ctypes.c_uint16))]


class Backdrop(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint8), ("back", ctypes.c_uint16), ("l", ctypes.POINTER(Layer))]


class Pals(ctypes.Structure):
    _fields_ = [("slot", ctypes.c_uint8), ("count", ctypes.c_uint8), ("colours", ctypes.POINTER(ctypes.c_uint16))]


class RegionPal(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint8), ("p", ctypes.POINTER(Pals))]


class Picture(ctypes.Structure):
    _fields_ = [("cols", ctypes.c_uint8), ("rows", ctypes.c_uint8), ("npal", ctypes.c_uint8), ("map", ctypes.POINTER(ctypes.c_uint16)),
                ("colours", ctypes.POINTER(ctypes.c_uint16))]


def sprite(L, im, sh, k, x, y, left=False, box_w=None):
    f = sh.f[k]
    fx = (sh.box_w if box_w is None else box_w) - f.x - f.w * 16 if left else f.x
    for cx in range(f.w):
        for cy in range(f.h):
            i = (f.map + cx * f.h + cy) * 2
            dx = f.w - 1 - cx if left else cx
            L.draw(im, x + fx + dx * 16, y + f.y + cy * 16, L.map[i], L.map[i + 1], sh.pal, 1 if left else 0)


def picture(L, p):
    L.palettes(32, p.npal, p.colours)
    im = np.zeros((p.rows * 16, p.cols * 16, 3), np.uint8)
    for cx in range(p.cols):
        for cy in range(p.rows):
            i = (cx * p.rows + cy) * 2
            L.draw(im, cx * 16, cy * 16, p.map[i], p.map[i + 1])
    return im


def region(L, theme, ti, level, cam, sheets, things, frame=0):
    im = np.zeros((256, 320, 3), np.uint8)
    rp = (RegionPal * 8).in_dll(L.l, "ng_region_pal")[ti]
    for i in range(rp.n):
        L.palettes(rp.p[i].slot, rp.p[i].count, rp.p[i].colours)
    bd = (Backdrop * 8).in_dll(L.l, "ng_backdrops")[ti]
    im[:] = np.round(A.from_word(bd.back))
    count = np.zeros(256, int)
    for k in range(bd.n):
        l = bd.l[k]
        count[l.y:l.y + l.rows * 16] += 1
        o = cam * l.rate // 16 % (l.cols * 16)
        for cx in range(l.cols * 2):
            x = cx * 16 - o
            if -16 < x < 320:
                for cy in range(l.rows):
                    i = (cx % l.cols * l.rows + cy) * 2
                    L.draw(im, x, l.y + cy * 16, l.map[i], l.map[i + 1], frame=frame)
    m, tl, actors, coll, props = load_level(level)
    w, h = tl["width"], tl["height"]
    names = load_campaign()["levels"]
    cells = (ctypes.POINTER(ctypes.c_uint8) * len(names)).in_dll(L.l, "ng_level_gfx")[names.index(level)]
    tiles = (ctypes.c_uint16 * (8 * (TILE_POSITIONS + 1) * 2)).in_dll(L.l, "ng_tile")
    for ty in range(1, h):
        for tx in range(cam // 16, min(w, cam // 16 + 21)):
            j = (ti * (TILE_POSITIONS + 1) + cells[ty * w + tx]) * 2
            L.draw(im, tx * 16 - cam, ty * 16, tiles[j], tiles[j + 1], frame=frame)
    def ground(x):                              # the floor under x: the lowest one with room to stand on
        tx = min(max((cam + x) // 16, 0), w - 1)
        solid = [coll[tl["data"][ty * w + tx] & 0xff] for ty in range(h)]
        for ty in range(h - 1, 6, -1):
            if solid[ty] and not any(solid[ty - 4:ty]):
                return ty * 16
        return 224
    for s, f, x, y, left in things:
        if y > 1000:                            # 1000 + how high it stands
            y = ground(x + 8) - (y - 1000) % 1000
        sprite(L, im, sheets[s], f, x, y, left)
    return im[BOTTOM:BOTTOM + 224], count


def use(L, *sheets):
    """loads the sheets' palettes"""
    for s in sheets:
        L.palettes(s.pal, s.npal, s.colours)


KAELA = len(SHEETS)                             # ng_sheets after those of SHEETS (build_art.py all_sheets)
WHERE = {"village": ("town_1.tmj", 300), "forest": ("forest_1.tmj", 260), "cave": ("cave_1.tmj", 330), "mountain": ("mountain_1.tmj", 280),
         "city": ("city_1.tmj", 300), "ice": ("ice_1.tmj", 320), "keep": ("keep_1.tmj", 300)}


def show_regions(L, sheets, camp, out):
    """A spot in each region with all that can be there, and a screen's half further on without it."""
    shot = sheet_index("projectiles")
    use(L, sheets[KAELA + 1], sheets[KAELA + 3], sheets[shot])
    hb = [sh["box"][1] if "box" in sh else 0 for sh in SHEETS]
    boss = {v[1]: (sheet_index(k), v[2]) for k, v in BOSS_ART.items()}
    shown = []
    for t, (lv, cam) in WHERE.items():
        ti = camp["theme_order"].index(t)
        a, b, c = (sheet_index(x) for x in ENEMY_SHEETS[t])
        bs, (bw, bh) = boss[t]
        things = [(a, 1, 206, 1000 + hb[a], True), (b, 7, 262, 1000 + hb[b], True), (c, 2, 150, 90, True), (bs, 0, 120, 1000 + bh, True),
                  (KAELA + 1, 2, 24, 2000, False), (KAELA + 3, 1, 78, 130, False)] + [(shot, k, 96 + 22 * k, 44, False) for k in range(1, 9)]
        im, count = region(L, t, ti, lv, cam, sheets, things)
        im2, _ = region(L, t, ti, lv, cam + 160, sheets, [], 3)
        im = np.concatenate([im, im2], 1)
        print(f"{t}: most layers on a line {count.max()}, lines with three: {int((count >= 3).sum())}")
        Image.fromarray(im).resize((1280, 448), 0).save(os.path.join(out, f"preview_{t}.png"))
        shown.append(im)
    Image.fromarray(np.concatenate(shown)).save(os.path.join(out, "preview_regions.png"))


def show_cuts(L, camp, out):
    """The story's pictures, and GAME OVER's."""
    ids = [c for s in camp["stages"] for c in s.get("cut", [])]
    pics = [*(Picture * len(ids)).in_dll(L.l, "ng_cuts"), Picture.in_dll(L.l, "ng_pic_over")]
    sh = Image.new("RGB", (320 * 4 + 12, 164 * ((len(ids) + 4) // 4)))
    for i, p in enumerate(pics):
        sh.paste(Image.fromarray(picture(L, p)), (i % 4 * 324, i // 4 * 164))
    sh.save(os.path.join(out, "preview_cuts.png"))


def show_screens(L, sheets, out):
    """The title with its logo, the map half way, the big lettering."""
    logo, digits, words, alpha, marks = (sheets[KAELA + 14 + k] for k in range(5))
    title = picture(L, Picture.in_dll(L.l, "ng_pic_title"))
    use(L, logo)
    sprite(L, title, logo, 0, 17, 4)
    mp = picture(L, Picture.in_dll(L.l, "ng_pic_map"))
    use(L, marks)
    pts = map_assets()[2]
    for i in range(0, pts["stops"][3], 5):
        sprite(L, mp, marks, 4, *pts["path"][i])
    for i in range(pts["stops"][3], len(pts["path"]), 6):
        sprite(L, mp, marks, 5, *pts["path"][i])
    for i, s in enumerate(pts["stops"]):
        sprite(L, mp, marks, 0 if i < 3 else 2 if i == 3 else 3, *pts["path"][s])
    big = np.zeros((256, 330, 3), np.uint8)
    big[:] = (40, 40, 60)
    use(L, digits)
    for i in range(10):
        sprite(L, big, digits, i, i * 32 + 4, 2)
    use(L, words)
    for i in range(words.n):
        sprite(L, big, words, i, 165, 52 + i * 33)
    use(L, alpha)
    for i in range(alpha.n):
        sprite(L, big, alpha, i, 4 + i % 20 * 16, 184 + i // 20 * 24)
    s = Image.new("RGB", (980, 260))
    for k, im in enumerate((title, mp, big)):
        s.paste(Image.fromarray(im), (324 * k, 0))
    s.resize((1960, 520), 0).save(os.path.join(out, "preview_screens.png"))


class FixScreen:
    """A picture of the fix layer, 32 x 20 tiles."""

    def __init__(self, L, back):
        self.s1 = L.s1
        pal = np.array((ctypes.c_uint16 * 256).in_dll(L.l, "ng_fix_pal")).reshape(16, 16)
        self.pal = np.round(A.from_word(pal)).astype(np.uint8)
        self.im = np.zeros((160, 256, 3), np.uint8)
        self.im[:] = back

    def put(self, n, x, y, p):
        t = T.fix_decode(self.s1, n)
        self.im[y * 8:y * 8 + 8, x * 8:x * 8 + 8][t > 0] = self.pal[p][t[t > 0]]

    def icon(self, name, x, y):
        for k in range(4):
            self.put(T.FIX[name] + k, x + (k & 1), y + (k >> 1), 7)

    def text(self, s, x, y, p, small=False):
        for i, ch in enumerate(s):
            if small:
                self.put(ord(ch), x + i, y, p)
            else:
                self.put(T.FIX_TEXT_TOP + ord(ch), x + i, y, p)
                self.put(T.FIX_TEXT_BOTTOM + ord(ch), x + i, y + 1, p)


def show_fix(L, out):
    """The fix layer: its tiles, 32 a row, each in a palette that suits it, and a screen made of them."""
    every = FixScreen(L, (60, 60, 90))
    for i in range(20 * 32):
        p = 4 if 0x200 <= i < 0x206 else 5 if 0x206 <= i < 0x214 else 7 if 0x214 <= i < 0x240 else 8 if 0x240 <= i < 0x24a else 9 if i >= 0x260 else 0
        every.put(i, i % 32, i // 32, p)
    demo, F = FixScreen(L, (60, 90, 130)), T.FIX
    for i in range(6):
        n = F["HEART_FULL"] if i < 3 else F["HEART_HALF"] if i == 3 else F["HEART_EMPTY"]
        demo.put(n, 1 + i, 1, 4)
        demo.put(n + 1, 1 + i, 2, 4)
    for icon, p, x in (("ICON_FIRE", 5, 10), ("ICON_SKULL", 6, 20)):
        demo.icon(icon, x - 2, 1)
        demo.put(F["BAR_LEFT"], x, 1, p)
        for i in range(6):
            demo.put(F["BAR_FILL"] + (8 if i < 3 else 5 if i == 3 else 0), x + 1 + i, 1, p)
        demo.put(F["BAR_RIGHT"], x + 7, 1, p)
    demo.text("SCORE 0123450  HI 999990", 1, 4, 0, True)
    demo.text("Credits 02 (small font!) ?", 1, 5, 1, True)
    demo.text("The quick brown fox jumps", 1, 7, 0)
    demo.text("OVER THE LAZY DOG 0123456789", 1, 9, 1)
    demo.text("Fire! Water, ice?", 1, 11, 12)
    demo.text("Neve...", 20, 11, 10)
    for y in range(6):
        for x in range(12):
            r, c = 0 if y == 0 else 2 if y == 5 else 1, 0 if x == 0 else 2 if x == 11 else 1
            demo.put(F["BOX_TL"] + r * 3 + c, 1 + x, 13 + y, 8)
    demo.text("> START", 3, 15, 1)
    for q, n in enumerate(("FIRE", "ICE", "WATER", "SKULL", "GOLD", "HEART", "HEART_HALF")):
        demo.icon("ICON_" + n, 14 + q * 2, 14)
    for k in range(16):
        demo.put(F["WIPE"] + k, 14 + k, 17, 9)
    Image.fromarray(np.concatenate([every.im, demo.im], 1)).resize((1536, 480), 0).save(os.path.join(out, "preview_fix.png"))


def show_sheets(L, sheets, out):
    """The first frames of every sheet that moves, a row each."""
    rows = []
    for i in [1, *range(3, KAELA + 14)]:
        s = sheets[i]
        if not s.n:
            continue
        use(L, s)
        frames = s.f[:min(s.n, 14)]
        cw, ch = max(f.w for f in frames) * 16, max(f.h for f in frames) * 16
        im = np.zeros((ch, 1540, 3), np.uint8)
        im[:] = (70, 74, 90)
        for j, f in enumerate(frames):
            if (j + 1) * cw <= 1540:
                sprite(L, im, s, j, j * cw - f.x, -min(f.y for f in frames))
        rows.append(im)
    Image.fromarray(np.concatenate(rows)).save(os.path.join(out, "preview_sheets.png"))


def main(out):
    L, camp = Lib(out), load_campaign()
    sheets = (Sheet * (KAELA + 32)).in_dll(L.l, "ng_sheets")
    show_regions(L, sheets, camp, out)
    show_cuts(L, camp, out)
    show_screens(L, sheets, out)
    show_fix(L, out)
    show_sheets(L, sheets, out)
