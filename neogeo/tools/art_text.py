"""The fix layer (S ROM: 8x8 tiles in front of everything: text, the HUD, windows, the wipes) and the big lettering, which is
sprites. All of the letters' shapes are the game's own: the 8x13 font is art/common/font.png, the small one and the big
ones are written out here."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# ---- the S ROM ----
FIX_TEXT_TOP, FIX_TEXT_BOTTOM = 0x100, 0x180
FIX = dict(HEART_FULL=0x200, HEART_HALF=0x202, HEART_EMPTY=0x204,       # 8x16: this tile, and the next under it
           LIFE=0x220,                                                  # her head, 8x16 too
           BAR_LEFT=0x206, BAR_RIGHT=0x207, BAR_FILL=0x208,             # BAR_FILL + 0..8 px
           ICON_FIRE=0x214, ICON_ICE=0x218, ICON_SKULL=0x21c, ICON_GOLD=0x224, ICON_HEART=0x228,
           ICON_HEART_EMPTY=0x22c, ICON_HEART_HALF=0x230, ICON_WATER=0x234, ICON_CREDIT=0x238,   # top left, top right, bottom left, bottom right
           BOX_TL=0x240, BOX_T=0x241, BOX_TR=0x242, BOX_L=0x243, BOX_FILL=0x244, BOX_R=0x245, BOX_BL=0x246, BOX_B=0x247,
           BOX_BR=0x248, RULE=0x249, ARROW=0x24a,
           SOLID=0x250,                                                 # SOLID + 1..15: that colour all over
           WIPE=0x260)                                                  # WIPE + 0..15: clear .. black
FIX_NOTES = dict(HEART_FULL="8x16: this tile, and the next one under it", BAR_FILL="+ 0..8 px filled", LIFE="8x16: her head (pal NPAL_ICONS)",
                 ICON_FIRE="icons are 16x16: top left, top right, bottom left, bottom right", SOLID="+ 1..15: that colour all over",
                 WIPE="+ 0..15: clear .. all black (growing diamonds; pal NPAL_WIPE)")
FIX_PALS = ["WHITE", "GOLD", "RED", "GREY", "HEARTS", "MAGIC", "BOSS", "ICONS", "BOX", "WIPE", "ICE", "GREEN", "FIRE", "BLUE", "SPARE", "SPARE2"]


def fix_encode(t):
    t = np.asarray(t, np.uint8).reshape(8, 8)
    return b"".join((t[:, x] | t[:, x + 1] << 4).tobytes() for x in (4, 6, 0, 2))


def fix_decode(rom, n):
    t = np.zeros((8, 8), np.uint8)
    for k, x in enumerate((4, 6, 0, 2)):
        d = np.frombuffer(rom, np.uint8, 8, n * 32 + k * 8)
        t[:, x], t[:, x + 1] = d & 15, d >> 4
    return t


# five columns a letter, bit 0 the top
SMALL = """0000000000 00005F0000 0007000700 147F147F14 242A7F2A12 2313086462 3649562050 0005030000 001C224100 0041221C00
14083E0814 08083E0808 0050300000 0808080808 0060600000 2010080402
3E5149453E 00427F4000 4261514946 2141454B31 1814127F10 2745454539 3C4A494930 0171090503 3649494936 064949291E
0036360000 0056360000 0814224100 1414141414 0041221408 0201510906 324979413E
7E1111117E 7F49494936 3E41414122 7F4141221C 7F49494941 7F09090901 3E4149497A 7F0808087F 00417F4100 2040413F01 7F08142241 7F40404040
7F020C027F 7F0408107F 3E4141413E 7F09090906 3E4151215E 7F09192946 4649494931 01017F0101 3F4040403F 1F2040201F 3F4038403F 6314081463
0708700807 6151494543 007F414100 0204081020 0041417F00 0402010204 4040404040 0001020400
2054545478 7F48444438 3844444420 384444487F 3854545418 087E090102 0C5252523E 7F08040478 00447D4000 2040443D00 7F10284400 00417F4000
7C04180478 7C08040478 3844444438 7C14141408 081414187C 7C08040408 4854545420 043F444020 3C4040207C 1C2040201C 3C4030403C 4428102844
0C5050503C 4464544C44 0008364100 00007F0000 0041360800 0201020402"""


def small_font():
    h = "".join(SMALL.split())
    d = bytes.fromhex(h)
    assert len(d) == 95 * 5, len(d)
    out = {}
    for c in range(95):
        a = np.zeros((8, 8), np.uint8)
        for x in range(5):
            for y in range(7):
                if d[c * 5 + x] >> y & 1:
                    a[y, x] = 1
        bold = a.copy()
        bold[:, 1:] |= a[:, :-1]
        out[c + 32] = shadow(bold)
    return out


def shadow(a):
    """colour 1 with a shadow in 2, right of it and under it"""
    b = np.zeros_like(a)
    on = a > 0
    for dy, dx in ((0, 1), (1, 0), (1, 1)):
        s = np.zeros_like(on)
        s[dy:, dx:] = on[:on.shape[0] - dy, :on.shape[1] - dx]
        b[s] = 2
    b[on] = 1
    return b


HEART = """
.KKK.KKK
KRRRKRRR
KRWWRRRD
KRWRRRRD
KRRRRRRD
.KRRRRDK
..KRRDK.
...KDK..
....K..."""

GOLD = """
................
................
.....KKKKKK.....
....KYYWWYYK....
...KYYWYYYYOK...
..KYYWYKKYYOOK..
..KYWYKYYOYOOK..
..KYYYKYYYYOOK..
..KYYYKYKKYOOK..
..KYYYKYYKOOOK..
..KYYOYKKYOOBK..
...KYOOOOOOBK...
....KOOOOOBK....
.....KKKKKK.....
................
................"""

def ascii_art(s, key):
    return np.array([[0 if c == "." else key[c] for c in r] for r in s.strip("\n").split("\n")], np.uint8)


def big_font(root):
    """The 8x13 font as tiles: {tile: pixels}, each letter's upper and lower half."""
    out = {}
    fnt = np.array(Image.open(root + "/art/common/font.png"))
    for c in range(95):
        a = np.zeros((16, 8), np.uint8)
        a[1:14] = fnt[:, c * 8:c * 8 + 8] > 0
        a = shadow(a)
        out[FIX_TEXT_TOP + 32 + c], out[FIX_TEXT_BOTTOM + 32 + c] = a[:8], a[8:]
    return out


