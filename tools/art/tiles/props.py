"""The small things that stand on the ground, pixelled by hand: skulls, crates, toadstools, graves, braziers.

finish(theme, sheet) paints them over the plainer ones of make_tiles.py, at the same sheet positions: 40-47 the set
dressing gfx_map scatters on ledges, 6 the bush, 7 the grass tuft (or rubble), 14 and 48-50 the fire and its flicker
frames. All of it is only drawn, never collided with.

Each piece is drawn as text, one letter a pixel, standing on the bottom of its tile. The letters are roles, and PLAN
says which of the region's colours plays each: h l m d from light to dark, k the outline, and a few of its own.
"""
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from tools.art.fire import flames  # noqa: E402

ART = {
    "skull": """
.....kkkkk......
....khhhllk.....
...khhllllmk....
..khhlllllmdk...
..khllllllmdk...
..klkkllkkmdk...
..klkkllkkmdk...
...kllkkllmk....
...kkmllmmkk....
....klklkmk.....
....kmkmkdk.....""",
    "bones": """
.kk.............
khlk........kk..
klllkkkkkkkkhlk.
.klhhhllllllllk.
.klmmmmmmmmmmmk.
kllmkkkkkkkklmmk
kmdk.......klmdk
.kk.........kkk.""",
    "rocks": """
......kkkk......
....kkhhllkk....
...khhlllmmmk...
..khhlllmmmmdk..
..khlllmmmmddk..
.kkllmmmmmdddkk.
khlkkmmmddddkhlk
kllmdkmmdddkllmk
kmmddkkkkkkkmmdk""",
    "crate": """
..kkkkkkkkkkkk..
..khlllllllmdk..
..klkkkkkkkkdk..
..klkhlmmmhkdk..
..klklhlmhmkdk..
..klkmlhhmmkdk..
..klkmmhhlmkdk..
..klkmhmlhlkdk..
..klkhmmmlhkdk..
..klkkkkkkkkdk..
..kmddddddddddk.""",
    "barrel": """
.....kkkkkk.....
....khlllmmk....
...kkkkkkkkkk...
...khllmmmddk...
...kBBbbbbbbk...
..khllkmmkmddk..
..khllkmmkmddk..
..khllkmmkmddk..
..khllkmmkmddk..
...kBBbbbbbbk...
...khllmmmddk...
....kkkkkkkk....""",
    "stump": """
....kkkkkkkk....
...khhlllhhhk...
..khhlhhhlhhhk..
..kkhhlllhhkkk..
..klkkkkkkkkdk..
..kllmkmmdmddk..
..klmmkmmdmddk..
.kllmkmmmmkmddk.
kllmkkmmkmmkkddk
kkkk.kmkkkmk.kkk""",
    "sword": """
.......kk.......
......khdk......
.......gk.......
.......gk.......
...kkkkgkkkkk...
...khhgggggdk...
...kkkkgdkkkk...
......khmk......
......khmk......
......khmk......
......khmk......
......khmk......
......khmk......
.....kkhmkk.....
....kddddddk....""",
    "stone": """
....kkkkkkk.....
...khlllmmmk....
..khllllllmdk...
..khlkkkklmdk...
..khllllllmdk...
..khlkkklllmdk..
..khlllllkmdk...
..klllkkkkmdk...
..kllllllmmdk...
..kmlllllmddk...
.kkmmmmmmdddkk..
.kddmmddddddddk.""",
    "cross": """
......kkkk......
......khmk......
...kkkkhmkkkk...
...khhhllmmdk...
...kmmmlmdddk...
...kkkkhmkkkk...
......khmk......
......khmk......
......kldk......
......klmk......
.....kklmkk.....
....kllmmddk....""",
    "candles": """
.......f........
.......F........
......fFf.......
..f....k........
..F...khlk...f..
.fFf..klmk...F..
..k...klmk..fFf.
.khk..klmk...k..
.klk..klmk..khk.
.klkkkklmkkkklmk
kllmmmmmmmmmmmdk""",
    "toadstools": """
...kkkkk........
..krrwwrk.......
.krwrrrrdk......
krrrrwrrddk.kkk.
krwrrrrrwdkkrwrk
.kksshmmkkkrrrdk
...kshmk..kkskk.
...kshmk...kshk.
..kksshmk..kshmk""",
    "flowers": """
...p............
..pcp....p......
...p....pcp.....
...s.....p...p..
.d.sd....s..pcp.
..ds..d.ds...p..
...s...dsd..ds..
.d.sd...sd...sd.
.dssd.d.s.dd.s.d
d.dsdd.dsd.ddsd.""",
    "urn": """
....kkkkkkk.....
...khhllmmdk....
....kkkkkkk.....
....khlmmdk.....
...khllmmmdk....
..khllgmgmmdk...
..khlgmgmgmdk...
..khllmmmmmdk...
...klllmmmdk....
....klmmmdk.....
.....kkkkk......
....khlmmdk.....""",
    "rubble": """
................
........kkkk....
...kkkkkhllmkk..
..khhlllkmmdklk.
.khlllmmmkkkmmdk
kkkllmmmddkhlmdk
khlkkkkkkkhllmmk""",
    "bowl": """
..kkkkkkkkkkkk..
..khhllllmmmdk..
...kklmmmmdkk...
.....kkmdkk.....
......kmdk......
.....kllmddk....""",
    "post": """
.....kkkkkk.....
.....klmmdk.....
......kmdk......
......kldk......
......kldk......
......kldk......""",
}

