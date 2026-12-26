#!/bin/bash
# Run the same scripted input through the C master logic and the Godot port,
# and fail if any tick differs.  Needs: gcc, python3 + Pillow, godot (4.3+).
#   STAGES="5 11" tools/testing/check_parity.sh   only these stages (names as below; default: all)
#   JOBS=2 ...                                   how many at once (default: one per core)
set -e
. "$(dirname "$0")/lib.sh"
GODOT=${GODOT:-godot}
work_dir parity
# a fresh clone must be imported once, or Godot finds no script classes and never quits
[ -f "$ROOT/godot/.godot/global_script_class_cache.cfg" ] || "$GODOT" --headless --path "$ROOT/godot" --import >/dev/null 2>&1 || true
python3 "$ROOT/tools/assets/build_assets.py" --levels "$OUT" --godot >/dev/null
build_check parity_native parity_native.c
build_check bot bot.c duel.c
# stage 0 = the full run from the title; the others start at each level.
# "4c": stage 4 again with Kaela's moves (the sprint, the combo, the roll); "42s": her specials in the keep; "42f": her dodges and handling;
# "10w"/"21w": the whirlwind cut with the wooden sword and with the Fireblade; "43v": back to the village to shop;
# "16u": up a shaft in the caves, against its wall, from the room below;
# "0i": the credits from the start menu, start to end and back; "0d": the title left alone, its demos in turn;
# "0m": the start menu, into Old School; "5y"/"43y": a boss who fells her again and again in Story; "5o"/"11o": Old School, a
# game over, then a continue, or giving up; "4h": Old School, on to the boss with the hearts she has left;
# "11p": on a platform with the treant's roots coming through it;
# "5p"/"43p": she dies over and over with a revive potion in her bag, drinks it or keeps it;
# "19t": the golem beaten by the bot with a sword sharpened twice, which bites only while he is stunned;
# "31t": the storm lord by one who only stands and strikes, so that he lets his lightning go;
# "5b" and the like: the boss beaten by the bot (duel.c), so that his tricks, both phases and his fall are compared too
STAGES=${STAGES:-0 $(python3 -c "import json;c=json.load(open('$ROOT/levels/campaign.json'));print(' '.join(str(i) for i,s in enumerate(c['stages']) if s['kind']=='level'))") \
    4c 42s 42f 10w 21w 16u 43v 0i 0d 0m 5y 43y 5p 43p 5o 11o 4h 11p 5b 11b 19b 25b 31b 37b 43b 19t 31t}
one() {
    name=$1; st=${name%[a-z]}; P=$ROOT/tools/testing; skill=1
    case $name in
        0) IN=$P/inputs/full_run.txt ;;
        *c) IN=$P/inputs/combo.txt ;;
        *s) IN=$P/inputs/specials.txt ;;
        *f) IN=$P/inputs/feel.txt ;;
        10w) IN=$P/inputs/spin_wood.txt ;;
        21w) IN=$P/inputs/spin_fire.txt ;;
        *u) IN=$P/inputs/shaft.txt ;;
        11p) IN=$P/inputs/platform.txt ;;
        *i) IN=$P/inputs/credits.txt ;;
        0d) IN=$P/inputs/demo.txt ;;
        *v) IN=$P/inputs/village.txt ;;
        0m) IN=$P/inputs/menu.txt ;;
        *y) IN=$P/inputs/skill.txt; skill=0 ;;
        *p) IN=$P/inputs/death.txt ;;
        *o) IN=$P/inputs/skill.txt; skill=2 ;;
        *h) IN=$OUT/$name.in; skill=2   # the bot, hurt on the way, then the boss's first blows
            BOT_SKILL=2 BOT_SLOP=10 BOT_SEED=1 BOT_DUMP=$IN "$OUT/bot" "$st" >/dev/null || true
            echo "300 -" >> "$IN" ;;
        *b) IN=$OUT/$name.in      # a middling player, who gets to see more of the fight than a perfect one
            BOT_REACT=24 BOT_SLOP=30 BOT_PLANS=16 BOT_DUMP=$IN.all "$OUT/bot" "$st" >/dev/null || true
            head -3000 "$IN.all" > "$IN" ;;
        31t) IN=$OUT/$name.in
            BOT_TANK=1 BOT_SLOP=20 BOT_SEED=1 BOT_DUMP=$IN.all "$OUT/bot" "$st" >/dev/null || true
            head -3000 "$IN.all" > "$IN" ;;
        *t) IN=$OUT/$name.in
            BOT_BLADE=2 BOT_SLOP=15 BOT_DUMP=$IN.all "$OUT/bot" "$st" >/dev/null || true
            { echo "0 S"; echo "0 S"; head -3000 "$IN.all"; } > "$IN" ;;
        *) IN=$P/inputs/boss.txt ;;
    esac
    "$OUT/parity_native" "$IN" "$st" "$skill" > "$OUT/$name.native"
    if [ "${name%h}" != "$name" ] && ! awk -v s="$st" '$3 != s && p == s && $11 == h && h < max { ok = 1 }
            { p = $3; h = $11; if (h > max) max = h } END { exit !ok }' "$OUT/$name.native"; then
        echo "stage $name FAILED: she did not come to the boss with the hearts she had left"; return 1
    fi
    # (a script that doesn't parse leaves Godot open for good, hence the timeout)
    timeout 300 "$GODOT" --headless --path "$ROOT/godot" -- --skill "$skill" --stage "$st" --parity "$IN" 2>/dev/null \
        | grep -E '^[0-9]' > "$OUT/$name.godot"
    if [ -s "$OUT/$name.native" ] && cmp -s "$OUT/$name.native" "$OUT/$name.godot"; then
        echo "stage $name parity OK: $(wc -l < "$OUT/$name.native") ticks identical"
    else
        echo "stage $name parity FAILED:"; diff "$OUT/$name.native" "$OUT/$name.godot" | head -20 | cut -c1-600; return 1
    fi
}
export -f one
export ROOT GODOT OUT
# xargs' status is not 0 if any of them failed
echo $STAGES | tr ' ' '\n' | xargs -P "${JOBS:-$(nproc)}" -I{} bash -c 'one {}'
