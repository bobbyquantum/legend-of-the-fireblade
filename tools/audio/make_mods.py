#!/usr/bin/env python3
"""Writes the game's music as 4-channel ProTracker modules (M.K.): the title, a tune for each region, the villages, the
bosses, the last battle and the end.

    python3 tools/audio/make_mods.py [tune ...]         (from the repo root; no names: every tune)

The tunes themselves are in tunes.py, every note written out. This file holds the instruments (8-bit samples synthesised
here, and the recorded ones sample_bank.py made) and plays the part of the musicians: it turns a tune's sections into
patterns, with the phrasing a tracker musician would type in by hand: beats a little louder than the notes between them,
held notes that bloom into a gentle vibrato and are let go before the next one, and bass lines that walk to the next chord.
Writes audio/music/<name>.mod and audio/music/preview/<name>.mp3 (as the Amiga plays it: modplay.py), and checks the notes
as it goes: a melody note on a beat outside the chord, or a rub between two tunes, is reported.

Channels: 0 drums, 1 bass, 2 chords or a second tune (the sound effects borrow this one), 3 lead.
"""
import json
import os
import shutil
import struct
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from tools.audio import tunes

OUT = os.path.join(ROOT, "audio", "music")

# ProTracker's periods, C-1 to B-3 (finetune 0): note 0 is C-1, 12 is C-2 and 24 C-3.
PERIODS = [856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453,
           428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226,
           214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113]
C2_RATE = 7093789.2 / (428 * 2)     # a sample's playback rate at C-2 (PAL): about 8287 Hz


# --- instruments ----------------------------------------------------------------------------------------------------------

def _wave(kind, n):
    t = np.arange(n) / n
    if kind == "square":
        return np.where(t < 0.25, 1.0, -1.0)
    if kind == "pulse50":
        return np.where(t < 0.5, 1.0, -1.0)
    if kind == "saw":
        return 1.0 - 2.0 * t
    if kind == "tri":
        return 1.0 - 4.0 * np.abs(t - 0.5)
    if kind == "sine":
        return np.sin(2 * np.pi * t)
    raise ValueError(kind)


