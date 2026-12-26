#!/usr/bin/env python3
"""Turn a test script (tools/testing/inputs, or a bot's BOT_DUMP) into a C header for a test disk.

Usage: inputs2c.py inputs.txt out.h FREEZE_TICK [START_STAGE]
FREEZE_TICK can be ROOM:TICK for a tick in a room (1-4) of the credits, whose rooms each count from 0, or dN:TICK to
start with the title's demo N (1 on) and freeze there.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.campaign import KEYS

BITS = {**KEYS, "T": 64}        # T: "<tick> T", see TEST_PLAYONLY in a1200/src/test_run.inc.c


def read_script(path):
    """[ticks, inputs, ticks, inputs...], -1 -1 at the end"""
    vals = []
    with open(path) as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                n, keys = line.split()[:2]
                vals += [int(n), sum(BITS.get(c, 0) for c in keys)]
    return vals + [-1, -1]


def main():
    src, dst, freeze = sys.argv[1:4]
    stage = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    demo = 0
    if freeze.startswith("d"):
        demo, freeze = freeze[1:].split(":")
    elif ":" in freeze:
        room, tick = map(int, freeze.split(":"))
        freeze = f"(game.credits == {room} && game.credits_t > 1 ? {tick} : 30000)"
    with open(dst, "w") as f:
        f.write(f"#define TEST_FREEZE {freeze}\n#define TEST_STAGE {stage}\n#define TEST_DEMO {demo}\n"
                f"static const long test_script[] = {{{','.join(map(str, read_script(src)))}}};\n")


if __name__ == "__main__":
    main()
