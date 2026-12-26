#!/usr/bin/env python3
"""Draws the in-game HUD (the top 16 lines): art/hud/hud.png and art/hud/hud.json.

Icons come from art/hud/icons_src.png (8 generated pixel-art icons, 64 px cells: heart, empty heart, flame orb,
ice orb, water orb, sword, horned skull, key), shrunk to HUD size and keyed off their dark glow. Frames and the gold
rule are drawn here. Everything is then reduced to 16 colours (colour 0 black): the HUD's own palette, which the
copper loads for the HUD lines only.

hud.png is 320x32:
  rows 0-15   the HUD with every part shown (hearts row empty, magic frame + flame orb, boss frame + skull, rule);
                 the boss's parts are shown in a row of their own at the foot of the screen, the frame made longer
  rows 16-31  x 0-15 a full heart, x 16-31 an empty one (16x16 cells, drawn at each heart's x);
              x 32-47 Kaela's head, one for each extra life she has left;
              x 112-127 the magic icon once she has ice (fire and ice orbs split on the diagonal)
hud.json: palette, where the parts are, and the bars' row colours (palette indices).
build_assets.py turns both into Amiga data (planar) and copies them for Godot.
"""
import json, os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "art", "hud")

HEARTS = {"x": 6, "pitch": 10, "w": 9}                           # up to T_MAX_HP (10) hearts
MAGIC = {"region": [112, 200], "icon": 113, "bar": [130, 64]}    # bar: x, width (T_MAGIC_MAX * 4)
BOSS = {"region": [200, 320], "icon": 202, "bar": [220, 94]}
BOSS_ROW = {"icon": 144, "bar": [164, 150]}                        # in a fight, at the foot of the screen (hud.inc.c)
LIVES = {"right": 316, "pitch": 10, "tight_right": 320, "tight": 8, "gold": 208}    # her heads: where they end, px apart (tight: 7 or 8 of them)
BAR_Y, ICON = 5, 12                                              # bar insides rows 5-10; icons 12 px, rows 2-13

GOLD_D, GOLD, GOLD_L, OUTLINE = (90, 52, 16), (168, 116, 28), (244, 204, 100), (20, 8, 4)
FILL = {"magic": [(255, 220, 72)] * 2 + [(244, 124, 16)] * 2 + [(184, 56, 0)] * 2,
        "boss": [(255, 90, 64)] * 2 + [(200, 28, 28)] * 2 + [(106, 12, 12)] * 2}
EMPTY = [(76, 66, 80)] + [(44, 36, 48)] * 4 + [OUTLINE]


# her head, facing right: H L R D her hair from light to dark, S T her skin and its shade, E her eye
HEAD = """
..LRRR..
.LHHLRR.
LHLLRRRR
RLRRSSRD
RLRSSSS.
RRDSSES.
LRDSSSSS
RLRDSST.
RRLRDSS.
LRRDTS..
RLRD.SS.
.RRD...."""
HEAD_COLOURS = {"H": (253, 198, 21), "L": (235, 98, 19), "R": (209, 31, 6), "D": (131, 26, 11), "S": (229, 206, 171),
                "T": (168, 116, 28), "E": (20, 8, 4)}


def icon(src, k, size):
    c = src.crop((k * 64, 0, k * 64 + 64, 64))
    bb = c.convert("L").point(lambda v: 255 if v > 50 else 0).getbbox()
    c = c.crop(bb)
    s = size / max(c.size)
    c = c.resize((max(1, round(c.size[0] * s)), max(1, round(c.size[1] * s))), Image.BOX)
    return c


def paste_keyed(img, ic, x, y):
    """the icon's dark glow and outline go to black (the HUD's background)"""
    for j in range(ic.size[1]):
        for i in range(ic.size[0]):
            r, g, b = ic.getpixel((i, j))
            if 0.3 * r + 0.59 * g + 0.11 * b > 48 or max(r, g, b) > 110:
                img.putpixel((x + i, y + j), (r, g, b))


