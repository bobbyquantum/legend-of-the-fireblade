#!/usr/bin/env python3
"""Points along the Fireblade in each of Kaela's frames (game.h KF_ order), for the embers it sheds: 4 [x, y] per
frame from the top left of her box (18x54) facing right, -1 -1 where the frame has none (the climb). The blade is
the pixels of colour 13 (#ee7711) in the Fireblade set (art/kaela/kaela.png). Prints the C table (game/effects.inc.c
kaela_blade) and the GDScript one (game_logic.gd KAELA_BLADE).  python3 tools/art/fire/blade_points.py"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.assets.kaela import KAELA_CELL_H, KAELA_FRAMES, KAELA_SETS, kaela_cells

BOX_COL, BOX_ROW = 23, KAELA_CELL_H - 54           # her box's top left in a 128x96 cell, facing right


def biggest(m):
    """The largest 8-connected patch of the mask (the blade, not stray hair highlights), dilated by a pixel so a
    dotted blade holds together."""
    h, w = m.shape
    d = m.copy()
    d[1:] |= m[:-1]; d[:-1] |= m[1:]; d[:, 1:] |= m[:, :-1]; d[:, :-1] |= m[:, 1:]
    seen = np.zeros_like(d)
    best = []
    for y0, x0 in zip(*np.nonzero(d)):
        if seen[y0, x0]:
            continue
        stack, comp = [(y0, x0)], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            comp.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and d[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        stack.append((yy, xx))
        if len(comp) > len(best):
            best = comp
    best = [(y, x) for y, x in best if m[y, x]]
    return np.array([y for y, x in best], int), np.array([x for y, x in best], int)


def points():
    out = []
    for k, cell in enumerate(kaela_cells(KAELA_SETS[1])):
        a = np.array(cell)
        if KAELA_FRAMES <= k < KAELA_FRAMES + 5 or a.shape[0] != KAELA_CELL_H:
            out += [-1, -1] * 4
            continue
        ys, xs = biggest(a == 13)
        if len(xs) < 4:
            out += [-1, -1] * 4
            continue
        pts = np.stack([xs, ys], 1).astype(float)
        c = pts.mean(0)
        u, s, vt = np.linalg.svd(pts - c)
        t = (pts - c) @ vt[0]
        order = np.argsort(t)
        for q in (0.15, 0.4, 0.65, 0.9):
            x, y = pts[order[int(q * (len(order) - 1))]]
            out += [int(x) - BOX_COL, int(y) - BOX_ROW]
    return out


if __name__ == "__main__":
    p = points()
    rows = [", ".join(str(v) for v in p[i:i + 8]) for i in range(0, len(p), 8)]
    print("const signed char kaela_blade[] = {\n    " + ",\n    ".join(rows) + "\n};")
    print("const KAELA_BLADE := [\n\t" + ",\n\t".join(rows) + "\n]")
