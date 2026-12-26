#!/usr/bin/env python3
"""Mark every file under godot/shared/ as "keep" (not imported).

The game reads these files itself (FileAccess: PNG bytes, palette-indexed
images, Ogg, raw samples). Godot only ships the original of a file in an
exported build (Android APK) when its importer is "keep"; otherwise the
APK would hold only Godot's converted copy and the game would find no file.
Run after adding new files to godot/shared/ (the Android CI runs it too).
"""
import os
import sys

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "godot", "shared")
KEEP = '[remap]\n\nimporter="keep"\n'
IMPORTED = (".png", ".ogg", ".wav", ".svg", ".jpg", ".webp", ".mp3")
changed = 0
for d, _, files in os.walk(root):
    for f in files:
        if not f.lower().endswith(IMPORTED):
            continue
        p = os.path.join(d, f + ".import")
        old = open(p).read() if os.path.exists(p) else None
        if old != KEEP:
            with open(p, "w") as fh:
                fh.write(KEEP)
            changed += 1
print(f"{changed} import files set to keep", file=sys.stderr)
