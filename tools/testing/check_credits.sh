#!/bin/bash
# Plays the credits (levels/credits_moves.txt) with the game as it is now, and fails if she is hurt in them: the recording
# has gone out of step. Then: tools/testing/credits_bot.sh
set -e
. "$(dirname "$0")/lib.sh"
work_dir credits
build_levels
build_check credits_bot credits_bot.c
"$OUT/credits_bot" check || { echo "The game has changed: record the credits again with tools/testing/credits_bot.sh"; exit 1; }
