# Recorded instruments

The music's recorded instruments are cut from two sample libraries by Versilian Studios, both released under
**CC0 1.0** (public domain dedication: no conditions, commercial use allowed, no credit required; credit given anyway):

- **VS Chamber Orchestra 2: Community Edition** (github.com/sgossner/VSCO-2-CE, commit 440300901d), recorded by
  Sam Gossner and Simon Dalzell (Ivy Audio): trumpet, horn, flute, solo violin, violin section, harp, timpani, snare.
- **Versilian Community Sample Library** (github.com/sgossner/VCSL, commit c1ea7bcc3c): alto recorder, pipe organ,
  glockenspiel, marimba, hi-hat, crash cymbal, tambourine.

`bank.json` names the exact source file of each. `tools/audio/sample_bank.py` fetches them and makes the `.raw` files
here: mono, 8-bit, tuned to the game's C-2, shortened, and looped for held notes.
