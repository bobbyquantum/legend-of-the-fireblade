#!/bin/sh
# Boot an ADF in FS-UAE (A1200, built-in AROS ROM unless KICK is set) and record what Paula plays: SECS seconds of
# audio to OUT.wav, starting SKIP seconds after boot, through a PulseAudio null sink. A screenshot goes to OUT.png.
#   tools/testing/emulator/record.sh DISK.adf OUT [SECS] [SKIP] [DISPLAY_NUM]       (needs pulseaudio, parec, Xvfb, fs-uae)
# SERIAL=file as in shot.sh.
set -e
. "$(dirname "$0")/fsuae.sh"
ADF=$(readlink -f "$1"); OUT=$2; SECS=${3:-60}; SKIP=${4:-8}; DN=${5:-$((50 + $$ % 40))}
T=$(mktemp -d)
pulseaudio --check 2>/dev/null || pulseaudio --start --exit-idle-time=-1 >/dev/null 2>&1
SINK=rec$DN                                 # a sink of its own, so that several can record at once
pactl list short sinks | grep -q "\b$SINK\b" || pactl load-module module-null-sink sink_name=$SINK >/dev/null
uae_config A1200 "$ADF" "$T" > $T/c.fs-uae
cat >> $T/c.fs-uae <<CFG
floppy_drive_speed = 0
${KICK:+kickstart_file = $KICK}
${SERIAL:+serial_port = $SERIAL}
CFG
Xvfb :$DN -screen 0 800x600x24 >/dev/null 2>&1 & XP=$!
sleep 1
PULSE_SINK=$SINK DISPLAY=:$DN fs-uae $T/c.fs-uae >$T/log 2>&1 & FP=$!
sleep $SKIP
parec -d $SINK.monitor --file-format=wav "$OUT.wav" & RP=$!
sleep $SECS
kill $RP 2>/dev/null || true
uae_picture $DN "$OUT.png"
kill $FP $XP 2>/dev/null || true
rm -rf $T
