"""Kaela's frames (art/kaela, cut by tools/art/kaela/cut.py), her fireball and the combat effects (art/fx)."""
import os

from PIL import Image
import numpy as np

from tools.assets.encode import pixels
from tools.assets.paths import ROOT

KAELA_PNG = os.path.join(ROOT, "art", "kaela", "kaela.png")
CLIMB_H = 80          # each 128x128 climb cell is cropped to 64x80 (cols 0-63) for the body sprites
KAELA_SETS = [os.path.join(ROOT, "art", "kaela", n + ".png") for n in ("kaela_wood", "kaela", "kaela_dual")]
KAELA_CELL_H, KAELA_STAND = 96, 64      # a body cell's rows (tools/art/kaela/cut.py), and those of them she stands in
KAELA_FRAMES = 31     # game.h's KF_BODY: the frames in 128x96 cells; the climb's 5 follow (KF_LEDGE0..KF_CLIMB2)
KAELA_AFTER = 11      # then 128x96 cells again, the sheet's last: KF_LAND_HARD .. KF_SKID, KF_ASLASH .. KF_TUMBLE0 + 3
FB_PNG = os.path.join(ROOT, "art", "fx", "fireball.png")      # tools/art/fire/fireball.py
FB_FRAMES, FB_W, FB_H = 6, 40, 20
FX_PNG = os.path.join(ROOT, "art", "fx", "fx.png")            # tools/art/fire/fx.py
FX_JSON = os.path.join(ROOT, "art", "fx", "fx.json")


def climb_frames(set_png):
    """The ledge climb frames in a sprite set's palette, plus each frame's crop top (the same for every set: the
    highest top of any set's frame, so one window fits them all). Each set has its own climb (art/kaela/<set>_climb.png):
    she hangs holding her own sword."""
    src = Image.open(set_png[:-4] + "_climb.png")
    target = Image.open(set_png).getpalette()[:48]
    sp = src.getpalette()[:48]
    remap = [0]
    for i in range(1, 16):
        r, g, b = sp[i * 3:i * 3 + 3]
        best = min(range(1, 16), key=lambda j: (target[j * 3] - r) ** 2 + (target[j * 3 + 1] - g) ** 2 + (target[j * 3 + 2] - b) ** 2)
        remap.append(best)
    out = src.copy()
    px = out.load()
    for y in range(out.size[1]):
        for x in range(out.size[0]):
            px[x, y] = remap[px[x, y] & 15]
    out.putpalette(Image.open(set_png).getpalette())
    return out, climb_tops()


def climb_tops():
    tops = []
    sheets = [np.array(Image.open(p[:-4] + "_climb.png")) for p in KAELA_SETS]
    for f in range(sheets[0].shape[1] // 128):
        ys = np.concatenate([np.nonzero(a[:, f * 128:(f + 1) * 128].any(1))[0] for a in sheets])
        top, bot = int(ys.min()), int(ys.max())
        assert bot - top < CLIMB_H, "climb frame taller than the sprite"
        tops.append(min(top, 128 - CLIMB_H))
    return tops


def kaela_cells(path):
    """The set's frames as 128-wide cells (lists of rows), in game.h's KF_ order."""
    kap = pixels(Image.open(path))
    assert len(kap[0]) == (KAELA_FRAMES + KAELA_AFTER) * 128, path
    cl, tops = climb_frames(path)
    clp = pixels(cl)
    cells = [[r[f * 128:(f + 1) * 128] for r in kap] for f in range(KAELA_FRAMES)]
    cells += [[r[f * 128:(f + 1) * 128] for r in clp] for f in range(len(tops))]
    cells += [[r[f * 128:(f + 1) * 128] for r in kap] for f in range(KAELA_FRAMES, KAELA_FRAMES + KAELA_AFTER)]
    return cells


def half_rows(fr, x0):
    """[first row, height] of the 64 px half of a cell from column x0; [0, 0] if empty. A body cell's rows count from her
    standing height (KAELA_STAND rows above her feet): hair or a blade above it is on rows below 0."""
    rows = [y for y in range(len(fr)) if any(fr[y][x0:x0 + 64])]
    over = KAELA_CELL_H - KAELA_STAND if len(fr) == KAELA_CELL_H else 0
    return [rows[0] - over, rows[-1] + 1 - rows[0]] if rows else [0, 0]
