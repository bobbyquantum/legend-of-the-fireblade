"""The game's tunes, written out: every note of every tune is here. make_mods.py turns them into ProTracker modules.

Two themes run through the whole game:

- **Kaela's theme**, from the title: D A . A F E | D F Bb A: up a fifth, then down by step. It comes back in the burning
  village's middle, on the forest's horn, in the mountains, dark in the keep, at double speed for the last boss, and in D major
  at the end.
- **Her sister's theme** (ice): the same tune upside down, A D . D F G | F D Bb C. The two were written to fit together,
  so in the last battle and the ending they play at once.

How a tune is written
---------------------
tempo   beats a minute. The player rounds it to a whole number of frames a beat (3000 / tempo), so beats never jitter.
scale   the notes the bass may walk through on its way to the next chord ("n" in a bass pattern).
order   the sections in playing order; `loop` is the index in it where the tune starts again (None: it plays once).

A section is S(chords, lead, ...): chords, one a bar ("Dm", "F", "C/E" for another bass note, "Em,A" for half a bar
each); 4, 8 or 16 bars.

lead    (instrument, notes, level). Notes are name+octave:rows, as they sound (C4 is middle C), 16 rows to a bar, bars
        between "|". r is a rest. "~" in front slurs (a quick glide from the note before), ">" accents. "(horn)" changes
        the instrument from there on. ("runs", instrument, pattern, octave, level) plays broken chords instead.
c2      channel 2, under the lead (the sound effects borrow this channel, so nothing vital goes here):
        ("pad", level[, pattern]) the chord pads, struck where the pattern has an x (. holds, - stops);
        ("harp", instrument, pattern, octave, level) broken chords: 0 the first chord tone from
        that octave's C upwards, 1 the next, 3 an octave over 0 ...;
        ("arp", lowest note[, pattern]) the chip arpeggio: one note flicking through the chord from that note upwards,
        struck where the pattern has an x;
        ("line", instrument, notes, level) a second tune; ("echo", rows, level) the lead again, late and quiet.
bass    a pattern of 16 rows a bar: 0 root, 3 third, 5 fifth, 8 octave, 4 the fifth below, n a step towards the next
        chord's root, - stop, . hold. Several patterns, separated by spaces, go round bar by bar.
drums   the same with k kick, s snare, S loud snare, g ghost snare, h hat, H loud hat, m tambourine, M loud tambourine,
        c crash, t timpani on the chord's root, b soft timpani, r snare roll (gets louder through the section's last bar).
fill    the last bar's drums.
"""


class S:
    def __init__(self, chords, lead, c2=None, bass=None, drums=None, fill=None, up=0):
        self.chords, self.lead, self.c2, self.bass, self.drums, self.fill = chords.split(), lead, c2, bass, drums, fill
        self.up = up            # semitones everything is moved up


# --- the title ----------------------------------------------------------------------------------------------------------
# Kaela's theme. I, A, A2 and B are its first version, note for note: they stay as they are. Added since are the
# horn that answers it, C (the theme alone on a flute, in the major) and the last time through, a tone higher.
THEME_CHORDS = "Dm Bb F C Dm Bb Gm A"
THEME = """D4:6 A4:2 A4:4 F4:2 E4:2 | D4:4 F4:4 Bb4:6 A4:2 | A4:6 C5:2 C5:4 A4:2 F4:2 | G4:12 E4:2 G4:2 |
           D5:6 C5:2 A4:4 F4:2 A4:2 | Bb4:6 A4:2 F4:4 D4:2 F4:2 | G4:4 Bb4:4 D5:6 C5:2 | A4:12 G4:2 E4:2"""
THEME_END_CHORDS = "Dm Bb F C Dm Bb A Dm"
THEME_END = """D4:6 A4:2 A4:4 F4:2 E4:2 | D4:4 F4:4 Bb4:6 A4:2 | A4:6 C5:2 C5:4 A4:2 F4:2 | G4:12 E4:2 G4:2 |
               D5:6 C5:2 A4:4 F4:2 A4:2 | Bb4:6 A4:2 F4:4 D4:2 F4:2 | E4:4 A4:4 C#5:4 E5:4 | D5:16"""
HORN_ANSWER = """F3:8 A3:8 | F3:8 D4:8 | C4:8 F3:4 A3:4 | C4:4 E4:4 G4:4 E4:4 | F4:8 D4:8 | D4:8 Bb3:8 |
                 C#4:8 E4:4 C#4:4 | D4:4 F4:4 A4:4 F4:4"""
MARCH = "t.hgs.h.k.kgs.hg k.hgs.h.k.kgs.hg"

