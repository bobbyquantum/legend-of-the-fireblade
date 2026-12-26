#!/usr/bin/env python3
"""The Neo Geo version's sound: the Z80 program and the sample ROMs, from the same modules and effects as the Amiga's.

    python3 neogeo/tools/build_sound.py neogeo/build      writes m1.bin, v1.bin, v2.bin, sound.h

The YM2610 has no way to play a module's four channels as they are, so each tune is played here, note for note as the
game's own player does it (tools/audio/modplay.py), and streamed as a recording:

  - its middle, (left + right) / 2, on ADPCM-B at about 37 kHz (v2.bin, 16 MB);
  - its sides, (left - right) / 2, on two ADPCM-A channels at 18.5 kHz, one of them upside down: left = middle + sides,
    right = middle - sides (v1.bin: the first 8 MB, and the same with every nibble's sign bit turned in the second);
  - the sound effects, from their 44.1 kHz sources, in what is left of v1.bin.

A tune is in one or two parts: what is played once, then what goes round. Each part starts from the chip's state after a
key on, at a moment when next to nothing sounds. The loop's length is that of the module's, to a few millionths.
The driver is neogeo/sound/driver.s. Encoded tunes are kept in OUT/cache, by what they are made from.
"""
import ctypes
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.assets.music import SFX_NAMES, TUNES
from tools.audio import modplay
from tools.audio import to_amiga
import snd_extra

EXTRA = ["coin", "tick", "start", "timeup", "blip"]         # commands 0x60 on
# the least important first, as sfx_priority in a1200/src/sound.inc.c; the arcade's own go before everything
PRIORITY = ["land", "jump", "slash", "roll", "card_advance", "ice_cast", "fire_cast", "slash_hit", "shot_hit",
            "enemy_die", "boss_hit", "boss_telegraph", "wind_gust", "rock_slam", "thunder", "pickup", "player_hurt",
            "boss_die", "player_die"] + ["blip", "tick", "start", "timeup", "coin"]

CHIP = 8000000
RATE_A = CHIP / 432                     # ADPCM-A
RATE_B0 = CHIP / 144                    # ADPCM-B's, with a delta-N of 65536
RATE_B = 37000                          # about; each tune's own is a hair off it
GRID = 512                              # samples in the 256 bytes that addresses count in
OVER_B, OVER_A = 8, 16                  # the waveform is made this much finer
MIDDLE = 0.45                           # of channels 0 + 3 and 1 + 2: modplay.render's mix, 80:20 and x 0.9
SIDES = 0.27
SFX_GAIN = 0.262                        # an effect at full level, on each side: as loud as its Paula channel was there
FULL_B = 30000                          # the loudest tune's peak on ADPCM-B
GAIN_B = 0.5 * 255 / 256                # what the chip makes of a unit of each at full volume (checked in MAME)
GAIN_A = 7.5
LEVEL_B = 230                           # the middle's volume register
LEVEL_A = 25                            # the sides' (0-31, 0.75 dB each)
LEVEL_SFX = 25
SPREAD = 0.0008                         # lowpass
SHAPE_B, SHAPE_A = 0.0, 0.0             # how much more a treble error counts (snd_dsp.c encode)
SEARCH = 1.2                            # seconds after the first moment that will do to look for a quiet one
GAP_A = 5                               # samples of the sides that go by between one piece and the next
LATE_A = 0.0000184                      # seconds the sides start after the middle (driver.s in_step; measured in MAME)
FADE_STEPS = 36                         # of 27.4 ms
BANK = 1 << 20                          # an ADPCM-A sample may not cross one


def gain_a(level):                      # the chip's own steps, near enough 0.75 dB
    v = 31 - level
    return GAIN_A * (15 - (v & 7)) / 15 / 2 ** (v >> 3)


# ---- the C part ----
def dsp(out):
    src = os.path.join(HERE, "snd_dsp.c")
    so = os.path.join(out, "snd_dsp.so")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.check_call(["gcc", "-O3", "-shared", "-fPIC", "-o", so, src, "-lm"])
    return ctypes.CDLL(so)


