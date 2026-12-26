#!/usr/bin/env python3
"""Draws a whole area (levels/src/<area>.txt) with the game's tiles, as one picture, for judging a layout:
rooms outlined, Kaela's start yellow, walkers red, flyers pink, pickups magenta, the way out white, waypoints blue.
Run tools/levels/rooms.py first (it reads the area's rooms' tilesets).  python3 tools/levels/preview.py AREA OUT.png [SCALE]"""
import glob
import json
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.campaign import load_level
from tools.assets.tiles import gfx_map, theme_tiles
from tools.levels import rooms as rm


def render(area, scale=1):
    path = os.path.join(rm.SRC, area + ".txt")
    head, grid = rm.parse(path)
    width = max(len(l) for l in grid)
    grid = [l.ljust(width, ".") for l in grid]
    data = [t + 1 if t else 0 for row in rm.area_tiles(head, grid) for t in row]
    _m, _tl, _a, coll, _p = load_level(os.path.basename(sorted(glob.glob(os.path.join(rm.ROOMS, area + "_*.tmj")))[0]))
    h = len(grid)
    gm = gfx_map(data, width, h, coll, head["theme"])
    src = theme_tiles(head["theme"])                         # with the grips and ragged edges the game adds
    src.info["transparency"] = 0
    sheet = src.convert("RGBA")
    sw = sheet.size[0]
    sky = json.load(open(os.path.join(ROOT, "art", "backdrops", "backdrops.json")))[head["theme"]]["sky"]
    c0 = tuple(int(sky[len(sky) // 2][1].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    im = Image.new("RGB", (width * 16, h * 16), c0)
    for y in range(h):
        for x in range(width):
            sl = gm[y * width + x] - 1            # gfx_map gives sheet position + 1, 0 = nothing
            if sl < 0:
                continue
            ox, oy = (sl % (sw // 16)) * 16, (sl // (sw // 16)) * 16
            tile = sheet.crop((ox, oy, ox + 16, oy + 16))
            im.paste(tile, (x * 16, y * 16), tile)
    d = ImageDraw.Draw(im)
    marks = {"P": (255, 255, 0), "w": (255, 40, 40), "v": (255, 140, 200), "H": (255, 0, 255), "F": (255, 200, 0),
             "D": (0, 255, 255), "E": (255, 255, 255)}
    for y, row in enumerate(grid):
        for x, c in enumerate(row):
            if c in marks:
                d.rectangle([x * 16 + 3, y * 16 + 3, x * 16 + 12, y * 16 + 12], outline=marks[c], width=2)
            elif c in rm.WAYMARKS:
                d.text((x * 16 + 4, y * 16 + 2), c, fill=(120, 160, 255))
    for b, a, z in rm.room_specs(head):
        d.rectangle([a * 16, (b * 15 + 1) * 16, (z + 1) * 16 - 1, (b * 15 + 16) * 16 - 1], outline=(255, 255, 255))
    if scale != 1:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    return im


if __name__ == "__main__":
    render(sys.argv[1], float(sys.argv[3]) if len(sys.argv) > 3 else 1).save(sys.argv[2])
