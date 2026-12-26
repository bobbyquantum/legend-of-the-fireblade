/* The copper list, built at start-up.
 * Dual playfield, 4 + 4 bitplanes, 2x fetch: playfield 1 (odd planes) is the
 * level, playfield 2 (even planes) the backdrop, colours 32-47. At the first
 * line of each of the region's backdrop bands the copper re-points playfield
 * 2 and sets its scroll, so each band scrolls at its own rate. The part from
 * the sky on (the body) is rebuilt when a region's bands differ. */
static u16 copper[3300] __attribute__((aligned(8)));
#define SKY_STEPS 121                       /* line 0, then every 2 lines from 16 */
static int cl_diw, cl_top_con1, cl_top_mod, cl_top_pt, cl_spr, cl_col, cl_col_lo, cl_bgcol, cl_bgcol_lo, cl_sky[SKY_STEPS];
static int cl_split_con1, cl_split_mod, cl_split_pt, cl_wcol, cl_wcol_lo, cl_pf1, cl_pf1_lo;
static int cl_row_pt[16], cl_row_con1[16];  /* backdrop bands 1-15 */
static int cl_boss, cl_boss_pt, cl_boss_col, cl_boss_col_lo;  /* the jump to the boss's row, and what it sets */
static int cl_body, cl_bands = -1;          /* where the body starts; the theme whose bands it has */
/* where band b loads backdrop colour i (copper value words: high nibbles,
 * low nibbles), 0 where it keeps the colour of the band above */
static short cl_bp[16][16], cl_bp_lo[16][16];

static int cl_move(int *n, u16 reg, u16 val)
{
    copper[*n] = reg; copper[*n + 1] = val;
    *n += 2;
    return *n - 1;                          /* index of the value word */
}

static void build_copper_body(int theme);
static void set_ptr(int idx, const void *p);
static int boss_row;

static void build_copper(void)
{
    int n = 0, i;
    cl_move(&n, FMODE, 0x000d);             /* 64 px wide sprites, 2x bitplane fetch */
    cl_move(&n, BPLCON0, 0x0610);           /* 8 planes, dual playfield */
    cl_top_con1 = cl_move(&n, BPLCON1, 0);
    cl_move(&n, BPLCON2, 0x0024);           /* playfield 1 in front, sprites over both */
    cl_move(&n, BPLCON3, 0x3400);           /* PF2OF 32; bank 1 for the backdrop colours */
    cl_bgcol = n + 1;                       /* 32-47 backdrop */
    for (i = 0; i < 16; i++) cl_move(&n, COLOR00 + i * 2, 0);
    cl_wcol = n + 1;                        /* 57-59: the particle sprite 4 */
    for (i = 0; i < 3; i++) cl_move(&n, COLOR00 + (25 + i) * 2, 0);
    cl_move(&n, BPLCON3, 0x1400);           /* back to bank 0 */
    cl_move(&n, BPLCON4, 0x0031);           /* odd (and so attached) sprites: colours 16-31; even ones 48-63 */
    cl_diw = n + 1;                         /* the display window: the room transition's iris */
    cl_move(&n, DIWSTRT, 0x2c81);
    cl_move(&n, DIWSTOP, 0x2cc1);
    cl_move(&n, DIWHIGH, 0x2100);           /* AGA's top bits (after STRT/STOP, which reset it) */
    cl_move(&n, DDFSTRT, DDF_START);
    cl_move(&n, DDFSTOP, DDF_STOP);
    cl_top_mod = cl_move(&n, BPL1MOD, 0);
    cl_move(&n, BPL2MOD, BG_LINE - FETCH_BYTES);
    cl_top_pt = n + 1;
    for (i = 0; i < 16; i++) cl_move(&n, BPL1PTH + i * 2, 0);
    cl_spr = n + 1;
    for (i = 0; i < 16; i++) cl_move(&n, SPR0PTH + i * 2, 0);
    cl_col = n + 1;
    for (i = 0; i < 32; i++) cl_move(&n, COLOR00 + i * 2, 0);
    cl_move(&n, BPLCON3, 0x1600);           /* LOCT: the low nibbles of the same colours */
    cl_col_lo = n + 1;
    for (i = 0; i < 32; i++) cl_move(&n, COLOR00 + i * 2, 0);
    cl_move(&n, BPLCON3, 0x3600);           /* bank 1, low nibbles of the backdrop's */
    cl_bgcol_lo = n + 1;
    for (i = 0; i < 16; i++) cl_move(&n, COLOR00 + i * 2, 0);
    cl_wcol_lo = n + 1;
    for (i = 0; i < 3; i++) cl_move(&n, COLOR00 + (25 + i) * 2, 0);
    cl_move(&n, BPLCON3, 0x1400);
    cl_body = n;
    build_copper_body(-1);
}

