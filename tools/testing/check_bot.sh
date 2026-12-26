#!/bin/bash
# Playtest bot: plays every level stage, then the whole game from the title,
# with the master logic. A stage it cannot clear needs a look.
set -e
. "$(dirname "$0")/lib.sh"
work_dir bot
build_levels
build_check bot bot.c duel.c
"$OUT/bot"
"$OUT/bot" full