# (piece, colours): the letters of `keys`, then a hex digit each. "tuft" and "bush" are grown, not drawn.
PLAN = {
    "village": {41: ("barrel", "hlmdbB", "443289"), 42: ("tuft", "b82"), 43: ("crate", "hlmd", "4382"),
                44: ("rocks", "hlmd", "a98b"), 45: ("sword", "hmdg", "a983"), 47: ("skull", "hlmd", "aa98")},
    "forest": {6: ("bush", "8567", "c"), 7: ("tuft", "567"),
               40: ("flowers", "pcsd", "cf65"), 41: ("toadstools", "rwdshm", "cfbffa"), 42: ("tuft", "567", 14),
               43: ("flowers", "pcsd", "f765"), 44: ("stump", "hlmd", "a432"), 45: ("rocks", "hlmd", "a998"),
               46: ("tuft", "567"), 47: ("flowers", "pcsd", "df65")},
    "cave": {7: ("toadstools", "rwdshm", "ef9eaa"), 41: ("toadstools", "rwdshm", "675fe4"), 42: ("bones", "hlmd", "eea9"), 43: ("rocks", "hlmd", "a998"),
             45: ("skull", "hlmd", "eea9"), 46: ("toadstools", "rwdshm", "5768a4"), 47: ("tuft", "567")},
    "mountain": {6: ("bush", "b567", "3"), 7: ("tuft", "567"), 40: ("tuft", "b56"), 41: ("flowers", "pcsd", "fe75"),
                 42: ("rocks", "hlmd", "fa98"), 43: ("stone", "hlmd", "fa98"), 45: ("flowers", "pcsd", "cf75"),
                 46: ("bones", "hlmd", "f43e"), 47: ("tuft", "567", 14)},
    "city": {6: ("barrel", "hlmdbB", "e7924a"), 7: ("rubble", "hlmd", "a432"), 40: ("crate", "hlmd", "e792"),
             41: ("barrel", "hlmdbB", "e7924a"), 42: ("tuft", "597"), 43: ("rocks", "hlmd", "a432"),
             44: ("crate", "hlmd", "7792"), 45: ("skull", "hlmd", "faa4"), 46: ("candles", "hlmdfF", "fa43ef"),
             47: ("tuft", "59e", 13)},
    "ice": {6: ("bush", "239a", "f"), 7: ("tuft", "39a"), 42: ("rocks", "hlmd", "a983"), 43: ("tuft", "9a6", 12),
            45: ("skull", "hlmd", "f645"), 47: ("sword", "hmdg", "f983")},
    "keep": {6: ("urn", "hlmdg", "a9887"), 7: ("bones", "hlmd", "fea9"), 40: ("skull", "hlmd", "ffea"),
             41: ("candles", "hlmdfF", "fea97f"), 42: ("stone", "hlmd", "a998"), 43: ("bones", "hlmd", "fea9"),
             44: ("cross", "hlmd", "a998"), 45: ("tuft", "236", 13), 46: ("rocks", "hlmd", "a998"),
             47: ("sword", "hmdg", "a983")},
}

