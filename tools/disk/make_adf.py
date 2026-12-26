#!/usr/bin/env python3
"""Build a bootable 880 KB AmigaDOS floppy image (FFS by default, --ofs for the old file system).

The disk holds the game executable in the root and an S/Startup-Sequence that
runs it, plus a standard DOS boot block, so it boots straight from DF0: on
Kickstart 2.0+ (A1200 / THEA1200 / WinUAE / FS-UAE).

FFS data blocks hold 512 bytes each instead of OFS's 488 (no per-block header), about 5% more room; Kickstart 2.0+
and AROS boot it.

Usage: make_adf.py out.adf game_exe [--name FireBlade] [--label Fireblade] [--ofs]
"""
import argparse
import os, struct, time

BLOCKS, BSIZE, ROOT = 1760, 512, 880
T_HEADER, T_DATA, T_LIST = 2, 8, 16
ST_ROOT, ST_USERDIR, ST_FILE = 1, 2, -3
HT = 72
OFS_DATA = BSIZE - 24

# Standard Kickstart 2.0+ boot block code: find dos.library's resident init
BOOT_CODE = bytes.fromhex("43fa00184eaeffa04a80670a20402068001670004e7570ff4e75") + b"dos.library\0"


def amiga_hash(name):
    h = len(name)
    for c in name.upper():
        h = (h * 13 + ord(c)) & 0x7ff
    return h % HT


