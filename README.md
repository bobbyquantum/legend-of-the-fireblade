# Legend of the Fireblade

![Title screen on the Amiga](docs/screenshots/title.png)

A 2D side-scrolling sword-and-fire-magic action game for the **Amiga A1200** and
**A500**, with the same game in the arcade (MAME), in the browser, on Android and
on the desktop. Kaela escapes her burning village with a wooden sword, wins the
Fireblade, and fights through seven regions to her lost sister and the warlock of
the Dark Tower. It is free and open source.

It takes after Zool, Ghosts 'n Goblins, Prince of Persia and Zeliard: 50 frames
a second, seven bosses, connected rooms with gates that new powers open,
villages with a trader, and picture cutscenes, on one floppy disk.

| Out of the burning town | The rock golem |
|---|---|
| ![Kaela fights orcs through the burning town](docs/screenshots/town.gif) | ![Kaela fights the rock golem with the Fireblade](docs/screenshots/golem.gif) |
| **Over the clouds** | **The warlock** |
| ![Kaela jumps from cloud to cloud in the mountains](docs/screenshots/mountain.gif) | ![Kaela fights the warlock with fire and ice](docs/screenshots/warlock.gif) |

| The seven regions | Six of the bosses |
|---|---|
| ![Regions](docs/screenshots/regions.png) | ![Bosses](docs/screenshots/bosses.png) |
| **The world map** | **The web version's CRT television** |
| ![World map](docs/screenshots/world-map.png) | ![Web version](docs/screenshots/web-crt.jpg) |

## Get the game

