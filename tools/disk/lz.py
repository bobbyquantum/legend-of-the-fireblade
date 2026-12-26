#!/usr/bin/env python3
"""A small LZ77 compressor (LZ4-like byte format) for the Amiga executable.

Format, repeated until the output is full:
  token byte: high nibble = literal count, low nibble = match length - 4
              (15 in either means more length bytes follow, each added,
              until one is below 255)
  [extra literal length bytes] literals
  (if output is not yet full) 16-bit big-endian offset (1..65535)
  [extra match length bytes]
The decoder is a1200/src/lz.c: lz_decode().
"""
import sys

MIN_MATCH = 4
WINDOW = 65535
CHAIN = 24


def _ext(n):
    out = bytearray()
    while n >= 255:
        out.append(255)
        n -= 255
    out.append(n)
    return out


def _match_len(d, a, b, limit):
    """Length of the common run at d[a:] and d[b:] (b < a), up to limit."""
    n = 0
    step = 64
    while n < limit:
        k = min(step, limit - n)
        if d[a + n:a + n + k] == d[b + n:b + n + k]:
            n += k
            step *= 2
        elif k == 1:
            break
        else:
            step = max(1, k // 2)
    return n


def compress(d):
    d = bytes(d)
    n = len(d)
    out = bytearray()
    heads = {}
    lit_start = 0
    i = 0

    def insert(p):
        if p + MIN_MATCH <= n:
            key = d[p:p + MIN_MATCH]
            lst = heads.get(key)
            if lst is None:
                heads[key] = [p]
            else:
                lst.append(p)
                if len(lst) > CHAIN * 2:
                    del lst[:CHAIN]

    while i < n:
        best_len, best_off = 0, 0
        if i + MIN_MATCH <= n:
            lst = heads.get(d[i:i + MIN_MATCH])
            if lst:
                for p in reversed(lst[-CHAIN:]):
                    if i - p > WINDOW:
                        break
                    ln = _match_len(d, i, p, n - i)
                    if ln > best_len:
                        best_len, best_off = ln, i - p
                        if ln >= 4096:
                            break
        if best_len >= MIN_MATCH:
            lit = d[lit_start:i]
            ml = best_len - MIN_MATCH
            out.append((min(len(lit), 15) << 4) | min(ml, 15))
            if len(lit) >= 15:
                out += _ext(len(lit) - 15)
            out += lit
            out += bytes([best_off >> 8, best_off & 255])
            if ml >= 15:
                out += _ext(ml - 15)
            end = i + best_len
            # index the match's start and a few positions in it (enough for runs)
            for p in range(i, end, 1 if best_len < 64 else best_len // 16):
                insert(p)
            i = end
            lit_start = i
        else:
            insert(i)
            i += 1
    lit = d[lit_start:n]
    out.append(min(len(lit), 15) << 4)
    if len(lit) >= 15:
        out += _ext(len(lit) - 15)
    out += lit
    return bytes(out)


def decompress(c, size):
    out = bytearray()
    i = 0
    while len(out) < size:
        tok = c[i]; i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = c[i]; i += 1
                lit += b
                if b != 255:
                    break
        out += c[i:i + lit]; i += lit
        if len(out) >= size:
            break
        off = (c[i] << 8) | c[i + 1]; i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = c[i]; i += 1
                ml += b
                if b != 255:
                    break
        ml += MIN_MATCH
        for _ in range(ml):
            out.append(out[-off])
    return bytes(out)


if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    c = compress(data)
    assert decompress(c, len(data)) == data
    print(f"{len(data)} -> {len(c)}")
