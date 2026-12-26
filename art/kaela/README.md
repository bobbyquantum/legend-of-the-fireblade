# Kaela, painted

Her sprite frames, painted. `tools/art/kaela/cut.py` cuts them out of the source pictures and fits each pose to its size
and place in `tools/art/kaela/boxes.json`.

- `src/<sheet>.png`: generated with ElevenLabs (GPT Image 2.5, 16:9, 1K, see-through background), facing right.
  `move` (run cycle; idle, jump, fall, hurt, cast), `combat` (slash, thrust, cleave, vault, hard landing), `agile`
  (sprint, roll, skid), `climb` (ledge hang and climb, sword on her back).
  `move` came from a written description of her concept art (`docs/concept/kaela_moves_sheet.png`): long wild
  red-orange hair, gunmetal pauldrons, bracers and chest plate, red loincloth sash, steel knee guards, brown boots,
  the Fireblade glowing orange. The others were generated with `move` as the reference image, and the
  `_wood` / `_dual` sheets are edits of the Fireblade ones (wooden training sword with white swooshes; the Frostbite
  dagger added in her left hand).
- `python3 tools/art/kaela/cut.py [--preview out.png]` cuts them into `kaela_wood.png`, `kaela.png`, `kaela_dual.png`
  (42 cells of 128x96, feet on the last row, in game.h KF_* order, the climb left out), and `<set>_climb.png` for each
  (5 cells of 128x128, ledge top on row 60, corner on column 36). Each set has its own 15 colours with the fire ramp on 3, 4, 7, 9, 12, 13, 15
  (the fireball, `tools/art/fire/fireball.py`, is drawn with those). Then `tools/art/fire/fireball.py`, build the game and
  `build_assets.py --godot`.
- Where an effect touches the next pose in a source (the slash arcs), `CLAIMS` in cut.py gives those pixels to their
  pose. A new source picture needs its own claims checked.
- Prompts: generation `move`: "Detailed 16-bit painted pixel art game sprite sheet on a transparent background, side
  view, every figure facing RIGHT, the same character in every frame ... two rows of six frames ..." with the
  character description above and the row contents; the others: "A new sprite sheet of exactly the same character as
  in the reference image ... drawn in exactly the same detailed 16-bit painted pixel art style ..." plus the rows.
- `src/stride[_wood|_dual].png` : a second sheet made with `move` as the reference. Row 1 is a six-frame
  run with a contact, down and passing pose for each leg (without the passing poses her back
  leg never swings through); it is used for both run and sprint. Row 2: rising slash, plunge, flame-dash lunge, two
  ledge hangs (both hands on the corner; the stone pillar in the picture is removed by `WALLS` in cut.py) and one
  tumble pose, which cut.py turns a quarter at a time into the four tumble frames (a roll that can't stand up again
  keeps tumbling low).
