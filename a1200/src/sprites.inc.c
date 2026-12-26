/* The sprite chains: Kaela, her fireballs, the effects.
 * Real fire needs her palette's fire colours, so a fireball is shown on her
 * second sprite pair: the half of her cell in front of her, empty in all but
 * a few blows. A sprite can be used again further down the screen, so the
 * pair shows that half (if any) and up to FB_MAX fireballs, as long as none
 * of them share a line, nor touch (the sprite reads its next control words on
 * the line after one ends). A fireball that doesn't fit is drawn as a bob.
 * The frames (tools/art/fire/fireball.py) come flying right and mirrored.
 * Mirrored in main.gd (draw_fireballs). */
#define FB_FRAMES 6
#define FB_W      40
#define FB_H      20
#define FB_CORE   31                        /* the ball's middle, from the left, flying right */
#define FB_MAX    2
/* The chain also carries the combat effects (game.h Effect, tools/art/fire/fx.py): an effect is ORed into a part of the
 * chain already there that it fits in (her front half, a fireball, other effects), else it starts a part of its
 * own (other effects 16 px either side can join it), else it is left out this frame. */
#define CH_PARTS  8
#define CH_LINES  168                       /* lines of all the parts together */
#define CH_FX     16
#define CH_FX_BOSS 6
#define CH_LINES_BOSS 120
#define CH_SHOTS_BOSS 5                     /* this many shots flying: half the effects, in 90 lines */
#define FB_CHAIN  (8 + CH_PARTS * 8 + CH_LINES * 8 + 8)
extern const u8 fx_spr_z[];
extern const u32 fx_spr_bytes;
extern const short fx_info[];
extern const u16 fx_cell_off[];
#define FB_WORDS  (FB_FRAMES * 2 * FB_H * 8)
#define FX_MEM    (2 * FB_WORDS + 3800)
/* unpacked at start-up: the fireball flying right, the effect cells, then the fireball flying left */
static u16 fx_mem[FX_MEM] __attribute__((aligned(8)));
#define fx_spr ((const u32 *)(fx_mem + FB_WORDS))
static u16 fb_chain[2][2][FB_CHAIN] __attribute__((aligned(8)));
static int fb_buf;
typedef struct { short x, y, h, fx; const u16 *src[2]; } FbItem;
typedef struct { short part, x, y, h; const u32 *src; } FxPut;
typedef struct {                            /* the chain being put together */
    FbItem part[CH_PARTS];
    FxPut put[CH_FX];                       /* the effects, each in one of the parts */
    int parts, puts, lines;
} Chain;

/* the fireball's frames flying left (each 64 px line mirrored, then moved back to the left edge) and the effects,
 * unpacked once at start-up */
static void fx_init(void)
{
    int i, n = FB_WORDS;
    u16 *left = fx_mem + fx_spr_bytes / 2;
    if (fx_spr_bytes / 2 + FB_WORDS > FX_MEM) return;          /* (build_assets keeps it in size) */
    inflate(fx_spr_z, (u8 *)fx_mem, fx_spr_bytes);
    for (i = 0; i < n; i += 4) {            /* 4 words = one plane's 64 px line */
        unsigned long long v = 0, r = 0;
        int k;
        for (k = 0; k < 4; k++) v = (v << 16) | fx_mem[i + k];
        for (k = 0; k < 64; k++, v >>= 1) r = (r << 1) | (v & 1);
        r <<= 64 - FB_W;
        for (k = 3; k >= 0; k--, r >>= 16) left[i + k] = (u16)r;
    }
}

static int fb_fits(const FbItem *it, int n, int y, int h)
{
    int i;
    for (i = 0; i < n; i++)
        if (y <= it[i].y + it[i].h && it[i].y <= y + h) return 0;
    return 1;
}

/* OR an effect's lines (32 px, `sh` px right of the part's left edge) into a part's lines */
static void fx_or(u32 *o, const u32 *src, int h, int sh)
{
    if (sh == 0) {
        for (; h > 0; h--, o += 4, src += 2) { o[0] |= src[0]; o[2] |= src[1]; }
    } else if (sh >= 32) {
        for (; h > 0; h--, o += 4, src += 2) { o[1] |= src[0]; o[3] |= src[1]; }
    } else {
        int r = 32 - sh;
        for (; h > 0; h--, o += 4, src += 2) {
            u32 e = src[0], d = src[1];
            o[0] |= e >> sh; o[1] |= e << r;
            o[2] |= d >> sh; o[3] |= d << r;
        }
    }
}

