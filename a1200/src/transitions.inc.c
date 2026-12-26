/* Transitions: the old picture fades to black, the new one is drawn
 * in the dark and fades in; the game waits meanwhile (mirrored in main.gd).
 * Every colour the copper sets (both playfields, every band's own, the
 * sprites', the particles', the sky's) is read back from the copper list
 * and scaled. Not to or from the map, which has its own copper list. */
#define FADE_FRAMES 6
#define FADE_MAX    (32 + 3 + 15 + 16 + 16 * 16 + SKY_STEPS)
static short fade_hi[FADE_MAX], fade_lo[FADE_MAX];
static u32 fade_rgb[FADE_MAX];
static int fade_count, fade_out, fade_in;

/* shown while the new screen is drawn (it sets its colours bright first) */
static u16 blank_copper[2 + 16 * 2 + 4] __attribute__((aligned(8)));

static void show_blank(void)
{
    int n = 0, i;
    u32 a = (u32)null_sprite;
    blank_copper[n++] = BPLCON0; blank_copper[n++] = 0x0201;
    for (i = 0; i < 8; i++) {
        blank_copper[n++] = SPR0PTH + i * 4; blank_copper[n++] = a >> 16;
        blank_copper[n++] = SPR0PTH + i * 4 + 2; blank_copper[n++] = a & 0xffff;
    }
    blank_copper[n++] = COLOR00; blank_copper[n++] = 0;
    blank_copper[n++] = 0xffff; blank_copper[n++] = 0xfffe;
    show_copper(blank_copper);   /* from the next frame */
}

static void fade_add(int hi, int lo)
{
    u16 h = copper[hi], l = copper[lo];
    fade_hi[fade_count] = hi; fade_lo[fade_count] = lo;
    fade_rgb[fade_count++] = (u32)((h >> 8) & 15) << 20 | (u32)((l >> 8) & 15) << 16 | ((h >> 4) & 15) << 12 |
                             ((l >> 4) & 15) << 8 | (h & 15) << 4 | (l & 15);
}

static void fade_snapshot(void)
{
    int i;
    fade_count = 0;
    for (i = 0; i < 32; i++) fade_add(cl_col + i * 2, cl_col_lo + i * 2);
    for (i = 0; i < 3; i++) fade_add(cl_wcol + i * 2, cl_wcol_lo + i * 2);
    for (i = 0; i < 16; i++) fade_add(cl_boss_col + i * 2, cl_boss_col_lo + i * 2);
    for (i = 0; i < 15; i++) fade_add(cl_pf1 + i * 2, cl_pf1_lo + i * 2);
    for (i = 0; i < 256; i++) if (cl_bp[i >> 4][i & 15]) fade_add(cl_bp[i >> 4][i & 15], cl_bp_lo[i >> 4][i & 15]);
    for (i = 0; i < SKY_STEPS; i++) fade_add(cl_sky[i], cl_sky[i] + 4);
}

/* Between rooms (play to play) an iris instead: the display window closes on
 * Kaela and opens on her in the new room, the border (colour 0: the sky's
 * copper steps) glowing like embers half way. Mirrored in main.gd. */
#define IRIS_FRAMES 10
static int trans_iris, iris_cx = 160, iris_cy = 128;
static u32 ember24[SKY_STEPS];

static u32 ember_at(int y)                  /* the glow's colour on screen line y (main.gd ember_at) */
{
    static const u8 stop_y[4] = { 0, 110, 200, 255 };
    static const u32 stop_c[4] = { 0x000000, 0x380400, 0xa02800, 0xf87818 };
    int i = 0;
    while (i < 2 && y > stop_y[i + 1]) i++;
    return mix24(stop_c[i], stop_c[i + 1], (y - stop_y[i]) * 256 / (stop_y[i + 1] - stop_y[i]));
}

static void iris_track(void)                /* where Kaela is on screen, while play is on show */
{
    if (game.mode != MODE_PLAY) return;
    iris_cx = (game.p.b.x >> 4) - draw_cam + PLAYER_W / 2;
    iris_cy = (game.p.b.y >> 4) + game.p.b.h / 2;
    if (iris_cx < 0) iris_cx = 0; else if (iris_cx > 320) iris_cx = 320;
    if (iris_cy < 16) iris_cy = 16; else if (iris_cy > 256) iris_cy = 256;
}

static void iris_set(int k)                 /* k 0 (shut) .. 256 (open) */
{
    int e = k * k >> 8, g = k * (256 - k) >> 6, i;
    int x0 = iris_cx - iris_cx * e / 256, x1 = iris_cx + (320 - iris_cx) * e / 256;
    int y0 = iris_cy - iris_cy * e / 256, y1 = iris_cy + (256 - iris_cy) * e / 256;
    int h0 = 0x81 + x0, h1 = 0x81 + x1, v0 = 0x2c + y0, v1 = 0x2c + y1;
    u16 w[2];
    if (!ember24[1]) for (i = 1; i < SKY_STEPS; i++) ember24[i] = ember_at(16 + (i - 1) * 2);
    copper[cl_diw] = (v0 & 255) << 8 | (h0 & 255);
    copper[cl_diw + 2] = (v1 & 255) << 8 | (h1 & 255);
    copper[cl_diw + 4] = ((v0 >> 8) & 7) | ((h0 >> 8) & 1) << 5 | ((v1 >> 8) & 7) << 8 | ((h1 >> 8) & 1) << 13;
    for (i = 1; i < SKY_STEPS; i++) {
        rgb_words(w, mix24(0, ember24[i], g));
        copper[cl_sky[i]] = w[0];
        copper[cl_sky[i] + 4] = w[1];
    }
}

static void fade_set(int k);

static int trans_frames(void) { return trans_iris ? IRIS_FRAMES : FADE_FRAMES; }

static void trans_set(int k)
{
    if (!trans_iris) { fade_set(k); return; }
    if (k < 256) iris_set(k);
    else {                                  /* open: the window and the sky as they were */
        copper[cl_diw] = 0x2c81; copper[cl_diw + 2] = 0x2cc1; copper[cl_diw + 4] = 0x2100;
        fade_set(256);
    }
}

static void fade_set(int k)                 /* k 0 (black) .. 256 */
{
    int i;
    u16 w[2];
    for (i = 0; i < fade_count; i++) {
        rgb_words(w, mix24(0, fade_rgb[i], k));
        copper[fade_hi[i]] = w[0];
        copper[fade_lo[i]] = w[1];
    }
}
