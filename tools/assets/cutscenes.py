#!/usr/bin/env python3
"""Cutscene pictures: art/cuts/<ID>.png (any size, as generated) -> game data.

Each story card shows a picture panel (Bobby's generated art) with a short caption under it. The panels are 320x160 on a
256-colour AGA screen: up to 239 colours, dithered, and the rest for the caption and its frame. They are packed as the
true-colour pictures they are cut from (tools/assets/pic.py), about 10 KB each, and the Amiga dithers them as it unpacks
them: all of them, and the world map, are in one file on the game's disk (a1200/src/cutscenes.inc.c).

  python3 tools/assets/cutscenes.py            converts every art/cuts/*.png, writes
      godot/shared/cuts/<ID>.png        the panel in 255 colours (Godot draws this: it has no disk to fit on)
      a1200/build/FB.pics               the Amiga file (below)
  python3 tools/assets/cutscenes.py --sheet out.png    also writes a contact sheet of every panel as the Amiga shows it
  python3 tools/assets/cutscenes.py --amiga DIR        only DIR/FB.pics (a1200/Makefile)

FB.pics: where each picture starts, and where the last one ends (a long each), in the order of picture_ids(); the pictures.

The card-to-panel table (CARD_CUTS) and the captions live here and are written into levels/campaign.json as each
card's "cut" and "caption".
"""
import argparse, json, os, struct, sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets import pic

SRC = os.path.join(ROOT, "art", "cuts")
GODOT = os.path.join(ROOT, "godot", "shared", "cuts")
BUILD = os.path.join(ROOT, "a1200", "build")
W, H = 320, 160
STEP = 271                      # how coarse the packing is (pic.py): as fine as the disk has room for
STEPS = {'T00': 190}           # and for pictures that show it more, or less
MAP_ID, MAP_SRC = "MAP", os.path.join(ROOT, "art", "map", "map_true.png")

# card text -> panel ID and caption (at most 4 lines of 38 characters; controls hints kept from the old cards)
CARD_CUTS = [
    ("Kaela grew up", "C01", ["Kaela grew up at the edge of the great", "forest, where the old elder taught", "her the sword.", "FIRE: next    DOWN + FIRE: skip"]),
    ("Then the armies", "C02", ["Then the armies of darkness came out", "of the north, and the town burned.", "LEFT/RIGHT run  UP jump  FIRE sword", "DOWN duck  DOWN + LEFT/RIGHT dodge"]),
    ("In the smoke", "C03", ['"Find the Fireblade, child. Only its', 'flame can stand against the dark."', "", "With a wooden sword, Kaela runs."]),
    ("The orc chief falls", "C04", ["The orc chief falls. Kaela slips out", "through the burning gate, into the", "great forest.", "Leap at a ledge and hold: climb."]),
    ("Hollow Oak", "C05", ["Hollow Oak. Bread and a warm fire", "with the woodcutters.", "", "The oldest tree has woken, they say."]),
    ("The old tree falls silent", "C06", ["The old tree falls silent. A wisp of", "light leads her to a cave.", "", "Hidden hearts make her stronger."]),
    ("A miners' camp", "C07", ["A miners' camp, deep underground.", "Hot soup, and a map of the lower", "tunnels, where something glows."]),
    ("Deep in the tunnels", "C08", ["The Fireblade! Its flame wakes in her", "blood. DOWN-FORWARD + FIRE: fireball.", "FORWARD, DOWN, DOWN-FORWARD + FIRE:", "a rising flame strike. Burns thorns."]),
    ("As she climbs out", "C09", ["As she leaves the depths, a voice", 'whispers: "Your sister Neve lives.', "Raised by the warlock, she carries", 'the Frostbite dagger."']),
    ("Village of Highcrag", "C10", ["Village of Highcrag. An old miner", "tells of a scroll the fire monks", "left up on the windy mountain path."]),
    ("A shepherds' hut", "C11", ["A shepherds' hut on the high pass.", "By the fire she studies the monks'", "scroll while the wind howls outside."]),
    ("Village of Ravensford", "C12", ["Village of Ravensford. Below the", "peaks lies the dark city, under a", "sky full of thunder."]),
    ("A hidden inn", "C13", ["A hidden inn on the city's edge.", "Rebels speak of the storm lord", "in the square."]),
    ("The storm breaks", "C14", ["The storm breaks. To the north", "stands the frozen tower, where her", "sister Neve waits."]),
    ("A frozen hermitage", "C15", ["A frozen hermitage.", '"Neve is near," says the old monk.', '"Do not hate her."']),
    ("Neve lies beaten", "C16", ["\"He lied to us both.\" Neve gives her", "the Frostbite. HOLD DOWN + FIRE: ice.", "Charged, push FORWARD, let go: a", "water wave. It puts out fire walls."]),
    ("A ruined chapel", "C17", ["A ruined chapel by the keep's walls.", "Fire and ice stir as one within her."]),
    ("The warlock falls", "C18", ["The warlock falls, and his dark", "tower crumbles. Earth, wind and", "thunder are free again."]),
    ("Fire, ice and water", "C19", ["Fire, ice and water answer her as", "one. Kaela brings the elements into", "harmony."]),
    ("On an old stone", "C21", ["The swordmaster's tome! HOLD FIRE", "until she glows, then let go: a", "WHIRLWIND CUT strikes all round her."]),
    ("High on the pass", "C22", ["The fire monks' scroll! Tap FORWARD", "twice: the FLAME DASH. It smashes", "cracked rock and burns through thorns."]),
    ("The sisters return", "C20", ["The sisters return home together,", "and build the town anew.", "", "The land lives in peace."]),
]
# panels shown after the card's own, on the same card (FIRE moves on through them)
EXTRA = {}
# the title screen: art/title/T01 (Kaela over the burning town) with the logo art/title/T02 (on black) laid over its sky
TITLE_ID, TITLE_CAPTION = "T00", ["", "PRESS FIRE", "", ""]
TITLE_SRC = os.path.join(ROOT, "art", "title")