TITLE = dict(tempo=111, scale="D E F G A Bb C C#", loop=1, order="I A A2 B A3 C A4", sections=dict(
    I=S("Dm Bb C A", ("trumpet", """D4:2 D4:2 D4:2 A4:10 | D4:2 D4:2 F4:2 Bb4:10 | E4:2 E4:2 G4:2 C5:10 |
                                    E4:2 E4:2 A4:2 C#5:10"""),
        ("pad", 34), "0.......0.......", "t.......b....... t.......b...b...", "t.......rrrrrrrr"),
    A=S(THEME_CHORDS, ("trumpet", THEME), ("pad", 32), "0...5...0...5.n.", "t.h.s.h.k.k.s.h.", "t.h.s.h.k.ksksgs"),
    A2=S(THEME_END_CHORDS, ("trumpet", THEME_END), ("line", "horn", HORN_ANSWER, 34), "0...5...0.8.5.n.", MARCH,
         "t...s...k.s.ssSS"),
    B=S("Bb F Gm Dm Bb F Gm A", ("trumpet", """
        D5:12 C5:2 Bb4:2 | C5:12 A4:2 F4:2 | Bb4:6 A4:2 G4:8 | A4:16 |
        F5:6 D5:2 Bb4:4 D5:4 | C5:6 A4:2 F4:4 A4:4 | G4:4 Bb4:4 D5:4 G5:4 | E5:8 C#5:4 A4:4"""),
        ("harp", "harp", "0.1.2.3.4.3.2.1.", 4, 46), "0.......5...8...", "t...h...s...h.h.", "t...h...s.r.rrrr"),
    A3=S(THEME_END_CHORDS, ("trumpet", THEME_END), ("pad", 34, "x.....x.x...x..."), "0..05...0..05.n.", MARCH, "t...s...k...s..."),
    # The theme in the major, quiet: a flute over a harp, then the violins take it up and the drums come back.
    C=S("F C Dm Bb F C Gm A", ("flute", """
        F5:6 C6:2 C6:4 A5:2 G5:2 | E5:4 G5:4 C6:6 Bb5:2 | A5:6 D6:2 D6:4 A5:2 F5:2 | Bb5:12 A5:2 G5:2 | (violin)
        A5:6 C6:2 F6:4 C6:2 A5:2 | G5:4 C6:4 E6:6 D6:2 | D6:4 Bb5:4 G5:4 Bb5:4 | A5:4 C#6:4 E6:8""", 0.8),
        ("harp", "harp", "0.1.2.3.4.3.2.1.", 4, 42), "0.......5.......",
        "................ ................ ................ ................ b............... b.......b....... "
        "b...b...b...b... b.b.b.b.rrrrrrrr", "b.b.b.b.rrrrrrrr"),
    # The last time: a tone higher, everything in; its last bar swings the key back to D minor for the loop.
    A4=S("Dm Bb F C Dm Bb A Dm,G", ("trumpet", """
        D4:6 A4:2 A4:4 F4:2 E4:2 | D4:4 F4:4 Bb4:6 A4:2 | A4:6 C5:2 C5:4 A4:2 F4:2 | G4:12 E4:2 G4:2 |
        D5:6 C5:2 A4:4 F4:2 A4:2 | Bb4:6 A4:2 F4:4 D4:2 F4:2 | E4:4 A4:4 C#5:4 E5:4 | D5:8 B4:4 G4:4""", 1.08),
        ("line", "horn", """F3:8 A3:8 | F3:8 D4:8 | C4:8 F3:4 A3:4 | C4:4 E4:4 G4:4 E4:4 | F4:8 D4:8 | D4:8 Bb3:8 |
                            C#4:8 E4:4 C#4:4 | F4:4 D4:4 B3:4 D4:4""", 38),
        "0.005.0.0.005.n.", "tghgSghgkgkgSghg", "t.k.S...k.s.ssSS", up=2),
))

# --- the burning village: a race through the fire, in A minor --------------------------------------------------------------
# The hook (A) and its answer (B) are the first version's, note for note and in its octave (keep them): a violin high over a
# chip arpeggio. The tune starts with the two just as they always were; the variety comes after.
VILLAGE_HOOK = """>C6:3 >C6:3 >F6:2 A6:4 A6:4 | A6:2 ~B6:2 ~A6:2 D6:2 ~C6:4 A6:4 |
                  >B6:3 >B6:3 >E6:2 G6:4 G6:4 | B6:2 G6:2 E6:4 E6:8"""
VILLAGE_RUN = "k.mksmk.k.mks.ms"
VILLAGE = dict(tempo=143, scale="A B C D E F G G#", loop=0, order="A A2 B A3 K A4 B2", sections=dict(
    A=S("Am F G Em", ("violin", VILLAGE_HOOK, 0.85), ("arp", "A4"), "0.8.5.8.0.8.5.8.",
        "c.mksmk.k.mks.ms k.mksmk.k.mks.ms k.mksmk.k.mks.ms k.mksmk.k.mks.ms"),
    A2=S("Am F G Em", ("violin", VILLAGE_HOOK, 0.85), ("arp", "A4"), "0.8.5.8.0.8.5.8.", VILLAGE_RUN, "k.mksmk.k.mkssSS"),
    B=S("Am F G Em", ("violin", """
        E6:2 C6:2 C6:4 E6:2 ~F6:2 ~E6:4 | C6:8 A6:8 | D6:2 B6:2 B6:4 D6:2 E6:2 D6:4 | B6:2 G6:2 E6:4 E6:8""", 0.85),
        ("pad", 26), "0.8.5.8.0.8.5.8. 0.8.5.8.0.8.5.n.", "c.mksmk.k.mks.ms k.mksmk.k.mks.ms k.mksmk.k.mks.ms", "k.mksmk.k.s.ssSS"),
    # The hook again, the chords now struck with it.
    A3=S("Am F G Em", ("violin", VILLAGE_HOOK, 0.85), ("arp", "A4", "x..x..x.x...x..."), "0.8.5.8.0.8.5.8.",
         "c.mksmk.k.mks.ms k.mksmk.k.mks.ms k.mksmk.k.mks.ms", "k.k.s.k.ssssSSSS"),
    # Kaela's theme over the same run: she is getting out.
    K=S("Am F C G Am F Dm E", ("trumpet", """
        A4:6 E5:2 E5:4 C5:2 B4:2 | A4:4 C5:4 F5:6 E5:2 | E5:6 G5:2 G5:4 E5:2 C5:2 | D5:12 B4:2 D5:2 |
        A5:6 G5:2 E5:4 C5:2 E5:2 | F5:6 E5:2 C5:4 A4:2 C5:2 | D5:4 F5:4 A5:6 G5:2 | G#5:8 E5:4 B4:4"""),
        ("arp", "A4"), "0.8.5.8.0.8.5.8. 0.8.5.8.0.8.5.n.",
        "c.hks.hkk.hks.hg k.hks.hkk.hks.hg k.hks.hkk.hks.hg k.hks.hkk.hks.hg "
        "k.hks.hkk.hks.hg k.hks.hkk.hks.hg k.hks.hkk.hks.hg", "k.s.k.s.ssssSSSS"),
    # Home again, with a second violin under the first.
    A4=S("Am F G Em", ("violin", VILLAGE_HOOK, 0.85), ("line", "violin", """
        >A5:3 >A5:3 >C6:2 E6:4 E6:4 | F6:2 ~G6:2 ~F6:2 A5:2 A5:4 F6:4 | >G6:3 >G6:3 >B5:2 D6:4 D6:4 | G6:2 E6:2 B5:4 B5:8""", 26),
        "0.8.5.8.0.8.5.8.", "c.mksmk.k.mks.ms k.mksmk.k.mks.ms k.mksmk.k.mks.ms", "k.mksmk.k.mkssSS"),
    # Its last bar turns to E major, which wants to go home to the start.
    B2=S("Am F G E", ("violin", """
        E6:2 C6:2 C6:4 E6:2 ~F6:2 ~E6:4 | C6:8 A6:8 | D6:2 B6:2 B6:4 D6:2 E6:2 D6:4 | B6:2 G#6:2 E6:4 E6:8""", 0.85),
        ("arp", "A4", "x..x..x.x..x..x."), "0.8.5.8.0.8.5.8. 0.8.5.8.0.8.5.n.", "c.mksmk.k.mks.ms k.mksmk.k.mks.ms k.mksmk.k.mks.ms",
        "k.s.k.s.ssssSSSS"),
))

