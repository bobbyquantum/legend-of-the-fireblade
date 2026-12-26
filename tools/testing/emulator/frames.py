#!/usr/bin/env python3
"""Read the per-tick timing a test build sends out of the serial port at its freeze (main.c rec, ser_dump):
  SERIAL=/tmp/ser.txt tools/testing/emulator/shot.sh build/fireblade_test.adf out.png 90
  python3 tools/testing/emulator/frames.py /tmp/ser.txt
prints how many ticks missed their frame (took more than one vertical blank) and the mean raster lines of each part,
and with -t a row of the ticks: '.' on time, 2-9 the vertical blanks a late one took."""
import statistics, sys

PARTS = {1: "restore", 2: "pre-HUD", 3: "bobs", 4: "fx/hud/music", 6: "game tick", 5: "drawing ahead, sprites", 9: "scroll+sprites", 8: "bob words"}


def main():
    args = [a for a in sys.argv[1:] if a != "-t"]
    rows = [list(map(int, l.split())) for l in open(args[0], errors="replace")
            if l[:1].isdigit() and len(l.split()) == 13]
    if not rows:
        sys.exit("no timing lines (did the test build reach its freeze?)")
    late = [r for r in rows if r[10] > 1]
    print(f"{len(rows)} ticks, {len(late)} late, {sum(r[10] - 1 for r in late)} frames dropped")
    print("  " + ", ".join(f"{n} {statistics.mean(r[k] for r in rows):.0f}" for k, n in PARTS.items()))
    if "-t" in sys.argv:
        s = "".join("." if r[10] <= 1 else str(min(r[10], 9)) for r in rows)
        for i in range(0, len(s), 100):
            print(f"{rows[i][0]:5d} {s[i:i + 100]}")


main()
