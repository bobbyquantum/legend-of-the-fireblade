#!/usr/bin/env python3
"""Makes the music's recorded instruments: real orchestral and percussion samples, cut down to Amiga 8-bit samples.

    python3 tools/audio/sample_bank.py        (from the repo root; needs ffmpeg and network access to GitHub)

The sources are two CC0 (public domain) libraries by Versilian Studios: VS Chamber Orchestra 2 Community Edition and the
Versilian Community Sample Library. Each file is fetched from a pinned commit into ~/.cache/fireblade-samples, then made
mono, tuned so that ProTracker's C-2 plays the sample's C exactly as the game's synthesised instruments do (a 32-sample
cycle at C-2, about 259 Hz), cut short, faded, and for held instruments given a crossfaded loop a whole number of cycles
long, so a held note sustains without a click or a change of tone. Writes audio/samples/<name>.raw (8-bit signed) and
audio/samples/bank.json (lengths, loops, volumes, the note each drum is played at); tools/audio/make_mods.py reads them.
"""
import json
import os
import subprocess
import urllib.parse
import urllib.request

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "audio", "samples")
CACHE = os.path.expanduser("~/.cache/fireblade-samples")
C2_RATE = 7093789.2 / (428 * 2)
C_HZ = C2_RATE / 32                 # the pitch C-2 plays a sample's C at (about 259 Hz, as the synth instruments)

VSCO = ("sgossner/VSCO-2-CE", "440300901dfe9275fd84e0b7763af1f8443ae62e")
VCSL = ("sgossner/VCSL", "c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e")

# name, library, path, kind, settings. kind "held": tuned, attack kept for `attack` s, then a loop of `loop` samples (a
# whole number of cycles) made from the sound's own harmonics where the attack ends; `section`: many players, so each
# harmonic of the loop is spread a little and it shimmers; "struck": tuned, cut at `seconds` with a fade; "drum": not
# tuned, stored at `rate` x C-2's rate (so it is played at note `note`), cut at `seconds`. `pitch`: the note recorded, as
# it sounds: don't go by the file's name, most are an octave low (middle C is C3 to them). `octave`: the C that C-2 plays
# (C4 = middle C), which is also what a cycle weighs: 32 samples at octave 4, 16 at 5. `vol`: ProTracker volume.
SOURCES = [
    ("trumpet", VSCO, "Brass/Trumpet/sus/Sum_SHTrumpet_sus_A#3_v3_rr1.wav", "held", dict(pitch="A#4", octave=4, attack=0.3, loop=64, vol=60, skip=0.025)),
    ("horn", VSCO, "Brass/F Horn/sus/MOHorn_sus_A2_v3_1.wav", "held", dict(pitch="A3", octave=4, attack=0.3, loop=64, vol=50, skip=0.045)),
    ("flute", VSCO, "Woodwinds/Flute/susNV/LDFlute_susNV_C4_v3_1.wav", "held", dict(pitch="C5", octave=5, attack=0.2, loop=64, vol=40)),
    ("violin", VSCO, "Strings/Solo Violin/Arco Vib/LLVln_ArcoVib_C5_f.wav", "held", dict(pitch="C5", octave=5, attack=0.25, loop=64, vol=38)),
    ("strings", VSCO, "Strings/Violin Section/susVib/VlnEns_susVib_C4_v2.wav", "held", dict(pitch="C5", octave=5, attack=0.3, loop=1536, vol=30, section=True)),
    ("recorder", VCSL, "Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/Sustain/AltRecorder_Sus_D4_rr1_Main.wav", "held",
     dict(pitch="D5", octave=5, attack=0.2, loop=64, vol=54)),
    ("organ", VCSL, "Aerophones/Edge-blown Aerophones/Pipe Organ/Loud/Rode_Man3Open_C4.wav", "held",
     dict(pitch="C4", octave=4, attack=0.15, loop=64, vol=34)),
    ("harp", VSCO, "Strings/Harp/KSHarp_C5_mf.wav", "struck", dict(pitch="C5", octave=5, seconds=0.7, vol=48)),
    ("glock", VCSL, "Idiophones/Struck Idiophones/Glockenspiel/glock_medium_C5_01.wav", "struck", dict(pitch="C6", octave=6, seconds=0.6, vol=52)),
    ("marimba", VCSL, "Idiophones/Struck Idiophones/Marimba/Marimba_hit_Outrigger_B2_med_01.wav", "struck",
     dict(pitch="B3", octave=4, seconds=0.45, vol=62)),
    # The timpani is a drum with a pitch (about 181 Hz): `tune` nudges it on to the nearest note of the game's scale, so
    # make_mods.py can play it on each chord's root (its "note" plays pitch class `pc`).
    ("timpani", VSCO, "Percussion/Timpani/Timpani2_Hit_v3_rr1_Sum.wav", "drum", dict(rate=1, note=12, seconds=0.5, vol=60, tune=True)),
    ("rsnare", VSCO, "VSCO 1 Percussion/drums/snare/drum1/snare1_f_1.wav", "drum", dict(rate=2, note=24, seconds=0.22, vol=46)),
    ("rhat", VCSL, "Idiophones/Struck Idiophones/Hi-Hat Cymbal/HiHat_HitC_v3_rr1_Mid.wav", "drum", dict(rate=2, note=24, seconds=0.07, vol=30)),
    ("crash", VCSL, "Idiophones/Struck Idiophones/Clash Cymbals 1/cymbal_crash1_short1.wav", "drum", dict(rate=1.5, note=19, seconds=0.45, vol=34)),
    ("tamb", VCSL, "Idiophones/Struck Idiophones/Tambourine 1/Tamb1_Hit_v2_rr1_Mid.wav", "drum", dict(rate=2, note=24, seconds=0.15, vol=30)),
]