def outline(a, k):
    """the shape with colour k all round it"""
    b = a.copy()
    on = a > 0
    e = np.zeros_like(on)
    e[1:] |= on[:-1]; e[:-1] |= on[1:]; e[:, 1:] |= on[:, :-1]; e[:, :-1] |= on[:, 1:]
    b[e & ~on] = k
    return b


def halves(n, a):
    """an 8x16 picture as tiles n and n + 1"""
    return {n: a[:8], n + 1: a[8:]}


def quarters(n, a):
    """a 16x16 picture as tiles n to n + 3"""
    a = np.asarray(a, np.uint8)
    return {n + k: a[y:y + 8, x:x + 8] for k, (y, x) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8)))}


def hud_icons(root):
    """The icons, from the Amiga's HUD and two drawn here: ({tile: pixels}, their 16 colours)."""
    hud = Image.open(root + "/art/hud/hud.png")
    pal = [tuple(hud.getpalette()[i * 3:i * 3 + 3]) for i in range(16)]
    ha = np.array(hud)
    dark = min(range(1, 16), key=lambda i: sum(pal[i]))

    def near(*c):
        return min(range(1, 16), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], c)))

    def cell(x, y, h=16):
        c = np.zeros((16, 16), np.uint8)
        c[:h] = ha[y:y + h, x:x + 16]
        return outline(c, dark)
    full, empty = cell(0, 16), cell(16, 16)
    half = empty.copy()
    xs = np.nonzero(full.any(0))[0]
    mid = int(xs[0] + xs[-1] + 1) // 2
    half[:, :mid] = full[:, :mid]
    gold = ascii_art(GOLD, dict(K=dark, Y=near(244, 203, 99), O=near(253, 198, 21), B=near(168, 116, 28), W=near(230, 206, 172)))
    icons = {"ICON_FIRE": cell(112, 0, 14), "ICON_ICE": cell(112, 16, 14), "ICON_SKULL": cell(200, 0, 14),
             "ICON_HEART": full, "ICON_HEART_EMPTY": empty, "ICON_HEART_HALF": half, "ICON_GOLD": gold, "ICON_CREDIT": gold,
             "ICON_WATER": outline(water_drop(near(87, 186, 234), near(13, 89, 177), near(230, 206, 172)), dark)}
    head = np.zeros((16, 8), np.uint8)
    head[1:15] = ha[17:31, 32:40]
    out = halves(FIX["LIFE"], head)
    for name, a in icons.items():
        out |= quarters(FIX[name], a)
    return out, pal


