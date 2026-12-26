/* Bobs: enemies, bosses and shots */

static void bobs_restore(void)
{
    Slot *slot = slots[pf_draw != 0];
    int *num = &num_slots[pf_draw != 0];
    static short top[MAX_SLOTS], bot[MAX_SLOTS], lw[MAX_SLOTS], rw[MAX_SLOTS];
    int i, j;
    /* the parts go back last drawn first; one inside an earlier one needn't (that one puts all of it back after
     * it): the golem's boulders, over his body */
    for (i = 0; i < *num; i++) {
        u32 o = slot[i].dest - bitmap;
        top[i] = o / BM_LINE; lw[i] = (o - top[i] * BM_LINE) >> 1;
        bot[i] = top[i] + (slot[i].size >> 8); rw[i] = lw[i] + (slot[i].size & 63);
    }
    while (*num > 0) {
        (*num)--;
        for (j = 0, i = *num; j < i; j++)
            if (top[j] <= top[i] && bot[j] >= bot[i] && lw[j] <= lw[i] && rw[j] >= rw[i]) break;
        if (j < i) continue;
        bq_new();
        if (!slot[*num].save) {        /* over empty tiles: just clear */
            BQ(BLTCON0, 0x0100); BQ(BLTCON1, 0);
            BQ(BLTDMOD, slot[*num].mod);
            BQL(BLTDPT, slot[*num].dest);
        } else {
            BQ(BLTCON0, 0x09f0); BQ(BLTCON1, 0);
            BQ(BLTAFWM, 0xffff); BQ(BLTALWM, 0xffff);
            BQ(BLTAMOD, dbl ? slot[*num].mod : 0); BQ(BLTDMOD, slot[*num].mod);
            BQL(BLTAPT, slot[*num].save);
            BQL(BLTDPT, slot[*num].dest);
        }
        BQ(BLTSIZE, slot[*num].size);
        bq_go();
    }
    save_used = 0;
}

/* Has tile row ty tiles or props under words tx0.. (colour 0 there otherwise: the backdrop shows through)? A bit
 * per cell, made from cell_gfx when a room is drawn (fill_dirty): a few instructions, run for every band of
 * every bob each frame. */
static u8 fill_bits[16][18];


static void make_fill_bits(void)
{
    const Level *lv = fill_lv;
    int tx, ty;
    for (ty = 0; ty < 16; ty++)
        for (tx = 0; tx < 18; tx++) fill_bits[ty][tx] = 0;
    if (!lv) return;
    for (ty = 0; ty < lv->h && ty < 16; ty++)
        for (tx = 0; tx < lv->w && tx < 136; tx++)
            if (cell_gfx[ty * lv->w + tx]) fill_bits[ty][tx >> 3] |= 0x80 >> (tx & 7);
    fill_dirty = 0;
}

static int row_filled(int ty, int tx0, int words)
{
    const u8 *b;
    u32 v;
    if ((unsigned)ty >= 16) return 0;
    if (tx0 < 0) { words += tx0; tx0 = 0; }  /* off the level's left edge: never shown */
    b = &fill_bits[ty][tx0 >> 3];
    v = ((u32)b[0] << 24 | (u32)b[1] << 16 | (u32)b[2] << 8) << (tx0 & 7);
    return (v & ~(0xffffffffu >> words)) != 0;
}

static struct { short x0, x1, y0, y1; } rect[MAX_BOBS];   /* this frame's bobs so far: words, lines */
static int num_rects;

enum { OVER_NONE, OVER_PART, OVER_ALL };     /* over a bob drawn earlier this frame: not, partly, all of it on one */

static int over_bobs(int x0, int x1, int y0, int y1)    /* words, lines */
{
    int i, over = OVER_NONE;
    for (i = 0; i < num_rects; i++)
        if (rect[i].x0 < x1 && x0 < rect[i].x1 && rect[i].y0 < y1 && y0 < rect[i].y1) {
            over = OVER_PART;
            if (!dbl) break;
            if (rect[i].x0 <= x0 && x1 <= rect[i].x1 && rect[i].y0 <= y0 && y1 <= rect[i].y1) return OVER_ALL;
        }
    return over;
}

/* A bob is drawn in runs of tile rows. A small bob is one run from its first row with something in it (each blit costs
 * the CPU setting it up, as dear as the blitter's own time here); a big one, like a boss over a bridge's rail, gets a run
 * for each stretch with something behind it, and one for each without. Where the run from its line r on ends, for a bob
 * of h lines at line y: */
