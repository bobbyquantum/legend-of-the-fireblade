#!/bin/bash
# Random play from every spot in every room (wall_check.c): she must never end up inside a wall. A few seconds.
set -e
. "$(dirname "$0")/lib.sh"
work_dir walls
build_levels
# (wall_check.c takes game.c in itself, to get at its walls)
gcc -O2 -Wall -I"$ROOT/game" -o "$OUT/wall_check" "$ROOT/tools/testing/wall_check.c" "$OUT/level_data.c"
"$OUT/wall_check" "$@"
