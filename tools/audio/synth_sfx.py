#!/usr/bin/env python3
"""Synthesises the game's sound effects from scratch, as source WAVs (16-bit mono, 44100 Hz).

    python3 tools/audio/synth_sfx.py [name ...]      (no names: all of them)
    python3 tools/audio/to_amiga.py                  (then the game's 8-bit samples)

Every effect is a function below, made only of noise, sweeps, ringing partials and a small voice model, so the sounds
belong to the project and can be shared under its licence. No recordings and no generated audio go in. The noise is seeded
by the effect's name: the same code always writes the same files.

The Amiga plays them at 11025 Hz in 8 bits through small speakers, over music, so each one keeps most of its energy
between about 150 Hz and 4 kHz and has a hard, clear front.
"""
import os
import sys
import wave
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "audio", "source", "sfx")
RATE = 44100


# ------------------------------------------------------------------ building blocks
def times(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def curve(t, *points):
    """A value over time through (time, value) points, in straight lines."""
    return np.interp(t, [p[0] for p in points], [p[1] for p in points])


def glide(t, *points):
    """The same for frequencies: straight lines in pitch, not in Hz."""
    return np.exp(np.interp(t, [p[0] for p in points], np.log([p[1] for p in points])))


def decay(t, tau, attack=0.002):
    return np.minimum(1.0, t / attack) * np.exp(-t / tau)


def osc(freq, shape="sine"):
    """An oscillator following a frequency per sample."""
    phase = np.cumsum(freq) / RATE
    if shape == "sine":
        return np.sin(2 * np.pi * phase)
    x = phase % 1.0
    if shape == "saw":
        return 2 * x - 1
    if shape == "square":
        return np.where(x < 0.5, 1.0, -1.0)
    return 4 * np.abs(x - 0.5) - 1      # triangle


def band(x, freq, q=1.0, kind="band"):
    """A state-variable filter whose centre may move (freq: a number or one per sample)."""
    f = np.broadcast_to(np.asarray(freq, float), x.shape)
    g = np.tan(np.pi * np.minimum(f, RATE * 0.45) / RATE)
    k = 1.0 / q
    out = np.empty_like(x)
    s1 = s2 = 0.0
    for i, (v, gi) in enumerate(zip(x.tolist(), g.tolist())):
        hp = (v - (gi + k) * s1 - s2) / (1 + gi * (gi + k))
        bp = gi * hp + s1
        lp = gi * bp + s2
        s1, s2 = gi * hp + bp, gi * bp + lp
        out[i] = bp * k if kind == "band" else lp if kind == "low" else hp
    return out


def ring(t, partials):
    """Struck, ringing partials: (Hz, level, decay seconds) each."""
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / tau) for f, a, tau in partials)


def drive(x, amount):
    """Soft clipping: louder and rougher without going over the top."""
    return np.tanh(x / np.abs(x).max() * amount)


def voice(t, pitch, formants, breath, rng, rough=0.0):
    """A throat: a buzzing source (rough: how uneven its pulses are) through three moving formants, with breath in it."""
    wob = np.interp(t, np.arange(0, t[-1] + 0.02, 0.008), rng.standard_normal(int((t[-1] + 0.02) / 0.008) + 1))
    src = osc(pitch * (1 + rough * wob), "saw")
    src = band(src, 1800, 0.7, "low") + breath * rng.standard_normal(len(t))
    return sum(a * band(src, f, q) for f, a, q in formants)


# ------------------------------------------------------------------ the effects
def slash(rng):
    t = times(0.30)
    air = band(rng.standard_normal(len(t)), glide(t, (0, 700), (0.07, 3400), (0.28, 1300)), 1.6)
    edge = band(rng.standard_normal(len(t)), glide(t, (0, 1800), (0.07, 4600), (0.28, 2600)), 5)
    return (air + 0.5 * edge) * curve(t, (0, 0.05), (0.05, 1), (0.09, 0.7), (0.20, 0.12), (0.30, 0))


def slash_hit(rng):
    t = times(0.30)
    crack = band(rng.standard_normal(len(t)), glide(t, (0, 3200), (0.06, 900)), 0.8) * decay(t, 0.028, 0.0005)
    body = osc(glide(t, (0, 420), (0.05, 170), (0.3, 110)), "tri") * decay(t, 0.06, 0.001)
    steel = ring(t, [(2310, 0.30, 0.05), (3170, 0.22, 0.04), (4030, 0.12, 0.03)])
    return drive(1.4 * crack + 0.9 * body + 0.5 * steel, 1.8)


def enemy_die(rng):
    t = times(0.40)
    squeal = voice(t, glide(t, (0, 520), (0.06, 760), (0.24, 240), (0.4, 120)),
                   [(900, 1.0, 5), (1900, 0.7, 6), (3000, 0.3, 6)], 0.25, rng, 0.07) * curve(t, (0, 0), (0.01, 1), (0.2, 0.7), (0.3, 0))
    puff = band(rng.standard_normal(len(t)), glide(t, (0, 1600), (0.4, 450)), 0.9) * curve(t, (0, 0), (0.16, 0), (0.21, 1), (0.4, 0))
    return drive(squeal / np.abs(squeal).max() + 0.6 * puff / np.abs(puff).max(), 1.5)