def ptr(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def lowpass(over, rate, cut, stop, droop):
    """A filter for `over` times `rate`: flat to `cut` Hz, nothing from `stop`; `droop` (a function of Hz) made up for.
    It also spreads the frequencies over SPREAD seconds, the low ones first: nobody hears that, but the steep edges of the
    square leads, which ADPCM's step can't keep up with, become short sweeps: up to 10 dB less noise."""
    fs = over * rate
    n = 1 << 15
    f = np.fft.rfftfreq(n, 1 / fs)
    g = np.clip((stop - f) / (stop - cut), 0, 1)
    g = g * g * (3 - 2 * g) / droop(np.minimum(f, stop))
    late = SPREAD * (np.minimum(f, 13000) / 13000 - 0.5)
    turn = -2 * np.pi * np.cumsum(late) * f[1]
    h = np.roll(np.fft.irfft(g * np.exp(1j * (turn - turn[0]))), n // 2)
    half = int(0.0024 * fs)
    t = np.abs(np.arange(-half, half + 1)) / fs
    h = h[n // 2 - half:n // 2 + half + 1] * (0.5 + 0.5 * np.cos(np.pi * np.clip((t - 0.0012) / 0.0012, 0, 1)))
    return h.astype(np.float32)


def filter_b(rate):                     # the chip draws straight lines between ADPCM-B's samples
    return lowpass(OVER_B, rate, 13000, 15500, lambda f: np.maximum(np.sinc(f / rate) ** 2, 0.55))


def filter_a():
    return lowpass(OVER_A, RATE_A, 8300, 9200, lambda f: np.sinc(f / RATE_A))


# ---- a tune ----
def song(name):
    """The tune's ticks over its first two times round, the tick its loop can start at, and the loop's ticks."""
    data = open(os.path.join(ROOT, "audio", "music", name + ".mod"), "rb").read()
    once, smp = modplay.play(data)
    n = len(once)
    k = int(round(modplay.loop_start(data) * 50))
    fr, _ = modplay.play(data, loops=True, max_ticks=n + 2 * (n - k) + 400)
    heard, on = [], [None] * 4              # as fr, but for what isn't heard: volume 0, or a sample that is over
    for r in fr:
        row = []
        for c, (s, per, vol, struck) in enumerate(r):
            if struck and s and smp[s][2]:
                on[c] = [s, 0.0]
            sounds = vol and on[c] and (smp[on[c][0]][5] > 1 or on[c][1] < smp[on[c][0]][2] * 2)
            if on[c]:
                on[c][1] += modplay.PAULA / 50 / per
            row.append((s, per, vol, struck) if sounds else (0, 0, 0, 0))
        heard.append(tuple(row))
    best = None
    for q in range(n - k - 3, n - k + 4):   # (the player may take a tick more or less the second time)
        bad = [i for i in range(k, n) if heard[i] != heard[i + q]]
        if best is None or len(bad) < best[0]:
            best = (len(bad), q, bad[-1] + 1 if bad else k)
    q, at = best[1], best[2]
    # from there on, what is heard is the same each time once every channel has struck a note anew, or is silent
    first = at
    for c in range(4):
        i = at
        while heard[i][c][2] and not heard[i][c][3]:
            i += 1
        first = max(first, i)
    return fr, smp, first, q


def quiet(x, rate, a, b, w):
    """Where in seconds a..b of x (rate) the least sounds over w seconds round it."""
    i0, i1, h = int(a * rate), int(b * rate), max(1, int(w * rate))
    e = np.concatenate([[0], np.cumsum(x.astype(float) ** 2)])
    i = np.arange(max(i0, h), i1 + 1)
    if not len(i):
        return a
    near = x[i].astype(float) ** 2 + x[i - 1].astype(float) ** 2
    return float(i[(near + (e[i + h] - e[i - h]) / (2 * h)).argmin()] / rate)


def encode(lib, x, kind_a, shape):
    n = len(x)
    nib, dec = np.zeros(n, np.uint8), np.zeros(n, np.int16)
    x = np.ascontiguousarray(x, np.float32)
    lib.encode(ptr(x), ctypes.c_int64(n), kind_a, ctypes.c_double(shape), ptr(nib), ptr(dec))
    return nib, dec


def pack(nib):
    return (nib[0::2] << 4 | nib[1::2]).astype(np.uint8)


def snr(x, dec):
    return 10 * np.log10((x.astype(float) ** 2).sum() / max(1e-9, ((x - dec) ** 2.0).sum()))


def waves(lib, fr, smp, seconds, rate, over, scale=1.0):
    """(a, b): channels 0 + 3 and 1 + 2 at over * rate samples a second; scale: the tune's own time is this much longer."""
    per_tick = over * rate / 50 * scale
    f = np.array(fr, np.int32).reshape(-1)
    data = np.concatenate([smp[i][1] for i in range(1, 32)])
    table, off = np.zeros((32, 4), np.int32), 0
    for i in range(1, 32):
        _, d, ln, _, rep, rl = smp[i]
        table[i] = off, ln * 2, rep * 2, rl * 2 if rl > 1 else 0
        off += len(d)
    n = int(seconds * rate * over)
    a, b = np.zeros(n, np.float32), np.zeros(n, np.float32)
    lib.paula(ptr(f), len(fr), ptr(table), ptr(data), ctypes.c_double(per_tick), ctypes.c_double(modplay.PAULA / 50),
              ctypes.c_int64(n), ptr(a), ptr(b))
    return a, b


def decimate(lib, x, h, at, over, n):
    out = np.zeros(n, np.float32)
    lib.decimate(ptr(x), ctypes.c_int64(len(x)), ptr(h), len(h), ctypes.c_int64(int(round(at))), over, ptr(out),
                 ctypes.c_int64(n))
    return out


def plan(args):
    """Where a tune's parts are, and its peaks."""
    name, out = args
    lib = dsp(out)
    fr, smp, first, q = song(name)
    a, b = waves(lib, fr, smp, first / 50 + SEARCH + 1, 11025, 2)
    m, s = (a + b), (a - b)
    x = quiet(np.abs(m) + 0.6 * np.abs(s), 22050, first / 50, first / 50 + SEARCH, 0.0012) if first else 0.0
    # ADPCM-B's rate: near RATE_B, such that the loop is a whole number of GRIDs
    best = min((abs(round(q / 50 * r / GRID) * GRID / (q / 50 * r) - 1) + abs(r / RATE_B - 1) * 1e-4, dn)
               for dn in range(int(RATE_B * 0.99 / RATE_B0 * 65536), int(RATE_B * 1.01 / RATE_B0 * 65536))
               for r in [dn * RATE_B0 / 65536])
    return {"name": name, "first": first, "ticks": q, "x": x, "dn": best[1]}


def render(args):
    """One tune, encoded: {parts: [B samples, A samples]...}"""
    p, out, peak_b, peak_a, cuts = args
    lib = dsp(out)
    fr, smp, _, q = song(p["name"])
    rate = p["dn"] * RATE_B0 / 65536
    loop_b = int(round(q / 50 * rate / GRID)) * GRID
    scale = loop_b / (q / 50 * rate)                    # the tune's time in the chip's: a few millionths off 1
    x = p["x"] * scale
    total = x + loop_b / rate + 0.2
    a, b = waves(lib, fr, smp, total, rate, OVER_B, scale)
    mid = (a + b) * MIDDLE
    a, b = waves(lib, fr, smp, total, RATE_A, OVER_A, scale)
    sid = (a - b) * SIDES
    hb, ha = filter_b(rate), filter_a()
    intro = int(np.ceil(x * rate / GRID)) * GRID if x > 0 else 0
    parts = []
    for part in ([0] if intro else []) + [1]:
        n = loop_b if part else intro
        t0 = x if part else x - intro / rate            # the time of the part's first sample
        u = decimate(lib, mid, hb, t0 * rate * OVER_B, OVER_B, n)
        res = {"b": u * (FULL_B / peak_b)}
        # the sides: up to where the middle ends and a little more, in pieces cut at `cuts` (samples of the part)
        at, pieces = 0, []
        for k, m in enumerate(cuts[part] if cuts else [int(np.ceil((n / rate + 0.004) * RATE_A / GRID)) * GRID]):
            v = decimate(lib, sid, ha, (t0 + LATE_A + at / RATE_A) * RATE_A * OVER_A, OVER_A, m)
            pieces.append(v)
            at += m + GAP_A
        res["a"] = pieces
        parts.append((part, res))
    if not peak_a:
        return max(np.abs(r["b"]).max() for _, r in parts) * peak_b / FULL_B, max(np.abs(v).max() for _, r in parts for v in r["a"]), \
            {part: r["a"][0].astype(np.float16) for part, r in parts}, {part: len(r["b"]) for part, r in parts}
    made = {}
    for part, r in parts:
        nib, dec = encode(lib, r["b"], 0, SHAPE_B)
        made[f"b{part}"] = pack(nib)
        made[f"snr_b{part}"] = np.array([snr(r["b"], dec), len(nib)])
        for k, v in enumerate(r["a"]):
            v = v * peak_a
            nib, dec = encode(lib, v, 1, SHAPE_A)
            made[f"a{part}_{k}"] = pack(nib)
            made[f"snr_a{part}_{k}"] = np.array([snr(v, dec), len(nib)])
    return made


# ---- the effects ----
def sfx_wave(name):
    """As to_amiga.py cuts them, at ADPCM-A's rate and with its treble."""
    if name in EXTRA:
        x, rate = snd_extra.make(name), 44100
        longest = 2.0
    else:
        x, rate = to_amiga.read(os.path.join(ROOT, "audio", "source", "sfx", name + ".wav"))
        longest = to_amiga.LONGER.get(name, 0.3)
    n = int(len(x) * RATE_A / rate)
    t = np.arange(-48, 49)
    cut = 0.45 * RATE_A / rate
    h = np.sinc(2 * cut * t) * np.kaiser(len(t), 6) * 2 * cut
    x = np.interp(np.arange(n) * rate / RATE_A, np.arange(len(x)), np.convolve(x, h, "same"))
    loud = np.where(np.abs(x) > 0.04 * np.abs(x).max())[0]
    x = x[max(0, loud[0] - 12):][:int(longest * RATE_A)]
    loud = np.where(np.abs(x) > 0.02 * np.abs(x).max())[0]
    x = x[:loud[-1] + 1]
    fade = min(len(x), int(0.025 * RATE_A))
    x[-fade:] *= np.linspace(1, 0, fade)
    x = np.concatenate([[0, 0], x / np.abs(x).max() * 0.98])
    return np.concatenate([x, np.zeros(-len(x) % GRID)])


# ---- what goes where ----
def room(banks, n):
    """n bytes in one megabyte of a list of [next free, end]."""
    for b in banks:
        if b[1] - b[0] >= n:
            b[0] += n
            return b[0] - n
    raise SystemExit("v1.bin is full")


def tunes(cache):
    """The encoded tunes (make_tunes), from the cache if nothing they are made from has changed."""
    key = hashlib.sha256()
    for f in [os.path.join(HERE, "snd_dsp.c"), os.path.join(ROOT, "tools", "audio", "modplay.py")] \
            + [os.path.join(ROOT, "audio", "music", t + ".mod") for t in TUNES]:
        key.update(open(f, "rb").read())
    src = open(__file__).read()
    key.update(src[src.index("CHIP = "):src.index("# ---- the effects")].encode())
    pack_file = os.path.join(cache, "tunes-" + key.hexdigest()[:16] + ".npz")
    if not os.path.exists(pack_file):
        for f in os.listdir(cache):
            if f.startswith("tunes-"):
                os.unlink(os.path.join(cache, f))
        make_tunes(pack_file, cache)
    return np.load(pack_file)


def cut_sides(first):
    """Where the tunes' sides go in the first 8 MB of v1.bin: one piece after the other, cut where a megabyte ends, at a quiet
    moment. -> (each tune's cuts by part, each tune's places by part, [start, end] of what is left)"""
    at, cuts, places, left = 0, [], [], []
    for i in range(len(TUNES)):
        cuts.append({})
        places.append({})
        for part, v in sorted(first[i][2].items()):
            todo, done, cs, ps = len(v), 0, [], []
            while todo:
                free = (BANK - at % BANK) * 2
                if todo <= free:
                    n = todo
                else:                               # the quietest of the last second's places to cut
                    g = [n for n in range(max(GRID, free - 40 * GRID), free + 1, GRID)]
                    e = [np.abs(v[done + n - 3:done + n + GAP_A + 3].astype(float)).max() + free * 1e-9 - n * 1e-9 for n in g]
                    n = g[int(np.argmin(e))]
                cs.append(n)
                ps.append(at)
                at += n // 2
                done += n + GAP_A
                todo = max(0, len(v) - done)
                todo = -(-todo // GRID) * GRID
                if todo:
                    left.append((at, (at + BANK - 1) // BANK * BANK))
                    at = left[-1][1]
                if at >= 8 << 20 and todo:
                    raise SystemExit("the tunes' sides don't fit in 8 MB")
            cuts[i][part], places[i][part] = cs, ps
    left.append((at, (at + BANK - 1) // BANK * BANK))
    left += [(b * BANK, (b + 1) * BANK) for b in range((at + BANK - 1) // BANK, 8)]
    return cuts, places, [x for x in left if x[1] > x[0]]


def make_tunes(pack_file, cache):
    with ProcessPoolExecutor(4) as ex:
        plans = list(ex.map(plan, [(t, cache) for t in TUNES]))
        order = sorted(range(len(TUNES)), key=lambda i: -plans[i]["x"] - plans[i]["ticks"] / 50)
        first = dict(zip(order, ex.map(render, [(plans[i], cache, 1.0, 0, None) for i in order])))
        peak_b = float(max(first[i][0] for i in order))
        peak_s = float(max(first[i][1] for i in order))
        # the sides on ADPCM-A at the level that fits the middle's on ADPCM-B
        unit = FULL_B / peak_b * GAIN_B * LEVEL_B / 255
        k = unit / gain_a(LEVEL_A)
        print("the sides' peak: %.0f of 2047" % (peak_s * k))
        assert peak_s * k < 2040
        cuts, places, left = cut_sides(first)
        made = dict(zip(order, ex.map(render, [(plans[i], cache, peak_b, k, cuts[i]) for i in order])))
    info = {t: dict(plans[i], a_at=places[i]) for i, t in enumerate(TUNES)} | {"left": left, "peak_b": peak_b}
    arrays = {f"{t}/{n}": a for i, t in enumerate(TUNES) for n, a in made[i].items()}
    if sum(len(a) for n, a in arrays.items() if "/b" in n) > 16 << 20:
        raise SystemExit("the tunes don't fit in 16 MB: lower RATE_B")
    np.savez(pack_file, info=json.dumps(info), **arrays)


def place_tunes(z, info, v1, v2):
    """Puts the tunes in the sample ROMs: (their tables for the driver, how much of v2 they take)."""
    lines = ["tunes:"] + ["        .dw     t_%s" % t for t in TUNES]
    b_at = 0
    print("tune      once    loop   rate   sides  noise: middle, sides (dB below)")
    for t in TUNES:
        p = info[t]
        lines += ["t_%s: .dw %d" % (t, p["dn"])]
        s = []
        for part in ("0", "1"):
            if f"{t}/b{part}" not in z:
                continue
            d = z[f"{t}/b{part}"]
            v2[b_at:b_at + len(d)] = d
            if part == "1":
                lines += ["l_%s:" % t]
            for k, a_at in enumerate(p["a_at"][part]):
                e = z[f"{t}/a{part}_{k}"]
                v1[a_at:a_at + len(e)] = e
                v1[a_at + (8 << 20):a_at + (8 << 20) + len(e)] = e ^ 0x88
                lines += ["        .db     %d\n        .dw     0x%04x,0x%04x,0x%04x,0x%04x"
                          % (k > 0, a_at >> 8, (a_at + len(e) >> 8) - 1, b_at >> 8, (b_at + len(d) >> 8) - 1)]
                s.append(z[f"{t}/snr_a{part}_{k}"])
            b_at += len(d)
        lines += ["        .db     0xff", "        .dw     l_%s" % t]
        rate = p["dn"] * RATE_B0 / 65536
        s = np.array(s)
        n0 = len(z[f"{t}/b0"]) * 2 if f"{t}/b0" in z else 0
        print("%-9s %5.1f  %6.1f  %5.0f  %d       %.1f  %.1f" % (
            t, n0 / rate, len(z[f"{t}/b1"]) * 2 / rate, rate, len(s), z[f"{t}/snr_b1"][0], (s[:, 0] * s[:, 1]).sum() / s[:, 1].sum()))
    return lines, b_at


def place_effects(info, v1, lib):
    """Puts the effects in what the tunes leave of v1: (their table for the driver, bytes still free)."""
    left = info["left"]
    banks = [[a, e] for a, e in left] + [[a + (8 << 20), e + (8 << 20)] for a, e in left]
    unit = FULL_B / info["peak_b"] * GAIN_B * LEVEL_B / 255
    amp = SFX_GAIN * unit / gain_a(LEVEL_SFX)
    print("effects at %.0f of 2047 on ADPCM-A" % amp)
    assert amp < 2047
    lines = ["effects:"]
    for n in SFX_NAMES + EXTRA:
        x = sfx_wave(n)
        nib, dec = encode(lib, x * amp * snd_extra.LEVEL.get(n, 1.0), 1, 0.0)
        d = pack(nib)
        at = room(banks, len(d))
        v1[at:at + len(d)] = d
        lines += ["        .db     %d,0x%02x\n        .dw     0x%04x,0x%04x ; %s" % (
            PRIORITY.index(n), 0xC0 | LEVEL_SFX, at >> 8, (at + len(d) >> 8) - 1, n)]
    return lines, sum(e - a for a, e in banks)


def fade_table():
    """The two volumes of each step of a fade, then silence."""
    lines = ["fade_table:"]
    for k in range(FADE_STEPS):
        lines += ["        .db     %d,%d" % (round(LEVEL_B * 10 ** (-0.75 * k / 20) * min(1, (FADE_STEPS - k) / 12)),
                                             max(0, LEVEL_A - k - max(0, k - 24)))]
    return lines + ["        .db     0,0"]


def main():
    out = os.path.abspath(sys.argv[1])
    cache = os.path.join(out, "cache")
    os.makedirs(cache, exist_ok=True)
    lib = dsp(cache)
    z = tunes(cache)
    info = json.loads(str(z["info"]))
    v1, v2 = np.full(16 << 20, 0x80, np.uint8), np.full(16 << 20, 0x80, np.uint8)
    tune_lines, b_at = place_tunes(z, info, v1, v2)
    effect_lines, free = place_effects(info, v1, lib)
    lines = ["NUM_TUNES = %d" % len(TUNES), "NUM_SFX = %d" % len(SFX_NAMES), "NUM_EXTRA = %d" % len(EXTRA),
             "FADE_STEPS = %d" % FADE_STEPS] + tune_lines + effect_lines + fade_table()
    with open(os.path.join(out, "tables.inc"), "w") as f:
        f.write("; written by neogeo/tools/build_sound.py\n" + "\n".join(lines) + "\n")
    v1.tofile(os.path.join(out, "v1.bin"))
    v2.tofile(os.path.join(out, "v2.bin"))
    print("v1.bin: %.2f of 16 MB free, v2.bin: %.2f" % (free / 2 ** 20, 16 - b_at / 2 ** 20))
    program(out)
    header(out)


def program(out):
    src = os.path.join(HERE, "..", "sound", "driver.s")
    rel, ihx = os.path.join(out, "driver.rel"), os.path.join(out, "driver.ihx")
    subprocess.check_call(["sdasz80", "-lo", "-I" + out, rel, src], cwd=out)
    subprocess.check_call(["sdldz80", "-n", "-i", ihx, rel], cwd=out, stdout=subprocess.DEVNULL)
    rom, top = bytearray(b"\xff" * 0x20000), 0
    for line in open(ihx):
        n, a, k = int(line[1:3], 16), int(line[3:7], 16), int(line[7:9], 16)
        if k == 0:
            rom[a:a + n] = bytes.fromhex(line[9:9 + n * 2])
            top = max(top, a + n)
    assert top < 0x8000
    open(os.path.join(out, "m1.bin"), "wb").write(rom)
    print("m1.bin: %d bytes used" % top)


def header(out):
    h = ["/* written by neogeo/tools/build_sound.py: what to write to 0x320000 for the sound program (neogeo/sound/driver.s) */",
         "#ifndef SOUND_H", "#define SOUND_H",
         "#define SND_STOP_MUSIC 0x04", "#define SND_FADE_MUSIC 0x05     /* over a second, then it stops */",
         "#define SND_PAUSE      0x06     /* silent, but the tune's time goes by */", "#define SND_RESUME     0x07",
         "#define SND_STOP_ALL   0x08",
         "#define SND_TUNE       0x10     /* + a tune (tools/assets/music.py TUNES): from its start, then round and round */",
         "#define SND_NUM_TUNES  %d" % len(TUNES),
         "#define SND_SFX        0x40     /* + SFX_* (game.h) */", "#define SND_NUM_SFX    %d" % len(SFX_NAMES)]
    h += ["#define SND_%-10s 0x%02x" % (n.upper(), 0x60 + i) for i, n in enumerate(EXTRA)]
    open(os.path.join(out, "sound.h"), "w").write("\n".join(h + ["#endif", ""]))


if __name__ == "__main__":
    main()
