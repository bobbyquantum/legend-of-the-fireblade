#!/usr/bin/env python3
"""Draws a 16x16 tileset for each region, in the colour roles, with the same 16 slots as art/common/playfield.png.

    python3 tools/art/tiles/make_tiles.py            (from the repo root)

Writes art/tiles/<theme>.png for village, forest, cave, mountain, city, ice and keep: 128x32, indexed, eight tiles to a row,
each pixel a colour role (0 sky, 1 black, 2-4 ground, 5-7 foliage, 8-10 stone, 11 dark cloth, 12 red, 13 steel or ice,
14 creature skin, 15 white), saved with that theme's own colours so it looks right when opened. It also writes
art/tiles/preview.png, a little stretch of level in each theme, to judge them by.

Each slot keeps its job in the levels (gen_content.py's T_*: what's solid, what's a one-way platform, what's backdrop), but
each region draws it as its own thing: the forest's tree trunk is the cave's stalagmite and the city's lamp post. The colour
roles mean different things per theme too (the village's "foliage" is fire orange), so each region picks roles for what they
look like there, not for their names.
"""
import json
import os
import random

import numpy as np
import sys
from typing import NamedTuple
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.fire import flames
from tools.art.scenery import kits
from tools.art.scenery import gate_kit
from tools.art.tiles import ground as finished_ground
from tools.art.tiles import props as finished_props
from PIL import Image

OUT = os.path.join(ROOT, "art", "tiles")

(T_EMPTY, T_GRASS, T_DIRT, T_BRICK, T_MOSSBRICK, T_PLANK, T_BUSH, T_TUFT, T_ROCK, T_TRUNK,
 T_LEAVES, T_DIRT_DARK, T_WALL, T_ROOF, T_FLAME, T_CLOUD) = range(16)
NAMES = ["empty", "ground top", "ground fill", "wall block", "stone top", "platform", "bush", "tuft", "rock", "trunk",
         "leaves", "deep fill", "house wall", "roof", "flame", "cloud"]


# --- drawing on one 16x16 tile (0 is see-through) ---------------------------------------------------------------------------

