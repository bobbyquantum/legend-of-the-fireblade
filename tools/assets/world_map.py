"""The world map (art/map, made by tools/art/map/build_map.py): the picture, the route, the stops and their marker."""
import json
import os

from PIL import Image

from tools.assets.paths import MAP_DIR

# colours 240-255 (24-bit): set here, drawn by the game
MAP_TRAIL, MAP_PATH_DARK, MAP_PATH, MAP_OUTLINE = 240, 241, 242, 243
MAP_VISITED, MAP_VISITED_HI, MAP_FUTURE, MAP_FUTURE_HI = 244, 245, 246, 247
MAP_CUR, MAP_CUR_HI, MAP_HALO = 248, 249, 250
MAP_RESERVED = {MAP_TRAIL: 0xf4e2b8, MAP_PATH_DARK: 0x701008, MAP_PATH: 0xff5a20, MAP_OUTLINE: 0x2a1408,
                MAP_VISITED: 0xe0a020, MAP_VISITED_HI: 0xfff4b0, MAP_FUTURE: 0x7c6c5c, MAP_FUTURE_HI: 0xc8bca8,
                MAP_CUR: 0xc03008, MAP_CUR_HI: 0xffa030, MAP_HALO: 0x5a2808}
MAP_PULSE_TO = [0xffd020, 0xffffff, 0xffc040]   # 248-250 at the top of the pulse

# marker, 9x9 centred on the stop: 1 outline, 2 body, 3 highlight, 4 halo (current stop only)
MAP_MARKER = [
    "..4.4.4..",
    ".4.111.4.",
    "4.12221.4",
    ".1233221.",
    "4122222.4",
    ".1222221.",
    "4.12221.4",
    ".4.111.4.",
    "..4.4.4..",
]


def map_assets():
    im = Image.open(os.path.join(MAP_DIR, "map.png"))
    assert im.size == (320, 256) and im.mode == "P"
    idx = im.tobytes()
    pal = im.getpalette()[:768]
    pal += [0] * (768 - len(pal))
    pal24 = [(pal[i * 3] << 16) | (pal[i * 3 + 1] << 8) | pal[i * 3 + 2] for i in range(256)]
    for k, v in MAP_RESERVED.items():
        pal24[k] = v
    info = json.load(open(os.path.join(MAP_DIR, "path.json")))
    marker = [[".1234".index(c) for c in row] for row in MAP_MARKER]
    return idx, pal24, info, marker