# --- the forest: E dorian, a flute, a harp and something watching ----------------------------------------------------------
FOREST = dict(tempo=107, scale="E F# G A B C# D", loop=0, order="A B A2 C", sections=dict(
    A=S("Em A Em D Em A C Bm", ("flute", """
        E5:3 B4:3 E5:2 G5:2 F#5:2 B5:4 | A5:6 B5:2 C#6:4 A5:4 | B5:3 G5:3 E5:2 G5:2 F#5:2 E5:4 | F#5:6 E5:2 D5:4 A4:4 |
        E5:3 B4:3 E5:2 G5:2 A5:2 B5:4 | C#6:6 B5:2 A5:4 E5:4 | G5:6 ~F#5:2 E5:4 C5:4 | F#5:4 D5:4 B4:8""", 0.9),
        ("harp", "harp", "0.2.3.4.5.4.3.2.", 4, 44), "0.....0.5....... 0.....0.8...5.n.", "k...m..mg...m.m.", "k...m..mg.m.g.gs"),
    B=S("G D Em C G D C B", ("flute", """
        B5:4 D6:4 B5:4 G5:4 | A5:6 G5:2 F#5:4 D5:4 | G5:4 B5:4 E6:6 ~D6:2 | E6:6 D6:2 C6:4 G5:4 |
        B5:4 D6:4 G6:6 ~F#6:2 | F#6:6 E6:2 D6:4 A5:4 | C6:6 B5:2 G5:4 E5:4 | F#5:4 D#5:4 B4:8""", 0.95),
        ("pad", 26), "0...8...5...8...", "k.m.s.m.k.mks.m.", "k.m.s.m.k.s.sgss"),
    A2=S("Em A Em D Em A C Bm", ("recorder", """
        E5:3 B4:3 E5:2 G5:2 F#5:2 B5:4 | A5:6 B5:2 C#6:4 A5:4 | B5:3 G5:3 E5:2 G5:2 F#5:2 E5:4 | F#5:6 E5:2 D5:4 A4:4 |
        E5:3 B4:3 E5:2 G5:2 A5:2 B5:4 | C#6:4 E6:4 C#6:4 A5:4 | G5:4 E5:4 C6:6 ~B5:2 | D6:4 B5:4 F#5:8""", 0.9),
        ("echo", 6, 20), "0.....0.5....... 0.....0.8...5.n.", "k...m..ms...m.m.", "k...m..ms.....b."),
    # A horn far off calls Kaela's theme; the harp hangs in the trees.
    C=S("Em C G D Em C Am B", ("horn", """
        E3:6 B3:2 B3:4 G3:2 F#3:2 | E3:4 G3:4 C4:6 B3:2 | B3:6 D4:2 D4:4 B3:2 G3:2 | A3:12 F#3:2 A3:2 |
        E4:6 D4:2 B3:4 G3:2 B3:2 | C4:6 B3:2 G3:4 E3:2 G3:2 | A3:4 C4:4 E4:6 D4:2 | D#4:12 r:4"""),
        ("harp", "harp", "3...4...5...4... 3...4...6.5.4...", 4, 42), "0...............", "b.......m.......", "b...b...m.m.gggs"),
))