class Tile:
    def __init__(self, seed):
        self.a = np.zeros((16, 16), np.uint8)
        self.r = random.Random(seed)

    def fill(self, c, x0=0, y0=0, x1=15, y1=15):
        self.a[y0:y1 + 1, x0:x1 + 1] = c

    def speckle(self, base, spots, rate=0.12, y0=0, y1=15):
        """A base colour sprinkled with others, a pixel at a time: it repeats seamlessly, being only noise."""
        for y in range(y0, y1 + 1):
            for x in range(16):
                self.a[y, x] = self.r.choice(spots) if self.r.random() < rate else base

    def pebbles(self, n, dark, mid, light, y0=0, y1=15):
        """Small stones: a lit top-left pixel, a dark one under, and the rest mid; wrapped round the edges."""
        for _ in range(n):
            x, y = self.r.randrange(16), self.r.randrange(y0, y1 + 1)
            w, h = self.r.choice([(2, 2), (3, 2), (2, 1), (3, 3)])
            for j in range(h):
                for i in range(w):
                    yy = y + j
                    if yy > y1:
                        continue
                    self.a[yy, (x + i) % 16] = light if (i, j) == (0, 0) else dark if j == h - 1 else mid
            self.a[min(y + h, y1), (x + w // 2) % 16] = dark

    def top(self, cols, heights, under=None):
        """A top edge across the tile: colour bands from the top (light first), each column `heights[x]` deep, with a
        dark fringe under it of `under`, so grass or snow hangs over the fill."""
        for x in range(16):
            h = heights[x]
            for y in range(h):
                k = min(len(cols) - 1, int(y * len(cols) / max(1, h)))
                self.a[y, x] = cols[k]
            if under is not None and h < 16:
                self.a[h, x] = under

    def bricks(self, mortar, face, hi, lo=None, h=8, w=8, shift=4, chip=0.0, spot=None):
        """Courses of blocks h high and w wide, every other course moved along by `shift`, a light top and left edge, a
        dark mortar line under and right; `lo` shades the lower half, `chip` knocks pixels out of the edges."""
        for y in range(16):
            row = y // h
            for x in range(16):
                bx = (x + (shift if row % 2 else 0)) % w
                by = y % h
                if by == h - 1 or bx == w - 1:
                    c = mortar
                elif by == 0 or bx == 0:
                    c = hi
                elif lo is not None and by >= h - 3:
                    c = lo
                else:
                    c = face
                if spot is not None and c == face and self.r.random() < 0.06:
                    c = spot
                if chip and c == hi and self.r.random() < chip:
                    c = face
                self.a[y, x] = c

    def line(self, x0, y0, x1, y1, c):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x = round(x0 + (x1 - x0) * i / n)
            y = round(y0 + (y1 - y0) * i / n)
            if 0 <= x < 16 and 0 <= y < 16:
                self.a[y, x] = c

    def rect(self, x0, y0, x1, y1, c):
        self.a[max(0, y0):min(16, y1 + 1), max(0, x0):min(16, x1 + 1)] = c

    def ellipse(self, cx, cy, rx, ry, c, wrap=False):
        for y in range(16):
            for x in range(-16 if wrap else 0, 32 if wrap else 16):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    if 0 <= x % 16 < 16:
                        self.a[y, x % 16 if wrap else x] = c

    def shade_ball(self, cx, cy, rx, ry, dark, mid, light, wrap=False):
        """A lumpy ball lit from the top left: a dark rim on the lower right, a light spot up and left."""
        self.ellipse(cx, cy, rx, ry, dark, wrap)
        self.ellipse(cx - 0.6, cy - 0.6, rx - 1, ry - 1, mid, wrap)
        self.ellipse(cx - rx * 0.35, cy - ry * 0.35, max(1, rx * 0.35), max(1, ry * 0.3), light, wrap)

    def outline(self, c=1, sides=(True, True, True, True)):
        """A one-pixel outline round what's drawn, inside the tile, against the see-through; for the things that stand
        alone (bushes, rocks, flames), so they read against any sky. `sides` (left, right, top, bottom) says which edges
        of the tile count as outside, so a tile that joins its neighbours isn't outlined there."""
        a = self.a
        out = a.copy()
        for y in range(16):
            for x in range(16):
                if a[y, x] != 0:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < 16 and 0 <= yy < 16 and a[yy, xx] not in (0, c):
                        out[y, x] = c
                        break
        # Edge pixels that are drawn get the outline colour where the tile ends on an outside side.
        left, right, top, bottom = sides
        self.a = out
        for y in range(16):
            for x in range(16):
                if out[y, x] in (0, c):
                    continue
                if (x == 0 and left) or (x == 15 and right) or (y == 0 and top) or (y == 15 and bottom):
                    out[y, x] = c

    def flip(self):
        self.a = self.a[:, ::-1].copy()


def wavy(r, lo, hi, period=16, phase=None):
    """Column depths for a top edge that repeats every tile: a sum of two waves with whole periods in 16, plus a little
    jitter."""
    phase = r.random() * 6.28 if phase is None else phase
    out = []
    for x in range(16):
        v = 0.6 * np.sin(2 * np.pi * x / 16 + phase) + 0.4 * np.sin(2 * np.pi * x * 3 / 16 + phase * 2)
        out.append(int(round(lo + (hi - lo) * (v * 0.5 + 0.5) + r.choice([0, 0, 0, 1, -1]))))
    return [max(1, min(15, h)) for h in out]


# --- what each region draws in each slot -------------------------------------------------------------------------------------

_FLAME_LOOP = {}


def flame(t, outer, mid, core, tip=15, phase=0):
    """A flame filling the tile, frame `phase` of a 4-frame loop (frame 0 is the still tile): a looping flame from
    tools/art/fire/flames.py (heat eaten by rising turbulence), shaded outer, mid, core, tip from cool to hot."""
    if not _FLAME_LOOP:
        _FLAME_LOOP["f"] = flames.flame_frames(16, 17, 4, seed=7, rise=4, fat=1.35, tongues=0.8)
    heat = _FLAME_LOOP["f"][phase][1:] ** 1.5           # a smaller white-hot core
    idx = flames.despeckle(flames.to_indices(heat, [outer, mid, core, tip], cut=0.14))
    t.a[idx > 0] = idx[idx > 0]


def region_fire(t, theme, look, phase=0):
    """Fire (blue in the ice, purple-white in the keep), standing on the ground or a roof, in flicker frame `phase` 0-3
    (frame 0 is the tile itself; frames 1-3 go at sheet positions 48-50, and the front ends animate them)."""
    sd = look.stone[0]
    w = [0, 0.5, -0.5, 0.25][phase]
    if theme == "village":
        flame(t, 5, 6, 7, phase=phase)
    elif theme == "ice":
        flame(t, 13, 7, 15, phase=phase)
    elif theme == "keep":
        flame(t, 5, 7, 15, phase=phase)
    elif theme == "cave":
        # A torch on a post.
        t.rect(7, 8, 8, 15, 2)
        t.ellipse(7.5 + w, 5 - (phase & 1) * 0.5, 3 - (phase == 2) * 0.5, 4.5 + (phase & 1) * 0.5, 12)
        t.ellipse(7.5 - w, 6, 2, 3 - (phase == 3) * 0.5, 15)
    else:
        # A brazier: an iron bowl with fire.
        t.rect(4, 11, 11, 12, sd)
        t.rect(5, 13, 10, 13, sd)
        t.rect(7, 14, 8, 15, sd)
        t.ellipse(8 + w, 7 - (phase & 1) * 0.5, 3.5 - (phase == 2) * 0.5, 4.5 + (phase & 1) * 0.5, 12)
        t.ellipse(8 - w, 8, 2, 3 - (phase == 3) * 0.5, 15)
    if theme not in ("village", "ice", "keep"):         # an open flame glows into the dark: no outline
        t.outline(sides=(True, True, True, False))


flame_frames = {}


class Look(NamedTuple):
    """What a region's tiles are drawn in: palette indices."""
    ground: tuple           # its earth: dark, mid, light
    top: list               # the top edge, from the surface down
    stone: tuple            # dark, mid, light


LOOKS = {
    "village": Look((2, 3, 4), [10, 9, 3], (8, 9, 10)),
    "forest": Look((2, 3, 4), [7, 6, 5], (8, 9, 10)),
    "cave": Look((2, 3, 4), [7, 6, 5], (8, 9, 10)),
    "mountain": Look((8, 2, 3), [7, 6, 5], (8, 9, 10)),
    "city": Look((2, 3, 4), [10, 9, 8], (8, 9, 10)),
    "ice": Look((2, 3, 4), [15, 7, 6], (8, 9, 10)),
    "keep": Look((2, 3, 4), [10, 9, 8], (8, 9, 10)),
}


def region_seed(theme):
    return sum(map(ord, theme)) * 101


# The tiles, a function each: it draws on the empty tile t.

def ground_top(t, theme, look):
    """Ground top: the fill with the region's top edge over it."""
    gd, gm, gl = look.ground
    sd, sm, sl = look.stone
    t.speckle(gm, [gd, gl], 0.1)
    t.pebbles(4, gd, gm, gl, 6, 15)
    if theme == "village":
        # Trodden earth with a scatter of cobbles, ash grey on top.
        t.top([10, 9], wavy(t.r, 2, 3), under=gd)
        t.pebbles(3, sd, sm, sl, 3, 7)
    elif theme == "city":
        # A cobbled road: rounded setts, a kerb of light along the top.
        t.bricks(1, sm, sl, lo=sd, h=5, w=5, shift=2)
        t.a[0, :] = sl
        t.a[11:, :] = np.where(np.arange(16) % 3 == 0, gd, gm)[None, :]
    elif theme == "keep":
        # Flagstones, big and dark, with cracks.
        t.bricks(1, sm, sl, lo=sd, h=6, w=10, shift=5, chip=0.3)
        t.line(3, 2, 6, 5, sd)
        t.a[12:, :] = gd
    else:
        t.top(look.top, wavy(t.r, 3, 5), under=look.top[-1] if theme != "cave" else 1)
        if theme in ("forest", "mountain"):
            # Blades of grass standing up out of the edge.
            for x in range(1, 16, 3):
                t.a[0, x] = look.top[0]
        if theme == "ice":
            for x in range(0, 16, 5):
                t.a[t.r.randrange(5, 8), x] = 13


def ground_fill(t, theme, look):
    """Ground fill: earth (or rock, or ice) with stones in it."""
    gd, gm, gl = look.ground
    t.speckle(gm, [gd, gl], 0.05 if theme in ("mountain", "ice") else 0.12)
    t.pebbles(6, gd, gm, gl)
    if theme == "ice":
        # One long crack of light through the ice.
        t.line(2, 0, 9, 15, gl)
    if theme == "cave":
        for _ in range(3):
            x, y = t.r.randrange(15), t.r.randrange(15)
            t.a[y, x] = 7
            t.a[y + 1, x] = 6


def wall_block(t, theme, look):
    """Wall block: the solid blocks at the level's ends and ruins."""
    gd, gm, gl = look.ground
    sd, sm, sl = look.stone
    if theme == "ice":
        t.bricks(gd, gm, 15, lo=gm, h=8, w=16, shift=8, spot=gl)
        t.line(2, 2, 6, 5, 15)
    elif theme == "cave":
        t.bricks(1, sm, sl, lo=sd, h=8, w=8, shift=3, chip=0.4)
    elif theme == "forest":
        t.bricks(1, sm, sl, lo=sd, h=8, w=8, shift=4, chip=0.3, spot=5)
    elif theme == "keep":
        t.bricks(1, sm, sl, lo=sd, h=5, w=8, shift=4, chip=0.2)
    elif theme == "village":
        t.bricks(1, sm, sl, lo=sd, h=8, w=8, shift=4, chip=0.25)
        # Soot up the face.
        for y in range(8):
            for x in range(16):
                if t.r.random() < 0.2 * (1 - y / 8):
                    t.a[y, x] = sd
    else:
        t.bricks(1, sm, sl, lo=sd, h=8, w=8, shift=4, chip=0.2)


def stone_top(t, theme, look):
    """Stone top: the same blocks with the region's top on them (moss, snow, ash)."""
    sd, _, sl = look.stone
    wall = Tile(region_seed(theme) + 3)
    wall_block(wall, theme, look)
    t.a = wall.a
    if theme == "city":
        t.a[0:2, :] = sl
        t.a[2, :] = 1
    elif theme == "keep":
        # Battlement-ish: a lighter cap stone.
        t.a[0:3, :] = sl
        t.a[3, :] = sd
    else:
        cap = {"village": [10, 9], "ice": [15, 15, 7], "mountain": [15, 15, 10], "cave": [7, 6, 5]}.get(theme, [7, 6, 5])
        t.top(cap, wavy(t.r, 2, 4), under=None)
        if theme == "cave":
            # Glowing moss drips.
            for x in range(0, 16, 4):
                t.a[4:6, x + 1] = 6


def platform(t, theme, look):
    """Platform (one-way): a ledge to jump through from below."""
    gd, gm, gl = look.ground
    sd, sm, sl = look.stone
    if theme == "city":
        # An iron girder: flanges top and bottom, a web of rivets.
        t.rect(0, 0, 15, 1, 13)
        t.rect(0, 2, 15, 4, sm)
        t.rect(0, 5, 15, 5, sd)
        for x in range(1, 16, 4):
            t.a[3, x] = sl
        for x in range(0, 16, 8):
            t.line(x, 6, x + 3, 11, sd)
            t.line(x + 7, 6, x + 4, 11, sd)
    elif theme == "ice":
        # A shelf of ice with icicles under.
        t.rect(0, 0, 15, 0, 15)
        t.rect(0, 1, 15, 3, 7)
        t.rect(0, 4, 15, 4, 6)
        for x, h in ((1, 4), (5, 7), (9, 3), (12, 6)):
            t.line(x, 5, x, 4 + h, 6)
            t.a[5, x + 1] = 7
    elif theme == "cave":
        # A mine scaffold: a plank on a crossbeam.
        t.rect(0, 0, 15, 0, gl)
        t.rect(0, 1, 15, 3, gm)
        t.rect(0, 4, 15, 4, 1)
        for x in (3, 12):
            t.rect(x, 5, x + 1, 15, gd)
            t.a[5:, x] = gm
    elif theme == "mountain":
        # A rope bridge: slats on two ropes.
        t.rect(0, 1, 15, 1, 11)
        for x in range(0, 16, 4):
            t.rect(x, 2, x + 2, 4, 4)
            t.a[2, x] = 15
            t.a[4, x:x + 3] = 3
        t.rect(0, 5, 15, 5, 11)
    else:
        # Planks: the placeholder's shape, shaded and with nail heads.
        wood = (2, 3, 4) if theme != "keep" else (11, 2, 3)
        t.rect(0, 0, 15, 0, wood[2])
        t.rect(0, 1, 15, 4, wood[1])
        t.rect(0, 5, 15, 5, 1)
        for x in (0, 8):
            t.a[1:5, x] = wood[0]
            t.a[2, x + 2] = 15 if theme == "keep" else sl
        for x in (3, 12):
            t.rect(x, 6, x + 1, 11, wood[0])
            t.a[6:12, x] = wood[1]
        t.a[1:5, 0:16:5] = np.where(t.a[1:5, 0:16:5] == wood[1], wood[0], t.a[1:5, 0:16:5]) if theme == "village" else t.a[1:5, 0:16:5]


def bush(t, theme, look):
    """Bush: a decoration standing on the ground."""
    sd, _, _ = look.stone
    if theme == "village":
        # A hay bale.
        t.rect(1, 6, 14, 15, 3)
        t.rect(1, 6, 14, 7, 4)
        for x in range(2, 14, 3):
            t.line(x, 8, x + 1, 15, 2)
        t.rect(1, 10, 14, 10, 11)
    elif theme == "cave":
        # A cluster of glowing crystals.
        for x, h, w in ((4, 10, 2), (8, 14, 3), (11, 8, 2)):
            for y in range(16 - h, 16):
                for xx in range(x - w, x + w + 1):
                    if abs(xx - x) <= w * (y - (16 - h)) / 3 + 0.3:
                        t.a[y, xx] = 6 if xx < x else 5
            t.line(x, 16 - h, x, 15, 7)
            t.a[16 - h, x] = 15
    elif theme == "ice":
        # A frozen shrub: pale twigs in a lump of snow.
        t.shade_ball(8, 12, 7, 4.5, 6, 7, 15)
        for x0, x1 in ((4, 2), (8, 8), (11, 14)):
            t.line(x0, 11, x1, 4, 13)
    elif theme == "city":
        # A barrel.
        t.rect(3, 4, 12, 15, 3)
        t.rect(3, 4, 4, 15, 2)
        t.rect(11, 4, 12, 15, 2)
        for y in (6, 13):
            t.rect(3, y, 12, y, sd)
        t.rect(5, 4, 10, 4, 4)
    elif theme == "keep":
        # A thorny dead bush.
        t.shade_ball(8, 12, 6.5, 4.5, 5, 6, 7)
        for x0, x1, y1 in ((3, 1, 5), (7, 6, 3), (11, 14, 4)):
            t.line(x0, 10, x1, y1, 11)
    else:
        t.shade_ball(5, 11, 4.5, 4.5, 5, 6, 7)
        t.shade_ball(11, 10, 4.5, 5, 5, 6, 7)
        t.shade_ball(8, 12, 5, 4, 5, 6, 7)
        if theme == "forest":
            for x, y in ((4, 9), (10, 8), (8, 12)):
                t.a[y, x] = 12        # berries
    t.outline()


def tuft(t, theme, look):
    """Tuft: something small on the ground."""
    if theme == "village":
        # Embers and a broken crate.
        t.rect(2, 10, 9, 15, 3)
        t.line(2, 10, 9, 15, 2)
        t.rect(2, 10, 9, 10, 4)
        for x, y in ((11, 13), (13, 11), (12, 8), (14, 14)):
            t.a[y, x] = 6
            t.a[y + 1, x] = 5
        t.a[7, 13] = 7
    elif theme == "cave":
        # Mushrooms.
        for x, h, r in ((4, 7, 3), (10, 9, 4)):
            t.rect(x - 1, 16 - h, x, 15, 15)
            t.ellipse(x, 16 - h, r, 2.2, 14)
            t.ellipse(x - 1, 15.5 - h, r - 1.5, 1, 15)
    elif theme == "ice":
        # Icicles of snow, a tuft.
        for i, x in enumerate((3, 6, 9, 12)):
            t.line(x, 15, x + (1 if i % 2 else -1), 9 + (i % 3), 7 if i % 2 else 15)
    elif theme == "keep":
        # Bones.
        t.line(3, 14, 10, 12, 15)
        t.a[13:15, 2:4] = 15
        t.a[11:13, 10:12] = 15
        t.ellipse(12, 12, 2.5, 2.5, 15)
        t.a[12, 11] = 1
        t.a[12, 13] = 1
    elif theme == "city":
        # Weeds through a crack, and litter.
        for i, x in enumerate((3, 5, 7)):
            t.line(x, 15, x + (1 if i % 2 else -1), 10 + i, 6 if i % 2 else 7)
        t.rect(10, 13, 14, 15, 10)
        t.line(10, 13, 14, 15, 9)
    else:
        for i, x in enumerate((2, 4, 6, 8, 10, 12, 14)):
            t.line(x, 15, x + (1 if i % 2 else -1), 8 + (i * 3) % 5, 6 if i % 2 else 7)
        if theme == "forest":
            t.a[9, 7] = 15                       # a flower
            t.a[8, 7] = 12
    t.outline(sides=(True, True, True, False))


def rock(t, theme, look):
    """Rock: a boulder (the village's a rubble heap, the keep's a skull, the ice's snow-capped)."""
    sd, sm, sl = look.stone
    t.shade_ball(8, 11, 6.5, 4.8, sd, sm, sl)
    t.shade_ball(4, 13, 3.5, 2.8, sd, sm, sl)
    if theme == "ice" or theme == "mountain":
        t.ellipse(7, 7.5, 5, 1.8, 15)
    if theme == "keep":
        t.ellipse(11, 9, 3.3, 3, 15)
        t.a[9, 10] = 1
        t.a[9, 12] = 1
        t.a[11, 11] = 1
    if theme == "cave":
        t.a[9, 9] = 7
        t.a[10, 10] = 6
    t.outline(sides=(True, True, True, False))


def trunk(t, theme, look):
    """Trunk: a column that stacks up (a tree, a stalagmite, a lamp post, an ice pillar, a stone pillar)."""
    gd, gm, gl = look.ground
    sd, sm, sl = look.stone
    if theme == "cave":
        t.rect(4, 0, 11, 15, sm)
        t.rect(4, 0, 5, 15, sl)
        t.rect(10, 0, 11, 15, sd)
        for y in (3, 9, 14):
            t.rect(4, y, 11, y, sd)
    elif theme == "city":
        t.rect(6, 0, 9, 15, sd)
        t.rect(7, 0, 7, 15, sl)
        t.rect(5, 6, 10, 7, sm)
    elif theme == "ice":
        t.rect(4, 0, 11, 15, 6)
        t.rect(4, 0, 5, 15, 15)
        t.rect(10, 0, 11, 15, gm)
        t.line(6, 2, 9, 12, 7)
    elif theme == "keep":
        t.rect(3, 0, 12, 15, sm)
        t.rect(3, 0, 4, 15, sl)
        t.rect(11, 0, 12, 15, sd)
        for x in (6, 9):
            t.rect(x, 0, x, 15, sd)
    else:
        bark = (11, 2, 3) if theme == "mountain" else (gd, gm, gl) if theme == "forest" else (1, 11, 2)
        t.rect(4, 0, 11, 15, bark[1])
        t.rect(4, 0, 4, 15, bark[0])
        t.rect(11, 0, 11, 15, bark[0])
        t.rect(5, 0, 5, 15, bark[2])
        for y in (3, 10):
            t.line(7, y, 9, y + 3, bark[0])
        if theme == "village":
            # Charred: a glowing crack.
            t.line(8, 5, 8, 9, 6)
    t.outline(sides=(True, True, False, False))


def leaves(t, theme, look):
    """Leaves: a canopy that tiles in a block (or the region's equivalent: smoke, hanging roots, ivy, frost, banners)."""
    _, sm, _ = look.stone
    if theme == "village":
        # Smoke: big soft balls of grey.
        for _ in range(6):
            t.shade_ball(t.r.uniform(0, 16), t.r.uniform(0, 16), t.r.uniform(4, 6), t.r.uniform(3.5, 5), 8, 9, 10, wrap=True)
        t.a[t.a == 0] = 8
    elif theme == "keep":
        # A red banner with a dark trim.
        t.rect(2, 0, 13, 15, 12)
        t.rect(2, 0, 3, 15, 11)
        t.rect(12, 0, 13, 15, 11)
        t.ellipse(8, 8, 3, 3, 15)
        t.ellipse(8, 8, 1.6, 1.6, 12)
    else:
        cols = (5, 6, 7)
        for _ in range(9):
            t.shade_ball(t.r.uniform(0, 16), t.r.uniform(0, 16), t.r.uniform(2.5, 4), t.r.uniform(2.5, 3.5), *cols, wrap=True)
        t.a[t.a == 0] = cols[0]
        if theme == "cave":
            # Roots hang through it.
            for x in (3, 11):
                t.a[:, x] = 2
        if theme == "city":
            # Ivy on old stone, the stone showing between.
            for y in range(16):
                for x in range(16):
                    if t.r.random() < 0.18:
                        t.a[y, x] = sm


def deep_fill(t, theme, look):
    """Deep fill: darker, under the ground."""
    gd, gm, _ = look.ground
    t.speckle(gd, [1, gm], 0.12)
    t.pebbles(4, 1, gd, gm)


def house_wall(t, theme, look):
    """House wall (backdrop): the region's buildings."""
    gd, gm, gl = look.ground
    sd, sm, sl = look.stone
    if theme == "village":
        # Timber frame and plaster, a window lit by the fire inside.
        t.speckle(10, [9], 0.08)
        t.rect(0, 0, 1, 15, 2)
        t.rect(0, 14, 15, 15, 2)
        t.line(2, 13, 15, 2, 3)
        t.line(2, 12, 15, 1, 2)
        t.rect(8, 3, 13, 8, 1)
        t.rect(9, 4, 12, 7, 6)
        t.rect(10, 5, 11, 6, 7)
        t.rect(8, 9, 13, 9, 2)
    elif theme == "forest":
        # A woodsman's hut: log courses.
        for y in range(0, 16, 4):
            t.rect(0, y, 15, y + 3, gm)
            t.rect(0, y, 15, y, gl)
            t.rect(0, y + 3, 15, y + 3, gd)
        t.rect(9, 5, 13, 10, 1)
        t.rect(10, 6, 12, 9, 7)
    elif theme == "cave":
        # Mine timbering against rock.
        t.speckle(sm, [sd, sl], 0.15)
        t.rect(0, 0, 2, 15, gm)
        t.rect(13, 0, 15, 15, gm)
        t.rect(0, 0, 15, 2, gm)
        t.rect(0, 2, 15, 2, gd)
    elif theme == "mountain":
        # A stone hut: rough fieldstone.
        t.bricks(sd, sm, sl, h=5, w=7, shift=3, chip=0.3)
        t.rect(9, 5, 13, 10, 1)
        t.rect(10, 6, 12, 9, 4)
    elif theme == "city":
        # A tenement: dark brick, a lit window with bars.
        t.bricks(1, gm, gl, h=4, w=8, shift=4)
        t.rect(5, 3, 11, 11, 1)
        t.rect(6, 4, 10, 10, 15 if random.Random(region_seed(theme)).random() < 0.5 else 4)
        t.rect(8, 4, 8, 10, 1)
        t.rect(6, 7, 10, 7, 1)
        t.rect(4, 12, 12, 12, sl)
    elif theme == "ice":
        # The tower's frosted stone, a slit window.
        t.bricks(sd, sm, sl, h=8, w=8, shift=4)
        t.rect(7, 3, 8, 11, 1)
        t.rect(7, 4, 7, 10, 13)
        t.a[0, :] = 15
    else:
        # The keep's wall: big dark blocks, an arrow slit glowing.
        t.bricks(1, sm, sl, lo=sd, h=8, w=16, shift=8)
        t.rect(7, 2, 8, 12, 1)
        t.rect(7, 4, 7, 10, 12)


def roof(t, theme, look):
    """Roof (one-way): stood on."""
    sd, sm, sl = look.stone
    if theme == "village":
        tiles_c = (11, 12)
    elif theme in ("forest",):
        tiles_c = (2, 4)       # thatch
    elif theme == "keep":
        tiles_c = (sd, sm)
    elif theme == "city":
        tiles_c = (11, sm)
    else:
        tiles_c = (sd, sm)
    for y in range(16):
        for x in range(16):
            t.a[y, x] = tiles_c[0] if (y % 4 == 3 or (x + (y // 4) * 4) % 8 == 0) else tiles_c[1]
    t.a[0, :] = 15 if theme in ("ice", "mountain") else 4 if theme in ("village", "forest") else sl
    if theme in ("ice", "mountain"):
        t.top([15, 15, 10], wavy(t.r, 2, 3))
    if theme == "forest":
        for y in range(1, 16, 2):
            for x in range(16):
                if t.r.random() < 0.3:
                    t.a[y, x] = 3
    if theme == "keep":
        # Crenels: gaps in the top.
        t.a[0:4, 0:4] = 0
        t.a[0:4, 8:12] = 0
        t.a[4, 0:4] = sl
        t.a[4, 8:12] = sl


def cloud(t, theme, look):
    """Cloud (one-way): a platform in the air."""
    sd, sm, sl = look.stone
    if theme in ("mountain", "village", "forest"):
        c = (10, 15, 15) if theme != "village" else (8, 9, 10)
        t.shade_ball(3, 5, 6, 4.5, c[0], c[1], c[2], wrap=True)
        t.shade_ball(11, 4, 6.5, 4.2, c[0], c[1], c[2], wrap=True)
        t.rect(0, 7, 15, 9, c[0])
        t.a[10:, :] = 0
    elif theme == "ice":
        t.rect(0, 0, 15, 3, 7)
        t.a[0, :] = 15
        for x, h in ((2, 5), (7, 8), (12, 4)):
            t.line(x, 4, x, 3 + h, 6)
    else:
        # A floating slab of stone, crumbling at the bottom.
        t.rect(0, 0, 15, 4, sm)
        t.a[0, :] = sl
        t.a[4, :] = sd
        for x in (2, 6, 11):
            t.rect(x, 5, x + 2, 6, sd)
        if theme == "cave":
            t.a[1, 3] = 7
            t.a[2, 10] = 6


DRAWN = [ground_top, ground_fill, wall_block, stone_top, platform, bush, tuft, rock, trunk, leaves, deep_fill, house_wall,
         roof, region_fire, cloud]          # slots 1-15


def tiles_for(theme):
    """The sixteen tiles for one region, as a list of Tile (slot 0 empty)."""
    def tile(slot, draw, *more):
        t = Tile(region_seed(theme) + slot)
        draw(t, theme, LOOKS[theme], *more)
        return t

    flame_frames[theme] = [tile(14, region_fire, phase) for phase in (1, 2, 3)]
    return [Tile(0)] + [tile(slot, draw) for slot, draw in enumerate(DRAWN, 1)]


# --- the ground, redrawn: shaded fill, edges, variants (slots 16-31) ---------------------------------------------------------
# Positions 16-31 of each sheet are extra looks for the ground and walls. They are only drawn, never stored in a level:
# tools/assets/build_assets.py picks one per map cell from its neighbours (an end of a ledge, the soil under a top, deeper soil,
# a random variant), so the levels and the game logic don't change.

EXTRA = ["top b", "top c", "top d", "top left end", "top right end", "fill b", "fill c", "fill d", "under top a",
         "under top b", "fill left side", "fill right side", "deep b", "deep c", "wall b", "wall c",
         "deep under fill a", "deep under fill b"]
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0


def periodic_noise(r, cell=4):
    """Smooth value noise over one tile that repeats every 16 px both ways (so variants meet without seams)."""
    n = 16 // cell
    g = np.array([[r.random() for _ in range(n)] for _ in range(n)])
    out = np.zeros((16, 16))
    for y in range(16):
        for x in range(16):
            fx, fy = x / cell, y / cell
            ix, iy = int(fx), int(fy)
            tx, ty = fx - ix, fy - iy
            tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
            a = g[iy % n, ix % n] * (1 - tx) + g[iy % n, (ix + 1) % n] * tx
            b = g[(iy + 1) % n, ix % n] * (1 - tx) + g[(iy + 1) % n, (ix + 1) % n] * tx
            out[y, x] = a * (1 - ty) + b * ty
    return out


def dither_ramp(v, ramp):
    """Shade values 0..1 (16x16) to ramp colours with a 4x4 ordered dither."""
    k = np.clip(np.floor(v * (len(ramp) - 1) + BAYER4[np.arange(16)[:, None] % 4, np.arange(16)[None, :] % 4]), 0,
                len(ramp) - 1).astype(int)
    return np.array(ramp, np.uint8)[k]


def stones(t, n, sd, sm, sl, outline=1, y0=1, y1=14, big=False):
    """Stones bedded in the fill, kept inside the tile: lit top left, dark lower right, a dark rim under."""
    for _ in range(n):
        w, h = t.r.choice([(4, 3), (3, 2), (5, 3), (3, 3)] + ([(6, 4), (7, 4)] if big else []))
        x, y = t.r.randrange(1, 15 - w), t.r.randrange(y0, max(y0 + 1, y1 - h))
        for j in range(h):
            for i in range(w):
                if (i in (0, w - 1)) and (j in (0, h - 1)):
                    continue                                # rounded corners
                c = sm
                if j == 0 or i == 0:
                    c = sl
                if j == h - 1 or i == w - 1:
                    c = sd
                t.a[y + j, x + i] = c
        for i in range(1, w - 1):
            if y + h < 16:
                t.a[y + h, x + i] = outline


SHARED_SOIL = periodic_noise(random.Random(4242), 8)       # the same broad shading under every variant: no seams


def soil(t, ramp, base=0.5, contrast=0.55, cell=4):
    own = periodic_noise(t.r, cell)
    # the tile's own detail fades out toward its edges, where the shared shading takes over
    e = np.minimum(np.minimum(np.arange(16), 15 - np.arange(16))[:, None], np.minimum(np.arange(16), 15 - np.arange(16))[None, :])
    wgt = np.clip(e / 4, 0, 1)
    low = SHARED_SOIL * (1 - wgt) + own * wgt
    v = base + contrast * (low - 0.5) + 0.1 * (periodic_noise(t.r, 2) - 0.5) - 0.12 * (np.arange(16)[:, None] / 15 - 0.5)
    t.a = dither_ramp(np.clip(v, 0, 0.999), ramp)


def ground_style(theme):
    """Per region: the soil ramp (dark to light), the top's colours (light first), stones, and the deep ramp."""
    return {
        "village": dict(soil=[11, 2, 3, 4], top=[10, 9, 8], stone=(8, 9, 10), deep=[1, 11, 2], grass=False),
        "forest": dict(soil=[11, 2, 3, 4], top=[7, 6, 5], stone=(8, 9, 10), deep=[1, 11, 2], grass=True),
        "cave": dict(soil=[1, 2, 3, 4], top=[7, 6, 5], stone=(8, 9, 10), deep=[1, 2, 3], grass=True),
        "mountain": dict(soil=[11, 8, 2, 3], top=[7, 6, 5], stone=(8, 9, 10), deep=[11, 8, 2], grass=True),
        "city": dict(soil=[11, 2, 3, 4], top=[10, 9, 8], stone=(8, 9, 10), deep=[1, 11, 2], grass=False),
        "ice": dict(soil=[11, 2, 3, 4], top=[15, 7, 6], stone=(8, 9, 10), deep=[11, 2, 3], grass=False),
        "keep": dict(soil=[1, 11, 2, 3], top=[10, 9, 8], stone=(8, 9, 10), deep=[1, 11, 2], grass=False),
    }[theme]


def boulder(t, cx, cy, rx, ry, d, m, l, spec, rim):
    """A smooth rounded rock: a dark rim under, a soft lit face, one specular glint (the Bitmap Brothers shine)."""
    for y in range(16):
        for x in range(16):
            u, v = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
            r2 = u * u + v * v
            if r2 > 1:
                continue
            light = 0.55 - 0.45 * (u * 0.7 + v * 0.7) - 0.25 * r2   # lit from the upper left, darker to the rim
            k = light * 2.6 + BAYER4[y % 4, x % 4] - 0.5
            t.a[y, x] = d if k < 0.5 else m if k < 1.5 else l
    gx, gy = int(cx - rx * 0.45), int(cy - ry * 0.5)
    if 0 <= gx < 16 and 0 <= gy < 16:
        t.a[gy, gx] = spec
    for x in range(16):                                  # a dark line where it sits in the soil
        y = int(cy + ry * np.sqrt(max(0.0, 1 - ((x + 0.5 - cx) / rx) ** 2)))
        if abs(x + 0.5 - cx) < rx * 0.9 and 0 <= y < 16:
            t.a[y, x] = rim


def draw_fill(t, st, theme, depth=0):
    ramp = st["soil"] if depth == 0 else st["deep"]
    if depth:
        # deep ground: calm and dark, with a strata streak or two, so big areas don't buzz
        soil(t, ramp, base=0.38, contrast=0.25)
        for _ in range(t.r.randint(0, 2)):
            y0, ph = t.r.randrange(2, 14), t.r.random() * 6
            for x in range(16):
                y = int(y0 + 1.2 * np.sin(x * 2 * np.pi / 16 + ph))
                if 0 <= y < 16 and BAYER4[y % 4, x % 4] < 0.7:
                    t.a[y, x] = ramp[2]
                if 0 <= y + 1 < 16:
                    t.a[y + 1, x] = ramp[0]
        if t.r.random() < 0.4:
            boulder(t, t.r.uniform(4, 12), t.r.uniform(4, 12), 3, 2, ramp[0], ramp[1], ramp[2], ramp[2], ramp[0])
        return
    soil(t, ramp, base=0.55 - 0.1 * depth)
    sd, sm, sl = st["stone"] if depth == 0 else (st["deep"][0], st["deep"][1], st["deep"][2])
    spec = st.get("spec", 15) if depth == 0 else sl
    for _ in range(t.r.choice((0, 1, 1, 2))):            # smooth boulders, kept inside the tile
        rx = t.r.uniform(2.5, 4.5 if theme in ("mountain", "cave", "keep", "city") else 3.5)
        ry = rx * t.r.uniform(0.6, 0.8)
        cx, cy = t.r.uniform(rx + 0.5, 15.5 - rx), t.r.uniform(ry + 0.5, 14.5 - ry)
        boulder(t, cx, cy, rx, ry, sd, sm, sl, spec, st["soil"][0])
    if depth == 0 and t.r.random() < 0.5:                # a pebble in the soil's own colours
        so = st["soil"]
        boulder(t, t.r.uniform(3, 13), t.r.uniform(3, 13), 1.8, 1.3, so[1], so[2], so[3], so[3], so[0])
    if theme == "cave":
        for _ in range(t.r.randint(0, 2)):                   # glints of crystal
            x, y = t.r.randrange(2, 14), t.r.randrange(2, 14)
            t.a[y, x] = 7
            t.a[y + 1, x] = 6
    if theme == "ice" and t.r.random() < 0.6:                # a crack of light in the ice
        x0 = t.r.randrange(3, 13)
        t.line(x0, t.r.randrange(0, 6), x0 + t.r.randint(-3, 3), t.r.randrange(9, 16), 4)
    if theme == "village" and t.r.random() < 0.5:            # embers in the ash
        t.a[t.r.randrange(3, 13), t.r.randrange(2, 14)] = 6


def draw_top(t, st, theme, ends=(False, False)):
    """Ground top: the fill, then the region's top layer with a lit edge, blades or drips over a shadowed lip."""
    draw_fill(t, st, theme)
    left, right = ends
    hts = wavy(t.r, 3, 5)
    if left:
        hts = [max(h, 0) for h in hts]
    top = st["top"]
    for x in range(16):
        h = hts[x]
        for y in range(h):
            t.a[y, x] = top[0] if y == 0 else top[1] if y < h - 1 else top[2]
        if h < 16:                                       # the lip's shadow, dithered over the soil
            t.a[h, x] = st["soil"][0]
            if (x + h) % 2 == 0 and h + 1 < 16:
                t.a[h + 1, x] = st["soil"][0]
    if st["grass"]:
        for x in range(0, 16, 2):                        # blades standing up out of the edge and hanging down
            if t.r.random() < 0.6:
                t.a[0, x] = top[0]
            hx = (x + t.r.randint(0, 1)) % 16
            if t.r.random() < 0.5:
                t.a[hts[hx]:hts[hx] + 2, hx] = top[2]
    if theme == "ice":
        for x in range(1, 16, 4):                        # icicles under the snow
            hgt = t.r.randint(2, 5)
            t.a[hts[x]:hts[x] + hgt, x] = 13
    if theme in ("village", "city", "keep"):
        stones(t, 2, *st["stone"], outline=1, y0=0, y1=6)  # cobbles / flags in the top
        t.a[0, :] = np.where(t.a[0, :] == 0, top[0], t.a[0, :])
    # rounded ends: cut the corner away and give the side a dark rim
    for side, on in ((0, left), (1, right)):
        if not on:
            continue
        for y in range(16):
            cut = max(0, 3 - y) if y < 4 else 0
            xs = range(cut) if side == 0 else range(16 - cut, 16)
            for x in xs:
                t.a[y, x] = 0
            edge = cut if side == 0 else 15 - cut
            if t.a[y, edge] != 0:
                t.a[y, edge] = top[0] if y < 4 and side == 0 else st["soil"][0] if y >= 4 else top[2]


def draw_under_top(t, st, theme):
    """The fill right under a top: roots or seepage, darker at the very top (the lip's shadow)."""
    draw_fill(t, st, theme)
    for y in range(3):
        for x in range(16):
            if BAYER4[y % 4, x % 4] < 0.6 - y * 0.2:
                t.a[y, x] = st["soil"][0]
    if st["grass"]:
        for _ in range(3):                               # roots
            x = t.r.randrange(1, 15)
            y = 0
            while y < 10:
                t.a[y, x] = st["soil"][1] if theme != "cave" else 5
                y += 1
                x = max(0, min(15, x + t.r.choice((-1, 0, 0, 1))))


def draw_side(t, st, theme, side):
    """Fill on an exposed side: a lit rim on the left, a shadowed one on the right (light from the upper left)."""
    draw_fill(t, st, theme)
    for y in range(16):
        if side == 0:
            t.a[y, 0] = st["soil"][-1]
            if (y % 2) == 0:
                t.a[y, 1] = st["soil"][-1]
        else:
            t.a[y, 15] = st["soil"][0]
            t.a[y, 14] = st["soil"][0] if y % 2 else t.a[y, 14]


def bevel_blocks(t, mortar, d, m, l, spec, h=8, w=16, shift=8, grad=True):
    """Bevelled stone blocks, Bitmap Brothers style: a bright top and left bevel with a glint in the corner, a dark
    bottom and right bevel, a face shaded diagonally from light to dark, black mortar lines."""
    for y in range(16):
        row = y // h
        for x in range(16):
            bx = (x + (shift if row % 2 else 0)) % w
            by = y % h
            if by == h - 1 or bx == w - 1:
                c = mortar
            elif by == 0 or bx == 0:
                c = l
            elif by == h - 2 or bx == w - 2:
                c = d
            else:
                f = (bx / (w - 2) + by / (h - 2)) / 2           # 0 top left .. 1 bottom right
                k = (0.75 - f) * 2.2 + BAYER4[y % 4, x % 4] - 0.5 if grad else 1
                c = m if k < 0.5 else l if k > 1.4 else m
                if grad and k < -0.2:
                    c = d
            t.a[y, x] = c
    for y in range(0, 16, h):                                   # the glint at each block's top left
        for x0 in range(0, 16 + w, w):
            x = (x0 - (shift if (y // h) % 2 else 0)) % 16
            if y + 1 < 16 and x + 1 < 16:
                t.a[y + 1, x + 1] = spec


WALLS = {   # block height, width, shift; colours: mortar, dark, mid, light, glint
    "village": (8, 16, 8, (1, 8, 9, 10, 15)), "forest": (8, 8, 4, (1, 8, 9, 10, 15)), "cave": (8, 16, 5, (1, 8, 9, 10, 7)),
    "mountain": (8, 16, 8, (1, 8, 9, 10, 15)), "city": (8, 16, 8, (1, 8, 9, 10, 15)), "ice": (8, 16, 8, (2, 8, 9, 10, 15)),
    "keep": (8, 16, 8, (1, 8, 9, 10, 14)),
}


def ground_tiles(theme, out):
    """Replace the ground slots (1 top, 2 fill, 11 deep) with shaded ones, and add positions 16-31."""
    st = ground_style(theme)
    seed = sum(map(ord, theme)) * 977

    def T(n):
        return Tile(seed + n * 13)

    h, w, sh, (mo, d, m, l, sp) = WALLS[theme]
    t = T(3); bevel_blocks(t, mo, d, m, l, sp, h, w, sh)
    if theme == "village":                               # soot up the face
        for y in range(8):
            for x in range(16):
                if t.r.random() < 0.18 * (1 - y / 8) and t.a[y, x] != mo:
                    t.a[y, x] = d
    if theme in ("forest", "cave"):                      # moss in the joints
        for _ in range(6):
            x, y = t.r.randrange(16), t.r.randrange(16)
            if t.a[y, x] == mo:
                t.a[y, x] = 5
    out[3] = t
    t = T(4)                                             # stone top: the blocks with the region's top on them
    t.a = out[3].a.copy()
    cap = {"village": [10, 9], "ice": [15, 15, 7], "mountain": [15, 15, 10], "cave": [7, 6, 5], "city": [15, 10],
           "keep": [14, 10]}.get(theme, [7, 6, 5])
    t.top(cap, wavy(t.r, 2, 3) if theme not in ("city", "keep") else [2] * 16, under=1)
    out[4] = t
    t = T(1); draw_top(t, st, theme); out[1] = t
    t = T(2); draw_fill(t, st, theme); out[2] = t
    t = T(11); draw_fill(t, st, theme, depth=1); out[11] = t
    extra = []
    for k in range(3):
        t = T(40 + k); draw_top(t, st, theme); extra.append(t)
    t = T(50); draw_top(t, st, theme, ends=(True, False)); extra.append(t)
    t = T(51); draw_top(t, st, theme, ends=(False, True)); extra.append(t)
    for k in range(3):
        t = T(60 + k); draw_fill(t, st, theme); extra.append(t)
    for k in range(2):
        t = T(70 + k); draw_under_top(t, st, theme); extra.append(t)
    t = T(80); draw_side(t, st, theme, 0); extra.append(t)
    t = T(81); draw_side(t, st, theme, 1); extra.append(t)
    for k in range(2):
        t = T(90 + k); draw_fill(t, st, theme, depth=1); extra.append(t)
    for k in range(2):                                   # wall variants: the base wall with different wear
        t = T(100 + k)
        t.a = out[3].a.copy()
        sd = 8 if theme not in ("ice",) else 2
        for _ in range(6):
            x, y = t.r.randrange(16), t.r.randrange(16)
            if t.a[y, x] not in (1,):
                t.a[y, x] = sd
        if theme in ("forest", "cave", "keep") and k == 0:
            for _ in range(5):                           # moss / lichen
                x, y = t.r.randrange(16), t.r.randrange(10, 16)
                t.a[y, x] = 5
        extra.append(t)
    for k in range(2):                                   # deep soil under ordinary fill: dithered from one to the other
        t = T(110 + k); draw_fill(t, st, theme, depth=1)
        u = Tile(seed + 120 + k); draw_fill(u, st, theme)
        for y in range(16):
            for x in range(16):
                if BAYER4[y % 4, x % 4] > y / 10:
                    t.a[y, x] = u.a[y, x]
        extra.append(t)
    return out + extra


# --- set dressing (positions 40-47): small props the build scatters on ledges -------------------------------------------
PROPS = ["prop %d" % i for i in range(8)]


def p_tuft(t, c, tall=False):
    for i, x in enumerate(range(2, 15, 2)):
        h = (5 + (i * 7) % 4) * (2 if tall else 1)
        lean = (1 if i % 2 else -1) * (1 + i % 2)
        t.line(x, 15, x + lean, 15 - h, c[i % len(c)])


def p_flowers(t, stem, petal, centre, n=3):
    for i in range(n):
        x = 3 + i * 4 + t.r.randint(-1, 1)
        h = t.r.randint(5, 9)
        t.line(x, 15, x + t.r.choice((-1, 0, 1)), 15 - h, stem)
        y = 15 - h
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            if 0 <= x + dx < 16 and 0 <= y + dy < 16:
                t.a[y + dy, x + dx] = petal
        t.a[y, x] = centre


def p_mushrooms(t, cap, light, stalk, n=2):
    for i in range(n):
        x, h, r = 4 + i * (7 if n < 3 else 4) + t.r.randint(-1, 1), t.r.randint(4, 8), t.r.uniform(2.5, 3.8)
        t.rect(x - 1, 16 - h, x, 15, stalk)
        t.ellipse(x, 16 - h, r, 2.2, cap)
        t.ellipse(x - 1, 15.4 - h, r - 1.6, 0.9, light)
        t.a[16 - h, min(15, x + 1)] = light


def p_rocks(t, d, m, l):
    t.shade_ball(6, 13, 4.5, 3.2, d, m, l)
    t.shade_ball(11.5, 14, 2.8, 2.0, d, m, l)


def p_crystals(t, d, m, l, tip=15):
    for x, h, w in ((5, 9, 2), (9, 13, 2), (12, 6, 1)):
        for y in range(16 - h, 16):
            for xx in range(x - w, x + w + 1):
                if 0 <= xx < 16 and abs(xx - x) <= w * (y - (16 - h)) / 2.5 + 0.3:
                    t.a[y, xx] = d if xx > x else m
        t.line(x, 16 - h, x, 15, l)
        t.a[16 - h, x] = tip


def p_bones(t, bone=15, shade=10):
    t.line(2, 14, 9, 13, bone)
    t.a[13:15, 1:3] = bone
    t.a[12:14, 9:11] = bone
    t.ellipse(12.5, 12.5, 2.6, 2.4, bone)
    t.a[12, 12] = 1
    t.a[12, 14] = 1
    t.a[14, 12:14] = shade


def p_skull(t, bone=15, shade=10):
    t.ellipse(8, 11, 3.6, 3.2, bone)
    t.rect(6, 13, 10, 15, bone)
    t.a[11, 6:8] = 1
    t.a[11, 9:11] = 1
    t.a[13, 8] = 1
    t.a[15, 7] = shade
    t.a[15, 9] = shade
    t.a[8:10, 10:12] = shade


def p_crate(t, d, m, l):
    t.rect(2, 6, 13, 15, m)
    t.rect(2, 6, 13, 6, l)
    t.rect(2, 6, 2, 15, l)
    t.rect(13, 6, 13, 15, d)
    t.rect(2, 15, 13, 15, d)
    t.line(3, 7, 12, 14, d)
    t.line(3, 14, 12, 7, d)


def p_barrel(t, d, m, l, band):
    t.rect(4, 5, 11, 15, m)
    t.rect(4, 5, 5, 15, l)
    t.rect(10, 5, 11, 15, d)
    for y in (7, 13):
        t.rect(4, y, 11, y, band)
    t.rect(5, 5, 10, 5, l)


def p_candles(t, wax, flame, core):
    for x, h in ((4, 5), (8, 8), (12, 4)):
        t.rect(x - 1, 16 - h, x, 15, wax)
        t.a[16 - h - 1, x] = flame
        t.a[16 - h - 2, x] = core
        t.a[16 - h - 1, x - 1] = flame


def p_stone(t, d, m, l, cross=False):
    """A gravestone or cairn."""
    if cross:
        t.rect(7, 4, 8, 15, m)
        t.rect(5, 6, 10, 7, m)
        t.a[4:16, 7] = l
        t.a[6, 5:11] = l
    else:
        t.rect(4, 6, 11, 15, m)
        t.ellipse(7.5, 6.5, 4, 2.5, m)
        t.rect(4, 5, 4, 15, l)
        t.rect(11, 6, 11, 15, d)
        t.line(6, 9, 9, 9, d)
        t.line(6, 11, 9, 11, d)


def p_snow(t, d, m, l):
    t.shade_ball(7, 14, 6, 3, d, m, l)
    t.shade_ball(12, 14.5, 3, 2, d, m, l)


def p_embers(t, ash, glow, hot):
    t.shade_ball(8, 14.5, 6, 2.3, 1, ash, ash)
    for x, y in ((5, 14), (8, 13), (11, 14), (7, 15), (10, 15)):
        t.a[y, x] = glow
    t.a[13, 8] = hot
    t.a[11, 9] = glow
    t.a[9, 8] = glow


def p_stump(t, bark_d, bark_m, ring):
    t.rect(4, 9, 11, 15, bark_m)
    t.rect(4, 9, 4, 15, bark_d)
    t.rect(11, 9, 11, 15, bark_d)
    t.ellipse(7.5, 9, 4, 1.5, ring)
    t.a[9, 7:9] = bark_d
    t.line(2, 15, 4, 13, bark_d)
    t.line(13, 15, 11, 13, bark_d)


def p_sword(t, steel, hilt, light):
    t.line(8, 4, 8, 15, steel)
    t.line(9, 5, 9, 15, light)
    t.rect(5, 6, 12, 6, hilt)
    t.rect(8, 1, 9, 5, hilt)


def props_for(theme):
    seed = sum(map(ord, theme)) * 313
    out = []

    def T(n):
        return Tile(seed + n * 17)
    plan = {
        "village": [lambda t: p_embers(t, 8, 6, 7), lambda t: p_barrel(t, 2, 3, 4, 1), lambda t: p_tuft(t, [11, 2]),
                    lambda t: p_crate(t, 11, 2, 3), lambda t: p_rocks(t, 8, 9, 10), lambda t: p_sword(t, 9, 11, 10),
                    lambda t: p_embers(t, 9, 5, 6), lambda t: p_skull(t, 10, 9)],
        "forest": [lambda t: p_flowers(t, 6, 12, 15), lambda t: p_mushrooms(t, 12, 15, 15), lambda t: p_tuft(t, [5, 6, 7], True),
                   lambda t: p_flowers(t, 6, 15, 7), lambda t: p_stump(t, 2, 3, 4), lambda t: p_rocks(t, 8, 9, 10),
                   lambda t: p_tuft(t, [6, 7]), lambda t: p_flowers(t, 5, 13, 15, 2)],
        "cave": [lambda t: p_crystals(t, 5, 6, 7), lambda t: p_mushrooms(t, 6, 7, 4), lambda t: p_bones(t, 14, 9),
                 lambda t: p_rocks(t, 8, 9, 10), lambda t: p_crystals(t, 6, 7, 15), lambda t: p_skull(t, 14, 9),
                 lambda t: p_mushrooms(t, 5, 7, 3, 3), lambda t: p_tuft(t, [5, 6])],
        "mountain": [lambda t: p_tuft(t, [5, 6]), lambda t: p_flowers(t, 5, 15, 14), lambda t: p_rocks(t, 8, 9, 10),
                     lambda t: p_stone(t, 8, 9, 10), lambda t: p_snow(t, 9, 10, 15), lambda t: p_flowers(t, 6, 12, 15, 2),
                     lambda t: p_bones(t, 15, 10), lambda t: p_tuft(t, [6, 7], True)],
        "city": [lambda t: p_crate(t, 2, 3, 4), lambda t: p_barrel(t, 2, 3, 4, 8), lambda t: p_tuft(t, [5, 6]),
                 lambda t: p_rocks(t, 8, 9, 10), lambda t: p_crate(t, 11, 2, 3), lambda t: p_skull(t, 10, 9),
                 lambda t: p_candles(t, 10, 12, 15), lambda t: p_tuft(t, [6, 7], True)],
        "ice": [lambda t: p_snow(t, 6, 7, 15), lambda t: p_crystals(t, 5, 6, 15, 15), lambda t: p_rocks(t, 8, 9, 10),
                lambda t: p_tuft(t, [13, 15]), lambda t: p_snow(t, 5, 6, 7), lambda t: p_skull(t, 15, 6),
                lambda t: p_crystals(t, 8, 9, 10), lambda t: p_sword(t, 13, 11, 15)],
        "keep": [lambda t: p_skull(t, 15, 10), lambda t: p_candles(t, 15, 12, 7), lambda t: p_stone(t, 8, 9, 10),
                 lambda t: p_bones(t, 15, 10), lambda t: p_stone(t, 8, 9, 10, cross=True), lambda t: p_tuft(t, [5, 6], True),
                 lambda t: p_rocks(t, 8, 9, 10), lambda t: p_sword(t, 9, 11, 10)],
    }[theme]
    for i, draw in enumerate(plan):
        t = T(i)
        draw(t)
        t.outline(sides=(True, True, True, False))
        out.append(t)
    return out


GATE_NAMES = ["crate", "thorns", "cracked wall", "wall of fire"]


def gate_tiles(theme, ground):
    """Positions 52-55: the tiles Kaela breaks open (rooms.py X Z K Q). They must read at a glance as breakable:
    the crate a full block of planks, thorns a dark tangle with pale spikes, the cracked wall the region's wall
    block split by a black crack, the wall of fire flames on a glowing ground."""
    seed = sum(map(ord, theme)) * 71
    out = []
    t = Tile(seed)                                       # crate: a whole 16x16 box
    wood = (2, 3, 4) if theme not in ("ice", "keep") else (8, 9, 10)
    d, m, l = wood
    t.fill(m)
    t.rect(0, 0, 15, 0, l); t.rect(0, 0, 0, 15, l); t.rect(15, 0, 15, 15, d); t.rect(0, 15, 15, 15, d)
    t.rect(1, 7, 14, 8, d)
    t.line(1, 1, 14, 14, d); t.line(1, 14, 14, 1, d)
    for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
        t.a[y, x] = 15
    out.append(t)
    t = Tile(seed + 1)                                   # thorns
    t.fill(1)
    for _ in range(9):
        x0, y0 = t.r.randrange(16), t.r.randrange(16)
        x1, y1 = (x0 + t.r.randrange(-9, 10)) % 16, (y0 + t.r.randrange(-9, 10)) % 16
        t.line(x0, y0, x1, y1, 5)
    for _ in range(14):
        x, y = t.r.randrange(16), t.r.randrange(16)
        t.a[y, x] = 15 if t.r.random() < 0.5 else 7
        if y > 0:
            t.a[y - 1, x] = 10
    out.append(t)
    t = Tile(seed + 2)                                   # cracked wall
    t.a = ground[3].a.copy()
    x = 7
    for y in range(16):
        t.a[y, x] = 1
        if y % 3 == 1:
            t.a[y, min(15, x + 1)] = 1
        x = max(3, min(12, x + t.r.choice((-1, 0, 1))))
    for y, xs in ((4, range(2, 7)), (11, range(9, 14))):
        for xx in xs:
            t.a[y, xx] = 1
    out.append(t)
    t = Tile(seed + 3)                                   # wall of fire
    t.fill(11)
    flame(t, 6, 7, 15, phase=0)
    out.append(t)
    return out


def themes():
    with open(os.path.join(ROOT, "levels", "campaign.json")) as f:
        return json.load(f)["themes"]


def rgb12(s):
    s = s.lstrip("#")
    return tuple(int(c, 16) * 17 for c in s) if len(s) == 3 else tuple(bytes.fromhex(s))


def save(theme, tiles, pal):
    rows = (len(tiles) + 7) // 8
    a = np.zeros((rows * 16, 128), np.uint8)
    for n, t in enumerate(tiles):
        a[(n // 8) * 16:(n // 8) * 16 + 16, (n % 8) * 16:(n % 8) * 16 + 16] = t.a
    im = Image.fromarray(a, "P")
    flat = [v for c in pal for v in rgb12(c)]
    im.putpalette(flat + [0] * (768 - len(flat)))
    im.save(os.path.join(OUT, theme + ".png"), transparency=0)
    return a


def preview(sheets, th):
    """A strip of level per theme: the sky's bands, a house, a tree, ground, a ruin, a platform, decorations."""
    W, H = 20, 9
    rows = []
    for name, a in sheets.items():
        pal = [rgb12(c) for c in th[name]["palette"]]
        sky = [rgb12(c) for c in th[name]["sky"]]
        g = [[0] * W for _ in range(H)]
        for x in range(W):
            g[6][x] = T_GRASS
            g[7][x] = T_DIRT
            g[8][x] = T_DIRT_DARK
        for x in (9, 10):
            g[6][x] = 0
            g[7][x] = 0
            g[8][x] = 0
        for y in (3, 4, 5):
            g[y][1] = g[y][2] = g[y][3] = T_WALL
        g[2][1] = g[2][2] = g[2][3] = T_ROOF
        g[1][2] = T_FLAME
        for y in (3, 4, 5):
            g[y][6] = T_TRUNK
        for y in (1, 2):
            for x in (5, 6, 7):
                g[y][x] = T_LEAVES
        g[3][9] = g[3][10] = g[3][11] = T_PLANK
        g[1][13] = g[1][14] = T_CLOUD
        g[5][13] = g[5][14] = T_BRICK
        g[4][13] = g[4][14] = T_MOSSBRICK
        g[5][4], g[5][8], g[5][12], g[5][16], g[5][18] = T_BUSH, T_TUFT, T_ROCK, T_FLAME, T_TUFT
        img = np.zeros((H * 16, W * 16, 3), np.uint8)
        for y in range(H * 16):
            img[y, :] = sky[min(15, y * 16 // (H * 16))]
        for ty in range(H):
            for tx in range(W):
                n = g[ty][tx]
                if not n:
                    continue
                cell = a[(n // 8) * 16:(n // 8) * 16 + 16, (n % 8) * 16:(n % 8) * 16 + 16]
                block = img[ty * 16:ty * 16 + 16, tx * 16:tx * 16 + 16]
                for yy in range(16):
                    for xx in range(16):
                        if cell[yy, xx]:
                            block[yy, xx] = pal[cell[yy, xx]]
        rows.append(img)
    big = np.concatenate(rows, 0)
    Image.fromarray(big).resize((big.shape[1] * 2, big.shape[0] * 2), Image.NEAREST).save(os.path.join(OUT, "preview.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    th = themes()
    sheets = {}
    for name in ("village", "forest", "cave", "mountain", "city", "ice", "keep"):
        ground = ground_tiles(name, tiles_for(name))
        ground += [Tile(0) for _ in range(40 - len(ground))]          # props start at position 40
        frames = flame_frames[name] + [Tile(0)] + gate_tiles(name, ground)   # positions 48-55
        sheets[name] = save(name, ground + props_for(name) + frames, th[name]["palette"])
        kits.paste_into_sheet(name)          # positions 56-87: the painted scenery kit, if the region has one
        if name in kits.HOUSE_THEMES:
            kits.paste_into_sheet(name, name + "_house", kits.HOUSE_FIRST)   # 96-127: the painted house kit
        gate_kit.paste_into_sheet(name)      # 128-167: the painted gates
        path = os.path.join(OUT, name + ".png")                               # last: the finished ground, walls and platforms
        im = Image.open(path)
        done = Image.fromarray(finished_props.finish(name, finished_ground.finish(name, np.array(im))), "P")
        done.putpalette(im.getpalette())
        done.save(path, transparency=0)
    preview(sheets, th)
    with open(os.path.join(OUT, "tiles.json"), "w") as f:
        json.dump({"tile": [16, 16], "columns": 8, "slots": NAMES + EXTRA + [""] * (40 - len(NAMES + EXTRA)) + PROPS +
                   ["flame 1", "flame 2", "flame 3", ""] + GATE_NAMES, "themes": list(sheets),
                   "note": "Indexed by colour role; slot order matches art/common/playfield.png."},
                  f, indent=1)
    print("tiles", list(sheets))


if __name__ == "__main__":
    main()
