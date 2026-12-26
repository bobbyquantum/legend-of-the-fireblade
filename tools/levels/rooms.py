#!/usr/bin/env python3
"""Builds the game's explorable areas from maps drawn in text.

    python3 tools/levels/rooms.py          (from the repo root)

Each levels/src/<area>.txt draws one area as a single picture in text, one character per 16x16 tile, and cuts
it into rooms. A room is one screen tall (15 rows seen under the HUD, plus a hidden top row, which is the last
row of the room above) and up to 120 tiles wide; it scrolls sideways, and Kaela flips to the next room when she
steps, climbs, jumps or falls out of it (Flashback style). Rooms side by side in a band are open to each other;
rooms in the band below or above are reached through gaps in floors and ceilings.

Change an area in its text file. The first drawings were made by code, tools/levels/areas/*.py: running one of those
again draws its whole area anew, over any change made in the text since.

The script writes one Tiled map per room (levels/rooms/<area>_<n>.tmj) and puts the rooms in levels/campaign.json in
place of the area's old single level, so the campaign's stages still point at the room Kaela starts in.

Header lines (before a line of ---):
    theme: village            the region's tiles, colours, enemies
    area: 1                   number of this area (1 and up; arenas and cards are 0)
    replaces: town.tmj        the campaign level these rooms stand in for
    ground: grass | stone     how '#' looks on top (the grass top, or the stone top)
    platform: plank | cloud   what '=' is
    rooms: 0:0-39 0:40-99 1:20-59     band:first-last column of each room
    route: 1 2 3 ...          the playtest bot's way through: waypoint marks in order (main path and secrets)

Map characters:
    .  air                 #  ground (grass or stone top, earth below)    B  wall block    M  stone ledge top
    =  one-way platform    R  roof (one-way)    W  house wall (scenery)   T  trunk    L  leaves    f  flame
    b  bush  t  tuft  r  rock  (scenery: not solid)
    X  crate (any blow breaks it)   Z  thorns (fire)   K  cracked wall (the flame dash)   Q  wall of fire (water)
    P  Kaela starts here (standing on the tile below)    w  walker (standing on the tile below)    v  flyer
    H  heart (+1 max health)   F  the Fireblade   D  the flame dash scroll   C  the swordmaster's tome (the spin)
    S  the shopkeeper   O  the old villager   A  the young villager (villages: standing on the tile below)
    E  the way out of the area (the column Kaela must reach): a door is drawn there, standing on the floor below
       it (tools/art/gates.py), a boss gate when the area leads to a boss arena
    0-9 and ! $ % & * + ? ^ ~ @ < > :   waypoints for the bot (air), named in route:
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.campaign import GATE_NAMES, GATE_SIZES, load_campaign, save_campaign

LEVELS = os.path.join(ROOT, "levels")
SRC = os.path.join(LEVELS, "src")
ROOMS = os.path.join(LEVELS, "rooms")
H = 16
BAND = 15

(T_EMPTY, T_GRASS, T_DIRT, T_BRICK, T_MOSSBRICK, T_PLANK, T_BUSH, T_TUFT, T_ROCK, T_TRUNK,
 T_LEAVES, T_DIRT_DARK, T_WALL, T_ROOF, T_FLAME, T_CLOUD) = range(16)
T_CRATE, T_THORN, T_CRACK, T_BARRIER = 16, 17, 18, 19       # GIDs 17-20 (game.h TILE_*)
SOLID = {T_GRASS, T_DIRT, T_BRICK, T_MOSSBRICK, T_DIRT_DARK, T_CRATE, T_THORN, T_CRACK, T_BARRIER}
ONEWAY = {T_PLANK, T_ROOF, T_CLOUD}
GATES = {T_CRATE, T_THORN, T_CRACK, T_BARRIER}
CHARS = {".": T_EMPTY, "B": T_BRICK, "M": T_MOSSBRICK, "R": T_ROOF, "W": T_WALL, "T": T_TRUNK, "L": T_LEAVES,
         "f": T_FLAME, "b": T_BUSH, "t": T_TUFT, "r": T_ROCK, "X": T_CRATE, "Z": T_THORN, "K": T_CRACK, "Q": T_BARRIER}
WAYMARKS = "0123456789!$%&*+?^~@<>:"
PICKUPS = {"H": 0, "F": 1, "D": 2, "C": 3}                             # game.h PU_*
NPCS = {"S": 0, "O": 1, "A": 2}                                 # game.h NPC_* (spawn kind 200 + it)
NPC_W, NPC_H = 24, 52
PLAYER_W, PLAYER_H, ENEMY_W, ENEMY_H = 18, 54, 28, 44
FLYER_W, FLYER_H = 28, 28


def parse(path):
    head, grid = {}, []
    with open(path) as f:
        lines = f.read().split("\n")
    i = 0
    while lines[i].strip() != "---":
        if ":" in lines[i] and not lines[i].startswith("#"):
            k, v = lines[i].split(":", 1)
            head[k.strip()] = v.split("#")[0].strip() if k.strip() != "route" else v.strip()
        i += 1
    grid = [l.rstrip() for l in lines[i + 1:]]
    while grid and not grid[-1]:
        grid.pop()
    return head, grid


def area_tiles(head, grid):
    """The whole area as tiles (T_*): rows of them, from the characters of its map."""
    top = T_GRASS if head.get("ground", "grass") == "grass" else T_MOSSBRICK
    plat = T_CLOUD if head.get("platform", "plank") == "cloud" else T_PLANK

    def tile(x, y, c):
        if c == "#":                                # by how much ground lies on it
            d = 0
            while d < 3 and y - d - 1 >= 0 and grid[y - d - 1][x] == "#":
                d += 1
            return top if d == 0 else T_DIRT if d < 3 else T_DIRT_DARK
        return plat if c == "=" else CHARS.get(c, T_EMPTY)
    return [[tile(x, y, c) for x, c in enumerate(row)] for y, row in enumerate(grid)]


def room_specs(head):
    """The rooms of the header's line: (band, first column, last column) each."""
    out = []
    for spec in head["rooms"].split():
        b, cols = spec.split(":")
        c0, c1 = cols.split("-")
        out.append((int(b), int(c0), int(c1)))
    return out


