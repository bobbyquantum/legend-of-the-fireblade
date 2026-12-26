#!/usr/bin/env python3
"""Measures how dissonant the game's music is, two ways, so a change to the tunes can be judged by numbers as well as ears.

    python3 tools/audio/measure_dissonance.py [audio/music/*.mod ...]   (default: every tune)

1. Clashes (from the notes): plays the module tick by tick as the game does (modplay.py: slides, portamento, vibrato, arpeggio,
   volume) and, at every tick the lead sounds, compares it with the bass and with channel 2 (chords, pad or echo).
   A pair clashes when the interval is a minor second, a tritone or a major seventh (or those plus octaves), and is
   "off-grid" when it is more than 30 cents from any semitone (a slide or a deep vibrato on the way). Reported as the
   percentage of lead ticks. Drums are left out.
2. Roughness (from the sound): renders bass, chords and lead apart and applies Sethares'
   sensory-dissonance model (Plomp and Levelt's roughness curve) to every pair of spectral peaks from two different
   voices in each 93 ms frame, so it hears clashes between parts but not a rich tone or a fast arpeggio on its own.
   Drums are left out. 0 = the parts never rub; the bigger, the more they beat against each other.
"""
import glob
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.audio import modplay

DRUMS = {"kick", "snare", "hat", "rsnare", "rhat", "crash", "tamb", "timpani"}


def clashes(path):
    data = open(path, "rb").read()
    frames, smp = modplay.play(data)
    n = harsh = off = 0
    for tick in frames:
        s, per, vol, _ = tick[3]
        if not s or not vol or smp[s][0] in DRUMS:
            continue
        for s2, per2, vol2, _ in tick[1:3]:
            if not s2 or not vol2 or smp[s2][0] in DRUMS:
                continue
            iv = 12 * math.log2(per2 / per)
            n += 1
            if abs(iv - round(iv)) > 0.3:
                off += 1
            elif round(iv) % 12 in (1, 6, 11):
                harsh += 1
    return 100.0 * harsh / max(n, 1), 100.0 * off / max(n, 1)


def roughness(path, seconds=60):
    """Sethares' sensory dissonance between the voices: bass, chords (or pad or echo) and lead are rendered apart, and
    in each 93 ms frame the roughness of every pair of spectral peaks from two different voices is summed, the peaks'
    amplitudes normalised over the frame so loudness doesn't count. Roughness inside one voice (a rich tone, a fast
    arpeggio) isn't counted: that is timbre, not two parts clashing. Averaged over frames weighted by loudness."""
    data = open(path, "rb").read()
    voices = [modplay.render(data, seconds=seconds, rate=22050, mute=[k for k in range(4) if k != c]).mean(1) / 32768
              for c in (1, 2, 3)]
    n = min(len(v) for v in voices)
    N, hop = 2048, 1024
    win = np.hanning(N)
    freqs = np.fft.rfftfreq(N, 1 / 22050)
    total = weight = 0.0
    for i in range(0, n - N, hop):
        fs, amps, owner = [], [], []
        energy = 0.0
        for k, v in enumerate(voices):
            x = v[i:i + N] * win
            e = float(np.dot(x, x))
            energy += e
            if e < 1e-7:
                continue
            mag = np.abs(np.fft.rfft(x))
            pk = np.where((mag[1:-1] > mag[:-2]) & (mag[1:-1] > mag[2:]) & (mag[1:-1] > mag.max() * 0.03))[0] + 1
            pk = pk[(freqs[pk] > 40) & (freqs[pk] < 5000)]
            pk = pk[np.argsort(mag[pk])[-12:]]
            fs.append(freqs[pk]); amps.append(mag[pk]); owner.append(np.full(len(pk), k))
        if energy < 1e-6 or len(fs) < 2:
            if energy >= 1e-6:
                weight += energy
            continue
        f, amp, who = np.concatenate(fs), np.concatenate(amps), np.concatenate(owner)
        amp = amp / np.sqrt(np.sum(amp ** 2))
        fi, fj = np.meshgrid(f, f)
        ai, aj = np.meshgrid(amp, amp)
        wi, wj = np.meshgrid(who, who)
        lo, df = np.minimum(fi, fj), np.abs(fi - fj)
        sc = 0.24 / (0.0207 * lo + 18.96)
        dis = np.minimum(ai, aj) * (np.exp(-3.5 * sc * df) - np.exp(-5.75 * sc * df)) * (wi != wj)
        total += 0.5 * float(dis.sum()) * energy
        weight += energy
    return total / weight if weight else 0.0


def main():
    paths = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, "audio", "music", "*.mod")))
    print("%-24s %8s %9s %10s" % ("tune", "clash %", "slide %", "roughness"))
    for p in paths:
        c, o = clashes(p)
        print("%-24s %8.1f %9.1f %10.3f" % (os.path.relpath(p, ROOT) if p.startswith(ROOT) else p, c, o, roughness(p)))


if __name__ == "__main__":
    main()