static int run_end(int y, int r, int h, int tx0, int words, int filled)
{
    int end = ((y + r) | 15) + 1 - y;
    if (h < 64) {
        if (filled) return h;
        while (end < h && !row_filled((y + end) >> 4, tx0, words)) end += 16;
    } else
        while (end < h && row_filled((y + end) >> 4, tx0, words) == filled) end += 16;
    return end > h ? h : end;
}

/* the background of a run, copied to save_buf */
static u8 *save_run(const u8 *from, u16 size, int mod, u32 bytes)
{
    u8 *save = save_buf + save_used;
    bq_new();
    BQ(BLTCON0, 0x09f0); BQ(BLTCON1, 0);
    BQ(BLTAFWM, 0xffff); BQ(BLTALWM, 0xffff);
    BQ(BLTAMOD, mod); BQ(BLTDMOD, 0);
    BQL(BLTAPT, from);
    BQL(BLTDPT, save);
    BQ(BLTSIZE, size);
    bq_go();
    save_used += bytes;
    return save;
}

/* A bob, run by run. Over tile rows with something in them the background is saved and the frame cookie-cut in;
 * over nothing (most of a big boss: only painted sky behind him) the frame is just copied in, since colour 0 is
 * see-through on this playfield (half the DMA of a cookie-cut, and no save), and cleared afterwards. Where a bob
 * drawn earlier this frame is under it, it is cookie-cut but still cleared: the restore runs backwards. */
static void draw_bob(const Sheet *sh, int frame, int flip, int x, int y)
{
    Slot *slot = slots[pf_draw != 0];
    int *num = &num_slots[pf_draw != 0];
    int full = sh->fw / 16 + 1, words = full, h, skip, shift, mod, smod, r, end, tx0, c0 = 0;
    const u16 *gfx, *msk;
    u8 *dst;
    if (!sh->gfx) return;
    x += sh->ox; y += sh->oy;
    if (sh->cols) {                         /* only the words it uses */
        const u8 *c = sh->cols + (frame + (flip ? sh->n : 0)) * 2;
        if (!c[1]) return;
        c0 = c[0];
        x += c0 * 16;
        words = ((x & 15) + c[1] + 15) >> 4;  /* the words its pixels land in, shifted */
    }
    skip = sh->rows[frame * 2]; h = sh->rows[frame * 2 + 1];  /* only the rows this frame uses */
    y += skip;
    if (y < HUD_H) { skip += HUD_H - y; h -= HUD_H - y; y = HUD_H; }  /* hidden under the HUD */
    if (y + h > 256) h = 256 - y;
    if (h <= 0 || x < BOB_X_MIN || x + words * 16 > BM_W + BOB_X_MIN) return;
    if (x + words * 16 <= draw_cam || x >= draw_cam + SCREEN_W) return;
    if (!dbl && save_used + h * 4 * words * 2 > SAVE_SIZE) return;
    tx0 = x >> 4;
    dst = bitmap + pf_draw + y * BM_LINE + tx0 * 2;
    shift = (x & 15) << 12;
    mod = BM_ROW - words * 2;
    smod = (full - words) * 2;
    frame += flip ? sh->n : 0;
    gfx = sh->gfx + (frame * sh->fh + skip) * 4 * full + c0;
    msk = sh->mask + (frame * sh->fh + skip) * 4 * full + c0;
    for (r = 0; r < h; r = end) {
        int filled = row_filled((y + r) >> 4, tx0, words), over;
        u8 *d = dst + r * BM_LINE;
        u16 size;
        end = run_end(y, r, h, tx0, words, filled);
        size = (((end - r) * 4) << 6) | words;
        if (*num + 1 > MAX_SLOTS) return;
        over = !filled || dbl ? over_bobs(tx0, tx0 + words, y + r, y + end) : OVER_NONE;
        if (over != OVER_ALL) {             /* (else what puts that bob right puts this one right) */
            Slot *sl = &slot[(*num)++];
            sl->dest = d; sl->size = size; sl->mod = mod;
            sl->save = !filled ? 0 : dbl ? d - pf_draw + PF_CLEAN : save_run(d, size, mod, (end - r) * 4 * words * 2);
        }
        bq_new();
        BQ(BLTAFWM, 0xffff); BQ(BLTALWM, 0xffff);
        if (!filled && !over) {             /* D = A, shifted (the shifted-out bits are blank: nothing wraps) */
            BQ(BLTCON0, shift | 0x09f0); BQ(BLTCON1, 0);
            BQ(BLTAMOD, smod); BQ(BLTDMOD, mod);
            BQL(BLTAPT, gfx + r * 4 * full); BQL(BLTDPT, d);
        } else {                            /* cookie-cut: D = A ? B : C */
            BQ(BLTCON0, shift | 0x0fca); BQ(BLTCON1, shift);
            BQ(BLTAMOD, smod); BQ(BLTBMOD, smod);
            BQ(BLTCMOD, mod); BQ(BLTDMOD, mod);
            BQL(BLTAPT, msk + r * 4 * full); BQL(BLTBPT, gfx + r * 4 * full);
            BQL(BLTCPT, d); BQL(BLTDPT, d);
        }
        BQ(BLTSIZE, size);
        bq_go();
    }
#ifdef FIREBLADE_TEST
    rec[game.tick & (NREC - 1)][7] += h * words;
#endif
    if (num_rects < MAX_BOBS) {
        rect[num_rects].x0 = tx0; rect[num_rects].x1 = tx0 + words;
        rect[num_rects].y0 = y; rect[num_rects++].y1 = y + h;
    }
}

