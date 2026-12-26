/* Entering a level, and walking from room to room */

/* was the grunt of room `index`'s spawn n killed less than T_RESPAWN ticks of play ago? */
static int recently_gone(Game *g, int index, int n)
{
    int k, id = index * 64 + n + 1;
    for (k = 0; k < MAX_GONE; k++)
        if (g->gone_id[k] == id && g->play_ticks - g->gone_t[k] < T_RESPAWN) return 1;
    return 0;
}

/* The rooms that meet this one above and below, a few rows into them: she reaches past the edge before the screen flips,
 * and must not get into their walls, nor take a wall that goes on up there for a ledge. */
#define NEAR_ROWS 6
COLD static void load_near(Game *g)
{
    int i, j, n;
    clear_bytes(g->above, sizeof(g->above));
    clear_bytes(g->below, sizeof(g->below));
    if (L->area == 0) return;
    for (i = 0; i < game_num_levels; i++) {
        const Level *lv = &game_levels[i];
        const unsigned char *s = lv->tiles;
        int dx = (lv->ox - L->ox) / TILE + 1, dy = (lv->oy - L->oy) / TILE, up = dy < 0, x = 0, y, row, end;
        unsigned char *out = up ? g->above : g->below;
        if (lv->area != L->area || dy == 0 || dy <= -2 * (L->h - 1) || dy >= 2 * (L->h - 1)
            || dx >= L->w + 2 || dx + lv->w <= 0) continue;
        if (!(lv->open & 1) && dx > 0) out[dx - 1] = 255;                       /* a side of it that leads nowhere is a wall */
        if (!(lv->open & 2) && dx + lv->w < L->w + 2) out[dx + lv->w] = 255;
        /* rows row..end-1 of it: the first is the furthest out above, the nearest below */
        row = up ? -NEAR_ROWS - dy : L->h - dy;
        end = row + NEAR_ROWS;
        for (y = 0; y < end; s += 2) {
            for (n = s[0]; n > 0; ) {
                int len = lv->w - x < n ? lv->w - x : n;        /* the run's part in this row */
                if (y >= row && y < end && lv->coll[s[1]] == COLL_SOLID)
                    for (j = 0; j < len; j++)
                        if (x + j + dx >= 0 && x + j + dx < L->w + 2)
                            out[x + j + dx] |= 1 << (up ? end - 1 - y : y - row);
                n -= len; x += len;
                if (x == lv->w) { x = 0; y++; }
            }
        }
        for (n = 0; n < lv->num_gates; n++) {                   /* its gates already broken */
            int id = lv->gates[n * 3 + 2];
            x = lv->gates[n * 3] + dx; y = lv->gates[n * 3 + 1];
            if ((g->gates[id >> 5] & (1 << (id & 31))) && x >= 0 && x < L->w + 2 && y >= row && y < end)
                out[x] &= ~(1 << (up ? end - 1 - y : y - row));
        }
    }
}

