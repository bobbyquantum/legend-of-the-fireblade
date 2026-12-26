#!/usr/bin/env python3
"""Puts the chips' contents together as MAME takes them.

    pack.py OUTDIR --program cart.bin --system system.bin --build BUILD [--name fireblade]

Writes OUTDIR/roms/<name>/ (the cartridge), OUTDIR/roms/neogeo/ (our own system ROM set, under the file names MAME looks
for) and OUTDIR/hash/neogeo.xml (a software list with only this game in it), and copies what's in neogeo/play (how to play it,
the keys) beside them.
"""
import argparse, hashlib, os, shutil, zlib

PLAY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "play")
MB = 0x100000


def read(path):
    with open(path, "rb") as f:
        return f.read()


def swapped(d):
    """Each word's bytes the other way round, as the program chips are dumped."""
    b = bytearray(d)
    b[0::2], b[1::2] = d[1::2], d[0::2]
    return bytes(b)


def zoom_table():
    """The L0 chip: for each height a sprite can be shrunk to (0-255) and each line of it, the tile and line that shows
    there (tile << 4 | line). The machine only asks that all 256 lines be shared out evenly."""
    t = bytearray()
    for z in range(256):
        t += bytes(i * 256 // (z + 1) if i <= z else 255 for i in range(256))
    return bytes(t) * 2


def write(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(d)


def dataarea(folder, name, parts, attrs=""):
    """Writes the chips of one of MAME's areas, parts: (file, data, offset, load flag), and returns the list's entry."""
    size = sum(len(d) for _, d, _, _ in parts)
    r = ""
    for f, d, off, flag in parts:
        write(os.path.join(folder, f), d)
        r += (f'\n\t\t\t\t<rom {flag}name="{f}" offset="{off:#x}" size="{len(d):#x}" crc="{zlib.crc32(d):08x}" '
              f'sha1="{hashlib.sha1(d).hexdigest()}"/>')
    return f'\t\t\t<dataarea name="{name}" {attrs}size="{size:#x}">{r}\n\t\t\t</dataarea>'


def software_list(name, areas):
    return f"""<?xml version="1.0"?>
<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">
<softwarelist name="neogeo" description="Legend of the Fireblade, for the Neo Geo">
\t<software name="{name}">
\t\t<description>Legend of the Fireblade</description>
\t\t<year>2026</year>
\t\t<publisher>Bobby Quantum</publisher>
\t\t<sharedfeat name="release" value="MVS,AES"/>
\t\t<sharedfeat name="compatibility" value="MVS,AES"/>
\t\t<part name="cart" interface="neo_cart">
{chr(10).join(areas)}
\t\t</part>
\t</software>
</softwarelist>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--program", required=True)
    ap.add_argument("--system", required=True)
    ap.add_argument("--build", required=True)
    ap.add_argument("--name", default="fireblade")
    a = ap.parse_args()
    program, system = read(a.program), read(a.system)
    assert len(program) <= MB, "the program is over 1 MB"
    assert len(system) <= 0x20000
    s, m, v1, v2, c1, c2 = (read(os.path.join(a.build, n)) for n in ("s1.bin", "m1.bin", "v1.bin", "v2.bin", "c1.bin", "c2.bin"))

    roms = os.path.join(a.out, "roms")
    for n, d in (("sp-s2.sp1", swapped(system.ljust(0x20000, b"\xff"))), ("sfix.sfix", s), ("sm1.sm1", m), ("000-lo.lo", zoom_table())):
        write(os.path.join(roms, "neogeo", n), d)
    cart = os.path.join(roms, a.name)
    areas = [
        dataarea(cart, "maincpu", [("p1.p1", swapped(program.ljust(MB, b"\xff")), 0, 'loadflag="load16_word_swap" ')], 'width="16" endianness="big" '),
        dataarea(cart, "fixed", [("s1.s1", s, 0, "")]),
        dataarea(cart, "audiocpu", [("m1.m1", m, 0, "")]),
        dataarea(cart, "ymsnd:adpcma", [("v1.v1", v1, 0, "")]),
        dataarea(cart, "ymsnd:adpcmb", [("v2.v2", v2, 0, "")]),
        dataarea(cart, "sprites", [("c1.c1", c1, 0, 'loadflag="load16_byte" '), ("c2.c2", c2, 1, 'loadflag="load16_byte" ')])]
    write(os.path.join(a.out, "hash", "neogeo.xml"), software_list(a.name, areas).encode())
    shutil.copytree(PLAY, a.out, dirs_exist_ok=True)
    print(f"{a.out}: {sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(a.out) for f in fs) >> 20} MB")


if __name__ == "__main__":
    main()
