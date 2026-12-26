# Audio

## Sound effects

`sfx/<name>.raw` holds 8-bit signed mono samples at 11025 Hz, ready for Paula. `sfx/<name>.wav` is the same sound as 16-bit, and
`source/sfx/<name>.wav` is the original at 44.1 kHz.

The 19 names are the game's: slash, slash_hit, enemy_die, player_hurt, player_die, jump, land, roll, fire_cast, ice_cast,
boss_telegraph, boss_hit, boss_die, rock_slam, wind_gust, thunder, shot_hit, pickup and card_advance. Each starts with no
silence in front and is peak-normalised. Most are 0.3 s or shorter, and none is longer than 0.48 s.

They are synthesised from scratch by `tools/audio/synth_sfx.py` (noise, sweeps, ringing partials and a small voice model: no
recordings and no generated audio, so they can be shared freely) and cut down by `tools/audio/to_amiga.py`. After changing one,
run both, then `tools/assets/build_assets.py --godot`.

## Music

Each tune in `music/<name>.mod` is a 4-channel ProTracker module (M.K.), samples included. Every note is written out in
`tools/audio/tunes.py`, which also explains the notation; `tools/audio/make_mods.py` holds the instruments and plays the
score (accents, vibrato, letting go of held notes, bass lines that walk to the next chord), and reports any melody note on a
beat that isn't in its chord. All tunes loop: the title and the last
battle play their intro once, and the ending goes round its last, quiet eight bars.

| Tune | Where | |
|---|---|---|
| title | title, story cards, map | D minor march, trumpet: Kaela's theme |
| village | the burning village | A minor, fast: a high violin over a chip arpeggio, Kaela's theme in the middle |
| forest | forest | E dorian: flute, harp, a far horn |
| cave | cave | D phrygian, slow: marimba and echo |
| mountain | mountains | G mixolydian: recorder and flute, then trumpet |
| city | city | C minor: chip lead, violin, running arpeggios |
| ice | ice | F# minor: glockenspiel, the sister's theme |
| keep | keep | B minor: horn march, organ |
| haven | the villages with shops | F major: flute, harp, violin |
| boss | bosses | E minor, 158 beats a minute: chip lead over a chip arpeggio |
| final | the last battle | D minor: both sisters' themes at once |
| ending | ending | D major: the title's tune with the sun out, the sister's answering it |

Kaela's theme is the title's melody. Her sister's is the same tune upside down, written so that the two fit together.
Keep note for note, in their octave: the title melody, the village's hook and its answer (`A` and `B`), and the boss tune's
`A` and `B`. Players know them by heart, and miss them when they change.

After changing a tune run `make_mods.py`, then `tools/assets/build_assets.py --godot`, which renders it for Godot with ffmpeg.

Channel 0 is drums, 1 bass, 2 chords or a second tune (the sound effects borrow it), 3 the lead.

Instruments: some are synthesised (the chip square lead, a saw for arpeggios, a soft-saw bass, a kick, and two chord pads,
major and minor: a whole chord in one looped sample, so one channel holds a full chord) and the rest are recorded
orchestral and percussion samples from CC0 libraries (`samples/`, see `samples/CREDITS.md`).

Everything must land on pitch (bends and wobbles that don't land sound sour):

- `tools/audio/sample_bank.py` irons the recordings' pitch flat and loops held notes on a steady tone made from their own
  harmonics, so a held note neither drifts nor flutters.
- The sample libraries name their files an octave below what they sound; `pitch` in `sample_bank.py` is the real note.
- No falls or scoops. Slurs (3xx) only between neighbouring notes, there within two ticks. Vibrato (4xy) only on held
  notes, a few rows in, about a tenth of a semitone each way.
- The pads' voices are whole numbers of cycles in their loop and within 3 cents of equal temperament: no beating.
- The timpani is tuned to a semitone and played on the chord's root.
- The echo is cut wherever it would rub against the lead or the bass, or double the lead's own note.

On the Amiga (`amiga/mod.c`) the music runs from a CIA timer interrupt, so it keeps time when the game drops frames.
Every beat is a whole number of 50 Hz frames (3000 / tempo, rounded). The game turns the sound's low-pass filter (the "LED"
filter) off. Every tune has the same instruments, so the samples are kept once, in `FB.audio` on the game disk with the
sound effects (delta-coded, deflated), unpacked into Chip RAM at start-up; the build checks that they match. The tunes
themselves are packed as channel-long tracks, each different one once (`pack_tune` in `tools/assets/music.py`): about 1 KB
each.

`tools/audio/modplay.py` is the game's player in Python: it renders a tune as the Amiga plays it (previews in
`music/preview/`, not committed, and the Godot build's music). A recording from FS-UAE (`tools/testing/emulator/record.sh`) has the same
spectrum within half a decibel up to 12 kHz. `tools/audio/measure_dissonance.py` scores every tune: the share of lead ticks
that clash with the bass or the second channel, the share off pitch, and the roughness between the parts. Run it after
changing a tune.
