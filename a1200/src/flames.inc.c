/* Animated flames in the backdrop.
 * Each is a 2-3 word wide rectangle of the backdrop with FLAME_FRAMES
 * pictures of it, the flame over what's behind it (make_backdrops.py,
 * tools/art/fire/flames.py), unpacked with the backdrop. Every FLAME_TICKS
 * ticks a rectangle's next picture is blitted into both copies of the
 * period. Mirrored in backdrop.gd. */
#define FLAME_FRAMES 6
#define FLAME_TICKS  3
extern const short flame_rects[];           /* per theme 8 x [x0, y0, words, h, phase] */
extern const u8 flame_count[];
extern const u32 flame_bytes[], flame_buf_bytes;
extern const u8 *flame_data[];
static u8 *flame_buf;
static u8 *flame_src[8];
static signed char flame_shown[16];          /* per rectangle, per copy of the period */
static int flame_theme = -1;

static void load_flames(int theme)
{
    int i;
    u8 *p = flame_buf;
    flame_theme = theme;
    if (theme < 0 || !flame_count[theme]) return;
    inflate(flame_data[theme], flame_buf, flame_bytes[theme]);
    for (i = 0; i < flame_count[theme]; i++) {
        const short *r = flame_rects + (theme * 8 + i) * 5;
        flame_src[i] = p;
        flame_shown[i * 2] = flame_shown[i * 2 + 1] = 0;    /* frame 0 is in the backdrop already */
        p += r[2] * 2 * 4 * r[3] * FLAME_FRAMES;
    }
}

/* rectangle i changes picture on the ticks where (tick + i) % FLAME_TICKS is
 * 0, so the blits are spread over the ticks; and only the copies of the
 * period on screen are drawn (one that comes into view is brought up to
 * date as it does) */
static void animate_flames(int tick, int cam)
{
    int i, k, n = flame_theme < 0 ? 0 : flame_count[flame_theme];
    const u16 *bands = backdrop_bands + flame_theme * 16;
    for (i = 0; i < n; i++) {
        const short *r = flame_rects + (flame_theme * 8 + i) * 5;
        int f = ((tick + i) / FLAME_TICKS + r[4]) % FLAME_FRAMES, wb = r[2] * 2, b, o;
        for (b = 0; b < 15 && bands[b + 1] && (bands[b + 1] >> 8) <= r[1]; b++) ;
        o = cam * (bands[b] & 0xff) >> 4;
        while (o >= BG_PERIOD) o -= BG_PERIOD;
        for (k = 0; k < 2; k++) {           /* the copies of the period: on screen at x0 + k * 384 - o */
            int x = r[0] + k * BG_PERIOD - o;
            if (f == flame_shown[i * 2 + k] || x >= 320 || x + wb * 8 <= 0) continue;
            flame_shown[i * 2 + k] = f;
            bq_new();
            BQ(BLTCON0, 0x09f0); BQ(BLTCON1, 0);
            BQ(BLTAFWM, 0xffff); BQ(BLTALWM, 0xffff);
            BQ(BLTAMOD, 0); BQ(BLTDMOD, BG_ROW - wb);
            BQL(BLTAPT, flame_src[i] + f * wb * 4 * r[3]);
            BQL(BLTDPT, backdrop + r[1] * BG_LINE + r[0] / 8 + k * (BG_PERIOD / 8));
            BQ(BLTSIZE, ((r[3] * 4) << 6) | r[2]);
            bq_go();
        }
    }
}
