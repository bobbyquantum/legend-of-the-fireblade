"""The arcade version's own sounds, made like the game's others (tools/audio/synth_sfx.py): sums and noise, no recordings."""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.audio.synth_sfx import band, curve, decay, drive, glide, osc, ring, times

LEVEL = {"coin": 0.9, "tick": 0.6, "start": 1.0, "timeup": 0.9, "blip": 0.45}       # against the other effects


def note(t, at, hz, tau, bright=0.3):
    """A small bell struck at `at` seconds."""
    d = np.maximum(0, t - at)
    x = ring(d, [(hz, 1, tau), (hz * 2, bright, tau * 0.6), (hz * 3.01, bright * 0.5, tau * 0.35)])
    return np.where(t >= at, x * np.minimum(1, d / 0.001), 0)


def coin(rng):                              # it drops, rings twice (a fourth up), and a spark of the Fireblade after it
    t = times(0.62)
    clink = band(rng.standard_normal(len(t)), 5200, 3) * decay(t, 0.012, 0.0005)
    fire = band(rng.standard_normal(len(t)), glide(t, (0, 900), (0.16, 900), (0.5, 3600)), 1.4) \
        * curve(t, (0, 0), (0.14, 0), (0.24, 0.22), (0.55, 0))
    return 0.4 * clink + note(t, 0, 1174.7, 0.10) + 1.1 * note(t, 0.075, 1568.0, 0.20) + fire


def tick(rng):                              # the continue's countdown: a dry, low knock with a pitch to it
    t = times(0.16)
    return drive(osc(glide(t, (0, 880), (0.02, 587), (0.16, 580)), "tri") * decay(t, 0.045, 0.001)
                 + 0.4 * band(rng.standard_normal(len(t)), 2400, 1.5) * decay(t, 0.008, 0.0005), 1.3)


def start(rng):                             # drawing the blade: steel and a rising D, A, D
    t = times(0.95)
    draw = band(rng.standard_normal(len(t)), glide(t, (0, 1500), (0.22, 5200)), 4) * curve(t, (0, 0), (0.18, 0.8), (0.3, 0))
    steel = sum(note(t, 0.16, f, 0.28, 0) * a for f, a in ((2310, 0.16), (3170, 0.12), (4030, 0.07)))
    chord = note(t, 0.0, 293.7, 0.22, 0.6) + note(t, 0.09, 440.0, 0.25, 0.6) + 1.2 * note(t, 0.18, 587.3, 0.40, 0.6)
    boom = osc(glide(t, (0, 150), (0.2, 60), (0.95, 45))) * decay(t, 0.16, 0.002)
    return drive(draw + steel + chord + 0.9 * boom, 1.4)


def timeup(rng):                            # out of time: two falling notes and a dull bell
    t = times(1.1)
    low = osc(glide(t, (0, 220), (0.16, 220), (0.2, 174.6), (0.4, 174.6), (1.1, 110)), "saw")
    low = band(low, glide(t, (0, 1600), (1.1, 260)), 0.8, "low") * curve(t, (0, 0), (0.01, 1), (0.35, 0.8), (1.1, 0))
    bell = ring(t, [(110, 0.8, 0.5), (263, 0.4, 0.35), (331, 0.3, 0.25), (603, 0.15, 0.12)]) * np.minimum(1, t / 0.002)
    return drive(low + bell, 1.6)


def blip(rng):
    t = times(0.09)
    return (osc(np.full(len(t), 1046.5), "tri") + 0.3 * osc(np.full(len(t), 2093.0))) * decay(t, 0.022, 0.001)


def make(name):
    x = globals()[name](np.random.default_rng(sum(name.encode())))
    x = band(x, 70, 0.7, "high")
    fade = int(0.004 * 44100)
    x[-fade:] *= np.linspace(1, 0, fade)
    return x / np.abs(x).max() * 0.95
