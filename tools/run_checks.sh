#!/bin/bash
# Does on this machine what the GitHub workflows do, for when Actions can't run (a private repository out of minutes).
# Needs Ubuntu 24.04 or the like.  The builds land in build/local/.
#   tools/run_checks.sh setup      install the compilers, MAME, Godot and its export templates (once)
#   tools/run_checks.sh            every check and every build that the workflows have
#   tools/run_checks.sh amiga web  only some of: lint amiga parity neogeo web android
# Two longer ones are run by hand, after a change to the levels, to how she moves or to a boss: tools/testing/check_bot.sh
# (a bot plays every level, then the whole game) and tools/testing/boss_report.py (are the boss fights fair?).
# Keep it in step with .github/workflows/.
set -eo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
OUT=$ROOT/build/local
GODOT_VERSION=$(sed -n 's/^ *GODOT_VERSION: "\(.*\)"/\1/p' .github/workflows/web.yml)
TEMPLATES=~/.local/share/godot/export_templates/$GODOT_VERSION.stable
GODOT_HERE=$HOME/godot/Godot_v$GODOT_VERSION-stable_linux.x86_64      # where setup puts it
[ -n "$GODOT" ] || { [ -x "$GODOT_HERE" ] && GODOT=$GODOT_HERE; } || GODOT=$(command -v godot || true)
export GODOT

setup() {
    sudo apt-get update -qq
    # apksigner and adb: all that Godot wants from an Android SDK
    sudo apt-get install -y -qq --no-install-recommends gcc libc6-dev gcc-m68k-linux-gnu sdcc mame python3-pip curl unzip \
        make ffmpeg default-jre-headless apksigner adb
    pip install --break-system-packages pillow numpy zopfli ruff
    base=https://github.com/godotengine/godot/releases/download/$GODOT_VERSION-stable
    tmp=$(mktemp -d)
    if [ ! -x "$GODOT_HERE" ]; then
        curl -fsSL -o "$tmp/g.zip" "$base/Godot_v$GODOT_VERSION-stable_linux.x86_64.zip"
        mkdir -p ~/godot
        unzip -qo "$tmp/g.zip" -d ~/godot
    fi
    if [ ! -d "$TEMPLATES" ]; then
        curl -fsSL -o "$tmp/t.tpz" "$base/Godot_v$GODOT_VERSION-stable_export_templates.tpz"
        unzip -q "$tmp/t.tpz" -d "$tmp"
        mkdir -p "$(dirname "$TEMPLATES")"
        mv "$tmp/templates" "$TEMPLATES"
    fi
    rm -rf "$tmp"
}

import_godot() {
    if [ -z "$GODOT" ]; then
        echo "No Godot: run tools/run_checks.sh setup, put godot in the PATH, or set GODOT to it" >&2
        return 1
    fi
    python3 tools/assets/godot_keep_imports.py
    "$GODOT" --headless --path godot --import || true
}

lint() {
    ruff check .
    python3 tools/release/check_release.py
}

amiga() {
    rm -rf a1200/build a500/build
    make -C a1200 adf
    make -C a500 -j"$(nproc)"
    mkdir -p "$OUT/amiga" "$OUT/amiga500"
    cp a1200/build/fireblade.adf "$OUT/amiga/fireblade.adf"
    cp a500/build/fireblade500.adf "$OUT/amiga500/fireblade500-disk1.adf"
    cp a500/build/fireblade500-2.adf "$OUT/amiga500/fireblade500-disk2.adf"
    python3 tools/release/check_release.py "$OUT"/amiga*/*.adf
}

parity() {
    import_godot
    tools/testing/check_shared.py
    tools/testing/check_demos.sh
    tools/testing/check_credits.sh
    tools/testing/check_walls.sh
    tools/testing/check_feel.sh
    tools/testing/check_death.sh
    tools/testing/check_parity.sh
}

neogeo() {
    rm -rf neogeo/build
    make -C neogeo
    cp LICENSE LICENSE-ASSETS CREDITS.md neogeo/build/dist/
    neogeo/tools/check.py --ticks 900
    find neogeo/build/dist -type f -print0 | xargs -0 python3 tools/release/check_release.py
    cp -r neogeo/build/dist "$OUT/arcade"
}

web() {
    import_godot
    mkdir -p "$OUT/web"
    "$GODOT" --headless --path godot --export-release Web "$OUT/web/index.html"
    cp godot/shared/licences.txt LICENSE LICENSE-ASSETS CREDITS.md godot/web/404.html "$OUT/web/"
    gzip -9 "$OUT/web/index.wasm"
    big=$(find "$OUT/web" -type f -size +25M)
    if [ -n "$big" ]; then echo "Too big for Cloudflare Pages: $big"; return 1; fi
}

android() {
    # signed with the public debug key, like the android-latest build: not for a release (docs/releasing.md)
    import_godot
    java=$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")
    settings=${XDG_CONFIG_HOME:-$HOME/.config}/godot/editor_settings-$GODOT_VERSION.tres
    mkdir -p "$(dirname "$settings")"
    [ -f "$settings" ] || printf '[gd_resource type="EditorSettings" format=3]\n\n[resource]\n' > "$settings"
    # (Godot writes these empty when it has run before)
    sed -i -E '/^export\/android\/(android|java)_sdk_path *= *""/d' "$settings"
    grep -q android_sdk_path "$settings" ||
        printf 'export/android/android_sdk_path = "%s"\n' "${ANDROID_SDK_ROOT:-/usr/lib/android-sdk}" >> "$settings"
    grep -q java_sdk_path "$settings" || printf 'export/android/java_sdk_path = "%s"\n' "$java" >> "$settings"
    mkdir -p "$OUT/android"
    GODOT_ANDROID_KEYSTORE_DEBUG_PATH=$ROOT/godot/keys/debug.keystore \
    GODOT_ANDROID_KEYSTORE_DEBUG_USER=androiddebugkey GODOT_ANDROID_KEYSTORE_DEBUG_PASSWORD=android \
        "$GODOT" --headless --path godot --export-debug Android "$OUT/android/fireblade.apk"
    unzip -l "$OUT/android/fireblade.apk" | grep licences.txt
    apksigner verify "$OUT/android/fireblade.apk"
}

if [ "$1" = setup ]; then setup; exit; fi
[ $# -gt 0 ] || set -- lint amiga parity neogeo web android
for part; do
    case $part in lint|amiga|parity|neogeo|web|android) ;; *) sed -n '2,6p' "$0"; exit 2 ;; esac
done
for part; do
    echo "== $part"
    case $part in
        amiga) rm -rf "$OUT/amiga" "$OUT/amiga500" ;;
        neogeo) rm -rf "$OUT/arcade" ;;
        *) rm -rf "${OUT:?}/$part" ;;
    esac
    mkdir -p "$OUT"
    # (a subshell under "if" or "||" would lose set -e)
    "$part"
    echo "== $part OK"
done
echo "All OK: $* at $(git rev-parse --short HEAD)$(git diff --quiet HEAD || echo ', with uncommitted changes')"
