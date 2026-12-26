"""The sheets of frames: enemies, bosses, villagers, shots, shrines (art/mobs), and which of them go where."""
import json
import os

from PIL import Image

from tools.assets.campaign import load_campaign
from tools.assets.encode import pixels
from tools.assets.paths import ART_MOBS, COMMON

# SHEETS, below: every sheet of bobs. "mob": full-colour frames side by side in art/mobs, which get the colours of the
# region they are in ("theme"); "src": role-indexed ones (colour 0 see-through), recoloured with each region's palette.
# "frames" names the frames, in the order the game counts them. "cell" is a frame's size, and "box" the hit box it is
# placed on ("anchor": with its feet, or centred); or ox, oy say where it goes from the box's top left.
MOB_THEMES = {   # each region's enemies (art/mobs, tools/art/mobs/cut.py): two walkers (alternating by spawn), a flyer
    "village": ("orc", "orc", "bat"),
    "forest": ("bandit", "sprout", "hawk"),
    "cave": ("beetle", "beetle", "bat"),
    "mountain": ("raider", "raider", "hawk"),
    "city": ("thug", "thug", "spark"),
    "ice": ("frost_guard", "frost_guard", "frost_wisp"),
    "keep": ("cultist", "cultist", "imp"),
}
VILLAGE_THEMES = ("forest", "cave", "mountain", "city", "ice", "keep")   # regions with a walkable village


def npc_sheet_table(themes):
    return [sheet_index(f"villagers_{t}") if t in VILLAGE_THEMES else -1 for t in themes]


BOSS_ORDER = ["orc_chief", "tree_vine", "rock_monster", "wind_spirit", "storm_lord", "sister", "warlock"]

# painted bosses (art/mobs/<art>.png, cut by tools/art/mobs/cut.py, 12 frames: game.h BF_*), in their arena's region
# colours and file, with the size of their hit box
BOSS_ART = {
    "orc_chief": ("orc_warlord", "village", (40, 80)),
    "tree_vine": ("treant", "forest", (40, 88)),
    "rock_monster": ("golem", "cave", (48, 80)),
    "wind_spirit": ("wind_harpy", "mountain", (40, 72)),
    "storm_lord": ("storm_lord", "city", (36, 72)),
    "sister": ("sister", "ice", (24, 56)),
    "warlock": ("warlock", "keep", (32, 76)),
}


def _boss_sheet(name):
    art, theme, box = BOSS_ART[name]
    js = json.load(open(os.path.join(ART_MOBS, art + ".json")))
    return {"name": name, "mob": art, "theme": theme, "cell": tuple(js["cell"]), "box": box,
            "anchor": "centre" if js["kind"] == "boss_fly" else "feet",
            "frames": js["frames"]}


def _mobs():
    """One sheet per enemy and region (its colours are the region's): 11 frames, walk0-5, attack0-1, hurt, die0-1."""
    out = []
    for theme, names in MOB_THEMES.items():
        for name in sorted(set(names)):
            js = json.load(open(os.path.join(ART_MOBS, name + ".json")))
            flyer = js["kind"] == "flyer"
            out.append({"name": f"{name}_{theme}", "mob": name, "theme": theme, "cell": tuple(js["cell"]),
                        "box": (28, 28) if flyer else (28, 44), "anchor": "centre" if flyer else "feet",
                        "frames": js["frames"]})
    for theme in VILLAGE_THEMES:            # the villagers (tools/art/mobs/villagers.py), in each village's colours
        js = json.load(open(os.path.join(ART_MOBS, "villagers.json")))
        out.append({"name": f"villagers_{theme}", "mob": "villagers", "theme": theme, "cell": tuple(js["cell"]),
                    "box": (24, 52), "anchor": "feet", "frames": js["frames"]})
    return out


# the bosses' shots (tools/art/mobs/shots.py): the frames in the order of game.h SF_*, and what stands in for one that a
# region's sheet hasn't got
SHOT_FRAMES = ["fire", "rock", "roll", "wind", "bolt", "shard", "shard_down", "shard_up", "shard_fall", "shard_rise",
               "orb", "orb_low", "mark", "mark_sky", "vine0", "vine1", "vine2", "vine3", "vine4"]
SHOT_THEMES = [t for _, t, _ in BOSS_ART.values()]


def _shots_sheet(theme):
    js = json.load(open(os.path.join(ART_MOBS, f"shots_{theme}.json")))
    return {"name": f"shots_{theme}", "src": os.path.join(ART_MOBS, f"shots_{theme}.png"), "cell": tuple(js["cell"]), "ox": -10, "oy": -10,
            "frames": js["frames"], "strip": True, "region": theme}


def shot_tables(themes):
    """Per region: its shots' sheet, and each SF_* frame's place in it; -1 none."""
    sheets, frames = [], []
    for t in themes:
        have = _shots_sheet(t)["frames"] if t in SHOT_THEMES else []
        sheets.append(sheet_index(f"shots_{t}") if have else -1)
        for f in SHOT_FRAMES:
            f = f if f in have else f.split("_")[0].replace("roll", "rock")
            frames.append(have.index(f) if f in have else -1)
    return sheets, frames


