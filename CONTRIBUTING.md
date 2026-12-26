# Contributing

Bug reports, ports, translations, levels and fixes are all welcome.

**Reporting a bug:** say which version (Amiga, web, Android, desktop), the region or boss, what you did and what
happened. For the Amiga, add the machine or emulator, the Kickstart version and how much RAM it has. A screenshot helps.

**Changing the game:**

- The Amiga's limits come first. `game/` is the master game logic and `godot/scripts/game_logic.gd` is a line-by-line
  port of it: change both. A function has the same name in both, except that the GDScript drops the `game_` in front
  (`game_shot_frame` is `shot_frame`). `tools/testing/check_parity.sh` compares them tick by tick, on every stage, and must
  pass.
- The constants (speeds, times, reaches) are in `game/game.h`, and again at the top of `game_logic.gd`.
- `game.c` and each version's `main.c` are read top to bottom: a list of parts (`*.inc.c`), a file for each subject. Put
  new code in the part it belongs to.
- `tools/run_checks.sh` runs the checks and builds of the pull request on your own machine (Ubuntu;
  `tools/run_checks.sh setup` installs what they need).
- Game logic uses whole numbers only, at 50 ticks a second ([technical spec](docs/tech-spec.md)).
- The game disk is nearly full: `make -C a1200 adf` prints how many of its 1760 blocks are used, and fails when it
  doesn't fit. Chip RAM is tight too.

**Art, sound and levels:** `godot/shared/` holds them converted, and is committed. After any change to them run
`python3 tools/assets/build_assets.py --godot` and commit what it changes; `tools/testing/check_shared.py` fails if you forget.

- A level is a text file, `levels/src/<area>.txt`: change it, then `python3 tools/levels/rooms.py` makes the rooms in
  `levels/rooms/`. (`tools/levels/areas/*.py` drew the text files the first time, and running one draws its area again, over
  any change made by hand.)
- Then `tools/testing/check_bot.sh`: a bot plays every level, to catch places that can't be passed.

**How Kaela, an enemy or a boss moves:** besides the parity check,

- the title's demos and the credits are recordings of her part, and go out of step. `tools/testing/check_demos.sh` and
  `check_credits.sh` say so; `demo_bot.sh` and `credits_bot.sh`, beside them, record them again. Commit what they change.
- `tools/testing/check_feel.sh` measures her jump, roll and buffered presses: if you meant to change one, change its
  number there.
- `tools/testing/check_bot.sh` shows whether every level can still be passed, and `tools/testing/boss_report.py` whether
  the boss fights are still fair. They take too long for pull requests, so run them by hand.

**Adding an enemy:** each region has room for two walkers and a flyer, so a new one takes the place of another.

1. Its picture goes in `art/mobs/src/`: [how it is laid out](art/mobs/README.md).
2. Give it a line in `MOBS` in `tools/art/mobs/cut.py` (kind, size, cell) and run that with its name.
3. Put it in its region in `MOB_THEMES` in `tools/assets/sheets.py`. The build gives it the region's 16 colours; if they
   don't suit it, `tools/art/palettes.py` works out others
   (`--write` puts them in `levels/campaign.json`, for every region at once).
4. Its attack is its entry in `grunt_attacks`, in `game/grunts.inc.c` and in `game_logic.gd`. A new kind of attack is a new
   `GK_*` in `game.h`, with its wind-up, rest and reach in the tables below that, and what it does in `grunt_strike` and
   `grunt_blow`: again in both languages.

**What can go in:**

- Only work you made or that is free to share under the project's licences ([CREDITS.md](CREDITS.md)). List anything
  third-party in CREDITS.md, with where it came from and its licence. CC0 is easiest.
- Say so if something is AI-generated, and check that its terms allow sharing the file itself. Some don't, ElevenLabs'
  sound effects among them.
- Never a Kickstart ROM, or a disk image with one on it. `python3 tools/release/check_release.py` looks for them.

By sending a change you agree to share it under the same licences: MIT for code, CC BY 4.0 for everything else.
