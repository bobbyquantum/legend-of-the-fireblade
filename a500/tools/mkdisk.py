#!/usr/bin/env python3
"""Put an A500 disk together: boot block, loader, directory and files, straight onto the sectors (no file system).

Usage: mkdisk.py OUT.adf --boot boot.bin --loader loader.bin --image game.elf FILE...
       mkdisk.py OUT.adf --disk 2 FILE...        another disk of the same game: not bootable, only a directory and files
The files' order is the game's enum of them (main.c F_*); "-" leaves a slot empty: that file is on the other disk.
--buffer N: no file but the image and the first may be over N sectors (the room the game reads them into).
"""
import argparse, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.disk import lz
from tools.disk.elf2hunk import load_image

SECTORS = 1760


def image(path):
    data, relocs, bss = load_image(path)
    body = data[:bss] + b"".join(struct.pack(">I", r) for r in relocs)
    packed = lz.compress(body)
    print(f"image: {bss} bytes, {len(data) - bss} bss, {len(relocs)} relocations, {len(packed)} packed")
    return struct.pack(">IIII", 0x46423549, bss, len(relocs), len(data)) + packed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adf")
    ap.add_argument("--boot")
    ap.add_argument("--loader")
    ap.add_argument("--loader-sectors", type=int, default=6)
    ap.add_argument("--image")
    ap.add_argument("--disk", type=int, default=1)
    ap.add_argument("--buffer", type=int, default=SECTORS)
    ap.add_argument("files", nargs="*")
    a = ap.parse_intermixed_args()
    img = bytearray(SECTORS * 512)
    if a.boot:
        boot = bytearray(open(a.boot, "rb").read())
        assert len(boot) <= 1024
        boot += bytes(1024 - len(boot))
        boot[4:8] = bytes(4)
        s = 0
        for (v,) in struct.iter_unpack(">I", boot):
            s += v
            if s > 0xffffffff:
                s = (s & 0xffffffff) + 1
        struct.pack_into(">I", boot, 4, ~s & 0xffffffff)
        img[:1024] = boot
        ld = open(a.loader, "rb").read()
        assert len(ld) <= a.loader_sectors * 512, f"loader: {len(ld)} bytes"
        img[1024:1024 + len(ld)] = ld
    at = 2 + a.loader_sectors + 1
    blobs = ([image(a.image)] if a.image else []) + [b"" if f == "-" else open(f, "rb").read() for f in a.files]
    d = struct.pack(">IHH", 0x46423541, a.disk, len(blobs))
    for i, b in enumerate(blobs):
        n = (len(b) + 511) // 512
        if i > 1 and n > a.buffer:
            sys.exit(f"{a.files[i - 1]}: {n} sectors, over the {a.buffer} the game has room for")
        d += struct.pack(">HHI", at if n else 0, n, len(b))
        if (at + n) * 512 > len(img):
            sys.exit(f"disk full: needs {sum((len(x) + 511) // 512 for x in blobs)} sectors")
        img[at * 512:at * 512 + len(b)] = b
        at += n
    assert len(d) <= 512
    img[(2 + a.loader_sectors) * 512:(2 + a.loader_sectors) * 512 + len(d)] = d
    open(a.adf, "wb").write(img)
    print(f"{a.adf}: {at} of {SECTORS} sectors used")


if __name__ == "__main__":
    main()