/* fx_or's first effect of a part of effects only: stored, not ORed (the part's other lines are cleared) */
static void fx_store(u32 *o, const u32 *src, int h, int sh)
{
    if (sh == 0) {
        for (; h > 0; h--, o += 4, src += 2) { o[0] = src[0]; o[1] = 0; o[2] = src[1]; o[3] = 0; }
    } else if (sh >= 32) {
        for (; h > 0; h--, o += 4, src += 2) { o[0] = 0; o[1] = src[0]; o[2] = 0; o[3] = src[1]; }
    } else {
        int r = 32 - sh;
        for (; h > 0; h--, o += 4, src += 2) {
            u32 e = src[0], d = src[1];
            o[0] = e >> sh; o[1] = e << r;
            o[2] = d >> sh; o[3] = d << r;
        }
    }
}

/* The sprites are put together after the tick, when there is no hurry (with an effect or two it takes some 35 lines), and
 * only put on show in the vertical blank: the bobs start that much sooner, so a boss high up on the screen is drawn
 * before the beam gets to him. */
static struct { u16 *spr; short x, y, h, cut; } sp_next[2]; /* Kaela's back half (no spr: hidden) */
static int sp_chain, sp_ready, sp_kaela;                    /* anything in the chain; built; her slot */

static void draw_ahead(void);

/* Kaela's frame f in slot sp_kaela: her back half, and the front half as the chain's first part */
static void place_kaela(Chain *c, int f, int show, int cam)
{
    /* where each half's column 0 is from the anchor, facing right: a body cell has the box's left edge on column 23,
     * a climb cell the ledge's corner on column 36 (row 60). Facing left, mirrored about the box (18 wide) or the corner. */
    static const short dx[2][2] = { { -23, 41 }, { -36, 28 } };
    const Player *p = &game.p;
    int left = p->facing < 0, climb = KF_CLIMB_FRAME(f), half, s, ax, ay, w;
    if (climb) { ax = p->ledge_x - cam; ay = p->ledge_y - 60; w = 1; }
    else { ax = (p->b.x >> 4) - cam; ay = (p->b.y >> 4) + p->b.h - 64; w = PLAYER_W; }
    for (half = 0; half < 2; half++) {
        int i = show ? KAELA_HALF(f, half) : 0;
        int h = show ? kaela_part_rows[i * 2 + 1] : 0;
        int x = left ? ax + w - (dx[climb][half] + 64) : ax + dx[climb][half];
        int y = ay + (show ? kaela_part_rows[i * 2] : 0);
        u16 *spr = kaela_buf[sp_kaela] + half * 2 * kaela_slot_words;
        /* sprite DMA starts on line $19, with the control words: what is above the next (cut lines) is left out */
        int cut = y < SPR_TOP - SPR_Y0 ? SPR_TOP - SPR_Y0 - y : 0;
        int on = h > cut && y <= 255;
        if (half) {
            FbItem *it = c->part;
            if (!on) break;
            it->x = x; it->y = y + cut; it->h = h - cut; it->fx = 0;
            it->src[0] = spr + 8 + cut * 8; it->src[1] = spr + 16 + h * 8 + 8 + cut * 8;
            c->parts = 1; c->lines = h - cut;
            break;
        }
        for (s = 0; s < 2; s++, spr += 16 + h * 8) {
            sp_next[s].spr = on ? spr + cut * 8 : 0;
            sp_next[s].x = x; sp_next[s].y = y + cut; sp_next[s].h = h - cut; sp_next[s].cut = cut;
        }
    }
}

/* the fireballs that fit; the rest are bobs (fb_bob_skip) */
static void place_fireballs(Chain *c, int cam)
{
    int i, fb = 0;
    fb_bob_skip = 0;
    for (i = 0; game.mode == MODE_PLAY && i < MAX_SHOTS && fb < FB_MAX; i++) {
        const Shot *sh = &game.s[i];
        FbItem *it;
        int cx, cy, x, y, left, fr;
        if (!sh->active || sh->type != SH_FIRE || sh->hostile) continue;
        cx = (sh->x >> 4) - cam + SHOT_W / 2;
        cy = (sh->y >> 4) + SHOT_H / 2;
        left = sh->vx < 0;
        x = left ? cx - (FB_W - 1 - FB_CORE) : cx - FB_CORE;
        y = cy - FB_H / 2;
        if (x <= -64 || x >= SCREEN_W || y < 0x19 - SPR_Y0 || y > 255 || !fb_fits(c->part, c->parts, y, FB_H)) continue;
        fr = ((game.tick >> 1) + i) % FB_FRAMES;
        it = &c->part[c->parts++];
        it->x = x; it->y = y; it->h = FB_H; it->fx = 0;
        it->src[0] = (left ? fx_mem + fx_spr_bytes / 2 : fx_mem) + fr * 2 * FB_H * 8;
        it->src[1] = it->src[0] + FB_H * 8;
        fb++; c->lines += FB_H;
        fb_bob_skip |= 1 << i;
    }
}

