#!/usr/bin/env python3
"""The Dark Tower's keep (areas 12 and 13): draws levels/src/keep.txt and keep_b.txt from their first maps
(areas/base/). python3 tools/levels/areas/keep.py

Vaulted halls (arches on columns under every long ceiling), braziers, turrets with torches on the battlements,
then the generic dressing (rocks, stalactites in the dungeons)."""

from lib import load, dress, vaults, brazier

# ---- keep: the hall (band 1), the battlements (band 0) ----
head, a = load("keep", base=True)
vaults(a, 1, 118, 16)
for x in (8, 20, 42, 66, 112):
    if a.get(x, 26) == "." and a.get(x, 25) == "." and a.get(x - 1, 26) == "." and a.get(x + 1, 26) == ".":
        brazier(a, x, 27)
for x0, x1, top in ((50, 51, 9), (114, 117, 6)):           # turrets
    a.rect(x0, x1, top, 14, "B")
    a.put(x0, top - 1, "f")
    a.put(x1, top - 1, "f")
dress(a, "keep", stalactites=False, humps=False, props="r", prop_rate=0.02)
a.save("keep", head)

# ---- keep_b: the upper hall (band 0), the gallery (band 1), the dungeon (band 2) ----
head, a = load("keep_b", base=True)
# The dungeon's east end went nowhere once: now a climb from it up into the gallery, past the wall
# of fire, by the door (as the way up further west: blocks, a plank on the shared row, a gap in the gallery floor).
# Floor -> a block (5 rows) -> a higher one (4) -> the plank (4) -> up through the gap (3); a plank bridge across the
# gap's top keeps the gallery walkable.
a.rect(108, 118, 30, 33, ".")                 # the dungeon's roof cut back over the east end
a.rect(109, 115, 27, 29, ".")                 # the gap up into the gallery...
a.rect(109, 115, 27, 27, "=")                 # ...and its bridge
a.rect(113, 115, 30, 30, "=")                 # the plank on the shared row
a.rect(113, 116, 38, 42, "#")                 # the first block
a.rect(109, 112, 34, 36, "#")                 # the second, higher, to the west
a.put(113, 37, ".")                           # the bat that hung there moves west, off the blocks
a.put(105, 36, "v")
vaults(a, 1, 59, 1)
vaults(a, 61, 118, 16)
vaults(a, 61, 118, 30)
dress(a, "keep_b", stalactites=True, humps=False, props="r", prop_rate=0.03)
a.save("keep_b", head)
