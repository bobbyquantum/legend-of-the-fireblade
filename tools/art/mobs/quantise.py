#!/usr/bin/env python3
"""The enemies (art/mobs/<name>.png, full colour) in a region's 16 playfield colours.

  quantise(name, palette) -> a P image strip (index 0 see-through), used by tools/assets/sheets.py
  python3 tools/art/mobs/quantise.py OUT.png   a preview of every region's enemies at twice the size
"""
import json, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from tools.art.palettes import rgb, to_lab
from tools.assets.campaign import load_campaign

MOBS = os.path.join(ROOT, "art", "mobs")

ALPHA = 128


def info(name):
    return json.load(open(os.path.join(MOBS, name + ".json")))


def quantise(name, palette):
    a = np.array(Image.open(os.path.join(MOBS, name + ".png")).convert("RGBA"))
    cols = np.array([rgb(c) for c in palette])
    lab = to_lab(cols[1:])
    px = to_lab(a[..., :3].reshape(-1, 3))
    d = ((px[:, None, :] - lab[None, :, :]) ** 2).sum(-1)
    idx = (d.argmin(1) + 1).reshape(a.shape[:2])
    idx[a[..., 3] < ALPHA] = 0
    im = Image.fromarray(idx.astype(np.uint8), "P")
    flat = [v for c in cols for v in c]
    im.putpalette(flat + [0] * (768 - len(flat)))
    return im


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    from tools.assets.sheets import MOB_THEMES
    camp = load_campaign()
    rows = []
    for theme, names in MOB_THEMES.items():
        pal = camp["themes"][theme]["palette"]
        for nm in sorted(set(names)):
            q = quantise(nm, pal).convert("RGBA")
            src = Image.open(os.path.join(MOBS, nm + ".png")).convert("RGBA")
            row = Image.new("RGBA", (q.size[0], q.size[1] * 2), (40, 40, 48, 255))
            row.alpha_composite(src, (0, 0))
            m = np.array(q)
            m[..., 3] = np.where(np.array(quantise(nm, pal)) == 0, 0, 255)
            row.alpha_composite(Image.fromarray(m), (0, q.size[1]))
            rows.append(row)
    w = max(r.size[0] for r in rows)
    out = Image.new("RGBA", (w, sum(r.size[1] for r in rows)), (40, 40, 48, 255))
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.size[1]
    out = out.resize((out.size[0] * 2, out.size[1] * 2), Image.NEAREST)
    out.save(sys.argv[1])


if __name__ == "__main__":
    main()
