/* Shots, launched and in flight: hers, the grunts' and the bosses' */

/* something a boss threw, on its way: it goes on until it meets something or leaves the arena, however long that takes
 * (never out in mid-air: she has to be able to trust what she sees) */
static int boss_shot(const Game *g, const Shot *s)
{
    return s->hostile && g->boss >= 0 && s->type <= SH_ORB && s->type != SH_BOLT;
}

static void spawn_shot(Game *g, int type, int x, int y, int vx, int vy, int hostile, int life, int payload)
{
    int i, n = 0;
    if (type == SH_GEM) {                   /* jewels leave room for the fight's shots */
        for (i = 0; i < MAX_SHOTS; i++) n += !g->s[i].active;
        if (n <= 7) return;
    }
    for (i = 0; i < MAX_SHOTS; i++) {
        Shot *s = &g->s[i];
        if (s->active) continue;
        s->active = 1; s->type = type; s->hostile = hostile;
        s->x = x << 4; s->y = y << 4; s->vx = vx; s->vy = vy;
        s->life = life; s->payload = payload;
        s->gravity = (type == SH_ROCK && (vy != 0 || vx == 0)) || type == SH_GEM ? T_GRAVITY : 0;   /* (a stone sent off level rolls along) */
        if (boss_shot(g, s)) {              /* slower than written (game.h) */
            if (s->gravity) { s->gravity = T_ARC_GRAVITY; s->vx = vx * T_ARC_SLOW / 64; s->vy = vy * T_ARC_SLOW / 64; }
            else { s->vx = vx * 3 / 4; s->vy = vy * 3 / 4; }
        }
        return;
    }
}

/* which picture (SF_*) a shot has in a boss's arena; -1 the small ones (projectiles.png, by type) */
int game_shot_frame(const Game *g, const Shot *s)
{
    int dx = s->vx < 0 ? -s->vx : s->vx, dy = s->vy < 0 ? -s->vy : s->vy, up = (L->h - FLOOR_ROWS) * TILE - SHOT_H - (s->y >> 4);
    if (g->boss < 0) return -1;
    switch (s->type) {
    case SH_FIRE: return s->hostile ? SF_FIRE : -1;
    case SH_ROCK: return s->gravity || !s->hostile ? SF_ROCK : SF_ROLL;
    case SH_WIND: return SF_WIND;
    case SH_BOLT: return SF_BOLT;
    case SH_SHARD:                          /* the way it flies, to the nearest eighth of a turn */
        if (dy * 5 < dx * 2) return SF_SHARD;
        if (dx * 5 < dy * 2) return s->vy > 0 ? SF_SHARD_FALL : SF_SHARD_RISE;
        return s->vy > 0 ? SF_SHARD_DOWN : SF_SHARD_UP;
    case SH_ORB: return s->hostile && dy == 0 && up <= 1 ? SF_ORB_LOW : SF_ORB;
    case SH_MARK: return (s->payload & ~MARK_AIMED) == SH_BOLT ? SF_MARK_SKY : SF_MARK;
    case SH_VINE:                           /* as long as it has risen */
        up = (s->payload - (s->y >> 4) + SHOT_VINE_STEP / 2) / SHOT_VINE_STEP;
        return SF_VINE + (up > 4 ? 4 : up);
    }
    return -1;
}

/* the bolt aimed at her comes down through the one who called it (the storm lord, the warlock): lured onto himself */
static void own_bolt(Game *g, Shot *s, int sx, int sy)
{
    Enemy *e = &g->e[g->boss];
    if ((e->boss != B_STORM && e->boss != B_WARLOCK) || e->state != ES_ALIVE || e->ai == BA_STUN || e->ai == BA_ROAR) return;
    if (!overlap(sx, sy, SHOT_W, SHOT_H, e->b.x >> 4, e->b.y >> 4, e->b.w, e->b.h)) return;
    s->payload = 0;
    e->hurt = 0;
    damage_enemy(g, g->boss, 3, 1);
    boss_stagger(g, e);
}

/* is the shot on her? */
static int on_player(const Game *g, const Shot *s)
{
    const Body *b = &g->p.b;
    return overlap(s->x >> 4, s->y >> 4, SHOT_W, SHOT_H, b->x >> 4, b->y >> 4, PLAYER_W, b->h);
}

