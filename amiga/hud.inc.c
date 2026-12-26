/* The HUD's 16 lines and the boss's row, drawn by the CPU into `hud`: 4 interleaved planes, HUD_ROW bytes a plane's row, HUD_LINE a line,
 * screen column 0 at pixel HUD_X. Included by the A1200's main.c and the A500's (a500/src/main.c). */
/* ---- HUD ---- */
#ifndef HUD_HOLD                            /* around a redraw of all 16 lines: the A500 is slow enough at it to be seen, */
#define HUD_HOLD()                          /* so it draws them elsewhere and copies them */
#define HUD_DONE()
#endif

static void hud_rect(int x, int y, int w, int h, int col)
{
    int j, p, x1, b0, b1;
    u8 m0, m1;
    if (w <= 0) return;
    x += HUD_X;
    x1 = x + w - 1;                         /* inclusive */
    b0 = x >> 3; b1 = x1 >> 3;
    m0 = 0xff >> (x & 7); m1 = 0xff << (7 - (x1 & 7));
    if (b0 == b1) m0 &= m1;
    for (p = 0; p < 4; p++) {
        int on = col & (1 << p);
        for (j = y; j < y + h; j++) {
            u8 *d = hud + j * HUD_LINE + p * HUD_ROW + b0;
            if (on) *d |= m0; else *d &= ~m0;
            if (b1 > b0) {
                u8 *e = d + (b1 - b0);
                for (d++; d < e; d++) *d = on ? 0xff : 0;
                if (on) *e |= m1; else *e &= ~m1;
            }
        }
    }
}

/* hud_layout: where the parts are, in pixels (tools/art/hud.py) */
enum {
    HL_HEARTS_X, HL_HEARTS_PITCH, HL_BAR_Y,
    HL_MAGIC_X0, HL_MAGIC_X1, HL_MAGIC_BAR_X, HL_MAGIC_BAR_W,   /* the magic's part, from and to; its bar */
    HL_BOSS_X0, HL_BOSS_X1,                 /* the art's boss part */
    HL_ROW_BAR_X, HL_ROW_BAR_W, HL_ROW_ICON,    /* the boss's own row: his bar, the skull */
    HL_LIVES_X1, HL_LIVES_PITCH, HL_TIGHT_X1, HL_TIGHT_PITCH,   /* the lives' right end, and with many of them */
    HL_GOLD_X };

/* the HUD (tools/art/hud.py): the art's frames and icons for the parts in use, a heart cell for each heart, and the
 * bars filled row by row in their colours. The art and hearts are redrawn only when hearts or the parts shown change;
 * a bar's rows (a few byte fills) when its value changes, as magic does while it refills. */
static int hud_bars_key = -1, hud_gold = -1;

static void hud_bar(int x, int y, int w, int v, const u8 *fill)
{
    int r;
    for (r = 0; r < 6; r++) {
        hud_rect(x, y + r, v, 1, fill[r]);
        hud_rect(x + v, y + r, w - v, 1, hud_bar_rows[12 + r]);
    }
}

/* a bar at v px: only the pixels between where it was drawn and v (refilling magic and the boss's bar filling
 * in change every frame, and the whole bar's rows cost the CPU ~15 raster lines) */
static int bar_px[2] = { -1, -1 };
static void hud_bar_to(int k, int x, int y, int w, int v, const u8 *fill)
{
    int r, o = bar_px[k];
    if (o < 0) hud_bar(x, y, w, v, fill);
    else if (v > o) for (r = 0; r < 6; r++) hud_rect(x + o, y + r, v - o, 1, fill[r]);
    else if (v < o) for (r = 0; r < 6; r++) hud_rect(x + v, y + r, o - v, 1, hud_bar_rows[12 + r]);
    bar_px[k] = v;
}

/* text in colour 15, its 13 lines from row y (x a multiple of 8) */
static void hud_text(const char *t, int x, int y)
{
    int i, r, p;
    for (i = 0; t[i]; i++)
        for (r = 0; r < 13; r++) {
            u8 bits = font_data[(t[i] - 32) * 13 + r];
            for (p = 0; p < 4; p++) hud[(y + r) * HUD_LINE + p * HUD_ROW + (x + HUD_X) / 8 + i] = bits;
        }
}

/* a line of text across a clear HUD: the pause, a villager's words */
static void hud_banner(const char *msg, int x)
{
    int i;
    HUD_HOLD();
    for (i = 0; i < HUD_LINE * HUD_H; i++) hud[i] = 0;
    hud_text(msg, x, 2);
    HUD_DONE();
    hud_key = -1;                           /* redraw the bars after it */
}

