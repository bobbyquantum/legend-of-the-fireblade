"""gfx_data.c and the regions' files FB.<theme>: everything the A1200 draws, packed."""
import json
import os
import struct

from PIL import Image
import numpy as np

from tools.art.backdrops.make_backdrops import check_bands
from tools.disk import lz
from tools.assets import cutscenes
from tools.assets.backdrops import (
    FLAME_FRAMES, FLAME_TICKS, FX_KINDS, FX_WOBBLE, WEATHER_HASH, WEATHER_MAX_H, WEATHER_SWAY, band_palettes,
    load_backdrops, sky24)
from tools.assets.campaign import GATE_NAMES
from tools.assets.encode import amiga_rgb, c_array, c_string, chunky, chunky4, deflate, pixels, plane_word, rgb24
from tools.assets.kaela import FB_FRAMES, FB_H, FB_PNG, FB_W, FX_JSON, FX_PNG, KAELA_SETS, half_rows, kaela_cells
from tools.assets.paths import BACKDROPS, COMMON, ROOT
from tools.assets.sheets import (
    BOSS_ART, BOSS_ORDER, ENEMY_SHEETS, SHEETS, cell_size, crop_sheet, enemy_sheet_table,
    npc_sheet_table, sheet_image, sheet_index, sheet_offset, shot_tables)
from tools.assets.tiles import GATE_KIT, GATE_KIT_N, TILE_POSITIONS, theme_tiles
from tools.assets.world_map import MAP_PULSE_TO, MAP_RESERVED, map_assets

PK_TILES, PK_BACKDROP, PK_FLAMES, PK_SHEET = range(4)            # what is in a region's file


def pack_file(entries):
    """A region's file: "FBR1", the number of entries, then per entry its kind (PK_*), index (a sheet's number),
    offset from the start of the file and unpacked length, all longs; then the entries' data, raw DEFLATE, each
    from a 4-byte boundary."""
    head = 8 + 16 * len(entries)
    body, table = bytearray(), bytearray()
    for kind, index, raw in entries:
        off = head + len(body)
        table += struct.pack(">IIII", kind, index, off, len(raw))
        body += deflate(raw)
        body += bytes(-len(body) % 4)
    return b"FBR1" + struct.pack(">I", len(entries)) + bytes(table) + bytes(body)


