#!/bin/sh
# Makes the public repository's first commit: the files of REF (default origin/main) as they are, in a new git
# repository with one commit and none of this one's history. It pushes nothing.
#   tools/release/public_snapshot.sh OUT_DIR [REF]
# The commit is made in Bobby Quantum's name with GitHub's no-reply address, so no email goes public.
set -e
OUT=$1; REF=${2:-origin/main}
[ -n "$OUT" ] || { sed -n 2,6p "$0"; exit 2; }
[ ! -e "$OUT" ] || { echo "$OUT exists already"; exit 1; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$OUT"
git -C "$ROOT" archive "$REF" | tar xf - -C "$OUT"
cd "$OUT"
git init -q -b main
git config user.name "Bobby Quantum"
git config user.email "166758526+bobbyquantum@users.noreply.github.com"
git add -A
python3 tools/release/check_release.py
git commit -q -m "Legend of the Fireblade"
echo "$OUT: $(git ls-files | wc -l) files in one commit by $(git log -1 --format='%an <%ae>'), $(du -sh .git | cut -f1)"
