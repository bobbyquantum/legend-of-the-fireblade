#!/usr/bin/env python3
"""The areas not drawn by a script of their own: each starts from its first map (areas/base/) and gets the
generic dressing pass (lib.dress): humps, stalactites/icicles under low ceilings, props.
python3 tools/levels/areas/dress_all.py"""

from lib import load, dress

AREAS = {
    "cave": dict(props="rr"),
    "forest_b": dict(stalactites=False, props="btbt"),
    "mountain": dict(stalactites=False, props="rtr"),
    "mountain_b": dict(stalactites=False, props="rt"),
    "ice": dict(props="r"),
    "ice_b": dict(props="r"),
}

for name, opts in AREAS.items():
    head, a = load(name, base=True)
    dress(a, name, **opts)
    a.save(name, head)
    print(name)
