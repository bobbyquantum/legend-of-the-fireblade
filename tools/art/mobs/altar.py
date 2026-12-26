#!/usr/bin/env python3
"""The Fireblade's altar in cave_b (art/mobs/fireblade_altar.png): two 64x88 frames cut from the generated painting
art/mobs/src/fireblade_altar.png (ElevenLabs): the altar with the sword plunged in it, and the altar once
Kaela has drawn it (everything above the stone taken away). The front ends draw it under the blade pickup.
  python3 tools/art/mobs/altar.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MOBS = os.path.join(ROOT, "art", "mobs")
W, H = 64, 88


def main():
    src = Image.open(os.path.join(MOBS, "src", "fireblade_altar.png")).convert("RGBA")
    a = np.array(src)
    ys, xs = np.nonzero(a[..., 3] >= 128)
    src = src.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    h = round(src.size[1] * W / src.size[0])
    im = np.array(src.resize((W, h), Image.LANCZOS))
    im[..., 3] = np.where(im[..., 3] >= 128, 255, 0)
    # the stone's top: the first row at least half as wide as the altar
    widths = (im[..., 3] > 0).sum(1)
    top = next(y for y in range(h) if widths[y] >= W // 2)
    empty = im.copy()
    empty[:top + 2, :, 3] = 0
    sheet = np.zeros((H, 2 * W, 4), np.uint8)
    sheet[H - h:, :W] = im
    sheet[H - h:, W:] = empty
    Image.fromarray(sheet).save(os.path.join(MOBS, "fireblade_altar.png"))
    json.dump({"kind": "prop", "cell": [W, H], "frames": ["blade", "drawn"], "stone_top": H - h + top},
              open(os.path.join(MOBS, "fireblade_altar.json"), "w"), indent=1)
    print("stone top", H - h + top, "height", h)


if __name__ == "__main__":
    main()
