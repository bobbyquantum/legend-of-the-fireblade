"""Helpers for drawing an area's map (levels/src/<area>.txt, see tools/levels/rooms.py for the characters) in code:
a grid of characters with rectangles, ground runs, houses and so on, written out with its header."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class Area:
    def __init__(self, bands, width):
        self.h = bands * 15 + 1
        self.w = width
        self.g = [["."] * width for _ in range(self.h)]

    def put(self, x, y, c):
        if 0 <= y < self.h and 0 <= x < self.w:
            self.g[y][x] = c

    def get(self, x, y):
        return self.g[y][x] if 0 <= y < self.h and 0 <= x < self.w else "."

    def rect(self, x0, x1, y0, y1, c):
        """columns x0..x1, rows y0..y1, inclusive"""
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.put(x, y, c)

    def ground(self, x0, x1, top, bottom, c="#"):
        """solid from row `top` down to `bottom` over columns x0..x1"""
        self.rect(x0, x1, top, bottom, c)

    def clear(self, x0, x1, y0, y1):
        self.rect(x0, x1, y0, y1, ".")

    def profile(self, x0, heights, bottom, c="#"):
        """ground whose top row is heights[i] at column x0 + i"""
        for i, t in enumerate(heights):
            self.rect(x0 + i, x0 + i, t, bottom, c)

    def plank(self, x0, x1, y, c="="):
        self.rect(x0, x1, y, y, c)

    def house(self, x0, x1, floor, h, flames=(), roof_over=1):
        """a house standing on row `floor` (the ground's top): walls h rows high, a roof row above (one-way, a
        little wider), flames on the roof at the given columns"""
        self.rect(x0, x1, floor - h, floor - 1, "W")
        self.rect(x0 - roof_over, x1 + roof_over, floor - h - 1, floor - h - 1, "R")
        for x in flames:
            self.put(x, floor - h - 2, "f")

    def text(self, header):
        lines = [f"{k}: {v}" for k, v in header.items()] + ["---"] + ["".join(r) for r in self.g]
        return "\n".join(lines) + "\n"

    def save(self, name, header):
        with open(os.path.join(ROOT, "levels", "src", name + ".txt"), "w") as f:
            f.write(self.text(header))


def load(name, base=False):
    """an area's map as it stands (base: the hand-made first version, in areas/base/): (header dict, Area)"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "base", name + ".txt") if base else \
        os.path.join(ROOT, "levels", "src", name + ".txt")
    with open(path) as f:
        lines = f.read().split("\n")
    i = lines.index("---")
    head = {}
    for l in lines[:i]:
        k, v = l.split(":", 1)
        head[k.strip()] = v.strip()
    rows = [l for l in lines[i + 1:] if l != ""]
    a = Area((len(rows) - 1) // 15, max(len(r) for r in rows))
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            a.g[y][x] = c
    return head, a


def tree(a, x, ground, trunk, canopy, seed=0):
    """a tree on row `ground` (the ground's top): a trunk `trunk` rows tall at column x, and a leafy crown about
    `canopy` columns across with a ragged edge (leaves are scenery: she passes through them)"""
    import random
    rng = random.Random(seed * 1000 + x)
    top = ground - trunk
    a.rect(x, x, top, ground - 1, "T")
    half = canopy // 2
    rows = max(2, canopy // 3)
    for r in range(rows):
        y = top - r
        w = half - max(0, r - rows + 2) - (1 if r == 0 and rng.random() < 0.5 else 0)
        lo = x - w + (1 if rng.random() < 0.3 else 0)
        hi = x + w - (1 if rng.random() < 0.3 else 0)
        for xx in range(lo, hi + 1):
            if a.get(xx, y) in ".T":
                a.put(xx, y, "L")
    a.put(x, top, "T")


SPECIAL = set("PwvHFDEXZKQ=RWf") | set("0123456789!$%&*+?^~@<>:")


def near_special(a, x0, x1, y0, y1, pad=3):
    return any(a.get(x, y) in SPECIAL for x in range(x0 - pad, x1 + pad + 1) for y in range(y0, y1 + 1))


def hang(a, x0, x1, seed, rows=(18, 27), most=3, every=3):
    """stalactites (or icicles, roots...) hanging from a ceiling over columns x0..x1: where a column's ceiling
    (the first solid row going down from rows[0] - 1) has free rows under it down to the floor, some columns get
    1-`most` rows of rock, in little clusters, leaving at least 5 free rows above the floor below"""
    import random
    rng = random.Random(seed)
    x = x0
    while x <= x1:
        if rng.randrange(every):
            x += 1
            continue
        w = rng.choice((1, 2, 2, 3))
        for xx in range(x, min(x + w, x1 + 1)):
            top = rows[0]
            if a.get(xx, top - 1) != "#":
                continue
            floor = top
            while floor <= rows[1] + 1 and a.get(xx, floor) == ".":
                floor += 1
            n = rng.randint(1, most) - (1 if xx in (x, x + w - 1) and w > 2 else 0)
            n = min(n, floor - top - 6)
            if n <= 0 or near_special(a, xx, xx, top, floor - 1, 1):
                continue
            for k in range(n):
                a.put(xx, top + k, "#")
        x += w + rng.randint(2, 5)


def bumps(a, x0, x1, floor, seed, every=9):
    """low humps (1 row, now and then 2) on a floor whose top is row `floor`, over columns x0..x1, kept clear of
    anything that matters and of the floor's edges"""
    import random
    rng = random.Random(seed)
    x = x0 + rng.randint(2, every)
    while x <= x1 - 4:
        w = rng.randint(3, 6)
        if all(a.get(xx, floor) == "#" and all(a.get(xx, y) == "." for y in range(floor - 6, floor))
               for xx in range(x - 1, x + w + 1)) and not near_special(a, x, x + w - 1, floor - 7, floor, 2):
            for xx in range(x, x + w):
                a.put(xx, floor - 1, "#")
            if w >= 5 and rng.random() < 0.3:
                for xx in range(x + 1, x + w - 1):
                    a.put(xx, floor - 2, "#")
            x += w + rng.randint(every - 2, every + 4)
        else:
            x += 1


def segments(a, rows, want):
    """runs of columns [(x0, x1, row)] where `want(x, row)` holds for one row in `rows` (the first that does)"""
    out, cur = [], None
    for x in range(a.w):
        r = next((y for y in rows if want(x, y)), None)
        if cur and (r != cur[2]):
            out.append(tuple(cur))
            cur = None
        if r is not None and cur is None:
            cur = [x, x, r]
        elif r is not None:
            cur[1] = x
    if cur:
        out.append(tuple(cur))
    return out


def dress(a, seed, stalactites=True, humps=True, props="r", prop_rate=0.05):
    """a generic pass over every band: humps on long floors, stalactites under low ceilings, props on the
    ground (none near anything that matters)"""
    import random
    rng = random.Random(seed)
    for b in range((a.h - 1) // 15):
        top = b * 15
        if humps:
            def floor(x, y):
                return a.get(x, y) == "#" and all(a.get(x, yy) == "." for yy in range(y - 6, y))
            for x0, x1, y in segments(a, range(top + 6, top + 15), floor):
                if x1 - x0 >= 10:
                    bumps(a, x0 + 2, x1 - 2, y, rng.randrange(1 << 30))
        if stalactites:
            def ceil(x, y):
                return a.get(x, y - 1) == "#" and a.get(x, y) == "." and a.get(x, y + 1) == "."
            for x0, x1, y in segments(a, range(top + 2, top + 6), ceil):
                if x1 - x0 >= 4:
                    hang(a, x0, x1, rng.randrange(1 << 30), rows=(y, top + 14))
    for y in range(1, a.h - 1):
        for x in range(1, a.w - 1):
            if a.get(x, y) == "." and a.get(x, y + 1) == "#" and a.get(x - 1, y + 1) == "#" and \
                    a.get(x + 1, y + 1) == "#" and a.get(x - 1, y) == "." and a.get(x + 1, y) == "." and \
                    not near_special(a, x, x, y - 4, y, 2) and rng.random() < prop_rate:
                a.put(x, y, rng.choice(props))


def brazier(a, x, top):
    """a stone post two rows high standing on row `top`, a flame on it"""
    a.rect(x, x, top - 2, top - 1, "B")
    a.put(x, top - 3, "f")


def vaults(a, x0, x1, ceil, span=8, gap=2):
    """arches under a solid ceiling row `ceil` over columns x0..x1: each one solid along row ceil+1, down to
    ceil+2 by its columns, the columns (scenery) down to the floor. Only where rows ceil+1..ceil+6 are empty
    (so whatever she stands on keeps 4 free rows) and nothing that matters is near."""
    solid = "#BM"
    x = x0
    while x + span <= x1:
        xa, xb = x, x + span
        ok = all(a.get(xx, ceil) in solid for xx in range(xa, xb + 1)) and \
            all(a.get(xx, y) == "." for xx in range(xa, xb + 1) for y in range(ceil + 1, ceil + 7)) and \
            not near_special(a, xa, xb, ceil + 1, ceil + 7, 1)
        if not ok:
            x += 1
            continue
        a.rect(xa, xb, ceil + 1, ceil + 1, "B")
        a.rect(xa, xa + 1, ceil + 2, ceil + 2, "B")
        a.rect(xb - 1, xb, ceil + 2, ceil + 2, "B")
        for xx in (xa, xb):
            y = ceil + 3
            while a.get(xx, y) == "." and y < a.h - 1:
                y += 1
            if a.get(xx, y) in solid and y - ceil < 16:
                for yy in range(ceil + 3, y):
                    a.put(xx, yy, "W")
        x = xb + gap
