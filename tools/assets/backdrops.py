"""A region's air: its sky, its backdrop's bands and colours, what flickers in them, and the weather."""
import json
import math
import os

from tools.assets.encode import mix24, rgb24
from tools.assets.paths import BACKDROPS

FX_KINDS = {"flicker": 0, "pulse": 1, "flash": 2}
FX_WOBBLE = [int(128 + 127 * math.sin(i * 1.7) * math.sin(i * 0.61 + 1)) & 255 for i in range(32)]
WEATHER_MAX_H = 28
WEATHER_HASH = [(i * 167 + (i * i * 23) % 97) % 384 for i in range(64)]       # a strip's x, by strip and lap
WEATHER_SWAY = [round(16 * math.sin(i * math.pi / 16)) for i in range(32)]
FLAME_FRAMES, FLAME_TICKS = 6, 3   # make_backdrops.py; FLAME_FRAMES, FLAME_TICKS in flames.inc.c
SKY_STEPS = 121          # colour 0 at line 0 (under the HUD), then every 2 lines from line 16

# Impact flashes (update_fx in backdrop_fx.inc.c): the sky and backdrop jump towards these while the action freezes on a
# kill or a boss hit (impact), or on Kaela being hurt (hurt).
IMPACT = ("#ffffff", 120)
HURT = ("#ff2010", 104)


def load_backdrops():
    """art/backdrops/backdrops.json: per theme the backdrop's 15 colours (+ unused 0) and its bands: [first line, scroll
    rate in 1/16ths of the camera], up to 16 (backdrop_bands: y << 8 | rate, 0 ends the list); art/backdrops/<theme>.png
    is 384x256, indexed, colour 0 see-through."""
    p = os.path.join(BACKDROPS, "backdrops.json")
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


def sky24(camp, bd, name):
    """The sky gradient: 24-bit colour 0 for each step. From the region's stops in backdrops.json ([line, colour]
    pairs), else blended between the centres of campaign.json's 16 bands."""
    stops = bd.get(name, {}).get("sky")
    if not stops:
        bands = camp["themes"][name]["sky"]
        stops = [[16 * i + 8, c] for i, c in enumerate(bands[1:], 1)]
    stops = [(y, rgb24(c)) for y, c in stops]
    out = [0]
    for k in range(1, SKY_STEPS):
        y = 14 + 2 * k + 1                                   # the middle of the 2 lines
        if y <= stops[0][0]:
            out.append(stops[0][1])
            continue
        if y >= stops[-1][0]:
            out.append(stops[-1][1])
            continue
        i = next(j for j in range(len(stops) - 1) if stops[j][0] <= y < stops[j + 1][0])
        (y0, c0), (y1, c1) = stops[i], stops[i + 1]
        f = (y - y0) * 256 // (y1 - y0)
        ch = [((c0 >> sh & 255) * (256 - f) + (c1 >> sh & 255) * f + 128) >> 8 for sh in (16, 8, 0)]
        out.append(ch[0] << 16 | ch[1] << 8 | ch[2])
    return out


def sky_flash(camp, bd, name):
    """The sky while lightning flashes: half way to the region's flash colour."""
    fl = rgb24(bd.get(name, {}).get("flash_sky", "#000"))
    return [mix24(c, fl, 64) for c in sky24(camp, bd, name)]


def sky_impact(camp, bd, name, flash):
    col, k = flash
    return [mix24(c, rgb24(col), k) for c in sky24(camp, bd, name)]


def band_palettes(bd, name):
    """The 16 colours in effect in each band (a band with no palette of its own keeps the one above's; band 0's is
    the region's "palette"), as 24-bit values."""
    b = bd.get(name)
    if not b:
        return [[0] * 16]
    pals = [[rgb24(c) for c in b["palette"]]]
    for band in b["bands"][1:]:
        pals.append([rgb24(c) for c in band[2]] if len(band) > 2 else pals[-1])
    return pals


def backdrop_impact(bd, name, flash):
    col, k = flash
    return [[mix24(c, rgb24(col), k) for c in pal] for pal in band_palettes(bd, name)]
