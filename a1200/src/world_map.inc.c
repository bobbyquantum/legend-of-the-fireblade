/* The world map (MODE_MAP).
 * A painted map at 320x256 in 240 colours (colours 240-250 are the
 * route and markers). It has its own copper list: 8 bitplanes, one
 * playfield, 256 colours, no sprites. The picture is one of FB.pics', unpacked
 * once (cutscenes.inc.c map_unpack: it takes seconds) into memory of its own and
 * blitted from there into the level bitmap; the route is plotted on
 * top: solid up to the stop Kaela left, drawn on 1 px a tick to the next one,
 * dotted beyond. The next stop's marker pulses on the copper. Mirrored in
 * main.gd (draw_map). */
extern const u32 map_own24[], map_pulse_to24[];
static u32 map_palette24[256];              /* the picture's, then ours from MC_TRAIL on */
static u8 *map_mem;                         /* the picture: MAP_BYTES, laid out as the bitmap */
static int map_ready;
COLD static void map_unpack(void);          /* cutscenes.inc.c */
COLD static void loader_show(void);
static void loader_hide(void);
extern const u16 map_path[];
extern const int map_path_len, map_num_stops;
extern const short map_stops[];
extern const u8 map_marker[];
#define MAP_ROW   44                        /* the map and story pictures: 2x fetch, 32 px left of the window */
#define MAP_SCROLL_H 32
#define MAP_LINE  (MAP_ROW * 8)
#define MAP_BYTES (MAP_LINE * 256)
enum { MC_TRAIL = 240, MC_PATH_DARK, MC_PATH, MC_OUTLINE, MC_VISITED, MC_VISITED_HI, MC_FUTURE,
       MC_FUTURE_HI, MC_CUR, MC_CUR_HI, MC_HALO };
static u16 map_copper[1200] __attribute__((aligned(8)));
static int mcl_hi[8], mcl_lo[8];            /* value word of colour 0 of each bank, high and low nibbles */
static int map_dest, map_drawn;             /* the stop the path runs to; path pixels drawn so far */

static int mcl_move(int *n, u16 reg, u16 val)
{
    map_copper[*n] = reg; map_copper[*n + 1] = val;
    *n += 2;
    return *n - 1;
}

static void map_set_colour(int i, u32 rgb)
{
    u16 w[2];
    rgb_words(w, rgb);
    map_copper[mcl_hi[i >> 5] + (i & 31) * 2] = w[0];
    map_copper[mcl_lo[i >> 5] + (i & 31) * 2] = w[1];
}

static void build_map_copper(void)
{
    int n = 0, i, b;
    mcl_move(&n, FMODE, 0x000d);
    mcl_move(&n, BPLCON0, 0x0210);          /* 8 planes, one playfield */
    mcl_move(&n, BPLCON1, 0);
    mcl_move(&n, BPLCON2, 0x0024);
    mcl_move(&n, BPLCON4, 0x0011);
    mcl_move(&n, DIWSTRT, 0x2c81);
    mcl_move(&n, DIWSTOP, 0x2cc1);
    mcl_move(&n, DDFSTRT, 0x0028);
    mcl_move(&n, DDFSTOP, 0x00c8);
    mcl_move(&n, BPL1MOD, MAP_LINE - MAP_ROW);
    mcl_move(&n, BPL2MOD, MAP_LINE - MAP_ROW);
    for (i = 0; i < 8; i++) {
        u32 a = (u32)(bitmap + i * MAP_ROW);
        mcl_move(&n, BPL1PTH + i * 4, a >> 16);
        mcl_move(&n, BPL1PTL + i * 4, a & 0xffff);
    }
    for (i = 0; i < 8; i++) {
        mcl_move(&n, SPR0PTH + i * 4, (u32)null_sprite >> 16);
        mcl_move(&n, SPR0PTH + i * 4 + 2, (u32)null_sprite & 0xffff);
    }
    for (b = 0; b < 8; b++) {
        mcl_move(&n, BPLCON3, (b << 13) | 0x0c00);
        mcl_hi[b] = n + 1;
        for (i = 0; i < 32; i++) mcl_move(&n, COLOR00 + i * 2, 0);
        mcl_move(&n, BPLCON3, (b << 13) | 0x0e00);   /* LOCT */
        mcl_lo[b] = n + 1;
        for (i = 0; i < 32; i++) mcl_move(&n, COLOR00 + i * 2, 0);
    }
    mcl_move(&n, BPLCON3, 0x0c00);
    map_copper[n++] = 0xffff; map_copper[n++] = 0xfffe;
    for (i = MC_TRAIL; i <= MC_HALO; i++) map_palette24[i] = map_own24[i - MC_TRAIL];
}

static void map_dot(int x, int y, int c)
{
    u8 *b = bitmap + y * MAP_LINE + ((x + MAP_SCROLL_H) >> 3);
    u8 m = 0x80 >> ((x + MAP_SCROLL_H) & 7), nm = ~m;
    int p;
    for (p = 0; p < 8; p++, b += MAP_ROW, c >>= 1)
        if (c & 1) *b |= m; else *b &= nm;
}

