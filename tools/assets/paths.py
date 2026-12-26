"""Where the sources are."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ART = os.path.join(ROOT, "art")
COMMON = os.path.join(ART, "common")
ART_MOBS = os.path.join(ART, "mobs")
TILES = os.path.join(ART, "tiles")
BACKDROPS = os.path.join(ART, "backdrops")
MAP_DIR = os.path.join(ART, "map")
AUDIO = os.path.join(ROOT, "audio")
LEVELS = os.path.join(ROOT, "levels")
ROOMS = os.path.join(LEVELS, "rooms")