def pluck(kind, cycle, seconds, decay, sustain=0.0, harm=None):
    """A waveform `cycle` samples long (so C-2 plays it at C2_RATE / cycle Hz), repeated for `seconds`, dying away with time
    constant `decay`, to a floor of `sustain`; the last cycle loops so a held note doesn't stop dead (when sustain > 0)."""
    n = int(C2_RATE * seconds) // cycle * cycle
    w = _wave(kind, cycle)
    if harm is not None:
        w = w + harm[1] * _wave(harm[0], cycle // 2).repeat(1)[np.arange(cycle) % (cycle // 2)]
        w /= np.abs(w).max()
    a = np.tile(w, n // cycle)
    env = sustain + (1 - sustain) * np.exp(-np.arange(n) / (C2_RATE * decay))
    a = a * env
    loop = (n - cycle, cycle) if sustain > 0 else None
    return a, loop


def drum(kind):
    r = np.random.default_rng({"kick": 1, "snare": 2, "hat": 3}[kind])
    if kind == "kick":
        n = int(C2_RATE * 0.22)
        t = np.arange(n) / C2_RATE
        f = 50 + 120 * np.exp(-t / 0.03)
        a = np.sin(2 * np.pi * np.cumsum(f) / C2_RATE) * np.exp(-t / 0.08)
    elif kind == "snare":
        n = int(C2_RATE * 0.2)
        t = np.arange(n) / C2_RATE
        a = 0.7 * r.uniform(-1, 1, n) * np.exp(-t / 0.06) + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04)
    else:
        n = int(C2_RATE * 0.06)
        t = np.arange(n) / C2_RATE
        a = r.uniform(-1, 1, n)
        a = np.diff(a, prepend=0) * np.exp(-t / 0.015)
    return a / np.abs(a).max(), None


def _harmonic_cycle(n, amps):
    """One cycle `n` samples long with harmonic k at amplitude amps[k-1] (all in sine phase)."""
    t = np.arange(n) / n
    return sum(a * np.sin(2 * np.pi * (k + 1) * t) for k, a in enumerate(amps) if (k + 1) < n / 2)


def bass_sample():
    """A round, plucked bass: a soft-edged saw (eight harmonics falling at 1/k^1.3, so it has a growl the triangle hadn't
    but no fizz), a cycle of 64 samples (C-2 plays C3), dying to a sustained floor that loops."""
    cycle = 64
    w = _harmonic_cycle(cycle, [1 / k ** 1.3 for k in range(1, 9)])
    w /= np.abs(w).max()
    n = int(C2_RATE * 0.6) // cycle * cycle
    a = np.tile(w, n // cycle) * (0.3 + 0.7 * np.exp(-np.arange(n) / (C2_RATE * 0.22)))
    return a, (n - cycle, cycle)


# Chord pads: a whole chord in one sample, so one channel plays a full, held chord (the old Amiga trick). Root, third,
# fifth and octave are additive voices with a string-like spectrum; their pitches are whole numbers of cycles in the
# loop (MAJ_CYCLES / MIN_CYCLES of the root), which keeps each within 3 cents of equal temperament, so the pad neither
# beats against the tune nor wobbles. The timbre breathes slowly (each harmonic's level drifts around the loop), with
# no change of pitch. C-2 plays a pad on C3 (64-sample root cycle).
MAJ_CYCLES, MIN_CYCLES = 46, 32


def pad_sample(third, cycles):
    cycle = 64
    n = cycle * cycles
    t = np.arange(n)
    rng = np.random.default_rng(third)
    out = np.zeros(n)
    for semis, level in ((0, 1.0), (third, 0.8), (7, 0.8), (12, 0.6)):
        f_cycles = round(cycles * 2 ** (semis / 12))          # cycles of this voice in the loop
        for k in range(1, 40):
            if k * f_cycles >= n / 2 * 0.9:
                break
            amp = level / k ** 1.4
            drift = 1 + 0.35 * np.sin(2 * np.pi * (t / n) * rng.integers(1, 3) + rng.uniform(0, 2 * np.pi))
            out += amp * drift * np.sin(2 * np.pi * k * f_cycles * t / n + rng.uniform(0, 2 * np.pi))
    out /= np.abs(out).max()
    att = int(C2_RATE * 0.08)
    head = out[-att:] * np.linspace(0, 1, att) ** 2        # a soft start that runs on into the loop
    return np.concatenate([head, out]), (att, n)


INSTRUMENTS = [
    # name, sample, volume. Sample numbers in the module are these indices plus one.
    ("lead", pluck("square", 32, 0.7, 0.25, 0.25), 48),
    ("bass", bass_sample(), 56),
    ("chord", pluck("saw", 32, 0.5, 0.4, 0.5), 30),
    ("kick", drum("kick"), 64),
    ("padmaj", pad_sample(4, MAJ_CYCLES), 34),
    ("padmin", pad_sample(3, MIN_CYCLES), 34),
]


def _recorded():
    """The recorded instruments (CC0 orchestral and percussion samples) that tools/audio/sample_bank.py made."""
    d = os.path.join(ROOT, "audio", "samples")
    bank = json.load(open(os.path.join(d, "bank.json")))
    out = []
    for name, info in bank.items():
        a = np.fromfile(os.path.join(d, name + ".raw"), np.int8).astype(np.float64) / 127
        out.append((name, (a, tuple(info["loop"]) if "loop" in info else None), info["vol"]))
    return out, {n: i.get("note", 12) for n, i in bank.items()}, bank.get("timpani", {}).get("pc", 0)


_REC, DRUM_NOTE, TIMP_PC = _recorded()
INSTRUMENTS += _REC
assert len(INSTRUMENTS) <= 31
SAMPLE = {name: i + 1 for i, (name, _, _) in enumerate(INSTRUMENTS)}
VOLUME = {name: vol for name, _, vol in INSTRUMENTS}


# --- playing the score ----------------------------------------------------------------------------------------------------

# Where each instrument sounds: the octaves between middle C and what its sample gives at C-2 (note 12). The glockenspiel's
# notes are written an octave below where they sound, as in any orchestra's score.
OCTAVE = {"bass": -1, "flute": 1, "violin": 1, "strings": 1, "recorder": 1, "harp": 1, "glock": 1}
HELD = {"trumpet", "horn", "flute", "violin", "strings", "recorder", "organ", "lead"}     # these swell, and must be let go
NO_VIBRATO = {"organ", "lead"}
VIBRATO = (4, 9)                    # speed, and how far each way in hundredths of a semitone
NOTE_PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "E#": 5, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
           "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
# Drums: sample, volume. k kick, s snare (S loud, g ghost), h hat (H), m tambourine (M), c crash, t timpani (b soft).
DRUM = {"k": ("kick", 64), "s": ("rsnare", 44), "S": ("rsnare", 58), "g": ("rsnare", 13), "h": ("rhat", 22),
        "H": ("rhat", 34), "m": ("tamb", 20), "M": ("tamb", 32), "c": ("crash", 34), "t": ("timpani", 60),
        "b": ("timpani", 34)}


class Cell:
    __slots__ = ("note", "sample", "effect", "param")

    def __init__(self, note=None, sample=0, effect=0, param=0):
        self.note, self.sample, self.effect, self.param = note, sample, effect, param

    def free(self):
        return self.effect == 0 and self.param == 0

    def bytes(self):
        period = PERIODS[self.note] if self.note is not None else 0
        return bytes([(self.sample & 0xF0) | (period >> 8), period & 0xFF, ((self.sample & 0x0F) << 4) | self.effect,
                      self.param])


def table_note(pitch, inst):
    """A sounding pitch (semitones above C0) as a note of the period table for an instrument."""
    n = pitch - 36 - 12 * OCTAVE.get(inst, 0)
    assert 0 <= n <= 35, "%s can't play %d" % (inst, pitch)
    return n


def pitch_of(name):
    return NOTE_PC[name[:-1]] + 12 * int(name[-1])


def chord_of(name, up):
    """'Dm/F' -> (root, third, bass) as pitch classes and the third's size (3 minor, 4 major)."""
    name, _, low = name.partition("/")
    third = 3 if name.endswith("m") else 4
    root = (NOTE_PC[name.rstrip("m")] + up) % 12
    return root, third, (NOTE_PC[low] + up) % 12 if low else root


def timp_note(pc):
    """The note that plays the (tuned) timpani on a pitch class, kept within half an octave of its own pitch."""
    n = 12 + (pc - TIMP_PC) % 12
    return n - 12 if n > 17 else n


def _slide_speed(a, b, ticks):
    """The 3xx speed that takes note a to note b in at most `ticks` ticks (it stops exactly on b)."""
    return max(1, min(255, -(-abs(PERIODS[a] - PERIODS[b]) // ticks)))


def _vib_depth(note, cents):
    """The 4xy depth that swings a note about `cents` each way: ProTracker's depth is in period units (about 2 a step at
    the peak), so the same depth is far wider on a high note than on a low one."""
    return max(1, min(15, round(PERIODS[note] * (2 ** (cents / 1200) - 1) / 2)))


def parse_line(inst, text, up):
    """[(row, length, pitch or None, instrument, slur, accent)] of a tune written out (see tunes.py)."""
    out, row = [], 0
    for bar, chunk in enumerate(text.split("|")):
        for tok in chunk.split():
            if tok[0] == "(":
                inst = tok.strip("()")
                continue
            slur, accent = "~" in tok, ">" in tok
            name, ln = tok.lstrip("~>").split(":")
            out.append((row, int(ln), None if name == "r" else pitch_of(name) + up, inst, slur, accent))
            row += int(ln)
        assert row == 16 * (bar + 1), "bar %d of %r ends at row %d" % (bar + 1, text[:40], row)
    return out


def ladder(chord, lowest):
    """The chord's tones from a pitch upwards, whichever comes first at the bottom: from one chord to the next the hand
    hardly moves."""
    root, third, _ = chord
    tones = {(root + i) % 12 for i in (0, third, 7)}
    return [p for p in range(lowest, lowest + 36) if p % 12 in tones]


def runs(inst, pattern, octave, chords):
    """Broken chords as a line: the pattern's digits climb the chord (ladder), . holds and - rests."""
    pats, out = pattern.split(), []
    for bar, chord in enumerate(chords):
        pat = pats[bar % len(pats)]
        assert len(pat) == 16, pat
        starts = [i for i, ch in enumerate(pat) if ch != "."]
        for k, i in enumerate(starts):
            ln = (starts[k + 1] if k + 1 < len(starts) else 16) - i
            tone = None if pat[i] == "-" else ladder(chord[i // 8], 12 * octave)[int(pat[i])]
            out.append((bar * 16 + i, ln, tone, inst, False, False))
    return out


def play_line(rows, c, line, level, volumes):
    """A line on channel c, phrased: the first beat of a bar and long notes full, off-beats lighter; a gentle vibrato on
    held notes from their fourth row; a held note let go in its last row, so the next one speaks. A slurred note glides
    from the one before in two ticks and has no attack of its own."""
    prev = None
    for row, ln, pitch, inst, slur, accent in line:
        if pitch is None:
            rows[row][c] = Cell(None, 0, 0xC, 0)
            prev = None
            continue
        note = table_note(pitch, inst)
        beat = 1.0 if row % 16 == 0 or accent else 0.95 if row % 8 == 0 else 0.9 if row % 4 == 0 else 0.8
        if ln >= 6:
            beat = max(beat, 0.95)
        vol = max(1, min(64, round((volumes[inst] if level is None else level) * beat)))
        cell = rows[row][c] = Cell(note, SAMPLE[inst], 0xC, vol)
        if slur and prev is not None and abs(prev - note) <= 4:
            cell.sample, cell.effect, cell.param = 0, 3, _slide_speed(prev, note, 2)     # no sample: the volume carries on
        prev = note
        if inst not in HELD:
            continue
        shake = inst not in NO_VIBRATO and ln >= 6
        if shake:
            for k in range(row + 3, row + ln):
                rows[k][c] = Cell(None, 0, 4, (VIBRATO[0] << 4) | _vib_depth(note, VIBRATO[1]))
        if ln >= 3:                                    # five ticks of volume slide: down to about a third
            down = max(1, round(vol * 0.65 / 5))
            rows[row + ln - 1][c] = Cell(None, 0, 6 if shake else 0xA, min(15, down))


def play_section(sec, scale):
    """A section as rows of four Cells, with the chords of each bar's two halves and the lead's notes."""
    n = len(sec.chords)
    assert n % 4 == 0
    rows = [[Cell() for _ in range(4)] for _ in range(16 * n)]
    chords = []                                        # for each bar, the chord of its first and its second half
    for ch in sec.chords:
        two = ch.split(",")
        chords.append((chord_of(two[0], sec.up), chord_of(two[-1], sec.up)))
    lead = add_lead(rows, sec, chords)
    kind = sec.c2[0]
    if kind in SECOND:
        SECOND[kind](rows, sec, chords)
    add_bass(rows, sec, chords, scale)
    add_drums(rows, sec, chords)
    if kind == "echo":                                 # (it needs the finished lead and bass)
        add_echo(rows, sec.c2[1], sec.c2[2])
    return rows, chords, lead


def changes(chords, bar, i):
    """The chord changes on row i of the bar, in its middle."""
    return i == 8 and chords[bar][0] != chords[bar][1]


def add_lead(rows, sec, chords):
    if sec.lead[0] == "runs":
        _, inst, pattern, octave, level = sec.lead
        lead = runs(inst, pattern, octave, chords)
    else:
        inst, text, level = (sec.lead + (1.0,))[:3]
        lead = parse_line(inst, text, sec.up)
    end = lead[-1][0] + lead[-1][1]
    assert end == len(rows), "the lead is %d rows, not %d" % (end, len(rows))
    play_line(rows, 3, lead, None, {i: v * level for i, v in VOLUME.items()})
    return lead


def add_pad(rows, sec, chords):
    """Channel 2: held chords, struck where the pattern has an x and where the chord changes."""
    level, pattern = (sec.c2 + ("x...............",))[1:3]
    for r in range(len(rows)):
        bar, i = divmod(r, 16)
        ch, chord = pattern.ljust(16, ".")[i], chords[bar][i // 8]
        if ch == "x" or changes(chords, bar, i):
            rows[r][2] = Cell(12 + chord[0], SAMPLE["padmaj" if chord[1] == 4 else "padmin"], 0xC,
                              level if i == 0 else round(level * 0.85))
        elif ch == "-":
            rows[r][2] = Cell(None, 0, 0xC, 0)


def add_arpeggio(rows, sec, chords):
    """Channel 2: the chip arpeggio, one held note that flicks through the chord, a tone a tick. All three tones must be in
    the period table (the player stops at B-3), or the chord comes out wrong."""
    _, lowest, pattern = (sec.c2 + ("x...............",))[:3]
    for r in range(len(rows)):
        bar, i = divmod(r, 16)
        a, b, c = ladder(chords[bar][i // 8], pitch_of(lowest) + sec.up)[:3]
        table_note(c, "chord")
        cell = rows[r][2] = Cell(None, 0, 0, (b - a) << 4 | (c - a))
        if i == 0 or pattern[i] == "x" or changes(chords, bar, i):
            cell.note, cell.sample = table_note(a, "chord"), SAMPLE["chord"]


def add_harp(rows, sec, chords):
    """Channel 2: broken chords."""
    _, inst, pattern, octave, level = sec.c2
    play_line(rows, 2, runs(inst, pattern, octave, chords), level, VOLUME)


def add_line(rows, sec, chords):
    """Channel 2: a second melody."""
    _, inst, text, level = sec.c2
    second = parse_line(inst, text, sec.up)
    assert second[-1][0] + second[-1][1] == len(rows)
    play_line(rows, 2, second, level, VOLUME)


SECOND = {"pad": add_pad, "arp": add_arpeggio, "harp": add_harp, "line": add_line}


def low(pc):
    """A bass note: in the octave from D (the lowest that speaks well on a small speaker)."""
    return pc if pc >= 2 else pc + 12


def add_bass(rows, sec, chords, scale):
    """Channel 1: the chords' roots (and 3, 5, 8: other notes of the chord; 4 the fifth below) in the section's pattern."""
    pats = sec.bass.split()
    assert all(len(p) == 16 for p in pats), pats
    steps = sorted((NOTE_PC[s] + sec.up) % 12 for s in scale.split())
    for r in range(len(rows)):
        bar, i = divmod(r, 16)
        ch, chord = pats[bar % len(pats)][i], chords[bar][i // 8]
        if ch == "." and not changes(chords, bar, i):
            continue
        if ch == "-":
            rows[r][1] = Cell(None, 0, 0xC, 0)
            continue
        root = low(chord[2])
        if ch == "n":
            note = step_towards(root, low(chords[(bar + 1) % len(chords)][0][2]), steps)
        else:
            note = root + {"0": 0, ".": 0, "3": chord[1], "5": 7, "8": 12, "4": -5 if root >= 5 else 7}[ch]
        rows[r][1] = Cell(note, SAMPLE["bass"], 0xC, 50 if i % 8 == 0 else 45 if i % 4 == 0 else 38)


def step_towards(root, to, steps):
    """The step of the scale next to the coming root, on this one's side of it."""
    side = -1 if root <= to and to > 2 else 1
    note = to + side
    while note % 12 not in steps:
        note += side
    return note if note >= 0 else note + 12


def add_drums(rows, sec, chords):
    """Channel 0: the section's patterns bar by bar, the fill in its last; a run of r is a roll that swells."""
    pats, bars = sec.drums.split(), len(chords)
    for bar in range(bars):
        pat = sec.fill if sec.fill and bar == bars - 1 else pats[bar % len(pats)]
        assert len(pat) == 16, pat
        rolls = [i for i, ch in enumerate(pat) if ch == "r"]
        for i, ch in enumerate(pat):
            if ch == ".":
                continue
            if ch == "r":
                s, vol = "rsnare", round(12 + 34 * (i - rolls[0] + 1) / (rolls[-1] - rolls[0] + 1))
            else:
                s, vol = DRUM[ch]
            note = timp_note(chords[bar][i // 8][0]) if s == "timpani" else DRUM_NOTE.get(s, 12)
            rows[bar * 16 + i][0] = Cell(note, SAMPLE[s]) if vol == VOLUME[s] else Cell(note, SAMPLE[s], 0xC, vol)


def add_echo(rows, d, vol):
    """The echo: the lead again on channel 2, `d` rows later at volume `vol`. Wherever its note would make a second, a
    tritone or a seventh with the lead's or the bass's note at that moment, or is the very note the lead is playing, it
    is cut instead (two copies a few rows apart sound wobbly)."""
    n = len(rows)

    def sounding(c):
        out, cur = [], None
        for i in range(n):
            if rows[i][c].note is not None:
                # As it sounds, for the interval: the octave between the instruments doesn't matter to it.
                cur = rows[i][c].note
            out.append(cur)
        return out

    lead_at, bass_at = sounding(3), sounding(1)

    def bad(note, i):
        if lead_at[i] is not None and ((note - lead_at[i]) % 12 in HARSH or note == lead_at[i]):
            return True
        return bass_at[i] is not None and (note - bass_at[i]) % 12 in HARSH

    cur = None
    for i in range(n):
        src = rows[i - d][3] if i >= d else Cell()
        if src.note is not None:
            cur = src.note
            if bad(cur, i):
                rows[i][2] = Cell(None, 0, 0xC, 0)
                cur = None
            else:
                rows[i][2] = Cell(cur, src.sample or rows[i - d - 1][3].sample or SAMPLE["flute"], 0xC, vol)
        elif cur is not None and (rows[i][3].note is not None or rows[i][1].note is not None) and bad(cur, i):
            rows[i][2] = Cell(None, 0, 0xC, 0)                   # the lead or the bass moved under it: stop
            cur = None


HARSH = {1, 2, 6, 10, 11}          # interval classes an echo mustn't make against the lead or the bass


def check(name, key, sec, rows, chords, lead):
    """Reports melody notes on a beat that aren't in the chord, and rows where the lead and a second line rub."""
    names = "C C# D Eb E F F# G Ab A Bb B".split()
    for row, ln, pitch, inst, *_ in lead:
        if pitch is None or not (row % 4 == 0 or ln >= 4):
            continue
        root, third, _ = chords[row // 16][row % 16 // 8]
        if (pitch - root) % 12 not in (0, third, 7):
            print("  %s %s bar %d row %d: %s isn't in %s" % (name, key, row // 16 + 1, row % 16, names[pitch % 12],
                                                             sec.chords[row // 16]))
    if sec.c2[0] != "line":
        return
    def line_at(line):
        at = {}
        for row, ln, pitch, *_ in line:
            for k in range(row, row + ln):
                at[k] = pitch
        return at
    second = parse_line(sec.c2[1], sec.c2[2], sec.up)
    a, b = line_at(lead), line_at(second)
    for row, ln, pitch, *_ in second:
        root, third, _ = chords[row // 16][row % 16 // 8]
        if pitch is not None and row % 4 == 0 and (pitch - root) % 12 not in (0, third, 7):
            print("  %s %s bar %d row %d: second line's %s isn't in %s" % (name, key, row // 16 + 1, row % 16,
                                                                          names[pitch % 12], sec.chords[row // 16]))
    for r in range(0, len(rows)):
        if a[r] is not None and b[r] is not None and (a[r] - b[r]) % 12 in (1, 6, 11) and (r % 4 == 0 or r % 2 == 0):
            print("  %s %s bar %d row %d: %s against %s" % (name, key, r // 16 + 1, r % 16, names[a[r] % 12], names[b[r] % 12]))


def write_mod(path, title, patterns, order, tempo, restart=None):
    """A ProTracker M.K. module: the title, 31 sample headers, the order, the patterns, the samples. `restart`: the
    position the song jumps back to at its end (a B effect on the last row), when that isn't the start."""
    data = bytearray()
    data += title.encode("ascii")[:20].ljust(20, b"\0")
    samples = []
    for name, (a, loop_pts), vol in INSTRUMENTS:
        s = np.clip(np.round(a * 127), -128, 127).astype(np.int8)
        if len(s) % 2:
            s = np.append(s, np.int8(0))
        s[:2] = 0                     # ProTracker's habit: the first word is silence
        samples.append(s)
        rep, rlen = (loop_pts[0] // 2, loop_pts[1] // 2) if loop_pts else (0, 1)
        data += name.encode()[:22].ljust(22, b"\0")
        data += struct.pack(">HBBHH", len(s) // 2, 0, vol, rep, rlen)
    for _ in range(31 - len(INSTRUMENTS)):
        data += b"\0" * 22 + struct.pack(">HBBHH", 0, 0, 0, 0, 1)
    data += bytes([len(order), 127])
    data += bytes(order).ljust(128, b"\0")
    data += b"M.K."
    last = patterns[order[-1]]
    if restart:
        c = next(c for c in (1, 0, 2, 3) if last[63][c].free())
        last[63][c].effect, last[63][c].param = 0xB, restart
    for pi, rows in enumerate(patterns):
        assert len(rows) == 64
        for ri, row in enumerate(rows):
            cells = list(row)
            if pi == order[0] and ri == 0:
                # The tempo, on the first row, on a channel with no effect there.
                k = next(k for k in (0, 1, 2, 3) if cells[k].free())
                cells[k] = Cell(cells[k].note, cells[k].sample, 0xF, tempo)
            for c in cells:
                data += c.bytes()
    for s in samples:
        data += s.tobytes()
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


def build(name, tune):
    """The tune's patterns, order and restart position. A pattern that comes back is stored once."""
    pats, index, where = [], {}, {}
    keys = tune["order"].split()
    for k in dict.fromkeys(keys):
        rows, chords, lead = play_section(tune["sections"][k], tune["scale"])
        check(name, k, tune["sections"][k], rows, chords, lead)
        index[k] = []
        for i in range(0, len(rows), 64):
            pat = rows[i:i + 64]
            data = b"".join(c.bytes() for row in pat for c in row)
            if data not in where:
                where[data] = len(pats)
                pats.append(pat)
            index[k].append(where[data])
    order = [n for k in keys for n in index[k]]
    restart = sum(len(index[k]) for k in keys[:tune["loop"]]) if tune["loop"] else None
    # The ending stops: its last row cuts every channel that is free there (the game stops it at the song's end).
    if tune["loop"] is None:
        for c in range(4):
            if pats[order[-1]][63][c].note is None:
                pats[order[-1]][63][c] = Cell(None, 0, 0xC, 0)
    return pats, order, restart


def main():
    from tools.audio import modplay
    prev = os.path.join(OUT, "preview")
    os.makedirs(prev, exist_ok=True)
    for name in sys.argv[1:] or tunes.TUNES:
        tune = tunes.TUNES[name]
        pats, order, restart = build(name, tune)
        path = os.path.join(OUT, name + ".mod")
        size = write_mod(path, "fireblade " + name, pats, order, tune["tempo"], restart)
        data = open(path, "rb").read()
        secs = len(modplay.play(data)[0]) / 50
        print("%-9s %6d bytes  %2d patterns, %3d s, order %s%s" % (name, size, len(pats), secs, order,
                                                                   "  loops to %d" % restart if restart else ""))
        wav = os.path.join(prev, name + ".wav")
        modplay.write_wav(wav, modplay.render(data, loops=False))
        if shutil.which("ffmpeg"):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "libmp3lame", "-q:a", "2",
                            os.path.join(prev, name + ".mp3")], check=False)
            os.remove(wav)


if __name__ == "__main__":
    main()
