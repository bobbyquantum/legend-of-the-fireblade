#!/usr/bin/env python3
"""Convert a statically linked m68k ELF (linked at address 0 with
--emit-relocs, one .text output section; see amiga/link.ld) into an AmigaDOS
hunk executable: one HUNK_CODE (optionally in Chip RAM). It relocates itself
(a1200/src/start.S): a HUNK_RELOC32 took 4 bytes an address, 12 KB of the disk.

This replaces vlink for our needs, so the whole Amiga toolchain is the stock
Ubuntu m68k-linux-gnu-gcc/binutils plus Python.

Usage: elf2hunk.py in.elf out.exe [--chip]
"""
import struct, sys

R_68K_NONE, R_68K_32, R_68K_PC32, R_68K_PC16, R_68K_PC8 = 0, 1, 4, 5, 6
HUNK_HEADER, HUNK_CODE, HUNK_END = 0x3f3, 0x3e9, 0x3f2


def load_image(src):
    """The linked image (code, data and zeroed bss) and its 32-bit relocation offsets."""
    elf = open(src, "rb").read()
    if elf[:4] != b"\x7fELF" or elf[4] != 1 or elf[5] != 2:
        sys.exit("not a 32-bit big-endian ELF")
    (e_shoff,) = struct.unpack_from(">I", elf, 0x20)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from(">HHH", elf, 0x2e)
    secs = [struct.unpack_from(">IIIIIIIIII", elf, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    shstr = secs[e_shstrndx]

    def name(s):
        o = shstr[4] + s[0]
        return elf[o:elf.index(b"\0", o)].decode()

    text_i = next(i for i, s in enumerate(secs) if name(s) == ".text")
    text = secs[text_i]
    if text[3] != 0:
        sys.exit(".text must be linked at address 0")
    for s in secs:
        if s[1] in (1, 8) and (s[2] & 2) and secs.index(s) != text_i:  # other ALLOC sections
            sys.exit(f"unexpected allocated section {name(s)}: fix link.ld")
    data = bytearray(elf[text[4]:text[4] + text[5]])
    while len(data) % 4:
        data.append(0)
    relocs = []
    for s in secs:
        if s[1] == 4 and s[7] == text_i:          # SHT_RELA applying to .text
            for off in range(s[4], s[4] + s[5], 12):
                r_offset, r_info, _ = struct.unpack_from(">IIi", elf, off)
                t = r_info & 0xff
                if t == R_68K_32:
                    relocs.append(r_offset)
                elif t in (R_68K_PC32, R_68K_PC16, R_68K_PC8, R_68K_NONE):
                    pass                          # PC-relative within one hunk: nothing to do
                else:
                    sys.exit(f"unsupported relocation type {t} at {r_offset:#x}")
        elif s[1] == 9 and s[7] == text_i:
            sys.exit("SHT_REL not supported")
    bss = len(data)
    for s in secs:
        if s[1] == 2:                             # SHT_SYMTAB: find __bss_start
            strtab = secs[s[6]]
            for off in range(s[4], s[4] + s[5], 16):
                st_name, st_value = struct.unpack_from(">II", elf, off)
                o = strtab[4] + st_name
                if elf[o:elf.index(b"\0", o)] == b"__bss_start":
                    bss = st_value
    return bytes(data), sorted(set(relocs)), bss


def self_relocating(src):
    """What goes in the file, and how much memory it takes: the image without its bss (zeros, from __bss_start: start.S
    clears it), and in the bss's place where the addresses are, for start.S to add the image's own to them."""
    data, relocs, bss = load_image(src)
    assert bss % 4 == 0 and all(r < bss for r in relocs) and not any(data[bss:]), "bss"
    table, at = bytearray(), 0
    for r in relocs:
        step, odd = divmod(r - at, 2)
        assert not odd and 0 < step < 65536, "relocation"
        table += bytes([step]) if step < 256 else bytes([0, step >> 8, step & 255])
        at = r
    table += bytes(3)
    table += bytes(-len(table) % 4)
    assert len(table) <= len(data) - bss, "no room in the bss for the relocations"
    print(f"{src}: {len(data)} bytes ({len(data) - bss} bss), {len(relocs)} relocs ({len(table)} bytes)")
    return bytes(data[:bss]) + bytes(table), len(data)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    chip = "--chip" in sys.argv
    code, size = self_relocating(src)
    out = struct.pack(">IIIII", HUNK_HEADER, 0, 1, 0, 0)
    out += struct.pack(">I", size // 4 | (0x40000000 if chip else 0))       # (the header asks for the whole size)
    out += struct.pack(">II", HUNK_CODE, len(code) // 4) + code
    out += struct.pack(">I", HUNK_END)
    open(dst, "wb").write(out)
    print(f"{dst}: {len(out)} bytes, {'chip' if chip else 'any'} RAM")


if __name__ == "__main__":
    main()