/* a jewel: falls, bounces, lies a while for her to pick up */
static void gem_tick(Game *g, Shot *s)
{
    int col, row;
    s->vy += s->gravity;
    if (s->vy > T_MAX_FALL) s->vy = T_MAX_FALL;
    s->x += s->vx;
    col = ((s->x >> 4) + SHOT_W / 2) >> 4;
    if (coll_at(((s->x >> 4) + (s->vx > 0 ? SHOT_W : 0)) >> 4, ((s->y >> 4) + SHOT_H / 2) >> 4) == COLL_SOLID) {
        s->x -= s->vx; s->vx = -s->vx / 2;
    }
    s->y += s->vy;
    row = ((s->y >> 4) + SHOT_H) >> 4;
    if (s->vy > 0 && coll_at(col, row) != COLL_NONE && coll_at(col, row - 1) != COLL_SOLID) {
        s->y = ((row << 4) - SHOT_H) << 4;
        s->vy = s->vy > 40 ? -s->vy / 3 : 0;
        s->vx = s->vx / 2;
    }
    if (--s->life <= 0 || (s->y >> 4) > L->h * TILE) { s->active = 0; return; }
    if (on_player(g, s)) {
        s->active = 0;
        g->gold += s->payload;
        if (g->gold > MAX_GOLD) g->gold = MAX_GOLD;
        g->sfx |= 1 << SFX_PICKUP;
    }
}

/* a power is hers: a flash and a jolt, then its card straight away */
static void take_power(Game *g, const Shot *s)
{
    int x = (s->x >> 4) + SHOT_W / 2, y = (s->y >> 4) - (s->type == SH_BLADE ? ALTAR_SLOT : SHRINE_TOP);
    int card = game_pickup_card[s->type - SH_HEART];
    if (s->type == SH_BLADE) { g->has_fire = 1; g->serial++; }   /* (the front ends swap in her Fireblade frames) */
    else if (s->type == SH_SCROLL) g->has_dash = 1;
    else g->has_spin = 1;
    g->hitstop = 25; g->shake = 12;
    spawn_fx(g, FX_BURST, x, y - 20, 0, 0, 16);
    cinders(g, x, y, 0, 8);
    if (card >= 0) {                        /* play goes on after it, as it was */
        g->card_ret = g->stage; g->stage = card;
        g->mode = MODE_CARD; g->mode_timer = 0; g->hitstop = 0; g->shake = 0;
        g->serial++;
    }
}

/* a pickup: waits where it is for her */
static void pickup_tick(Game *g, Shot *s)
{
    int x = (s->x >> 4) + SHOT_W / 2, y, r;
    s->life = 2;
    if (s->type == SH_BLADE) {              /* the Fireblade in its altar: embers rise, flames lick it, its light pulses */
        y = (s->y >> 4) - ALTAR_SLOT;       /* where the blade goes into the stone */
        if ((g->tick & 3) == 0) {
            r = fx_rand(g);
            spawn_fx_r(g, FX_EMBER, x - 8 + (r & 15), y - ((r >> 4) & 15) * 2, -8, 15, -12, 15, 24);
        }
        if ((g->tick & 15) == 6) spawn_fx(g, FX_FLAME, x + ((g->tick & 16) ? 6 : -6), y - 2, 0, -8, 12);
        if ((g->tick & 63) == 0) spawn_fx(g, FX_BURST, x, y - 20, 0, 0, 14);
    } else if (s->type != SH_HEART) {       /* the scroll, the tome on its stone: their runes give off light */
        y = (s->y >> 4) - SHRINE_TOP;
        if ((g->tick & 7) == 0) {
            r = fx_rand(g);
            spawn_fx_r(g, s->type == SH_SCROLL ? FX_EMBER : FX_SPARK, x - 10 + (r & 15), y - ((r >> 4) & 7), -6, 13, -14, 7, 22);
        }
        if ((g->tick & 63) == 32) spawn_fx(g, s->type == SH_SCROLL ? FX_FLAME : FX_FROST, x, y - 6, 0, -10, 12);
    }
    if (g->p.state == PS_DEAD || !on_player(g, s)) return;
    s->active = 0;
    g->taken |= 1 << s->payload;
    g->sfx |= 1 << SFX_PICKUP;
    g->hitstop = 8;
    if (s->type == SH_HEART) {
        more_hearts(g);
        g->p.hp = g->max_hp;
    } else take_power(g, s);
}

/* the wave falls to the ground, then rolls along it, throwing up spray */
static void roll_wave(Game *g, Shot *s)
{
    int row = ((s->y >> 4) + SHOT_H) >> 4, col = ((s->x >> 4) + SHOT_W / 2) >> 4;
    if (s->vy >= 0 && coll_at(col, row) != COLL_NONE) { s->y = ((row << 4) - SHOT_H) << 4; s->vy = 0; }
    else s->vy += T_GRAVITY;
    if (!s->hostile && (s->life & 3) == 0)
        spawn_fx_r(g, FX_DROP, (s->x >> 4) + SHOT_W / 2 + sign_of(s->vx) * 4, (s->y >> 4) - 4,
                   s->vx / 2 - 8, 15, -40, 31, 14);
}

