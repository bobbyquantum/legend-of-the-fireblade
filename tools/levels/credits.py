#!/usr/bin/env python3
"""The credits: rooms like any other, whose platforms are the names.

    python3 tools/levels/credits.py          (from the repo root)

Reads levels/credits.json and writes one Tiled map per room (levels/rooms/credits_<n>.tmj), puts the rooms at the end of
levels/campaign.json's level list, and the credits' own table (when the camera stops, the notes across the top) under
its "credits". Kaela's part is a recording: after changing the rooms, the enemies or how she moves, record it again with
tools/testing/credits_bot.sh, which writes levels/credits_moves.txt (menus.inc.c credits_tick plays it back).

A map says where its letters stand in its "letters" property, "x,y,style,TEXT;...": tools/assets/tiles.py gfx_map puts the
letters' tiles there. The tiles themselves are drawn here (letter_tiles), from the game's font, only those a region's
credits need, in places of its tile sheet nothing else uses.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.campaign import load_campaign, save_campaign
from tools.levels import rooms as R

LEVELS = os.path.join(ROOT, "levels")

NAME, ROLE = "N", "R"                   # letter styles: 16x32, a tile across and two down; 16x16
FONT = os.path.join(ROOT, "art", "common", "font.png")
ROLE_ROWS = (0, 2, 3, 4, 5, 7, 9)       # which of a capital's 10 rows a role's letter keeps...
ROLE_ROWS_G = (0, 2, 4, 6, 7, 8, 9)     # ...and a G's, whose bar is lower down
# colours (palette indices) down a letter, and the role's: every region's 1 is black and 15 white
SHADES = {"village": ((15, 7, 6), 7), "cave": ((15, 7, 6), 14), "forest": ((15, 10, 4), 7)}
NOTE_TICKS = 130                        # how long each line of a note in several stays up (the last one: till the next note)


def glyph(c):
    """A capital's 10 rows of 7 pixels, from the font sheet."""
    from PIL import Image
    im = Image.open(FONT).convert("L")
    k = ord(c) - 32
    return [[1 if im.getpixel((k * 8 + x, y)) else 0 for x in range(7)] for y in range(1, 11)]


def draw_letter(c, style, theme):
    """The letter as rows of palette indices, 16 wide: thick strokes with a dark edge, lit from above."""
    shades, role = SHADES[theme]
    rows = glyph(c)
    if style == ROLE:
        rows = [rows[i] for i in (ROLE_ROWS_G if c == "G" else ROLE_ROWS)]
        h, sy = 16, 2
    else:
        h, sy = 32, 3
    ink = [[0] * 16 for _ in range(h)]
    for y in range(h - 2):
        for x in range(14):
            if y // sy < len(rows) and rows[y // sy][x // 2]:
                if style == ROLE:
                    ink[y][x + 1] = role
                else:
                    ink[y][x + 1] = shades[0] if y < 10 else shades[1] if y < 21 else shades[2]
    out = [r[:] for r in ink]
    for y in range(h):
        for x in range(16):
            if not ink[y][x] and any(ink[y - dy][x - dx] for dy in (-1, 0, 1, 2) for dx in (-1, 0, 1)
                                     if 0 <= y - dy < h and 0 <= x - dx < 16):
                out[y][x] = 1
    return out