def amiga_date(t):
    days = int(t // 86400) - 2922          # days since 1978-01-01
    rem = int(t % 86400)
    return days, rem // 60, (rem % 60) * 50


class Disk:
    def __init__(self, label, ffs=True):
        self.ffs = ffs
        self.img = bytearray(BLOCKS * BSIZE)
        self.used = {0, 1, ROOT, ROOT + 1}
        self.next_free = ROOT + 2
        self.date = amiga_date(time.mktime((2026, 12, 14, 12, 0, 0, 0, 0, 0)))
        self.blocks = {}
        root = self.new_block(ROOT)
        self.put(root, 0, T_HEADER)
        self.put(root, 12, HT)
        self.put(root, BSIZE - 200, 0xffffffff)          # bm_flag: bitmap valid
        self.put(root, BSIZE - 196, ROOT + 1)            # bm_pages[0]
        self.set_dates(root, BSIZE - 92)
        self.set_name(root, label)
        self.set_dates(root, BSIZE - 40)
        self.set_dates(root, BSIZE - 28)
        self.put(root, BSIZE - 4, ST_ROOT)
        self.new_block(ROOT + 1)

    def new_block(self, n=None):
        if n is None:
            while self.next_free in self.used:
                self.next_free += 1
                if self.next_free >= BLOCKS:      # upper half full: wrap to the lower half
                    self.next_free = 2
                if self.next_free == ROOT:
                    raise SystemExit("disk full")
            n = self.next_free
        self.used.add(n)
        self.blocks[n] = bytearray(BSIZE)
        return n

    def put(self, blk, off, val):
        struct.pack_into(">I", self.blocks[blk], off, val & 0xffffffff)

    def set_name(self, blk, name):
        b = name.encode("latin-1")[:30]
        self.blocks[blk][BSIZE - 80] = len(b)
        self.blocks[blk][BSIZE - 79:BSIZE - 79 + len(b)] = b

    def set_dates(self, blk, off):
        for i, v in enumerate(self.date):
            self.put(blk, off + i * 4, v)

    def link(self, parent, blk, name):
        slot = 24 + amiga_hash(name) * 4
        (head,) = struct.unpack_from(">I", self.blocks[parent], slot)
        self.put(blk, BSIZE - 16, head)                  # hash_chain
        self.put(parent, slot, blk)
        self.put(blk, BSIZE - 12, parent)

    def mkdir(self, parent, name):
        d = self.new_block()
        self.put(d, 0, T_HEADER)
        self.put(d, 4, d)
        self.set_dates(d, BSIZE - 92)
        self.set_name(d, name)
        self.put(d, BSIZE - 4, ST_USERDIR)
        self.link(parent, d, name)
        return d

    def add_file(self, parent, name, data, protect=0):
        hdr = self.new_block()
        size = BSIZE if self.ffs else OFS_DATA
        chunks = [data[i:i + size] for i in range(0, len(data), size)] or [b""]
        data_blocks = [self.new_block() for _ in chunks]
        self.raw = getattr(self, "raw", set())
        for seq, (blk, chunk) in enumerate(zip(data_blocks, chunks), 1):
            if self.ffs:                                 # FFS: the block is all data, no header or checksum
                self.blocks[blk][0:len(chunk)] = chunk
                self.raw.add(blk)
                continue
            self.put(blk, 0, T_DATA)
            self.put(blk, 4, hdr)
            self.put(blk, 8, seq)
            self.put(blk, 12, len(chunk))
            self.put(blk, 16, data_blocks[seq] if seq < len(data_blocks) else 0)
            self.blocks[blk][24:24 + len(chunk)] = chunk
        # header + extension blocks, each listing up to 72 data blocks in reverse
        groups = [data_blocks[i:i + HT] for i in range(0, len(data_blocks), HT)]
        owners = [hdr] + [self.new_block() for _ in groups[1:]]
        for gi, (owner, group) in enumerate(zip(owners, groups)):
            self.put(owner, 0, T_HEADER if gi == 0 else T_LIST)
            self.put(owner, 4, owner)
            self.put(owner, 8, len(group))
            for i, b in enumerate(group):
                self.put(owner, 24 + (HT - 1 - i) * 4, b)
            self.put(owner, BSIZE - 8, owners[gi + 1] if gi + 1 < len(owners) else 0)
            self.put(owner, BSIZE - 4, ST_FILE)
            if gi:
                self.put(owner, BSIZE - 12, hdr)
        self.put(hdr, 16, data_blocks[0])
        self.put(hdr, BSIZE - 192, protect)
        self.put(hdr, BSIZE - 188, len(data))
        self.set_dates(hdr, BSIZE - 92)
        self.set_name(hdr, name)
        self.link(parent, hdr, name)
        return hdr

    def finish(self):
        # bitmap: one bit per block from block 2, set = free
        bm = self.blocks[ROOT + 1]
        for n in range(2, BLOCKS):
            if n not in self.used:
                i = n - 2
                off = 4 + (i // 32) * 4
                (v,) = struct.unpack_from(">I", bm, off)
                struct.pack_into(">I", bm, off, v | (1 << (i % 32)))
        struct.pack_into(">I", bm, 0, (-sum(struct.unpack(">128I", bm))) & 0xffffffff)
        for n, b in self.blocks.items():
            if n == ROOT + 1 or n in getattr(self, "raw", ()):
                continue
            struct.pack_into(">I", b, 20, 0)
            struct.pack_into(">I", b, 20, (-sum(struct.unpack(">128I", b))) & 0xffffffff)
        for n, b in self.blocks.items():
            self.img[n * BSIZE:(n + 1) * BSIZE] = b
        boot = bytearray(1024)
        boot[0:4] = b"DOS\1" if self.ffs else b"DOS\0"
        struct.pack_into(">I", boot, 8, ROOT)
        boot[12:12 + len(BOOT_CODE)] = BOOT_CODE
        s = 0
        for (v,) in struct.iter_unpack(">I", boot):
            s += v
            if s > 0xffffffff:
                s = (s & 0xffffffff) + 1
        struct.pack_into(">I", boot, 4, (~s) & 0xffffffff)
        self.img[0:1024] = boot
        return bytes(self.img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adf")
    ap.add_argument("exe")
    ap.add_argument("--name", default="FireBlade")
    ap.add_argument("--label", default="Fireblade")
    ap.add_argument("files", nargs="*", help="more files for the root directory")
    ap.add_argument("--ofs", action="store_true", help="the old file system (488 bytes a block)")
    a = ap.parse_args()
    d = Disk(a.label, ffs=not a.ofs)
    d.add_file(ROOT, a.name, open(a.exe, "rb").read())
    for f in a.files:
        d.add_file(ROOT, os.path.basename(f), open(f, "rb").read())
    s = d.mkdir(ROOT, "S")
    d.add_file(s, "Startup-Sequence", f"{a.name}\n".encode())
    open(a.adf, "wb").write(d.finish())
    print(f"{a.adf}: {len(d.used)} of {BLOCKS} blocks used")


if __name__ == "__main__":
    main()
