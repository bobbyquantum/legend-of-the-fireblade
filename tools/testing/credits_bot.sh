#!/bin/bash
# Records Kaela's part in the credits again: levels/credits_moves.txt, from credits_bot.c. Needed when check_credits.sh says it
# is out of step: after a change to the credits' rooms (tools/levels/credits.py), to how she or the enemies move, or to the
# enemies' strength. Takes seconds. It rebuilds the Godot data too; commit both.
#   tools/testing/credits_bot.sh [SEED...]     one seed a room (default 1): another seed, another performance
set -e
. "$(dirname "$0")/lib.sh"
work_dir credits
build_levels
build_check credits_bot credits_bot.c
rooms=$(python3 -c "import json;print(len(json.load(open('$ROOT/levels/campaign.json'))['credits']))")
for ((i = 0; i < rooms; i++)); do
    "$OUT/credits_bot" $i "${1:-1}" > "$OUT/room$i.txt" &
    shift || true
done
wait
{
    echo "# Kaela's part in the credits: ticks and keys, room by room. Recorded by tools/testing/credits_bot.sh."
    for ((i = 0; i < rooms; i++)); do cat "$OUT/room$i.txt"; done
} > "$ROOT/levels/credits_moves.txt"
python3 "$ROOT/tools/assets/build_assets.py" --godot >/dev/null
"$ROOT/tools/testing/check_credits.sh"