def water_drop(light, dark, glint):
    yy, xx = np.mgrid[0:16, 0:16]
    r = np.where(yy < 9, (yy - 1) * 0.55, np.sqrt(np.clip(25 - (yy - 9.0) ** 2, 0, None)))
    inside = (np.abs(xx - 7.5) < r) & (yy > 1) & (yy < 14)
    w = np.zeros((16, 16), np.uint8)
    w[inside] = light
    w[inside & ((xx > 9) | (yy > 11))] = dark
    w[8:11, 5] = glint
    return w


def hearts():
    """The HUD's hearts, 8x16: colours 1-4 a full one's, 5-7 what they turn to in an empty one."""
    full = np.zeros((16, 8), np.uint8)
    full[3:12] = ascii_art(HEART, dict(K=1, R=2, W=3, D=4))
    empty = np.where(full == 2, 5, np.where(full == 3, 6, np.where(full == 4, 7, full)))
    half = np.where(np.arange(8)[None] < 5, full, empty)
    return halves(FIX["HEART_FULL"], full) | halves(FIX["HEART_EMPTY"], empty) | halves(FIX["HEART_HALF"], half)


def bars():
    """The magic and boss bars: 1 the frame's light, 2 its dark, 3-5 the fill from the top down, 6-7 empty."""
    prof, empty = [0, 1, 3, 4, 4, 5, 2, 0], [0, 1, 7, 6, 6, 6, 2, 0]
    cap = np.zeros((8, 8), np.uint8)
    cap[1:7, 6:8] = [[2, 1], [1, 1], [1, 2], [1, 2], [1, 2], [2, 2]]
    out = {FIX["BAR_LEFT"]: cap, FIX["BAR_RIGHT"]: cap[:, ::-1]}
    for k in range(9):
        a = np.zeros((8, 8), np.uint8)
        for y in range(8):
            a[y, :k], a[y, k:] = prof[y], empty[y]
        if 0 < k < 8:
            a[2:6, k - 1] = 3
        out[FIX["BAR_FILL"] + k] = a
    return out


def window():
    """A window's frame: 1 light gold, 2 gold, 3 dark gold, 4 the outer line, 5 the inside, 6 the inside's shadow."""
    edge = np.array([4, 2, 1, 3, 6, 5, 5, 5], np.uint8)        # the top and left ones, from the outside in...
    low = np.array([4, 3, 2, 3, 5, 5, 5, 5], np.uint8)         # ...and the right and bottom ones
    yy, xx = np.mgrid[0:8, 0:8]
    tl, br = edge[np.minimum(xx, yy)], low[np.minimum(xx, yy)]  # (br: as if it were a top left one)
    tl[0, 0] = br[0, 0] = 0
    tl[2:4, 2:4], br[2:4, 2:4] = 1, 2
    top, bottom = np.repeat(edge[:, None], 8, 1), np.repeat(low[:, None], 8, 1)
    tr = np.where(7 - xx <= yy, low[7 - xx], tl[:, ::-1])
    tr[2:4, 4:6] = 1
    tr[0, 7] = 0
    return {FIX[name]: a for name, a in (
        ("BOX_TL", tl), ("BOX_T", top), ("BOX_TR", tr), ("BOX_L", top.T), ("BOX_FILL", np.full((8, 8), 5)),
        ("BOX_R", bottom.T[:, ::-1]), ("BOX_BL", tr.T), ("BOX_B", bottom[::-1]), ("BOX_BR", br[::-1, ::-1]))}


