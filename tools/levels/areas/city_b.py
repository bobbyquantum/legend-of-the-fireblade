#!/usr/bin/env python3
"""The city's undercroft (area 9): draws levels/src/city_b.txt from its first map (areas/base/city_b.txt).
python3 tools/levels/areas/city_b.py

Band 0, the upper road: tenements of different heights and braziers. Band 1, the vaulted hall under the road:
stone arches on columns, the cracked wall hiding the heart, the low passage under the fallen pier."""

from lib import load, dress, brazier

head, a = load("city_b", base=True)


# ---- band 0: the upper road (floor row 12) ----
a.house(6, 11, 12, 5)
a.house(14, 17, 12, 3, roof_over=0)
brazier(a, 26, 12)
a.house(36, 43, 12, 7)
a.rect(39, 39, 2, 3, "B")                          # a chimney
a.put(39, 1, "f")
a.house(72, 77, 12, 5)
a.house(82, 86, 12, 3, roof_over=0)
brazier(a, 100, 12)
a.rect(110, 110, 4, 7, "B")
a.put(110, 3, "f")

# ---- band 1: the vaulted hall (floor row 27, vault under row 13) ----
def arch(x0, x1):
    """a vault between columns at x0 and x1: solid along row 16, haunches down to row 17 by the columns,
    the columns themselves scenery"""
    a.rect(x0, x1, 16, 16, "B")
    a.rect(x0, x0 + 1, 17, 17, "B")
    a.rect(x1 - 1, x1, 17, 17, "B")
    for x in (x0, x1):
        a.rect(x, x, 18, 26, "W")


for x0, x1 in ((1, 9), (21, 25), (38, 44), (53, 60), (66, 74), (76, 86)):
    arch(x0, x1)
brazier(a, 71, 27)

# ---- the way back up at the far end (the first map's plank hid under the HUD) ----
# every step is in sight from the hall: two planks, then a stone pier hanging from the road's edge whose top
# is the road's underside row, a ledge to grab or land on as the screen flips; from there the road is 3 rows up
a.clear(94, 103, 19, 26)                           # the old stepped block
a.clear(88, 93, 15, 15)                            # the hidden plank
for c in "9!$%":                                   # the old waypoints
    for y in range(a.h):
        for x in range(a.w):
            if a.get(x, y) == c:
                a.put(x, y, ".")
a.plank(92, 97, 23)                                # A: 4 rows up from the floor
a.plank(87, 91, 19)                                # B: 4 more
a.rect(92, 93, 15, 18, "B")                        # C: the pier, top on row 15
a.put(94, 22, "9")
a.put(91, 18, "!")
a.put(93, 14, "$")
a.put(97, 11, "%")
a.put(102, 11, ".")                                # the thug at the top of the climb waits further on
a.put(109, 11, "w")
# the drain in the hall's floor went down to nothing (a fall to death with no warning): paved over
a.ground(61, 64, 27, 30)

dress(a, "city_b", stalactites=False, humps=False, props="r", prop_rate=0.02)
a.save("city_b", head)
