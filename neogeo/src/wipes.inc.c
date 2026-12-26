/* Wipes: black grows from the edges in to a point, and back */

static u16 wipe_line[32];
static void wipe(int cx, int cy, int closing)       /* the point, in cells */
{
    int k, x, y;
    for (k = 0; k <= 15; k++) {
        int r = (closing ? 15 - k : k) * 11 - 16;
        u16 b = blanks;
        while (blanks == b) {}
        VRAMMOD = 1;
        for (x = 0; x < 40; x++) {
            int dx = x < cx ? cx - x : x - cx;
            const u16 *f = fix_mem[x] + 2;
            for (y = 0; y < 28; y++) {
                int dy = y < cy ? cy - y : y - cy;
                int d = ((dx > dy ? dx + (dy >> 1) : dy + (dx >> 1)) << 2) - r;
                wipe_line[y] = d <= 0 ? f[y] : NPAL_WIPE << 12 | (NFIX_WIPE + (d > 15 ? 15 : d));
            }
            VRAMADDR = FIXMAP + 2 + (x << 5);
            vram_words(wipe_line, 32);
        }
    }
}
static int wiped = 1;                       /* the screen is black */
static void close_screen(void)
{
    int x = 20, y = 14;
    if (wiped) return;
    if (game.mode == MODE_PLAY || game.mode == MODE_OVER) {
        x = ((game.p.b.x >> 4) + 9 - game.cam_x) >> 3; y = ((game.p.b.y >> 4) + 27 - view_y) >> 3;
        x = x < 0 ? 0 : x > 39 ? 39 : x; y = y < 0 ? 0 : y > 27 ? 27 : y;
    }
    wipe(x, y, 1);
    wiped = 1;
    want_flash = want_dark = 0;
    hide_all();
    fixq_n = 0;
    show();                                 /* (the sprites go; the black stays) */
    fix_wipe_clean();
}
static void open_screen(int x, int y)       /* what has been drawn meanwhile */
{
    show();
    wipe(x, y, 0);
    fix_now();
    wiped = 0;
}
