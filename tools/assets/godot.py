"""godot/shared: the same sources for the Godot version, as pictures, JSON and Ogg."""
import json
import os
import shutil
import subprocess
import sys

from PIL import Image
import numpy as np

from tools.assets.backdrops import (
    FX_KINDS, FX_WOBBLE, HURT, IMPACT, WEATHER_HASH, WEATHER_SWAY, backdrop_impact, band_palettes, load_backdrops,
    sky24, sky_flash, sky_impact)
from tools.assets.campaign import GATE_NAMES, demos, load_campaign, load_level, recorded_moves
from tools.assets.encode import rgb24
from tools.assets.kaela import (
    CLIMB_H, FB_PNG, FX_JSON, FX_PNG, KAELA_PNG, KAELA_SETS, climb_frames, half_rows, kaela_cells)
from tools.assets.music import SFX_NAMES, TUNES, stage_music
from tools.assets.paths import ART, AUDIO, BACKDROPS, COMMON, ROOMS, ROOT
from tools.assets.sheets import (
    BOSS_ART, BOSS_ORDER, SHEETS, boss_act_frames, cell_size, enemy_sheet_table, npc_sheet_table, sheet_image,
    sheet_index, sheet_offset, shot_tables)
from tools.assets.tiles import gfx_map, theme_tiles
from tools.assets.world_map import MAP_PULSE_TO, map_assets
from tools.audio import modplay

OUT = os.path.join(ROOT, "godot", "shared")



def write_json(name, data, **k):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(data, f, **k)


def clear():
    """What earlier runs wrote at the top, so that nothing stays of a room or a picture that is gone."""
    os.makedirs(OUT, exist_ok=True)
    for n in os.listdir(OUT):
        if n.endswith((".tmj", ".png", ".json")):
            os.remove(os.path.join(OUT, n))


def build_common():
    """The font and the HUD."""
    shutil.copy(os.path.join(COMMON, "font.png"), os.path.join(OUT, "font.png"))
    os.makedirs(os.path.join(OUT, "hud"), exist_ok=True)
    for n in ("hud.png", "hud.json"):
        shutil.copy(os.path.join(ART, "hud", n), os.path.join(OUT, "hud", n))


def build_kaela():
    """Kaela with each sword, and her fire."""
    shutil.copy(KAELA_PNG, os.path.join(OUT, "kaela.png"))
    for path in KAELA_SETS:
        shutil.copy(path, os.path.join(OUT, os.path.basename(path)))
        cl, tops = climb_frames(path)
        cl.save(os.path.join(OUT, os.path.basename(path)[:-4] + "_climb.png"), transparency=0)
    write_json("climb.json", {"tops": tops, "h": CLIMB_H, "edge_col": 36, "ledge_row": 60})
    # the front half of each of her frames ([first row, height] per set and frame): her fireballs share its sprites
    write_json("kaela_front.json", [[half_rows(fr, 64) for fr in kaela_cells(p)] for p in KAELA_SETS], separators=(",", ":"))
    shutil.copy(FB_PNG, os.path.join(OUT, "fireball.png"))
    shutil.copy(FX_PNG, os.path.join(OUT, "combat_fx.png"))
    shutil.copy(FX_JSON, os.path.join(OUT, "combat_fx.json"))


def build_levels(camp):
    """The campaign with its recordings, the rooms, and what each of their cells looks like."""
    gfx = {}
    for n in camp["levels"]:
        shutil.copy(os.path.join(ROOMS, n), os.path.join(OUT, n))
        m, tl, actors, coll, props = load_level(n)
        gfx[n] = gfx_map(tl["data"], tl["width"], tl["height"], coll, props.get("theme"), letters=props.get("letters"))
    write_json("gfxmaps.json", gfx, separators=(",", ":"))
    recorded = recorded_moves("credits_moves.txt") + [[]] * 99
    credit_rooms = [c | {"moves": m} for c, m in zip(camp.get("credits", []), recorded)]
    write_json("campaign.json", camp | {"credits": credit_rooms, "demos": demos(camp)}, indent=1)


def build_skies(camp, bd):
    """Each region's sky, its flashes, and its backdrop's palettes and weather."""
    themes = camp["theme_order"]
    write_json("skies.json", {n: sky24(camp, bd, n) for n in themes} |
               {n + "_flash": sky_flash(camp, bd, n) for n in themes} |
               {n + "_impact": sky_impact(camp, bd, n, IMPACT) for n in themes} |
               {n + "_hurt": sky_impact(camp, bd, n, HURT) for n in themes}, separators=(",", ":"))

    def fx(n):
        b = bd.get(n, {})
        return {"fx": b.get("fx", []), "flash_sky": rgb24(b.get("flash_sky", "#000")),
                "palette": [rgb24(c) for c in b["palette"]] if b else [], "bands": band_palettes(bd, n) if b else [],
                "impact": backdrop_impact(bd, n, IMPACT), "hurt": backdrop_impact(bd, n, HURT)}
    write_json("fx.json", {"kinds": FX_KINDS, "wobble": FX_WOBBLE, "weather_hash": WEATHER_HASH,
                           "weather_sway": WEATHER_SWAY, "themes": {n: fx(n) for n in themes}}, indent=0)


def build_map():
    idx, pal24, info, marker = map_assets()
    os.makedirs(os.path.join(OUT, "map"), exist_ok=True)
    Image.frombytes("L", (320, 256), idx).save(os.path.join(OUT, "map", "map_idx.png"))
    write_json("map/map.json", {"palette": pal24, "pulse_to": MAP_PULSE_TO, "path": info["path"], "stops": info["stops"],
                                "marker": marker}, separators=(",", ":"))