def fetch(lib, path):
    repo, sha = lib
    local = os.path.join(CACHE, repo.split("/")[1], path)
    if not os.path.exists(local):
        os.makedirs(os.path.dirname(local), exist_ok=True)
        url = f"https://raw.githubusercontent.com/{repo}/{sha}/{urllib.parse.quote(path)}"
        with urllib.request.urlopen(url, timeout=60) as r, open(local + ".part", "wb") as f:
            f.write(r.read())
        os.replace(local + ".part", local)
    return local


def decode(path, rate):
    """Mono float samples at `rate` Hz (soxr)."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-af", f"aresample={rate}:resampler=soxr",
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def pitch(a, sr, nominal):
    """The fundamental near `nominal` Hz, from the autocorrelation of a steady stretch, with a parabolic peak."""
    start = int(0.3 * sr)
    seg = a[start:start + int(0.4 * sr)]
    seg = seg - seg.mean()
    lo, hi = int(sr / (nominal * 1.08)), int(sr / (nominal / 1.08)) + 1
    m = len(seg) - hi - 2
    ac = np.array([np.dot(seg[:m], seg[k:k + m]) for k in range(lo - 1, hi + 2)])
    k = int(np.argmax(ac[1:-1])) + 1
    y0, y1, y2 = ac[k - 1], ac[k], ac[k + 1]
    lag = lo - 1 + k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)
    return sr / lag


def onset(a):
    """Where the sound starts: the first sample over 2% of the peak."""
    return int(np.argmax(np.abs(a) > 0.02 * np.abs(a).max()))


def steady(src, rate, s):
    """The recording at `rate` with its pitch ironed flat. A player's note wanders by a tenth of a semitone and more, and
    the first moments most of all; a loop can only hold one pitch, so the wandering is heard as a sour start to every
    note. The strongest harmonic's phase says how far ahead of or behind a perfectly steady note the sound is at each
    moment, and the sound is read out faster or slower to match."""
    up = 4
    sr = round(rate) * up
    a = decode(src, sr)
    a = a[onset(a):][:int((s["attack"] + 0.35) * sr)]
    if s.get("skip"):
        a = a[int(s["skip"] * sr):]
    cycle = (512 >> s["octave"]) * up
    t = np.arange(len(a))
    seg = a[int(0.1 * sr):int(0.35 * sr)] * np.hanning(int(0.35 * sr) - int(0.1 * sr))
    level = [abs(np.dot(seg, np.exp(-2j * np.pi * h * np.arange(len(seg)) / cycle))) for h in (1, 2, 3)]
    h = int(np.argmax(level)) + 1
    w = np.hanning(int(0.03 * sr) | 1)
    z = np.convolve(a * np.exp(-2j * np.pi * h * t / cycle), w / w.sum(), "same")
    ahead = np.unwrap(np.angle(z)) / h / (2 * np.pi) * cycle        # in samples
    ok = np.abs(z) > 0.1 * np.abs(z).max()
    ahead = np.interp(t, t[ok], ahead[ok])
    ahead -= ahead[0]
    print("  ironed out %.1f cents of drift" % (1200 * np.log2(1 + np.abs(np.gradient(ahead))[len(w):-len(w)].max())))
    a = np.interp(np.arange(0, t[-1] - ahead.max() - 1), t + ahead, a)
    taps = np.arange(-48, 49)
    lp = np.sinc(0.94 * taps / up) * np.hamming(len(taps))
    a = np.convolve(a, lp / lp.sum(), "same")[::up]
    k = int(0.004 * C2_RATE)
    a[:k] *= np.linspace(0, 1, k)
    return a


def held(a, s):
    """The attack, running into a loop that goes round without a seam: the harmonics the sound has where the attack ends,
    their levels and phases measured there, played as a perfectly steady tone. (A loop cut out of the recording repeats its
    every waver eight times a second, which sounds like a flutter.)"""
    cycle, n = 512 >> s["octave"], s["loop"]
    att = int(s["attack"] * C2_RATE) // cycle * cycle
    span = 24 * cycle if not s.get("section") else 64 * cycle
    seg = a[att - span // 2:att - span // 2 + span] * np.hanning(span) * 2 / span
    t = np.arange(-att, n)                                 # 0 where the loop starts
    tone = np.zeros(len(t))
    rng = np.random.default_rng(5)
    for h in range(1, cycle // 2):
        c = 2 * np.dot(seg, np.exp(-2j * np.pi * h * (np.arange(span) - span // 2) / cycle))
        if s.get("section"):                               # the level of the whole band round the harmonic, as three voices close together
            F = np.abs(np.fft.rfft(seg)) * 2
            band = F[h * 64 - 20:h * 64 + 21]
            c = np.sqrt((band ** 2).sum() / 1.5) * np.exp(1j * np.angle(c))
            for d, lv in ((-1, 0.13), (0, 1.2), (1, 0.13)):
                f = h / cycle + d / n
                tone += lv * abs(c) * np.cos(2 * np.pi * f * t + (np.angle(c) if d == 0 else rng.uniform(0, 2 * np.pi)))
        else:
            tone += abs(c) * np.cos(2 * np.pi * h * t / cycle + np.angle(c))
    x = min(att, int(0.09 * C2_RATE))                      # the recording gives way to the steady tone over 90 ms
    w = 0.5 - 0.5 * np.cos(np.pi * np.arange(x) / x)
    out = np.concatenate([a[:att], tone[att:]])
    out[att - x:att] = a[att - x:att] * (1 - w) + tone[att - x:att] * w
    return out


def make(name, lib, path, kind, s):
    src = fetch(lib, path)
    pc = None
    if kind == "drum":
        rate = round(C2_RATE * s["rate"])
        pc = None
        if s.get("tune"):
            # Its strongest partial, put exactly on the nearest semitone of the game's tuning (C-2 plays C at C_HZ).
            a = decode(src, 44100)
            a = a[onset(a):]
            seg = a[int(0.02 * 44100):int(0.3 * 44100)] * np.hanning(int(0.28 * 44100))
            spec = np.abs(np.fft.rfft(seg, 1 << 18))
            f = np.fft.rfftfreq(1 << 18, 1 / 44100)
            m = (f > 60) & (f < 400)
            f0 = f[m][np.argmax(spec[m])]
            semis = 12 * np.log2(f0 / (C_HZ / 2))          # above the C an octave under C_HZ, played at C-2
            want = round(semis)
            rate = round(C2_RATE * s["rate"] * 2 ** ((semis - want) / 12))
            pc = want % 12
            print("  %s: %.1f Hz, %+.0f cents from the nearest note (pitch class %d at C-2)" % (name, f0, 100 * (semis - want), pc))
        a = decode(src, rate)
        a = a[onset(a):][:int(s["seconds"] * C2_RATE * s["rate"])]
        loop = None
    else:
        names = "C C# D D# E F F# G G# A A# B".split()
        nominal = 440 * 2 ** (int(s["pitch"][-1]) - 4 + (names.index(s["pitch"][:-1]) - 9) / 12)
        f0 = pitch(decode(src, 44100), 44100, nominal)
        print("  %s: %.2f Hz (%+.0f cents from %s)" % (name, f0, 1200 * np.log2(f0 / nominal), s["pitch"]))
        # Stored at the rate that makes it sound the C of its octave when Paula plays it at C-2's rate.
        rate = C2_RATE * f0 / (C_HZ * 2 ** (s["octave"] - 4))
        a = decode(src, round(rate))
        a = a[onset(a):]
        if s.get("skip"):
            # Brass speaks sharp for its first few hundredths of a second (up to a semitone on the horn), heard as a
            # sour blip on every note: start once the pitch has settled, with a short fade in.
            a = a[int(s["skip"] * C2_RATE):].copy()
            k = int(0.004 * C2_RATE)
            a[:k] *= np.linspace(0, 1, k)
        if kind == "struck":
            a = a[:int(s["seconds"] * C2_RATE)]
            loop = None
        else:
            a = held(a if s.get("section") else steady(src, rate, s), s)
            loop = (len(a) - s["loop"], s["loop"])
    if kind != "held":
        fade = min(len(a) // 3, int(0.08 * C2_RATE))
        a[-fade:] *= np.linspace(1, 0, fade) ** 2
    a = a / (np.abs(a).max() + 1e-9)
    s8 = np.clip(np.round(a * 127), -128, 127).astype(np.int8)
    if len(s8) % 2:
        s8 = np.append(s8, np.int8(0))
    s8[:2] = 0                                        # ProTracker's habit: the first word is silence
    with open(os.path.join(OUT, name + ".raw"), "wb") as f:
        f.write(s8.tobytes())
    info = dict(len=len(s8), vol=s["vol"], source=f"{lib[0]}@{lib[1][:10]}:{path}")
    if loop:
        info["loop"] = list(loop)
    if kind == "drum":
        info["note"] = s["note"]
        if pc is not None:
            info["pc"] = pc
    return info


def main():
    os.makedirs(OUT, exist_ok=True)
    bank, total = {}, 0
    for name, lib, path, kind, s in SOURCES:
        bank[name] = make(name, lib, path, kind, s)
        total += bank[name]["len"]
        print("%-8s %6d bytes%s" % (name, bank[name]["len"], "  loop %d+%d" % tuple(bank[name]["loop"]) if "loop" in bank[name] else ""))
    with open(os.path.join(OUT, "bank.json"), "w") as f:
        json.dump(bank, f, indent=1)
    print("total", total)


if __name__ == "__main__":
    main()
