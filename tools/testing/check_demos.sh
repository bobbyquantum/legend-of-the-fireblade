#!/bin/bash
# Plays the title screen's demos (levels/demo_moves.txt) with the game as it is now, and fails if one has gone out of
# step: she dies, is badly hurt, gets nowhere, or the boss still stands at the end. Then: tools/testing/demo_bot.sh
set -e
. "$(dirname "$0")/lib.sh"
work_dir demos
build_levels
build_check demo_bot demo_bot.c
"$OUT/demo_bot" check || { echo "The game has changed: record the demos again with tools/testing/demo_bot.sh"; exit 1; }