/* marker at stop s: 0 visited, 1 the next stop (pulsing, with a halo), 2 ahead */
static void map_draw_marker(int s)
{
    static const u8 body[3][3] = { { MC_OUTLINE, MC_VISITED, MC_VISITED_HI },
                                   { MC_OUTLINE, MC_CUR, MC_CUR_HI },
                                   { MC_OUTLINE, MC_FUTURE, MC_FUTURE_HI } };
    int state = s < map_dest ? 0 : s == map_dest ? 1 : 2, i, j;
    const u16 *c = map_path + map_stops[s] * 2;
    for (j = 0; j < 9; j++)
        for (i = 0; i < 9; i++) {
            int k = map_marker[j * 9 + i];
            if (k == 4) { if (state == 1) map_dot(c[0] + i - 4, c[1] + j - 4, MC_HALO); }
            else if (k) map_dot(c[0] + i - 4, c[1] + j - 4, body[state][k - 1]);
        }
}

/* path pixel i, solid: a dark cross, then a bright centre (and the one
 * before it again, which the cross may have covered) */
static void map_path_px(int i, int first)
{
    const u16 *c = map_path + i * 2;
    map_dot(c[0], c[1], MC_PATH_DARK);
    map_dot(c[0] - 1, c[1], MC_PATH_DARK);
    map_dot(c[0] + 1, c[1], MC_PATH_DARK);
    map_dot(c[0], c[1] - 1, MC_PATH_DARK);
    map_dot(c[0], c[1] + 1, MC_PATH_DARK);
    map_dot(c[0], c[1], MC_PATH);
    if (i > first) map_dot(c[-2], c[-1], MC_PATH);
}

static int map_near_stop(int i, int s)
{
    const u16 *a = map_path + i * 2, *b = map_path + map_stops[s] * 2;
    int dx = a[0] - b[0], dy = a[1] - b[1];
    return dx >= -6 && dx <= 6 && dy >= -6 && dy <= 6;
}

COLD static void show_map(int dest)
{
    int i, s;
    map_dest = dest;
    if (!map_ready) { loader_show(); map_unpack(); loader_hide(); }
    for (i = 0; i < 256; i++) map_set_colour(i, map_palette24[i]);
    for (i = 0; i < 2; i++) {               /* the picture: 2 blits of 1024 plane rows */
        wait_blit();
        CUSTOM_W(BLTCON0) = 0x09f0; CUSTOM_W(BLTCON1) = 0;
        CUSTOM_W(BLTAFWM) = 0xffff; CUSTOM_W(BLTALWM) = 0xffff;
        CUSTOM_W(BLTAMOD) = 0; CUSTOM_W(BLTDMOD) = 0;
        CUSTOM_L(BLTAPT) = (u32)(map_mem + i * 1024 * MAP_ROW);
        CUSTOM_L(BLTDPT) = (u32)(bitmap + i * 1024 * MAP_ROW);
        CUSTOM_W(BLTSIZE) = (0 << 6) | (MAP_ROW / 2);   /* 1024 rows (0 = 1024) */
    }
    wait_blit();
    /* the route: solid to where she is, dotted beyond the next stop */
    map_drawn = dest > 0 ? map_stops[dest - 1] : 0;
    for (i = 0; i <= map_drawn && dest > 0; i++) map_path_px(i, 0);
    for (i = map_stops[dest] + 1; i < map_path_len; i++)
        if ((i & 3) < 2) map_dot(map_path[i * 2], map_path[i * 2 + 1], MC_TRAIL);
    for (s = 0; s < map_num_stops; s++) map_draw_marker(s);
    map_set_colour(MC_CUR, map_palette24[MC_CUR]);
    map_set_colour(MC_CUR_HI, map_palette24[MC_CUR_HI]);
    map_set_colour(MC_HALO, map_palette24[MC_HALO]);
    show_copper(map_copper);     /* from the next frame */
}

/* each frame on the map: the path grows 1 px a tick after T_MAP_DELAY, the next stop pulses */
static void update_map(void)
{
    int target, from = map_dest > 0 ? map_stops[map_dest - 1] : 0, i, k, tri;
    target = from + game.mode_timer - T_MAP_DELAY;
    if (target > map_stops[map_dest]) target = map_stops[map_dest];
    while (map_drawn < target) {
        i = ++map_drawn;
        map_path_px(i, from);
        if (map_near_stop(i, map_dest - 1)) map_draw_marker(map_dest - 1);
        if (map_near_stop(i, map_dest)) map_draw_marker(map_dest);
    }
    k = game.mode_timer % T_MAP_PULSE;
    tri = k < T_MAP_PULSE / 2 ? k : T_MAP_PULSE - k;
    k = tri * 256 / (T_MAP_PULSE / 2);
    for (i = 0; i < 3; i++) map_set_colour(MC_CUR + i, mix24(map_palette24[MC_CUR + i], map_pulse_to24[i], k));
}
