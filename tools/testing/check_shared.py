#!/usr/bin/env python3
"""Is godot/shared what the sources make now? It is committed, and must be made again after a change to the art, the sound or
the levels. This does that, and fails if anything in it was out of date (the new files stay: commit them). Pictures are
compared by what they show, since another version of Pillow packs them differently, and the music (.ogg) not at all.
"""
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHARED = os.path.join(ROOT, "godot", "shared")


def files(top):
    return {os.path.relpath(os.path.join(d, f), top) for d, _, fs in os.walk(top) for f in fs if not f.endswith(".ogg")}


def content(path):
    if path.endswith(".png"):
        with Image.open(path) as im:
            return im.size, im.mode, im.tobytes(), im.getpalette(), im.info.get("transparency")
    with open(path, "rb") as f:
        return f.read()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        old = os.path.join(tmp, "shared")
        shutil.copytree(SHARED, old)
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "assets", "build_assets.py"), "--godot"],
                       check=True, stdout=subprocess.DEVNULL)
        before, after = files(old), files(SHARED)
        stale = sorted(before ^ after | {f for f in before & after
                                         if content(os.path.join(old, f)) != content(os.path.join(SHARED, f))})
    if stale:
        sys.exit("godot/shared was out of date. It is made again now, commit it:\n  " + "\n  ".join(stale))
    print(f"godot/shared is up to date: {len(after)} files")


if __name__ == "__main__":
    main()