# --- the cave: D phrygian, slow, wet and dark ------------------------------------------------------------------------------
CAVE = dict(tempo=83, scale="D Eb F G A Bb C C#", loop=0, order="A B A2 C", sections=dict(
    A=S("Dm Eb Dm Cm Dm Eb Gm Dm", ("marimba", """
        D4:2 Eb4:2 F4:4 A4:4 F4:4 | G4:6 Eb4:2 Bb3:8 | D4:2 Eb4:2 F4:4 A4:2 Bb4:2 A4:4 | G4:4 Eb4:4 C4:8 |
        A4:6 F4:2 D4:4 F4:4 | Bb4:6 G4:2 Eb4:4 G4:4 | Bb4:6 G4:2 D4:8 | F4:2 Eb4:2 D4:12"""),
        ("echo", 3, 36), "0.....0...5.....", "k.......g...b...", "k.......g...g.gg"),
    B=S("Bb Cm Dm Dm Bb Gm Eb A", ("glock", """
        D6:4 Bb5:4 F5:8 | Eb6:4 C6:4 G5:8 | F6:4 D6:4 A5:6 G5:2 | F5:4 A5:4 D6:8 |
        D6:6 C6:2 Bb5:4 F5:4 | Bb5:6 A5:2 G5:4 D5:4 | G5:4 Bb5:4 Eb6:8 | C#6:4 A5:4 E5:8"""),
        ("pad", 28), "0.......5.......", "k.....h.s.......", "k.....h.s...b.b."),
    A2=S("Dm Eb Dm Cm Dm Eb Gm Dm", ("marimba", """
        D4:2 Eb4:2 F4:2 A4:2 D5:4 A4:4 | G4:2 Bb4:2 Eb5:4 Bb4:8 | D4:2 Eb4:2 F4:2 A4:2 D5:2 C5:2 D5:4 | C5:4 G4:4 Eb4:8 |
        A4:2 D5:2 F5:4 D5:4 A4:4 | G4:2 Bb4:2 Eb5:4 G5:4 Eb5:4 | D5:4 Bb4:4 G4:8 | A4:2 F4:2 D4:12"""),
        ("line", "strings", """F4:16 | G4:16 | F4:8 A4:8 | G4:8 Eb4:8 | F4:8 A4:8 | Bb4:16 | G4:8 Bb4:8 | A4:16""", 20),
        "0.....0.0.5..... 0.....0.0.8.5.n.", "k..k..h.s.....h.", "k..k..h.s...b.b."),
    # Something big moves below.
    C=S("Dm Bb Gm A Dm Eb Gm A", ("horn", """
        D3:6 A3:2 A3:4 F3:2 Eb3:2 | D3:4 F3:4 Bb3:6 A3:2 | Bb3:6 D4:2 D4:4 Bb3:2 G3:2 | A3:12 r:4 |
        D4:6 C4:2 A3:4 F3:2 A3:2 | Bb3:6 G3:2 Eb3:4 G3:4 | G3:4 Bb3:4 D4:6 C4:2 | C#4:12 r:4"""),
        ("harp", "marimba", "3.....5...4..... 3.....4...5...3.", 4, 30), "0.......0.......", "t.......b....... t.......b...b...",
        "t...b...b.b.gggs"),
))

# --- the mountains: G mixolydian, wind and open sky ------------------------------------------------------------------------
MOUNTAIN = dict(tempo=120, scale="G A B C D E F F#", loop=0, order="A A2 B K", sections=dict(
    A=S("G F C G G F C D", ("recorder", """
        D5:3 D5:3 G5:2 B5:4 G5:4 | A5:3 A5:3 C6:2 A5:4 F5:4 | G5:3 G5:3 E5:2 C5:4 E5:4 | D5:4 B4:4 G5:8 |
        D5:3 D5:3 G5:2 B5:2 C6:2 D6:4 | C6:3 A5:3 F5:2 A5:4 C6:4 | E6:6 D6:2 C6:4 G5:4 | A5:4 F#5:4 D5:8"""),
        ("harp", "harp", "0.123.120.123.12", 4, 38), "0..0..5.0...5.n.", "k..mk.m.s..mk.m.", "k..mk.m.s.s.sgss"),
    A2=S("G F C G G F C D", ("flute", """
        D5:3 D5:3 G5:2 B5:4 D6:4 | A5:3 A5:3 C6:2 A5:4 F5:4 | G5:3 G5:3 E5:2 C5:4 E5:4 | D5:2 E5:2 G5:4 B5:8 |
        D6:3 D6:3 B5:2 G5:2 A5:2 B5:4 | C6:3 A5:3 F5:2 A5:4 C6:4 | E6:4 G6:4 E6:4 C6:4 | D6:6 E6:2 F#6:4 D6:4""", 0.95),
        ("line", "horn", """D4:8 B3:8 | C4:8 A3:8 | G3:8 C4:8 | B3:4 D4:4 G4:8 | D4:8 B3:8 | F3:8 A3:8 | C4:4 E4:4 G4:8 |
                            F#4:8 D4:8""", 34), "0..0..5.0...5.n.", "k..mk.m.s..mk.m.", "k..mk.m.s.s.kssS"),
    B=S("Em C G D Em C Am D", ("violin", """
        B5:6 A5:2 G5:4 E5:4 | C6:6 B5:2 G5:4 E5:4 | D6:6 C6:2 B5:4 G5:4 | A5:12 F#5:4 |
        E6:6 D6:2 B5:4 G5:4 | C6:4 E6:4 G6:6 E6:2 | A5:4 C6:4 E6:4 C6:4 | D6:8 A5:4 F#5:4"""),
        ("pad", 28), "0.......5...8.n.", "k...h...s...h.h.", "k...s...k.s.rrrr"),
    K=S("G Em C D G F C D", ("trumpet", """
        G4:6 D5:2 D5:4 B4:2 A4:2 | G4:4 B4:4 E5:6 D5:2 | E5:6 G5:2 G5:4 E5:2 C5:2 | D5:12 A4:2 C5:2 |
        G5:6 F5:2 D5:4 B4:2 D5:2 | F5:6 E5:2 C5:4 A4:2 C5:2 | C5:4 E5:4 G5:6 E5:2 | F#5:8 D5:4 A4:4"""),
        ("pad", 32, "x.....x.x..."), "0.000.000.005.n.", "t.hgs.hkk.kgs.hg k.hgs.hkk.kgs.hg", "k.s.k.s.ssssSSSS"),
))

