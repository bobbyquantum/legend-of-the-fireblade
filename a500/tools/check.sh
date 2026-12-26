#!/bin/bash
# The bot's own playing, on an emulated A500 and on this machine: the game must end up in the same state.
#   a500/tools/check.sh TICKS STAGE...        e.g. 600 4 19 43; JOBS=3 emulators at once
# A stage 50.3 is the third room of the credits (stage 50), d2 the title's second demo: both play by themselves.
# And d0 is the title left alone till it starts the first: rm build/game.o; XCFLAGS=-DT_DEMO_WAIT=150 tools/check.sh 1400 d0
# Prints, for each stage: the pictures shown a second, and "same" or both states. Needs fs-uae, Xvfb, imagemagick (the
# last picture is left in $OUT/sN.png) and the cross compiler. The emulator runs as fast as it will go (warp).
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
. "$ROOT/tools/testing/emulator/fsuae.sh"
OUT=${OUT:-${TMPDIR:-/tmp}/fireblade-a500}
TICKS=$1; shift
export FB_ZOPFLI_ITER=1                     # quicker packing: a test disk has room
mkdir -p "$OUT"
cd "$ROOT/a500" || exit 1
make build/level_data.c >"$OUT/make.log" 2>&1 || { tail "$OUT/make.log"; exit 1; }
gcc -O2 -w -I"$ROOT/game" -o "$OUT/bot" "$ROOT/tools/testing/bot.c" "$ROOT/tools/testing/duel.c" "$ROOT/game/game.c" \
    build/level_data.c || exit 1

run() {                                     # stage, display
    local s=$1 d=$2 t i x f got want
    t=$(mktemp -d)
    uae_config A500 "$OUT/s$s.adf" "$t/fs" > "$t/c.fs-uae"
    printf '%s\n' "slow_memory = 512" "warp_mode = 1" "serial_port = $OUT/s$s.ser" >> "$t/c.fs-uae"
    : > "$OUT/s$s.ser"
    Xvfb ":$d" -screen 0 800x600x24 >/dev/null 2>&1 & x=$!
    sleep 0.5
    SDL_AUDIODRIVER=dummy DISPLAY=:$d fs-uae "$t/c.fs-uae" >"$t/log" 2>&1 & f=$!
    for ((i = 0; i < 450; i++)); do sleep 0.2; grep -aq '^E' "$OUT/s$s.ser" && break; done
    uae_picture "$d" "$OUT/s$s.png"
    kill $f $x; wait $f $x 2>/dev/null
    rm -rf "$t"
    got=$(grep -a '^state' "$OUT/s$s.ser" | sed 's/state //' | tr -d '\r' | xargs)
    want=$(xargs < "$OUT/s$s.host")
    # a record a picture: tick, ticks it ran, lines for the game, for drawing, for the blitter, blanks since the last
    tr -d '\r' < "$OUT/s$s.ser" | awk -v s="$s" -v r="$([ "$got" = "$want" ] && echo same || echo "DIFFERS a500: $got pc: $want")" '
        NF == 6 && !/[^0-9 ]/ && n++ && $6 < 30 { p++; t += $2; b += $6 }
        END { printf "stage %-4s %4d ticks, %.1f pictures a second: %s\n", s, t, b ? 50 * p / b : 0, r }'
    [ "$got" = "$want" ]
}

bad=0 d=80
for s in "$@"; do
    stage=${s%.*}
    if [ "${s#d}" != "$s" ]; then
        echo "9999 -" > "$OUT/b$s.txt"; stage=0 n=$s:$TICKS
    elif [ "$stage" != "$s" ]; then
        echo "9999 -" > "$OUT/b$s.txt"; n=${s#*.}:$TICKS
    else
        BOT_DUMP=$OUT/b$s.txt "$OUT/bot" "$s" | tail -1 > "$OUT/bot$s.log"
        n=$(awk -v m="$TICKS" '{ n += $1 } END { print n - 5 < m ? n - 5 : m }' "$OUT/b$s.txt")
    fi
    make test FREEZE="$n" STAGE="$stage" INPUTS="$OUT/b$s.txt" >"$OUT/make.log" 2>&1 || { tail "$OUT/make.log"; exit 1; }
    gcc -w $XCFLAGS -Dgame=g -I"$ROOT/game" -I"$ROOT/tools/testing" -Ibuild -o "$OUT/host" tools/host_run.c "$ROOT/game/game.c" build/level_data.c || exit 1
    "$OUT/host" > "$OUT/s$s.host"
    mv build/test.adf "$OUT/s$s.adf"
    while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-3}" ]; do wait -n || bad=1; done
    d=$((d + 1))
    run "$s" $d &
done
while [ -n "$(jobs -p)" ]; do wait -n || { [ $? = 127 ] && break; bad=1; }; done
exit $bad
