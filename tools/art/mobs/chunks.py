#!/usr/bin/env python3
"""The rock golem's boulder armour (art/mobs/golem_chunks.png): four 48x48 boulders cut from his own painting (the boulder
he lifts in wind_a, with the crystal crest of walk0 set on the crown's), so they need no art of their own. They sit on his
head, shoulders and hip while he is armoured and break off one by one (game.c golem_parts).
  python3 tools/art/mobs/chunks.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MOBS = os.path.join(ROOT, "art", "mobs")
C = 48


def cell(im, f):
    return im.crop((f * 128, 0, f * 128 + 128, 128))


def trim(im):
    a = np.array(im)[..., 3]
    ys, xs = np.nonzero(a >= 128)
    return im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def boulder(im):
    """the boulder over his head in wind_a: the opaque blob above his arms"""
    c = cell(im, 6)
    a = np.array(c)
    yy, xx = np.mgrid[:128, :128]
    a[((xx - 69) / 16.5) ** 2 + ((yy - 30) / 15.5) ** 2 > 1, 3] = 0   # an oval round it: not his hands
    return trim(Image.fromarray(a))


def crest(im):
    """walk0's crystal crest: the teal pixels on his head and back"""
    a = np.array(cell(im, 0)).astype(int)
    teal = (a[..., 1] > a[..., 0] + 30) & (a[..., 2] > a[..., 0] + 20) & (a[..., 3] >= 128)
    teal[66:, :] = False
    out = np.zeros_like(a)
    out[teal] = a[teal]
    return trim(Image.fromarray(out.astype(np.uint8)))


def place(parts):
    out = Image.new("RGBA", (C, C))
    for p, (x, y) in parts:
        out.alpha_composite(p, (x, y))
    return out


def main():
    im = Image.open(os.path.join(MOBS, "golem.png")).convert("RGBA")
    b, cr = boulder(im), crest(im)
    bw, bh = b.size
    big = b.resize((min(C, bw * 5 // 4), min(C - 10, bh * 5 // 4)), Image.LANCZOS)
    small = b.resize((bw * 3 // 4, bh * 3 // 4), Image.LANCZOS).transpose(Image.FLIP_LEFT_RIGHT)
    crown = place([(big, ((C - big.size[0]) // 2, C - big.size[1])),
                   (cr.resize((min(C, cr.size[0]), min(20, cr.size[1]))), (C // 2 - min(C, cr.size[0]) // 2, 0))])
    frames = [crown,
              place([(b, ((C - bw) // 2, (C - bh) // 2))]),
              place([(b.transpose(Image.FLIP_LEFT_RIGHT).rotate(20, Image.BICUBIC, expand=False), ((C - bw) // 2, (C - bh) // 2))]),
              place([(small, ((C - small.size[0]) // 2, (C - small.size[1]) // 2))])]
    # alpha cut hard, as quantise does
    sheet = Image.new("RGBA", (C * len(frames), C))
    for i, f in enumerate(frames):
        a = np.array(f)
        a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
        sheet.paste(Image.fromarray(a), (i * C, 0))
    sheet.save(os.path.join(MOBS, "golem_chunks.png"))
    json.dump({"kind": "chunks", "cell": [C, C], "frames": ["crown", "shoulder_back", "shoulder_front", "hip"]},
              open(os.path.join(MOBS, "golem_chunks.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
