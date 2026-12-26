/* Living backdrops: colour effects from backdrops.json "fx".
 * kinds: 0 flicker (fire, lamps: a fixed pseudo-random wobble towards
 * `to`), 1 pulse (a triangle wave towards `to` over `param` ticks), 2 flash
 * (lightning: for `len` ticks every `param`, the colour jumps to `to` and the
 * sky brightens towards fx_sky). All integer, mirrored in main.gd. */
typedef struct { u8 kind, index, len, phase; u16 param; u32 to; } Fx;
extern const Fx fx_table[];
extern const short fx_first[];              /* per theme: first entry, then end at [theme + 1] */
extern const u8 fx_wobble[32];

static u32 mix24(u32 a, u32 b, int k)       /* k 0..256 */
{
    u32 out = 0;
    int sh;
    for (sh = 16; sh >= 0; sh -= 8) {
        int ca = (a >> sh) & 255, cb = (b >> sh) & 255;
        out |= (u32)((ca * (256 - k) + cb * k + 128) >> 8) << sh;
    }
    return out;
}

/* copper words for a 24-bit colour: high nibbles, low nibbles */
static void rgb_words(u16 *w, u32 rgb)
{
    w[0] = ((rgb >> 12) & 0xf00) | ((rgb >> 8) & 0xf0) | ((rgb >> 4) & 0xf);
    w[1] = ((rgb >> 8) & 0xf00) | ((rgb >> 4) & 0xf0) | (rgb & 0xf);
}

/* Everything the effects write is precomputed when the region starts: each
 * effect's colour in 33 steps (k / 8), the sky's gradients (normal, lightning,
 * impact, hurt) and the backdrop's palettes (normal, impact, hurt) as copper
 * words, so a frame only copies words, and only when they change. */
#define IMPACT_RGB 0xffffff                 /* backdrops.py IMPACT and HURT */
#define IMPACT_K   120
#define HURT_RGB   0xff2010
#define HURT_K     104
#define FX_MAX 8
static u16 fx_ramp[FX_MAX][33][2];
static signed char fx_last[FX_MAX];
static u16 sky_words[4][SKY_STEPS][2];
static u16 bd_words[3][16][16][2];        /* normal, impact, hurt: per band, per colour */
static int sky_shown, bd_shown;

static void prepare_fx(int theme)
{
    int i, q;
    for (i = fx_first[theme]; i < fx_first[theme + 1] && i - fx_first[theme] < FX_MAX; i++) {
        const Fx *f = &fx_table[i];
        u32 base = backdrop_bandpal24[theme * 256 + f->index];    /* index: band << 4 | colour */
        for (q = 0; q <= 32; q++) rgb_words(fx_ramp[i - fx_first[theme]][q], mix24(base, f->to, q * 8));
        fx_last[i - fx_first[theme]] = -1;
    }
    for (i = 0; i < SKY_STEPS; i++) {
        rgb_words(sky_words[0][i], theme_sky24[theme * SKY_STEPS + i]);
        u32 c = theme_sky24[theme * SKY_STEPS + i];
        rgb_words(sky_words[1][i], mix24(c, theme_flash_sky24[theme], 64));     /* backdrops.py sky_flash */
        rgb_words(sky_words[2][i], mix24(c, IMPACT_RGB, IMPACT_K));             /* ...and sky_impact */
        rgb_words(sky_words[3][i], mix24(c, HURT_RGB, HURT_K));
    }
    for (i = 0; i < 256; i++) {
        u32 c = backdrop_bandpal24[theme * 256 + i];
        rgb_words(bd_words[0][i >> 4][i & 15], c);
        rgb_words(bd_words[1][i >> 4][i & 15], mix24(c, IMPACT_RGB, IMPACT_K));
        rgb_words(bd_words[2][i >> 4][i & 15], mix24(c, HURT_RGB, HURT_K));
    }
    sky_shown = bd_shown = 0;
}

/* while the action freezes: 1 on a kill or a boss hit, 2 when Kaela is hurt
 * (impact_flash in backdrop.gd) */
static int impact_flash(void)
{
    if (game.hitstop <= 0) return 0;
    if (game.p.state == PS_DEAD || (game.p.state == PS_HURT && game.p.invuln == T_INVULN)) return 2;
    return game.hitstop >= 3;
}

static void update_fx(int theme, int tick)
{
    int i, j, flash = 0, sky, imp = impact_flash();
    if (imp != bd_shown) {
        /* the whole backdrop palette jumps; the effects rewrite theirs after */
        for (i = 0; i < 256; i++)
            if (cl_bp[i >> 4][i & 15]) {
                copper[cl_bp[i >> 4][i & 15]] = bd_words[imp][i >> 4][i & 15][0];
                copper[cl_bp_lo[i >> 4][i & 15]] = bd_words[imp][i >> 4][i & 15][1];
            }
        for (j = 0; j < FX_MAX; j++) fx_last[j] = -1;
        bd_shown = imp;
    }
    if (!imp)
        for (i = fx_first[theme], j = 0; i < fx_first[theme + 1] && j < FX_MAX; i++, j++) {
            const Fx *f = &fx_table[i];
            int k;
            if (f->kind == 0) k = fx_wobble[((tick >> 1) + f->phase) & 31];
            else if (f->kind == 1) {
                int t = (tick + f->phase * 4) % f->param, half = f->param >> 1;
                k = (t < half ? t : f->param - t) * 256 / half;
            } else {
                int t = tick % f->param;
                k = t < f->len ? 256 - t * 256 / (f->len + 1) : 0;
                if (k) flash = k;
            }
            k = (k + 4) >> 3;               /* 33 steps: as palette_at in backdrop.gd */
            if (k != fx_last[j]) {
                set_band_words(f->index >> 4, f->index & 15, fx_ramp[j][k]);
                fx_last[j] = k;
            }
        }
    /* the sky: impact or hurt flash, else lightning for the first half of a
     * flash, else normal; rewritten only when that changes */
    sky = imp ? imp + 1 : flash > 128;
    if (sky != sky_shown) {
        const u16 *src = sky_words[sky][1];
        for (i = 1; i < SKY_STEPS; i++, src += 2) {
            copper[cl_sky[i]] = src[0];
            copper[cl_sky[i] + 4] = src[1];
        }
        sky_shown = sky;
    }
}