def flames_in_bands(im, backdrop):
    """A backdrop's flames with their colours as 16 + band * 16 + index: the band each rectangle of them is in."""
    a = np.array(im, np.int32)
    y = 0
    flames, bands = backdrop["flames"], backdrop["bands"]
    for x0, y0, words, h, phase in flames["rects"]:
        band = max(k for k, b in enumerate(bands) if b[0] <= y0)
        assert band < 8
        part = a[y:y + h * flames["frames"]]
        part[part > 0] += 16 + band * 16
        y += h * flames["frames"]
    return Image.fromarray(a.astype(np.uint8), "L")


def build_backdrops(bd):
    """The backdrops, and each again with its palette's indices as grey levels, for the palette shader."""
    out = os.path.join(OUT, "backdrops")
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(BACKDROPS, out, ignore=shutil.ignore_patterns("painted"))   # painted sources stay in art/
    for n in os.listdir(BACKDROPS):
        if n.endswith(".png"):
            im = Image.open(os.path.join(BACKDROPS, n))
            if n.endswith("_flames.png"):
                im = flames_in_bands(im, bd[n[:-len("_flames.png")]])
            Image.frombytes("L", im.size, im.tobytes()).save(os.path.join(out, n[:-4] + "_idx.png"))


def build_themes(camp):
    """Role-indexed art, recoloured once per theme (the Amiga does this with its palette)."""
    for theme, t in camp["themes"].items():
        out = os.path.join(OUT, "themes", theme)
        os.makedirs(out, exist_ok=True)
        flat = []
        for c in t["palette"]:
            v = rgb24(c)
            flat += [v >> 16, v >> 8 & 255, v & 255]
        ims = [("playfield", theme_tiles(theme))]
        ims += [(sh["name"], sheet_image(sh)) for sh in SHEETS if sh.get("theme", theme) == theme]
        ims += [("gate_" + n, Image.open(os.path.join(ART, "gates", n + ".png")).copy()) for n in GATE_NAMES]
        for n, im in ims:
            im.putpalette(flat + [0] * (768 - len(flat)))
            im.save(os.path.join(out, n + ".png"), transparency=0)


def build_sheets(camp):
    """How each sheet is cut into frames, and which sheet each region's enemies, bosses and shots are on."""
    themes = camp["theme_order"]
    sheets = []
    for sh in SHEETS:
        ox, oy = sheet_offset(sh)
        cw, ch = cell_size(sh)
        sheets.append({"name": sh["name"], "fw": cw, "fh": ch, "n": len(sh["frames"]), "ox": ox, "oy": oy})
    shots_sheet, shots_frame = shot_tables(themes)
    write_json("sheets.json", {
        "sheets": sheets, "boss_sheet": [sheet_index(b) for b in BOSS_ORDER],
        "boss_act_frame": boss_act_frames(), "boss_painted": [int(b in BOSS_ART) for b in BOSS_ORDER],
        "rock_chunk_sheet": sheet_index("rock_chunks"),
        "shots_sheet": shots_sheet, "shots_frame": shots_frame,
        "shrine_sheet": [-1, *(sheet_index(n) for n in ("fireblade_altar", "scroll_shrine", "tome_shrine"))],
        "walker_a_sheet": enemy_sheet_table(themes, 0), "walker_b_sheet": enemy_sheet_table(themes, 1),
        "flyer_sheet": enemy_sheet_table(themes, 2), "npc_sheet": npc_sheet_table(themes)}, indent=1)


def build_audio(camp):
    """The effects as raw 8-bit signed 11025 Hz, and the music as the Amiga plays it (tools/audio/modplay.py: the player in
    mod.c and Paula), one pass of each tune; loop_offset is where a looping tune starts again (after the title's intro,
    which plays once). A tune is only rendered when its module is newer than its Ogg."""
    for n in ("sfx", "music"):
        os.makedirs(os.path.join(OUT, n), exist_ok=True)
    for n in SFX_NAMES:
        shutil.copy(os.path.join(AUDIO, "sfx", n + ".raw"), os.path.join(OUT, "sfx", n + ".raw"))
    loop_offset = []
    for n in TUNES:
        mod, ogg = os.path.join(AUDIO, "music", n + ".mod"), os.path.join(OUT, "music", n + ".ogg")
        with open(mod, "rb") as f:
            data = f.read()
        loop_offset.append(modplay.loop_start(data))
        if not os.path.exists(ogg) or os.path.getmtime(ogg) < os.path.getmtime(mod):
            render_ogg(data, ogg)
    write_json("audio.json", {"sfx": SFX_NAMES, "tunes": TUNES, "stage_music": stage_music(camp),
                              "loop": [True] * len(TUNES), "loop_offset": loop_offset}, indent=1)


def render_ogg(data, ogg):
    if not shutil.which("ffmpeg"):
        sys.exit(f"{os.path.relpath(ogg, ROOT)} is older than its module, and rendering it needs ffmpeg: install it and run this again")
    wav = ogg[:-4] + ".wav"
    modplay.write_wav(wav, modplay.render(data, loops=False))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-ar", "32000", "-c:a", "libvorbis", "-q:a", "1", ogg], check=True)
    os.remove(wav)


def build_godot():
    camp, bd = load_campaign(), load_backdrops()
    clear()
    build_common()
    build_kaela()
    build_levels(camp)
    build_skies(camp, bd)
    build_map()
    build_backdrops(bd)
    build_themes(camp)
    build_sheets(camp)
    build_audio(camp)
    # the game reads these files itself: keep them unimported so exports (Android) ship them
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "assets", "godot_keep_imports.py")], check=True)
    print("godot assets -> godot/shared")
