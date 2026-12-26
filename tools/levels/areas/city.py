#!/usr/bin/env python3
"""The dark city (area 8): draws levels/src/city.txt.  python3 tools/levels/areas/city.py

Band 1 is the avenue: tenements of different heights, a raised plaza with braziers, a collapsed block that
blocks the street (the way on is down a broken road into the sewers and up again), the thorn gate, and a tower
whose ledges climb to the rooftops. Band 2: the sewers. Band 0 (over the second half): the rooftops, the heart."""

from lib import Area, brazier, hang, bumps

HEADER = {"theme": "city", "area": 8, "replaces": "city.tmj", "ground": "stone", "platform": "plank",
          "rooms": "1:0-58 1:59-119 0:60-119 2:30-74",
          "route": "1 2 3 4 5 6 7 8 9 ! $ %"}

a = Area(3, 120)
F = 28                                            # the avenue's ground (its top row)


# ---- band 1: the avenue ----
a.ground(0, 119, F, 30)
a.rect(0, 0, 16, F - 1, "B")
a.rect(119, 119, 16, F - 1, "B")
a.put(3, F - 1, "P")
a.house(6, 12, F, 6)                              # a tenement
a.house(14, 17, F, 3, roof_over=0)                # its lean-to
a.put(19, F - 1, "X")                             # a crate across the street
a.put(19, F - 2, "X")
a.put(18, F - 1, "1")
# the raised plaza: steps up, braziers, a walker; steps down
a.profile(22, [27, 27, 26, 26, 25, 25] + [24] * 6 + [25, 25, 26, 26], 30)
brazier(a, 28, 24)
brazier(a, 36, 26)
a.house(30, 33, 24, 5, roof_over=1)               # the plaza's gatehouse, its roof a ledge
a.put(31, 23, "w")
a.put(26, 23, "2")
a.put(36, 19, "v")
# the broken road: down into the sewers
a.clear(40, 43, F, 30)
a.put(39, F - 1, "r")
a.put(44, F - 1, "r")
# the collapsed block that closes the avenue
a.rect(48, 55, 16, F - 1, "B")
a.profile(46, [27, 26], 30)
a.profile(56, [26, 27], 30)
# up from the sewers
a.clear(60, 66, F, 30)                            # (rooms meet at 58|59: on 59|60 the shaft's wall bounced her)
a.plank(64, 66, 30)
a.put(65, 29, "5")
a.house(63, 70, F, 14)                            # a tall tenement, its top in the sky
a.put(70, F - 1, "w")
a.put(72, F - 1, "6")
a.house(73, 78, F, 4)                             # a tall house before the gate
a.put(75, 21, "v")
a.rect(80, 80, 16, F - 1, "Z")                    # the thorn gate
a.put(83, F - 1, "7")
# the tower: a low house, a plank, the tower's ledge up to the rooftops
a.house(86, 92, F, 3)
a.put(89, 23, "8")
a.plank(93, 95, 20)
a.put(94, 19, "9")
a.rect(97, 101, 15, 16, "B")
a.rect(98, 100, 17, F - 1, "W")                   # the tower's wall under its ledge
brazier(a, 105, F)
a.house(107, 112, F, 4)
a.put(110, F - 1, "w")
a.put(114, F - 1, "%")
a.put(116, F - 1, "E")
bumps(a, 60, 72, F, 8)

# ---- band 0: the rooftops ----
a.put(100, 14, "!")
a.rect(97, 97, 12, 14, "B")                       # a chimney on the tower's ledge
a.put(97, 11, "f")
a.rect(102, 112, 11, 11, "R")                     # a long roof, the heart at its end
a.put(109, 10, "$")
a.put(110, 10, "H")
a.put(108, 6, "v")

# ---- band 2: the sewers ----
a.rect(30, 30, 31, 44, "B")
a.rect(74, 74, 31, 44, "B")
a.ground(30, 74, 43, 45)
a.ground(31, 39, 31, 33)                          # the road above, its underside
a.ground(44, 55, 31, 33)
a.ground(67, 73, 31, 33)
a.ground(60, 63, 34, 36)                          # the way up: a step, a ledge, the plank
a.ground(56, 59, 38, 42)
a.put(41, 41, "3")
a.put(50, 42, "w")
a.put(53, 42, "4")
a.plank(45, 49, 38)
a.put(36, 42, "r")
a.put(70, 42, "r")
hang(a, 44, 55, 81, rows=(34, 42))
hang(a, 31, 39, 82, rows=(34, 42))

a.save("city", HEADER)