def letter_cells(text, style, theme):
    """Each letter's tiles, as (column, row, 16 rows of 16); a space's None: its cells hold her up but show nothing."""
    out = []
    for i, c in enumerate(text):
        if c == " ":
            out += [(i, r, None) for r in range(2 if style == NAME else 1)]
        else:
            g = draw_letter(c, style, theme)
            for r in range(len(g) // 16):
                out.append((i, r, tuple(tuple(v) for v in g[r * 16:r * 16 + 16])))
    return out


def parse_letters(prop):
    for s in (prop or "").split(";"):
        if s:
            x, y, style, text = s.split(",", 3)
            yield int(x), int(y), style, text


def letter_tiles(theme, props):
    """The different tiles the letters of these rooms (their "letters" properties) need, in a fixed order."""
    seen = {}
    for p in props:
        for _, _, style, text in parse_letters(p):
            for _, _, t in letter_cells(text, style, theme):
                if t:
                    seen.setdefault(t, len(seen))
    return list(seen)


# ---- the rooms ----
H, GROUND = R.H, 14


def build_room(n, spec):
    w, theme = spec["width"], spec["theme"]
    grid = [[0] * w for _ in range(H)]
    for x in range(w):
        for y in range(GROUND, H):
            grid[y][x] = R.T_GRASS + 1 if y == GROUND else R.T_DIRT + 1
    letters, notes = [], []
    solid, thin = R.T_BRICK + 1, R.T_PLANK + 1
    for it in spec["items"]:
        x, y = it["x"], it["y"]
        lines = it["note"] if isinstance(it["note"], list) else [it["note"]]
        for line in lines:
            if len(line) > 39:
                raise SystemExit(f"note too long: {line}")
        if "lines" in it:                       # a notice: only to be read
            width = max(map(len, it["lines"]))
            for k, line in enumerate(it["lines"]):
                letters.append((x + (width - len(line)) // 2, y + 2 * k, ROLE, line))
        else:
            role, name = it["role"], it["name"]
            width = max(len(role), len(name))
            rx, nx = x + (width - len(role)) // 2, x + (width - len(name)) // 2
            letters += [(rx, y, ROLE, role), (nx, y + 1, NAME, name)]
            for k in range(len(name)):
                grid[y + 1][nx + k] = grid[y + 2][nx + k] = solid
            if y > 3:                           # (the highest roles are only looks: up there she'd stand behind the HUD)
                for k in range(len(role)):
                    grid[y][rx + k] = thin
        if x + width > w:
            raise SystemExit(f"room {n}: {it.get('name')} runs out of the room")
        notes += [[max(0, x * 16 - 208) + NOTE_TICKS * i, line] for i, line in enumerate(lines)]
    notes += spec.get("late", [])
    objs = [{"type": "player", "x": 40, "y": GROUND * 16 - R.PLAYER_H, "width": R.PLAYER_W, "height": R.PLAYER_H}]
    for kind, c, r in spec["mobs"]:
        if kind == "w":
            objs.append({"type": "walker", "x": c * 16, "y": r * 16 - R.ENEMY_H, "width": R.ENEMY_W, "height": R.ENEMY_H})
        elif kind == "v":
            objs.append({"type": "flyer", "x": c * 16, "y": r * 16, "width": R.FLYER_W, "height": R.FLYER_H})
        else:
            objs.append({"type": "npc", "x": c * 16 - 4, "y": r * 16 - R.NPC_H, "width": R.NPC_W, "height": R.NPC_H,
                         "properties": [{"name": "who", "type": "int", "value": R.NPCS[kind]}]})
    if len(objs) > 13:
        raise SystemExit(f"room {n}: {len(objs) - 1} enemies, the most is 12")
    props = [{"name": "theme", "type": "string", "value": theme},
             {"name": "exit_x", "type": "int", "value": 0},
             {"name": "area", "type": "int", "value": 20},   # (its own: the A500 loads the bobs of an area)
             {"name": "letters", "type": "string", "value": ";".join("%d,%d,%s,%s" % l for l in letters)}]
    stop = spec.get("stop", w - 20) * 16
    info = {"stop": stop, "cue": spec.get("cue", 9999), "end": spec.get("end", stop + 100), "notes": notes}
    return R.tmj([v for row in grid for v in row], w, objs, props), info


def main():
    with open(os.path.join(LEVELS, "credits.json")) as f:
        spec = json.load(f)
    camp = load_campaign()
    camp["levels"] = [n for n in camp["levels"] if not n.startswith("credits_")]
    camp["credits"] = []
    for n, room in enumerate(spec["rooms"]):
        name = f"credits_{n}.tmj"
        m, info = build_room(n, room)
        with open(os.path.join(LEVELS, "rooms", name), "w") as f:
            json.dump(m, f, indent=1)
        camp["credits"].append({"level": len(camp["levels"]), **info})
        camp["levels"].append(name)
    if not any(s["kind"] == "credits" for s in camp["stages"]):
        camp["stages"].append({"kind": "credits", "reward": []})
    save_campaign(camp)
    print(f"{len(camp['credits'])} credits rooms, {sum(c['end'] for c in camp['credits']) // 50} s")


if __name__ == "__main__":
    main()