/* The armoured golem: his body and the boulders of his armour, put together once into one frame (golem_cache) when his
 * frame, facing or armour changes, so each frame blits one bob (mostly a plain copy over empty sky) instead of the body
 * and four cookie-cut boulders over it, which ran the frame late and lost the race with the beam (he flickered and shots
 * vanished). Built after the tick, while the display is drawn, like Kaela's frames. Its gfx and mask follow the level's
 * sheets in the pool (level_sheet_bytes counts them); in his arena the room for backgrounds isn't needed (dbl), so the
 * frames put together last stay there too: his walk needn't be made again at every step. */
#define GOLEM_KEEP 5
static Sheet golem_cache;
static u8 golem_rows[GOLEM_KEEP][2], golem_cols[GOLEM_KEEP][2];
static u16 *golem_buf;
static int golem_key[GOLEM_KEEP], golem_age[GOLEM_KEEP], golem_clock;

static void golem_forget(void)
{
    int k;
    for (k = 0; k < GOLEM_KEEP; k++) golem_key[k] = -1;
}

#define GOLEM_CACHE_BYTES(s) ((u32)(s)->fh * 4 * ((s)->fw / 16 + 1) * 2 * 2)

/* a blit of words x rows into the cache (modulo dmod): minterm 0x09f0 copies A, 0x0bfa ORs A into C, 0x0fca
 * cookie-cuts B through mask A over C; A and B are shifted right by shift */
static __attribute__((noinline, optimize("Os"))) void golem_blit(u16 con, const u16 *a, const u16 *b, u16 *d, int shift, int words, int rows, int dmod)
{
    bq_new();
    BQ(BLTAFWM, 0xffff); BQ(BLTALWM, 0xffff);
    BQ(BLTCON0, (shift << 12) | con); BQ(BLTCON1, shift << 12);
    BQ(BLTAMOD, 0); BQ(BLTBMOD, 0); BQ(BLTCMOD, dmod); BQ(BLTDMOD, dmod);
    BQL(BLTAPT, a); BQL(BLTBPT, b ? b : a);
    BQL(BLTCPT, d); BQL(BLTDPT, d);
    BQ(BLTSIZE, (rows << 6) | words);
    bq_go();
}

/* the cache made right for e (1), or 0 if there is none (then he is drawn in parts). The boulders always lie inside his
 * frame (game_chunk_pos's offsets against his sheet's). */
