/* The level and the backdrop */

#define GATE_GFX   129                      /* the painted gates (tools/assets/tiles.py GATE_KIT) */
#define GATE_GFX_N 40
static u8 cells[ROOM_MAX];
static short room_w, level_key[RING], layer_key[MAXLAY][RING];
static int shown_gates[4];
static int theme = -1;                      /* whose palettes are in */

static u16 level_y[RING];                   /* its place and height, for a game's line 0 at the screen's: only from its first
                                               cell with something in it to its last, as the machine draws 96 sprites on a line */
static void level_column(int s, int col)    /* a column of the level, into ring place s */
{
    const u8 *c = cells + room_w + col, *e = c + (short)room_w * 14;
    const u16 (*t)[2] = ng_tile[theme];
    int top = 0, rows = 15;
    level_y[s] = 0;
    if (col < 0 || col >= room_w) return;
    while (rows && !t[*c][0]) { c += room_w; top++; rows--; }
    while (rows && !t[*e][0]) { e -= room_w; rows--; }
    if (!rows) return;
    level_y[s] = (u16)(496 - 16 - top * 16) << 7 | rows;
    VRAMMOD = 1; VRAMADDR = (SP_LEVEL + s) << 6;
    for (; rows; rows--, c += room_w) { const u16 *n = t[*c]; VRAMRW = n[0]; VRAMRW = n[1]; }
}

static void draw_level(int cam, int cam_y)
{
    int a = cam >> 4, s = (u16)a % RING, x = -(cam & 15), k;
    u16 y = (u16)cam_y << 7;
    for (k = 0; k < RING; k++, a++, x += 16) {
        if (level_key[s] != a) { level_key[s] = a; level_column(s, a); }
        sp_y[SP_LEVEL + s] = x < 320 && level_y[s] ? level_y[s] + y : 0;
        sp_x[SP_LEVEL + s] = (u16)x << 7;
        if (++s == RING) s = 0;
    }
}

static void draw_backdrop(int cam, int cam_y)
{
    const NgBackdrop *b = &ng_backdrops[theme];
    int i, k;
    for (i = 0; i < b->n; i++) {
        const NgLayer *l = &b->l[i];
        int o = (u32)((u16)cam * (u16)l->rate) >> 4, a = o >> 4, s = (u16)a % RING, x = -(o & 15), c = (u16)a % l->cols;
        u16 y = (u16)(496 - (l->y - 24 - ((cam_y - 24) >> 1))) << 7 | l->rows;
        for (k = 0; k < RING; k++, a++, x += 16) {
            int sp = SP_LAYER(i) + s;
            if (layer_key[i][s] != a) {
                const u16 *m = l->map + c * l->rows * 2;
                int n;
                layer_key[i][s] = a;
                VRAMMOD = 1; VRAMADDR = sp << 6;
                for (n = l->rows * 2; n; n--) VRAMRW = *m++;
            }
            sp_y[sp] = x < 320 ? y : 0;
            sp_x[sp] = (u16)x << 7;
            if (++s == RING) s = 0;
            if (++c == l->cols) c = 0;
        }
    }
}

COLD static void load_weather(void);
COLD static void forget_columns(void)
{
    int i, k;
    for (k = 0; k < RING; k++) { level_key[k] = -30000; for (i = 0; i < MAXLAY; i++) layer_key[i][k] = -30000; }
    load_weather();
}

COLD static void load_region(int t)
{
    const NgRegionPal *r = &ng_region_pal[t];
    int i;
    if (t == theme) return;
    theme = t;
    for (i = 0; i < r->n; i++) load_pal(r->p[i].slot, r->p[i].colours, r->p[i].count);
    back_colour(ng_backdrops[t].back_colour);
    make_flash_bank();
}

static int kaela_set = -1;
static int kaela_now(void) { return game.has_ice ? 2 : game.has_fire ? 1 : 0; }
COLD static void load_kaela(void)
{
    int k = kaela_now();
    if (k == kaela_set) return;
    kaela_set = k;
    load_pal(PAL_KAELA, ng_sheets[NSHEET_KAELA0 + k].colours, ng_sheets[NSHEET_KAELA0 + k].npal);
}

COLD static void load_room(void)
{
    const Level *lv = &game_levels[game.level];
    const u8 *g = ng_level_gfx[game.level];
    int i, n = lv->w * lv->h;
    room_w = lv->w;
    for (i = 0; i < n; i++) {
        int t = g[i];
        cells[i] = t >= GATE_GFX && t < GATE_GFX + GATE_GFX_N && !game.room[i] ? 0 : t;    /* (broken open already) */
    }
    for (i = 0; i < 4; i++) shown_gates[i] = game.gates[i];
    forget_columns();
}

static void clear_gates(void)               /* what she broke open since the last frame */
{
    const Level *lv = &game_levels[game.level];
    int i, k;
    for (k = 0; k < 4; k++) {
        int fresh = game.gates[k] & ~shown_gates[k];
        if (!fresh) continue;
        for (i = 0; i < lv->num_gates; i++) {
            const short *g = lv->gates + i * 3;
            int s;
            if ((g[2] >> 5) != k || !(fresh & 1 << (g[2] & 31))) continue;
            cells[(short)g[1] * room_w + g[0]] = 0;
            for (s = 0; s < RING; s++) if (level_key[s] == g[0]) level_column(s, g[0]);
        }
        shown_gates[k] = game.gates[k];
    }
}
