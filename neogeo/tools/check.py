#!/usr/bin/env python3
"""The bot's own playing, on an emulated Neo Geo and on this machine: the game must end up in the same state.

    tools/check.py [--ticks N] [--jobs N] [--out DIR] [STAGE...]      no stage: every one the bot plays, credits and demos

A stage 50.3 is the third room of the credits (stage 50), d2 the title's second demo: both play by themselves; s6
is stage 6 left alone for 4 seconds (a story card), 9:149R20_2A60 is stage 9 with 149 ticks of RIGHT, 20 of nothing, 2 of
FIRE... (keys L R U D J A). For each it prints how many pictures came a blank late, the time each took in lines (the game,
backdrop, level, objects, HUD; the machine has 264 a picture), the most sprites on a line (it draws 96, and leaves out the
rest), the stack's deepest, and "same" or both states. Leaves the last picture in OUT/NAME.png and one every 5 seconds (EVERY=30: every 30 blanks)
in OUT/NAME/. WHO=1 says which sprites are on the lines with too many. Run `make` first; needs MAME.
"""
import argparse
import concurrent.futures
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
NEO = os.path.dirname(HERE)
ROOT = os.path.dirname(NEO)
sys.path.insert(0, ROOT)
from tools.assets.campaign import KEYS

GAME = f"{ROOT}/game"
TESTING = f"{ROOT}/tools/testing"
TESTS = f"{NEO}/build/test"
MAME = os.environ.get("MAME") or shutil.which("mame") or "/usr/games/mame"
STACK = "0x10E460", "0x10F300"


def sh(cmd, **k):
    r = subprocess.run(cmd, capture_output=True, text=True, **k)
    if r.returncode:
        sys.exit(f"{' '.join(cmd)}\n{r.stdout}{r.stderr}")
    return r.stdout


def gcc(out, *args):
    """a program for this machine, with the game's logic and the build's levels"""
    sh(["gcc", "-O2", "-w", f"-I{GAME}", f"-I{TESTING}", "-o", out, *args, f"{GAME}/game.c", f"{NEO}/build/level_data.c"])


def read_script(path):
    """a test script as [ticks, inputs, ticks, inputs...]"""
    v = []
    with open(path) as f:
        for line in f:
            if line.strip() and line[0] != "#":
                n, keys = line.split()[:2]
                v += [int(n), sum(KEYS[c] for c in keys)]
    return v


def script(name, ticks, out):
    """-> (inputs, the C condition that ends the test, stage, demo)"""
    alone = [9999, 0]
    if name[0] == "d":
        return alone, f"g->tick >= {min(ticks, 600)}", 0, int(name[1:])
    if name[0] == "s":
        return alone, f"g->tick >= {min(ticks, 200)}", int(name[1:]), 0
    if "." in name:
        s, room = name.split(".")
        return alone, f"g->tick >= (g->credits == {room} && g->credits_t > 1 ? {min(ticks, 1500)} : 30000)", int(s), 0
    if ":" in name:
        s, keys = name.split(":")
        v = [w for n, k in re.findall(r"(\d+)([A-Z]*)", keys) for w in (int(n), sum(KEYS[c] for c in k))]
        return v, f"g->tick >= {sum(v[::2])}", int(s), 0
    f = f"{out}/{name}.txt"
    subprocess.run([f"{out}/bot", name], env={**os.environ, "BOT_DUMP": f}, capture_output=True)
    v = read_script(f)
    return v, f"g->tick >= {min(ticks, sum(v[::2]) - 5)}", int(name), 0


def rom_set(d, program):
    """In d, the ROM set of `make` with this program in the place of the game's."""
    dist = f"{NEO}/build/dist"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(f"{d}/roms/fireblade")
    os.makedirs(f"{d}/hash")
    os.symlink(f"{dist}/roms/neogeo", f"{d}/roms/neogeo")
    for f in os.listdir(f"{dist}/roms/fireblade"):
        if f != "p1.p1":
            os.symlink(f"{dist}/roms/fireblade/{f}", f"{d}/roms/fireblade/{f}")
    with open(program, "rb") as f:
        p = f.read().ljust(0x100000, b"\xff")
    q = bytearray(p)
    q[0::2], q[1::2] = p[1::2], p[0::2]
    with open(f"{d}/roms/fireblade/p1.p1", "wb") as f:
        f.write(q)
    with open(f"{dist}/hash/neogeo.xml") as f:
        x = f.read()
    x = re.sub(r'(name="p1.p1".*?crc=")\w+(" sha1=")\w+', lambda m: f"{m[1]}{zlib.crc32(q):08x}{m[2]}{hashlib.sha1(q).hexdigest()}", x)
    with open(f"{d}/hash/neogeo.xml", "w") as f:
        f.write(x)