# --- the city: C minor with a sharp seventh, a chip lead for a machine town --------------------------------------------------
CITY = dict(tempo=130, scale="C D Eb F G Ab Bb B", loop=0, order="A A2 B C", sections=dict(
    A=S("Cm Ab Fm G Cm Ab Fm G", ("lead", """
        Eb4:3 Eb4:3 G4:2 G4:4 Eb4:4 | Eb5:2 D5:2 Eb5:2 F5:2 Eb5:4 C5:4 | Ab4:3 Ab4:3 C5:2 C5:4 Ab4:4 | D5:2 C5:2 B4:4 G4:8 |
        Eb5:3 Eb5:3 G5:2 G5:2 F5:2 Eb5:4 | Ab5:3 Ab5:3 G5:2 Eb5:4 C5:4 | F5:4 Ab5:4 Ab5:2 G5:2 F5:4 | G5:6 F5:2 D5:4 B4:4""", 0.72),
        ("pad", 28, "..x...x...x...x."), "0.08..080.08.08n", "k.hgs.hkk.hks.hg", "k.hgs.hkk.s.s.SS"),
    A2=S("Cm Ab Fm G Cm Ab Fm G", ("violin", """
        Eb5:3 Eb5:3 G5:2 G5:4 C6:4 | Eb6:2 D6:2 Eb6:2 F6:2 Eb6:4 C6:4 | Ab5:3 Ab5:3 C6:2 C6:4 Ab5:4 | D6:2 C6:2 B5:4 G5:8 |
        Eb6:3 Eb6:3 D6:2 C6:2 D6:2 Eb6:4 | C6:3 C6:3 Bb5:2 Ab5:4 Eb5:4 | F5:4 Ab5:4 C6:6 ~Bb5:2 | B5:6 C6:2 D6:4 G5:4"""),
        ("harp", "chord", "0.120.120.120.12", 4, 18), "0.08..080.08.08n", "k.hgs.hkk.hks.hg", "k.s.k.s.ksksSSSS"),
    B=S("Ab Bb Eb Cm Fm Cm Ab G", ("violin", """
        C6:6 Bb5:2 Ab5:4 Eb5:4 | D6:6 C6:2 Bb5:4 F5:4 | Eb6:6 D6:2 Bb5:4 G5:4 | C6:4 G5:4 Eb5:8 |
        Ab5:6 G5:2 F5:4 C5:4 | G5:6 F5:2 Eb5:4 C5:4 | Eb5:4 Ab5:4 C6:6 ~Bb5:2 | B5:4 D6:4 G6:8"""),
        ("pad", 28), "0.0.0.0.0.5.8.n.", "c...s...k.k.s... k.h.s.h.k.k.s.h.", "k.s.k.s.ssssSSSS"),
    # The machines: running arpeggios with a slow tune in the violins under them.
    C=S("Cm Cm Ab Ab Fm Fm G G", ("runs", "lead", "0123212301232123 0123454301232123", 4, 0.58),
        ("line", "violin", """G4:12 Eb5:4 | C5:4 Eb5:4 G5:8 | Ab4:16 | Ab4:4 C5:4 Eb5:8 | F5:12 Ab5:4 | Ab5:4 F5:4 C5:8 |
                              D5:12 G5:4 | G5:4 D5:4 B4:8""", 34), "0.08..080.08.08n", "k...h...s...h... k...h...s...h.k.",
        "k.s.k.s.k.s.ssSS"),
))

# --- the ice: her sister's theme, Kaela's upside down, in F# minor ------------------------------------------------------------
ICE = dict(tempo=97, scale="F# G# A B C# D E E#", loop=0, order="A B A2 D", sections=dict(
    A=S("F#m D A E F#m D Bm C#", ("glock", """
        C#6:6 F#5:2 F#5:4 A5:2 B5:2 | A5:4 F#5:4 D5:6 E5:2 | E5:6 A5:2 C#6:6 B5:2 | B5:12 G#5:2 B5:2 |
        C#6:6 D6:2 C#6:4 A5:2 F#5:2 | D6:6 C#6:2 A5:4 F#5:4 | B5:4 D6:4 F#6:6 E6:2 | F6:8 C#6:4 G#5:4"""),
        ("pad", 28), "0.......5....... 0.......5...8.n.", "k.....h.g.....h.", "k.....h.g...b.b."),
    B=S("D E A F#m D E Bm C#", ("flute", """
        F#5:8 A5:8 | G#5:8 B5:8 | C#6:8 E6:8 | A5:4 C#6:4 F#6:8 | F#6:6 E6:2 D6:4 A5:4 | E6:6 D6:2 B5:4 G#5:4 |
        D6:4 B5:4 F#5:8 | G#5:4 C#6:4 F6:8""", 0.85),
        ("harp", "harp", "0123454301234543 0123454301236543", 4, 34), "0.......0...5...", "k...h...s...h...", "k...h...s...h.rr"),
    A2=S("F#m D A E F#m D Bm C#", ("glock", """
        C#6:6 F#5:2 F#5:4 A5:2 B5:2 | A5:4 F#5:4 D5:6 E5:2 | E5:6 A5:2 C#6:6 B5:2 | B5:12 G#5:2 B5:2 |
        C#6:4 F#6:6 E6:2 C#6:4 | D6:6 C#6:2 A5:4 F#5:4 | B5:4 D6:4 F#6:6 E6:2 | F6:8 C#6:4 G#5:4"""),
        ("line", "strings", """A4:16 | F#4:8 A4:8 | A4:8 C#5:8 | B4:16 | A4:8 C#5:8 | A4:16 | D5:8 B4:8 | C#5:16""", 26),
        "0...5...0...5... 0...5...8...5.n.", "k...h..hs...h.h.", "k...h..hs.....b."),
    # The two sisters: Kaela's theme on the violin, the answer upside down on the glockenspiel.
    D=S("F#m D A E F#m D Bm C#", ("violin", """
        F#4:6 C#5:2 C#5:4 A4:2 G#4:2 | F#4:4 A4:4 D5:6 C#5:2 | (glock) E6:6 A5:2 A5:4 C#6:2 D6:2 | B5:4 G#5:4 E5:8 |
        (violin) F#5:6 E5:2 C#5:4 A4:2 C#5:2 | D5:6 C#5:2 A4:4 F#4:2 A4:2 | (glock) D6:4 B5:4 F#5:6 G#5:2 | F5:4 G#5:4 C#6:8"""),
        ("pad", 28), "0.......5....... 0.......8...5.n.", "b............... b.......b.......", "b...b...b.b.gggs"),
))

