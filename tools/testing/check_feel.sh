#!/bin/bash
# How Kaela handles (feel_check.c): every dodge, buffered press and jump height.
set -e
. "$(dirname "$0")/lib.sh"
work_dir feel
build_levels
build_check feel_check feel_check.c
"$OUT/feel_check"
