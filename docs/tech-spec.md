# Technical spec

The Amiga 1200's limits are the master spec. Every version runs the same rules
and the same levels, so jump arcs, timings and fights are the same everywhere.
The other two machines have pages of their own: the [Amiga 500](a500.md) and
the [arcade version](neogeo.md) (a Neo Geo cartridge for MAME).

## Targets

| | Amiga 1200 | Godot |
|---|---|---|
| Machine | 68EC020 at 14 MHz, 2 MB of Chip RAM, AGA, no Fast RAM needed | web, Android, Windows, macOS, Linux |
| Also runs on | THEA1200, WinUAE, FS-UAE | |
| Resolution | 320×256 PAL | 320×256, scaled up |
| Speed | 50 pictures a second, locked to the vertical blank | 50 Hz fixed tick, logic only in the tick |
| Comes as | one bootable disk | a web page, an APK |

## One game, four front ends

`game/game.c` is the whole game: movement, fights, rooms, the campaign, menus,
lives. It has no hardware in it. A front end calls `game_tick(&game, input)`
fifty times a second and draws what is in the `Game` struct.

| | |
|---|---|
| `game/` | the rules. `game.h` has every constant and struct |
| `a1200/src/` | the A1200's front end |
| `a500/src/` | the A500's |
| `amiga/` | what those two share: music player, HUD, text screens |
| `neogeo/src/` | the arcade version's |
| `godot/scripts/` | Godot's, with `game_logic.gd`, a line-by-line port of `game/` |

`tools/testing/check_parity.sh` plays the same inputs into the C and the
GDScript on every stage and wants the same state after every tick.

`game.c` and each `main.c` are one compilation unit in parts: the `*.inc.c`
files, included in order from a list at the top that says what each is for.
The compiler sees everything at once and can inline across the parts, which
saves disk blocks and raster lines that neither Amiga has to spare.

### Rules for game logic

- Whole numbers only. Positions and speeds are in 1/16 pixel.
- A fixed 50 ticks a second.
- Boxes against boxes, and boxes against 16×16 tiles that are solid, one-way or
  nothing.
- Every function has its twin in `game_logic.gd`, under the same name without the `game_` in front. What draws random
  numbers or moves things must happen in the same order in both.

## From sources to game data

`tools/assets/build_assets.py` reads the maps (`levels/`), the art (`art/`) and
the sound (`audio/`), and writes C data and region files for the Amigas
(`--amiga`), or `godot/shared/` (`--godot`). The modules beside it have a
subject each: `tiles.py`, `sheets.py`, `kaela.py`, `backdrops.py`,
`world_map.py`, `music.py` and so on.