/* The effects: the big ones first, then the small. Each goes into a part of the chain it is inside, an effects' part it
 * can stretch, or one of its own; one there is no room for is left out. (One loop, its counters in locals: split up it
 * cost a boss fight a late frame now and then.) */
static void place_effects(Chain *c, int cam)
{
    /* a boss fight's frames are the fullest (a big bob or two blitted every frame): fewer effects then */
    int fx_cap = game.boss >= 0 ? CH_FX_BOSS : CH_FX, line_cap = game.boss >= 0 ? CH_LINES_BOSS : CH_LINES;
    int pass, i, shots = 0, n = c->parts, nput = 0, lines = c->lines;
    FbItem *it = c->part;
    FxPut *put = c->put;
    for (i = 0; game.boss >= 0 && i < MAX_SHOTS; i++) shots += game.s[i].active;
    if (shots >= CH_SHOTS_BOSS) { fx_cap = CH_FX_BOSS / 2; line_cap = 90; }
    for (pass = 0; game.mode == MODE_PLAY && pass < 2; pass++)
        for (i = 0; i < MAX_FX && nput < fx_cap; i++) {
            const Effect *e = &game.fx[i];
            const short *inf;
            int x, y, h, cell, k, big;
            if (e->life <= 0) continue;
            big = e->type == FX_SPARK || e->type == FX_BURST || e->type == FX_FLAME;
            if (big != !pass) continue;
            inf = &fx_info[e->type * 3];
            h = inf[2];
            /* how far through its life it is picks the frame; a flame loops */
            cell = inf[0] + (e->type == FX_FLAME ? ((game.tick >> 1) + i) % inf[1] : e->t * inf[1] / (e->t + e->life + 1));
            x = (e->x >> 4) - cam - 16;
            y = (e->y >> 4) - h / 2;
            if (x <= -32 || x >= SCREEN_W || y < 0x19 - SPR_Y0 || y + h > 255) continue;
            for (k = 0; k < n; k++)             /* inside a part already there */
                if (y >= it[k].y && y + h <= it[k].y + it[k].h && x >= it[k].x && x <= it[k].x + 32) break;
            if (k == n)                         /* an effects' part it can stretch */
                for (k = 0; k < n; k++) {
                    int ny, nh, j;
                    if (!it[k].fx || x < it[k].x || x > it[k].x + 32 || y > it[k].y + it[k].h + 1 || y + h < it[k].y - 1)
                        continue;
                    ny = y < it[k].y ? y : it[k].y;
                    nh = (y + h > it[k].y + it[k].h ? y + h : it[k].y + it[k].h) - ny;
                    if (lines + nh - it[k].h > line_cap) continue;
                    for (j = 0; j < n; j++)
                        if (j != k && ny <= it[j].y + it[j].h && it[j].y <= ny + nh) break;
                    if (j < n) continue;
                    lines += nh - it[k].h;
                    it[k].y = ny; it[k].h = nh;
                    break;
                }
            if (k == n) {                       /* a part of its own */
                if (n >= CH_PARTS || lines + h > line_cap || !fb_fits(it, n, y, h)) continue;
                it[n].x = x - 16; it[n].y = y; it[n].h = h; it[n].fx = 1;
                it[n].src[0] = it[n].src[1] = 0;
                n++; lines += h;
            }
            put[nput].part = k; put[nput].x = x; put[nput].y = y; put[nput].h = h;
            put[nput].src = fx_spr + fx_cell_off[cell] / 2;
            nput++;
        }
    c->parts = n; c->puts = nput; c->lines = lines;
}

