#!/usr/bin/env python3
"""Pictures for the A1200 in a true-colour format of our own (a1200/src/pic.c), about a third of what their dithered pixels
take: dither is noise and hardly packs, the picture under it does. The Amiga unpacks the picture and dithers it itself.

encode() here packs one to a given size (tools/assets/picenc.c does the work) and show() gives the pixels the Amiga shows,
from its very own code compiled for the PC. Lossy, like a JPEG, which at these sizes it beats by far.

  python3 tools/assets/pic.py --train        after a change to the pictures or the model: works out again where each of the
                                             model's probabilities starts (a1200/src/pic_tables.c), from all the pictures
"""
import ctypes, hashlib, math, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "a1200", "src")
ENCODER = os.path.join(ROOT, "tools", "assets", "picenc.c")
PARTS = ["pic.c", "picshow.c", "pic_tables.c"]
COLOURS = 239                   # pic.h PIC_COLOURS
ROW = 384                       # pic.h PIC_ROW
LAMBDA = 0.2                    # what a bit is worth: 0.1 to 0.25 are all about as good
LOW, HIGH = 7, 241             # pic.h PIC_LOW, PIC_HIGH
STRIP = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int, ctypes.c_int)


class _Show(ctypes.Structure):
    _fields_ = [("near", ctypes.c_void_p), ("screen", ctypes.c_void_p), ("rgb", ctypes.c_void_p), ("colours", ctypes.c_int),
                ("from_", ctypes.c_ubyte * 32), ("pal", ctypes.c_ubyte * (COLOURS * 3 + 3)), ("y", ctypes.c_int)]


_tools = None


def tools():
    """The encoder program and the Amiga's decoder as a library, compiled once per version of their sources."""
    global _tools
    if _tools:
        return _tools
    src = [os.path.join(SRC, f) for f in PARTS + ["pic.h", "picmodel.h"]] + [ENCODER]
    key = hashlib.md5(b"".join(open(f, "rb").read() for f in src)).hexdigest()[:12]
    d = os.path.join(tempfile.gettempdir(), f"fireblade-pic-{os.getuid()}-{key}")
    enc, lib = os.path.join(d, "picenc"), os.path.join(d, "pic.so")
    if not os.path.exists(lib):
        os.makedirs(d, exist_ok=True)
        cc = [os.environ.get("HOSTCC", "cc"), "-O2", "-I" + SRC]
        subprocess.run(cc + ["-o", enc, ENCODER, os.path.join(SRC, "pic_tables.c"), "-lm"], check=True)
        subprocess.run(cc + ["-fPIC", "-shared", "-o", lib + ".new"] + src[:3], check=True)
        os.replace(lib + ".new", lib)
    _tools = enc, ctypes.CDLL(lib)
    return _tools


def _run(rgb, step, pal=b"", counts=None):
    h, w = rgb.shape[:2]
    with tempfile.TemporaryDirectory() as d:
        a, p, o = (os.path.join(d, n) for n in "apo")
        rgb.astype(np.uint8).tofile(a)
        open(p, "wb").write(pal)
        subprocess.run([tools()[0], a, str(w), str(h), str(step), str(LAMBDA), p, o] + ([counts] if counts else []),
                       check=True, stdout=subprocess.DEVNULL)
        return open(o, "rb").read()


def true_colour(packed):
    """what the picture is before the palette and dither: h x w x 3"""
    w, h = packed[2] * 8, packed[3] * 8
    out, at = np.zeros((3, h, w), np.uint8), 0

    def strip(_arg, rows, _width, lines):
        nonlocal at
        for p in range(3 if lines else 0):
            plane = ctypes.cast(ctypes.addressof(rows.contents) + p * 12 * ROW, ctypes.POINTER(ctypes.c_ubyte))
            out[p, at:at + lines] = np.ctypeslib.as_array(plane, (lines * ROW,)).reshape(lines, ROW)[:, :w]
        at += lines
        return 1
    _decode(packed, STRIP(strip), None)
    y, cb, cr = (out[0].astype(float) - LOW) * 255 / (HIGH - LOW), out[1] - 128., out[2] - 128.
    r, b = y + cr / .713, y + cb / .564
    return np.clip(np.dstack([r, (y - .299 * r - .114 * b) / .587, b]).round(), 0, 255).astype(np.uint8)


def _decode(packed, strip, arg):
    work = (ctypes.c_uint32 * 10500)()
    if not tools()[1].pic_decode(packed + bytes(8), work, strip, arg):
        raise ValueError("not a picture")


def palette(rgb, n=COLOURS):
    """n colours for a picture, as the format has them"""
    q = Image.fromarray(rgb).quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=4)
    p = np.array(q.getpalette()[:n * 3], float).reshape(-1, 3)
    y = p @ [.299, .587, .114]
    c = np.stack([(LOW + y * (HIGH - LOW) / 255) / 2, (p[:, 2] - y) * .564 / 4 + 32, (p[:, 0] - y) * .713 / 4 + 32], 1)
    c = np.unique(np.clip(c.round(), 0, [127, 63, 63]).astype(np.uint8), axis=0)     # (sorts them by Y too)
    return c.tobytes()


