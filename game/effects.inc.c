/* The small effects: sparks, embers, dust */

/* tools/art/fire/blade_points.py */
const signed char kaela_blade[] = {
    3, 28, 5, 29, 7, 30, 10, 32,
    4, 30, 8, 35, 12, 36, 16, 42,
    -5, 25, -7, 26, -13, 29, -17, 31,
    -3, 24, -4, 25, -5, 26, -8, 26,
    -7, 29, -6, 28, -4, 26, -3, 25,
    -4, 25, -7, 26, -10, 28, -16, 31,
    -3, 25, -4, 24, -5, 26, -8, 26,
    -2, 25, -4, 26, -4, 27, -5, 28,
    -18, 37, -13, 34, -10, 33, -9, 32,
    -8, 21, -9, 20, -9, 20, -8, 20,
    -10, -12, -6, -10, -1, -10, 5, -7,
    25, 26, 31, 24, 36, 22, 42, 23,
    41, 5, 45, 14, 39, 18, 31, 24,
    -9, 44, -5, 38, -3, 35, -2, 33,
    -20, 35, -16, 33, -13, 30, -8, 28,
    20, 4, 19, 3, 19, 3, 18, 3,
    46, 16, 41, 17, 36, 15, 32, 15,
    -8, -22, -4, -23, 0, -22, 7, -19,
    29, 1, 33, 16, 39, 28, 40, 36,
    29, 46, 37, 51, 41, 49, 43, 51,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    27, 47, 30, 47, 36, 49, 39, 50,
    29, 51, 32, 51, 36, 51, 40, 52,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -16, 52, -12, 47, -8, 44, -6, 43,
    32, 6, 37, 4, 35, 2, 36, 0,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -10, 37, -13, 40, -18, 43, -21, 45,
    -23, 45, -20, 44, -17, 41, -13, 36,
    -10, 25, -14, 27, -17, 30, -20, 33,
    -6, 38, -9, 40, -12, 44, -15, 48,
    9, -12, 19, -11, 27, -6, 31, 5,
    12, 50, 12, 46, 10, 42, 13, 37,
    -18, 26, -14, 32, -11, 28, -6, 29,
    -2, 37, 0, 36, 0, 34, 1, 34,
    13, 31, 12, 31, 12, 30, 10, 30,
    15, 41, 15, 40, 16, 40, 16, 38,
    5, 45, 6, 45, 6, 46, 8, 46
};

/* the effects' own random numbers, 0-255 (a 16-bit LCG: the same in GDScript) */
static int fx_rand(Game *g)
{
    g->fx_seed = (g->fx_seed * 25173 + 13849) & 0xffff;
    return g->fx_seed >> 8;
}

/* an effect at (x, y) px, its middle; the oldest makes way */
static void spawn_fx(Game *g, int type, int x, int y, int vx, int vy, int life)
{
    Effect *f = &g->fx[g->fx_next];
    g->fx_next = (g->fx_next + 1) & (MAX_FX - 1);
    f->type = type; f->life = life; f->t = 0;
    f->x = x << 4; f->y = y << 4; f->vx = vx; f->vy = vy;
}

/* one with a random push: vx + 0..rx, vy - 0..ry (rx, ry: 2^n - 1). (Random numbers are never drawn twice in one
 * expression: C leaves the order open, and GDScript must draw them in the same order.) */
static void spawn_fx_r(Game *g, int type, int x, int y, int vx, int rx, int vy, int ry, int life)
{
    int a = fx_rand(g) & rx;
    int b = fx_rand(g) & ry;
    spawn_fx(g, type, x, y, vx + a, vy - b, life);
}

/* n sparks of fire flung from (x, y) towards dir (0: all round), falling */
static void cinders(Game *g, int x, int y, int dir, int n)
{
    while (n-- > 0) {
        int vx = (fx_rand(g) & 31) + 8, vy = -(fx_rand(g) & 31) - 16;
        if (dir == 0 ? (fx_rand(g) & 1) : dir < 0) vx = -vx;
        spawn_fx(g, FX_CINDER, x, y, vx, vy, 12 + (fx_rand(g) & 7));
    }
}

/* an ember off the Fireblade: from one of the frame's points along it (kaela_blade) */
static void blade_ember(Game *g, int type, int vy)
{
    Player *p = &g->p;
    const signed char *pt = &kaela_blade[(p->frame * 4 + (fx_rand(g) & 3)) * 2];
    int x;
    if (pt[0] == -1 && pt[1] == -1) return;
    x = p->facing > 0 ? (p->b.x >> 4) + pt[0] : (p->b.x >> 4) + PLAYER_W - 1 - pt[0];
    spawn_fx_r(g, type, x, (p->b.y >> 4) + p->b.h - PLAYER_H + pt[1], -8, 15, vy, 0, 10 + (fx_rand(g) & 7));
}

static void fx_tick(Game *g)
{
    int i;
    for (i = 0; i < MAX_FX; i++) {
        Effect *f = &g->fx[i];
        if (f->life <= 0) continue;
        f->life--; f->t++;
        f->x += f->vx; f->y += f->vy;
        if (f->type == FX_EMBER || f->type == FX_FLAME) { f->vy -= 1; f->vx -= f->vx >> 3; }   /* rising, drifting */
        else if (f->type == FX_CINDER || f->type == FX_DROP) f->vy += 4;                      /* falling */
        else if (f->type == FX_FROST) { f->vx -= f->vx >> 2; f->vy -= f->vy >> 2; }           /* settling */
    }
}
