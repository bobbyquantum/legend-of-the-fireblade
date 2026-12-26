# Enemies (grunts)

- `src/<name>.png`: generated art (ElevenLabs, GPT Image), two rows on a see-through background:
  6 walk (or flap) frames, then attack wind-up, attack strike, hurt, dying, dead.
- `python3 tools/art/mobs/cut.py NAME...` cuts them into `<name>.png` (an RGBA strip of 11 cells) + `<name>.json`
  (kind, cell size, frame names). `--preview FILE.png` also shows them at twice the size. Every enemy has its line in
  `MOBS` there. It writes over the committed strips, so give it only the ones you changed.
- The colours: each region's 16 playfield colours are in `levels/campaign.json` (`themes`). They were fitted to its
  enemies and its tiles by `tools/art/palettes.py`, from `tools/art/base_palettes.json`, and changed by hand since: run it
  to see what it would choose now, and with `--write` to replace every region's. `tools/art/mobs/quantise.py` maps a strip onto them;
  `build_assets.py` does that for every region's sheet (`MOB_THEMES`).
- Amiga: the sheets travel in the region's file `FB.<region>` (chunky, deflated) and are turned into
  planes when the level starts (`expand_sheet`).
- Game logic (`game/grunts.inc.c`, mirrored in `game_logic.gd`): walk cycle out of step per enemy, hurt, two dying poses.
  Attacks per region and slot in `grunt_attacks[]` (GK_*): weapon blows with a hit box in front while the blow
  lands (swing, heavy overhead, beetle charge), thrown knives and spears, cultist spells, flyers that dive or
  spit (lightning, ice, fire). Every attack starts with a wind-up pose and a flash where the blow comes from.

# Bosses (painted)

- `src/<art>.png`: same pipeline, two rows of six: a four-frame walk (or hover, or sway), a roar (the second phase
  starts with it), hurt, then two attacks as wind-up + blow, beaten (kneeling), dead. `cut.py` (kind "boss") lifts
  the mid-tones and colour a little first: bosses came out muddy in a region's 15 colours.
- `sheets.py` `BOSS_ART` maps a boss to its art, its arena's region and hit box: the sheet goes into that
  region's file and its pixels help pick the region's colours (`palettes.py`). Frames are game.h `BF_*`; the boss's
  logic sets `Enemy.frame` and the front ends draw it as it is.
- Kind "boss_fly" (the wind harpy, the storm lord) centres each frame in its cell. Boss rows are cut as connected
  pieces: the six biggest are the poses, bits over a pose stay with it, loose ones between poses (a thrown boulder,
  an orb, seeds) are dropped, since the game draws its own shots. Rows that touch (a raised staff, a bolt) are split
  piece by piece. Re-cutting `orc_warlord` now gives a slightly different sheet: the committed one was cut before.
- Disk room is tight (1740 of 1760 blocks after the seven bosses): `build_assets.py` packs with zopfli
  (`pip install zopfli`); without it the game disk may not fit.
