#!/usr/bin/env python3
"""The burning village (area 1): draws levels/src/town.txt.  python3 tools/levels/areas/town.py

Band 1 is the street: houses of different sizes burning, rubble mounds, a two-storey house on a terrace, a
staircase of rubble up to the hill and the way out. Band 0: rooftops and chimneys, the church tower, the heart.
Band 2: the cellars under the street."""

from lib import Area

HEADER = {"theme": "village", "area": 1, "replaces": "town.tmj", "ground": "grass", "platform": "plank",
          "rooms": "1:0-59 1:60-109 1:110-149 0:50-109 2:50-109",
          "route": "1 2 3 4 5 6 7 6 5 8 9 ! & * +"}

a = Area(3, 150)
F = 28                                            # the street's ground (its top row)

# ---- band 1: the street ----
a.ground(0, 149, F, 30)
a.rect(0, 0, 16, 27, "B")
a.rect(149, 149, 16, 27, "B")
a.put(3, 27, "P")
a.house(6, 11, F, 4, flames=(7, 10))
a.put(13, 27, "t")
a.put(15, 27, "X")                                # a crate: the first blow
a.put(19, 26, "1")
a.house(20, 25, F, 4, flames=(21, 24))
# a terrace with a two-storey house on it, a walker in front
a.profile(27, [27, 27, 26, 26, 26, 26, 26, 26, 26, 26, 27, 27], 30)
a.house(30, 35, 26, 6, flames=(31, 34))
a.rect(30, 35, 23, 23, "R")                       # the upper floor's balcony: one-way
a.put(29, 25, "w")
a.put(39, 27, "t")
a.house(40, 47, F, 3, flames=(41,))
a.put(44, 23, "2")
a.put(49, 27, "w")
a.plank(48, 51, 20)
a.put(51, 19, "3")
a.rect(53, 57, 15, 16, "B")                       # up to the rooftops
a.put(55, 14, "4")
# rubble, its top a tile into the next room: a step right on the room edge (col 60) bounced her back
a.profile(58, [27, 27, 27, 26, 26, 27], 30)
a.put(61, 25, "r")
a.put(64, 27, "w")
a.clear(66, 68, F, 30)                            # a hole down to the cellars
a.put(71, 27, "b")
a.house(73, 77, F, 2, flames=(74, 76), roof_over=0)
a.put(78, 27, "r")
a.rect(80, 84, 6, 27, "B")                        # the church tower
a.put(86, 27, "t")
a.house(87, 92, F, 4, flames=(88, 91))
# The way between the street and the cellars (it was a plank under the HUD that needed DOWN
# to drop through, and was hard to see or climb from below). Now an open hole: walk off the street's edge and drop
# onto the block below; back up by a stone pier hanging in the hole, its top on the street's underside row, in
# sight from the cellar, then a short hop onto the street.
a.clear(96, 102, F, 29)
a.clear(96, 100, 30, 30)
a.rect(101, 102, 30, 32, "B")
a.put(104, 21, "%")
a.house(103, 108, F, 5, flames=(107,), roof_over=0)
a.put(110, 27, "t")
# rubble steps up to the hill
a.profile(113, [27, 27, 27, 26, 26, 26, 25, 25, 25, 24, 24, 24, 24], 30)
a.put(118, 25, "w")
a.put(120, 24, "&")
a.put(122, 23, "b")
a.ground(126, 148, 22, 30)
a.put(127, 21, "*")
a.put(134, 21, "w")
a.house(138, 143, 22, 3, flames=(139, 142))
a.put(146, 20, "+")
a.put(146, 21, "E")

# ---- band 0: the rooftops ----
a.rect(84, 84, 6, 15, "B")
a.house(61, 67, 16, 3)                            # houses standing in the street, their roofs up here
a.put(65, 11, "5")
a.plank(66, 67, 8)
a.put(67, 7, "6")
a.plank(69, 71, 5)
a.put(69, 4, "7")
a.put(70, 4, "H")
a.house(71, 76, 16, 4)
a.rect(72, 72, 10, 10, "B")                       # a chimney
a.put(74, 9, "v")
a.put(74, 10, "8")
a.put(82, 5, "9")
a.rect(86, 96, 13, 13, "M")
a.rect(86, 96, 14, 15, "B")
a.put(92, 12, "w")
a.put(93, 12, "!")
a.put(100, 12, "$")
a.plank(102, 105, 10)                             # a lookout over the street
a.rect(58, 59, 13, 15, "B")                       # chimneys on the way up
a.put(59, 12, "f")

# ---- band 2: the cellars ----
a.rect(50, 50, 31, 44, "B")
a.rect(109, 109, 31, 44, "B")
a.ground(50, 109, 43, 45)
a.ground(51, 65, 31, 33)
a.ground(69, 93, 31, 33)
a.ground(107, 108, 31, 33)
a.ground(75, 85, 34, 39)
a.ground(96, 99, 34, 36)
a.ground(92, 95, 38, 42)
a.plank(64, 70, 38)
a.rect(88, 88, 40, 42, "X")
a.put(72, 42, "w")
a.put(60, 42, "r")
a.put(91, 42, "t")

a.save("town", HEADER)
