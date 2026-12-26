/* Tiles, gates, and moving a box among them */

static int coll_at(int tx, int ty)
{
    if (tx < 0 && !(edge_open & 1)) return COLL_SOLID;
    if (tx >= L->w && !(edge_open & 2)) return COLL_SOLID;
    if (tx < -1 || tx > L->w) return COLL_NONE;
    if (ty < 0) return ty >= -8 && (N[tx + 1] >> (-1 - ty)) & 1 ? COLL_SOLID : COLL_NONE;     /* the rooms above and below */
    if (ty >= L->h) return ty < L->h + 8 && (N[ROOM_W_MAX + 2 + tx + 1] >> (ty - L->h)) & 1 ? COLL_SOLID : COLL_NONE;
    if (tx < 0 || tx >= L->w) return COLL_NONE;                                               /* the ones beside it */
    return L->coll[R[ty * L->w + tx]];
}

/* 1 if no solid tile touches the box (px) */
static int box_free(int x, int y, int w, int h)
{
    int tx, ty;
    for (ty = y >> 4; ty <= (y + h - 1) >> 4; ty++)
        for (tx = x >> 4; tx <= (x + w - 1) >> 4; tx++)
            if (coll_at(tx, ty) == COLL_SOLID) return 0;
    return 1;
}

static void spawn_fx_r(Game *g, int type, int x, int y, int vx, int rx, int vy, int ry, int life);

/* Break open every tile of the gate each tile in the box belongs to, if `power` (GP_*) opens it.
 * Returns 1 if something broke. */
static int hit_gates(Game *g, int x, int y, int w, int h, int power)
{
    int i, j, t, need, hit = 0;
    for (i = 0; i < L->num_gates; i++) {
        int tx = L->gates[i * 3], ty = L->gates[i * 3 + 1], id = L->gates[i * 3 + 2];
        t = g->room[ty * L->w + tx];
        if (!t || !overlap(x, y, w, h, tx * TILE, ty * TILE, TILE, TILE)) continue;
        need = t == TILE_CRATE ? GP_SWORD | GP_DASH : t == TILE_THORN ? GP_FIRE | GP_DASH
             : t == TILE_CRACK ? GP_DASH : GP_WATER;
        if (!(power & need)) continue;
        g->gates[id >> 5] |= 1 << (id & 31);
        for (j = 0; j < L->num_gates; j++)
            if (L->gates[j * 3 + 2] == id) {    /* and it bursts: splinters, burning brambles, rubble, steam */
                int gx = L->gates[j * 3] * TILE + TILE / 2, gy = L->gates[j * 3 + 1] * TILE + TILE / 2;
                g->room[L->gates[j * 3 + 1] * L->w + L->gates[j * 3]] = 0;
                spawn_fx_r(g, t == TILE_THORN ? FX_FLAME : t == TILE_BARRIER ? FX_FROST : FX_CINDER,
                           gx, gy, -16, 31, -8, 31, 14);
            }
        g->sfx |= 1 << SFX_ROCK_SLAM;
        g->shake = 6;
        hit = 1;
        if (t == TILE_CRATE)                /* a jewel in the crate */
            spawn_shot(g, SH_GEM, tx * TILE + 2, ty * TILE, 0, -64, 0, T_GEM_LIFE, GEM_CRATE);
    }
    return hit;
}

/* Returns 1 if a wall stopped the body. */
static int move_x(Body *b)
{
    int l, r, t, bt, tx, ty;
    b->x += b->vx;
    l = b->x >> 4; r = l + b->w - 1;
    t = b->y >> 4; bt = t + b->h - 1;
    if (b->vx > 0) {
        tx = r >> 4;
        for (ty = t >> 4; ty <= bt >> 4; ty++)
            if (coll_at(tx, ty) == COLL_SOLID) {
                b->x = (tx * TILE - b->w) << 4; b->vx = 0; return 1;
            }
    } else if (b->vx < 0) {
        tx = l >> 4;
        for (ty = t >> 4; ty <= bt >> 4; ty++)
            if (coll_at(tx, ty) == COLL_SOLID) {
                b->x = ((tx + 1) * TILE) << 4; b->vx = 0; return 1;
            }
    }
    return 0;
}

static void move_y(Body *b)
{
    int l, r, t, bt, tx, ty, c, old_bottom;
    /* bottom edge rounds up, so a body resting on the floor with a
     * sub-pixel downward speed still touches it */
    old_bottom = ((b->y + 15) >> 4) + b->h - 1;
    b->y += b->vy;
    b->on_ground = 0;
    l = b->x >> 4; r = l + b->w - 1;
    t = b->y >> 4; bt = ((b->y + 15) >> 4) + b->h - 1;
    if (b->vy > 0) {
        ty = bt >> 4;
        for (tx = l >> 4; tx <= r >> 4; tx++) {
            c = coll_at(tx, ty);
            if (c == COLL_SOLID || (c == COLL_ONEWAY && old_bottom < ty * TILE)) {
                b->y = (ty * TILE - b->h) << 4; b->vy = 0; b->on_ground = 1; return;
            }
        }
    } else if (b->vy < 0) {
        ty = t >> 4;
        for (tx = l >> 4; tx <= r >> 4; tx++)
            if (coll_at(tx, ty) == COLL_SOLID) {
                b->y = ((ty + 1) * TILE) << 4; b->vy = 0; return;
            }
    }
}

/* the pull of the ground, up to the fastest fall */
static void fall(Body *b)
{
    b->vy += T_GRAVITY;
    if (b->vy > T_MAX_FALL) b->vy = T_MAX_FALL;
}

/* px, the middle of it */
static int mid_x(const Body *b)
{
    return (b->x >> 4) + b->w / 2;
}

static int overlap(int ax, int ay, int aw, int ah, int bx, int by, int bw, int bh)
{
    return ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah;
}

static int toward_zero(int v, int amount)
{
    if (v > amount) return v - amount;
    if (v < -amount) return v + amount;
    return 0;
}

static int sign_of(int v)
{
    return v < 0 ? -1 : 1;
}

static void clear_bytes(void *p, int n)
{
    char *z = (char *)p;
    int i;
    for (i = 0; i < n; i++) z[i] = 0;
}
