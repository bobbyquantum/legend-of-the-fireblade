#!/usr/bin/env python3
"""Cuts Kaela's painted sprite sheets (art/kaela/src/*.png) into the game's frames.

    python3 tools/art/kaela/cut.py [--preview out.png]          (from the repo root)

The sources are pictures made with an image model (ElevenLabs, GPT Image; prompts in art/kaela/README.md), each a few
rows of poses on a see-through background, facing right. SHEETS says which pose is which. Every pose is cut out as a
connected piece (by_piece from tools/art/mobs/cut.py), scaled so the whole sheet matches the heights in
boxes.json, and put in a 128x96 cell with her feet on the bottom row and the middle of her body on column 32: standing
she is 64 rows tall, and the rows above that are for flying hair, raised arms and blades
(game.h KF_* order). The ledge-climb poses go in 128x128 cells placed as boxes.json says (hands on the ledge corner).

For each sword set (wooden, Fireblade, Fireblade + Frostbite: SETS) it writes art/kaela/<set>.png (42 cells, the KF_*
order without the climb) and art/kaela/<set>_climb.png. All are indexed, index 0 see-through,
15 colours of the set's own (an attached sprite pair), and the fire ramp tools/art/fire/fireball.py draws with
(indices 3, 4, 7, 9, 12, 13, 15, dark to bright) holds the set's fire colours.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.mobs.cut import label, runs, segment

SRC = os.path.join(ROOT, "art", "kaela", "src")
OUT = os.path.join(ROOT, "art", "kaela")
# where each pose goes in its cell, [x0, y0, x1, y1]: her sizes and places in the game, which the poses are fitted to
BOXES = os.path.join(ROOT, "tools", "art", "kaela", "boxes.json")

# game.h KF_* order: the 31 body frames, then KF_LAND_HARD .. KF_SKID (the climb's five sit between them in the game)
BODY = (["idle0", "idle1"] + [f"run{i}" for i in range(6)] + ["jump", "fall", "slash0", "slash1", "slash2", "hurt",
        "thrust0", "thrust1", "thrust2", "cleave0", "cleave1", "cleave2"] + [f"sprint{i}" for i in range(6)]
        + [f"roll{i}" for i in range(4)] + ["cast", "land_hard", "vault0", "vault1", "skid",
        "aslash", "plunge", "lunge"] + [f"tumble{i}" for i in range(4)])
CELL_H, STAND_H = 96, 64             # a body cell's rows; the lowest STAND_H are the ones her height is drawn to
CLIMB = ["ledge0", "ledge1", "climb0", "climb1", "climb2"]
# each sheet: rows of pose names, left to right ("-" = a pose there that isn't used)
SHEETS = {
    "move":   [["-"] * 6, ["idle0", "idle1", "jump", "fall", "hurt", "cast"]],     # (its run had no passing poses)
    "combat": [["slash0", "slash1", "slash2", "thrust0", "thrust1", "thrust2"],
               ["cleave0", "cleave1", "cleave2", "vault0", "vault1", "land_hard"]],
    "agile":  [[f"sprint{i}" for i in range(6)], ["roll0", "roll1", "roll2", "roll3", "skid", "-"]],
    "climb":  [["old_ledge0", "old_ledge1", "climb0", "climb1", "climb2"]],   # (its hangs only set its scale now)
    # a real run cycle (contact, down, passing, each leg in turn); a rising slash, a downward plunge, the flame
    # dash's lunge with the whole blade out front, a side-on ledge hang with both hands on the edge, a tight tumble
    "stride": [[f"run{i}" for i in range(6)], ["aslash", "plunge", "lunge", "ledge0", "ledge1", "tumble0"]],
}
# the stride sheet's ledge hangs came with a stone pillar beside her: its stone is taken out of these boxes (x0, y0, x1, y1)
WALLS = {"stride": [(834, 380, 900, 428), (845, 380, 900, 720), (1019, 380, 1090, 428), (1031, 380, 1090, 720)]}
# frames the game no longer shows (the roll's middle is the tumble now)
UNUSED = ["roll2"] + [f"sprint{i}" for i in range(6)]     # (the run's new stride serves the sprint too)
# sword sets: source file suffix per set (art/kaela/src/<sheet><suffix>.png; falls back to the Fireblade's)
SETS = {"kaela_wood": "_wood", "kaela": "", "kaela_dual": "_dual"}
FIRE_RAMP = [3, 4, 7, 9, 12, 13, 15]
# where a pose's effect touches the next pose in the source, the pixels inside these polygons (source coordinates)
# go to the named pose whatever the flood says: {sheet: [(pose, [(x, y), ...]), ...]}
CLAIMS = {
    "combat": [("slash1", [(320, 172), (445, 182), (445, 228), (320, 228)]),                 # its fire trail
               ("slash2", [(520, 95), (672, 95), (672, 222), (600, 252), (520, 252)])],   # its fire arc
}


def erode(m, r):
    """A mask shrunk by r pixels (a square), so blades, arcs and hair strands drop away and bodies stay."""
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] &= out[:-1]
        o[:-1] &= out[1:]
        o[:, 1:] &= out[:, :-1]
        o[:, :-1] &= out[:, 1:]
        out = o
    return out


def by_piece(mk, y0, y1, n, claims=None):
    """The poses of a row: the n biggest bodies (the mask eroded so thin things don't join them), then every pixel of
    the row goes to the body it is nearest to along the mask (a flood from all bodies at once), so a sword or a fire
    arc goes with the hand that holds it even where it touches the next pose. Bits that don't touch any body go to
    the nearest body whose middle is to their left: she faces right, so a loose flame is in front of its pose."""
    from collections import deque
    m = mk[y0:y1] > 0
    for r in (5, 8, 11, 14, 18):                 # shrink until the bodies come apart (hair can join two)
        lab, cnt = label(erode(m, r), 1)
        mass = np.bincount(lab.ravel(), minlength=cnt + 1)
        mass[0] = 0
        order = np.argsort(-mass)[:n]
        if cnt >= n and mass[order[-1]] >= 0.25 * mass[order[0]]:
            break
    else:
        return None
    mid = {c: np.median(np.nonzero(lab == c)[1]) for c in order}
    order = sorted(order, key=lambda c: mid[c])
    own = np.zeros(m.shape, np.int32)
    for k, cm in (claims or {}).items():          # forced pixels (CLAIMS), row coordinates
        own[cm[y0:y1] & m] = k
    q = deque()
    for k, c in enumerate(order, 1):
        ys, xs = np.nonzero(lab == c)
        keep = own[ys, xs] == 0
        ys, xs = ys[keep], xs[keep]
        own[ys, xs] = k
        q.extend(zip(ys.tolist(), xs.tolist()))
    h, w = m.shape
    while q:
        y, x = q.popleft()
        k = own[y, x]
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not own[ny, nx]:
                own[ny, nx] = k
                q.append((ny, nx))
    rest = m & (own == 0)
    if rest.any():
        rl, rn = label(rest, 1)
        mids = [mid[c] for c in order]
        for c in range(1, rn + 1):
            sel = rl == c
            if sel.sum() < 30:
                continue
            cx = np.nonzero(sel)[1].mean()
            left = [k for k, mm in enumerate(mids, 1) if mm <= cx]
            own[sel] = left[-1] if left else 1
    out = []
    for k in range(1, n + 1):
        pm = np.zeros(mk.shape, np.int32)
        pm[y0:y1] = own == k
        out.append(pm)
    return out


def dilate(m, r):
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] |= out[:-1]
        o[:-1] |= out[1:]
        o[:, 1:] |= out[:, :-1]
        o[:, :-1] |= out[:, 1:]
        out = o
    return out


def strip_wall(im, rects):
    """Takes the grey-brown stone out of the boxes, then the mortar lines left (thin, or small bits)."""
    rgb = im[..., :3].astype(int)
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1)
    stone = (sat < 0.38) & (rgb[..., 0] >= rgb[..., 2] + 4)
    out = im.copy()
    for x0, y0, x1, y1 in rects:
        keep = (out[y0:y1, x0:x1, 3] > 100) & ~stone[y0:y1, x0:x1]
        op = dilate(erode(keep, 2), 3) & keep
        lab, n = label(op.astype(np.int32), 1)
        size = np.bincount(lab.ravel())
        big = (size[lab] > 400) & (lab > 0)
        out[y0:y1, x0:x1, 3] = np.where(big, out[y0:y1, x0:x1, 3], 0)
    return out


def poses(path, rows, claims=(), walls=()):
    """{name: RGBA crop} for one source sheet."""
    from PIL import ImageDraw
    im = np.array(Image.open(path).convert("RGBA"))
    if walls:
        im = strip_wall(im, walls)
    alpha = (im[..., 3] > 100).astype(np.int32)
    bands = runs(alpha.sum(1) > 0, 10)
    bands = sorted(sorted(bands, key=lambda r: -alpha[r[0]:r[1]].sum())[:len(rows)])
    assert len(bands) == len(rows), (path, bands)
    out = {}
    for (y0, y1), names in zip(bands, rows):
        forced = {}
        for pose, poly in claims:
            if pose in names:
                cm = Image.new("1", (im.shape[1], im.shape[0]), 0)
                ImageDraw.Draw(cm).polygon(poly, fill=1)
                forced[names.index(pose) + 1] = np.array(cm)
        pieces = by_piece(alpha, y0, y1, len(names), forced)
        if pieces:
            boxes = []
            for pm in pieces:
                ys, xs = np.nonzero(pm)
                boxes.append((pm, xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        else:
            boxes = []
            for x0, x1 in segment(alpha[y0:y1], len(names)):
                pm = np.zeros_like(alpha)
                pm[y0:y1, x0:x1] = alpha[y0:y1, x0:x1]
                ys, xs = np.nonzero(pm)
                boxes.append((pm, xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        for n, (pm, x0, y0_, x1, y1_) in zip(names, boxes):
            if n == "-":
                continue
            crop = im[y0_:y1_, x0:x1].copy()
            crop[..., 3] = np.where(pm[y0_:y1_, x0:x1] > 0, crop[..., 3], 0)
            out[n] = crop
    return out


def body_middle(a):
    """The body's middle column in a crop: mass of the middle rows, squared, so a thin blade counts for little."""
    m = a[..., 3] > 100
    h = m.shape[0]
    band = m[int(h * 0.25):int(h * 0.7)]
    cm = band.sum(0).astype(float) ** 2
    return (cm * np.arange(len(cm))).sum() / max(1, cm.sum())


def scale(crop, k):
    """Premultiplied Lanczos resize, alpha made hard."""
    h, w = crop.shape[:2]
    w2, h2 = max(1, round(w * k)), max(1, round(h * k))
    p = crop.astype(np.float32)
    p[..., :3] *= p[..., 3:4] / 255
    pr = np.array(Image.fromarray(p.astype(np.uint8)).resize((w2, h2), Image.LANCZOS)).astype(np.float32)
    pa = pr[..., 3:4]
    pr[..., :3] = np.where(pa > 0, pr[..., :3] * 255 / np.maximum(pa, 1), 0)
    pr[..., 3] = np.where(pa[..., 0] >= 110, 255, 0)
    return np.clip(pr, 0, 255).astype(np.uint8)


def place(sheet_poses, k):
    """{name: RGBA cell} (128xCELL_H, or 128x128 for the climb) for the poses of one sheet, scaled by k."""
    cells = {}
    for n, crop in sheet_poses.items():
        s = scale(crop, k * (0.95 if n.startswith("ledge") else 1))     # (hangs are long: arms up, toes down)
        h, w = s.shape[:2]
        if n in CLIMB:
            # the ledge's top is row 60 and its corner column 36 (game: update_sprites)
            ch = 128
            m = s[..., 3] > 0
            ys, xs = np.nonzero(m)
            if n.startswith("ledge"):              # hanging: both fists on the corner, the body below them
                up = ys < h * 0.12
                px, py = 42 - xs[up].max(), 57            # (fists over the corner, on its grip marks)
            elif n == "climb2":                    # crouched on top, past the corner
                px, py = round(46 - body_middle(s)), 61 - h
            else:                                  # pulling up: the hands (front-most point, upper half) on the corner
                up = ys < h * 0.6
                xr = xs[up].max()
                yr = ys[up][xs[up] >= xr - 2].mean()
                px, py = round(40 - xr), round(60 - yr)
        else:
            ch = CELL_H
            px = round(32 - body_middle(s)) if not n.startswith("tumble") else round(32 - w / 2)
            py = CELL_H - h
        cell = np.zeros((ch, 128, 4), np.uint8)
        x0, y0 = max(0, px), max(0, py)
        x1, y1 = min(128, px + w), min(ch, py + h)
        if x1 > x0 and y1 > y0:
            cell[y0:y1, x0:x1] = s[y0 - py:y1 - py, x0 - px:x1 - px]
        if px < 0 or py < 0 or px + w > 128 or py + h > ch:
            print(f"  {n}: clipped ({px},{py} {w}x{h})")
        cells[n] = cell
        if n == "tumble0":                         # the tumble turning: the same ball a quarter turn on each time
            for i in range(1, 4):
                r = np.rot90(s, -i)
                rh, rw = r.shape[:2]
                c = np.zeros((CELL_H, 128, 4), np.uint8)
                rx, ry = round(32 - rw / 2), CELL_H - rh
                c[max(0, ry):ry + rh, max(0, rx):rx + rw] = r[max(0, -ry):, max(0, -rx):]
                cells[f"tumble{i}"] = c
    return cells


def fallen(crop, flat=0.85, smooth=25):
    """Dead, face down: the roll's first pose (a low dive) laid on the ground. Each column drops till what is under her
    there touches it (the outline below, smoothed, so nothing tears), and the whole is a little flatter."""
    m = crop[..., 3] > 100
    h, w = m.shape
    cols = np.nonzero(m.any(0))[0]
    low = np.interp(np.arange(w), cols, [np.nonzero(m[:, x])[0].max() for x in cols])
    r = smooth // 2
    low = np.array([low[max(0, x - r):x + r + 1].max() for x in range(w)])
    low = np.convolve(np.pad(low, r, mode="edge"), np.ones(smooth) / smooth, "valid")
    out = np.zeros((2 * h, w, 4), np.uint8)
    for x in range(w):
        d = max(0, int(round(h - low[x])))
        out[d:d + h, x] = crop[:, x]
    ys = np.nonzero((out[..., 3] > 100).any(1))[0]
    im = Image.fromarray(out[ys.min():ys.max() + 1])
    return np.array(im.resize((w, round(im.height * flat)), Image.LANCZOS))


def sheet_scale(sheet_poses, boxes, names):
    """One scale for a whole sheet: the median of the height in boxes.json / the drawn height over its poses."""
    r = [(boxes[n][3] - boxes[n][1]) / sheet_poses[n].shape[0] for n in names if n in sheet_poses]
    return float(np.median(r))


def palette(cells):
    """15 colours for a set, the fire ramp on FIRE_RAMP, the rest sorted dark to light; returns (pal, index arrays)."""
    px = np.concatenate([c[c[..., 3] > 0][:, :3] for c in cells])
    img = Image.fromarray(px.reshape(1, -1, 3))
    q = img.quantize(15, method=Image.Quantize.MEDIANCUT, kmeans=3, dither=Image.Dither.NONE)
    cols = np.array(q.getpalette()[:45]).reshape(15, 3)
    lum = cols @ [0.3, 0.59, 0.11]
    r, g, b = cols.T.astype(float)
    mx, mn = cols.max(1), cols.min(1)
    sat = (mx - mn) / np.maximum(mx, 1)
    fire = (r >= g) & (g >= b * 0.9) & (sat > 0.45) & (lum > 60)      # orange to yellow, saturated
    order_fire = [i for i in np.argsort(-(fire * (lum + 1000 * fire)))][:7]
    order_fire = sorted(order_fire, key=lambda i: lum[i])
    rest = sorted([i for i in range(15) if i not in order_fire], key=lambda i: lum[i])
    slots = [i for i in range(1, 16) if i not in FIRE_RAMP]
    pal = np.zeros((16, 3), int)
    for slot, i in zip(FIRE_RAMP, order_fire):
        pal[slot] = cols[i]
    for slot, i in zip(slots, rest):
        pal[slot] = cols[i]
    pal = (pal // 17) * 17                      # 12-bit colour (the game's kaela_palettes)
    return pal


def index(cell, pal):
    rgb = cell[..., :3].astype(int)
    d = ((rgb[:, :, None, :] - pal[None, None, 1:, :]) ** 2).sum(-1)
    idx = d.argmin(-1) + 1
    return np.where(cell[..., 3] > 0, idx, 0).astype(np.uint8)


def to_png(idx, pal, path):
    im = Image.fromarray(idx, "P")
    flat = [int(v) for v in pal.ravel()] + [0] * (768 - 48)
    im.putpalette(flat)
    im.info["transparency"] = 0
    im.save(path, transparency=0)


def build():
    with open(BOXES) as f:
        boxes = json.load(f)
    out = {}
    for set_name, suffix in SETS.items():
        cells = {}
        for sheet, rows in SHEETS.items():
            path = os.path.join(SRC, sheet + suffix + ".png")
            if not os.path.exists(path):
                path = os.path.join(SRC, sheet + ".png")
            print(f"{set_name}: {os.path.basename(path)}")
            ps = poses(path, rows, CLAIMS.get(sheet, ()), WALLS.get(sheet, ()))
            if sheet == "climb":
                k = sheet_scale({n[4:]: ps.pop(n) for n in ("old_ledge0", "old_ledge1")}, boxes, ["ledge0", "ledge1"])
            else:
                k = sheet_scale(ps, boxes, [n for r in rows for n in r if n in boxes and not n.startswith(("climb", "ledge"))])
            if sheet == "agile":
                ps["roll1"] = fallen(ps["roll0"])     # (KF_FALLEN has the cell of a roll pose no longer shown)
            cells.update(place(ps, k * (0.95 if sheet == "climb" else 1)))
        out[set_name] = cells
    return out


def main():
    sets = build()
    for set_name, cells in sets.items():
        for n in UNUSED:                   # left empty: an empty cell takes no room on the disk
            cells[n] = np.zeros_like(cells[n])
        # (the colours are chosen from her standing height, so what is above it takes the nearest of them)
        pal = palette([cells[n][-STAND_H:] for n in BODY if n != "roll1"] + [cells[n] for n in CLIMB])     # (roll1 is made of roll0's colours)
        strip = np.concatenate([index(cells[n], pal) for n in BODY], 1)
        to_png(strip, pal, os.path.join(OUT, set_name + ".png"))
        climb = np.concatenate([index(cells[n], pal) for n in CLIMB], 1)          # each sword set its own climb
        to_png(climb, pal, os.path.join(OUT, set_name + "_climb.png"))
    if "--preview" in sys.argv:
        dst = sys.argv[sys.argv.index("--preview") + 1]
        rows = []
        for set_name in SETS:
            im = Image.open(os.path.join(OUT, set_name + ".png")).convert("RGBA")
            rows.append(im)
        w = rows[0].width // 2
        prev = Image.new("RGBA", (w, CELL_H * 2 * len(rows)), (40, 44, 60, 255))
        for i, im in enumerate(rows):
            prev.alpha_composite(im.crop((0, 0, w, CELL_H)), (0, i * 2 * CELL_H))
            prev.alpha_composite(im.crop((w, 0, 2 * w, CELL_H)), (0, i * 2 * CELL_H + CELL_H))
        prev.resize((prev.width * 2, prev.height * 2), Image.NEAREST).save(dst)


if __name__ == "__main__":
    main()