def tile_banks(themes, used_gfx, packs):
    """Each region's tiles, TILE_POSITIONS + 1 of them (tile 0: empty), into its file."""
    g = []
    for theme in themes:
        pf = theme_tiles(theme)
        # chunky, two pixels a byte (high nibble first), tile after tile: it packs smaller than planes; region.inc.c
        # load_region turns each 8-byte row into its 4 plane words in place
        a = np.array(pf, np.uint8)
        cols = pf.size[0] // 16
        raw = bytearray(128)                     # tile 0: empty
        used = used_gfx.get(theme, set())
        for t in range(TILE_POSITIONS):
            ox, oy = (t % cols) * 16, (t // cols) * 16
            # only the tiles the region's rooms draw go on the disk (it is full): the cells' own, the flames' flicker
            # frames (playfield.inc.c animate_tiles) and the wall of fire's
            if GATE_KIT + 12 <= t < GATE_KIT + GATE_KIT_N:
                in_use = (t - (t - GATE_KIT) % 4) + 1 in used
            elif 48 <= t <= 50:
                in_use = 15 in used
            else:
                in_use = t + 1 in used
            if oy >= pf.size[1] or (used and not in_use):   # (a region with no rooms, the cards': all of it)
                raw += bytes(128)                # the plain sheet has none of the extra positions
                continue
            tl = a[oy:oy + 16, ox:ox + 16]
            raw += ((tl[:, 0::2] << 4) | tl[:, 1::2]).astype(np.uint8).tobytes()
        packs[theme].append((PK_TILES, 0, bytes(raw)))
    g.append(f"const int tile_positions = {TILE_POSITIONS + 1};")
    return g


def backdrops(camp, bd, packs):
    """Playfield 2: one 384 px period of lines 16-255, chunky (a quarter smaller packed than planes), into the region's file; every band's colours; the skies."""
    g = []
    themes = camp["theme_order"]
    for name in themes:
        b = bd.get(name)
        if not b:
            continue
        im = Image.open(os.path.join(BACKDROPS, name + ".png"))
        assert im.size == (384, 256), name
        px = pixels(im)
        check_bands(name, np.array(px, np.uint8), b["bands"], b["palette"])
        packs[name].append((PK_BACKDROP, 0, chunky(np.array(px[16:], np.uint8))))
    bandpal = []
    for name in themes:
        pals = band_palettes(bd, name)
        bandpal += [c for pal in pals + [pals[-1]] * (16 - len(pals)) for c in pal]
    # (deflated: 8 KB raw, mostly repeats; main.c unpacks it into the bss at start-up)
    g.append(c_array("backdrop_bandpal24_z", "unsigned char",
                     list(deflate(b"".join(int(v, 0).to_bytes(4, "big") if isinstance(v, str) else int(v).to_bytes(4, "big")
                                           for v in bandpal)))))
    assert len(bandpal) <= 8 * 256, "main.c backdrop_bandpal24 holds 8 themes"
    g.append(f"const int backdrop_bandpal24_n = {len(bandpal)};")
    g.append(c_array("theme_palettes24", "unsigned int", [rgb24(c) for name in themes for c in camp["themes"][name]["palette"]]))
    g.append(c_array("theme_sky24", "unsigned int", [v for name in themes for v in sky24(camp, bd, name)]))
    return g


def backdrop_fx(themes, bd):
    """Living backdrops: colour effects per theme (see update_fx in backdrop_fx.inc.c)."""
    g = []
    fx_rows, first = [], [0]
    for name in themes:
        for f in bd.get(name, {}).get("fx", []):
            fx_rows.append("  { %d, %d, %d, %d, %d, 0x%06x }," % (FX_KINDS[f["kind"]], f.get("band", 0) << 4 | f["index"], f.get("len", 0),
                                                              f.get("phase", 0), f.get("period", 0), rgb24(f["to"])))
        first.append(len(fx_rows))
    g.append("typedef struct { unsigned char kind, index, len, phase; unsigned short param; unsigned int to; } Fx;")
    g.append("const Fx fx_table[] = {\n" + ("\n".join(fx_rows) or "  { 0, 0, 0, 0, 0, 0 },") + "\n};")
    g.append(c_array("fx_first", "short", first))
    g.append(c_array("fx_wobble", "unsigned char", FX_WOBBLE))
    # the lightning, impact and hurt skies are worked out from theme_sky24 at a region's start (backdrop_fx.inc.c prepare_fx,
    # the same sums as sky_flash and sky_impact): only each region's flash colour is kept (saves 23 disk blocks)
    g.append(c_array("theme_flash_sky24", "unsigned int",
                     [f"0x{rgb24(bd.get(n, {}).get('flash_sky', '#000')):06x}" for n in themes]))
    return g


def weather(themes, bd):
    """Ambient particles on sprite 4 (update_weather in weather.inc.c): per theme two 64 px wide patterns of h lines in
    sprite format (4 words plane 0, 4 words plane 1 a line), LZ-packed."""
    g = []
    wrows, wcols, wnames = [], [], []
    for name in themes:
        w = bd.get(name, {}).get("weather")
        if not w:
            wrows.append("  { 0, 0, 0, 0, 0, 0 },")
            wcols += [0, 0, 0]
            wnames.append("0")
            continue
        assert w["h"] <= WEATHER_MAX_H and w["strips"] % 2 == 0 and w["h"] + 2 <= 240 // w["strips"], name
        wrows.append("  { %d, %d, %d, %d, %d, %d }," % (w["vy"], w["vx"], w["sway"], w["rate"], w["h"], w["strips"]))
        wcols += [rgb24(c) for c in w["cols"]]
        raw = bytearray()
        for pat in w["rows"]:
            for r in pat:
                row = [int(ch) for ch in r]
                for plane in (0, 1):
                    for x0 in range(0, 64, 16):
                        v = plane_word(row, x0, plane)
                        raw += bytes([v >> 8, v & 255])
        g.append(c_array(f"weather_{name}", "unsigned char", list(lz.compress(bytes(raw))), 32))
        wnames.append(f"weather_{name}")
    g.append("typedef struct { short vy, vx, sway, rate, h, strips; } Weather;")
    g.append("const Weather weather_cfg[] = {\n" + "\n".join(wrows) + "\n};")
    g.append(c_array("weather_cols24", "unsigned int", wcols))
    g.append("const unsigned char *const weather_gfx[] = { " + ", ".join(wnames) + " };")
    g.append(c_array("weather_hash", "short", WEATHER_HASH))
    g.append(c_array("weather_sway", "signed char", WEATHER_SWAY))
    return g


def flames(themes, bd, packs):
    """Animated flames in the backdrop (animate_flames in flames.inc.c): per theme up to 8 rectangles [x0, y0, words, h,
    phase], their frames one after another, each frame h lines of 4 plane rows, into the region's file."""
    g = []
    frects, fcount, fbytes, fmax = [], [], [], 0
    for name in themes:
        fl = bd.get(name, {}).get("flames")
        if not fl:
            fcount.append(0); fbytes.append(0); frects += [0] * 40
            continue
        assert len(fl["rects"]) <= 8 and fl["frames"] == FLAME_FRAMES and fl["ticks"] == FLAME_TICKS, name
        px = pixels(Image.open(os.path.join(BACKDROPS, name + "_flames.png")))
        raw, y = bytearray(), 0
        for x0, y0, words, h, phase in fl["rects"]:
            for f in range(fl["frames"]):
                for line in px[y:y + h]:
                    for pl in range(4):
                        for xw in range(words):
                            w = plane_word(line, xw * 16, pl)
                            raw += bytes([w >> 8, w & 255])
                y += h
        frects += [v for r in fl["rects"] for v in r] + [0] * (40 - 5 * len(fl["rects"]))
        fcount.append(len(fl["rects"])); fbytes.append(len(raw)); fmax = max(fmax, len(raw))
        packs[name].append((PK_FLAMES, 0, bytes(raw)))
    g.append(c_array("flame_rects", "short", frects))
    g.append(c_array("flame_count", "unsigned char", fcount))
    g.append(c_array("flame_bytes", "unsigned int", fbytes))
    g.append(f"const unsigned int flame_buf_bytes = {(fmax + 7) & ~7};")
    g.append("const unsigned char *flame_data[] = { " + ", ".join(["0"] * len(themes)) + " };     /* set from FB.<theme> */")
    g.append("const unsigned char *backdrop_data[] = { " + ", ".join(["0"] * len(themes)) + " };  /* set from FB.<theme> */")
    return g


def kaela_sets():
    """Kaela: AGA 64 px wide sprites in attached pairs, one set per sword (wooden, Fireblade, Fireblade + Frostbite). Each frame
    is two halves of its 128 px cell (the body, then what's in front: the blade's arc), each half a pair of sprites cropped to
    the rows it uses, facing right only. The game unpacks the set in use (kaela_sets) when a level starts, then a frame
    into Chip RAM from it when it's shown (kaela.inc.c, kaela_unpack), and
    mirrors it as it goes when she faces left, so the whole set never sits unpacked in Chip RAM. The packing is made to
    unpack fast on a 68020 with no Fast RAM (LZ took 100 raster lines a frame): a sprite line is four longs (two per plane),
    and only those that aren't zero are kept. A half is: for each of its two sprites, a mask byte per line (which longs
    are kept, bit 3 the first), then, from the next 4-byte boundary, the kept longs of the first sprite's lines and then the second's. On the
    disk, and in memory but for the set in use, a set is just its halves' rows, chunky and deflated (a third of the size):
    kaela_load_set makes the above of them. kaela_part_rows: for each set, frame and
    half, its first row (half_rows) and its height (0: empty); kaela_part_off: where it starts in that set, unpacked.
    """
    g = []
    pals = []
    parts_info, parts_off, slot, blobs = [], [], 0, []
    for k, path in enumerate(KAELA_SETS):
        ka = Image.open(path)
        cells = kaela_cells(path)
        blob, disk = bytearray(), bytearray()
        for fr in cells:
            for x0 in (0, 64):
                rows = [y for y in range(len(fr)) if any(fr[y][x0:x0 + 64])]
                if not rows:
                    parts_info += [0, 0]
                    parts_off.append(0)
                    continue
                top, h = rows[0], rows[-1] + 1 - rows[0]
                disk += chunky(np.array([fr[y][x0:x0 + 64] for y in range(top, top + h)], np.uint8))
                masks, longs = bytearray(), bytearray()
                for pair in (0, 1):
                    nib = []
                    for y in range(top, top + h):
                        w = []
                        for plane in (pair * 2, pair * 2 + 1):
                            w += [plane_word(fr[y], x0 + i * 16, plane) for i in range(4)]
                        m = 0
                        for i in range(4):
                            v = (w[i * 2] << 16) | w[i * 2 + 1]
                            if v:
                                m |= 8 >> i
                                longs += struct.pack(">I", v)
                        nib.append(m)
                    masks += bytes(nib)
                masks += bytes(-len(masks) % 4)
                slot = max(slot, 16 + h * 8)
                parts_info += half_rows(fr, x0)
                parts_off.append(len(blob))
                blob += masks + longs
        blobs.append(len(blob))
        g.append(c_array(f"kaela_set{k}", "unsigned char", list(deflate(bytes(disk))), 32))
        pals += [amiga_rgb(ka.getpalette()[i * 3:i * 3 + 3]) for i in range(16)]
    g.append("const unsigned char *const kaela_sets[] = { " + ", ".join(f"kaela_set{k}" for k in range(len(KAELA_SETS))) + " };")
    g.append(c_array("kaela_set_bytes", "unsigned long", blobs))
    g.append(c_array("kaela_part_rows", "short", parts_info))
    g.append(c_array("kaela_part_off", "unsigned long", parts_off))
    g.append(f"const unsigned long kaela_slot_words = {slot};")
    g.append(c_array("kaela_palettes", "unsigned short", pals))
    return g


def fireball_and_effects():
    """Kaela's fireball and the combat effects (sprites.inc.c, update_sprites), packed together as fx_spr_z: first the
    fireball's FB_FRAMES frames flying right, each a pair of 64 px sprites' lines (4 words of the even plane, 4 of
    the odd), in her palette (the game mirrors them for flying left); then each effect cell (tools/art/fire/fx.py) as a
    pair of 32 px sprites' lines (2 words of the even plane, 2 of the odd), its type's height."""
    g = []
    fpx = pixels(Image.open(FB_PNG))
    assert len(fpx) == FB_H and len(fpx[0]) == FB_FRAMES * FB_W
    fw = []
    for f in range(FB_FRAMES):
        cell = [r[f * FB_W:(f + 1) * FB_W] for r in fpx]
        for spr in (0, 1):
            for row in cell:
                line = list(row) + [0] * (64 - FB_W)
                for plane in (spr * 2, spr * 2 + 1):
                    fw += [plane_word(line, i * 16, plane) for i in range(4)]
    xpx = pixels(Image.open(FX_PNG))
    xinfo = json.load(open(FX_JSON))
    cell_h = {}
    for first, count, h in xinfo:
        for c in range(first, first + count):
            cell_h[c] = h
    offs = []
    for c in range(len(xpx[0]) // 32):
        offs.append(len(fw) - FB_FRAMES * 2 * FB_H * 8)
        for spr in (0, 1):
            for row in xpx[:cell_h[c]]:
                line = row[c * 32:(c + 1) * 32]
                for plane in (spr * 2, spr * 2 + 1):
                    fw += [plane_word(line, i * 16, plane) for i in range(2)]
    raw = b"".join(struct.pack(">H", v) for v in fw)
    assert len(fw) + FB_FRAMES * 2 * FB_H * 8 <= 2 * FB_FRAMES * 2 * FB_H * 8 + 3800, "effects too big for sprites.inc.c FX_MEM"
    g.append(c_array("fx_spr_z", "unsigned char", list(deflate(raw))))
    g.append(f"const unsigned long fx_spr_bytes = {len(raw)};")
    g.append(c_array("fx_info", "short", [v for t in xinfo for v in t]))
    g.append(c_array("fx_cell_off", "unsigned short", offs))
    return g


def bob_sheets(themes, packs):
    """Every sheet's frames, a region's own in its file, and which sheet each enemy, boss and shot uses."""
    g = []
    entries = []
    for sh in SHEETS:
        c = cell_size(sh)
        im, cx, cy, fw, fh = crop_sheet(sheet_image(sh), c)
        name, n = sh["name"], im.size[0] // fw
        g.append(f"/* {name}: {n} frames of {fw}x{fh} (cut from {c[0]}x{c[1]}), facing right */")
        raw = chunky4(im, fw, fh)
        owners = [t for t in themes if name in ENEMY_SHEETS.get(t, ()) or (name in BOSS_ART and BOSS_ART[name][1] == t)
                  or sh.get("region") == t or name == f"villagers_{t}"]
        if owners:                               # a region's grunts: in its file, FB.<theme>
            for t in owners:
                packs[t].append((PK_SHEET, sheet_index(name), raw))
            gname = "0"
        else:
            g.append(c_array(f"{name}_lz", "unsigned char", list(deflate(raw)), 32))
            gname = f"(const unsigned short *){name}_lz"
        ox, oy = sheet_offset(sh)
        # each frame's first used row and row count, so a blit skips the empty rows above and below it
        cpx = pixels(im)
        rows = []
        for f in range(n):
            used = [y for y in range(fh) if any(cpx[y][f * fw:(f + 1) * fw])] or [0]
            rows += [used[0], used[-1] - used[0] + 1]
        g.append(c_array(f"{name}_rows", "unsigned char", rows))
        entries.append(f"  {{ {gname}, 0, {name}_rows, {fw}, {fh}, {n}, {ox + cx}, {oy + cy} }},")
    g.append("typedef struct { const unsigned short *gfx, *mask; const unsigned char *rows; short fw, fh, n, ox, oy; unsigned char *cols; } Sheet;")
    g.append("Sheet bob_sheets_src[] = {   /* gfx 0: a region's grunts, set from FB.<theme> */\n" + "\n".join(entries) + "\n};")
    g.append(f"const int num_bob_sheets = {len(SHEETS)};")
    g.append(c_array("boss_sheet", "short", [sheet_index(b) for b in BOSS_ORDER]))
    g.append(f"const short rock_chunk_sheet = {sheet_index('rock_chunks')};")
    shots, sframes = shot_tables(themes)
    g.append(c_array("shots_sheet", "short", shots))
    g.append(c_array("shots_frame", "signed char", sframes))       # [region * NUM_SF + SF_*]
    g.append("const short shrine_sheet[4] = { -1, %d, %d, %d };" % (sheet_index("fireblade_altar"),
             sheet_index("scroll_shrine"), sheet_index("tome_shrine")))     # per PU_*: what the power lies on
    for k, nm in enumerate(("walker_a_sheet", "walker_b_sheet", "flyer_sheet")):
        g.append(c_array(nm, "short", enemy_sheet_table(themes, k)))
    g.append(c_array("npc_sheet", "short", npc_sheet_table(themes)))
    return g


def font():
    """95 glyphs, 13 rows each, one byte per row."""
    fnt = Image.open(os.path.join(COMMON, "font.png"))
    fp = fnt.load()
    rows = []
    for c in range(95):
        for y in range(13):
            v = 0
            for x in range(8):
                v = (v << 1) | (1 if fp[c * 8 + x, y] else 0)
            rows.append(v)
    return [c_array("font_data", "unsigned char", rows, 26)]


def world_map():
    """The route and the stops, and their colours (the map itself is in FB.pics: cutscenes.py)."""
    g = []
    _idx, _pal, info, marker = map_assets()
    g.append(f"const short map_pic = {cutscenes.picture_ids().index(cutscenes.MAP_ID)};")
    g.append(c_array("map_own24", "unsigned int", [f"0x{MAP_RESERVED[k]:06x}" for k in sorted(MAP_RESERVED)], 8))
    g.append(c_array("map_pulse_to24", "unsigned int", [f"0x{c:06x}" for c in MAP_PULSE_TO]))
    g.append(c_array("map_path", "unsigned short", [v for xy in info["path"] for v in xy]))
    g.append(f"const int map_path_len = {len(info['path'])};")
    g.append(c_array("map_stops", "short", info["stops"]))
    g.append(f"const int map_num_stops = {len(info['stops'])};")
    g.append(c_array("map_marker", "unsigned char", [v for r in marker for v in r], 9))
    return g


def doors():
    """The doors at the ways out (tools/art/gates.py): exit, boss gate; role-indexed, planar rows of 4 planes, deflated."""
    g = []
    gw, gh = [], []
    for k, n in enumerate(GATE_NAMES):
        im = Image.open(os.path.join(ROOT, "art", "gates", n + ".png"))
        gp = pixels(im)
        words = []
        for y in range(im.size[1]):
            for p in range(4):
                words += [plane_word(gp[y], x, p) for x in range(0, im.size[0], 16)]
        raw = b"".join(struct.pack(">H", w) for w in words)
        gw.append(im.size[0]); gh.append(im.size[1])
        g.append(c_array(f"gate{k}_gfx", "unsigned char", list(deflate(raw)), 40))
    g.append("const unsigned char *const gate_gfx[] = { " + ", ".join(f"gate{k}_gfx" for k in range(len(GATE_NAMES))) + " };")
    g.append(c_array("gate_size", "short", [v for k in range(len(gw)) for v in (gw[k], gh[k])]))
    return g


def hud():
    """The HUD (tools/art/hud.py): its own 16 colours; the art's top 16 rows as 4 interleaved planes of 40 bytes,
    then the full and empty heart cells and her head (16 rows x 4 planes, one 16 px word each)."""
    g = []
    im = Image.open(os.path.join(ROOT, "art", "hud", "hud.png"))
    hj = json.load(open(os.path.join(ROOT, "art", "hud", "hud.json")))
    hp = im.load()

    def hud_byte(x0, y, p):
        v = 0
        for x in range(x0, x0 + 8):
            v = (v << 1) | ((hp[x, y] >> p) & 1)
        return v

    g.append(c_array("hud_palette24", "unsigned int", ["0x" + c[1:] for c in hj["palette"]]))
    g.append(c_array("hud_art", "unsigned char", [hud_byte(xb, y, p) for y in range(16) for p in range(4) for xb in range(0, 320, 8)], 40))
    g.append(c_array("hud_hearts", "unsigned short", [hud_byte(k * 16, 16 + y, p) << 8 | hud_byte(k * 16 + 8, 16 + y, p)
                     for k in range(3) for y in range(16) for p in range(4)], 16))
    g.append(c_array("hud_ice_icon", "unsigned char", [hud_byte(112 + 8 * b, 16 + y, p)
                     for y in range(14) for p in range(4) for b in range(2)], 8))   # rows 0-13, x 112-127, with ice
    g.append(c_array("hud_bar_rows", "unsigned char", hj["bar_fill"]["magic"] + hj["bar_fill"]["boss"] + hj["bar_empty"]))
    g.append(c_array("hud_layout", "short", [hj["hearts"]["x"], hj["hearts"]["pitch"], hj["bar_y"],
                     *hj["magic"]["region"], *hj["magic"]["bar"], *hj["boss"]["region"], *hj["boss_row"]["bar"], hj["boss_row"]["icon"],
                     *(hj["lives"][k] for k in ("right", "pitch", "tight_right", "tight", "gold"))]))
    return g


def region_files(themes, packs, outdir):
    """FB.<theme> on the game disk, read when a region starts (region.inc.c, load_region)."""
    g = []
    pmax = 0
    for theme in themes:
        blob = pack_file(packs[theme])
        pmax = max(pmax, len(blob))
        with open(os.path.join(outdir, "FB." + theme), "wb") as f:
            f.write(blob)
    g.append("const char *const region_files[] = { " + ", ".join(c_string("PROGDIR:FB." + t) for t in themes) + " };")
    g.append(f"const unsigned long region_file_max = {(pmax + 7) & ~7};")
    return g


def write_art(camp, used_gfx, outdir):
    """gfx_data.c (it lies in the program in this order) and the regions' files."""
    themes, bd = camp["theme_order"], load_backdrops()
    packs = {t: [] for t in themes}              # per theme: (kind, index, raw bytes) for its file FB.<theme>
    bands = []                                   # 16 a theme: first line << 8 | scroll rate; 0 ends them
    for t in themes:
        own = [b[0] << 8 | b[1] for b in bd[t]["bands"]] if t in bd else [16 << 8]
        bands += own + [0] * (16 - len(own))
    lines = [
        "/* generated by tools/assets/build_assets.py: lives in Chip RAM (whole hunk is MEMF_CHIP) */",
        *tile_banks(themes, used_gfx, packs),
        *backdrops(camp, bd, packs),
        *backdrop_fx(themes, bd),
        *weather(themes, bd),
        c_array("backdrop_bands", "unsigned short", bands),
        *flames(themes, bd, packs),
        *kaela_sets(),
        *fireball_and_effects(),
        *bob_sheets(themes, packs),
        *font(),
        *world_map(),
        *doors(),
        *hud(),
        *region_files(themes, packs, outdir)]
    with open(os.path.join(outdir, "gfx_data.c"), "w") as f:
        f.write("\n".join(lines) + "\n")
