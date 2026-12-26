#!/usr/bin/env python3
"""Convert the shared assets (Tiled maps, campaign, indexed PNGs, tunes) for every version. This is the command; the
modules beside it do the work.

  Amiga:  <outdir>/level_data.c   levels, collision, spawns, campaign stages,
                                  card text
          <outdir>/gfx_data.c     tile bitplanes, Kaela sprites, enemy, boss and
                                  shot bobs, font, theme palettes and skies
          <outdir>/...            the packed sounds and pictures that go on the disk
  Godot:  godot/shared/           copies of the PNGs, maps and campaign.json
  Checks: <outdir>/level_data.c   alone: all that the bots in tools/testing need

Usage: python3 tools/assets/build_assets.py [--amiga OUTDIR] [--godot] [--levels OUTDIR]
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.amiga_art import write_art
from tools.assets.amiga_audio import write_audio
from tools.assets.amiga_levels import write_levels
from tools.assets.campaign import load_campaign
from tools.assets.godot import build_godot


def build_amiga(outdir):
    os.makedirs(outdir, exist_ok=True)
    camp = load_campaign()
    used_gfx = write_levels(camp, outdir)
    write_art(camp, used_gfx, outdir)
    write_audio(outdir)
    print(f"amiga assets -> {os.path.relpath(outdir, ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--amiga")
    ap.add_argument("--godot", action="store_true")
    ap.add_argument("--levels", metavar="OUTDIR", help="only level_data.c, all that the bots in tools/testing need")
    a = ap.parse_args()
    if not a.amiga and not a.godot and not a.levels:
        ap.print_help()
        sys.exit(1)
    if a.levels:
        os.makedirs(a.levels, exist_ok=True)
        write_levels(load_campaign(), a.levels)
    if a.amiga:
        build_amiga(a.amiga)
    if a.godot:
        build_godot()
