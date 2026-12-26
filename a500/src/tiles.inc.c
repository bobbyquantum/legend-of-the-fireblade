/* A level's tiles */

#define MAX_ANIM   80
static u8 cell_gfx[ROOM_MAX];
static struct { u8 tx, ty, base, shown; } anim[MAX_ANIM];
static int num_anim, anim_next;
static int room_w;                          /* tiles */
static int have[PF_SHOWN + 1];                        /* the first word column each buffer holds; NO_COLS: none */
#define NO_COLS (-1000)

/* a word column's place in a buffer */
static u8 *pf_at(int k, int wx, int y) { return pf[k] + PF_PAD + (u16)y * PF_LINE + wx * 2; }

static void draw_column(int wx)             /* into the clean buffer */
{
    u8 *d = pf_at(PF_CLEAN, wx, 0);
    int ty;
    const u8 *c = cell_gfx + room_w + wx;
    for (ty = 1; ty < 16; ty++, c += room_w, d += PF_LINE * 16) {
        if (wx < 0 || wx >= room_w || !*c) tile_clear(d);
        else tile_draw(tiles + *c * TILE_WORDS, d);
    }
}

/* what each shown buffer has drawn over since it matched the clean one */
#define MAX_DIRTY 48
typedef struct { u16 off, mod, size; } Dirty;
static Dirty dirty[PF_SHOWN][MAX_DIRTY];
static int num_dirty[PF_SHOWN];

static void add_dirty(int k, u16 off, int words, int lines)
{
    Dirty *d;
    if (num_dirty[k] == MAX_DIRTY) return;
    d = &dirty[k][num_dirty[k]++];
    d->off = off; d->mod = PF_ROW - words * 2; d->size = (u16)(lines * 3) << 6 | words;
}

static void redraw_cell(int tx, int ty)     /* a tile changed: into the clean buffer, and from there into the others */
{
    int t = cell_gfx[ty * room_w + tx];
    u8 *d;
    if (tx < have[PF_CLEAN] || tx >= have[PF_CLEAN] + PF_W) return;
    d = pf_at(PF_CLEAN, tx, (ty - 1) * 16);
    if (t) tile_draw(tiles + t * TILE_WORDS, d); else tile_clear(d);
    for (t = 0; t < PF_SHOWN; t++) add_dirty(t, d - pf[PF_CLEAN], 1, 16);
}

/* a door (Level.gate) over the tiles behind it, as tiles of its own */
static u16 *door_gfx[2];                    /* planes, unpacked with the region */
COLD static void make_door(const Level *lv)
{
    int k = lv->gate - 1, w = door_size[k * 2] >> 4, h = door_size[k * 2 + 1], x0 = lv->gate_x >> 4, n = DOOR_TILE;
    int tx, ty, y, p;
    if (!door_gfx[k]) return;
    for (ty = lv->gate_y >> 4; ty <= (lv->gate_y + h - 1) >> 4; ty++)
        for (tx = x0; tx < x0 + w; tx++) {
            u16 *d = tiles + n * TILE_WORDS;
            const u16 *s;
            if (ty < 1 || ty >= lv->h || tx < 0 || tx >= lv->w || n >= DOOR_TILE + DOOR_TILES) continue;
            s = tiles + cell_gfx[ty * lv->w + tx] * TILE_WORDS;
            for (y = 0; y < 16; y++, d += 3, s += 3) {
                int gy = ty * 16 + y - lv->gate_y;
                const u16 *g = door_gfx[k] + gy * w * 3 + tx - x0;
                u16 m = 0;
                if (gy >= 0 && gy < h) m = g[0] | g[w] | g[2 * w];
                for (p = 0; p < 3; p++) d[p] = (s[p] & ~m) | (m ? g[p * w] : 0);
            }
            cell_gfx[ty * lv->w + tx] = n++;
        }
}

static int shown_gates[4];
static void draw_room(void)                 /* a new level: its cells; the buffers are filled as the first frames ask */
{
    const Level *lv = &game_levels[game.level];
    int i, n = lv->w * lv->h, x, y;
    room_w = lv->w;
    inflate(level_gfx[game.level], cell_gfx, n);
    if (lv->gate) make_door(lv);
    num_anim = anim_next = 0;
    for (i = 0; i < n; i++) {
        int t = cell_gfx[i];
        if (t >= GATE_GFX && t < GATE_GFX + GATE_GFX_N && !game.room[i]) t = cell_gfx[i] = 0;   /* broken open */
        if ((t == FLAME_TILE || IS_FIRE_GFX(t)) && num_anim < MAX_ANIM) {
            for (y = 0, x = i; x >= lv->w; x -= lv->w) y++;
            anim[num_anim].tx = x; anim[num_anim].ty = y; anim[num_anim].base = t; anim[num_anim++].shown = 0;
        }
    }
    for (i = 0; i < 4; i++) shown_gates[i] = game.gates[i];
    for (i = 0; i <= PF_SHOWN; i++) have[i] = NO_COLS;
    for (i = 0; i < PF_SHOWN; i++) num_dirty[i] = 0;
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
            if ((g[2] >> 5) != k || !(fresh & 1 << (g[2] & 31))) continue;
            cell_gfx[g[1] * room_w + g[0]] = 0;
            redraw_cell(g[0], g[1]);
        }
        shown_gates[k] = game.gates[k];
    }
}

/* flames flicker, a frame every 6 ticks; a few cells a frame so that no frame pays for all of them */
static void animate_tiles(int first)
{
    int i, budget = 3, f = ((u16)game.tick / 6) & 3;
    for (i = 0; i < num_anim && budget; i++) {
        int tx, ty;
        if (++anim_next >= num_anim) anim_next = 0;
        tx = anim[anim_next].tx; ty = anim[anim_next].ty;
        if (anim[anim_next].shown == f || tx < first || tx >= first + PF_W || !ty) continue;
        if (anim[anim_next].base != FLAME_TILE && !game.room[ty * room_w + tx]) continue;
        cell_gfx[ty * room_w + tx] = anim[anim_next].base == FLAME_TILE ? flame_frames[f] : anim[anim_next].base + f;
        redraw_cell(tx, ty);
        anim[anim_next].shown = f;
        budget--;
    }
}