# The fire in an iron bowl or on a post: the stand, its colours, the flame from cool to hot. The village, ice and keep
# burn without one (make_tiles.flame).
FIRE = {
    "forest": ("bowl", "9988", (12, 10, 15, 15)), "cave": ("post", "4433", (12, 14, 15, 15)),
    "mountain": ("bowl", "9988", (12, 14, 4, 15)), "city": ("bowl", "a433", (12, 14, 6, 15)),
}


def draw(name, keys, cols):
    look = {".": 0, "k": 1}
    look.update({k: int(c, 16) for k, c in zip(keys, cols)})
    rows = ART[name].strip("\n").split("\n")
    a = np.zeros((16, 16), np.uint8)
    for y, row in enumerate(rows):
        for x, c in enumerate(row[:16].ljust(16, ".")):
            a[16 - len(rows) + y, x] = look[c]
    return a


def tuft(cols, tall, seed):
    """Blades that bend: wide and dark at the foot, one pixel and light at the tip."""
    r = random.Random(seed)
    c = [int(x, 16) for x in cols]
    a = np.zeros((16, 16), np.uint8)
    roots = [1, 13, 3, 11, 5, 9, 7, 8, 4, 12]
    for i, x0 in enumerate(roots):
        h = r.randint(tall - 4, tall - 1) if i < 6 else tall
        h = max(3, h - abs(x0 - 7) // 2)
        lean = (x0 - 7.5) * 0.35 + r.uniform(-1.5, 1.5)
        for k in range(h):
            f = k / max(1, h - 1)
            x = int(round(x0 + lean * f * f))
            tone = c[0] if f < 0.3 else c[1] if f < 0.75 or i % 3 == 0 else c[2]
            if 0 <= x < 16:
                a[15 - k, x] = tone
            if f < 0.45 and 0 <= x + 1 < 16:
                a[15 - k, x + 1] = c[0]
    return a


def bush(cols, berry, seed):
    """Clumps of leaves from the back to the front, each lit from the upper left."""
    r = random.Random(seed)
    dark, d, m, l = (int(x, 16) for x in cols)
    a = np.zeros((16, 16), np.uint8)
    spots = [(5, 7), (9, 6), (12, 9), (3, 10), (7, 9), (11, 12), (2, 13), (5, 13), (8, 13), (13, 14), (9, 10)]
    for cx, cy in spots:
        for y in range(16):
            for x in range(16):
                q = ((x - cx) / 3.2) ** 2 + ((y - cy) / 2.8) ** 2
                if q > 1.15:
                    continue
                lit = -(x - cx) * 0.5 - (y - cy) * 0.8 + ((x * 3 + y * 5) % 4 - 1.5) * 0.45
                a[y, x] = dark if q > 0.8 and lit < 0.6 else l if lit > 1.5 else m if lit > 0 else d
    for _ in range(4):
        x, y = r.choice(spots[3:])
        a[min(14, y), x] = int(berry, 16)
    return a


def fire(theme, phase):
    name, cols, fl = FIRE[theme]
    a = draw(name, "hlmd", cols)
    foot = 16 - len(ART[name].strip("\n").split("\n"))
    w = 12 if name == "bowl" else 10
    heat = flames.flame_frames(w, foot + 2, 4, seed=7, rise=4, fat=1.3, tongues=0.8)[phase][1:] ** 1.4
    idx = flames.despeckle(flames.to_indices(heat, list(fl), cut=0.14))
    x0 = 8 - w // 2
    part = a[:foot + 1, x0:x0 + w]
    part[idx > 0] = idx[idx > 0]
    a[foot] = np.where(draw(name, "hlmd", cols)[foot] > 0, draw(name, "hlmd", cols)[foot], a[foot])
    return a


def finish(theme, sheet):
    out = sheet.copy()

    def put(pos, a):
        out[pos // 8 * 16:pos // 8 * 16 + 16, pos % 8 * 16:pos % 8 * 16 + 16] = a

    for pos, spec in PLAN.get(theme, {}).items():
        if spec[0] == "tuft":
            put(pos, tuft(spec[1], spec[2] if len(spec) > 2 else 9, pos * 31 + len(theme)))
        elif spec[0] == "bush":
            put(pos, bush(spec[1], spec[2], pos))
        else:
            put(pos, draw(*spec))
    if theme in FIRE:
        for phase, pos in enumerate((14, 48, 49, 50)):
            put(pos, fire(theme, phase))
    return out
