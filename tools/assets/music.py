"""The tunes (audio/music) and the sound effects (audio/sfx)."""
from tools.assets.campaign import load_level

TUNES = ["title", "village", "forest", "cave", "mountain", "city", "ice", "keep", "boss", "ending", "final", "haven"]
CREDITS_TUNE = "title"                   # Kaela's theme
SFX_NAMES = ["slash", "slash_hit", "enemy_die", "player_hurt", "player_die", "jump", "land", "roll",
             "fire_cast", "ice_cast", "boss_telegraph", "boss_hit", "boss_die", "rock_slam", "wind_gust",
             "thunder", "shot_hit", "pickup", "card_advance"]          # order = SFX_* in game.h


def stage_music(camp):
    """Tune index for each stage: title tune on the title and cards, the region's
    tune in its level, the villages' own in them, the boss tune in arenas (the last has
    a tune of its own), the ending tune after the last level."""
    last_level = max(i for i, s in enumerate(camp["stages"]) if s["kind"] == "level")
    out = []
    for i, s in enumerate(camp["stages"]):
        if "inline" in s.get("reward", []):
            out.append(-1)                       # a mid-level card: the level's tune plays on
        elif s["kind"] == "credits":
            out.append(TUNES.index(CREDITS_TUNE))
        elif i > last_level:
            out.append(TUNES.index("ending"))
        elif s["kind"] == "level":
            name = camp["levels"][s["level"]]
            if name.startswith("arena"):
                out.append(TUNES.index("final" if i == last_level else "boss"))
            elif name.startswith("village_"):
                out.append(TUNES.index("haven"))
            else:
                m = load_level(name)[4]
                out.append(TUNES.index(m.get("theme", "forest")))
        else:
            out.append(TUNES.index("title"))
    return out


def pack_tune(raw):
    """A .mod's song as mod.c plays it: the number of positions, each position's four track numbers, then the tracks (a
    channel's 64 rows: notes, samples, effects, parameters), each different one once."""
    periods = [856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453, 428, 404, 381, 360, 339, 320, 302, 285, 269, 254,
               240, 226, 214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113]
    order, tracks = bytearray(), []
    for pat in raw[952:952 + raw[950]]:
        for c in range(4):
            planes = [bytearray(64) for _ in range(4)]
            for r in range(64):
                b = raw[1084 + pat * 1024 + r * 16 + c * 4:][:4]
                per = (b[0] & 15) << 8 | b[1]
                planes[0][r] = periods.index(per) + 1 if per else 0
                planes[1][r], planes[2][r], planes[3][r] = (b[0] & 0xF0) | (b[2] >> 4), b[2] & 15, b[3]
            t = b"".join(planes)
            if t not in tracks:
                tracks.append(t)
            order.append(tracks.index(t))
    assert len(tracks) <= 256
    return bytes([raw[950]]) + bytes(order) + b"".join(tracks)
