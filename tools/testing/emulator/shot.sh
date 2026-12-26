#!/bin/sh
# Boot an ADF in FS-UAE (A1200, built-in AROS ROM unless KICK is set) under a
# private Xvfb display and save a 1:1 320x256 screenshot after SECS seconds.
#   tools/testing/emulator/shot.sh DISK.adf OUT.png [SECS] [DISPLAY_NUM]
# DF1=disk2.adf puts a second disk in DF1.
# SERIAL=file keeps what the Amiga sends out of its serial port (a test build's timing: tools/testing/emulator/frames.py)
set -e
. "$(dirname "$0")/fsuae.sh"
ADF=$(readlink -f "$1"); OUT=$2; SECS=${3:-40}; DN=${4:-$((50 + $$ % 40))}
T=$(mktemp -d)
uae_config A1200 "$ADF" "$T" > $T/c.fs-uae
cat >> $T/c.fs-uae <<CFG
floppy_drive_speed = 0
${KICK:+kickstart_file = $KICK}
${SERIAL:+serial_port = $SERIAL}
${DF1:+floppy_drive_1 = $DF1}
${DF1:+floppy_drive_count = 2}
CFG
Xvfb :$DN -screen 0 800x600x24 >/dev/null 2>&1 & XP=$!
sleep 1
SDL_AUDIODRIVER=dummy DISPLAY=:$DN fs-uae $T/c.fs-uae >$T/log 2>&1 & FP=$!
sleep $SECS
uae_picture $DN "$OUT"
kill $FP $XP 2>/dev/null || true
rm -rf $T