# --- the keep: B minor, a horn march and a church organ ---------------------------------------------------------------------
KEEP = dict(tempo=125, scale="B C# D E F# G A A#", loop=0, order="A B K B2", sections=dict(
    A=S("Bm Em G F# Bm Em C F#", ("horn", """
        B3:3 D4:3 B3:2 F#4:4 D4:4 | G4:3 E4:3 B3:2 E4:4 G4:4 | B4:6 A4:2 G4:4 D4:4 | F#4:4 C#4:4 A#3:8 |
        B3:3 D4:3 F#4:2 B4:4 F#4:4 | G4:6 F#4:2 E4:4 B3:4 | C4:4 E4:4 G4:6 E4:2 | F#4:8 C#4:4 A#3:4"""),
        ("pad", 28, "x.....x.x......."), "0..00.0.0...5.n.", "t..gs.g.k.kgs.g.", "t..gs.g.k.s.sgSS"),
    # The organ: a hammered pedal note under a moving top line, 16ths, over the march.
    B=S("Bm G Em F# Bm G Em F#", ("organ", """
        B4:1 F#4:1 D5:1 F#4:1 C#5:1 F#4:1 B4:1 F#4:1 F#5:1 F#4:1 D5:1 F#4:1 C#5:1 F#4:1 B4:1 F#4:1 |
        B4:1 G4:1 D5:1 G4:1 C#5:1 G4:1 B4:1 G4:1 G5:1 G4:1 D5:1 G4:1 B4:1 G4:1 D5:1 G4:1 |
        B4:1 G4:1 E5:1 G4:1 D5:1 G4:1 B4:1 G4:1 G5:1 G4:1 E5:1 G4:1 F#5:1 G4:1 G5:1 G4:1 |
        A#4:1 F#4:1 C#5:1 F#4:1 B4:1 F#4:1 A#4:1 F#4:1 F#5:1 F#4:1 C#5:1 F#4:1 A#4:1 F#4:1 C#5:1 F#4:1 |
        D5:1 F#4:1 F#5:1 F#4:1 E5:1 F#4:1 D5:1 F#4:1 B5:1 F#4:1 F#5:1 F#4:1 E5:1 F#4:1 D5:1 F#4:1 |
        D5:1 G4:1 G5:1 G4:1 F#5:1 G4:1 D5:1 G4:1 B5:1 G4:1 G5:1 G4:1 F#5:1 G4:1 D5:1 G4:1 |
        E5:1 G4:1 G5:1 G4:1 F#5:1 G4:1 E5:1 G4:1 B5:1 G4:1 G5:1 G4:1 F#5:1 G4:1 E5:1 G4:1 |
        C#5:4 A#4:4 F#5:4 A#5:4""", 1.35),
        ("line", "horn", """F#3:16 | B3:16 | E4:16 | F#4:8 C#4:8 | F#4:16 | D4:16 | B3:8 B4:8 | A#4:8 F#4:8""", 30),
        "0...0...0...0.n.", "t...h...k...h...", "t...b...b.b.rrrr"),
    K=S("Bm G D A Bm G Em F#", ("trumpet", """
        B3:6 F#4:2 F#4:4 D4:2 C#4:2 | B3:4 D4:4 G4:6 F#4:2 | F#4:6 A4:2 A4:4 F#4:2 D4:2 | E4:12 C#4:2 E4:2 |
        B4:6 A4:2 F#4:4 D4:2 F#4:2 | G4:6 F#4:2 D4:4 B3:2 D4:2 | E4:4 G4:4 B4:6 A4:2 | A#4:12 F#4:4"""),
        ("pad", 32), "0.000.000.005.n.", "tgggSgggkgkgSggg", "t.k.S...k.s.ssSS"),
    B2=S("Bm G Em F# Bm G Em F#", ("runs", "organ", "0123212343212321", 4, 1.25),
        ("line", "violin", """F#5:12 E5:2 D5:2 | D5:12 B4:4 | E5:8 G5:8 | F#5:12 C#5:4 | B5:12 A5:2 F#5:2 | G5:12 D5:4 |
                              G5:8 B5:8 | A#5:8 F#5:8""", 32), "0.0.8.0.0.0.8.n.", "t..gs.g.k.kgs.g.", "t...s...k.s.ssSS"),
))

# --- the bosses: E minor, fast ------------------------------------------------------------------------------------------------
# A and B are the first version of the boss tune, note for note (keep them): a chip lead over a chip arpeggio, bass in octaves, drums that
# never settle. The horn under B's second time and C are the additions.
BOSS_A = """>B4:2 C5:2 E5:4 E5:2 F#5:2 E5:4 | >G4:2 A4:2 G4:4 B4:2 A4:2 B4:4 |
            >G5:2 ~A5:2 C5:4 C5:2 D5:2 C5:4 | >F#5:2 D5:2 B4:4 B4:8"""