SHEETS = [
    {"name": "projectiles", "src": os.path.join(COMMON, "projectiles.png"), "cell": 16, "ox": -2, "oy": -2,
     "frames": [(0, i) for i in range(17)]},
    *_mobs(),
    *[_boss_sheet(n) for n in BOSS_ORDER],
    # the golem's boulder armour (tools/art/mobs/chunks.py): drawn centred on the points game_chunk_pos gives
    {"name": "rock_chunks", "mob": "golem_chunks", "theme": "cave", "cell": (48, 48), "box": (48, 48),
     "anchor": "centre", "frames": ["crown", "shoulder_back", "shoulder_front", "hip"], "region": "cave"},
    # the Fireblade's altar in cave_b (tools/art/mobs/altar.py): with the sword in it, then drawn
    {"name": "fireblade_altar", "mob": "fireblade_altar", "theme": "cave", "cell": (64, 88), "box": (64, 88),
     "anchor": "feet", "frames": ["blade", "drawn"], "region": "cave"},
    # the shrines the dash scroll (mountain) and the swordmaster's tome (forest) lie on (tools/art/mobs/shrines.py)
    {"name": "scroll_shrine", "mob": "scroll_shrine", "theme": "mountain", "cell": (48, 64), "box": (48, 64),
     "anchor": "feet", "frames": ["scroll", "taken"], "region": "mountain"},
    {"name": "tome_shrine", "mob": "tome_shrine", "theme": "forest", "cell": (48, 50), "box": (48, 50),
     "anchor": "feet", "frames": ["tome", "taken"], "region": "forest"},
    *[_shots_sheet(t) for t in SHOT_THEMES],
]

# The frame of each attack (A_* order in game.h) for a boss whose sheet has the frames idle0, idle1, attack0, attack1,
# telegraph, defeated, alt A, alt B. The front ends only ask for one that is not in BOSS_ART, and all of them are.
ATTACKS = ["charge", "leap", "vines", "seeds", "throw", "stomp", "feathers", "gust",
           "lightning", "balls", "dash", "ice"]
BOSS_ACT_FRAME = {"sister": {"dash": 6, "ice": 7}, "warlock": {"throw": 7, "gust": 6, "ice": 6}}


def boss_act_frames():
    return [[BOSS_ACT_FRAME.get(b, {}).get(a, 3) for a in ATTACKS] for b in BOSS_ORDER]


# enemies per theme: sheet names for the two walkers and the flyer
ENEMY_SHEETS = {t: tuple(f"{n}_{t}" for n in v) for t, v in MOB_THEMES.items()}


def enemy_sheet_table(themes, k):
    return [sheet_index(ENEMY_SHEETS.get(t, ENEMY_SHEETS["village"])[k]) for t in themes]


def cell_size(sh):
    c = sh["cell"]
    return c if isinstance(c, tuple) else (c, c)


def sheet_image(sh):
    """Frames side by side as one role-indexed P image."""
    if "mob" in sh:                         # full-colour art in its region's colours
        from tools.art.mobs.quantise import quantise
        return quantise(sh["mob"], load_campaign()["themes"][sh["theme"]]["palette"])
    src = Image.open(sh["src"])
    if sh.get("strip"):                     # drawn in the region's palette, frame by frame already
        return src
    c = sh["cell"]
    out = Image.new("P", (c * len(sh["frames"]), c), 0)
    out.putpalette(src.getpalette())
    for i, (r, k) in enumerate(sh["frames"]):
        cell = src.crop((k * c, r * c, k * c + c, r * c + c))
        out.paste(cell, (i * c, 0))
    return out


def sheet_offset(sh):
    if "box" in sh:   # cell centred on the box; feet on its bottom unless anchor is centre
        bw, bh = sh["box"]
        cw, ch = cell_size(sh)
        if sh.get("anchor") == "centre":
            return bw // 2 - cw // 2, bh // 2 - ch // 2
        return bw // 2 - cw // 2, bh - ch
    return sh["ox"], sh["oy"]


def sheet_index(name):
    return next(i for i, sh in enumerate(SHEETS) if sh["name"] == name)


def crop_sheet(im, cs):
    """The Amiga's blitter time goes with a bob's size, so each sheet is cut to the rows its frames use and to equal
    margins of 8 px steps left and right (equal, so the mirrored frames still line up). Returns the cut image (frames
    side by side), the cut's left and top, and the new frame size."""
    c, ch = cs
    px = pixels(im)
    n = im.size[0] // c
    ys = [y for y in range(ch) if any(px[y])]
    xs = [x % c for y in ys for x in range(im.size[0]) if px[y][x]]
    if not ys:
        return im, 0, 0, c, ch
    y0, y1 = ys[0], ys[-1]
    m = min(min(xs), c - 1 - max(xs)) // 8 * 8
    fw, fh = c - 2 * m, y1 - y0 + 1
    out = Image.new("P", (fw * n, fh), 0)
    out.putpalette(im.getpalette())
    for f in range(n):
        out.paste(im.crop((f * c + m, y0, f * c + m + fw, y0 + fh)), (f * fw, 0))
    return out, m, y0, fw, fh