/* Enter room `index`: its tiles (with the gates already broken), its enemies and pickups. Kaela is left as she is. */
static void load_room(Game *g, int index)
{
    int i, n, kind;
    const Level *lv = &game_levels[index];
    const unsigned char *s = lv->tiles;
    L = lv; R = g->room; N = g->above;
    g->level = index;
    g->seen[index >> 5] |= 1u << (index & 31);
    for (i = 0; i < lv->w * lv->h; s += 2)          /* the tiles are kept as (count, tile) runs */
        for (n = s[0]; n > 0; n--) g->room[i++] = s[1];
    for (i = 0; i < lv->num_gates; i++) {
        int id = lv->gates[i * 3 + 2];
        if (g->gates[id >> 5] & (1 << (id & 31))) g->room[lv->gates[i * 3 + 1] * lv->w + lv->gates[i * 3]] = 0;
    }
    load_near(g);
    clear_bytes(g->e, sizeof(g->e));
    clear_bytes(g->s, sizeof(g->s));
    clear_bytes(g->fx, sizeof(g->fx));
    g->boss = -1; g->clear_t = 0;
    g->num_enemies = 0;
    for (n = 0; n < lv->num_spawns; n++) {
        Enemy *e;
        kind = lv->spawns[n * 3];
        if (kind >= PICKUP_KIND && kind < NPC_KIND) {
            int id = (kind - PICKUP_KIND) >> 2;
            if (!(g->taken & (1 << id)))
                spawn_shot(g, SH_HEART + ((kind - PICKUP_KIND) & 3), lv->spawns[n * 3 + 1], lv->spawns[n * 3 + 2], 0, 0, 0, 2, id);
            continue;
        }
        if (g->num_enemies >= MAX_ENEMIES) continue;
        i = g->num_enemies++;
        e = &g->e[i];
        e->b.x = lv->spawns[n * 3 + 1] << 4; e->b.y = lv->spawns[n * 3 + 2] << 4;
        e->state = ES_ALIVE; e->facing = -1; e->visible = 1;
        e->ai = GA_WALK; e->ai_t = 0; e->atk = i & 1;    /* a grunt's slot: which walker it is (the front ends draw by it) */
        e->spawn = n;
        if (kind < BOSS_KIND && recently_gone(g, index, n)) { e->state = ES_OFF; e->visible = 0; }   /* killed a moment ago */
        if (kind >= NPC_KIND) {                   /* a villager */
            e->type = ET_NPC; e->state = ES_NPC; e->boss = kind - NPC_KIND; e->b.w = NPC_W; e->b.h = NPC_H; e->hp = 1;
        } else if (kind == 0) {
            e->type = ET_WALKER; e->b.w = ENEMY_W; e->b.h = ENEMY_H;
            e->hp = 3 + (lv->theme * 2 + 1) / 3;
        } else if (kind == 1) {
            e->type = ET_FLYER; e->b.w = FLYER_W; e->b.h = FLYER_H;
            e->hp = 2 + (lv->theme * 2 + 1) / 3;
        } else {
            e->type = ET_BOSS; e->boss = kind - BOSS_KIND; e->b.w = boss_w[e->boss]; e->b.h = boss_h[e->boss];
            if (e->boss == B_ROCK) {            /* the golem comes in armoured: bigger by his boulders */
                e->parts = GOLEM_PARTS; e->b.w += 4 * GOLEM_PARTS; e->b.h += 4 * GOLEM_PARTS;
            }
            e->b.y += (BOSS_H - e->b.h) << 4;
            /* bosses are tuned for 6 hearts: with more he is sturdier (+1/12 a heart), with fewer frailer */
            e->hp = boss_hp[e->boss] * (hearts_found(g) + T_BOSS_HP_ADD) / 12;
            if (g->ease_level != index) { g->ease_level = index; g->ease = 0; }
            e->hp = e->hp * (8 - g->ease) / 8;
            e->ai = BA_ROAR; e->ai_t = T_BOSS_ROAR - T_BOSS_INTRO; e->atk = 0;   /* he comes on roaring */
            g->boss = i;
        }
        e->max_hp = e->hp;
        e->home_x = e->b.x >> 4; e->home_y = e->b.y >> 4;
        if (e->type == ET_BOSS && boss_flies[e->boss]) { e->home_y = HUD_H + (e->boss == B_WIND ? 24 : 36); e->b.y = e->home_y << 4; }
        if (e->type == ET_BOSS && e->boss == B_WARLOCK) { e->home_y = (lv->h - FLOOR_ROWS) * TILE - e->b.h - 8; e->b.y = e->home_y << 4; }
    }
    g->serial++;
}

/* the view stays inside the room */
static void clamp_camera(Game *g)
{
    int max_cam = L->w * TILE - SCREEN_W;
    if (g->cam_x > max_cam) g->cam_x = max_cam;
    if (g->cam_x < 0) g->cam_x = 0;
}

/* Start room `index` afresh: Kaela at its start, healed. */
COLD static void load_level(Game *g, int index)
{
    const Level *lv = &game_levels[index];
    clear_bytes(&g->p, sizeof(Player));
    g->p.b.x = lv->player_x << 4; g->p.b.y = lv->player_y << 4;
    g->p.b.w = PLAYER_W; g->p.b.h = PLAYER_H;
    g->p.facing = 1; g->p.hp = g->max_hp; g->p.visible = 1;
    g->p.top_y = lv->player_y;
    g->magic = T_MAGIC_MAX; g->magic_t = 0;
    load_room(g, index);
    g->cam_x = 0; g->cam_look = 0;
}

/* The room of this area that holds world point (wx, wy), or -1 */
static int find_room(int wx, int wy)
{
    int i;
    for (i = 0; i < game_num_levels; i++) {
        const Level *lv = &game_levels[i];
        if (lv->area != L->area || i == (int)(L - game_levels)) continue;
        if (wx >= lv->ox && wx < lv->ox + lv->w * TILE && wy >= lv->oy && wy < lv->oy + VIEW_H) return i;
    }
    return -1;
}

/* Kaela has stepped out of the room: on into the next one, the screen flips. Returns 1 if she did. */
static int change_room(Game *g)
{
    Player *p = &g->p;
    const Level *old = L;
    int cx = (p->b.x >> 4) + PLAYER_W / 2, cy = (p->b.y >> 4) + p->b.h / 2, to, dx, dy;
    if (L->area == 0) return 0;
    if (cx >= 0 && cx < L->w * TILE && cy >= HUD_H && cy < SCREEN_H) return 0;
    to = find_room(L->ox + cx, L->oy + cy - HUD_H);
    if (to < 0) return 0;
    load_room(g, to);
    dx = old->ox - L->ox; dy = old->oy - L->oy;
    p->b.x += dx << 4; p->b.y += dy << 4;
    p->top_y += dy; p->ledge_x += dx; p->ledge_y += dy;
    g->cam_x += dx;
    /* a fair flip: a jump up into the room above carries her well up into it, and she gets a moment to look */
    if (dy > 0 && p->b.vy < 0 && p->state != PS_HURT) {
        if (p->b.vy > -T_FLIP_LIFT) p->b.vy = -T_FLIP_LIFT;
        g->lift = 1;
    }
    g->safe = T_FLIP_SAFE;
    clamp_camera(g);
    return 1;
}