/* the sky: a 24-bit colour 0 every 2 lines (from line 16; line 0 for the
 * HUD), and at the first line of each backdrop band after the first,
 * playfield 2's pointers and scroll. A band may start on any line. */
static void cl_wait(int *n, int y, int h, int *past255)
{
    int line = 0x2c + y;
    if (line >= 0x100 && !*past255) { copper[(*n)++] = 0xffdf; copper[(*n)++] = 0xfffe; *past255 = 1; }
    copper[(*n)++] = ((line & 0xff) << 8) | h; copper[(*n)++] = 0xfffe;
}

/* A band with colours of its own loads the ones that differ from the band
 * above at the end of line (first line - 4): the copper needs up to three
 * lines for them, and make_backdrops.py keeps those colours out of the
 * band above's last 4 lines. Then, at the end of the line before the band,
 * playfield 2's pointers (planes 2, 4, 6, 8) and scroll. */
#define BAND_LOAD_LINES 4

/* line 15 (blank in the HUD): playfield 1's colours 1-15 go from the HUD's to the region's, and after its fetch the
 * HUD's bitmap gives way to the playfield */
COLD static void copper_hud_end(int *n, int *past255)
{
    int p;
    cl_wait(n, 15, 0x07, past255);
    cl_pf1 = *n + 1;
    for (p = 1; p < 16; p++) cl_move(n, COLOR00 + p * 2, 0);
    cl_move(n, BPLCON3, 0x1600);
    cl_pf1_lo = *n + 1;
    for (p = 1; p < 16; p++) cl_move(n, COLOR00 + p * 2, 0);
    cl_move(n, BPLCON3, 0x1400);
    cl_wait(n, 15, 0xdf, past255);
    cl_split_mod = cl_move(n, BPL1MOD, 0);
    cl_split_pt = *n + 1;
    for (p = 0; p < 4; p++) {               /* playfield 1: planes 1, 3, 5, 7 */
        cl_move(n, BPL1PTH + p * 8, 0);
        cl_move(n, BPL1PTL + p * 8, 0);
    }
    cl_split_con1 = cl_move(n, BPLCON1, 0);
}

/* a boss fight: over to his row for the rest of the picture */
COLD static void copper_boss_jump(int *n, int *past255)
{
    cl_boss_pt = *n + 1;                    /* (set here, as the system's own vertical blank may set it too) */
    cl_move(n, COP2LC, 0);
    cl_move(n, COP2LC + 2, 0);
    cl_wait(n, BOSS_LINE - 1, 0xdf, past255);
    cl_boss = cl_move(n, COPNOP, 0) - 1;
}

/* the colours of band b (from line by on) that differ from the band above's */
COLD static void copper_band_colours(int *n, int *past255, int b, int by, const u32 *now)
{
    const u32 *above = now - 16;
    int i;
    for (i = 1; i < 16 && now[i] == above[i]; i++) ;
    if (i == 16) return;
    cl_wait(n, by - BAND_LOAD_LINES, 0xdf, past255);
    cl_move(n, BPLCON3, 0x3400);
    for (i = 1; i < 16; i++)
        if (now[i] != above[i]) cl_bp[b][i] = cl_move(n, COLOR00 + i * 2, 0);
    cl_move(n, BPLCON3, 0x3600);
    for (i = 1; i < 16; i++)
        if (now[i] != above[i]) cl_bp_lo[b][i] = cl_move(n, COLOR00 + i * 2, 0);
    cl_move(n, BPLCON3, 0x1400);
}

/* band b's pointers and scroll */
COLD static void copper_band_start(int *n, int *past255, int b, int by)
{
    int p;
    cl_wait(n, by - 1, 0xdf, past255);
    cl_row_pt[b] = *n + 1;
    for (p = 0; p < 4; p++) {
        cl_move(n, BPL2PTH + p * 8, 0);
        cl_move(n, BPL2PTL + p * 8, 0);
    }
    cl_row_con1[b] = cl_move(n, BPLCON1, 0);
}

