#!/bin/bash
# Kaela's death and the revive potion's question (death_check.c).
set -e
. "$(dirname "$0")/lib.sh"
work_dir death
build_levels
build_check death_check death_check.c
"$OUT/death_check"