def player_hurt(rng):
    t = times(0.27)
    v = voice(t, glide(t, (0, 300), (0.03, 345), (0.27, 205)),
              [(760, 1.0, 6), (1350, 0.75, 8), (2850, 0.35, 9)], 0.10, rng, 0.015)
    return drive(v * curve(t, (0, 0), (0.012, 1), (0.13, 0.8), (0.27, 0)), 1.4)


def player_die(rng):
    t = times(0.48)
    open_ = curve(t, (0, 1), (0.2, 1), (0.48, 0))          # "aah" closing to "uh" as she falls
    v = voice(t, glide(t, (0, 340), (0.07, 440), (0.25, 350), (0.48, 175)),
              [(620 + 330 * open_, 1.0, 6), (1150 + 350 * open_, 0.75, 8), (2900, 0.35, 9)], 0.12, rng, 0.02)
    return drive(v * curve(t, (0, 0), (0.02, 1), (0.28, 0.85), (0.48, 0)), 1.4)


def jump(rng):
    t = times(0.24)
    air = band(rng.standard_normal(len(t)), glide(t, (0, 500), (0.14, 1900)), 1.8) * curve(t, (0, 0.2), (0.02, 1), (0.24, 0))
    lift = osc(glide(t, (0, 190), (0.12, 430)), "tri") * decay(t, 0.055, 0.004)
    return air / np.abs(air).max() * 0.7 + 0.6 * lift


def land(rng):
    t = times(0.18)
    thud = osc(glide(t, (0, 230), (0.05, 95)), "sine") * decay(t, 0.035, 0.001)
    boots = band(rng.standard_normal(len(t)), glide(t, (0, 1500), (0.08, 420)), 0.8) * decay(t, 0.022, 0.0005)
    grit = band(rng.standard_normal(len(t)), 2400, 1.2) * curve(t, (0, 0), (0.03, 0.25), (0.12, 0))
    return thud + 1.3 * boots / np.abs(boots).max() * 0.7 + 0.3 * grit


def roll(rng):
    t = times(0.166)
    cloth = band(rng.standard_normal(len(t)), glide(t, (0, 600), (0.07, 1500), (0.166, 500)), 1.2)
    flap = 0.6 + 0.4 * np.sin(2 * np.pi * 19 * t - 1.2)     # over, and over again
    return cloth * flap * curve(t, (0, 0.2), (0.03, 1), (0.10, 0.7), (0.166, 0))


def fire_cast(rng):
    t = times(0.35)
    n = rng.standard_normal(len(t))
    whoosh = band(n, glide(t, (0, 350), (0.08, 1500), (0.35, 380)), 0.8) * curve(t, (0, 0.2), (0.05, 1), (0.16, 0.6), (0.35, 0))
    crackle = band(rng.standard_normal(len(t)) * (rng.random(len(t)) > 0.996) * 9, 2700, 1.5) * curve(t, (0, 0), (0.08, 1), (0.35, 0.3))
    boom = osc(glide(t, (0, 260), (0.2, 85)), "tri") * decay(t, 0.09, 0.004)
    return drive(whoosh / np.abs(whoosh).max() + 0.5 * crackle + 0.8 * boom, 1.5)


def ice_cast(rng):
    t = times(0.35)
    x = np.zeros(len(t))
    for i, f in enumerate((1568, 2093, 2637, 3136, 3951)):   # splinters, each a step higher
        d = np.maximum(0, t - 0.028 * i)
        x += np.where(t >= 0.028 * i, ring(d, [(f, 0.5, 0.09), (f * 1.504, 0.25, 0.05)]), 0)
    cold = band(rng.standard_normal(len(t)), glide(t, (0, 2200), (0.35, 4200)), 2.5) * curve(t, (0, 0), (0.03, 0.8), (0.35, 0))
    return x + 0.5 * cold


def boss_telegraph(rng):
    t = times(0.48)
    growl = voice(t, glide(t, (0, 72), (0.48, 125)), [(curve(t, (0, 380), (0.48, 760)), 1.0, 4),
                  (curve(t, (0, 900), (0.48, 1500)), 0.7, 5), (2500, 0.25, 6)], 0.18, rng, 0.10)
    return drive(growl * curve(t, (0, 0.45), (0.30, 1), (0.44, 0.9), (0.48, 0)), 3.6)


def boss_hit(rng):
    t = times(0.30)
    slam = osc(glide(t, (0, 340), (0.06, 120), (0.3, 70)), "tri") * decay(t, 0.09, 0.001)
    crunch = band(rng.standard_normal(len(t)), glide(t, (0, 2300), (0.12, 420)), 0.7) * decay(t, 0.045, 0.0005)
    hide = ring(t, [(310, 0.5, 0.06), (467, 0.35, 0.05), (742, 0.25, 0.035)])
    return drive(1.1 * slam + 1.0 * crunch + 0.5 * hide, 2.4)