/* a mark's time is up: what it warned of comes (payload: SH_VINE or SH_BOLT, with MARK_AIMED or not) */
static void mark_bursts(Game *g, Shot *s)
{
    int x = s->x >> 4, y = s->y >> 4;
    s->active = 0;
    if ((s->payload & ~MARK_AIMED) == SH_VINE)      /* (an aimed one is a low root of the sweep; payload: where it comes out) */
        spawn_shot(g, SH_VINE, x, y, 0, -48, 1, s->payload & MARK_AIMED ? 11 : 18, y);
    else {
        spawn_shot(g, SH_BOLT, x, HUD_H, 0, 112, 1, 40, s->payload & MARK_AIMED);
        g->sfx |= 1 << SFX_THUNDER; g->shake = 6;
    }
}

/* has it come to a wall (a bolt: the ground)? What it does there. Returns 1 if it is gone. */
static int shot_lands(Game *g, Shot *s, int sx, int sy)
{
    int x = sx + SHOT_W / 2, y = sy + SHOT_H / 2;
    if (s->type == SH_VINE || (s->type == SH_BOLT && sy <= HUD_H + 32) || coll_at(x >> 4, y >> 4) != COLL_SOLID) return 0;
    if (s->type == SH_BOLT) {
        if (s->payload && g->boss >= 0 && g->e[g->boss].boss == B_STORM && g->e[g->boss].phase2) {
            /* an angry storm lord's bolt, not lured: it runs on along the ground both ways */
            spawn_shot(g, SH_ORB, sx - 4, (L->h - FLOOR_ROWS) * TILE - SHOT_H, -40, 0, 1, 70, 0);
            spawn_shot(g, SH_ORB, sx + 4, (L->h - FLOOR_ROWS) * TILE - SHOT_H, 40, 0, 1, 70, 0);
        }
    } else if (!s->hostile) {
        hit_gates(g, sx, sy, SHOT_W, SHOT_H, s->type == SH_FIRE ? GP_FIRE : s->type == SH_WATER ? GP_WATER : 0);
        if (s->type == SH_FIRE) { spawn_fx(g, FX_SPARK, x, y, 0, 0, 8); cinders(g, x, y, -sign_of(s->vx), 3); }
        else spawn_fx(g, s->type == SH_WATER ? FX_DROP : FX_FROST, x, sy, -sign_of(s->vx) * 16, -48, 12);
    } else if (g->boss >= 0) spawn_fx(g, FX_SPARK, x, y, 0, 0, 8);      /* it is seen to break */
    s->active = 0;
    return 1;
}

/* the wave rolls through, the charged ice shard flies through: each enemy is hit once. The wave stands tall (it hits
 * 24 px above its bob), sweeps grunts back and washes away shots. */
static void pierce_enemies(Game *g, Shot *s, int sx, int sy)
{
    int wave = s->type == SH_WATER, up = wave ? 24 : 0, j, n;
    for (j = 0; j < g->num_enemies; j++) {
        Enemy *e = &g->e[j];
        if (e->state != ES_ALIVE || (s->payload & (1 << j))) continue;
        if (!overlap(sx, sy - up, SHOT_W, SHOT_H + up, e->b.x >> 4, e->b.y >> 4, e->b.w, e->b.h)) continue;
        s->payload |= 1 << j;
        damage_enemy(g, j, wave ? 4 : 3, sign_of(s->vx));
        if (!wave) continue;
        for (n = 0; n < 4; n++) spawn_fx_r(g, FX_DROP, sx + SHOT_W / 2, sy, -32, 63, -48, 31, 16);
        if (e->type != ET_BOSS) e->b.vx = sign_of(s->vx) * T_KNOCK_X * 2;
    }
    if (!wave) return;
    for (j = 0; j < MAX_SHOTS; j++) {
        Shot *h = &g->s[j];
        if (h->active && h->hostile && h->type != SH_MARK
            && overlap(sx, sy - 8, SHOT_W, SHOT_H + 8, h->x >> 4, h->y >> 4, SHOT_W, SHOT_H)) h->active = 0;
    }
}

/* a fireball, or a boss's own shot struck back at him: it ends on the first enemy it meets */
static void strike_enemy(Game *g, Shot *s, int sx, int sy)
{
    int dir = sign_of(s->vx), j;
    for (j = 0; j < g->num_enemies; j++) {
        Enemy *e = &g->e[j];
        if (e->state != ES_ALIVE || !overlap(sx, sy, SHOT_W, SHOT_H, e->b.x >> 4, e->b.y >> 4, e->b.w, e->b.h)) continue;
        if (e->type == ET_BOSS && e->boss == B_WIND && e->ai != BA_TELE && e->ai != BA_ACT && e->ai != BA_STUN) {
            /* the Wind Harpy's wings beat her fire away: it only gets through while it winds up or strikes */
            spawn_fx(g, FX_FROST, sx + SHOT_W / 2, sy + SHOT_H / 2, -dir * 32, -24, 10);
            spawn_fx(g, FX_FROST, sx + SHOT_W / 2, sy + SHOT_H / 2, -dir * 32, 24, 10);
            g->sfx |= 1 << SFX_WIND_GUST;
        } else if (s->type == SH_FIRE) damage_enemy(g, j, 2, dir);
        else {                              /* his own stone or orb: it staggers him */
            damage_enemy(g, j, e->boss == B_ROCK ? e->max_hp / 8 : 4, dir);
            boss_stagger(g, e);
        }
        s->active = 0;
        return;
    }
}

