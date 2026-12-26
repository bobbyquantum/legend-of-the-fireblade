#!/usr/bin/env python3
"""Turns the source sound effects into the game's samples: mono, 11025 Hz, short, no silence in front, peak-normalised.

    python3 tools/audio/to_amiga.py          (from the repo root)

Reads audio/source/sfx/*.wav (synth_sfx.py's) and writes audio/sfx/<name>.wav (16-bit, 11025 Hz) and audio/sfx/<name>.raw
(8-bit signed, the Amiga's own, ready for Paula), each cut to its length below (under 0.3 s where it can be, never over
0.5 s) with a short fade at the end so it doesn't click.
"""
import glob
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "audio", "source", "sfx")
OUT = os.path.join(ROOT, "audio", "sfx")
RATE = 11025
# Seconds each may last; everything else 0.3.
LONGER = {"enemy_die": 0.4, "player_die": 0.48, "boss_telegraph": 0.48, "boss_die": 0.48, "thunder": 0.45,
          "rock_slam": 0.4, "wind_gust": 0.4, "fire_cast": 0.35, "ice_cast": 0.35}


def read(path):
    with wave.open(path) as w:
        rate = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768.0
    return a, rate


def resample(a, rate):
    """Down to RATE through a windowed-sinc low-pass at its Nyquist, so nothing above it folds back as hiss."""
    ratio = RATE / rate
    cutoff = 0.45 * ratio
    taps = np.arange(-64, 65)
    h = np.sinc(2 * cutoff * taps) * np.hamming(len(taps)) * 2 * cutoff
    f = np.convolve(a, h, mode="same")
    t = np.arange(0, len(a) * ratio) / ratio
    return np.interp(t, np.arange(len(a)), f)


def main():
    os.makedirs(OUT, exist_ok=True)
    for path in sorted(glob.glob(os.path.join(SRC, "*.wav"))):
        name = os.path.basename(path)[:-4]
        a, rate = read(path)
        a = resample(a, rate)
        # No silence in front: start a hair before the first sample over 4% of the peak.
        loud = np.where(np.abs(a) > 0.04 * np.abs(a).max())[0]
        a = a[max(0, loud[0] - 8):]
        n = int(LONGER.get(name, 0.3) * RATE)
        a = a[:n]
        # Trailing quiet trimmed, then a fade over the last 25 ms.
        loud = np.where(np.abs(a) > 0.02 * np.abs(a).max())[0]
        a = a[:loud[-1] + 1]
        fade = min(len(a), int(0.025 * RATE))
        a[-fade:] *= np.linspace(1, 0, fade)
        a = a / np.abs(a).max() * 0.98
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((a * 32767).astype(np.int16).tobytes())
        # Paula's samples are signed bytes, an even number of them.
        b = np.clip(np.round(a * 127), -128, 127).astype(np.int8)
        if len(b) % 2:
            b = np.append(b, np.int8(0))
        b.tofile(os.path.join(OUT, name + ".raw"))
        print("%-15s %.3f s %5d bytes" % (name, len(a) / RATE, len(b)))


if __name__ == "__main__":
    main()