/* the boss's row (amiga/hud.inc.c): two black lines to change over in, then 4 planes of the HUD's colours */
COLD static void copper_boss_row(int *n, int *past255)
{
    int i, p;
    set_ptr(cl_boss_pt, copper + *n);
    cl_move(n, BPLCON0, 0x0200);
    cl_boss_col = *n + 1;
    for (i = 0; i < 16; i++) cl_move(n, COLOR00 + i * 2, 0);
    cl_move(n, BPLCON3, 0x1600);
    cl_boss_col_lo = *n + 1;
    for (i = 0; i < 16; i++) cl_move(n, COLOR00 + i * 2, 0);
    cl_move(n, BPLCON3, 0x1400);
    cl_move(n, BPL1MOD, HUD_LINE - FETCH_BYTES);
    cl_move(n, BPL2MOD, HUD_LINE - FETCH_BYTES);
    cl_move(n, BPLCON1, 0);
    for (p = 0; p < 4; p++) {
        u32 a = (u32)(hud + HUD_H * HUD_LINE + p * HUD_ROW);
        cl_move(n, BPL1PTH + p * 4, a >> 16);
        cl_move(n, BPL1PTL + p * 4, a & 0xffff);
    }
    cl_wait(n, BOSS_LINE + 1, 0xdf, past255);
    cl_move(n, BPLCON0, 0x4200);
}

COLD static void build_copper_body(int theme)
{
    int n = cl_body, k, b, i, past255 = 0;
    int ev = 2;                             /* the next of the bands' events: ev / 2 is the band, ev & 1 its colours (0) or
                                             * its start (1) */
    const u16 *bands = backdrop_bands + (theme < 0 ? 0 : theme) * 16;
    const u32 *pal = backdrop_bandpal24 + (theme < 0 ? 0 : theme) * 256;
    cl_bands = theme;
    for (b = 0; b < 16; b++) {
        cl_row_pt[b] = cl_row_con1[b] = 0;
        for (i = 0; i < 16; i++) cl_bp[b][i] = cl_bp_lo[b][i] = 0;
    }
    for (i = 0; i < 16; i++) { cl_bp[0][i] = cl_bgcol + i * 2; cl_bp_lo[0][i] = cl_bgcol_lo + i * 2; }
    for (k = 0; k < SKY_STEPS; k++) {
        int y = k ? 14 + k * 2 : 0;         /* k = 1 is line 16 */
        if (y == 16) copper_hud_end(&n, &past255);
        if (y == BOSS_LINE) copper_boss_jump(&n, &past255);
        for (; theme >= 0 && ev < 32 && bands[ev >> 1]; ev++) {     /* those due by this line */
            int by = bands[ev >> 1] >> 8;
            b = ev >> 1;
            if (by - (ev & 1 ? 1 : BAND_LOAD_LINES) > y - 1) break;
            if (ev & 1) copper_band_start(&n, &past255, b, by);
            else copper_band_colours(&n, &past255, b, by, pal + b * 16);
        }
        cl_wait(&n, y, 0x07, &past255);
        cl_sky[k] = cl_move(&n, COLOR00, 0);
        cl_move(&n, BPLCON3, 0x1600);
        cl_move(&n, COLOR00, 0);
        cl_move(&n, BPLCON3, 0x1400);
    }
    copper[n++] = 0xffff; copper[n++] = 0xfffe;
    copper_boss_row(&n, &past255);
    copper[n++] = 0xffff; copper[n++] = 0xfffe;
}

/* backdrop colour i of band b, written where the band that shows it loads it */
static void set_band_words(int b, int i, const u16 *w)
{
    while (b > 0 && !cl_bp[b][i]) b--;
    copper[cl_bp[b][i]] = w[0];
    copper[cl_bp_lo[b][i]] = w[1];
}

static void set_ptr(int idx, const void *p)
{
    u32 a = (u32)p;
    copper[idx] = a >> 16;
    copper[idx + 2] = a & 0xffff;
}

static void wait_line(int line)
{
    while (beam_line() != line) {}
}

/* the copper list on show from the next frame (the vertical blank server keeps it there while the system's
 * interrupts run: vb_tick) */
static volatile u32 vb_cop;
static void show_copper(const void *list)
{
    vb_cop = (u32)list;
    CUSTOM_L(COP1LC) = (u32)list;
}

static void hw_wait_blit(void)
{
    (void)CUSTOM_W(DMACONR);                /* first read can be early on old Agnus */
    while (CUSTOM_W(DMACONR) & 0x4000) {}
}
