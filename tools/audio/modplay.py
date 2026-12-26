#!/usr/bin/env python3
"""The game's ProTracker player (amiga/mod.c) in Python: the same effects, tick for tick, so a tune can be heard and
measured here exactly as the Amiga plays it, without openmpt123.

    python3 tools/audio/modplay.py audio/music/title.mod out.wav [seconds]

play(data) yields, for each 50 Hz tick, the four channels' state (sample number, the period Paula plays, the volume and
whether the note was struck on this tick). render(data) turns that into 16-bit stereo at 44.1 kHz the way Paula does
(each channel steps through its 8-bit sample at 3546895 / period Hz, no interpolation; channels 0 and 3 left, 1 and 2
right). The game switches the A1200's "LED" low-pass filter off, so by default nothing is filtered here either.
make_mods.py uses it for the previews and the Godot build's music; measure.py uses play() to look for sour notes.

The tempo is not quite ProTracker's: mod.c gives every beat (four rows of six ticks) a whole number of 50 Hz frames, the
nearest to what Fxx asks for, so that each beat is exactly as long as the last.
"""
import math
import struct
import sys
import wave

import numpy as np

PAULA = 3546895
OVER = 4
PERIODS = [856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453,
           428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226,
           214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113]
VIB = [0, 24, 49, 74, 97, 120, 141, 161, 180, 197, 212, 224, 235, 244, 250, 253,
       255, 253, 250, 244, 235, 224, 212, 197, 180, 161, 141, 120, 97, 74, 49, 24]


def samples_of(data, bank=None):
    """{number: (name, bytes, len_words, vol, rep_words, replen_words)} from a module (samples after the patterns, or in
    `bank`)."""
    npat = max(data[952:952 + 128]) + 1
    sd = bank if bank is not None else data[1084 + npat * 1024:]
    out, off = {}, 0
    for i in range(1, 32):
        h = data[20 + (i - 1) * 30:20 + i * 30]
        name = h[:22].split(b"\0")[0].decode("ascii", "replace")
        ln, _, vol, rep, rl = struct.unpack(">HBBHH", h[22:30])
        out[i] = (name, np.frombuffer(sd[off:off + ln * 2], np.int8), ln, min(vol, 64), rep, rl)
        off += ln * 2
    return out


def _find_note(per):
    for i, p in enumerate(PERIODS):
        if p <= per:
            return i
    return 35


class Channel:
    """One of the four: what is struck on it, and what the effects do to it."""

    def __init__(self, samples):
        self.samples = samples
        self.sample = self.period = self.out = self.volume = 0      # out: the period Paula plays
        self.effect = self.param = 0
        self.target = self.slide = 0                                # tone portamento
        self.vib_pos = self.vib_speed = self.vib_depth = 0
        self.late_sample = self.late_period = 0                     # a note delay's
        self.struck = 0

    def take_sample(self, sample):
        if sample:
            self.sample, self.volume = sample, self.samples[sample][3]

    def start(self, sample, period):
        self.take_sample(sample)
        if period:
            self.period = self.out = period
            self.struck = 1
            self.vib_pos = 0

    def volume_slide(self, par):
        self.volume = max(0, min(64, self.volume + ((par >> 4) if par >> 4 else -(par & 15))))

    def portamento(self):
        if not self.target:
            return
        if self.period < self.target:
            self.period += self.slide
            there = self.period >= self.target
        else:
            self.period -= self.slide
            there = self.period <= self.target
        if there:
            self.period, self.target = self.target, 0
        self.out = self.period

    def vibrato(self):
        d = (VIB[self.vib_pos & 31] * self.vib_depth) >> 7
        self.out = self.period + (-d if self.vib_pos & 32 else d)
        self.vib_pos = (self.vib_pos + self.vib_speed) & 63

    def arpeggio(self, tick):
        k = tick % 3
        add = self.param >> 4 if k == 1 else self.param & 15 if k == 2 else 0
        self.out = PERIODS[min(35, _find_note(self.period) + add)] if add else self.period

    def row(self, cell):
        """A row's cell: its note, and what its effect does at once. Returns the effect if it is the song's to do (B, D, F)."""
        sample = (cell[0] & 0xF0) | (cell[2] >> 4)
        period = ((cell[0] & 0x0F) << 8) | cell[1]
        e, p = self.effect, self.param = cell[2] & 0x0F, cell[3]
        self.out = self.period
        if e == 0xE and p >> 4 == 0xD and p & 15:
            self.late_period, self.late_sample = period, sample
            return None
        if e in (3, 5):
            self.take_sample(sample)
            if period:
                self.target = period
            if e == 3 and p:
                self.slide = p
        else:
            self.start(sample, period)
        if e == 4:
            self.vib_speed = p >> 4 or self.vib_speed
            self.vib_depth = p & 15 or self.vib_depth
        elif e == 0xC:
            self.volume = min(p, 64)
        elif e == 0xE:
            self.fine(p >> 4, p & 15)
        return e if e in (0xB, 0xD, 0xF) else None

    def fine(self, x, y):
        """Exy, on the row's first tick."""
        if x == 1:
            self.period = self.out = max(113, self.period - y)
        elif x == 2:
            self.period = self.out = min(856, self.period + y)
        elif x == 0xA:
            self.volume_slide(y << 4)
        elif x == 0xB:
            self.volume_slide(y)
        elif x == 0xC and not y:
            self.volume = 0

    def between(self, tick):
        """What the row's effect does on each tick after the first."""
        e, p = self.effect, self.param
        if e == 0 and p:
            self.arpeggio(tick)
        elif e == 1:
            self.period = self.out = max(113, self.period - p)
        elif e == 2:
            self.period = self.out = min(856, self.period + p)
        elif e == 0xE and tick == p & 15:
            if p >> 4 == 0xC:
                self.volume = 0
            elif p >> 4 == 0xD:
                self.start(self.late_sample, self.late_period)
        if e in (3, 5):
            self.portamento()
        if e in (4, 6):
            self.vibrato()
        if e in (5, 6, 0xA):
            self.volume_slide(p)


