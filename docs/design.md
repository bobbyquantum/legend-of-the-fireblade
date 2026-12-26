# Legend of the Fireblade — Game Design

What the game is and why it is that way. The [README](../README.md) has the controls,
the [technical spec](tech-spec.md) how it is built.

## Pitch

A 2D side-scrolling action-exploration game (metroidvania-ish) for the Amiga
A1200, with the same game on the A500, in the arcade and in Godot. When the armies of darkness burn her
village, Kaela sets out with a wooden sword, wins the Fireblade and its fire
magic, and fights through elemental realms to her lost sister and the warlock
of the Dark Tower.

Feel targets:

| Reference | What we take from it |
|---|---|
| Zool | Silky 50 fps scrolling, polish, instant response (not its speed: the pace is measured) |
| Ghosts 'n Goblins | Tough, readable enemies; knockback; every hit matters |
| Prince of Persia | Weighty, characterful animation; ledge grabs and climbing |
| Metroidvania | One connected world; abilities open new routes; backtracking |
| Zeliard | Journey structure: action level, boss, village to rest and gear up |

Pace: a measured action-platformer, not a speed run. Kaela's top run speed is
2 px per frame (100 px/s, about three seconds to cross a screen); the weight
comes from animation and hits, the smoothness from locked 50 fps scrolling.

The core tension: PoP-style animation is committed, while control must stay
responsive. Rule: **movement and attacks are always responsive** (attacks cancel
into jump or dodge after their active frames); rich, committed animation is
reserved for idles, landings, ledge climbs, and transitions where the player
expects a beat.

Her death is one of those beats (`dead_tick` in `death.inc.c`): the last blow freezes
the screen red, then everything crawls at a third of its speed while she is
thrown back, sinks to her knees and falls, and the music dies away with her,
about four seconds in all. Fire hurries only the end of it. If she holds a
revive potion the game then asks whether to use it (up again where she fell, or
at the checkpoint out of a pit) or keep it for a better moment, which costs the
life as usual.

## Story

Backstory matters less than the action in this kind of game, so the intro is
short and the story is told mostly through levels, villages and bosses.
The outline:

1. Kaela lives a peaceful life in her village. The armies of darkness appear
   and burn it. The village elder tells her to find the Fireblade.
2. **Level 1, the burning village**: Kaela fights her way out with a wooden
   sword against orc-like monsters, and escapes into the forest.
3. A wisp leads her to a cave, where she is blessed with the **Fireblade** and
   her fire magic awakens.
4. She learns of her **sister, Neve**, separated at birth and raised by the evil
   **warlock of the Dark Tower**. The sister holds the **Frostbite dagger**,
   which grants ice magic.
5. A forest level, then the journey loop: **level, boss, village**, four or
   five times, with elemental bosses (earth, wind, thunder, ...).
6. An epic battle with her sister, who lies beaten but not dead (she slumps to the
   ground and Kaela walks over to her before the story card). Kaela now
   dual-wields fire and ice and gains water abilities.
7. Final battle against the warlock, who wields earth, wind and thunder.
   Kaela defeats him, harmonises the elements, releases her power, reunites
   with her sister, and they live in peace.

The first intro script ([intro-script.txt](intro-script.txt): Guardians, Queen
Lysandra, Dragonlord Varek) is concept material, and tells another story.

Cast: **Kaela** (player), her sister **Neve** (rival, then ally), the **warlock of
the Dark Tower** (final antagonist), the **village elder**, the **wisp**.

## Player: Kaela

She starts with a wooden sword. The Fireblade and its magic come in the caves, and
ice and water after the battle with her sister.

### Moves

- Run with fast acceleration and short skid; variable-height jump (release early
  to cut the jump); coyote time and jump buffering. The arc hangs a little at the
  top of a held jump, and a jump that clips a corner overhead by up to 5 px
  slips past it.
- 3-hit ground sword combo; air slash; a rising slash on the way up; a plunge, blade
  down, that bounces off what it hits.
- Dodge roll, from a run or a standstill, that nothing can hurt; a duck (her
  box is 32 px high, so what flies 34 px or more above the floor misses).