Maps are drawn as text in `levels/src/`, made into [Tiled](https://www.mapeditor.org/)
rooms by `tools/levels/rooms.py`, and can be opened there. The art tools
(`tools/art/`) turn painted sources into indexed PNGs within the palettes below;
their results are in the repository, so a build doesn't need them.

## The A1200's display

- **Dual playfield**, 4 + 4 bitplanes. Playfield 1 is the level in 16 colours,
  playfield 2 the backdrop in 16 more (colours 32-47).
- **Bitplane fetch at 2x** (`FMODE=$000D`, which keeps sprites 64 px wide): 11
  longs from `DDFSTRT $28`. Bitplane pointers move in 32 px steps and `BPLCON1`
  delays the rest.
- **The level's bitmap** is as wide as the widest level (1984×256, 248 KB). Its
  tiles are drawn once, when a room is entered, and scrolling only moves
  pointers.
- **The copper** paints a sky of 121 steps, re-points the backdrop at each band
  (see Scenery) and swaps in the HUD at the top and the boss's row at the foot.
- **Kaela is hardware sprites**, 64 px wide, attached in pairs for 15 colours of
  her own: sprites 0/1 her body, 2/3 what is in front of her: the sword's arc,
  her fireballs, sparks. She stands 64 px tall in cells of 128×96. Sprite 4
  has the weather.
  - A set of frames per sword, facing right only, packed for quick unpacking: a
    mask byte a line and the longs that aren't zero. Eight frames are kept
    unpacked; another is made after the tick, mirrored as it is written when she
    faces left (`kaela_unpack` in `kaela.inc.c`, the loops in `kaela.S`).
- **Enemies, bosses and shots are blitter objects**, cookie-cut, cut to the rows
  their frames use, with the background saved and put back.
- **The blit queue**: a frame's blits are queued and the blitter's interrupt
  starts each next one, so the CPU goes on with the tick meanwhile.
- **Boss arenas**: double buffered (`dbl` in `main.c`). An arena is 384 px wide,
  so the level's bitmap holds it three times side by side: two copies that take
  turns on show and a clean one the background is put back from. A frame is drawn
  right after the tick into the copy out of sight (`draw_ahead`) and shown once
  the blitter is done, so nothing races the beam: a late frame holds the picture
  a fiftieth of a second longer, it never loses a shot.
- **Bosses' shots**: sheets of their own, one a region (`tools/art/mobs/shots.py`,
  `shots_<region>`), about 22 px across with a black outline and a near-white
  core; the hit box stays 12×12. `game_shot_frame` picks the picture. In a boss's
  arena shots fly at 3/4 of the speed they are written with, never run out in
  mid-air, and a blade catches them from 5 px further (`T_ARC_*`, `SMASH_EASY`
  in `game.h`). A shot wider than 24 px costs the A1200 a third word a line:
  eight at once (the wind harpy's ring) are then late.
- **A frame**: changes to the copper list and sprites in the vertical blank, then
  the bobs from the top of the screen down, ahead of the beam, then the game's
  tick, then what can be made ready for the next frame. Test builds measure each
  part (`profile.inc.c`).

## Memory and disk

There is no Fast RAM to count on, so everything is in 2 MB of Chip RAM, and both
it and the disk are nearly full. The build fails when the disk overflows.

- The disk starts a small loader, which reads the packed program (`FB.game`) and
  unpacks it in place. The big data inside it stays packed until it is needed.
- `FB.<region>`: a region's tiles, backdrop, flames and enemies, read when Kaela
  enters it and kept packed until the next one's.
- `FB.audio`: the instruments, which all tunes share, and the sound effects.
- `FB.pics`: the story's pictures and the world map. Lossless packing made them
  36 KB each, too much for one disk, so they have a format of their own
  (`pic.c`, `tools/assets/picenc.c`): 8x8 blocks of DCT coefficients, like a
  JPEG, with an adaptive binary range coder, at about 10 KB each. They are kept in true
  colour, and the Amiga dithers them to up to 239 colours as it unpacks them.
  That takes about 5 seconds, so while a card is on show the next one is
  unpacked behind it, or the next level's region read (`cut_read_ahead`).
- If the disk overflows after a change, raise `STEP` in `tools/assets/cutscenes.py`:
  coarser pictures take less room.
- To read a file the system is let back in for a moment (`os_up`, `os_down` in
  `cutscenes.inc.c`) while an interrupt server keeps the music playing.
- Other packing is raw DEFLATE, by Zopfli. The loop over its codes is assembler
  (`inflate_codes.S`: 56 KB in a third of a second). Sixteen-colour art is packed as
  bytes of two pixels, not bitplanes, which is a quarter smaller, and turned into
  planes after (`chunky.S`).

The game takes the machine over while it runs (`LoadView(NULL)`, `OwnBlitter`,
`Forbid`) and puts everything back when it ends, so it starts from the boot
disk, the Shell or Workbench.

## Scenery

- **Parallax by bands**: each region's backdrop is a stack of bands
  (`backdrops.json` `bands`: first line, scroll rate in 1/16ths of the
  camera). At the first line of each band the copper re-points playfield 2
  and sets its scroll; a band may start on any line. The copper list's body
  (sky and band re-points) is rebuilt when a region with other bands starts.
  Nothing may straddle a band's first line, or it tears as the bands slide
  apart: `make_backdrops.py` refuses to write such a backdrop.
- **Backdrops** (`tools/art/backdrops/make_backdrops.py`) are 384 px wide repeating
  strips, painted (see below) or procedural (periodic noise, ridgelines lit from the left,
  firs, skylines, fire, glows) with ordered dithering, 15 colours per region.
  Packed in the region's file, unpacked at level start into a 768 px wide
  bitmap (98 KB of Chip RAM).
- **Per-band palettes**: a band may carry 16 colours of its own (`bands`
  entry `[line, rate, palette]`). The copper loads the colours that differ
  from the band above over the 4 lines before the band starts; those lines
  may only show colours the band keeps (`check_bands` enforces it, and
  `build_assets.py` runs it). Palette effects (`fx`) name their band.
- **Painted backdrops** (`tools/art/backdrops/painted.py`): when
  `art/backdrops/painted/<region>/spec.json` exists, the backdrop is built
  from painted pictures, one per depth layer on a magenta background: each
  is scaled, made to wrap, cut to its band and faded into a flat haze the
  next band starts on; 15 colours per band by k-means (pinned colours kept,
  e.g. a fire ramp), Bayer-dithered. With `glow` stops the haze between the
  layers is see-through instead and the copper's sky gradient shows there,
  which costs none of the 15 colours. `tools/art/backdrops/preview.py` renders
  the result with its band palettes.
- **Animated fire** (`tools/art/fire/flames.py`): a looping flame simulation
  (rising, turbulent value noise, seamless loop). Up to 5 backdrop flames
  per region, each a 32 px wide rectangle with 6 frames, blitted in turn
  into the copies of the period that are on screen (`animate_flames`,
  about 10 raster lines a frame). Flame tiles use the same simulation.
- **Fades**: going between rooms, levels and cards fades the copper colours
  out over 6 frames, redraws under a blank copper list, then fades in. The
  game waits meanwhile. The world map cuts straight in and out.
- **The boss's row**: in a boss fight the last 16 lines, solid ground in every
  arena, show his name and bar, so the HUD keeps her gold and lives
  (`update_boss_row` in `hud.inc.c`). The copper list has a jump at line 240, a
  move to a register that does nothing until the fight starts; it leads to a
  short list of its own with the HUD's 4 planes and colours.
- **Tiles** (`tools/art/tiles/make_tiles.py`): a sheet per region. Maps only
  use positions 0-15; the build picks the look of each cell from its neighbours
  (`gfx_map` in `tools/assets/tiles.py`, which lists what every position is
  for): ledge ends, the band under a top, deeper soil, house and tree kits,
  grip marks. Collision still reads the map's own tiles, so a redrawn tile
  can't move a ledge. `make_tiles.py` finishes with two hand-made sets, painted
  over the plainer first ones: `tools/art/tiles/ground.py` (stones, turf,
  cobbles, masonry, pillars; its stones run on over a 32 px square, so
  `gfx_map` picks by odd and even column and row) and `props.py` (the small
  things on the ground and the braziers, drawn as text, a letter a pixel).

## World map

- Shown after the opening story and after each boss's card (`"map": <stop>`
  on a card in `levels/campaign.json`): fire on the card opens the map
  (`MODE_MAP`), fire again goes on. The route draws itself on to the next stop
  1 px a tick after `T_MAP_DELAY`; the next stop's marker pulses.