/* a 16 px cell of hud_hearts (0 a heart, 1 an empty one, 2 her head) at any x: ORed in over 3 bytes */
static void hud_cell(int k, int x, int mask)
{
    const u16 *c = hud_hearts + k * 64;
    int y, p, sh = 8 - (x & 7);
    u8 *d = hud + ((x + HUD_X) >> 3);
    for (y = 2; y < 14; y++)
        for (p = 0; p < 4; p++) {
            u32 v = (u32)(c[y * 4 + p] & mask) << sh;
            u8 *e = d + y * HUD_LINE + p * HUD_ROW;
            if (v) { e[0] |= v >> 16; e[1] |= v >> 8; e[2] |= v; }
        }
}

/* the right of the HUD: her gold in colour 15 ("G 120"), and her head for each extra life (one and "--": they never end) */
static void hud_lives(void)
{
    char t[8];
    int i = 0, d, n = game.gold, right;
    t[i++] = 'G'; t[i++] = ' ';
    for (d = 1000; d > 1 && n < d; d /= 10) {}
    for (; d; d /= 10) t[i++] = '0' + n / d % 10;
    t[i] = 0;
    hud_text(t, hud_layout[HL_GOLD_X], 1);
    n = game.lives;
    if (game.inf_lives) { hud_text("--", 296, 1); hud_cell(2, 284, 0xffff); return; }
    right = n > 6 ? HL_TIGHT_X1 : HL_LIVES_X1;  /* (their pitch comes after it) */
    for (i = 1; i <= n; i++) hud_cell(2, hud_layout[right] - i * hud_layout[right + 1], 0xffff);
}

/* ---- the boss's row ----
 * In a boss fight the last lines of the screen, solid ground in every arena, show his name and his bar (rows HUD_H on
 * of `hud`, from screen line BOSS_LINE + 2), so that the HUD at the top keeps her gold and lives. The copper takes
 * them from here while boss_row is set. The frame is the art's, its middle repeated. (Mirrored in main.gd.) */
extern const char *const boss_titles[];
static int boss_row, boss_key;              /* the row is on show; 0 nothing is drawn in it, 1 no name, 2 his name */
static int boss_bar_px = 1 << 14;           /* px of the bar shown: it fills up after his name (main.gd boss_bar) */

static void update_boss_row(void)
{
    const Enemy *b = &game.e[game.boss];
    int y, p, i, px = 0, name = 1, key;
    if (game.credits || game.boss < 0 || b->state != ES_ALIVE) { boss_row = boss_key = 0; return; }
    if (b->ai == BA_ROAR && !b->phase2) {   /* he comes on roaring: his name, flashing at first, and an empty bar */
        name = b->ai_t > T_BOSS_ROAR - T_BOSS_INTRO + 24 || (b->ai_t & 4);
        boss_bar_px = 0;
    } else {
        px = b->hp * hud_layout[HL_ROW_BAR_W] / b->max_hp;
        if (boss_bar_px < px) { px = boss_bar_px; boss_bar_px += 5; }
    }
    if (!boss_key) {                        /* as the fight starts: the frame */
        int c = hud_layout[HL_ROW_ICON] >> 3;        /* the skull's column; two for it, one for the frame's end */
        bar_px[1] = -1;
        for (y = 0; y < BOSS_ROWS; y++)
            for (p = 0; p < 4; p++) {       /* the art's rows 2-14, the gold rule (row 14) at the top */
                const u8 *s = hud_art + ((y ? y + 1 : 14) * 4 + p) * 40;
                u8 *d = hud + (HUD_H + y) * HUD_LINE + p * HUD_ROW + HUD_X / 8;
                for (i = 0; i < 40; i++) d[i] = y ? 0 : s[i];
                if (!y || y == BOSS_ROWS - 1) continue;
                for (i = 0; i < 3; i++) d[c + i] = s[25 + i];
                for (i = c + 3; i < 39; i++) d[i] = s[28];
                d[39] = s[39];
            }
    }
    key = 1 + name;
    if (key != boss_key) {
        boss_key = key;
        if (name) hud_text(boss_titles[b->boss], 8, HUD_H + 1);
        else hud_rect(8, HUD_H + 1, hud_layout[HL_ROW_ICON] - 8, 13, 0);
    }
    if (px != bar_px[1]) hud_bar_to(1, hud_layout[HL_ROW_BAR_X], HUD_H + hud_layout[HL_BAR_Y] - 1, hud_layout[HL_ROW_BAR_W], px, hud_bar_rows + 6);
    boss_row = 1;
}