These links always give the newest release. [Its page](https://github.com/bobbyquantum/legend-of-the-fireblade/releases/latest)
says what is in it.

| Version | Download | To play |
|---|---|---|
| Amiga 1200 | [fireblade-a1200.adf](https://github.com/bobbyquantum/legend-of-the-fireblade/releases/latest/download/fireblade-a1200.adf) | [Boot it](#booting-the-amiga-version): the whole game is on one disk |
| Amiga 500 | [Disk 1](https://github.com/bobbyquantum/legend-of-the-fireblade/releases/latest/download/fireblade-a500-disk1.adf) and [disk 2](https://github.com/bobbyquantum/legend-of-the-fireblade/releases/latest/download/fireblade-a500-disk2.adf) | [Boot disk 1](#booting-the-a500-version) on a machine with 1 MB |
| Arcade (Neo Geo) | [fireblade-arcade.zip](https://github.com/bobbyquantum/legend-of-the-fireblade/releases/latest/download/fireblade-arcade.zip) | Unzip it and open `play.command` or `play.bat`, with [MAME](https://www.mamedev.org) installed. [More](#the-arcade-version) |
| Web | [**Play it in your browser**](https://fireblade.quantum.observer), or [fireblade-web.zip](https://github.com/bobbyquantum/legend-of-the-fireblade/releases/latest/download/fireblade-web.zip) | Nothing to install. To host the zip yourself, unzip it and serve the folder: `python3 -m http.server`, then open http://localhost:8000/ |
| Android | Coming in a later release | [Touch controls](#android-touch-controls) |
| Windows, macOS, Linux | this repository | Open `godot/project.godot` in [Godot 4.3](https://godotengine.org/) and press Play |

## How to play

Kaela fights her way through seven regions, each one or two scrolling levels
and then a boss arena, with story cards and village stops in between. After each
boss a world map shows her road drawing on to the next region. Press fire to
leave a card.

Out of hearts she loses a life and goes back to the last checkpoint, and a fall
into a pit costs a heart. Enemies drop gold: spend it with the villages' trader on
extra lives, a revive potion (hers to use or keep when she dies) or a sharper
blade. Some ways are shut until she finds the power that opens them. The ending
card shows your time and how often she fell.

### Three ways to play

Fire on the title opens the menu (left alone, the game shows what it can do).
*Credits* is worth a look too. After *Start game* it asks how you want to play.
The levels, enemies and story are the same in all three:

| | Story Mode | Standard | Old School |
|---|---|---|---|
| Extra lives | Endless | 2 | 2 |
| After a game over | There is none | Continue from the start of the level, as often as you like | 3 continues, each one costing all her gold |
| Back to the last village, from the map or a game over | Yes | Yes | No |
| Hearts at the start | 5 | 5 | 3 |
| A heart found is worth | A heart (up to 10) | Half a heart (up to 8) | Half a heart (up to 8) |
| Bosses | Easier each time one beats her | The same every time | The same as Standard |
| Hearts at the start of a boss fight | All of them | All of them | The ones she has left |

- **Story Mode:** a sharper blade always bites bosses, and the storm lord takes her
  blows without an answer. Each time a boss beats her he comes back with an eighth less
  health, slower to strike and slower to recover, up to six times over. Once the
  warlock has beaten her, his blows cost one heart instead of two.
- **Standard and Old School:** half a heart takes a whole hit, just as a full one
  does. The next half completes it, so it takes two finds to earn each further hit.
  The trader's sharper blade bites a boss only while he is stunned. Three blows
  fill the storm lord with lightning: when he crackles, get clear. His own bolt, lured onto him, draws it off.
- **Old School:** she still meets a village and its trader on the road between
  levels. The hits she takes on the way to a boss stay with her in his fight: only a village, a boss
  beaten, a heart found or the revive potion heals her. A new life or a continue
  starts with all her hearts.

| Action | Joystick (1 button) | Keyboard (Godot) |
|---|---|---|
| Run | Left / right | Left / right arrows |
| Jump (hold for higher) | Up (or 2nd button) | Up arrow |
| Sword (3-hit combo) | Fire | Space |
| Dodge roll (can't be hurt) | Down with a direction held, running or standing | Left or right, and down |
| Duck (head-high shots pass over) | Hold down | Down arrow |
| Drop through a plank | Down twice | the same |
| Sprint | Tap forward twice and keep holding | the same |
| Rising slash / plunge | Fire on the way up / down + fire in the air (bounces off what it hits) | the same |
| Landing roll (no landing stun) | Down just as she lands from a big drop | the same |
| Climb a high ledge | Jump at it, hold toward it; up to climb (or just keep holding up), down to let go | the same |
| Fireball (the Fireblade) | Down-forward + fire (or down, then forward + fire) | the same, with the sword key |
| Rising flame strike (the Fireblade) | Forward, down, down-forward + fire | the same |
| Ice shard (the Frostbite) | Hold down + fire, let go once charged (a quick tap throws a fireball) | the same |
| Water wave (the Frostbite) | Charge as above, push forward, let go | the same |
| Flame dash (the monks' scroll) | Tap forward twice (keep holding to sprint after it) | the same |
| Whirlwind cut (the swordmaster's tome) | Hold fire, let go once charged | the same |
| Start at region 1-7 (Standard) | F1-F7 on the title screen | |
| Pause, with a map of the area | P | P or pad Start |
| Quit | Esc or right mouse button (A1200) | Esc (not on the web) |
| Screen (web) | | C: TV / scanlines / sharp pixels, F: full screen |

Moves worth knowing:

- **Combo:** press fire again as a slash lands for up to three hits; the third
  hits harder. A press a moment too early is remembered, so tapping steadily
  keeps the blows coming. A slash can be cancelled into a jump or a dodge.
- **Dodging:** the roll goes through enemies and shots, and for a moment after
  it you can still pass through a body. She needs a breath between two rolls.
  Up in the roll's second half jumps out of it.
- **Bosses** flash before every attack. Watch the flash, then jump or roll
  through it; under half health they speed up. Stars round a boss's head mean
  he is stunned: that is the time to strike.
- **Boss tricks** (spoilers): let the orc's charge run into the wall; leap the
  tree's roots when they run along the floor, and his arms stick; bat the golem's
  boulders back at him; the wind harpy crashes if his dive misses; stand under the
  storm lord when his bolt is aimed at you, then get out of the way; meet Neve's
  dash with the blade; strike the warlock's orbs back.
- **Magic** refills slowly (the bar). Specials take Street Fighter style
  motions with generous timing for stiff Amiga sticks. The rising flame strike
  is free, can't be hurt as it starts, and hits hard on the way up. The
  charged ice shard flies through every enemy; the water wave (it costs more)
  stands tall, rolls along the ground through every enemy, sweeps grunts back
  and washes enemy shots away.
- **Flame dash** is a short burning lunge: she can't be hurt during it and
  hits everything in her path.

### Booting the Amiga version

It needs an A1200 (AGA, 2 MB chip RAM, Kickstart 3.x) and a joystick in port 2.
Put the disk in DF0:. Kickstart ROMs are copyrighted and not included.

- **THEA1200:** copy the ADF to a USB stick formatted exFAT or FAT32 (MBR).
  On firmware 1.0.2 and earlier, put it in a `Games` folder. Plug the stick in,
  choose it from the USB / media menu and start it as an A1200 floppy.
- **WinUAE:** in Quickstart choose *Amiga 1200*, set a Kickstart 3.1 ROM, and
  put the disk in DF0:. Then press Start. The default 2 MB chip RAM and
  no fast RAM is what the game is built for, though more RAM does no harm.
- **FS-UAE:** set `amiga_model = A1200` and `floppy_drive_0`, with a Kickstart 3.1 ROM in the Kickstarts folder.
- **Real A1200:** write the ADF to a floppy (or a Gotek), then boot from DF0:.

### Booting the A500 version

It needs an A500, A500+, A600 or A2000 with 1 MB in all (512 KB of Chip RAM and
the 512 KB trapdoor expansion, or more), PAL, and a joystick in port 2. Any
Kickstart should do: it runs without the operating system. Put disk 1 in DF0:, and
disk 2 in a second drive or in DF0: when the game asks. In FS-UAE set
`amiga_model = A500` and `slow_memory = 512`. The game is the same, with fewer
colours; [its page](docs/a500.md) says what differs.

### The arcade version

It runs in MAME, on a system ROM of its own, so no other ROMs are needed. MAME warns that the checksums are wrong: they
are, because the system ROM is ours. Coins buy the continues, and one bought at a boss starts at the boss. The rules are
Old School's until you change them in the operator's settings (F2), and left alone it plays its demos and shows the high
scores.

| Key | Does |
|---|---|
| 5 | Insert a coin |
| 1 or Enter | Start, continue |
| Arrows | Move; up jumps, down ducks |
| Space or Z | Sword |
| X, C, V | Jump, fireball, dodge |

![The arcade version](docs/screenshots/arcade.png)

### Android touch controls

| Touch | Does |
|---|---|
| Left half of the screen | A stick: put your thumb down anywhere and slide. Up is jump, like the joystick; down-forward rolls, double-tap forward dashes |
| SWORD | Fire (hold it with down for the Frostbite's ice charge) |
| JUMP | Jump (hold for higher); slide the thumb between JUMP and SWORD |
| MAGIC | Fireball; with the stick pushed up, the rising flame strike (lit once she has the Fireblade) |
| II / phone back | Pause (the map of the area) |

Bluetooth pads work on the phone too. To run the phone layout on a desktop:
`godot --path godot res://mobile.tscn` (needs touch, or emulate touch from mouse
in Project Settings).

## Building

On Ubuntu 24.04:

```sh
sudo apt install gcc libc6-dev gcc-m68k-linux-gnu make ffmpeg python3-pip python3-pil python3-numpy
pip install --break-system-packages zopfli   # packs the disk tighter: without it the game may not fit
make -C a1200 adf              # the A1200's disk: a1200/build/fireblade.adf
make -C a500                   # the A500's two disks: a500/build/fireblade500.adf, fireblade500-2.adf
make -C neogeo                 # the arcade version: neogeo/build/dist (also needs: sudo apt install sdcc)
```

To test it:

```sh
tools/run_checks.sh            # what GitHub Actions does: checks and builds (run_checks.sh setup installs all it needs)
tools/testing/check_parity.sh  # needs godot in the PATH: C and Godot logic must agree, every stage and boss fight
tools/testing/check_bot.sh     # a bot plays every level, then the whole game
tools/testing/boss_report.py   # how hard and how fair each boss is, at three skills
make -C a1200 test FREEZE=300 STAGE=4   # test disk: scripted input from stage 4, frozen at tick 300
```

The Godot version needs no build step: its data is already converted in
`godot/shared/`. After changing art, sound or levels, run
`python3 tools/assets/build_assets.py --godot` to refresh it (it needs ffmpeg when a
tune has changed); the other versions' Makefiles convert them themselves.
A level's text in `levels/src/` is made into rooms first, with `python3 tools/levels/rooms.py`:
[Contributing](CONTRIBUTING.md) has the steps for each kind of change. New files in `godot/shared/` must stay unimported
(`importer="keep"`) or the exports won't contain them: that command and the
Android and web builds run `tools/assets/godot_keep_imports.py`, which does that.

GitHub Actions builds the Amiga disks, the arcade version, the web version and the APK for every
pull request that touches them.

## Where things are

```
game/       the game itself: rules, enemies, bosses, story, in plain C with no hardware in it. Every version runs it
a1200/      Amiga 1200 version: display, input and disk around the game
a500/       Amiga 500 version
amiga/      what the two Amiga versions share: hardware names, music player, HUD, menus
neogeo/     arcade version: a Neo Geo cartridge and its own system ROM
godot/      web, Android and desktop version (its rules are a line-by-line port of game/)
levels/     areas drawn as text (src/), the Tiled maps made from them (rooms/), and the campaign
art/        source art: kaela/, mobs/ (enemies and bosses), backdrops/, tiles/, cuts/ (cutscenes), ...
audio/      music modules, instrument samples and sound effects
tools/      assets/ (art and levels to game data), disk/ (Amiga executables and disks), art/, audio/ and levels/
            (what makes the sources), testing/ (checks, playtest bots, emulator scripts), release/
docs/       design, technical spec, releasing, concept art
```

- [Game design](docs/design.md) and the [concept art](docs/concept/README.md) it started from
- [Technical spec](docs/tech-spec.md): Amiga targets and the rules both builds share
- [The A500 version](docs/a500.md) and [the arcade version](docs/neogeo.md)
- [Audio](audio/README.md), [Kaela's sprites](art/kaela/README.md), [enemies and bosses](art/mobs/README.md)
- [Contributing](CONTRIBUTING.md) and [making a release](docs/releasing.md)

## Licence

The code is under the [MIT licence](LICENSE); the art, music, levels and story
are under [CC BY 4.0](LICENSE-ASSETS). Much of the art is AI-generated.
[CREDITS.md](CREDITS.md) says how it was made and lists the third-party material.
