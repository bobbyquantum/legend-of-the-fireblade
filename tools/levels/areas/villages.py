#!/usr/bin/env python3
"""The six walkable villages (areas 14-19), one between each level's halves from the forest on: draws
levels/src/village_<region>.txt.  python3 tools/levels/areas/villages.py

One screen and a half of street in the region's own tiles: houses, the trader's shop in the middle with the
shopkeeper (S) at its door, an old villager (O) and a young one (A) with a word or two each (campaign.json
village_talk, by area), and the way on (E) at the far end. No enemies: fire beside a villager talks."""

from lib import Area

VILLAGES = [   # region, area, ground, platform, layout seed
    ("forest", 14, "grass", "plank"),
    ("cave", 15, "stone", "plank"),
    ("mountain", 16, "grass", "cloud"),
    ("city", 17, "stone", "plank"),
    ("ice", 18, "stone", "plank"),
    ("keep", 19, "stone", "plank"),
]
W, F = 44, 13                                     # width in tiles; the street's top row


def village(theme, area, ground, platform, k):
    a = Area(1, W)
    a.ground(0, W - 1, F, 15)
    a.rect(0, 0, 1, F - 1, "B")                   # walls at both ends: the way on is the door
    a.rect(W - 1, W - 1, 1, F - 1, "B")
    a.put(3, F - 1, "P")
    a.put(5, F - 2, "1")
    # houses: one before the shop, the shop, one after
    a.house(6, 10, F, 3 + k % 2)
    a.put(12, F - 1, "O")                         # the old villager by his house
    a.put(14, F - 1, "t")
    a.house(17, 24, F, 4)                         # the trader's shop, the widest
    a.put(25, F - 1, "S")                         # the shopkeeper at his door
    a.put(16, F - 1, "b")
    a.put(27, F - 1, "r" if k % 2 else "t")
    a.house(28, 32, F, 3 + (k + 1) % 2)
    a.put(34, F - 1, "A")                         # the young villager
    a.put(37, F - 1, "b")
    a.put(40, F - 2, "2")
    a.put(41, F - 1, "E")
    head = {"theme": theme, "area": area, "replaces": f"village_{theme}.tmj", "ground": ground,
            "platform": platform, "rooms": f"0:0-{W - 1}", "route": "1 2"}
    a.save(f"village_{theme}", head)


for k, v in enumerate(VILLAGES):
    village(*v, k)
