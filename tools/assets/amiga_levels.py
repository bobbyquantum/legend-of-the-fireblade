"""level_data.c: the rooms, the campaign, the credits and the demos as C tables."""
import os

from tools.assets import cutscenes
from tools.assets.campaign import PICKUP_NAMES, REWARDS, STAGE_KINDS, demos, load_level, recorded_moves
from tools.assets.encode import c_array, c_string, deflate, rle
from tools.assets.music import stage_music
from tools.assets.tiles import gfx_map


def moves_array(name, moves):
    """ticks << 6 | input, 0 ends them"""
    return c_array(name, "unsigned short", [n << 6 | k for k, n in moves] + [0], 20)


def demo_tables(camp):
    """game.h Demo"""
    dd = demos(camp)
    return [moves_array(f"demo{i}_moves", d["moves"]) for i, d in enumerate(dd)] + [
        "const Demo game_demos[] = {\n" + "\n".join(f"  {{ {d['stage']}, demo{i}_moves }}," for i, d in enumerate(dd)) + "\n};",
        f"const int game_num_demos = {len(dd)};"]


def credits_tables(camp):
    """game.h Credits, per room; its moves (ticks << 6 | input, 0 ends them), and the notes for the HUD."""
    rooms, moves = camp.get("credits", []), recorded_moves("credits_moves.txt")
    lv, at = [], []
    for i, c in enumerate(rooms):
        m = moves[i] if i < len(moves) else []
        lv.append(moves_array(f"credits{i}_moves", m))
        at += [[i, *n] for n in c["notes"]]
    lv.append("const Credits game_credits[] = {\n" + "\n".join(
        f"  {{ {c['level']}, {c['stop']}, {c['cue']}, {c['end']}, credits{i}_moves }}," for i, c in enumerate(rooms)) + "\n};")
    lv.append(f"const int game_num_credits = {len(rooms)};")
    # the notes, in order: the room and tick each comes up at
    lv.append(c_array("credits_note_at", "short", [v for r, t, _ in at for v in (r, t)] + [99, 0]))
    lv.append("const char *const credits_notes[] = { " + ", ".join(c_string(t) for _, _, t in at) + " };")
    return lv