def frame(img, x, w):
    """gold bevelled frame round a bar of width w at x (inside rows BAR_Y..BAR_Y+5)"""
    x0, x1, y0, y1 = x - 2, x + w + 1, BAR_Y - 2, BAR_Y + 7
    for xx in range(x0, x1 + 1):
        img.putpixel((xx, y0), OUTLINE); img.putpixel((xx, y1), OUTLINE)
        img.putpixel((xx, y0 + 1), GOLD_L if xx < x1 - 1 else GOLD); img.putpixel((xx, y1 - 1), GOLD_D)
    for yy in range(y0, y1 + 1):
        img.putpixel((x0, yy), OUTLINE); img.putpixel((x1, yy), OUTLINE)
        if y0 < yy < y1:
            img.putpixel((x0 + 1, yy), GOLD_L if yy < y1 - 1 else GOLD_D)
            img.putpixel((x1 - 1, yy), GOLD_D)
    for r in range(6):
        for xx in range(x, x + w):
            img.putpixel((xx, BAR_Y + r), EMPTY[r])
    for xx in (x0 + 1, x1 - 1):                 # rivets
        img.putpixel((xx, BAR_Y + 2), GOLD_L); img.putpixel((xx, BAR_Y + 3), GOLD)


def main():
    src = Image.open(os.path.join(OUT, "icons_src.png")).convert("RGB")
    rgb = Image.new("RGB", (320, 32), (0, 0, 0))
    for x in range(320):                        # gold rule under the HUD
        rgb.putpixel((x, 14), GOLD_D if x < 4 or x > 315 else GOLD)
    for x in range(8, 316, 16):
        rgb.putpixel((x, 14), GOLD_L)
    for k in (0, 1):                            # hearts
        ic = icon(src, k, HEARTS["w"])
        paste_keyed(rgb, ic, k * 16, 16 + 2 + (ICON - ic.size[1]) // 2 + 1)
    for part, k in ((MAGIC, 2), (BOSS, 6)):     # flame orb, horned skull
        ic = icon(src, k, ICON)
        paste_keyed(rgb, ic, part["icon"], 2 + (ICON - ic.size[1]) // 2)
        frame(rgb, *part["bar"])
    # once she has the Frostbite (ice, and the water wave): the magic icon becomes a flame orb and an ice orb split
    # on the diagonal, its cell at rows 16-31 above the magic icon's own x (main.c / main.gd draw it over rows 0-13)
    fire, ice = icon(src, 2, ICON), icon(src, 3, ICON)
    both = fire.copy()
    for j in range(both.size[1]):
        for i in range(both.size[0]):
            if i + j > both.size[0] - 1 and i < ice.size[0] and j < ice.size[1]:
                both.putpixel((i, j), ice.getpixel((i, j)))
    paste_keyed(rgb, both, MAGIC["icon"], 16 + 2 + (ICON - both.size[1]) // 2)
    # bar fill colours on a hidden strip so they get palette entries
    for i, c in enumerate(FILL["magic"] + FILL["boss"]):
        rgb.putpixel((40 + i, 31), c)
    q = rgb.quantize(16, method=Image.Quantize.MEDIANCUT, kmeans=3, dither=Image.Dither.NONE)
    pal = [tuple(q.getpalette()[i * 3:i * 3 + 3]) for i in range(16)]
    # colour 0 must be black (the HUD's background, the sky's colour 0 under it)
    z = min(range(16), key=lambda i: sum(pal[i]))
    px = q.load()
    for y in range(32):
        for x in range(320):
            v = px[x, y]
            px[x, y] = 0 if v == z else (z if v == 0 else v)
    pal[0], pal[z] = (0, 0, 0), pal[0]
    q.putpalette([v for c in pal for v in c])
    for i in range(12):
        q.putpixel((40 + i, 31), 0)

    def near(c):
        return min(range(1, 16), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], c)))
    for y, row in enumerate(HEAD.split()):       # (in the palette as it is)
        for x, c in enumerate(row):
            if c != ".":
                q.putpixel((32 + x, 18 + y), near(HEAD_COLOURS[c]))
    os.makedirs(OUT, exist_ok=True)
    q.save(os.path.join(OUT, "hud.png"))
    json.dump({"palette": ["#%02x%02x%02x" % c for c in pal],
               "hearts": HEARTS, "magic": MAGIC, "boss": BOSS, "boss_row": BOSS_ROW, "lives": LIVES, "bar_y": BAR_Y,
               "bar_fill": {k: [near(c) for c in v] for k, v in FILL.items()},
               "bar_empty": [near(c) for c in EMPTY]},
              open(os.path.join(OUT, "hud.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
