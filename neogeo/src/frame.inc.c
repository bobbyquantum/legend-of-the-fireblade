/* A frame of play.
 * `was` has everything's place at the tick before the last; a frame shows it `part`/256 of the way on to where it is now. */
static struct { short px, py, lx, ly, cam; struct { short x, y; } e[MAX_ENEMIES], s[MAX_SHOTS], f[MAX_FX]; } was;
static int part;
static short view_y = 32;                   /* the game's line at the top of the screen, 16-32 */

static void keep_places(void)
{
    int i;
    was.px = game.p.b.x; was.py = game.p.b.y + (game.p.b.h << 4); was.lx = game.p.ledge_x; was.ly = game.p.ledge_y;
    was.cam = game.cam_x;
    for (i = 0; i < game.num_enemies; i++) { was.e[i].x = game.e[i].b.x; was.e[i].y = game.e[i].b.y; }
    for (i = 0; i < MAX_SHOTS; i++) { was.s[i].x = game.s[i].x; was.s[i].y = game.s[i].y; }
    for (i = 0; i < MAX_FX; i++) { was.f[i].x = game.fx[i].x; was.f[i].y = game.fx[i].y; }
}

static int between(short a, int b)          /* (a jump of more than 32 px is one, not a move) */
{
    short d = b - a;
    if (d > 512 || d < -512) return b;
    return a + (short)(((long)d * (short)part) >> 8);
}

static int impact(void)                     /* while the action freezes: 1 on a kill or a boss hit, 2 when she is hurt */
{
    if (game.hitstop <= 0) return 0;
    if (game.p.state == PS_DEAD || (game.p.state == PS_HURT && game.p.invuln == T_INVULN)) return 2;
    return game.hitstop >= 3;
}

static void draw_shot(int i, int cam, int top)
{
    const Shot *s = &game.s[i];
    int x = (between(was.s[i].x, s->x) >> 4) - cam, y = (between(was.s[i].y, s->y) >> 4) - top, left = s->vx < 0, k;
    if (s->type == SH_FIRE && !s->hostile) { draw_frame(NSHEET_FIREBALL, (u16)((game.tick >> 1) + i) % 6, left, x, y); return; }
    if (s->type == SH_GEM && s->life < 100 && (s->life & 4)) return;       /* a jewel about to fade blinks */
    if (s->type == SH_WATER && !s->hostile) {           /* her water wave: three curls high and deep */
        int d = left ? -1 : 1;
        draw_frame(NSHEET_PROJECTILES, s->type, left, x - d * 12, y);
        draw_frame(NSHEET_PROJECTILES, s->type, left, x - d * 5, y - 13);
    }
    if (s->type == SH_BLADE || s->type == SH_SCROLL || s->type == SH_TOME) return;     /* (drawn in its shrine) */
    k = game_shot_frame(&game, s);                      /* a boss's: the big ones */
    if (k >= 0) k = shots_frame[(short)theme * NUM_SF + k];
    if (k >= 0) { draw_frame(shots_sheet[theme], k, left, x, y); return; }
    draw_frame(NSHEET_PROJECTILES, s->type, left, x, y);
}

COLD static void load_weather(void)         /* the strips' tiles, which never change */
{
    const NgSheet *sh = &ng_sheets[weather_sheet[theme]];
    int s, i, n;
    for (i = 0; i < NUM_WEATHER; i++) sp_y[SP_WEATHER + i] = 0;
    if (weather_sheet[theme] < 0) return;
    VRAMMOD = 1;
    for (s = 0; s < NUM_WEATHER / 4; s++) {
        const NgFrame *f = sh->f + (s & 1);
        const u16 *m = ng_map + f->map * 2;
        for (i = 0; i < f->w && i < 4; i++) {
            VRAMADDR = (SP_WEATHER + s * 4 + i) << 6;
            for (n = f->h; n; n--) { VRAMRW = *m++; VRAMRW = *m++ + (sh->pal << 8); }
        }
    }
}

static void draw_weather(int cam, int top)  /* the A1200's (update_weather), its time in 1/16 ticks */
{
    const Weather *w = &weather_cfg[theme];
    const NgFrame *f;
    u16 *sy = sp_y + SP_WEATHER, *sx = sp_x + SP_WEATHER;
    int yoff, t = (game.tick << 4) + (part >> 4);
    short n = w->strips, gap, base, lap, cx, s, sway = (t >> 5) & 31, i;
    if (weather_sheet[theme] < 0 || !n || !w->h) return;
    f = ng_sheets[weather_sheet[theme]].f;
    gap = (u16)240 / (u16)n;
    yoff = t * w->vy >> 8;
    base = yoff % 240; if (base < 0) base += 240;
    lap = (yoff - base) / 240;
    cx = ((t * w->vx >> 8) - (cam * w->rate >> 4)) % 384;
    if (cx < 0) cx += 384;
    for (s = 0; s < n; s++, base += gap) {
        const NgFrame *g = f + (s & 1);
        short x, y;
        u16 v;
        if (base >= 240) { base -= 240; lap++; }
        x = weather_hash[(s * 5 + lap * 3) & 63] + cx + ((short)(weather_sway[(sway + s * 7) & 31] * w->sway) >> 4);
        while (x >= 384) x -= 384;
        while (x < 0) x += 384;
        x += g->x - 64;
        y = base + 16 - top + g->y;
        v = y > -32 && y < 224 ? (u16)(496 - y) << 7 | g->h : 0;
        for (i = 0; i < 4; i++, x += 16) {
            *sy++ = i < g->w && x > -16 && x < 320 ? v : 0;
            *sx++ = (u16)x << 7;
        }
    }
}

