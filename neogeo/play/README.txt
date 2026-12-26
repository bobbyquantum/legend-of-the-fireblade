LEGEND OF THE FIREBLADE: the arcade version
===========================================

It runs in MAME, the arcade machine emulator (https://www.mamedev.org, or "brew install mame" on a Mac). Everything
else is in this folder, the machine's own system ROM too: you need no other ROMs.

  Mac      in Terminal: type  sh  and a space, drag play.command onto the window, press Enter
           (or open play.command, and allow it in System Settings > Privacy & Security if the Mac asks)
  Linux    ./play.command
  Windows  put this folder's contents in MAME's folder, then open play.bat

MAME first says that the machine's ROMs have WRONG CHECKSUMS and may not run correctly. That is because this system ROM
is ours, and not the one the real machine came with. Press any key.

Or in a terminal, from this folder:

  mame neogeo fireblade -rompath roms -hashpath hash -ctrlrpath ctrlr -ctrlr fireblade -nvram_directory saves -cfg_directory saves


KEYS (a joystick or pad works too)

  5             insert a coin
  1 or Enter    start, and continue
  arrows        move; up jumps, down ducks
  Space or Z    A: sword
  X             B: jump
  C             C: fireball, once she has the Fireblade
  V             D: dodge
  F2            the operator's settings (hold it a moment)
  Tab           MAME's own menu, to change the keys
  Esc           quit


COINS

A coin buys a credit, a credit a game. When her lives are gone the machine counts down from 9: put in another coin and
press start, and she goes on: at the boss if it was a boss that beat her, or else from the start of the level (or its
second half). There is no limit to that, but her gold is gone.


SETTINGS (F2, or MAME's dip switch 1)

  RULES         OLD SCHOOL (as it comes: 3 hearts, and a heart found is worth half), STANDARD or STORY MODE
  CONTINUES     NO LIMIT, THREE or NONE
  LIVES         1 to 5 for each credit (the heads at the top count the extra ones)
  DEMO SOUND    ON or OFF
  BOSS RETRY    ON: a continue at a boss starts at the boss. OFF: from the level before him
  and coins per credit, free play, and clearing the scores