/* part number i of the chain, with its effects, for sprite s of the pair: its lines from o on */
static void write_part(const Chain *c, int i, int s, u32 *o)
{
    const FbItem *pt = &c->part[i];
    const FxPut *put = c->put, *end = put + c->puts;
    u32 *d = o;
    int k;
    if (pt->src[s]) {
        const u32 *src = (const u32 *)pt->src[s];
        for (k = pt->h * 4; k > 0; k--) *d++ = *src++;
    } else {                                /* effects only: the first one stored, the lines it misses cleared */
        for (; put < end && put->part != i; put++) ;
        if (put < end) {
            int a = put->y - pt->y, b = a + put->h;
            for (k = a * 4; k > 0; k--) *d++ = 0;
            d = o + b * 4;
            for (k = (pt->h - b) * 4; k > 0; k--) *d++ = 0;
            fx_store(o + a * 4, put->src + s * put->h * 2, put->h, put->x - pt->x);
            put++;
        } else
            for (k = pt->h * 4; k > 0; k--) *d++ = 0;
    }
    for (; put < end; put++)
        if (put->part == i) fx_or(o + (put->y - pt->y) * 4, put->src + s * put->h * 2, put->h, put->x - pt->x);
}

/* the chain's two sprites, its parts from top to bottom */
static void write_chain(const Chain *c)
{
    const FbItem *it = c->part;
    u8 order[CH_PARTS], t;
    int i, k, s, n = c->parts;
    for (i = 0; i < n; i++) order[i] = i;
    for (i = 1; i < n; i++)
        for (s = i; s > 0 && it[order[s]].y < it[order[s - 1]].y; s--) { t = order[s]; order[s] = order[s - 1]; order[s - 1] = t; }
    sp_chain = n;
    for (s = 0; n && s < 2; s++) {
        u16 *d = fb_chain[fb_buf][s];
        for (i = 0; i < n; i++) {
            const FbItem *pt = &it[order[i]];
            for (k = 0; k < 8; k++) d[k] = 0;
            sprite_ctl(d, pt->x, pt->y, pt->h, s);
            write_part(c, order[i], s, (u32 *)(d + 8));
            d += 8 + pt->h * 8;
        }
        for (i = 0; i < 8; i++) d[i] = 0;
    }
}

/* after_tick: a boss's arena is drawn meanwhile (draw_ahead). Its blits are queued as soon as it is known which fireballs
 * are bobs, so the blitter does them while the CPU goes on to her frame and the effects. */
static void sprites_build(int after_tick)
{
    int f = game.p.frame, left = game.p.facing < 0, fresh = 0;
    int show = game.mode == MODE_PLAY && !paused && game.p.visible && kaela_set >= 0;
    int cam = game.mode == MODE_PLAY && game.serial == shown_serial && !paused ? shake_cam() : game.cam_x;
    Chain c;
    c.parts = c.puts = c.lines = 0;
    sp_kaela = kaela_shown;
    if (show) fresh = kaela_find(f, left, &sp_kaela);
    place_kaela(&c, f, show, cam);
    place_fireballs(&c, cam);
    if (after_tick) draw_ahead();
    if (fresh) kaela_fill(sp_kaela, f, left);
    place_effects(&c, cam);
    write_chain(&c);
    sp_ready = 1;
}

/* the sprites built put on show: in the vertical blank */
static void sprites_show(void)
{
    int s;
    for (s = 0; s < 2; s++) {
        /* cut at the top, her control words go over the last line left out: that line is put back a frame later, as the
         * frame stays unpacked */
        static u16 kept[2][8];
        u16 *spr = sp_next[s].spr;
        int k;
        if (sp_over[s]) for (k = 0; k < 8; k++) sp_over[s][k] = kept[s][k];
        sp_over[s] = sp_next[s].cut ? spr : 0;
        if (sp_over[s]) for (k = 0; k < 8; k++) kept[s][k] = spr[k];
        if (spr) sprite_ctl(spr, sp_next[s].x, sp_next[s].y, sp_next[s].h, s);
        set_ptr(cl_spr + s * 4, spr ? spr : null_sprite);
        set_ptr(cl_spr + (2 + s) * 4, sp_chain ? fb_chain[fb_buf][s] : null_sprite);
    }
    kaela_shown = sp_kaela;
    fb_buf ^= 1;
    sp_ready = 0;
}

/* built after the last tick already (sp_ready), unless the screen has changed since */
static void update_sprites(int changed)
{
    if (changed || !sp_ready) sprites_build(0);
    sprites_show();
}