class Song:
    """The module as mod.c steps through it: its place (position in the order, row, tick of the row) and its speed."""

    def __init__(self, data, samples, loops):
        self.data, self.loops = data, loops
        self.length, self.order = data[950], data[952:952 + 128]
        self.channels = [Channel(samples) for _ in range(4)]
        self.pos = self.row = self.tick = 0
        self.speed, self.beat, self.acc = 6, 24, 0      # beat: frames for 24 ticks
        self.jump = None                                # (position, row) to go to after this row
        self.seen = set()
        self.playing = True

    def frame(self):
        """A 50 Hz frame: the ticks of the song that fall in it."""
        self.acc += 24
        while self.acc >= self.beat and self.playing:
            self.acc -= self.beat
            if self.tick == 0:
                if (self.pos, self.row) in self.seen and not self.loops:
                    self.playing = False
                    return
                self.seen.add((self.pos, self.row))
                self.start_row()
            else:
                for c in self.channels:
                    c.between(self.tick)
            self.tick += 1
            if self.tick >= self.speed:
                self.next_row()

    def start_row(self):
        base = 1084 + self.order[self.pos] * 1024 + self.row * 16
        for i, c in enumerate(self.channels):
            e = c.row(self.data[base + i * 4:base + i * 4 + 4])
            p = c.param
            if e == 0xB:
                self.jump = p, 0
            elif e == 0xD:
                self.jump = self.jump[0] if self.jump else self.pos + 1, (p >> 4) * 10 + (p & 15)
            elif e == 0xF and p:
                if p < 32:
                    self.speed = p
                else:
                    self.beat, self.acc = (6000 // p + 1) // 2, 0        # 3000 / p, rounded

    def next_row(self):
        self.tick = 0
        if self.jump:
            (self.pos, self.row), self.jump = self.jump, None
        else:
            self.row += 1
            if self.row >= 64:
                self.row, self.pos = 0, self.pos + 1
        if self.pos >= self.length:
            self.playing = self.loops
            self.pos = 0


def play(data, bank=None, loops=False, max_ticks=None, trace=None):
    """Ticks of the module as mod.c plays them: a list per tick of four (sample, period out, volume, struck) tuples.
    `trace`, a list, gets the song position of each tick."""
    samples = samples_of(data, bank)
    song, frames = Song(data, samples, loops), []
    while song.playing and not (max_ticks and len(frames) >= max_ticks):
        song.frame()
        if not song.playing and not frames:
            break
        frames.append([(c.sample, c.out or 428, c.volume, c.struck) for c in song.channels])
        if trace is not None:
            trace.append(song.pos)
        for c in song.channels:
            c.struck = 0
    return frames, samples


def render(data, bank=None, seconds=None, rate=44100, mute=(), led=False, loops=None):
    """16-bit stereo PCM (numpy int16, shape (n, 2)) of the module as Paula plays it."""
    max_ticks = int(seconds * 50) if seconds else None
    frames, smp = play(data, bank, loops=bool(seconds) if loops is None else loops, max_ticks=max_ticks)
    per_frame = rate / 50.0
    n = int(len(frames) * per_frame)
    out = np.zeros((n, 2))
    for c in range(4):
        if c in mute:
            continue
        side = 0 if c in (0, 3) else 1
        buf = np.zeros(n)
        cur = None          # (data, position in samples, loop start, loop len)
        for f, fr in enumerate(frames):
            s, per, vol, trig = fr[c]
            a, b = int(f * per_frame), int((f + 1) * per_frame)
            if trig and s and smp[s][2]:
                _, d, ln, _, rep, rl = smp[s]
                cur = [d.astype(np.float64), 0.0, rep * 2, rl * 2 if rl > 1 else 0, ln * 2]
            if cur is None or vol == 0:
                if cur is not None:
                    cur[1] += (b - a) * PAULA / per / rate
                continue
            d, p, ls, ll, end = cur
            step = PAULA / per / rate
            idx = p + step * np.arange(b - a)
            if ll:
                over = idx >= end
                idx = np.where(over, ls + np.mod(idx - end, ll), idx)
            else:
                idx = np.where(idx >= end, -1, idx)
            # Paula holds each byte until the next: take several looks at it per output sample and average them, so
            # the steps' overtones above hearing don't fold back as noise.
            vals = np.zeros(b - a)
            for k in range(OVER):
                pos_i = np.floor(idx + step * k / OVER).astype(np.int64)
                if ll:
                    top = ls + ll if cur[4] == ls + ll else end
                    pos_i = np.where(pos_i >= top, pos_i - top + ls, pos_i)
                else:
                    pos_i = np.where((idx < 0) | (pos_i >= end), -1, pos_i)
                vals += np.where(pos_i >= 0, d[np.clip(pos_i, 0, len(d) - 1)], 0.0)
            vals /= OVER
            buf[a:b] = vals * vol / 64.0
            np_ = p + step * (b - a)
            if ll and np_ >= end:
                np_ = ls + math.fmod(np_ - end, ll)
                cur[4] = ls + ll
            cur[1] = np_
        out[:, side] += buf
    out /= 128.0 * 2
    if led:
        out = _led(out, rate)
    # A little of each side in the other, as most people listen to Amiga stereo on headphones or one speaker.
    mix = out * 0.8 + out[:, ::-1] * 0.2
    return np.clip(mix * 32767 * 0.9, -32768, 32767).astype(np.int16)


def loop_start(data):
    """Seconds into the song where it starts again when it loops (a B jump at its end; 0 without one)."""
    last = data[952 + data[950] - 1]
    target = 0
    for c in range(4):
        r = data[1084 + last * 1024 + 63 * 16 + c * 4:][:4]
        if r[2] & 15 == 0xB:
            target = r[3]
    if not target:
        return 0.0
    trace = []
    play(data, trace=trace)
    return trace.index(target) / 50.0


def _led(x, rate):
    """The A1200's switchable output filter: a 12 dB/octave Butterworth low-pass at about 3.3 kHz."""
    fc = 3275.0
    w = math.tan(math.pi * fc / rate)
    k = 1 / (1 + math.sqrt(2) * w + w * w)
    b0 = w * w * k
    b1, b2 = 2 * b0, b0
    a1 = 2 * (w * w - 1) * k
    a2 = (1 - math.sqrt(2) * w + w * w) * k
    y = np.zeros_like(x)
    for c in range(x.shape[1]):
        xs = x[:, c]
        try:
            from scipy.signal import lfilter
            y[:, c] = lfilter([b0, b1, b2], [1, a1, a2], xs)
        except ImportError:
            x1 = x2 = y1 = y2 = 0.0
            yc = y[:, c]
            for i, v in enumerate(xs):
                o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
                x2, x1, y2, y1 = x1, v, y1, o
                yc[i] = o
    return y


def write_wav(path, pcm, rate=44100):
    w = wave.open(path, "wb")
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(rate)
    w.writeframes(pcm.tobytes())
    w.close()


if __name__ == "__main__":
    d = open(sys.argv[1], "rb").read()
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else None
    write_wav(sys.argv[2], render(d, seconds=secs))