static __attribute__((noinline, optimize("Os"))) int golem_prepare(const Enemy *e)
{
    const Sheet *bs = &bob_sheets[boss_sheet[B_ROCK]], *cs = &bob_sheets[rock_chunk_sheet];
    int full = bs->fw / 16 + 1, cfull = cs->fw / 16 + 1, row = 4 * full, k, cx, cy, r0, rn, top, bot, lo, hi;
    int f = e->frame + (e->facing < 0 ? bs->n : 0), key = (f << 3) | e->parts;
    int c = 0, keep;
    u16 *buf, *m, *d;
    if (!golem_buf || e->parts <= 0) return 0;      /* (without a golem in the room bs is empty: no dividing by it) */
    keep = dbl ? SAVE_SIZE / GOLEM_CACHE_BYTES(bs) + 1 : 1;
    if (keep > GOLEM_KEEP) keep = GOLEM_KEEP;
    for (k = 0; k < keep && golem_key[k] != key; k++)
        if (golem_age[k] < golem_age[c]) c = k;
    if (k < keep) c = k;
    buf = c ? (u16 *)(save_buf + (c - 1) * GOLEM_CACHE_BYTES(bs)) : golem_buf;
    m = buf + bs->fh * row;
    golem_age[c] = ++golem_clock;
    golem_cache = *bs;
    golem_cache.n = 1;
    golem_cache.gfx = buf; golem_cache.mask = m;
    golem_cache.rows = golem_rows[c]; golem_cache.cols = golem_cols[c];
    if (golem_key[c] == key) return 1;
    golem_key[c] = key;
    golem_blit(0x09f0, bs->gfx + f * bs->fh * row, 0, buf, 0, full, bs->fh * 4, 0);   /* his frame */
    golem_blit(0x09f0, bs->mask + f * bs->fh * row, 0, m, 0, full, bs->fh * 4, 0);
    top = bs->rows[e->frame * 2]; bot = top + bs->rows[e->frame * 2 + 1];
    lo = bs->cols[f * 2] * 16; hi = lo + bs->cols[f * 2 + 1];
    for (k = 0; k < e->parts; k++) {            /* each boulder over it */
        const u16 *src = cs->gfx + ((k + (e->facing < 0 ? cs->n : 0)) * cs->fh + cs->rows[k * 2]) * 4 * cfull;
        game_chunk_pos(e, k, &cx, &cy);
        cx += cs->ox - 24 - ((e->b.x >> 4) + e->parts * 2 + bs->ox);
        cy += cs->oy - 24 - ((e->b.y >> 4) + e->parts * 4 + bs->oy) + cs->rows[k * 2];
        rn = cs->rows[k * 2 + 1];
        d = buf + cy * row + (cx >> 4);
        golem_blit(0x0fca, src + (cs->mask - cs->gfx), src, d, cx & 15, cfull, rn * 4, (full - cfull) * 2);
        golem_blit(0x0bfa, src + (cs->mask - cs->gfx), 0, d + bs->fh * row, cx & 15, cfull, rn * 4, (full - cfull) * 2);
        r0 = cy; rn += cy;
        if (r0 < top) top = r0;
        if (rn > bot) bot = rn;
        if (cx < lo) lo = cx;
        if (cx + cs->fw > hi) hi = cx + cs->fw;
    }
    golem_rows[c][0] = top; golem_rows[c][1] = bot - top;
    golem_cols[c][0] = lo >> 4; golem_cols[c][1] = hi - (lo & ~15);
    return 1;
}

static u16 fb_bob_skip;                     /* shots shown as sprites (sprites_build): left out here */

/* This frame's bobs, drawn top first: the display isn't double-buffered, so a bob is redrawn after the beam has
 * passed its lines is not seen that frame; drawing from the top down keeps ahead of the beam, or a shot high up behind
 * a big boss would be lost every frame. A bob's group (a boss and its armour) keeps its own order. */
typedef struct { const Sheet *sh; short frame, flip, x, y, key; } BobItem;
static BobItem bob_list[MAX_BOBS];
static int bob_n;

static void bob_add(const Sheet *sh, int frame, int flip, int x, int y, int key)
{
    BobItem *b;
    int i;
    if (bob_n >= MAX_BOBS) return;
    if (key == -9999) key = y + sh->oy + sh->rows[frame * 2];
    for (i = bob_n++; i > 0 && bob_list[i - 1].key > key; i--) bob_list[i] = bob_list[i - 1];   /* stable */
    b = &bob_list[i];
    b->sh = sh; b->frame = frame; b->flip = flip; b->x = x; b->y = y; b->key = key;
}