def play(d, name, limit, out):
    """Runs the ROM set in d in MAME with check.lua, and returns what they print."""
    with open(f"{HERE}/check.lua") as f:
        lua = f.read()
    with open(f"{d}/check.lua", "w") as f:
        f.write(f'local NAME, LIMIT, STACK0, STACK1 = "{name}", {limit}, {STACK[0]}, {STACK[1]}\n{lua}')
    return subprocess.run(
        [MAME, "neogeo", "fireblade", "-rompath", f"{d}/roms", "-hashpath", f"{d}/hash", "-homepath", d, "-cfg_directory", f"{d}/cfg",
         "-nvram_directory", f"{d}/nv", "-snapshot_directory", out, "-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo",
         "-seconds_to_run", str(limit // 59 + 20), "-autoboot_delay", "0", "-autoboot_script", f"{d}/check.lua"],
        capture_output=True, text=True, cwd=d)


def test(name, ticks, out):
    """One test on both machines: (are they the same, a line about it)."""
    ident = "t" + re.sub(r"\W", "_", name)
    v, over, stage, demo = script(name, ticks, out)
    c = f"{TESTS}/{ident}.c"
    with open(c, "w") as f:
        f.write(f'#include "game.h"\nint test_over(const Game *g) {{ return {over}; }}\n'
                f"const short test_stage = {stage}, test_demo = {demo}, test_script[] = {{{','.join(map(str, v))},-1,-1}};\n")
    host = f"{out}/{ident}.host"
    gcc(host, *os.environ.get("XCFLAGS", "").split(), f"{HERE}/host_run.c", c)
    want = sh([host]).split()
    sh(["make", "-s", "-C", NEO, f"build/test/{ident}.bin"])
    d = f"{out}/{ident}"
    rom_set(d, f"{TESTS}/{ident}.bin")
    log = play(d, name, ticks * 2 + (12000 if "." in name else 3000), out)
    if os.environ.get("WHO"):
        print("\n".join(l for l in log.stdout.splitlines() if l.startswith("WHO")))
    shutil.rmtree(f"{d}/roms")
    m = re.search(r"RESULT (.*)", log.stdout)
    if not m:
        return False, f"stage {name:5} no answer: {(log.stdout + log.stderr)[-400:]}"
    return report(name, list(map(int, m[1].split())), want)


def report(name, r, want):
    got = [str(k) for k in r[1:7]]
    same = r[0] == 1 and got == want
    played, late, laps, worst, most, stack = r[10], r[11], r[12:18], r[18], r[19], r[20]
    busy = "/".join(f"{k / max(1, played):.0f}" for k in laps[:5])
    note = "same" if same else f"DIFFERS neo geo: {' '.join(got)} (tick {r[7]}) pc: {' '.join(want)}"
    return same, f"stage {name:5}{r[7]:5} ticks, {100 * late / max(1, played):4.1f}% late, lines {busy}, worst {worst}, {most:3} sprites on a line, stack {stack}: {note}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", nargs="*")
    ap.add_argument("--ticks", type=int, default=3000)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "fireblade-neogeo"))
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    os.makedirs(TESTS, exist_ok=True)
    sh(["make", "-s", "-C", NEO, "all", "build/main_test.o"])
    gcc(f"{out}/bot", f"{TESTING}/bot.c", f"{TESTING}/duel.c")
    names = a.stage
    if not names:
        gcc(f"{out}/list", "-DLIST", f"{HERE}/host_run.c")
        names = sh([f"{out}/list"]).split()
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for same, line in ex.map(lambda n: test(n, a.ticks, out), names):
            print(line, flush=True)
            bad += not same
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
