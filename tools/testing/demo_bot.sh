#!/bin/bash
# Records Kaela's part in the title screen's demos again: levels/demo_moves.txt, from demo_bot.c. Needed when
# check_demos.sh says that one is out of step: after a change to how she, the enemies or the bosses move or how strong
# they are, or to the levels in levels/demos.json. Takes seconds. It rebuilds the Godot data too; commit both.
#   tools/testing/demo_bot.sh [SEED...]     one seed a demo (default 1): another seed, another performance
set -e
. "$(dirname "$0")/lib.sh"
work_dir demos
build_levels
build_check demo_bot demo_bot.c
i=0 pids=
while read -r level seconds; do
    { echo "demo $level"; "$OUT/demo_bot" $i "$seconds" "${1:-1}"; } > "$OUT/demo$i.txt" &
    pids="$pids $!"
    shift || true
    i=$((i + 1))
done < <(python3 -c "import json;[print(d['level'],d['seconds']) for d in json.load(open('$ROOT/levels/demos.json'))['demos']]")
for p in $pids; do wait "$p"; done          # (stops here if she fell in one: try another seed for it)
{
    echo "# Kaela's part in the demos: ticks and keys, demo by demo. Recorded by tools/testing/demo_bot.sh."
    for ((k = 0; k < i; k++)); do cat "$OUT/demo$k.txt"; done
} > "$ROOT/levels/demo_moves.txt"
python3 "$ROOT/tools/assets/build_assets.py" --godot >/dev/null
"$ROOT/tools/testing/check_demos.sh"
