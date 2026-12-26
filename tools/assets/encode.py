"""Turning pictures, colours and numbers into what the Amigas read: bitplanes, packed bytes, C source."""
import os
import sys
import zlib

import numpy as np


def deflate(raw):
    """Raw DEFLATE (unpack() / inflate.c in the Amiga build): ~15% smaller than lz on dithered art. Zopfli
    (pip install zopfli) packs the same stream ~4% smaller, which the game disk needs to fit."""
    try:
        from zopfli.zopfli import compress
    except ImportError:
        sys.stderr.write("build_assets: zopfli missing (pip install zopfli): the game disk may not fit\n")
        z = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
        return z.compress(bytes(raw)) + z.flush()
    # 60 iterations: a few KB smaller than zopfli's usual 15 over the whole disk (which is full), a slower build
    return compress(bytes(raw), numiterations=int(os.environ.get("FB_ZOPFLI_ITER", 60)))[2:-4]   # strip the zlib header and checksum


def hex12(s):
    s = s.lstrip("#")
    if len(s) == 6:
        s = s[0] + s[2] + s[4]
    return int(s[0], 16) << 8 | int(s[1], 16) << 4 | int(s[2], 16)


def rgb24(s):
    """'#rgb' or '#rrggbb' -> 0xRRGGBB."""
    s = s.lstrip("#")
    if len(s) == 3:
        return int(s[0], 16) * 17 << 16 | int(s[1], 16) * 17 << 8 | int(s[2], 16) * 17
    return int(s, 16)


def amiga_rgb(rgb):
    r, g, b = rgb[:3]
    return ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)


def mix24(a, b, k):
    return sum((((a >> sh & 255) * (256 - k) + (b >> sh & 255) * k + 128) >> 8) << sh for sh in (16, 8, 0))


def pixels(im):
    w, h = im.size
    d = im.load()
    return [[d[x, y] & 15 for x in range(w)] for y in range(h)]


def plane_word(row, x0, plane):
    v = 0
    for i in range(16):
        x = x0 + i
        c = row[x] if 0 <= x < len(row) else 0
        v = (v << 1) | ((c >> plane) & 1)
    return v


def chunky(a):
    """A picture (an array of rows of colour numbers 0-15) two pixels a byte, high nibble first: a1200/src/chunky.S turns
    it into planes, and it packs a quarter to a third smaller than they do."""
    return ((a[:, 0::2] << 4) | a[:, 1::2]).astype(np.uint8).tobytes()


def chunky4(im, fw, fh):
    """A sheet's frames one under the other (expand_sheet)"""
    a = np.array(im, np.uint8)
    n = im.size[0] // fw
    fr = np.concatenate([a[:fh, f * fw:(f + 1) * fw] for f in range(n)])
    return chunky(fr)


def rle(data):
    """A room's tile numbers as (count, tile) byte pairs, count 1-255."""
    out, i = [], 0
    while i < len(data):
        n = 1
        while i + n < len(data) and data[i + n] == data[i] and n < 255:
            n += 1
        out += [n, data[i]]
        i += n
    return out


def c_array(name, ctype, values, per_line=16, attr=""):
    out = [f"const {ctype} {name}[{len(values)}]{attr} = {{"]
    for i in range(0, len(values), per_line):
        out.append("  " + ",".join(str(v) for v in values[i:i + per_line]) + ",")
    out.append("};")
    return "\n".join(out)


def c_string(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
