"""What the Neo Geo art build works with: the hardware's colours, tiles and their banks, and a quantiser that gives every
16x16 tile the best of a set of 15-colour palettes (the Neo Geo picks a palette per tile, not per sprite)."""
import numpy as np

WEIGHT = np.sqrt(np.array([0.30, 0.59, 0.11], np.float32) * 3)


# ---- colours ----
# D R0 G0 B0 R4-1 G4-1 B4-1: five bits a channel, and a "dark" bit that takes half a step off all three of them.
def to_word(c):
    """Colours (n x 3, 0-255) as the nearest hardware words."""
    c = np.asarray(c, float).reshape(-1, 3) * 63 / 255
    best_e, best = np.full(len(c), 1e9), np.zeros(len(c), int)
    for dark in (0, 1):
        v5 = np.clip(np.round((c - (1 - dark)) / 2), 0, 31).astype(int)
        e = (((v5 * 2 + 1 - dark - c) * WEIGHT) ** 2).sum(1)
        r, g, b = v5.T
        w = dark << 15 | (r & 1) << 14 | (g & 1) << 13 | (b & 1) << 12 | (r >> 1) << 8 | (g >> 1) << 4 | b >> 1
        m = e < best_e - 1e-9
        best_e[m], best[m] = e[m], w[m]
    return best


def from_word(w):
    w = np.asarray(w, int)
    d = 1 - (w >> 15)
    r = (w >> 7 & 30) | (w >> 14 & 1)
    g = (w >> 3 & 30) | (w >> 13 & 1)
    b = (w << 1 & 30) | (w >> 12 & 1)
    return np.stack([r * 2 + d, g * 2 + d, b * 2 + d], -1) * (255 / 63)


def snap(c):
    return from_word(to_word(c)).astype(np.float32)


# ---- quantising ----
def _fit(x, w, k, start, rounds, rng):
    """Weighted k-means in weighted colour space; `start` (or k-means++ seeds)."""
    if len(x) <= k:
        return np.concatenate([x, np.repeat(x[-1:], k - len(x), 0)])
    if start is None:
        c = [x[int(np.argmax(w))]]
        d = ((x - c[0]) ** 2).sum(1)
        while len(c) < k:
            p = d * w
            s = p.sum()
            i = int(np.searchsorted(np.cumsum(p), rng.random() * s)) if s > 0 else 0
            c.append(x[min(i, len(x) - 1)])
            d = np.minimum(d, ((x - c[-1]) ** 2).sum(1))
        c = np.array(c)
    else:
        c = start.copy()
    xx = (x ** 2).sum(1)
    for _ in range(rounds):
        d = xx[:, None] - 2 * x @ c.T + (c ** 2).sum(1)[None]
        a = d.argmin(1)
        n = np.bincount(a, w, k)
        s = np.stack([np.bincount(a, w * x[:, i], k) for i in range(3)], 1)
        full = n > 0
        c[full] = (s[full] / n[full, None]).astype(np.float32)
        if not full.all():                          # an idle colour goes to the worst served pixel
            worst = np.argsort(-(d.min(1) * w))[:int((~full).sum())]
            c[~full] = x[worst][:int((~full).sum())]
    return c


