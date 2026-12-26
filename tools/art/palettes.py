#!/usr/bin/env python3
"""Per-region playfield 1 palettes (tiles and bobs share its 16 colours).

The colours are "roles" (0 see-through, 1 outline, 2-4 ground, 5-7 foliage, 8-10 stone, 11 dark cloth,
12 red, 13 steel, 14 skin, 15 white): role-indexed art (tiles, bosses, projectiles) keeps its role, so a
role's colour may only drift. The region's enemies (art/mobs/<name>.png, full colour) are free: each of
their pixels joins the nearest colour. A weighted k-means in OKLab, started from the old palette, moves the
colours towards the enemies where the role-indexed art does not hold them; 0, 1, 12, 13 and 15 stay put.

The palettes in levels/campaign.json (themes[*].palette) are the master: they were made this way from the original ones
(tools/art/base_palettes.json), and have changed since. So this only prints what it would choose now.

  python3 tools/art/palettes.py             each region's palette, worked out again from its art
  python3 tools/art/palettes.py --write     puts them in campaign.json, in the place of the ones there
tools/art/mobs/quantise.py maps the enemies onto the palettes, whenever the assets are built.
"""
import argparse, json, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.campaign import load_campaign, save_campaign

BASE = os.path.join(ROOT, "tools", "art", "base_palettes.json")
MOBS = os.path.join(ROOT, "art", "mobs")
FIXED = (0, 1, 12, 13, 15)
CHROMA_BOOST = 3.0
MOB_WEIGHT = 2.0        # the enemies' pixels, all together, against the role art's


def region_mobs():
    from tools.assets.sheets import BOSS_ART, MOB_THEMES
    out = {t: sorted(set(v)) for t, v in MOB_THEMES.items()}
    for art, theme, _ in BOSS_ART.values():
        out[theme].append(art)     # a painted boss shares its arena region's colours
    return out


def rgb(s):
    s = s.lstrip("#")
    if len(s) == 3:
        return [int(c, 16) * 17 for c in s]
    return [int(s[i:i + 2], 16) for i in (0, 2, 4)]


def to_lab(c):
    c = np.asarray(c, float) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(c @ m1.T) @ m2.T


def from_lab(l):
    m2i = np.linalg.inv(np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                                  [1.9779984951, -2.4285922050, 0.4505937099],
                                  [0.0259040371, 0.7827717662, -0.8086757660]]))
    m1i = np.linalg.inv(np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                                  [0.2119034982, 0.6806995451, 0.1073969566],
                                  [0.0883024619, 0.2817188376, 0.6299787005]]))
    c = ((np.asarray(l) @ m2i.T) ** 3) @ m1i.T
    c = np.clip(c, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.round(c * 255).astype(int)


def role_counts(theme):
    """Pixels of each role in the region's role-indexed art (its tile sheet)."""
    p = os.path.join(ROOT, "art", "tiles", theme + ".png")
    n = np.zeros(16)
    if os.path.exists(p):
        a = np.array(Image.open(p))
        n += np.bincount(a.ravel(), minlength=256)[:16]
    return n


def mob_pixels(names):
    out = []
    for nm in names:
        a = np.array(Image.open(os.path.join(MOBS, nm + ".png")).convert("RGBA"))
        px = a[a[..., 3] >= 128][:, :3]
        out.append(px)
    return np.concatenate(out) if out else np.zeros((0, 3))


def solve(pal, counts, mobs, iters=40):
    """k-means over the role art's colours (weighted by use) and the enemies' pixels, every colour but the fixed ones
    free; then each colour goes to the role whose old colour is nearest (an assignment, so bosses keep their look)."""
    base = to_lab(np.array([rgb(c) for c in pal]))
    free = [k for k in range(16) if k not in FIXED]
    mlab = to_lab(mobs)
    pts = np.concatenate([base[1:], mlab])
    tot_role = max(counts[1:].sum(), 1)
    # vivid pixels (an orc's green skin) count for more than their number: few, but they carry the look
    mw = 1 + CHROMA_BOOST * np.hypot(mlab[:, 1], mlab[:, 2]) / 0.1
    w = np.concatenate([counts[1:], mw * MOB_WEIGHT * tot_role / max(mw.sum(), 1)])
    cen = base.copy()
    for _ in range(iters):
        d = ((pts[:, None, :] - cen[None, 1:, :]) ** 2).sum(-1)
        near = d.argmin(1) + 1
        new = cen.copy()
        for k in free:
            sel = near == k
            if w[sel].sum() > 0:
                new[k] = (pts[sel] * w[sel, None]).sum(0) / w[sel].sum()
            else:                       # unused: take over the worst-served heavy point
                err = d.min(1) * w
                new[k] = pts[err.argmax()]
        cen = new
    cost = ((cen[free][:, None, :] - base[free][None, :, :]) ** 2).sum(-1)
    out = base.copy()
    for _ in free:                      # greedy: the closest pair first
        i, j = np.unravel_index(cost.argmin(), cost.shape)
        out[free[j]] = cen[free[i]]
        cost[i, :] = np.inf
        cost[:, j] = np.inf
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="replace the palettes in levels/campaign.json")
    a = ap.parse_args()
    camp = load_campaign()
    with open(BASE) as f:
        base = json.load(f)
    for theme, names in region_mobs().items():
        lab = solve(base[theme], role_counts(theme), mob_pixels(names))
        cols = from_lab(lab)
        pal = [base[theme][k] if k in FIXED else "#%02x%02x%02x" % tuple(cols[k]) for k in range(16)]
        camp["themes"][theme]["palette"] = pal
        print(theme, " ".join(pal))
    if a.write:
        save_campaign(camp)


if __name__ == "__main__":
    main()
