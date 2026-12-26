/* A region's file */

static int region = -1;
enum { PK_TILES, PK_BACKDROP, PK_FLAMES, PK_SHEET, PK_DOOR };
static u16 *door_mem;

/* the sheets this level's rooms and the ones it leads to need: by area, so that walking on loads nothing */
static u32 wanted[2];
static void want(int s) { if (s >= 0) wanted[s >> 5] |= 1UL << (s & 31); }
static void area_sheets(int level)
{
    int i, j, area = game_levels[level].area;
    wanted[0] = wanted[1] = 0;
    want(SHEET_PROJECTILES); want(SHEET_FIREBALL); want(SHEET_FX);
    for (i = 0; i < game_num_levels; i++) {
        const Level *l = &game_levels[i];
        if (l->area != area && i != level) continue;
        for (j = 0; j < l->num_spawns; j++) {
            int k = l->spawns[j * 3];
            if (k == 0) { want(walker_a_sheet[l->theme]); want(walker_b_sheet[l->theme]); }
            else if (k == 1) want(flyer_sheet[l->theme]);
            else if (k >= NPC_KIND) want(npc_sheet[l->theme]);
            else if (k >= PICKUP_KIND) want(shrine_sheet[(k - PICKUP_KIND) & 3]);
            else if (k >= 10) { want(boss_sheet[k - 10]); want(shots_sheet[l->theme]); if (k - 10 == B_ROCK) want(rock_chunk_sheet); }
        }
    }
}

static u8 *pool_at;

COLD static void unpack_sheet(int s, const u8 *src)      /* src: its frames, chunky (build_a500.py bob_frames) */
{
    const SheetRow *r = sheet_rows;
    const FrameRow *f;
    BobFrame *o = bob_frames + frames_used;
    int i, y, side, sides = s == SHEET_FX ? 1 : 2;
    while (r->theme != cur_theme || r->sheet != s) if (++r == sheet_rows + NUM_SHEET_ROWS) return;
    f = frame_rows + r->first;
    if (frames_used + r->n * 2 > MAX_FRAMES) halt(0xf80);
    sheets[s].f = o; sheets[s].n = r->n;
    frames_used += r->n * sides;
    for (i = 0; i < r->n; i++, f++) {
        int words = f->words, row = words * 2;
        u32 plane = (u32)words * f->h * 6;
        u16 *right = (u16 *)pool_at;
        for (side = 0; side < sides; side++) {
            BobFrame *b = o + i + side * r->n;
            u16 *g = (u16 *)pool_at, *m;
            b->gfx = g; b->words = words; b->h = f->h; b->y = f->y + r->oy;
            b->x = (side ? r->fw - f->x - words * 16 : f->x) + r->ox;
            pool_at += plane * 2;
            if (pool_at > sheet_pool + POOL_BYTES) { ser_text("pool short ", s); halt(0xf08); }
            if (!side) {
                for (y = 0; y < f->h; y++, g += words * 3, src += words * 8) chunky3(src, g, words, row, chunky_tab);
            } else {                        /* every row's words from the other end, their bits reversed */
                const u16 *q = right;
                for (y = f->h * 3; y; y--, q += words, g += words) {
                    int w;
                    for (w = 0; w < words; w++) reverse_words(q + w, g + words - 1 - w, 1, bit_rev);
                }
            }
            for (g = (u16 *)b->gfx, m = g + plane / 2, y = f->h; y; y--) {
                int w;
                for (w = 0; w < words; w++, g++, m++) m[0] = m[words] = m[2 * words] = g[0] | g[words] | g[2 * words];
                g += 2 * words; m += 2 * words;
            }
        }
    }
}

static void loader_hide(void);
static u32 have_sheets[2];

COLD static int load_region(int level)       /* 0: given up (hurry) */
{
    const u32 *e;
    int theme = game_levels[level].theme, i, n, fresh = theme != region;
    u32 k;
    area_sheets(level);
    if (!fresh && wanted[0] == have_sheets[0] && wanted[1] == have_sheets[1]) return 1;
    loader_show();
    cur_theme = theme;
    TIMED("region ");
    region = -1;                            /* (until it's all there) */
    if (!load_file(F_REGION + theme, file_buf)) return 0;
    TIMED("read ");
    for (i = 0; i < NUM_SHEETS; i++) sheets[i].f = 0;
    frames_used = 0;
    pool_at = sheet_pool;
    have_sheets[0] = wanted[0]; have_sheets[1] = wanted[1];
    if (fresh) door_gfx[0] = door_gfx[1] = 0;
    n = ((const u32 *)file_buf)[1];
    for (i = 0, e = (const u32 *)(file_buf + 8); i < n; i++, e += 4) {
        const u8 *z = file_buf + e[2];
        if (e[0] == PK_SHEET) {
            if (!(wanted[e[1] >> 5] & 1UL << (e[1] & 31))) continue;
        } else if (!fresh) continue;
        if (hurry()) return 0;
        inflate(z, work, WORK_BYTES);
        TIMED("inflated ");
        if (e[0] == PK_TILES) {
            const u8 *s = work;
            u16 *d = tiles;
            int y;
            for (y = TILE_COUNT * 16; y; y--, s += 8, d += 3) chunky3(s, d, 1, 2, chunky_tab);
        } else if (e[0] == PK_SHEET) unpack_sheet(e[1], work);
        else if (e[0] == PK_BACKDROP) {
            int y, p;
            for (y = 0; y < PF_H; y++) {
                u8 *d = backdrop + (u16)y * BG_LINE;
                chunky3(work + (u16)y * (BG_PERIOD / 2), (u16 *)d, BG_PERIOD / 16, BG_ROW, chunky_tab);
                for (p = 0; p < 3; p++, d += BG_ROW) copy_fast(d, d + BG_PERIOD / 8, BG_ROW - BG_PERIOD / 8);
            }
        } else if (e[0] == PK_FLAMES) {
            const short *r = flame_rects + theme * 40;
            const u8 *s = work;
            u16 *d = (u16 *)flame_mem;
            int j, y;
            for (j = 0; j < flame_count[theme]; j++, r += 5) {
                for (y = r[3] * 6; y; y--, s += r[2] * 8, d += r[2] * 3) chunky3(s, d, r[2], r[2] * 2, chunky_tab);
                flame_shown[j] = -1;
            }
        } else if (e[0] == PK_DOOR) {
            int w = door_size[e[1] * 2] / 16, y;
            const u8 *s = work;
            u16 *d = door_gfx[e[1]] = e[1] ? door_mem + door_size[0] / 16 * 3 * door_size[1] : door_mem;
            for (y = door_size[e[1] * 2 + 1]; y; y--, s += w * 8, d += w * 3) chunky3(s, d, w, w * 2, chunky_tab);
        }
    }
    if (fresh) {
        k = 0;
        for (i = 0; i < n; i++) k |= ((const u32 *)(file_buf + 8))[i * 4] == PK_BACKDROP;
        if (!k) clear_chip(backdrop, BG_SIZE);
    }
    region = theme;
    TIMED("region done ");
    return 1;
}

COLD static int load_kaela(int set)
{
    if (set == kaela_set) return 1;
    loader_show();
    if (!load_file(F_KAELA + set, file_buf)) return 0;
    TIMED("kaela read ");
    kaela_set = set;
    memset(slot_key, -1, sizeof(slot_key));
    inflate(file_buf, kaela_side[0], KAELA_SET_BYTES);
    reverse_words((const u16 *)kaela_side[0], (u16 *)kaela_side[1], kaela_bytes[set] / 2, bit_rev);
    return 1;
}