def rooms(camp):
    """game_levels: each room's tiles, their look, spawns and gates. Also, per region, the looks its rooms draw."""
    themes, bosses = camp["theme_order"], camp["bosses"]
    lv = []
    entries, routes = [], []
    used_gfx = {}                                # per theme: the gfx values its rooms draw (FB.<theme> leaves out unused gates)
    for i, name in enumerate(camp["levels"]):
        m, tl, actors, coll, props = load_level(name)
        player = next((o for o in actors if o["type"] == "player"), {"x": 0, "y": 0})
        spawns = []
        for o in actors:
            if o["type"] == "walker":
                spawns += [0, int(o["x"]), int(o["y"])]
            elif o["type"] == "flyer":
                spawns += [1, int(o["x"]), int(o["y"])]
            elif o["type"].startswith("boss_"):
                spawns += [10 + bosses.index(o["type"][5:]), int(o["x"]), int(o["y"])]
            elif o["type"] == "pickup":
                op = {q["name"]: q["value"] for q in o.get("properties", [])}
                spawns += [20 + op["kind"] + 4 * op["id"], int(o["x"]), int(o["y"])]
            elif o["type"] == "npc":
                op = {q["name"]: q["value"] for q in o.get("properties", [])}
                spawns += [200 + op["who"], int(o["x"]), int(o["y"])]
        gates = [int(v) for g in props.get("gates", "").split(";") if g for v in g.split(",")]
        lv.append(c_array(f"lv{i}_gates", "short", gates or [0], 30))
        if props.get("route"):
            route = [int(v) for g in props["route"].split(";") if g for v in g.split(",")]
            routes.append((i, route))
        lv.append(c_array(f"lv{i}_tiles", "unsigned char", rle(tl["data"]), 40))   # rooms.inc.c load_room unpacks it
        gm = gfx_map(tl["data"], tl["width"], tl["height"], coll, props.get("theme"), letters=props.get("letters"))
        used_gfx.setdefault(props.get("theme", "forest"), set()).update(gm)
        lv.append(c_array(f"lv{i}_gfx", "unsigned char", list(deflate(bytes(gm))), 40))
        lv.append(c_array(f"lv{i}_coll", "unsigned char", coll, 32))
        lv.append(c_array(f"lv{i}_spawns", "short", spawns or [0], 15))
        entries.append("  { %d, %d, lv%d_tiles, lv%d_coll, %d, %d, %d, lv%d_spawns, %d, %d, %d, %d, %d, %d, %d, lv%d_gates,"
                       " %d, %d, %d }, /* %s */"
                       % (tl["width"], tl["height"], i, i, int(player["x"]), int(player["y"]),
                          len(spawns) // 3, i, int(props.get("exit_x", 0)),
                          themes.index(props.get("theme", "forest")), int(props.get("area", 0)),
                          int(props.get("ox", 0)), int(props.get("oy", 0)), int(props.get("open", 0)),
                          len(gates) // 3, i, int(props.get("gate", 0)), int(props.get("gate_x", 0)),
                          int(props.get("gate_y", 0)), name))
    lv.append("const Level game_levels[] = {\n" + "\n".join(entries) + "\n};")
    lv.append("const unsigned char *const level_gfx[] = { " + ", ".join(f"lv{i}_gfx" for i in range(len(entries))) + " };")
    lv.append(f"const int game_num_levels = {len(entries)};")
    # the playtest bot's way through each area (tools/testing/bot.c): world px waypoints, by start room
    lv.append(c_array("area_route", "short", [v for i, r in routes for v in [i, len(r) // 2] + r] + [-1]))
    return lv, used_gfx


def stages(camp):
    """game_stages: what each stage is, and its card's words."""
    lv = []
    st, txt = [], []
    for i, s in enumerate(camp["stages"]):
        reward = sum(REWARDS[r] for r in s.get("reward", []))
        st.append("  { %d, %d, %d, %d }," % (STAGE_KINDS[s["kind"]], s.get("level", 0), reward, s.get("map", -1)))
        lines = s.get("lines", [])
        txt.append(f"static const char *const stage{i}_lines[] = {{ {', '.join(c_string(l) for l in lines) or '0'} }};")
    lv.append("const Stage game_stages[] = {\n" + "\n".join(st) + "\n};")
    lv.append(f"const int game_num_stages = {len(st)};")
    # the card each power shows the moment she takes it (a stage's "pickup": blade | dash | spin), -1 none
    pc = [-1] * 4
    for i, s in enumerate(camp["stages"]):
        if s.get("pickup"):
            pc[PICKUP_NAMES.index(s["pickup"])] = i
    lv.append("const short game_pickup_card[4] = { " + ", ".join(map(str, pc)) + " };")
    lv += txt
    lv.append("const char *const *const stage_lines[] = { " + ", ".join(f"stage{i}_lines" for i in range(len(st))) + " };")
    lv.append("const int stage_num_lines[] = { " + ", ".join(str(len(s.get("lines", []))) for s in camp["stages"]) + " };")
    return lv


def cutscene_panels(camp):
    """Each card's panels (cut_names: the A500's files; cut_pics: where they are in the A1200's FB.pics), and its caption."""
    lv = []
    cut_names, first, count, cap = [], [], [], []
    for i, s in enumerate(camp["stages"]):
        cuts = s.get("cut", [])
        first.append(len(cut_names) if cuts else -1)
        count.append(len(cuts))
        cut_names += cuts
        lines = s.get("caption", [])
        cap.append(f"static const char *const stage{i}_caption[] = {{ {', '.join(c_string(l) for l in lines) or '0'} }};")
    lv.append("const char *const cut_names[] = { " + (", ".join(c_string(n) for n in cut_names) or "0") + " };")
    lv.append(c_array("cut_pics", "unsigned char", [cutscenes.picture_ids().index(n) for n in cut_names]))
    lv.append(c_array("stage_cut", "short", first))
    lv.append(c_array("stage_num_cuts", "short", count))
    lv += cap
    lv.append("const char *const *const stage_caption[] = { " + ", ".join(f"stage{i}_caption" for i in range(len(camp["stages"]))) + " };")
    lv.append(c_array("stage_num_caption", "short", [len(s.get("caption", [])) for s in camp["stages"]]))
    return lv


def stage_tables(camp):
    """Each stage's colours and tune, where each region starts, and the names and words the campaign has."""
    themes = camp["theme_order"]
    lv = []
    # theme of each stage, for cards: the theme of the next level
    stage_theme = []
    for i, s in enumerate(camp["stages"]):
        if s["kind"] == "level":
            stage_theme.append(-1)
        else:
            stage_theme.append(themes.index("card"))
    lv.append(c_array("stage_theme", "short", stage_theme))
    # first stage of each region (the level before its boss arena), for F1-F7 on the title
    starts = [i for i, s in enumerate(camp["stages"]) if s["kind"] == "level"
              and not camp["levels"][s["level"]].startswith("arena") and not camp["levels"][s["level"]].endswith("_b.tmj")
              and not camp["levels"][s["level"]].startswith("village_")]
    lv.append(c_array("level_stage", "short", starts))
    lv.append(f"const int num_level_stages = {len(starts)};")
    lv.append(c_array("stage_music", "short", stage_music(camp)))
    lv.append("const char *const boss_titles[] = { " + ", ".join(c_string(t) for t in camp["boss_titles"]) + " };")
    # what the villagers say (fire beside one): per area, the old one's words then the young one's
    talk = camp.get("village_talk", {})
    na = max([int(k) for k in talk] + [0]) + 1
    lv.append(f"const int village_talk_areas = {na};")
    lv.append("const char *const village_talk[] = { " + ", ".join(
        c_string(talk.get(str(a), ["", ""])[k]) for a in range(na) for k in (0, 1)) + " };")
    return lv


def write_levels(camp, outdir):
    """level_data.c. Returns, per region, the tile looks its rooms draw."""
    lines, used_gfx = rooms(camp)
    lines = ["/* generated by tools/assets/build_assets.py from levels/ */", '#include "game.h"'] + lines
    lines += stages(camp) + cutscene_panels(camp) + stage_tables(camp) + credits_tables(camp) + demo_tables(camp)
    with open(os.path.join(outdir, "level_data.c"), "w") as f:
        f.write("\n".join(lines) + "\n")
    return used_gfx
