#!/usr/bin/env python3
"""The forest (area 2), redrawn over its first map (areas/base/forest.txt): big trees with
ragged crowns, rolling ground, roots and mushrooms; the route and its set pieces are where they were.
python3 tools/levels/areas/forest.py"""

from lib import load, tree

head, a = load("forest", base=True)

# ---- band 1, left room: rolling ground under big trees ----
for x, (c0, c1) in ((8, (5, 11)), (17, (14, 20)), (29, (26, 32)), (44, (41, 47))):
    a.rect(c0, c1, 21, 22, ".")                       # the old lollipop trees
    a.rect(x, x, 23, 27, ".")
tree(a, 8, 28, 6, 9, 1)
tree(a, 17, 28, 4, 7, 2)
a.profile(28, [27, 27, 27, 27], 30)                   # a root mound
a.put(30, 26, "t")
a.put(33, 27, ".")
a.put(35, 27, "w")
a.rect(36, 37, 27, 27, ".")
a.profile(37, [27, 26, 26, 25, 25, 25, 26, 26, 27], 30)
tree(a, 41, 25, 6, 11, 3)
a.put(39, 25, "b")
# on the high ground before the gorge
tree(a, 68, 24, 5, 7, 4)
a.put(63, 23, "t")

# ---- band 1, right of the gorge ----
for x in (99, 114):
    a.rect(x - 1, x + 1, 17, 18, ".")
    a.rect(x, x, 19, 23, ".")
tree(a, 99, 24, 5, 9, 5)
tree(a, 116, 24, 6, 7, 6)
a.put(120, 23, "b")
for x in (145, 155, 160):
    a.rect(x - 1, x + 1, 21, 22, ".")
    a.rect(x, x, 23, 27, ".")
tree(a, 147, 28, 6, 7, 7)
tree(a, 160, 28, 5, 9, 8)
a.profile(151, [27, 27, 26, 26, 27], 30)
a.put(153, 25, "b")

# ---- band 0: fuller crowns on the climbing trees ----
for x in (62, 76, 92):
    for y in (1, 2):
        for xx in range(x - 3, x + 4):
            if a.get(xx, y) == ".":
                a.put(xx, y, "L")
    for xx in (x - 4, x + 4):
        if a.get(xx, 2) == ".":
            a.put(xx, 2, "L")

# the plank after the third big tree reaches out this side of it too: it catches her if she runs off the heart's plank
a.plank(90, 91, 10)

# the swordmaster's tome (the whirlwind cut), on the ground by waypoint 2, at the foot of the first big tree's climb,
# where nobody can miss it (it was up on the plank once, and people went past it)
a.put(50, 23, "C")

a.save("forest", head)