BOSS_B = """>G4:2 B4:2 E5:2 F#5:2 E5:4 E5:4 | B4:8 G4:8 | >E5:2 G5:2 C5:2 D5:2 C5:4 C5:4 | >F#5:2 D5:2 B4:4 B4:8"""
BOSS_DRUMS = "ckhsk.hsk.hskhsg tkhsk.hsk.hskhsg tkhsk.hsk.hskhsg tkhsk.hsk.hskhsg"
BOSS = dict(tempo=158, scale="E F# G A B C D D#", loop=0, order="A B A2 B2 C", sections=dict(
    A=S("Em Em C Bm", ("lead", BOSS_A, 0.75), ("arp", "E4"), "0.8.5.8.0.8.5.8.", BOSS_DRUMS),
    B=S("Em Em C Bm", ("lead", BOSS_B, 0.75), ("pad", 28), "0.8.5.8.0.8.5.8.", BOSS_DRUMS, "tkhsk.hsk.s.ssSS"),
    A2=S("Em Em C Bm", ("lead", BOSS_A, 0.75), ("arp", "E4", "x...x..x..x.x..."), "0.8.5.8.0.8.5.8.", BOSS_DRUMS,
         "tkhsk.hsk.hskssS"),
    B2=S("Em Em C Bm", ("lead", BOSS_B, 0.75), ("line", "horn", """
         B3:8 E4:4 B3:4 | G3:8 B3:8 | C4:8 E4:4 G3:4 | D4:8 F#3:8""", 38), "0.8.5.8.0.8.5.8. 0.8.5.8.0.8.5.n.", BOSS_DRUMS,
         "k.k.s.s.ksksSSSS"),
    # Its own rhythm climbs, chord by chord, to a B major that has to fall back into the start.
    C=S("C D Em Em C D B B", ("trumpet", """
        >E4:2 G4:2 C5:4 C5:2 D5:2 C5:4 | >D5:2 C5:2 A4:4 F#4:8 | >B4:2 C5:2 E5:4 E5:2 F#5:2 G5:4 | >G5:2 F#5:2 E5:4 B4:8 |
        >G5:2 A5:2 G5:4 E5:2 D5:2 C5:4 | >A5:2 B5:2 A5:4 F#5:2 E5:2 D5:4 | >B4:2 D#5:2 F#5:4 F#5:2 G5:2 F#5:4 |
        D#5:4 F#5:4 B5:8"""),
        ("arp", "E4", "x..x..x.x..x..x."), "0.8.5.8.0.8.5.8.",
        "ckhsk.hsk.hskhsg tkhsk.hsk.hskhsg tkhsk.hsk.hskhsg tkhsk.hsk.hskhsg "
        "tkhsk.hsk.hskhsg tkhsk.hsk.hskhsg t.t.s.t.t.t.s.ss", "k.k.s.s.ksksSSSS"),
))

# --- the last battle: Kaela's theme at full speed, then both sisters' themes at once ------------------------------------------
SISTER = """A5:6 D5:2 D5:4 F5:2 G5:2 | F5:4 D5:4 Bb4:6 C5:2 | C5:6 F5:2 A5:4 G5:2 F5:2 | G5:12 E5:2 G5:2 |
            A5:6 Bb5:2 A5:4 F5:2 D5:2 | Bb5:6 A5:2 F5:4 D5:4 | G5:4 Bb5:4 D5:6 E5:2 | E5:8 C#5:4 A4:4"""
FINAL = dict(tempo=150, scale="D E F G A Bb C C#", loop=1, order="I A B AB C", sections=dict(
    I=S("Dm Dm Bb A", ("trumpet", """D4:2 D4:2 r:2 D4:2 F4:2 E4:2 D4:4 | D4:2 D4:2 r:2 D4:2 A4:2 G4:2 F4:4 |
                                     Bb4:2 Bb4:2 r:2 F4:2 D4:4 F4:4 | C#5:4 A4:4 E4:4 C#4:4"""),
        ("pad", 34, "x.x...x.x...x..."), "0.0...0.0...0...", "t.t...t.t...s...", "t.s.t.s.ssssSSSS"),
    A=S(THEME_CHORDS, ("trumpet", THEME, 1.05), ("pad", 32, "x..x..x.x..x..x."), "0.000.000.005.n.",
        "c.hkS.hkk.kkS.hg k.hkS.hkk.kkS.hg", "k.s.k.s.ssssSSSS"),
    B=S(THEME_CHORDS, ("lead", SISTER, 0.75), ("harp", "chord", "0120120120120123", 4, 20), "0.0.8.0.0.0.8.n.",
        "k.hgs.hkk.kgs.hg", "k.ksk.kskskssSSS"),
    # Kaela on the trumpet, her sister on the violin: one tune and its mirror.
    AB=S(THEME_CHORDS, ("trumpet", THEME, 1.05), ("line", "violin", SISTER, 28), "0.000.000.005.n.",
         "tghgSghkkgkgSghg", "k.s.k.s.ssssSSSS"),
    C=S("Gm A Bb C Gm A Dm A", ("runs", "lead", "0123212343212321", 4, 0.62),
        ("line", "horn", """D4:6 C4:2 Bb3:8 | C#4:6 D4:2 E4:8 | D4:6 F4:2 Bb4:8 | G4:6 F4:2 E4:8 | G4:6 F4:2 D4:8 |
                            E4:6 F4:2 E4:4 C#4:4 | F4:8 A3:8 | A3:4 C#4:4 E4:4 A4:4""", 38),
        "0.0.0.0.0.0.0.n.", "t.k.S.k.t.k.S.k.", "k.k.s.s.ksksSSSS"),
))

# --- the haven: the villages between, where nothing is chasing her ------------------------------------------------------------
HAVEN = dict(tempo=103, scale="F G A Bb C D E", loop=0, order="A B A2", sections=dict(
    A=S("F Dm Bb C F Dm Gm C", ("flute", """
        F5:6 C6:2 C6:4 A5:2 G5:2 | F5:4 A5:4 D6:6 ~C6:2 | D6:6 C6:2 Bb5:4 F5:4 | G5:12 r:4 |
        A5:6 Bb5:2 C6:4 A5:4 | F6:6 E6:2 D6:4 A5:4 | Bb5:4 D6:4 G5:4 Bb5:4 | C6:8 G5:4 E5:4""", 0.85),
        ("harp", "harp", "0...2.3.4...3.2.", 4, 42), "0.......5...8...", "................"),
    B=S("Bb Am Gm F Bb Am Gm C", ("recorder", """
        D6:6 C6:2 Bb5:4 D6:4 | C6:8 A5:4 E5:4 | Bb5:6 A5:2 G5:4 Bb5:4 | A5:12 r:4 |
        D6:4 F6:4 D6:4 Bb5:4 | E6:6 D6:2 C6:4 A5:4 | Bb5:4 G5:4 D6:4 Bb5:4 | C6:8 G5:8""", 0.8),
        ("pad", 24), "0.......5....... 0.......8...5.n.", "k...m...g...m.m."),
    A2=S("F Dm Bb C F Dm Gm C", ("violin", """
        F4:6 C5:2 C5:4 A4:2 G4:2 | F4:4 A4:4 D5:6 ~C5:2 | D5:6 C5:2 Bb4:4 F4:4 | G4:12 r:4 |
        A4:6 Bb4:2 C5:4 A4:4 | F5:6 E5:2 D5:4 A4:4 | Bb4:4 D5:4 G4:4 Bb4:4 | C5:8 G4:4 E4:4""", 0.85),
        ("harp", "harp", "3.4.5.4.3.4.5.4.", 4, 38), "0...5...8...5... 0...5...8...5.n.", "k...m...g...m.m."),
))