def card_id(lines):
    text = " ".join(lines)
    for start, cid, cap in CARD_CUTS:
        if text.startswith(start):
            return cid, cap
    return None, None


def update_campaign():
    path = os.path.join(ROOT, "levels", "campaign.json")
    camp = json.load(open(path))
    for s in camp["stages"]:
        if s["kind"] not in ("card", "title"):
            continue
        if s["kind"] == "title" and os.path.exists(os.path.join(TITLE_SRC, "T01.png")):
            s["cut"], s["caption"] = [TITLE_ID], TITLE_CAPTION
            continue
        cid, cap = card_id(s.get("lines", []))
        if cid:
            s["cut"] = [cid] + EXTRA.get(cid, [])
            s["caption"] = cap
    with open(path, "w") as f:
        json.dump(camp, f, indent=1)
        f.write("\n")


def crop_panel(im):
    """Cut the picture to 2:1 and shrink it to 320x160. Generators like to add black letterbox bars: trim them first.
    A picture made at 2:1 has none, and a plain sky at its top must not be taken for one."""
    im = im.convert("RGB")
    w, h = im.size
    if w == 2 * h:
        im = im.resize((W, H), Image.LANCZOS)
        return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    g = im.convert("L")
    from PIL import ImageStat

    def flat(box):                      # a bar: one flat colour (the generator's letterbox, or the viewer's frame)
        st = ImageStat.Stat(g.crop(box))
        return st.stddev[0] < 9
    top, bot, left, right = 0, h, 0, w
    while top < h // 4 and flat((0, top, w, top + 1)):
        top += 1
    while bot > h * 3 // 4 and flat((0, bot - 1, w, bot)):
        bot -= 1
    while left < w // 6 and flat((left, top, left + 1, bot)):
        left += 1
    while right > w * 5 // 6 and flat((right - 1, top, right, bot)):
        right -= 1
    top, bot, left, right = top + 1, bot - 1, left + 1, right - 1   # and the soft edge next to it
    im = im.crop((left, top, right, bot))
    w, h = im.size
    if w > 2 * h:
        nw = 2 * h
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = w // 2
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    im = im.resize((W, H), Image.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))


def title_panel():
    """T01 cropped like a panel, the logo keyed off its black background and laid over the empty sky at the top"""
    im = crop_panel(Image.open(os.path.join(TITLE_SRC, "T01.png")))
    logo = Image.open(os.path.join(TITLE_SRC, "T02.png")).convert("RGB")
    a = logo.convert("L").point(lambda v: max(0, min(255, (v - 28) * 5)))
    box = a.point(lambda v: 255 if v > 40 else 0).getbbox()
    logo, a = logo.crop(box), a.crop(box)
    w = 184
    h = round(logo.size[1] * w / logo.size[0])
    logo, a = logo.resize((w, h), Image.LANCZOS), a.resize((w, h), Image.LANCZOS)
    im.paste(logo, (W - w - 8, 6), a)          # over the sky right of her
    return im


def picture_ids():
    """in the order of FB.pics (the cards' numbers in the game: amiga_levels.py)"""
    return [TITLE_ID] + [c[1] for c in CARD_CUTS] + [MAP_ID]


def picture(cid):
    if cid == MAP_ID:
        im = Image.open(MAP_SRC)
    else:
        im = title_panel() if cid == TITLE_ID else crop_panel(Image.open(os.path.join(SRC, cid + ".png")))
    return np.array(im.convert("RGB"))


def pictures():
    return [picture(cid) for cid in picture_ids()]


def packed(cid):
    return pic.encode(picture(cid), step=STEPS.get(cid, STEP))


def write_pics(outdir):
    """FB.pics; gives back the packed pictures"""
    pic.tools()                             # (compiled once, before the processes share it)
    with ProcessPoolExecutor() as ex:
        pics = [p + bytes(-len(p) % 2) for p in ex.map(packed, picture_ids())]
    at = [4 * (len(pics) + 1)]
    for p in pics:
        at.append(at[-1] + len(p))
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "FB.pics"), "wb") as f:
        f.write(struct.pack(f">{len(at)}I", *at) + b"".join(pics))
    print(f"FB.pics: {len(pics)} pictures, {at[-1]} bytes, the biggest {max(map(len, pics))}")
    assert max(map(len, pics)) <= 24 * 1024, "too big for PICS_BUF (a1200/src/cutscenes.inc.c)"
    return dict(zip(picture_ids(), pics))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet")
    ap.add_argument("--amiga")
    a = ap.parse_args()
    if a.amiga:
        write_pics(a.amiga)
        return
    update_campaign()
    pics = write_pics(BUILD)
    os.makedirs(GODOT, exist_ok=True)
    cuts = [cid for cid in pics if cid != MAP_ID]
    for cid in cuts:
        im = Image.fromarray(picture(cid))
        pal = im.quantize(255, method=Image.Quantize.MEDIANCUT, kmeans=4)
        im.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG).save(os.path.join(GODOT, cid + ".png"), optimize=True)
    if a.sheet:
        cols = 4
        rows = (len(cuts) + cols - 1) // cols
        sh = Image.new("RGB", (cols * (W + 4), rows * (H + 4)))
        for i, cid in enumerate(cuts):
            idx, pal, _screen = pic.show(pics[cid])
            sh.paste(Image.fromarray(pal[idx]), ((i % cols) * (W + 4), (i // cols) * (H + 4)))
        sh.save(a.sheet)


if __name__ == "__main__":
    main()