- Art: a painted map (`art/map/source.png`). `tools/art/map/build_map.py`
  traces the painted route (rough waypoints snapped to the red path), paints
  the route and markers out, scales to 320x256 and quantises to 240 colours,
  darkest first (`art/map/map.png`, `art/map/path.json`). Colours 240-250 are
  the route, trail and markers, set in `tools/assets/world_map.py`.
- Amiga: its own copper list (8 bitplanes, one playfield, all 256 colours
  through the `BPLCON3` banks, sprites off). The picture is stored raw (it
  hardly packs: 80 of 82 KB) and blitted into the level bitmap's first 90 KB
  (352 px rows, picture at x 32), then the route and markers are plotted by
  the CPU. The pulse is three copper colour words a frame.
- Godot (`main.gd`, `draw_map`) plots the same pixels in the same order from
  `godot/shared/map/`; screenshots match the Amiga's pixel for pixel.

## Toolchain

- **Ubuntu's own `gcc-m68k-linux-gnu`**, freestanding, no libc. Assembly is GNU
  `as`: start-up, interrupts, and the loops C is too slow for.
- The program is linked at address 0 with its relocations kept
  (`amiga/link.ld`), and `tools/disk/elf2hunk.py` makes an AmigaDOS executable
  of it that relocates itself (`start.S`): a `HUNK_RELOC32` would take 12 KB of
  the full disk.
- `tools/disk/make_adf.py` writes the bootable disk (FFS).

## Testing

`tools/run_checks.sh` runs what a pull request does: every build, and the checks below except the two marked *by hand*,
which take long. In `tools/testing/`:

| | |
|---|---|
| `check_parity.sh` | C and GDScript agree on every stage |
| `check_shared.py` | `godot/shared/` is what the art, sound and levels make now |
| `check_walls.sh`, `check_feel.sh`, `check_death.sh` | nothing gets into a wall; movement and death are as they should be |
| `check_demos.sh`, `check_credits.sh` | the recordings of the title's demos and the credits still fit the game |
| `check_bot.sh` | a bot plays every level, then the whole game (*by hand*) |
| `boss_report.py` | how hard and how fair each boss is (*by hand*) |
| `emulator/shot.sh`, `record.sh` | a picture or a film of a disk in FS-UAE |

The [A500](a500.md) and the [arcade version](neogeo.md) have a check each that replays the bot's playing on the emulated
machine: `a500/tools/check.sh` (*by hand*) and `neogeo/tools/check.py`.

`make -C a1200 test FREEZE=<tick> STAGE=<stage>` builds a disk that plays
recorded inputs and freezes at that tick, with a bar of raster time at the top.
Godot's picture of the same tick matches it pixel for pixel.

Kickstart ROMs are copyrighted and are **never** committed here. FS-UAE's
built-in one runs the game too.