# --- the ending: home --------------------------------------------------------------------------------------------------------
# The title's tune (THEME and its B part) with every F and C sharpened: the same shape, step for step, and the sun out.
# A harp wakes up, a flute has the theme alone, then violins, then everyone a tone higher; the last eight bars are a quiet
# place to stay (they repeat for as long as the player leaves the last screen up).
ENDING = dict(tempo=94, scale="D E F# G A B C#", loop=6, order="I A A2 B C Z E", sections=dict(
    I=S("D G D A", ("glock", "F#5:8 A5:8 | B5:8 D6:8 | A5:8 F#5:8 | E5:16", 1.1),
        ("harp", "harp", "0.1.2.3.4.3.2.1.", 4, 42), "0...............", "................"),
    A=S("D Bm F#m G D Bm G A", ("flute", """
        D5:6 A5:2 A5:4 F#5:2 E5:2 | D5:4 F#5:4 B5:6 A5:2 | A5:6 C#6:2 C#6:4 A5:2 F#5:2 | G5:12 E5:2 G5:2 |
        D6:6 C#6:2 A5:4 F#5:2 A5:2 | B5:6 A5:2 F#5:4 D5:2 F#5:2 | G5:4 B5:4 D6:6 C#6:2 | A5:12 G5:2 E5:2""", 0.9),
        ("harp", "harp", "0.1.2.3.4.3.2.1.", 4, 42), "0...............",
        "................ ................ ................ ................ "
        "................ ................ b.......b....... b...b...b...b...", "b...b...b.b.rrrr"),
    A2=S("D Bm F#m G D Bm A D", ("violin", """
        D5:6 A5:2 A5:4 F#5:2 E5:2 | D5:4 F#5:4 B5:6 A5:2 | A5:6 C#6:2 C#6:4 A5:2 F#5:2 | G5:12 E5:2 G5:2 |
        D6:6 C#6:2 A5:4 F#5:2 A5:2 | B5:6 A5:2 F#5:4 D5:2 F#5:2 | E5:4 A5:4 C#6:4 E6:4 | D6:16"""),
        ("line", "horn", """F#3:8 A3:8 | F#3:8 D4:8 | C#4:8 A3:8 | B3:8 D4:8 | F#4:8 D4:8 | D4:8 B3:8 | C#4:8 E4:4 C#4:4 |
                            D4:4 F#4:4 A4:4 F#4:4""", 32),
        "0.......5.....n.", "k.......s....... k.....k.s.......", "k.......s...h.h."),
    B=S("G D Em Bm G D Em A", ("violin", """
        D6:12 C#6:2 B5:2 | A5:12 F#5:2 D5:2 | B5:6 A5:2 G5:8 | F#5:16 |
        D6:6 B5:2 G5:4 B5:4 | A5:6 F#5:2 D5:4 F#5:4 | E5:4 G5:4 B5:4 E6:4 | C#6:8 A5:4 E5:4"""),
        ("harp", "harp", "0.1.2.3.4.3.2.1.", 4, 42), "0.......5...8...", "k...h...s...h...", "t.......rrrrrrrr"),
    # The trumpet has it as on the title, a tone up. Where it holds a note, the violin answers with the sister's theme:
    # Kaela's upside down.
    C=S("D Bm F#m G D Bm A D", ("trumpet", """
        D4:6 A4:2 A4:4 F#4:2 E4:2 | D4:4 F#4:4 B4:6 A4:2 | A4:6 C#5:2 C#5:4 A4:2 F#4:2 | G4:12 E4:2 G4:2 |
        D5:6 C#5:2 A4:4 F#4:2 A4:2 | B4:6 A4:2 F#4:4 D4:2 F#4:2 | E4:4 A4:4 C#5:4 E5:4 | D5:16"""),
        ("line", "violin", """F#5:16 | D5:8 F#5:8 | A5:8 F#5:8 | D6:6 G5:2 G5:4 B5:4 | A5:16 | F#5:8 D5:8 | C#5:8 E5:8 |
                              A5:6 D5:2 D5:4 F#5:4""", 26),
        "0...5...0.8.5.n.", "c.hgs.h.k.kgs.hg t.hgs.h.k.kgs.hg k.hgs.h.k.kgs.hg t.hgs.h.k.kgs.hg", "t...s...k.s.ssSS", up=2),
    Z=S("G A D D", ("trumpet", "B4:4 D5:4 G5:6 F#5:2 | E5:8 C#5:4 E5:4 | D5:16 | r:16"), ("pad", 32),
        "0...5...0...5... 0...5...0...n... 0............... ................", "c...s.h.k.k.s.h. t...s...k...s... c............... ................",
        "................", up=2),
    E=S("D G D A Bm G A D", ("glock", """
        F#5:8 A5:8 | B5:8 D6:8 | A5:8 F#5:8 | E5:16 | (flute)
        D5:6 F#5:2 F#5:4 E5:2 D5:2 | G5:6 A5:2 B5:4 G5:4 | A5:4 E5:4 C#6:8 | A5:12 r:4""", 0.75),
        ("harp", "harp", "0.1.2.3.4.3.2.1.", 4, 40), "0...............", "................", up=2),
))

TUNES = dict(title=TITLE, village=VILLAGE, forest=FOREST, cave=CAVE, mountain=MOUNTAIN, city=CITY, ice=ICE, keep=KEEP, boss=BOSS,
             ending=ENDING, final=FINAL, haven=HAVEN)