static void bobs_draw(void)
{
    const Level *lv = &game_levels[game.level];
    int i, k;
    bob_n = 0;
    for (i = 0; i < lv->num_spawns; i++) {      /* the powers' shrines: the Fireblade in its altar, the scroll, the tome */
        k = lv->spawns[i * 3] - PICKUP_KIND;
        if (k >= 0 && k < NPC_KIND - PICKUP_KIND && shrine_sheet[k & 3] >= 0) {
            const Sheet *sh = &bob_sheets[shrine_sheet[k & 3]];
            bob_add(sh, (game.taken >> (k >> 2)) & 1, 0, lv->spawns[i * 3 + 1] + SHOT_W / 2 - sh->fw / 2,
                    lv->spawns[i * 3 + 2] + SHOT_H + 2 - sh->oy - sh->fh, -9999);   /* (its foot on the floor) */
        }
    }
    for (i = 0; i < game.num_enemies; i++) {
        Enemy *e = &game.e[i];
        int bx = e->b.x >> 4, by = e->b.y >> 4;
        if (!e->visible) continue;
        if (e->type == ET_NPC) {            /* a villager: frames who * 2 + breath */
            if (npc_sheet[game_levels[game.level].theme] >= 0)
                bob_add(&bob_sheets[npc_sheet[game_levels[game.level].theme]], e->boss * 2 + e->frame, e->facing < 0, bx, by, -9999);
            continue;
        }
        if (e->type == ET_BOSS) {
            const Sheet *sh = &bob_sheets[boss_sheet[e->boss]];
            int key = by - 64, cx, cy;
            /* his box grows with the armour: the art stays on his feet. The body is blitted first (it is the
             * biggest: late, the beam would pass it by), the boulders of his armour over it. */
            if (e->parts > 0 && golem_prepare(e)) {     /* the golem in his armour: one bob, put together */
                bob_add(&golem_cache, 0, 0, bx + e->parts * 2, by + e->parts * 4, key);
                continue;
            }
            bob_add(sh, e->frame, e->facing < 0, bx + e->parts * 2, by + e->parts * 4, key);
            for (k = 0; k < e->parts; k++) {
                game_chunk_pos(e, k, &cx, &cy);
                bob_add(&bob_sheets[rock_chunk_sheet], k, e->facing < 0, cx - 24, cy - 24, key);
            }
        } else if (e->type == ET_WALKER) {
            const short *t = i & 1 ? walker_b_sheet : walker_a_sheet;
            bob_add(&bob_sheets[t[game_levels[game.level].theme]], e->frame, e->facing < 0, bx, by, -9999);
        } else {
            bob_add(&bob_sheets[flyer_sheet[game_levels[game.level].theme]], e->frame, e->facing < 0, bx, by, -9999);
        }
    }
    for (i = 0; i < MAX_SHOTS; i++) {
        Shot *s = &game.s[i];
        const Sheet *sh = &bob_sheets[SHEET_PROJECTILES];
        int y = s->y >> 4;
        if (!s->active || (fb_bob_skip & (1 << i))) continue;
        if (s->type == SH_GEM && s->life < 100 && (s->life & 4)) continue;   /* a jewel about to fade blinks */
        if (s->type == SH_WATER && !s->hostile) {   /* her water wave: a wall of it, three curls high and deep */
            int d = s->vx < 0 ? -1 : 1;
            bob_add(sh, s->type, d < 0, (s->x >> 4) - d * 12, y, -9999);
            bob_add(sh, s->type, d < 0, (s->x >> 4) - d * 5, y - 13, -9999);
        }
        if (s->type == SH_BLADE || s->type == SH_SCROLL || s->type == SH_TOME) continue;   /* (drawn in its shrine) */
        k = game_shot_frame(&game, s);      /* a boss's: the big ones */
        if (k >= 0) k = shots_frame[lv->theme * NUM_SF + k];
        if (k >= 0) bob_add(&bob_sheets[shots_sheet[lv->theme]], k, s->vx < 0, s->x >> 4, y, -9999);
        else bob_add(sh, s->type, s->vx < 0, s->x >> 4, y, -9999);
    }
    num_rects = 0;
    if (fill_dirty) make_fill_bits();
#ifdef FIREBLADE_TEST
    rec[game.tick & (NREC - 1)][7] = 0;
    rec[game.tick & (NREC - 1)][10] = bob_n;
#endif
    for (i = 0; i < bob_n; i++)
        draw_bob(bob_list[i].sh, bob_list[i].frame, bob_list[i].flip, bob_list[i].x, bob_list[i].y);
}

/* In a boss's arena: the frame after the tick, in the copy that is not on show. The top of the next frame shows it. */
static int dbl_drawn;
static void draw_ahead(void)
{
    if (!dbl || paused || game.mode != MODE_PLAY || game.serial != shown_serial) return;
    pf_draw = pf_draw ? 0 : PF_COPY;
    draw_cam = shake_cam();
    animate_tiles(game.tick, draw_cam);     /* (first: they change what is put back) */
    bobs_restore();
    bobs_draw();
    pf_show = pf_draw;
    dbl_drawn = 1;
}