static void draw_kaela(int cam16, int cam, int top)
{
    const Player *p = &game.p;
    int f = p->frame, left = p->facing < 0, x, y, sheet = NSHEET_KAELA0 + kaela_set;
    if (!p->visible) return;
    if (KF_CLIMB_FRAME(f)) {
        x = p->ledge_x - cam; y = p->ledge_y - top;
        if (left) x += KAELA_CLIMB_BOX_W - ng_sheets[sheet].box_w;      /* (mirrored about the ledge's corner) */
    } else {
        /* moving with the camera she stays still on the screen: her place is taken from it before rounding */
        if (p->b.x != was.px) x = (between(was.px, p->b.x) - cam16) >> 4;
        else x = (p->b.x >> 4) - cam;
        y = (between(was.py, p->b.y + (p->b.h << 4)) >> 4) - top;
    }
    draw_frame(sheet, f, left, x, y);
}

static void draw_objects(int cam16, int cam, int top)
{
    const Level *lv = &game_levels[game.level];
    int i, k, t = theme;
    if (lv->gate) draw_frame(NSHEET_DOOR0 + lv->gate - 1, 0, 0, lv->gate_x - cam, lv->gate_y - top);
    for (i = 0; i < lv->num_spawns; i++) {  /* the powers' shrines */
        const short *s = lv->spawns + i * 3;
        k = s[0] - PICKUP_KIND;
        if (k >= 0 && k < NPC_KIND - PICKUP_KIND && shrine_sheet[k & 3] >= 0) {
            const NgSheet *sh = &ng_sheets[shrine_sheet[k & 3]];
            int taken = (game.taken >> (k >> 2)) & 1;
            const NgFrame *f = sh->f;       /* (its foot on the floor, the middle on the pickup's) */
            draw_frame(shrine_sheet[k & 3], taken, 0, s[1] + SHOT_W / 2 - f->x - f->w * 8 - cam, s[2] + SHOT_H + 2 - f->y - f->h * 16 - top);
        }
    }
    for (i = 0; i < game.num_enemies; i++) {
        const Enemy *e = &game.e[i];
        int x, y, left = e->facing < 0;
        if (!e->visible) continue;
        x = (between(was.e[i].x, e->b.x) >> 4) - cam;
        if (x > 400 || x < -160) continue;
        y = (between(was.e[i].y, e->b.y) >> 4) - top;
        if (e->type == ET_NPC) {
            if (npc_sheet[t] >= 0) draw_frame(npc_sheet[t], e->boss * 2 + e->frame, left, x, y);
        } else if (e->type == ET_BOSS) {
            draw_frame(boss_sheet[e->boss], e->frame, left, x + e->parts * 2, y + e->parts * 4);
            for (k = 0; k < e->parts; k++) {    /* the golem's armour */
                int cx, cy;
                game_chunk_pos(e, k, &cx, &cy);
                draw_frame(rock_chunk_sheet, k, left, cx - (e->b.x >> 4) + x - 24, cy - (e->b.y >> 4) + y - 24);
            }
        } else draw_frame((e->type == ET_FLYER ? flyer_sheet : i & 1 ? walker_b_sheet : walker_a_sheet)[t], e->frame, left, x, y);
    }
    for (i = 0; i < MAX_SHOTS; i++) if (game.s[i].active && !game.s[i].hostile) draw_shot(i, cam, top);
    draw_kaela(cam16, cam, top);
    for (i = 0; i < MAX_FX; i++) {          /* the combat effects */
        const Effect *e = &game.fx[i];
        const short *c = fx_cells + e->type * 3;
        if (e->life <= 0) continue;
        k = c[0] + (e->type == FX_FLAME ? (u16)((game.tick >> 1) + i) % (u16)c[1] : (u16)(e->t * c[1]) / (u16)(e->t + e->life + 1));
        draw_frame(NSHEET_FX, k, 0, (between(was.f[i].x, e->x) >> 4) - cam, (between(was.f[i].y, e->y) >> 4) - top);
    }
    for (i = 0; i < MAX_SHOTS; i++) if (game.s[i].active && game.s[i].hostile) draw_shot(i, cam, top);
    draw_weather(cam, top);
}

static void render(void)
{
    int cam16 = between(was.cam << 4, game.cam_x << 4), cam = (cam16 + 15) >> 4, want, feet, k;
    if (game.shake > 0) {
        int max = game_levels[game.level].w * TILE - SCREEN_W;
        cam += (game.shake & 2) ? 2 : -2;
        if (cam > max) cam = max;
        if (cam < 0) cam = 0;
    }
    feet = (game.p.b.y >> 4) + game.p.b.h;
    want = game.credits ? 24 : feet >= 176 ? 32 : feet <= 112 ? 16 : 16 + ((feet - 112) >> 2);
    if (view_y != want && (blanks & 1)) view_y += view_y < want ? 1 : -1;
    k = impact();
    want_flash = k == 1; want_dark = k == 2;
    clear_gates();
    draw_backdrop(cam, view_y);
    LAP(1);
    draw_level(cam, view_y);
    LAP(2);
    begin_objs();
    draw_objects(cam16, cam, view_y);
}