extern const int village_talk_areas;
extern const char *const village_talk[];
static int talk_shown = -1;
static int ask_shown;                       /* the potion's question is across it: ASK_* */
static int note_shown = -2;                 /* the credits' note across the HUD: -1 none (clear), -2 not in them */
static int demo_shown;                      /* a demo's words are across it */

static void update_hud(void)
{
    int i, y, p, key, bkey, hx = hud_layout[HL_HEARTS_X], pitch = hud_layout[HL_HEARTS_PITCH];
    update_boss_row();
    if (game.credits) {
        int k = game_credits_note(&game);
        if (k != note_shown) {
            const char *t = k < 0 ? "" : credits_notes[k];
            for (i = 0; t[i]; i++) ;
            hud_banner(t, ((320 - i * 8) >> 1) & ~7);
            note_shown = k;
        }
        return;
    }
    if (note_shown > -2) { note_shown = -2; hud_key = -1; }
    if (game_demo_note(&game)) {            /* the game is playing itself: now and then it says so */
        if (!demo_shown) hud_banner("DEMO - PRESS FIRE", 88);
        demo_shown = 1;
        return;
    }
    if (demo_shown) { demo_shown = 0; hud_key = -1; }
    if (game.ask && game.mode == MODE_PLAY && game.p.state == PS_DEAD) {     /* dead, a revive potion in her bag: use it? */
        if (ask_shown != game.ask) hud_banner(game.ask == ASK_USE ? ASK_LINE_USE : ASK_LINE_KEEP, 24);
        ask_shown = game.ask;
        return;
    }
    if (ask_shown) { ask_shown = 0; hud_key = -1; }
    if (game.talk_t > 0) {                  /* a villager's words across the HUD */
        int a = game_levels[game.level].area;
        if (talk_shown != game.talk && a < village_talk_areas) {
            const char *t = village_talk[a * 2 + game.talk - 1];
            for (i = 0; t[i]; i++) ;
            hud_banner(t, ((320 - i * 8) >> 1) & ~7);
            talk_shown = game.talk;
        }
        return;
    }
    if (talk_shown >= 0) { talk_shown = -1; hud_key = -1; }
    key = game.p.hp | game.max_hp << 4 | game.has_fire << 13 | game.has_ice << 23 | game.lives << 15 | game.inf_lives << 22 | game.half << 24;
    bkey = game.magic;
    if (key != hud_key || game.gold != hud_gold) {
        hud_key = key; hud_gold = game.gold;
        hud_bars_key = -1;
        HUD_HOLD();
        for (y = 0; y < 16; y++)
            for (p = 0; p < 4; p++) {
                const u32 *s = (const u32 *)(hud_art + (y * 4 + p) * 40);
                u32 *d = (u32 *)(hud + y * HUD_LINE + p * HUD_ROW + HUD_X / 8);
                for (i = 0; i < 10; i++) d[i] = s[i];
                if (y < 14) {               /* parts not in use, and the boss's, which has a row of its own:
                                             * blank (the rule on row 14 stays) */
                    u8 *b = (u8 *)d;
                    if (!game.has_fire) for (i = hud_layout[HL_MAGIC_X0] >> 3; i < hud_layout[HL_MAGIC_X1] >> 3; i++) b[i] = 0;
                    else if (game.has_ice) { b[14] = hud_ice_icon[(y * 4 + p) * 2]; b[15] = hud_ice_icon[(y * 4 + p) * 2 + 1]; }
                    for (i = hud_layout[HL_BOSS_X0] >> 3; i < hud_layout[HL_BOSS_X1] >> 3; i++) b[i] = 0;
                }
            }
        for (i = 0; i < game.max_hp; i++)   /* (the left of a half) */
            hud_cell(i >= game.p.hp, hx + i * pitch, game.half && i == game.max_hp - 1 ? 0xf800 : 0xffff);
        hud_lives();
    }
    if (bkey == hud_bars_key) return;
    if (hud_bars_key < 0) bar_px[0] = -1;   /* the art was redrawn: the bar in full */
    hud_bars_key = bkey;
    if (game.has_fire) hud_bar_to(0, hud_layout[HL_MAGIC_BAR_X], hud_layout[HL_BAR_Y], hud_layout[HL_MAGIC_BAR_W], game.magic * hud_layout[HL_MAGIC_BAR_W] / T_MAGIC_MAX, hud_bar_rows);
    HUD_DONE();
}