- Three ways to play, picked on the start menu, which gives only their names; the
  README says how they differ. Standard is what everything is tuned for. The rules
  are in `set_skill` and `more_hearts` (`game/damage.inc.c`) and `Game.ease`: Story takes
  the lives away and wears a boss down each time he fells her; a heart found is
  worth half of one in the other two (`HALF_MAX_HP` at the most); Old School has 3
  hearts, 3 continues that cost her gold, no way back to a village, and boss
  fights begun with the hearts she has left (`Game.carry`). A boss is as sturdy in
  all three for the same finds (`hearts_found`). `Game.lives` counts the extra lives,
  her heads in the HUD: a death with none left is a game over. Except in Story the
  trader's sharpening bites a boss only while he is stunned (`sharp_lost`), and the
  storm lord strikes back after three blows (`STORM_BLOWS`), or standing and
  striking would beat most of them (`boss_report.py`'s last table).
- The credits (*Credits* on the start menu, and after the ending) play themselves in
  four rooms whose platforms are the names. The script is `levels/credits.json`:
  after a change run `tools/levels/credits.py`, which builds the rooms, then
  `tools/testing/credits_bot.sh`, in which a bot works out Kaela's moves again and
  records them in `levels/credits_moves.txt`. The recording only fits the game's
  rules as they were: a change to how she or the grunts move needs a new one too,
  and `tools/testing/check_credits.sh` says when.
- The title screen or its menu left alone for 40 seconds (`T_DEMO_WAIT`) starts a
  demo: the burning town, the rock golem, the forest and the elder treant in
  turn, back at the title after each. Any press ends one, fire on the menu.
  `levels/demos.json` lists them, and `tools/testing/demo_bot.sh` has a bot play
  them and records its moves in `levels/demo_moves.txt`, much as in the credits.
  When a change to the game puts one out of step,
  `tools/testing/check_demos.sh` (and so the pull request) fails: record them
  again and commit the result. In a player's hands a demo gone wrong would only
  end early, back at the title.
- A fall into a pit costs a heart and puts her back at the checkpoint; it only
  costs a life when it was her last heart. A hit pushes her back about a tile.
- Every grunt winds up for at least 18 ticks (0.36 s) before it strikes.
- Presses of fire and of the dodge are remembered for 8 ticks, so a press
  during a blow or a roll isn't lost. `tools/testing/check_feel.sh` checks all
  of this and measures the jump (82 px) and the roll (55 px).
- A room knows the first rows of the rooms above and below it, so she can't get
  into their walls as the screen flips. `tools/testing/check_walls.sh` plays at
  random from every spot in every room to prove it. In a place too low to stand
  up in she keeps rolling, the way the player holds.
- Special moves are fighting-game style joystick motions plus fire, kept short and
  forgiving (`T_MOTION`) so they never get in the way of movement.
- Ledge grab and pull-up (PoP flavour, but quick).

### Powers

Each one is a weapon, and most open ways that were shut (see Gates):

| Power | Found | In a fight | On the way |
|---|---|---|---|
| Whirlwind cut | the swordmaster's tome, in the forest | A charged spin that reaches both sides | |
| The Fireblade | on its altar, in the caves | A stronger blade, fireballs, the rising flame strike | Burns thorns |
| Flame dash | the monks' scroll, on the mountain | A lunge nothing can hurt, through everyone in its path | Breaks cracked rock, crosses gaps |
| The Frostbite | won from Neve | The ice shard, charged, flies through every enemy | |
| Water | with the Frostbite | A wave that sweeps grunts back and washes shots away | Puts out walls of fire |

### Hearts, magic and gold

- Hearts: 5 to start with (3 in Old School). Each area hides one more.
- Magic: a bar that fills again slowly. Fireballs, ice and the wave cost some of it; the
  rising flame strike is free.
- Gold: dropped by enemies, spent with the villages' trader.

## Controls

Fully playable with a one-button joystick, as most Amiga owners have:

| Joystick | Action |
|---|---|
| Left / right | Run |
| Up | Jump (Zool style) |
| Down | Duck; with a direction, dodge |
| Fire | Sword |
| Motions + fire, or holding fire | Special moves |

A second button (pin 9, as on Sega-style pads) also jumps. Godot takes the arrow keys and
Space, used like the one-button joystick, or a gamepad; the arcade version has buttons for
the sword, jump, fireball and dodge. The README lists every move.

## World

Seven regions, each a level or two and a boss, with a village on the road between
them, in the order below. Every boss is a Cuphead-style
dodge fight: a fixed cycle of attacks, each telegraphed (the boss flashes
before it acts), readable patterns, and a faster second phase at half health.

Each boss has one trick to him, so that no two are beaten the same way and the
good opening is earned. It leaves him stunned: stars round
his head, touching him is safe, and blows do half as much again.

| Boss | The trick | What stops her just swinging |
|---|---|---|
| Orc chief | His charge, dodged, ends in the wall | After three blows he springs back and charges |
| Tree | Roots sweep along the floor: over them, and his arms are stuck | Slams in front of him, roots under her feet, through a platform too if she is up on one |
| Golem | A thrown stone struck back breaks a boulder off him | His armour halves blows; a low stomp up close |
| Wind harpy | The dive, dodged, ploughs him into the ground | He hovers, and a gale pushes her away |
| Storm lord | The bolt aimed at her, lured onto him | He hangs over her, out of easy reach; three blows fill him with lightning, and after a warning he lets it go all round him (not in Story) |
| Neve | A blade that meets her dash stops it dead | Circling, she turns every blow aside and answers |
| Warlock | An orb struck back, or his own bolt | He blinks away when he is struck |

Fair means an attack can always be got out of by someone who only dodges. The
planning bot (`tools/testing/duel.c`) measures it: it knows the rules, sees
things about a quarter of a second late, and can't know of an attack that
hasn't been signalled. `tools/testing/boss_report.py` has it fight every boss at
three skills, then only dodge; if it is still hit often, the attack is at fault,
not the player. Run it after any change to a boss or to how Kaela moves.

| # | Level | Boss | Grunts |
|---|---|---|---|
| 1 | Burning town | Orc chief | Orcs, bats |
| 2 | Forest | Tree / vine boss | Bandits, sprouts, hawks |
| 3 | Caves and tunnels (the Fireblade) | Rock monster | Beetles, bats |
| 4 | Cliff / mountain top | Wind harpy | Raiders, hawks |
| 5 | Dark city outskirts | Storm and thunder boss | Thugs, sparks |
| 6 | Frozen tower | Neve, ice battle | Frost guards, frost wisps |
| 7 | The dark keep | The warlock, multi-element | Cultists, imps |

Beating a boss heals her. The most hearts she can have grows with the hidden ones, one in each area.

### Areas, rooms and gates

Each level is an *area*: a picture of connected rooms, drawn as text in
`levels/src/<area>.txt` and cut into Tiled maps by `tools/levels/rooms.py` (its
header documents the map characters). A room is one screen tall and up to 120
tiles wide; Kaela flips to the next room when she steps, climbs, jumps or falls
out of it, Flashback style. Areas branch: rooftop or cellar routes, canopy
over a chasm, a dungeon under the keep, and every area hides a heart off the
main path.

Gates are tiles that a move or power breaks, and stay broken for the stage:

| Gate | Opened by | First seen |
|---|---|---|
| Crates | any sword blow, the dash | Town |
| Thorns | the Fireblade (slash or fire magic), the dash | Caves (after the Fireblade) |
| Cracked rock | the flame dash (tap FORWARD twice) | Mountain (the scroll is found there) |
| Wall of fire | the water wave (charge ice with DOWN + FIRE, push FORWARD, let go) | Dark keep |

Pickups: the Fireblade lies on an altar in the lower caves, the flame dash
scroll on the mountain path, hearts (one more in Story Mode, half of one otherwise).
Dying returns her to the last checkpoint (set on safe ground when she changes
room or travels far), with broken gates left broken.

Traversal (Flashback / Prince of Persia flavour): ledge grab and climb (up to 7
tiles), DOWN at an edge to hang and drop, a running vault over 1-tile blocks,
DOWN with a direction held to roll (and roll under 2-tile gaps; she keeps rolling
while the ceiling is low), a hard landing after a long drop (she staggers;
from very high she is hurt unless DOWN is pressed just before landing, which
turns it into a roll).

Authoring rules learned the hard way (rooms.py does not check them all):
floors in a lower band at local row 4 or below (row 5+ is best) or she
ping-pongs between rooms; a way up into the band above is a solid ledge whose
top is the shared row, or a one-way plank on the shared row reached from a
floor 4 rows lower; she needs 4 free rows above anything she stands or hangs
on; jumps reach 5 rows up and 4 tiles across. `tools/testing/bot.c` follows
each area's route of waypoint marks; run it on every stage after a change.

## Enemies

- Each region has a walker (the forest two) and a flyer, 64x64 bobs.
- Bosses are 64 px (orc chief, sister, warlock) or 96 px bobs.