def quantise(tiles, npal, seed=1, rounds=7, tries=1):
    """tiles: list of (pixels n x 3 float, mask n bool), each to use one palette. Returns (words [p][16], palette of each
    tile, index arrays: 0 where not in the mask). Blank tiles get palette 0."""
    rng = np.random.default_rng(seed)
    uniq = []
    for px, m in tiles:
        px = np.round(np.asarray(px, float)[m]).astype(int)
        if not len(px):
            uniq.append(None)
            continue
        key = px[:, 0] << 16 | px[:, 1] << 8 | px[:, 2]
        u, n = np.unique(key, return_counts=True)
        c = np.stack([u >> 16, u >> 8 & 255, u & 255], 1).astype(np.float32) * WEIGHT
        uniq.append((c, n.astype(np.float32)))
    live = [i for i, u in enumerate(uniq) if u is not None]
    if not live:
        return np.zeros((1, 16), int), np.zeros(len(tiles), int), [np.zeros(len(m), np.uint8) for _, m in tiles]
    # each tile in at most 28 colours, to choose palettes by
    R = 28
    rep_c = np.zeros((len(live), R, 3), np.float32)
    rep_w = np.zeros((len(live), R), np.float32)
    for j, i in enumerate(live):
        c, n = uniq[i]
        if len(c) > R:
            k = _fit(c, n, R, None, 4, rng)
            a = ((c[:, None] - k[None]) ** 2).sum(2).argmin(1)
            c, n = k, np.bincount(a, n, R).astype(np.float32)
        rep_c[j, :len(c)], rep_w[j, :len(c)] = c, n
    if len(live) <= npal:
        assign = np.arange(len(live))
        pals = [None] * len(live)
    else:
        best = None
        for t in range(tries):
            r = _cluster(rep_c, rep_w, npal, rounds, rng)
            if best is None or r[0] < best[0]:
                best = r
        assign, pals = best[1], best[2]
        used = np.unique(assign)
        assign = np.searchsorted(used, assign)
        pals = [pals[u] for u in used]
    words = np.full((len(pals), 16), 0x8000)
    pal_c = np.zeros((len(pals), 15, 3), np.float32)
    for p in range(len(pals)):
        mem = [live[j] for j in np.nonzero(assign == p)[0]]
        x = np.concatenate([uniq[i][0] for i in mem])
        w = np.concatenate([uniq[i][1] for i in mem])
        c = _fit(x, w, 15, pals[p], 12, rng)
        wd = to_word(np.clip(c / WEIGHT, 0, 255))
        wd = np.array(sorted(set(wd.tolist()), key=lambda v: from_word(v).sum()))
        wd = np.concatenate([wd, np.repeat(wd[-1:], 15 - len(wd))])
        words[p, 1:] = wd
        pal_c[p] = from_word(wd) * WEIGHT
    out = []
    ta = np.zeros(len(tiles), int)
    ta[live] = assign
    for i, (px, m) in enumerate(tiles):
        idx = np.zeros(len(m), np.uint8)
        if uniq[i] is not None:
            q = np.asarray(px, np.float32)[m] * WEIGHT
            c = pal_c[ta[i]]
            idx[m] = ((q ** 2).sum(1)[:, None] - 2 * q @ c.T + (c ** 2).sum(1)[None]).argmin(1) + 1
        out.append(idx)
    return words, ta, out


def _errors(rep_c, rep_w, pals):
    """each tile's error with each palette"""
    n, r = rep_w.shape
    x = rep_c.reshape(-1, 3)
    c = pals.reshape(-1, 3)
    out = np.empty((n, len(pals)), np.float32)
    xx = (x ** 2).sum(1)[:, None]
    for a in range(0, len(pals), 32):
        cc = c[a * 15:(a + 32) * 15]
        d = xx - 2 * x @ cc.T + (cc ** 2).sum(1)[None]
        d = d.reshape(len(x), -1, 15).min(2)
        out[:, a:a + 32] = (d.reshape(n, r, -1) * rep_w[..., None]).sum(1)
    return out


def _cluster(rep_c, rep_w, npal, rounds, rng):
    n = len(rep_c)
    # start from tiles unlike one another, each with its own colours
    tot = np.maximum(rep_w.sum(1, keepdims=True), 1)
    mean = (rep_c * rep_w[..., None]).sum(1) / tot
    sd = np.sqrt(((rep_c - mean[:, None]) ** 2 * rep_w[..., None]).sum(1) / tot)
    f = np.concatenate([mean, sd], 1)
    seeds = [int(np.argmax(rep_w.sum(1) * (1 + sd.sum(1))))]
    d = ((f - f[seeds[0]]) ** 2).sum(1)
    while len(seeds) < npal:
        s = d.sum()
        i = int(np.searchsorted(np.cumsum(d), rng.random() * s)) if s > 0 else int(rng.integers(n))
        seeds.append(min(i, n - 1))
        d = np.minimum(d, ((f - f[seeds[-1]]) ** 2).sum(1))
    assign = ((f[:, None] - f[seeds][None]) ** 2).sum(2).argmin(1)
    pals = np.zeros((npal, 15, 3), np.float32)
    fresh = np.ones(npal, bool)
    prev = None
    for _ in range(rounds):
        for p in range(npal):
            m = np.nonzero(assign == p)[0]
            if not len(m):                          # idle: the worst served tile's own
                if prev is None:
                    m = [seeds[p]]
                else:
                    m = [int(prev.argmax())]
                    prev[m[0]] = 0
                fresh[p] = True
            w = rep_w[m].ravel()
            x = rep_c[m].reshape(-1, 3)[w > 0]
            w = w[w > 0]
            pals[p] = _fit(x, w, 15, None if fresh[p] else pals[p], 5, rng)
            fresh[p] = False
        e = _errors(rep_c, rep_w, pals)
        a2 = e.argmin(1)
        prev = e[np.arange(n), a2]
        if (a2 == assign).all():
            break
        assign = a2
    return float(prev.sum()), assign, pals


