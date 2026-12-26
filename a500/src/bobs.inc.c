/* Bobs: enemies, bosses and shots */

typedef struct { const u16 *gfx; short x, y; u8 words, h; } BobFrame;   /* gfx: h lines of 3 planes, then its mask */
typedef struct { const BobFrame *f; short n; } Sheet;                   /* n facing right, then n mirrored */
#define MAX_FRAMES 320
static BobFrame bob_frames[MAX_FRAMES];
static Sheet sheets[NUM_SHEETS];
static int frames_used;

static int view;                            /* the first word column on screen */
static int back = 0;                        /* the buffer being drawn */

static void draw_bob(const Sheet *sh, int frame, int flip, int x, int y)
{
    const BobFrame *f = sh->f + frame + (flip ? sh->n : 0);
    const u16 *g;
    int n, h, wx, sh_, skip = 0, cut, full;
    Blit *b;
    u8 *d;
    if (!sh->f || !f->words) return;
    x += f->x; y += f->y - HUD_H;
    h = f->h; full = f->words;
    g = f->gfx;
    if (y < 0) { g += (u16)(-y) * (u16)(full * 3); h += y; y = 0; }
    if (y + h > PF_H) h = PF_H - y;
    if (h <= 0) return;
    wx = x >> 4; sh_ = x & 15;
    n = full + (sh_ != 0);
    cut = view - 1 - wx;                    /* (the column before the first is never seen: the shift spills into it) */
    if (cut > 0) { skip = cut; n -= cut; wx += cut; }
    cut = wx + n - (view + 20);
    if (cut > 0) n -= cut;
    if (n <= 0) return;
    if (num_dirty[back] == MAX_DIRTY) return;
    d = pf_at(back, wx, y);
    add_dirty(back, d - pf[back], n, h);
    b = blit_new();
    b->con0 = sh_ << 12 | 0x0fca; b->con1 = sh_ << 12;
    /* the last word is only there for the shift; one cut short by the right edge must not shift its end into the next line */
    b->afwm = 0xffff; b->alwm = skip + n > full ? 0 : (u16)(0xffff << sh_);
    b->b = g + skip; b->a = g + skip + (u16)f->h * (u16)(full * 3);
    b->c = b->d = d;
    b->amod = b->bmod = (full - n) * 2;     /* (from a line's last word read to the next line's first, `skip` in) */
    b->cmod = b->dmod = PF_ROW - n * 2;
    b->size = (u16)(h * 3) << 6 | n;
    blit_add();
}

static int draw_cam;

static void draw_bobs(void)
{
    const Level *lv = &game_levels[game.level];
    int i, k, t = lv->theme;
    for (i = 0; i < lv->num_spawns; i++) {  /* the powers' shrines */
        const short *s = lv->spawns + i * 3;
        k = s[0] - PICKUP_KIND;
        if (k >= 0 && k < NPC_KIND - PICKUP_KIND && shrine_sheet[k & 3] >= 0) {
            const Sheet *sh = &sheets[shrine_sheet[k & 3]];
            int taken = (game.taken >> (k >> 2)) & 1;
            if (sh->f) draw_bob(sh, taken, 0, s[1] + SHOT_W / 2 - sh->f[0].x - sh->f[0].words * 8,
                                s[2] + SHOT_H + 2 - sh->f[0].y - sh->f[0].h);
        }
    }
    for (i = 0; i < game.num_enemies; i++) {
        const Enemy *e = &game.e[i];
        int x = e->b.x >> 4, y = e->b.y >> 4, left = e->facing < 0;
        if (!e->visible || x > draw_cam + SCREEN_W + 64 || x < draw_cam - 128) continue;
        if (e->type == ET_NPC) {
            if (npc_sheet[t] >= 0) draw_bob(&sheets[npc_sheet[t]], e->boss * 2 + e->frame, left, x, y);
        } else if (e->type == ET_BOSS) {
            int cx, cy;
            draw_bob(&sheets[boss_sheet[e->boss]], e->frame, left, x + e->parts * 2, y + e->parts * 4);
            for (k = 0; k < e->parts; k++) {    /* the golem's armour */
                game_chunk_pos(e, k, &cx, &cy);
                draw_bob(&sheets[rock_chunk_sheet], k, left, cx - 24, cy - 24);
            }
        } else
            draw_bob(&sheets[(e->type == ET_FLYER ? flyer_sheet : i & 1 ? walker_b_sheet : walker_a_sheet)[t]],
                     e->frame, left, x, y);
    }
    for (i = 0; i < MAX_SHOTS; i++) {
        const Shot *s = &game.s[i];
        const Sheet *sh = &sheets[SHEET_PROJECTILES];
        int x = s->x >> 4, y = s->y >> 4, left = s->vx < 0;
        if (!s->active || x > draw_cam + SCREEN_W || x < draw_cam - 48) continue;
        if (s->type == SH_FIRE && !s->hostile) {        /* Kaela's fireball: its middle is 31 px along */
            draw_bob(&sheets[SHEET_FIREBALL], (u16)((game.tick >> 1) + i) % 6, left, x + 6 - (left ? 40 - 1 - 31 : 31), y + 6 - 10);
            continue;
        }
        if (s->type == SH_GEM && s->life < 100 && (s->life & 4)) continue;
        if (s->type == SH_WATER && !s->hostile) {
            int d = left ? -1 : 1;
            draw_bob(sh, s->type, left, x - d * 12, y);
            draw_bob(sh, s->type, left, x - d * 5, y - 13);
        }
        if (s->type == SH_BLADE || s->type == SH_SCROLL || s->type == SH_TOME) continue;
        k = game_shot_frame(&game, s);      /* a boss's: the big ones */
        if (k >= 0) k = shots_frame[game_levels[game.level].theme * NUM_SF + k];
        if (k >= 0) draw_bob(&sheets[shots_sheet[game_levels[game.level].theme]], k, left, x, y);
        else draw_bob(sh, s->type, left, x, y);
    }
    for (i = 0, k = game.boss >= 0 ? 4 : 6; i < MAX_FX && k; i++) {     /* the combat effects, a few at a time */
        const Effect *e = &game.fx[i];
        const short *c = fx_cells + e->type * 3;
        int cell, x = (e->x >> 4) - 16, y = (e->y >> 4) - c[2] / 2;
        if (e->life <= 0 || x > draw_cam + SCREEN_W || x < draw_cam - 32) continue;
        cell = c[0] + (e->type == FX_FLAME ? (u16)((game.tick >> 1) + i) % (u16)c[1]
                                           : (u16)(e->t * c[1]) / (u16)(e->t + e->life + 1));
        draw_bob(&sheets[SHEET_FX], cell, 0, x, y);
        k--;
    }
}