def encode(rgb, size=None, step=None, colours=COLOURS):
    """The picture (h x w x 3, multiples of 8) packed into at most `size` bytes, or with a given step."""
    rgb = np.asarray(rgb)
    if step is None:
        lo, hi = 16, 4096                    # the coarser the smaller: the finest that fits
        body = size - 330 * colours // 239   # (its colours: about that)
        while hi - lo > max(1, lo // 100):
            mid = max(lo + 1, int(math.sqrt(lo * hi)))
            lo, hi = (mid, hi) if len(_run(rgb, mid)) > body else (lo, mid)
        step = hi
        while True:
            out = encode(rgb, step=step, colours=colours)
            if len(out) <= size:
                return out
            step += max(1, step // 100)
    return _run(rgb, step, palette(true_colour(_run(rgb, step)), colours))


def show(packed):
    """As on the Amiga's screen: (h x w colour numbers, 256 x 3 palette, the screen's bytes from the picture's first line on)"""
    w, h = packed[2] * 8, packed[3] * 8
    near, screen, rgb = (ctypes.c_ubyte * 32768)(), (ctypes.c_ubyte * (h * 8 * 44))(), (ctypes.c_uint32 * 256)()
    s = _Show(ctypes.addressof(near), ctypes.addressof(screen), ctypes.addressof(rgb) + 4)
    _decode(packed, tools()[1].pic_show, ctypes.byref(s))
    planes = np.unpackbits(np.frombuffer(screen, np.uint8).reshape(h, 8, 44), axis=2)[:, :, :w]
    idx = sum(planes[:, p].astype(np.uint8) << p for p in range(8))
    c = np.frombuffer(rgb, np.uint32)
    return idx, np.stack([c >> 16, c >> 8 & 255, c & 255], 1).astype(np.uint8), bytes(screen)


def steps():
    """The step sizes: finer than a flat table for what the eye sees least well, and evened out for the transform, whose
    rows aren't all as long."""
    def norm(k):
        a = [0] * 8
        a[k] = 1
        e0, e2, e4, e6 = a[0] + a[4], a[0] - a[4], a[2] / 2 - a[6], a[2] + a[6] / 2
        f0, f6, f2, f4 = e0 + e6, e0 - e6, e2 + e4, e2 - e4
        e1, e3 = a[5] - a[3] - a[7] * 1.5, a[1] + a[7] - a[3] * 1.5
        e5, e7 = a[7] - a[1] + a[5] * 1.5, a[3] + a[5] + a[1] * 1.5
        f1, f7, f3, f5 = e1 + e7 / 4, e7 - e1 / 4, e3 + e5 / 4, e3 / 4 - e5
        return sum(v * v for v in (f0 + f7, f0 - f7, f2 + f5, f2 - f5, f4 + f3, f4 - f3, f6 + f1, f6 - f1))
    n = [norm(k) for k in range(8)]
    out = []
    for slope, whole, mean in ((1.2, 1, .9), (.6, 1.1, .8)):
        out.append([round((whole * (1 + slope * math.hypot(i & 7, i >> 3) / 7) if i else whole * mean) * 512 /
                          math.sqrt(n[i & 7] * n[i >> 3])) for i in range(64)])
    return out


def write_tables(prior):
    def rows(v, n):
        return "\n".join("    " + " ".join(f"{x}," for x in v[i:i + n]) for i in range(0, len(v), n))
    with open(os.path.join(SRC, "pic_tables.c"), "w") as f:
        f.write('/* generated by tools/assets/pic.py --train */\n#include "pic.h"\n\nconst u16 pic_step[2][64] = {\n')
        f.write(",\n".join("    {\n" + rows(t, 16) + "\n    }" for t in steps()))
        f.write("\n};\n\nconst u8 pic_prior[] = {\n" + rows(prior, 28) + "\n};\n")


def train(pictures, step=230):
    global _tools
    n = 5332                                 # sizeof(PicModel) / 2
    if not os.path.exists(os.path.join(SRC, "pic_tables.c")):
        write_tables([128] * n)
    for k in range(4):
        _tools = None
        total, size = 0, 0
        with tempfile.TemporaryDirectory() as d:
            c = os.path.join(d, "c")
            for rgb in pictures:
                size += len(_run(rgb, step, palette(true_colour(_run(rgb, step))), c))
                total = total + np.fromfile(c, np.float32).reshape(-1, 2)
        print("round", k, size, "bytes")
        assert len(total) == n
        p = np.clip(((total[:, 1] + .4) / (total.sum(1) + .8) * 256).round(), 2, 254).astype(int)
        p[total.sum(1) == 0] = 128
        write_tables(p.tolist())
    _tools = None


if __name__ == "__main__":
    if sys.argv[1:] != ["--train"]:
        sys.exit(__doc__)
    sys.path.insert(0, ROOT)
    from tools.assets import cutscenes
    train([np.array(p) for p in cutscenes.pictures()])
