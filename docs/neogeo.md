# The arcade version (Neo Geo)

The whole game as a cartridge for the Neo Geo MVS, the arcade machine: a 12 MHz 68000, 64 KB of RAM, 380 sprites, a Z80
and a YM2610. The game logic, the levels and the campaign are the ones the Amigas use (`game/game.c`); what draws
them, the sound and the coin slot are new (`neogeo/`). A change to the game logic reaches this version by itself.

```sh
sudo apt install gcc libc6-dev gcc-m68k-linux-gnu sdcc make mame python3-pil python3-numpy
make -C neogeo                      # neogeo/build/dist: the ROM sets, a start script and how to play
make -C neogeo run                  # ...played in MAME
make -C neogeo test                 # the bot plays every stage there; see "Tests"
```

The first build takes about a minute; after that art and sound are only made again when their sources change.

`build/dist` is all that a player needs beside MAME. **No SNK file is used, needed or in the repository**: the system ROM
is our own.

![The arcade version](screenshots/arcade.png)

## What is different from the Amiga's

- **Coins.** A coin is a credit, a credit is a game. Out of lives, the machine counts down from 9, and a credit carries
  on. That replaces Old School's three continues (each still costs all her gold); the CONTINUES setting puts the limit
  back. After a boss she goes on at the boss, with all her hearts, and not from the level before him; the BOSS RETRY setting
  turns that off.
- **Old School rules** as it comes. The operator's settings (TEST button, F2 in MAME) have Standard and Story Mode, the
  lives, the continues, the boss retry, the demo's sound, coins per credit and free play.
- **Attract mode:** the title, one of the game's demos, the high scores, and round again. A coin or START stops it.
- **A score**, for the table only: 100 for a grunt, 200 for a flyer, 10,000 for a boss, 1,000 for a power or a heart, 10
  for each piece of gold. Its last figure counts the continues.
- **Four buttons:** sword, jump, fireball, dodge. The last two play the stick movements, and are no stronger.
- The story cards and the map go on by themselves after a while.
- 59 pictures a second. The game still runs at the Amiga's 50 steps a second, and each picture shows everything part of
  the way between two steps.

## How it works

- **System ROM** (`system/`): what the machine does at power on, the coins and credits, the settings page, and the saved
  scores and settings in the battery-backed RAM. It has the machine's documented entry points and nothing more than this
  game calls.
- **Front end** (`src/main.c` and the parts it includes): the backdrop is three layers and the level a fourth, each 22 sprites one tile wide that are
  reused as the picture scrolls. What moves has two sets of 130 sprites that take turns, so that new tiles are only
  written to sprites that don't show. Positions go to the video chip in the vertical blank.
- **Art** (`tools/build_art.py`): from the same sources as the other versions, at build time. 15 colours for each 16 x 16
  tile from up to 256 palettes; tiles that are the same are kept once. `--preview` writes pictures of all of it.
- **Sound** (`tools/build_sound.py`, `sound/driver.s`): the sound chip can't play a module's instruments as they are, so
  each tune is played at build time, by the same code as the game's previews, and streamed in stereo. The effects have
  four channels of their own.

## Things to know before changing it

- **The machine draws 96 sprites on a line and leaves out the rest,** the last ones first. The backdrop can take 42 and the
  level 21. The weather is last, so it goes before anything that matters. `check.py` prints the most there were.
- **Sprite tiles:** about 1,200 of 16,384 are left before the sprite chips double in size.
- **Sample chips:** nearly full (32 MB). A longer tune needs a lower rate.
- A 68000 crashes on a word read at an odd address: the Makefile stops the build if GCC joins two byte reads.
- The caption's button names are this version's: `card_line()` in `screens.inc.c` changes FIRE to A, and a few lines altogether.
- The cartridge has no copy of the security code that SNK's own system ROM looks for, so it will most likely refuse to
  start with that one, on a real machine as well.

## Tests

`neogeo/tools/check.py [STAGE...]` has the bot (`tools/testing/bot.c`) play each stage, replays its inputs on an emulated
Neo Geo (MAME, about ten times as fast as the machine) and on the PC, and compares the whole game state after the last
tick. It does the same with the credits and the title's demos. It also prints how many pictures came late, where the time
went and the most sprites on a line, and leaves pictures in `/tmp/fireblade-neogeo`.

It has only been tested in MAME so far (0.264), not on a real Neo Geo.