def number_gates(world):
    """{(x, y): number} of every gate's tiles: a gate is all the tiles of one kind that hang together."""
    h, w = len(world), len(world[0])
    gate_id, count = {}, 0
    for y in range(h):
        for x in range(w):
            if world[y][x] not in GATES or (x, y) in gate_id:
                continue
            stack = [(x, y)]
            gate_id[(x, y)] = count
            while stack:
                cx, cy = stack.pop()
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= ny < h and 0 <= nx < w and world[ny][nx] == world[y][x] and (nx, ny) not in gate_id:
                        gate_id[(nx, ny)] = count
                        stack.append((nx, ny))
            count += 1
    return gate_id


def find_actors(grid, pickup_base):
    """What the map has beside its tiles, in the area's px: Kaela's start, the ways out (columns and rows), the waypoints
    {mark: (x, y)}, how many pickups, and everyone and everything else as Tiled objects."""
    start, exits, marks, objs, picked = None, [], {}, [], 0
    for y, row in enumerate(grid):
        for x, c in enumerate(row):
            px, floor = x * 16, (y + 1) * 16
            if c == "P":
                start = (px, floor - PLAYER_H)
            elif c == "w":
                objs.append(tiled("walker", px, floor - ENEMY_H, ENEMY_W, ENEMY_H))
            elif c == "v":
                objs.append(tiled("flyer", px, y * 16, FLYER_W, FLYER_H))
            elif c in NPCS:
                objs.append(tiled("npc", px + 8 - NPC_W // 2, floor - NPC_H, NPC_W, NPC_H, who=NPCS[c]))
            elif c in PICKUPS:
                objs.append(tiled("pickup", px + 2, floor - 14, 12, 12, kind=PICKUPS[c], id=pickup_base + picked))
                picked += 1
            elif c == "E":
                exits.append((x, y))
            elif c in WAYMARKS:
                marks[c] = (px + 8, y * 16 + 8)
    return start, exits, marks, picked, objs


def tiled(sort, x, y, w, h, **numbers):
    """A Tiled object; numbers: its properties."""
    o = {"type": sort, "x": x, "y": y, "width": w, "height": h}
    if numbers:
        o["properties"] = [prop(n, v) for n, v in numbers.items()]
    return o


def prop(name, value):
    return {"name": name, "type": "int" if isinstance(value, int) else "string", "value": value}


def check_edges(path, world, rooms):
    """Side by side rooms: past an open edge a room sees air, so a wall or a step on the very edge column would
    let her in, flip the room, find her inside the rock and push her back out: the rooms ping-pong."""
    for b, c0, c1 in rooms:
        if not any(r[0] == b and r[1] == c1 + 1 for r in rooms):
            continue
        for y in range(b * BAND + 1, b * BAND + BAND + 1):
            if (world[y][c1] in SOLID) != (world[y][c1 + 1] in SOLID):
                raise SystemExit(f"{path}: a wall or step on the room edge between columns {c1} and {c1 + 1}, "
                                 f"row {y}: she would bounce between the rooms. Keep it a tile or more away.")


def room_at(path, rooms, px, py):
    """the room holding the area's px (x, y): rooms show rows 1-15 of their band"""
    ty = py // 16
    for i, (b, c0, c1) in enumerate(rooms):
        if c0 * 16 <= px < (c1 + 1) * 16 and b * BAND < ty <= b * BAND + BAND:
            return i
    for i, (b, c0, c1) in enumerate(rooms):       # the hidden top row of band 0
        if c0 * 16 <= px < (c1 + 1) * 16 and ty == b * BAND:
            return i
    raise SystemExit(f"{path}: ({px // 16}, {py // 16}) is in no room")


def door(world, room, x, y, boss):
    """(kind, x, y) of the door over the way out at tile (x, y), in the room's px: on the floor below it."""
    b, c0, c1 = room
    kind = 2 if boss else 1
    gw, gh = GATE_SIZES[GATE_NAMES[kind - 1]]
    floor = y + 1
    while floor < len(world) and world[floor][x] not in SOLID | ONEWAY:
        floor += 1
    gx = ((x - c0) * 16 + 8 - gw // 2 + 8) & ~15
    return kind, max(0, min(gx, (c1 - c0 + 1) * 16 - gw)), (floor - b * BAND) * 16 - gh


def build_area(path, pickup_base, boss=False):
    """-> (the header, [(file name, Tiled map)] of its rooms, the room she starts in, how many pickups)"""
    head, grid = parse(path)
    name = os.path.splitext(os.path.basename(path))[0]
    width = max(len(l) for l in grid)
    grid = [l.ljust(width, ".") for l in grid]
    bands = (len(grid) - 1) // BAND
    if len(grid) != bands * BAND + 1:
        raise SystemExit(f"{path}: {len(grid)} rows; an area is 15 rows per band plus one")
    world, rooms = area_tiles(head, grid), room_specs(head)
    gate_id = number_gates(world)
    if len(set(gate_id.values())) > 128:
        raise SystemExit(f"{path}: {len(set(gate_id.values()))} gates, the most is 128")
    start, exits, marks, picked, actors = find_actors(grid, pickup_base)
    if start is None:
        raise SystemExit(f"{path}: no P")
    if not exits and head.get("replaces"):
        raise SystemExit(f"{path}: no E")
    check_edges(path, world, rooms)
    start_room = room_at(path, rooms, start[0] + PLAYER_W // 2, start[1] + PLAYER_H - 1)

    out = []
    for i, room in enumerate(rooms):
        b, c0, c1 = room
        w = c1 - c0 + 1
        if w < 20 or w > 120:
            raise SystemExit(f"{path}: room {i} is {w} tiles wide (20-120)")
        cells = [(x, y, world[b * BAND + y][c0 + x]) for y in range(H) for x in range(w)]
        gates = [f"{x},{y},{gate_id[(c0 + x, b * BAND + y)]}" for x, y, t in cells if t in GATES]
        objs = [tiled("player", *start, PLAYER_W, PLAYER_H)] if i == start_room else []
        objs += [o for o in actors if room_at(path, rooms, o["x"] + o["width"] // 2, o["y"] + o["height"] - 1) == i]
        objs = [o | {"x": o["x"] - c0 * 16, "y": o["y"] - b * BAND * 16} for o in objs]
        ways_out = [(x, y) for x, y in exits if room_at(path, rooms, x * 16, y * 16) == i]
        opened = 1 * any(r[0] == b and r[2] == c0 - 1 for r in rooms) + 2 * any(r[0] == b and r[1] == c1 + 1 for r in rooms)
        props = [prop("theme", head["theme"]), prop("exit_x", (ways_out[-1][0] - c0) * 16 if ways_out else 0),
                 prop("area", int(head["area"])), prop("ox", c0 * 16), prop("oy", b * BAND * 16),
                 prop("open", opened), prop("gates", ";".join(gates))]
        if ways_out:                                # (an E a row up is the same way out: the door stands on the lowest floor)
            kind, gx, gy = max((door(world, room, x, y, boss) for x, y in ways_out), key=lambda d: d[2])
            props += [prop("gate", kind), prop("gate_x", gx), prop("gate_y", gy)]
        if i == start_room:
            route = head.get("route", "").split()
            for c in route:
                if c not in marks:
                    raise SystemExit(f"{path}: route mark {c} is not on the map")
            props.append(prop("route", ";".join("%d,%d" % marks[c] for c in route)))
        out.append((f"{name}_{i}.tmj", tmj([t + 1 if t else 0 for _, _, t in cells], w, objs, props)))
    return head, out, start_room, picked


def tmj(data, w, objs, props):
    tiles = []
    for t in sorted(SOLID | ONEWAY):
        tiles.append({"id": t, "properties": [{"name": "collision", "type": "string",
                                               "value": "solid" if t in SOLID else "oneway"}]})
    objects = []
    for i, o in enumerate(objs):
        o = dict(o, id=i + 1, rotation=0, visible=True)
        o.setdefault("name", o["type"])
        objects.append(o)
    return {
        "type": "map", "version": "1.10", "tiledversion": "1.10.2", "orientation": "orthogonal",
        "renderorder": "right-down", "width": w, "height": H, "tilewidth": 16, "tileheight": 16,
        "infinite": False, "nextlayerid": 3, "nextobjectid": len(objects) + 1, "properties": props,
        "tilesets": [{"firstgid": 1, "name": "playfield", "tilewidth": 16, "tileheight": 16,
                      "tilecount": 24, "columns": 8, "margin": 0, "spacing": 0,
                      "image": "../../art/common/playfield.png", "imagewidth": 128, "imageheight": 48,
                      "tiles": tiles}],
        "layers": [
            {"id": 1, "name": "tiles", "type": "tilelayer", "width": w, "height": H, "x": 0, "y": 0,
             "opacity": 1, "visible": True, "data": data},
            {"id": 2, "name": "actors", "type": "objectgroup", "x": 0, "y": 0, "opacity": 1,
             "visible": True, "draworder": "topdown", "objects": objects},
        ],
    }


def main():
    camp = load_campaign()
    old = camp["levels"]
    # the original single-level names each area stands in for, kept so this can be re-run
    orig = camp.setdefault("area_of", {})
    areas = {}
    pickup_base = 0
    # areas whose way out leads straight to a boss arena get the boss gate
    boss_areas, stages = set(), camp["stages"]
    for k, st in enumerate(stages):
        if st["kind"] != "level":
            continue
        nxt = next((t for t in stages[k + 1:] if t["kind"] == "level"), None)
        if nxt and old[nxt["level"]].startswith("arena"):
            boss_areas.add(orig.get(old[st["level"]], old[st["level"]]))
    for path in sorted(glob.glob(os.path.join(SRC, "*.txt")), key=lambda p: int(parse(p)[0]["area"])):
        head, rooms, start, npick = build_area(path, pickup_base, parse(path)[0].get("replaces") in boss_areas)
        pickup_base += npick
        for n, m in rooms:
            with open(os.path.join(ROOMS, n), "w") as f:
                json.dump(m, f, indent=1)
        areas[head["replaces"]] = (rooms, start)
    if pickup_base > 31:
        raise SystemExit(f"{pickup_base} pickups, the most is 31")
    # rebuild the level list: each replaced level becomes its rooms (the start room where the level was)
    base_names = []
    for n in old:
        b = orig.get(n, n)
        if b not in base_names:
            base_names.append(b)
    new, where, orig2 = [], {}, {}
    for b in base_names:
        if b in areas:
            rooms, start = areas[b]
            order = [rooms[start]] + [r for k, r in enumerate(rooms) if k != start]
            where[b] = len(new)
            for n, _ in order:
                new.append(n)
                orig2[n] = b
        else:
            where[b] = len(new)
            new.append(b)
    for st in camp["stages"]:
        if st["kind"] == "level":
            st["level"] = where[orig.get(old[st["level"]], old[st["level"]])]
    camp["levels"] = new
    camp["area_of"] = orig2
    save_campaign(camp)
    stale = [n for n in os.listdir(ROOMS) if n.endswith(".tmj") and n not in new]
    for n in stale:
        os.remove(os.path.join(ROOMS, n))
    print(f"{len(areas)} areas, {len(new)} levels, {pickup_base} pickups")


if __name__ == "__main__":
    main()