def menu_marks():
    """The menus' rule and arrow."""
    rule, arrow = np.zeros((8, 8), np.uint8), np.zeros((8, 8), np.uint8)
    rule[3], rule[4] = 1, 3
    for y in range(7):
        arrow[y, 1:1 + (min(y, 6 - y) + 1) * 3 // 2] = 1
    return {FIX["RULE"]: rule, FIX["ARROW"]: shadow(arrow)}


def wipe():
    """The screen wipe's diamonds, from nothing to all black."""
    yy, xx = np.mgrid[0:8, 0:8]
    rank = np.argsort(np.argsort((np.abs(xx - 3.5) + np.abs(yy - 3.5)).ravel() + np.arange(64) * 1e-3)).reshape(8, 8)
    return {FIX["WIPE"] + k: rank < round(64 * k / 15) for k in range(16)}


def fix_palettes(icons):
    """The 16 palettes, as FIX_PALS names them; icons: the HUD's."""
    def text(a, b=(16, 8, 16)):
        return [(0, 0, 0), a, b]

    def bar(*fill):
        return [(0, 0, 0), (244, 203, 99), (90, 51, 17), *fill, (38, 30, 36), (20, 14, 20)]
    white = text((255, 255, 255))
    pals = dict(
        WHITE=white, GOLD=text((255, 206, 60)), RED=text((255, 72, 40)), GREY=text((150, 150, 164)),
        HEARTS=[(0, 0, 0), (24, 6, 10), (232, 28, 24), (255, 214, 200), (150, 8, 20), (64, 58, 68), (104, 98, 108), (44, 40, 50)],
        MAGIC=bar((255, 236, 150), (250, 140, 24), (196, 52, 8)), BOSS=bar((255, 150, 120), (222, 32, 24), (126, 8, 20)),
        ICONS=icons, BOX=[(0, 0, 0), (255, 226, 130), (208, 144, 48), (110, 62, 20), (12, 6, 10), (24, 14, 30), (14, 8, 18)],
        WIPE=[(0, 0, 0), (0, 0, 0)], ICE=text((140, 220, 255)), GREEN=text((130, 240, 110)),
        FIRE=text((255, 150, 40), (70, 8, 0)), BLUE=text((90, 140, 255)), SPARE=white, SPARE2=white)
    # (what a palette doesn't use is black in the first three, white in the others)
    return [pals[n] + [(255, 255, 255) if i >= 3 else (0, 0, 0)] * (16 - len(pals[n])) for i, n in enumerate(FIX_PALS)]


def srom(root):
    """(128 KB, 16 palettes of 16 RGB)"""
    icons, icon_colours = hud_icons(root)
    solid = {FIX["SOLID"] + c: np.full((8, 8), c) for c in range(1, 16)}
    tiles = big_font(root) | small_font() | icons | hearts() | bars() | window() | menu_marks() | solid | wipe()
    out = bytearray(128 * 1024)
    for n, t in tiles.items():
        out[n * 32:n * 32 + 32] = fix_encode(t)
    return bytes(out), fix_palettes(icon_colours)


# ---- big lettering ----
# strokes on a grid 4 wide, 6 high: "x y x y ..", one stroke to a comma
GLYPH = {
    "A": "0 6 2 0 4 6,.9 4 3.1 4", "B": "0 0 0 6 3 6 4 5 4 4 3 3 0 3,0 0 3 0 3.7 .8 3.7 2.2 3 3", "C": "4 1.2 3 0 1 0 0 1 0 5 1 6 3 6 4 4.8",
    "D": "0 0 0 6 2.6 6 4 4.6 4 1.4 2.6 0 0 0", "E": "4 0 0 0 0 6 4 6,0 3 3 3", "F": "4 0 0 0 0 6,0 3 3 3",
    "G": "4 1.2 3 0 1 0 0 1 0 5 1 6 3 6 4 5 4 3.2 2.4 3.2", "H": "0 0 0 6,4 0 4 6,0 3 4 3", "I": "2 0 2 6,1 0 3 0,1 6 3 6",
    "J": "3.6 0 3.6 5 2.8 6 1 6 0 5", "K": "0 0 0 6,4 0 0 3.4,1.4 2.4 4 6", "L": "0 0 0 6 4 6", "M": "0 6 0 0 2 3 4 0 4 6",
    "N": "0 6 0 0 4 6 4 0", "O": "1 0 3 0 4 1 4 5 3 6 1 6 0 5 0 1 1 0", "P": "0 6 0 0 3 0 4 1 4 2.4 3 3.4 0 3.4",
    "Q": "1 0 3 0 4 1 4 5 3 6 1 6 0 5 0 1 1 0,2.6 4.2 4.2 6.4", "R": "0 6 0 0 3 0 4 1 4 2.2 3 3.2 0 3.2,2 3.2 4 6",
    "S": "4 1 3 0 1 0 0 1 0 2.2 1 3 3 3 4 3.8 4 5 3 6 1 6 0 5", "T": "0 0 4 0,2 0 2 6", "U": "0 0 0 5 1 6 3 6 4 5 4 0", "V": "0 0 2 6 4 0",
    "W": "0 0 .8 6 2 3 3.2 6 4 0", "X": "0 0 4 6,4 0 0 6", "Y": "0 0 2 3 4 0,2 3 2 6", "Z": "0 0 4 0 0 6 4 6",
    "0": "1 0 3 0 4 1 4 5 3 6 1 6 0 5 0 1 1 0", "1": ".8 1.2 2.2 0 2.2 6,.8 6 3.6 6", "2": "0 1.2 1 0 3 0 4 1 4 2.2 0 6 4 6",
    "3": "0 .8 1 0 3 0 4 1 4 2.2 3.2 2.9 1.6 2.9,3.2 2.9 4 3.8 4 5 3 6 1 6 0 5.2", "4": "3 6 3 0 0 4.2 4.2 4.2", "5": "4 0 .4 0 .2 2.7 3 2.5 4 3.5 4 5 3 6 1 6 0 5.2",
    "6": "3.8 .6 3 0 1.2 0 0 1.4 0 5 1 6 3 6 4 5 4 3.6 3 2.7 1 2.7 0 3.6", "7": "0 0 4 0 1.6 6", "8": "1 0 3 0 3.8 .9 3.8 2 3 2.9 1 2.9 .2 2 .2 .9 1 0,1 2.9 3 2.9 4 3.9 4 5 3 6 1 6 0 5 0 3.9 1 2.9",
    "9": "4 2.4 3 3.3 1 3.3 0 2.4 0 1 1 0 3 0 4 1 4 4.6 2.8 6 1 6 .2 5.4", "!": "2 0 2 3.9,2 5.8 2 6", "?": "0 1 1 0 3 0 4 1 4 2.2 2 3.4 2 4.1,2 5.8 2 6",
    ".": "2 5.8 2 6", "-": "1 3 3 3", "'": "2 0 2 1.4", ",": "2 5.6 1.4 6.8", ":": "2 1.6 2 1.8,2 4.6 2 4.8"}
SS = 6


def letter_mask(ch, w, h, thick):
    """coverage 0..1 (h x w) of a letter filling the cell but for the outline's 2 px"""
    im = Image.new("L", (w * SS, h * SS), 0)
    d = ImageDraw.Draw(im)
    m = 2 * SS + thick * SS / 2
    sx, sy = (w * SS - 2 * m) / 4, (h * SS - 2 * m) / 6
    r = thick * SS / 2
    for st in GLYPH[ch].split(","):
        v = [float(t) for t in st.split()]
        pts = [(m + v[i] * sx, m + v[i + 1] * sy) for i in range(0, len(v), 2)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) / 2))
            for i in range(n + 1):                              # a broad nib held square: full uprights, finer bars
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                q = r * 0.72
                d.polygon([(x - r, y - q * .55), (x - r * .6, y - q), (x + r, y - q * .8), (x + r, y + q * .55), (x + r * .6, y + q), (x - r, y + q * .8)], fill=255)
    return np.asarray(im.resize((w, h), Image.BOX), float) / 255