# ---- tiles ----
def cut(rgb, mask, x0, y0, w, h):
    """w x h tiles from (x0, y0) of a picture, column by column: [(pixels, mask)]; outside it is empty."""
    H, W = mask.shape
    out = []
    for cx in range(w):
        for cy in range(h):
            p, m = np.zeros((16, 16, 3), np.float32), np.zeros((16, 16), bool)
            xa, ya = x0 + cx * 16, y0 + cy * 16
            sx0, sx1, sy0, sy1 = max(xa, 0), min(xa + 16, W), max(ya, 0), min(ya + 16, H)
            if sx0 < sx1 and sy0 < sy1:
                p[sy0 - ya:sy1 - ya, sx0 - xa:sx1 - xa] = rgb[sy0:sy1, sx0:sx1]
                m[sy0 - ya:sy1 - ya, sx0 - xa:sx1 - xa] = mask[sy0:sy1, sx0:sx1]
            out.append((p.reshape(-1, 3), m.ravel()))
    return out


def box(mask):
    ys, xs = np.nonzero(mask.any(1))[0], np.nonzero(mask.any(0))[0]
    return (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1) if len(ys) else None


def encode(t):
    """A 16x16 tile (0-15) as its 64 bytes of C1 and of C2."""
    t = np.asarray(t, np.uint8).reshape(16, 16)
    c = np.empty((2, 64), np.uint8)
    for k, half in enumerate((t[:, 8:], t[:, :8])):
        for p in range(4):
            c[p >> 1, k * 32 + (p & 1):k * 32 + 32:2] = np.packbits(half >> p & 1, axis=1, bitorder="little")[:, 0]
    return c[0].tobytes(), c[1].tobytes()


def decode(c1, c2, n):
    """Tile n of the C ROM pair, as the chip draws it."""
    t = np.zeros((16, 16), np.uint8)
    for p in range(4):
        d = np.frombuffer((c1, c2)[p >> 1], np.uint8, 64, n * 64)
        for k, x in ((0, 8), (1, 0)):
            t[:, x:x + 8] |= np.unpackbits(d[k * 32 + (p & 1):k * 32 + 32:2, None], axis=1, bitorder="little") << p
    return t


class Bank:
    """The C ROM: tiles once each, whichever way round."""
    def __init__(self):
        self.tiles = [np.zeros((16, 16), np.uint8)]
        self.at = {self.tiles[0].tobytes(): (0, 0)}

    def add(self, t):
        """(tile, flip bits)"""
        t = np.asarray(t, np.uint8).reshape(16, 16)
        k = t.tobytes()
        if k not in self.at:
            n = len(self.tiles)
            self.tiles.append(t)
            for f, v in ((3, t[::-1, ::-1]), (2, t[::-1]), (1, t[:, ::-1]), (0, t)):
                self.at[v.tobytes()] = (n, f)
        return self.at[k]

    def add_anim(self, frames):
        """(first tile, attribute bits) of 4 or 8 frames the hardware steps through."""
        f = [np.asarray(t, np.uint8).reshape(16, 16) for t in frames]
        n = len(f)
        assert n in (4, 8)
        key = ("anim",) + tuple(t.tobytes() for t in f)
        if key not in self.at:
            while len(self.tiles) % n:
                self.tiles.append(self.tiles[0])
            self.at[key] = (len(self.tiles), 4 if n == 4 else 8)
            self.tiles += f
        return self.at[key]

    def entry(self, t, pal):
        """The two words of a sprite map entry; t: a tile, or a list of frames."""
        if isinstance(t, (list, tuple)):
            if all((q == t[0]).all() for q in t):
                t = t[0]
            else:
                n, bits = self.add_anim(t)
                return n & 0xffff, pal << 8 | (n >> 16 & 15) << 4 | bits
        n, f = self.add(t)
        return n & 0xffff, pal << 8 | (n >> 16 & 15) << 4 | f

    def roms(self):
        size = 64 * 1024
        while size < len(self.tiles) * 64:
            size *= 2
        a, b = bytearray(size), bytearray(size)
        for i, t in enumerate(self.tiles):
            a[i * 64:i * 64 + 64], b[i * 64:i * 64 + 64] = encode(t)
        return bytes(a), bytes(b)