static void shots_tick(Game *g)
{
    int i, sx, sy;
    const Player *p = &g->p;
    for (i = 0; i < MAX_SHOTS; i++) {
        Shot *s = &g->s[i];
        if (!s->active) continue;
        if (s->type == SH_GEM) { gem_tick(g, s); continue; }
        if (s->type >= SH_HEART) { pickup_tick(g, s); continue; }
        s->vy += s->gravity;
        s->x += s->vx; s->y += s->vy;
        s->life--;
        if (s->type == SH_WATER) roll_wave(g, s);
        if (s->type == SH_SPARK) {
            if (s->life <= 0) s->active = 0;
            continue;
        }
        if (s->type == SH_MARK) {
            if (s->life <= 0) mark_bursts(g, s);
            continue;
        }
        sx = s->x >> 4; sy = s->y >> 4;
        if ((s->life <= 0 && !boss_shot(g, s)) || sx < -16 || sx > L->w * TILE || sy > L->h * TILE || sy < -32) {
            s->active = 0; continue;
        }
        if (shot_lands(g, s, sx, sy)) continue;
        if (s->hostile) {
            if (s->type == SH_BOLT && s->payload && g->boss >= 0) own_bolt(g, s, sx, sy);
            if (on_player(g, s) && p->invuln == 0 && p->state != PS_ROLL && p->state != PS_DASH) {
                hurt_player(g, sx + SHOT_W / 2);
                g->sfx |= 1 << SFX_SHOT_HIT;
                s->active = 0;
            }
        } else if (s->type == SH_WATER || s->type == SH_ICE) pierce_enemies(g, s, sx, sy);
        else strike_enemy(g, s, sx, sy);
    }
}

/* a blow's edge meets shots coming at her: stones, knives, ice, orbs and fire burst on it (not lightning, roots or gusts) */
static void smash_shots(Game *g, int x, int y, int w, int h)
{
    int i;
    if (g->boss >= 0) { x -= SMASH_EASY; y -= SMASH_EASY; w += 2 * SMASH_EASY; h += 2 * SMASH_EASY; }
    for (i = 0; i < MAX_SHOTS; i++) {
        Shot *s = &g->s[i];
        int sx = s->x >> 4, sy = s->y >> 4;
        if (!s->active || !s->hostile || s->type == SH_MARK || s->type == SH_VINE || s->type == SH_BOLT
            || s->type == SH_WIND || s->type == SH_WATER) continue;
        if (!overlap(x, y, w, h, sx, sy, SHOT_W, SHOT_H)) continue;
        if (g->boss >= 0 && ((g->e[g->boss].boss == B_ROCK && s->type == SH_ROCK && s->gravity) || (g->e[g->boss].boss == B_WARLOCK && s->type == SH_ORB))) {
            /* the golem's flying stones and the warlock's orbs: struck cleanly they fly back at him */
            const Enemy *e = &g->e[g->boss];
            int dx = (e->b.x >> 4) + e->b.w / 2 - sx - SHOT_W / 2, dy = (e->b.y >> 4) + e->b.h / 2 - sy - SHOT_H / 2;
            int d = dx < 0 ? -dx : dx, d2 = dy < 0 ? -dy : dy;
            if (d2 > d) d = d2;
            if (d < 1) d = 1;
            s->hostile = 0; s->gravity = 0; s->life = 60;
            s->vx = dx * T_BAT_SPEED / d; s->vy = dy * T_BAT_SPEED / d;
            spawn_fx(g, FX_BURST, sx + SHOT_W / 2, sy + SHOT_H / 2, 0, 0, 8);
            g->sfx |= 1 << SFX_SLASH_HIT;
            if (g->hitstop < 4) g->hitstop = 4;
            continue;
        }
        s->active = 0;
        spawn_fx(g, FX_SPARK, sx + SHOT_W / 2, sy + SHOT_H / 2, 0, 0, 8);
        cinders(g, sx + SHOT_W / 2, sy + SHOT_H / 2, g->p.facing, 2);
        g->sfx |= 1 << SFX_SHOT_HIT;
        if (g->hitstop < 2) g->hitstop = 2;
    }
}
