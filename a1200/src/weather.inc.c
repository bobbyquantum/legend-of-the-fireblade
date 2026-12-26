/* Ambient particles: sprite 4, in front of the level (sprites 6 and 7
 * lose their DMA slots to the early bitplane fetch, and 5 would use Kaela's
 * colours). The particles are `strips` strips spread evenly over lines
 * 16-255, each a 64 px wide pattern of h lines: even strips pattern 0, odd
 * strips pattern 1. The sprite chain has to run top to bottom, so which
 * pattern a chain slot shows depends on which strip is on top; both orders
 * are built once and the frame picks one. Mirrored in weather.gd. */
typedef struct { short vy, vx, sway, rate, h, strips; } Weather;
extern const Weather weather_cfg[];
extern const u32 weather_cols24[];
extern const u8 *const weather_gfx[];
extern const short weather_hash[64];
extern const signed char weather_sway[32];
#define W_MAX_H     28
#define W_CHAIN     (240 * 8 + 8)           /* strips * (h + 2) <= 240 lines */
static u16 weather_spr[2][W_CHAIN] __attribute__((aligned(8)));
static u16 weather_pat[2 * W_MAX_H * 8];
static short weather_sw[32];                /* the sway table scaled for this region */

static void set_weather(int theme)
{
    const Weather *w = &weather_cfg[theme];
    int n = w->h * 8, c, j, i;
    if (!w->h) return;
    lz_decode(weather_gfx[theme], (u8 *)weather_pat, 2 * n * 2);
    for (c = 0; c < 2; c++) {
        u16 *d = weather_spr[c];
        for (j = 0; j < w->strips; j++) {
            const u16 *src = weather_pat + ((j + c) & 1) * n;
            for (i = 0; i < 8; i++) *d++ = 0;
            for (i = 0; i < n; i++) *d++ = src[i];
        }
        for (i = 0; i < 8; i++) *d++ = 0;
    }
    for (i = 0; i < 32; i++) weather_sw[i] = weather_sway[i] * w->sway / 16;
    /* sprite 4 is pair 2: colours 57-59 */
    for (i = 0; i < 3; i++) set_rgb(cl_wcol + i * 2, cl_wcol_lo + i * 2, weather_cols24[theme * 3 + i]);
}

/* control words for `count` strips from line y, gap lines apart. The CPU
 * reads everything from Chip RAM, so this loop is kept to registers. */
static void __attribute__((noinline)) weather_run(u16 *spr, int count, int y, int gap, int h, int hi, int si, int cx)
{
    int stride = 8 + h * 8;
    const short *hash = weather_hash, *sw = weather_sw;
    while (count-- > 0) {
        int x = hash[hi & 63] + cx + sw[si & 31], vs = y + 16 + SPR_Y0, ve = vs + h;
        while (x >= 384 + SPR_X0 - 64) x -= 384;
        if (x < SPR_X0 - 64) x += 384;
        spr[0] = (vs << 8) | ((x >> 1) & 0xff);
        spr[4] = (ve << 8) | ((vs >> 6) & 4) | ((ve >> 7) & 2) | (x & 1);
        spr += stride;
        y += gap; hi += 5; si += 7;
    }
}

static void update_weather(int theme, int tick, int cam, int on)
{
    const Weather *w = &weather_cfg[theme];
    int n = w->strips, h = w->h, gap, yoff, base, lap0, cx, top, ph = tick >> 1;
    u16 *chain;
    if (!on || !h) { set_ptr(cl_spr + 4 * 4, null_sprite); return; }
    /* the same arithmetic as weather.gd: strip s sits at line 16 + (s * gap +
     * yoff) mod 240, on lap floor((s * gap + yoff) / 240);
     * x = (hash[(s * 5 + lap * 3) & 63] + drift + sway) mod 384 - 64 */
    gap = 240 / n;
    yoff = tick * w->vy / 16;
    base = ((yoff % 240) + 240) % 240;
    lap0 = (yoff - base) / 240;
    cx = tick * w->vx / 16 - cam * w->rate / 16;
    cx = ((cx % 384) + 384) % 384 + SPR_X0 - 64;
    /* the chain runs top to bottom: first the strips that wrapped (s >= top) */
    top = (240 - base + gap - 1) / gap;
    if (top >= n) top = 0;
    chain = weather_spr[top & 1];
    if (top) {
        weather_run(chain, n - top, base + top * gap - 240, gap, h, top * 5 + (lap0 + 1) * 3, ph + top * 7, cx);
        weather_run(chain + (n - top) * (8 + h * 8), top, base, gap, h, lap0 * 3, ph, cx);
    } else
        weather_run(chain, n, base, gap, h, lap0 * 3, ph, cx);
    set_ptr(cl_spr + 4 * 4, chain);
}
