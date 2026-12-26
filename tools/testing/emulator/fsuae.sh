# What the scripts that boot a disk in FS-UAE share (shot.sh, record.sh, a500/tools/check.sh): source it.
#   uae_config MODEL DISK.adf DIR     the configuration they all begin with: the picture at 2:1, DIR for the emulator's own files
#   uae_picture DISPLAY OUT.png       the Amiga's picture as it is now, 320x256
uae_config() {
    cat <<CFG
[fs-uae]
amiga_model = $1
floppy_drive_0 = $2
zoom = 640x512
keep_aspect = 0
texture_filter = nearest
window_width = 640
window_height = 512
fullscreen = 0
base_dir = $3
CFG
}

uae_picture() {
    # the window is not always where it was asked to be (no window manager): crop at
    # its real position, centred the way fs-uae lays out the 640x512 picture
    WX=80; WY=44
    WID=$(DISPLAY=:$1 xdotool search --name "FS-UAE" 2>/dev/null | head -1)
    if [ -n "$WID" ]; then
        eval "$(DISPLAY=:$1 xdotool getwindowgeometry --shell "$WID")"
        WX=$((X + (WIDTH - 640) / 2)); WY=$((Y + (HEIGHT - 512) / 2))
    fi
    DISPLAY=:$1 import -window root -crop 640x512+$WX+$WY +repage -filter point -resize 50% "$2" || true
}
