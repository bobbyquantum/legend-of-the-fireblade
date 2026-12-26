#!/usr/bin/env python3
"""Combat effects in Kaela's sprite palette (art/kaela: 3, 4, 7, 9, 12, 13, 15 a fire ramp, 14 near white, 10, 11
greys): embers, a hit spark, a burst, a flame tongue, water spray, frost. The game shows them on her second sprite
pair beside her fireballs (sprites.inc.c update_sprites) and Godot draws them the same (main.gd draw_fx). Each effect type
(game.h FX_*) has its own frames, all in 32 px wide cells of its own height; art/fx/fx.png holds them in one row
of 32x32 cells (top aligned), art/fx/fx.json says [first cell, count, height] per type.
    python3 tools/art/fire/fx.py"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.fire import flames

RAMP = [3, 4, 7, 9, 12, 13, 15, 14]          # dark to white hot
W = 32


def ramp(h):
    """heat 0..1 -> index (0 below 0.08)"""
    out = np.zeros(h.shape, np.uint8)
    for i, c in enumerate(RAMP):
        out[h >= 0.08 + i * 0.9 / len(RAMP)] = c
    return out


def blob(size, r, heat):
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - (size - 1) / 2) ** 2 + (yy - (size - 1) / 2) ** 2)
    return np.clip((r + 0.5 - d) / max(r, 0.5), 0, 1) * heat


def ember():
    # a glowing mote dimming as it cools: white-hot core, orange, red, a dull speck
    out = []
    for r, hot in ((2.8, 1.0), (2.3, 0.85), (1.7, 0.6), (1.0, 0.35)):
        out.append(ramp(blob(8, r, hot) ** 0.6))
    return out, 8


def spark():
    # a hit: a white flash with rays, the rays flying out and thinning to dots
    size, out = 24, []
    c = (size - 1) / 2
    yy, xx = np.mgrid[0:size, 0:size]
    ang = np.arctan2(yy - c, xx - c)
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    rays = np.maximum(np.cos(ang * 4) ** 24, 0.75 * np.cos(ang * 4 + math.pi / 4) ** 40)
    for k in range(4):
        reach = 6 + k * 3.2
        core = np.clip(1 - d / (5.5 - k * 1.4), 0, 1) if k < 3 else 0
        ray = rays * np.clip(1 - np.abs(d - reach * 0.6) / (reach * 0.55), 0, 1) * (1 - k * 0.18)
        h = np.maximum(core, ray)
        if k >= 2:   # breaking up into sparks
            h = h * (((xx * 7 + yy * 13 + k * 5) % 5) < 3)
        out.append(ramp(h))
    return out, size


def burst():
    # a kill or a big blow: a ring of fire blowing outward with a hot heart, then smoke-dark embers
    size, out = 32, []
    c = (size - 1) / 2
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    ang = np.arctan2(yy - c, xx - c)
    rng = np.random.default_rng(5)
    wob = rng.random(16)
    def lumpy(a):
        i = (a + math.pi) / (2 * math.pi) * 16
        j = np.floor(i).astype(int)
        f = i - j
        return wob[j % 16] * (1 - f) + wob[(j + 1) % 16] * f
    for k in range(5):
        rad = 3 + k * 2.4 + lumpy(ang * 1 + k) * 2.0
        ring = np.clip(1 - np.abs(d - rad) / (3.2 - k * 0.35), 0, 1) * (1 - k * 0.17)
        heart = np.clip(1 - d / (7 - k * 1.5), 0, 1) if k < 3 else 0
        h = np.maximum(ring, heart)
        if k >= 3:
            h = h * (((xx * 5 + yy * 11 + k) % 4) < 2)
        out.append(ramp(h))
    return out, size


def flame():
    # a licking tongue of fire, 12x18 in a 32 wide cell (looping)
    fr = flames.flame_frames(12, 18, 6, seed=23, rise=3, fat=1.3, tongues=1.2)
    out = []
    for h in fr:
        idx = flames.despeckle(flames.to_indices(h, RAMP[:7], cut=0.16))
        cell = np.zeros((18, 16), np.uint8)
        cell[:, 2:14] = idx
        out.append(cell)
    return out, 18


def drop():
    # water spray: a foam droplet catching the light, stretching as it falls
    out = []
    for f in range(3):
        cell = np.zeros((8, 8), np.uint8)
        if f == 0:
            cell[2:6, 3:5] = 11; cell[3:5, 2:6] = 11; cell[3, 3] = 14; cell[2, 4] = 14
        elif f == 1:
            cell[2:7, 3:5] = 11; cell[3:5, 3] = 14; cell[6, 3:5] = 10
        else:
            cell[3:6, 3:5] = 10; cell[3, 3] = 11
        out.append(cell)
    return out, 8


def frost():
    # a twinkle of frost: a four-point glint
    out = []
    for r in (3, 2, 1, 0):
        cell = np.zeros((8, 8), np.uint8)
        c = 3
        for i in range(-r, r + 1):
            cell[c, c + i] = 11 if abs(i) == r and r else 14
            cell[c + i, c] = 11 if abs(i) == r and r else 14
        if r == 0:
            cell[c, c] = 11
        out.append(cell)
    return out, 8


# game.h FX_* order: EMBER, CINDER, SPARK, FLAME, DROP, FROST, BURST
MAKERS = [ember, None, spark, flame, drop, frost, burst]


def build():
    cells, table = [], []
    for k, make in enumerate(MAKERS):
        if make is None:
            table.append(table[0])           # cinders look like embers
            continue
        frames, h = make()
        table.append([len(cells), len(frames), h])
        for f in frames:
            c = np.zeros((32, W), np.uint8)
            fh, fw = f.shape
            c[:fh, (W - fw) // 2:(W - fw) // 2 + fw] = f   # centred across, top aligned
            cells.append(c)
    return cells, table


def main():
    cells, table = build()
    pal = Image.open(os.path.join(ROOT, "art", "kaela", "kaela.png")).getpalette()[:48]
    im = Image.fromarray(np.concatenate(cells, 1).astype(np.uint8), "P")
    im.putpalette(pal + [0] * (768 - 48))
    os.makedirs(os.path.join(ROOT, "art", "fx"), exist_ok=True)
    im.save(os.path.join(ROOT, "art", "fx", "fx.png"), transparency=0)
    with open(os.path.join(ROOT, "art", "fx", "fx.json"), "w") as f:
        json.dump(table, f)
    print(table)


if __name__ == "__main__":
    main()
