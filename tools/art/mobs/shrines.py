#!/usr/bin/env python3
"""The shrines the other powers lie on, like the Fireblade's altar: the fire monks' stone lectern with the flame dash
scroll (mountain) and the mossy forest pedestal with the swordmaster's tome (forest), cut from the generated painting
art/mobs/src/shrines.png (ElevenLabs: both props on magenta, the lectern left, the pedestal right).

Each becomes art/mobs/<name>.png, two 48 px wide frames, feet-anchored: the shrine with its scroll or tome, and the
shrine once Kaela has taken it (the scroll's slanted top bare stone, the pedestal's top empty). The front ends draw
it under the pickup (shrine_sheet), and game.c makes its runes give off embers or sparks SHRINE_TOP px
above the pickup.
  python3 tools/art/mobs/shrines.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MOBS = os.path.join(ROOT, "art", "mobs")
W = 48
SHRINES = [
    # name, painting's box (x0, y0, x1, y1), height in the game, what to take away for the "taken" frame
    ("scroll_shrine", (16, 254, 474, 904), 64, "scroll"),
    ("tome_shrine", (550, 405, 1009, 904), 50, "tome"),
]


def keyed(path):
    a = np.array(Image.open(path).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mag = (r > 170) & (b > 170) & (g < 110) & (abs(r - b) < 90)
    return np.dstack([a, np.where(mag, 0, 255)]).astype(np.uint8)


def taken(a, kind):
    """The painting with its scroll or tome taken away (in painting px, the box's own coordinates)."""
    a = a.copy()
    if kind == "scroll":
        # the parchment and its rollers lie on the lectern's slanted top (rows ~165-325): stone from the slab under it
        top, bot, x0, x1 = 160, 330, 80, 390
        slab = a[330:368, x0:x1]
        for y in range(top, bot):
            a[y, x0:x1] = np.where(a[y, x0:x1, 3:] > 0, slab[(y - top) % slab.shape[0]], a[y, x0:x1])
    else:
        # the open book (rows 0-148) goes; its ribbon down the pedestal's front becomes the stone beside it
        a[:150, :, 3] = 0
        a[150:215, 262:302] = a[150:215, 222:262]
    return a


def frame(a, h):
    im = Image.fromarray(a, "RGBA")
    al = np.array(im)[..., 3].astype(np.float32)
    rgb = np.array(im)[..., :3].astype(np.float32) * (al[..., None] / 255)
    small = [np.array(Image.fromarray(rgb[..., c]).resize((W, h), Image.LANCZOS)) for c in range(3)]
    sa = np.array(Image.fromarray(al).resize((W, h), Image.LANCZOS))
    out = np.dstack([np.clip(np.dstack(small) * 255 / np.maximum(sa[..., None], 1), 0, 255), sa])
    out[..., 3] = np.where(out[..., 3] >= 128, 255, 0)
    return out.astype(np.uint8)


def main():
    src = keyed(os.path.join(MOBS, "src", "shrines.png"))
    for name, (x0, y0, x1, y1), h, kind in SHRINES:
        a = src[y0:y1, x0:x1]
        sheet = np.zeros((h, 2 * W, 4), np.uint8)
        sheet[:, :W] = frame(a, h)
        sheet[:, W:] = frame(taken(a, kind), h)
        Image.fromarray(sheet).save(os.path.join(MOBS, name + ".png"))
        json.dump({"kind": "prop", "cell": [W, h], "frames": [kind, "taken"]},
                  open(os.path.join(MOBS, name + ".json"), "w"), indent=1)
        print(name, W, "x", h)


if __name__ == "__main__":
    main()