def fiery(mask):
    """bevelled hot metal: (rgb, alpha) with a dark outline and a red one round it"""
    h, w = mask.shape
    on = mask > 0.5

    def grow(a):
        p = np.pad(a, 1)
        return p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    depth = np.zeros((h, w))
    a = on.copy()
    for k in range(1, 6):
        depth[a] = k
        a = ~grow(~a)
    im = Image.fromarray((np.clip(depth / 4, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    z = np.asarray(im, float) / 255 * 4
    gy, gx = np.gradient(z)
    light = np.clip(-(gx * 0.6 + gy * 1.0) * 0.9, -1, 1)
    t = np.mgrid[0:h, 0:w][0] / max(h - 1, 1)
    stops = [(0, (255, 250, 190)), (.35, (255, 208, 64)), (.52, (250, 132, 20)), (.56, (255, 190, 60)), (.8, (226, 60, 10)), (1, (132, 14, 10))]
    rgb = np.stack([np.interp(t, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], -1)
    l = light[..., None]
    rgb = np.where(l > 0, rgb + (np.array([255, 255, 235]) - rgb) * l * 0.9, rgb * (1 + l * 0.62))
    o1 = grow(on)
    o2 = grow(o1)
    out = np.zeros((h, w, 3))
    out[o2] = (150, 20, 6)
    out[o1] = (28, 4, 6)
    out[on] = np.clip(rgb[on], 0, 255)
    return out, o2


def word(text, w, h, thick):
    """a line of letters, each in a w-wide cell, laid a little over one another"""
    step = w - 2
    W = step * len(text) + 4
    m = np.zeros((h, W))
    x = 0
    for ch in text:
        if ch != " ":
            narrow = ch in "I1!'.:"
            c = letter_mask(ch, w, h, thick)
            if narrow:
                cut = w // 5
                m[:, x:x + w - 2 * cut] = np.maximum(m[:, x:x + w - 2 * cut], c[:, cut:w - cut])
                x += step - 2 * cut
                continue
            m[:, x:x + w] = np.maximum(m[:, x:x + w], c[:, :W - x])
            x += step
        else:
            x += step // 2
    return m[:, :x + 4]
