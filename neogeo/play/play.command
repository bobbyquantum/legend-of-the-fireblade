#!/bin/sh
# Plays Legend of the Fireblade in MAME (Mac and Linux).
cd "$(dirname "$0")" || exit 1
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/usr/games:/Applications/mame:$HOME/mame"
MAME=$(command -v mame) || { echo "MAME isn't installed. On a Mac: brew install mame"; exit 1; }
mkdir -p saves
exec "$MAME" neogeo fireblade -rompath roms -hashpath hash -ctrlrpath ctrlr -ctrlr fireblade \
    -nvram_directory saves -cfg_directory saves "$@"
