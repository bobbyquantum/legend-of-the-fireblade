"""The campaign (levels/campaign.json), the rooms (levels/rooms, Tiled maps) and the recordings that play them."""
import json
import os

from tools.assets.paths import LEVELS, ROOMS

STAGE_KINDS = {"title": 0, "card": 1, "level": 2, "end": 3, "credits": 4}
PICKUP_NAMES = ["heart", "blade", "dash", "spin"]          # game.h PU_*
REWARDS = {"heal": 1, "maxhp": 2, "fire": 4, "ice": 8, "inline": 16}
GATE_NAMES = ["exit", "boss"]   # art/gates (tools/art/gates.py), Level.gate 1, 2
GATE_SIZES = {"exit": (64, 80), "boss": (80, 96)}       # px: whole tiles; the bottom row stands on the floor
KEYS = {"L": 1, "R": 2, "U": 4, "D": 8, "J": 16, "A": 32, "-": 0}  # game.h IN_*, as the recordings and test scripts write them


def load_campaign():
    with open(os.path.join(LEVELS, "campaign.json")) as f:
        return json.load(f)


def save_campaign(camp):
    """For the tools that write part of it (tools/levels, tools/art/palettes.py)."""
    with open(os.path.join(LEVELS, "campaign.json"), "w") as f:
        json.dump(camp, f, indent=1)
        f.write("\n")


def load_level(name):
    with open(os.path.join(ROOMS, name)) as f:
        m = json.load(f)
    tl = next(l for l in m["layers"] if l["type"] == "tilelayer")
    actors = next(l for l in m["layers"] if l["type"] == "objectgroup")["objects"]
    ts = m["tilesets"][0]
    coll = [0] * 256
    for t in ts.get("tiles", []):
        for p in t.get("properties", []):
            if p["name"] == "collision":
                coll[t["id"] + ts["firstgid"]] = {"solid": 1, "oneway": 2}.get(p["value"], 0)
    props = {p["name"]: p["value"] for p in m.get("properties", [])}
    return m, tl, actors, coll, props


def recorded_moves(name):
    """Kaela's part in the credits or the demos: per room (or demo), runs of (input, ticks) from levels/<name>, a run a
    line as the scripts in tools/testing ("12 RJ"), "room <n>" ("demo <level>") before each one's."""
    out = []
    path = os.path.join(LEVELS, name)
    for line in open(path) if os.path.exists(path) else []:
        w = line.split()
        if not w or w[0] == "#":
            continue
        if w[0] in ("room", "demo"):
            out.append([])
            continue
        n, k = int(w[0]), sum(KEYS[c] for c in w[1])
        while n > 0:
            out[-1].append([k, min(n, 1023)])
            n -= 1023
    return out


def demos(camp):
    """The demos of levels/demos.json: the stage each starts at and its recording (levels/demo_moves.txt)."""
    out, moves = [], recorded_moves("demo_moves.txt")
    for i, d in enumerate(json.load(open(os.path.join(LEVELS, "demos.json")))["demos"]):
        level = camp["levels"].index(d["level"] + ".tmj")
        stage = [s["kind"] == "level" and s["level"] == level for s in camp["stages"]].index(True)
        out.append({"stage": stage, "moves": moves[i] if i < len(moves) else []})
    return out
