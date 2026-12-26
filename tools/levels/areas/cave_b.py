#!/usr/bin/env python3
"""The Fireblade's cave (area 5), over its first map (areas/base/cave_b.txt): stalactites, a ragged floor, rock
pillars and boulders; the route and its set pieces stay where they were.  python3 tools/levels/areas/cave_b.py"""

from lib import load, hang, bumps

head, a = load("cave_b", base=True)
hang(a, 1, 104, 1, rows=(18, 27))                  # band 1, under its rock roof
hang(a, 114, 138, 2, rows=(18, 21))
hang(a, 21, 98, 3, rows=(34, 42))                  # band 2
bumps(a, 4, 22, 27, 4)
bumps(a, 66, 104, 27, 5)
bumps(a, 22, 98, 43, 6)
for x, y in ((12, 26), (44, 26), (90, 26), (30, 42), (56, 42), (93, 42)):
    if a.get(x, y) == "." and a.get(x, y + 1) == "#":
        a.put(x, y, "r")
a.save("cave_b", head)
