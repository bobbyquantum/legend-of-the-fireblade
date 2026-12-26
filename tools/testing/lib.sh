# What the check scripts share: source it (bash).
#   work_dir NAME                   sets OUT, a folder of the script's own under $TMPDIR, kept from one run to the next
#   build_levels                    the levels as C, for the programs below
#   build_check PROGRAM SOURCE...   $OUT/PROGRAM: the sources (in tools/testing) with the game's logic and its levels
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)

work_dir() {
    OUT=${TMPDIR:-/tmp}/fireblade-$1
    mkdir -p "$OUT"
}

build_levels() {
    python3 "$ROOT/tools/assets/build_assets.py" --levels "$OUT" >/dev/null
}

build_check() {
    local program=$1; shift
    (cd "$ROOT/tools/testing" && gcc -O2 -Wall -I"$ROOT/game" -o "$OUT/$program" "$@" "$ROOT/game/game.c" "$OUT/level_data.c")
}
