/* A level's sheets of frames, unpacked for the blitter */

static u16 bitrev16(u16 v)
{
    v = ((v >> 1) & 0x5555) | ((v & 0x5555) << 1);
    v = ((v >> 2) & 0x3333) | ((v & 0x3333) << 2);
    v = ((v >> 4) & 0x0f0f) | ((v & 0x0f0f) << 4);
    return (v >> 8) | (v << 8);
}

static u32 sheet_bytes(const Sheet *s)
{
    return (u32)s->n * 2 * s->fh * 4 * (s->fw / 16 + 1) * 2;
}

static u8 col_pool[1024];
static int col_used;

/* Expand one sheet into Chip RAM: frames facing right, then the same
 * frames mirrored, and a mask (OR of the planes, repeated per plane).
 * The packed frames are chunky (encode.py chunky4): unpacked into the
 * mirrored half first, then turned into planes. */
static u8 *expand_sheet(int i, u8 *mem)
{
    int f, y, p, w, b;
    const Sheet *src = &bob_sheets_src[i];
    Sheet *d = &bob_sheets[i];
    int words = src->fw / 16 + 1, row = 4 * words, fwords = src->fw / 16;
    u32 half = sheet_bytes(src) / 2;
    u16 *g, *m;
    const u8 *c;
    *d = *src;
    g = (u16 *)mem; mem += sheet_bytes(src);
    m = (u16 *)mem; mem += sheet_bytes(src);
    d->gfx = g; d->mask = m;
    c = (const u8 *)g + half;
    inflate((const u8 *)src->gfx, (u8 *)c, half);
    for (y = 0; y < src->n * src->fh; y++) {
        u16 *r = g + y * row;
        chunky4_planes(c, (u8 *)r, fwords, words * 2, 2);
        c += fwords * 8;
        for (p = 0; p < 4; p++) r[p * words + fwords] = 0;
    }
    for (f = 0; f < src->n; f++)
        for (y = 0; y < src->fh; y++) {
            const u16 *r = g + (f * src->fh + y) * row;
            u16 *l = g + ((src->n + f) * src->fh + y) * row;
            for (p = 0; p < 4; p++)
                for (w = 0; w < words; w++)
                    l[p * words + w] = w < fwords ? bitrev16(r[p * words + fwords - 1 - w]) : 0;
        }
    for (y = 0; y < src->n * 2 * src->fh; y++)
        for (w = 0; w < words; w++) {
            u16 o = 0;
            for (p = 0; p < 4; p++) o |= g[y * row + p * words + w];
            for (p = 0; p < 4; p++) m[y * row + p * words + w] = o;
        }
    /* the words each frame uses: only those are blitted (a boss's frames are a third empty at the sides) */
    d->cols = col_pool + col_used;
    if (col_used + src->n * 4 > (int)sizeof(col_pool)) d->cols = 0;
    else {
        col_used += src->n * 4;
        for (f = 0; f < src->n * 2; f++) {   /* first word used; pixels used from its start (0: none) */
            int lo = src->fw, hi = -1;
            for (y = 0; y < src->fh; y++)
                for (w = 0; w < fwords; w++) {
                    u16 v = m[(f * src->fh + y) * row + w];
                    if (!v) continue;
                    for (b = 0; !(v & (0x8000 >> b)); b++) ;
                    if (w * 16 + b < lo) lo = w * 16 + b;
                    for (b = 15; !(v & (0x8000 >> b)); b--) ;
                    if (w * 16 + b > hi) hi = w * 16 + b;
                }
            d->cols[f * 2] = hi < 0 ? 0 : lo >> 4;
            d->cols[f * 2 + 1] = hi < 0 ? 0 : hi + 1 - (lo & ~15);
        }
    }
    return mem;
}

/* The sheets a level uses: its region's grunts, the projectiles, its bosses.
 * Only those are expanded (Chip RAM is 2 MB on a stock A1200). */
static int level_sheets(int lv, short *out)
{
    const Level *l = &game_levels[lv];
    int n = 0, i, k, cand[5 + MAX_ENEMIES];
    int walkers = 0, flyers = 0, npcs = 0;
    for (i = 0; i < l->num_spawns; i++) {
        walkers |= l->spawns[i * 3] == 0;
        flyers |= l->spawns[i * 3] == 1;
        npcs |= l->spawns[i * 3] >= NPC_KIND;
    }
    k = 0;
    cand[k++] = SHEET_PROJECTILES;
    if (walkers) { cand[k++] = walker_a_sheet[l->theme]; cand[k++] = walker_b_sheet[l->theme]; }
    if (flyers) cand[k++] = flyer_sheet[l->theme];
    if (npcs && npc_sheet[l->theme] >= 0) cand[k++] = npc_sheet[l->theme];
    for (i = 0; i < l->num_spawns && i < MAX_ENEMIES; i++)
        if (l->spawns[i * 3] >= 10 && l->spawns[i * 3] < PICKUP_KIND) {
            cand[k++] = boss_sheet[l->spawns[i * 3] - 10];
            if (l->spawns[i * 3] - 10 == B_ROCK) cand[k++] = rock_chunk_sheet;
            cand[k++] = shots_sheet[l->theme];
        }
    for (i = 0; i < l->num_spawns; i++)
        if (l->spawns[i * 3] >= PICKUP_KIND && l->spawns[i * 3] < NPC_KIND && shrine_sheet[(l->spawns[i * 3] - PICKUP_KIND) & 3] >= 0)
            cand[k++] = shrine_sheet[(l->spawns[i * 3] - PICKUP_KIND) & 3];
    for (i = 0; i < k; i++) {
        int j, dup = 0;
        for (j = 0; j < n; j++) if (out[j] == cand[i]) dup = 1;
        if (!dup) out[n++] = cand[i];
    }
    return n;
}

static u8 *sheet_pool;

static u32 level_sheet_bytes(int lv)
{
    short ids[5 + MAX_ENEMIES];
    int n = level_sheets(lv, ids), i;
    u32 t = 0;
    for (i = 0; i < n; i++) t += 2 * sheet_bytes(&bob_sheets_src[ids[i]]);
    for (i = 0; i < n; i++) if (ids[i] == rock_chunk_sheet) t += GOLEM_CACHE_BYTES(&bob_sheets_src[boss_sheet[B_ROCK]]);
    return t;
}

static void prepare_level_sheets(int lv)
{
    static short last_ids[5 + MAX_ENEMIES];
    static int last_n = -1;
    short ids[5 + MAX_ENEMIES];
    int n = level_sheets(lv, ids), i, same = n == last_n;
    u8 *mem = sheet_pool;
    for (i = 0; i < n && same; i++) same = ids[i] == last_ids[i];
    if (same) return;                       /* the next room of the same area: already expanded */
    for (i = 0; i < n; i++) last_ids[i] = ids[i];
    last_n = n;
    for (i = 0; i < num_bob_sheets; i++) bob_sheets[i].gfx = 0;
    col_used = 0;
    for (i = 0; i < n; i++) mem = expand_sheet(ids[i], mem);
    golem_buf = 0; golem_forget();
    for (i = 0; i < n; i++) if (ids[i] == rock_chunk_sheet) golem_buf = (u16 *)mem;
}
