#!/usr/bin/env python3
"""Pack the game's program into FB.game, which a small loader (a1200/src/loader.c) unpacks and runs: well under half the size
on the disk, and quicker to start, as the disk drive is slower than unpacking.

FB.game: three longs (the memory the program takes, its size unpacked, its size packed), then the image and its table of
addresses as elf2hunk.py would put them in an executable, raw DEFLATE.

Usage: crunch.py game.elf FB.game
"""
import os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.encode import deflate
from tools.disk.elf2hunk import self_relocating


def main():
    game, dst = sys.argv[1:3]
    code, size = self_relocating(game)
    packed = deflate(code)
    packed += bytes(4 + -len(packed) % 4)               # (inflate reads a little ahead)
    with open(dst, "wb") as f:
        f.write(struct.pack(">III", size, len(code), len(packed)) + packed)
    print(f"{dst}: {12 + len(packed)} bytes, {len(code)} unpacked ({size} with the bss)")


if __name__ == "__main__":
    main()