def boss_die(rng):
    t = times(0.48)
    roar = voice(t, glide(t, (0, 150), (0.05, 190), (0.48, 58)), [(glide(t, (0, 800), (0.48, 330)), 1.0, 3.5),
                 (glide(t, (0, 1600), (0.48, 750)), 0.8, 4), (2700, 0.3, 5)], 0.3, rng, 0.11) * curve(t, (0, 0), (0.015, 1), (0.3, 0.5), (0.48, 0))
    crash = band(rng.standard_normal(len(t)), glide(t, (0, 2600), (0.22, 2600), (0.48, 500)), 0.7) \
        * np.where(t >= 0.22, np.exp(-np.maximum(0, t - 0.22) / 0.10), 0)
    return drive(roar / np.abs(roar).max() + 0.8 * crash / np.abs(crash).max(), 2.0)


def rock_slam(rng):
    t = times(0.40)
    thump = osc(glide(t, (0, 280), (0.05, 105), (0.4, 60)), "tri") * decay(t, 0.08, 0.001)
    x = 1.2 * thump
    for _ in range(16):                                     # stones splitting off and rattling down
        at = 0.22 * rng.random() ** 1.7
        d = np.maximum(0, t - at)
        f = 260 * 2 ** (3.0 * rng.random())
        x += np.where(t >= at, ring(d, [(f, 1, 0.014), (f * 1.63, 0.6, 0.010)]), 0) * 0.5 * np.exp(-at / 0.15)
    dust = band(rng.standard_normal(len(t)), glide(t, (0, 1900), (0.4, 350)), 0.6) * decay(t, 0.07, 0.0005)
    return drive(x + 1.1 * dust, 1.9)


def wind_gust(rng):
    t = times(0.38)
    n = rng.standard_normal(len(t))
    howl = band(n, glide(t, (0, 520), (0.16, 1250), (0.38, 620)), 9)
    air = band(n, glide(t, (0, 900), (0.16, 2300), (0.38, 900)), 0.9)
    return (howl / np.abs(howl).max() + 0.45 * air / np.abs(air).max()) * curve(t, (0, 0.1), (0.13, 1), (0.22, 0.75), (0.38, 0))


def thunder(rng):
    t = times(0.45)
    n = rng.standard_normal(len(t))
    crack = band(n, glide(t, (0, 4200), (0.1, 1100)), 0.6) * decay(t, 0.035, 0.0003)
    zap = band(np.sign(np.sin(2 * np.pi * np.cumsum(90 + 260 * rng.random(len(t))) / RATE)), 1700, 1.1) * decay(t, 0.05, 0.0003)
    gusts = np.interp(t, np.linspace(0, 0.45, 12), 0.35 + 0.65 * rng.random(12))
    rumble = band(rng.standard_normal(len(t)), glide(t, (0, 520), (0.45, 170)), 0.8, "low") * gusts * curve(t, (0, 0), (0.05, 1), (0.45, 0))
    return drive(1.5 * crack / np.abs(crack).max() + 0.5 * zap / np.abs(zap).max() + 1.0 * rumble / np.abs(rumble).max(), 2.0)


def shot_hit(rng):
    t = times(0.22)
    zap = osc(glide(t, (0, 2100), (0.06, 520), (0.22, 180)), "square") * decay(t, 0.045, 0.0005)
    pop = band(rng.standard_normal(len(t)), glide(t, (0, 2600), (0.1, 700)), 1.0) * decay(t, 0.035, 0.0005)
    return 0.55 * band(zap, 3000, 0.7, "low") + pop / np.abs(pop).max()


def pickup(rng):
    t = times(0.20)
    x = np.zeros(len(t))
    for i, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):  # C major, up to the octave
        at = 0.036 * i
        d = np.maximum(0, t - at)
        x += np.where(t >= at, ring(d, [(f, 0.8, 0.06), (2 * f, 0.22, 0.03)]) * np.minimum(1, d / 0.0015), 0)
    return x


def card_advance(rng):
    t = times(0.23)
    d = np.maximum(0, t - 0.045)
    first = ring(t, [(1174.7, 0.8, 0.03), (2349.3, 0.3, 0.02)]) * np.minimum(1, t / 0.001)
    return first + np.where(t >= 0.045, ring(d, [(1760, 0.8, 0.06), (3520, 0.2, 0.03)]) * np.minimum(1, d / 0.001), 0)


SFX = [slash, slash_hit, enemy_die, player_hurt, player_die, jump, land, roll, fire_cast, ice_cast, boss_telegraph,
       boss_hit, boss_die, rock_slam, wind_gust, thunder, shot_hit, pickup, card_advance]


def main():
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:]
    for make in SFX:
        name = make.__name__
        if names and name not in names:
            continue
        x = make(np.random.default_rng(zlib.crc32(name.encode())))
        x = band(x, 70, 0.7, "high")                        # nothing below what the speakers can play
        fade = int(0.004 * RATE)
        x[-fade:] *= np.linspace(1, 0, fade)
        x = x / np.abs(x).max() * 0.95
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((x * 32767).astype("<i2").tobytes())
        print("%-15s %.2f s" % (name, len(x) / RATE))


if __name__ == "__main__":
    main()
