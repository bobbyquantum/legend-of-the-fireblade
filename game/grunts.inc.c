/* The walkers and flyers */

/* per region (theme_order): walker a, walker b, flyer */
static const signed char grunt_attacks[8 * 3] = {
    GK_HEAVY, GK_SWING, GK_DIVE,        /* village: orc axe (an overhead chop, or a quick swing), bat */
    GK_THROW, GK_SWING, GK_DIVE,        /* forest: bandit throws knives, sprout claws, hawk */
    GK_CHARGE, GK_CHARGE, GK_DIVE,      /* cave: beetle rushes with its horns, bat */
    GK_THROW, GK_HEAVY, GK_DIVE,        /* mountain: raider throws a spear, or thrusts it; hawk */
    GK_HEAVY, GK_SWING, GK_SPIT,        /* city: thug's club; spark spits lightning */
    GK_HEAVY, GK_SWING, GK_SPIT,        /* ice: frost guard's halberd; frost wisp spits ice */
    GK_CAST, GK_SWING, GK_SPIT,         /* keep: cultist casts, or slashes with the sickle; imp spits fire */
    GK_SWING, GK_SWING, GK_DIVE,
};
/* wind-up ticks, rest after, reach in px past its body (melee) or range (shots), per GK_* */
static const unsigned char gk_windup[7] = { 18, 22, 20, 20, 24, 18, 22 };    /* (never under 18: time to see it and dodge) */
static const unsigned char gk_rest[7]   = { 40, 50, 60, 70, 80, 50, 70 };
static const unsigned char gk_reach[7]  = { 22, 34, 12, 150, 170, 56, 150 };

static int grunt_kind(Enemy *e)
{
    return grunt_attacks[L->theme * 3 + (e->type == ET_FLYER ? 2 : e->atk)];
}

/* a grunt's frame: hurt, dying (two poses), its attack, else its walk or flap cycle (out of step with the others) */
static int grunt_frame(Game *g, Enemy *e, int rate)
{
    if (e->state == ES_DYING) return e->timer > T_ENEMY_DIE / 2 ? EF_DIE0 : EF_DIE1;
    if (e->hurt > 0) return EF_HURT;
    if (e->ai == GA_WINDUP) return EF_ATK0;
    if (e->ai == GA_STRIKE) return EF_ATK1;
    return EF_WALK0 + ((g->tick + e->home_x) / rate) % 6;
}

/* the moment the blow lands or the shot leaves */
static void grunt_strike(Game *g, Enemy *e, int k)
{
    Player *p = &g->p;
    int ex = (e->b.x >> 4) + e->b.w / 2, ey = (e->b.y >> 4) + e->b.h / 3;
    int px = (p->b.x >> 4) + PLAYER_W / 2, py = (p->b.y >> 4) + p->b.h - PLAYER_H / 2;
    int dx = px - ex, dy = py - ey, adx = dx < 0 ? -dx : dx, t;
    if (k == GK_THROW) {
        if (L->theme == 3)                  /* a spear, thrown high to come down on her */
            spawn_shot(g, SH_ROCK, ex - SHOT_W / 2, ey - 8, e->facing * 40, -48 - (adx >> 3), 1, 90, 0);
        else
            spawn_shot(g, SH_SHARD, ex - SHOT_W / 2, ey - 16, e->facing * 56, 0, 1, 90, 0);    /* at her head: ducks under */
        g->sfx |= 1 << SFX_SLASH;
    } else if (k == GK_CAST || k == GK_SPIT) {
        /* aimed: about 3 px a tick along the line to her head (as she stands: she can duck it) */
        if (k == GK_CAST) ey -= 14;
        else dy -= 14;
        t = adx > 16 ? adx : 16;
        t = dy * 48 / t;
        if (t > 40) t = 40;
        if (t < -40) t = -40;
        spawn_shot(g, L->theme == TH_ICE ? SH_ICE : L->theme == TH_KEEP ? SH_FIRE : SH_ORB, ex - SHOT_W / 2, ey,
                   e->facing * 48, t, 1, 100, 0);
        g->sfx |= 1 << (L->theme == TH_ICE ? SFX_ICE_CAST : SFX_FIRE_CAST);
    } else {
        g->sfx |= 1 << SFX_SLASH;
    }
}

/* in reach -> wind up (a flash where the blow will come from) -> strike -> rest; a blow cuts it short */
static void grunt_attack(Game *g, Enemy *e, int k, int in_reach)
{
    if (e->hurt > 0 || e->state != ES_ALIVE) {
        if (e->ai != GA_WALK) { e->ai = GA_WALK; e->ai_t = gk_rest[k] / 2; }
        return;
    }
    if (e->ai_t > 0) e->ai_t--;
    if (e->ai == GA_WALK) {
        if (in_reach && e->ai_t == 0) {
            e->ai = GA_WINDUP; e->ai_t = gk_windup[k];
            spawn_shot(g, SH_SPARK, (e->b.x >> 4) + e->b.w / 2 + e->facing * (e->b.w / 2) - SHOT_W / 2,
                       (e->b.y >> 4) + 2, 0, 0, 0, 8, 0);
        }
    } else if (e->ai_t == 0) {
        if (e->ai == GA_WINDUP) { e->ai = GA_STRIKE; e->ai_t = T_GRUNT_STRIKE; grunt_strike(g, e, k); }
        else { e->ai = GA_WALK; e->ai_t = gk_rest[k]; }
    }
}

/* its weapon's hit box while the blow lands (melee kinds): in front of its body, reach px long */
static void grunt_blow(Game *g, Enemy *e, int k)
{
    Player *p = &g->p;
    int bx, by = (e->b.y >> 4) + 4, bw = gk_reach[k], bh = e->b.h - 4;
    if (e->ai != GA_STRIKE || e->ai_t <= T_GRUNT_STRIKE - T_GRUNT_HIT) return;
    if (k != GK_SWING && k != GK_HEAVY && k != GK_CHARGE) return;   /* a diver hits with its body */
    bx = e->facing > 0 ? (e->b.x >> 4) + e->b.w : (e->b.x >> 4) - bw;
    if (k == GK_HEAVY) { by -= 12; bh += 12; }     /* an overhead blow: comes down from above too */
    if (p->invuln == 0 && overlap(bx, by, bw, bh, p->b.x >> 4, p->b.y >> 4, PLAYER_W, p->b.h))
        hurt_player(g, (e->b.x >> 4) + e->b.w / 2);
}

static void walker_tick(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int l, r, bt, tx, k = grunt_kind(e), reach = gk_reach[k];
    int dx = ((g->p.b.x >> 4) + PLAYER_W / 2) - ((b->x >> 4) + b->w / 2);
    int dy = ((g->p.b.y >> 4) + PLAYER_H) - ((b->y >> 4) + b->h);
    int front = dx * e->facing - b->w / 2;  /* px from its front edge to her middle */
    grunt_attack(g, e, k, b->on_ground && front > -8 && front < (k == GK_CHARGE ? 96 : reach + 12) && dy > -40 && dy < 24);
    if (e->hurt > 0) {
        e->hurt--;
        b->vx = toward_zero(b->vx, 3);
    } else if (e->state == ES_ALIVE) {
        if (e->ai == GA_WINDUP) b->vx = 0;
        else if (e->ai == GA_STRIKE) b->vx = k == GK_CHARGE ? e->facing * T_ENEMY_SPEED * 5
                                            : k == GK_THROW || k == GK_CAST ? 0 : e->facing * T_ENEMY_SPEED;
        else b->vx = e->facing * T_ENEMY_SPEED;
    } else {
        b->vx = 0;
    }
    fall(b);
    if (move_x(b) && e->hurt == 0 && e->ai == GA_WALK) e->facing = -e->facing;
    move_y(b);
    if (b->on_ground && e->hurt == 0 && e->state == ES_ALIVE) {
        l = b->x >> 4; r = l + b->w - 1; bt = (b->y >> 4) + b->h;
        tx = e->facing > 0 ? (r + 1) >> 4 : (l - 1) >> 4;
        if (coll_at(tx, bt >> 4) == COLL_NONE) {
            if (e->ai == GA_STRIKE) b->x -= b->vx;      /* stops at the edge rather than charging off */
            else e->facing = -e->facing;
        }
    }
    if ((b->y >> 4) > L->h * TILE) { e->state = ES_OFF; e->visible = 0; }
    grunt_blow(g, e, k);
    e->frame = grunt_frame(g, e, 6);
}

static void flyer_tick(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int k = grunt_kind(e), reach = gk_reach[k];
    int dx = (g->p.b.x >> 4) - (b->x >> 4);
    int dy = ((g->p.b.y >> 4) + PLAYER_H / 2) - ((b->y >> 4) + b->h / 2);
    grunt_attack(g, e, k, dx > -reach && dx < reach && dy > -48 && dy < (k == GK_SPIT ? 120 : 48)
                 && (k != GK_SPIT || dx * e->facing > 0));
    if (e->hurt > 0) {
        e->hurt--;
        b->vx = toward_zero(b->vx, 3);
    } else if (e->state == ES_ALIVE && e->ai == GA_WINDUP) {
        b->vx = 0;
    } else if (e->state == ES_ALIVE && e->ai == GA_STRIKE) {
        b->vx = k == GK_DIVE ? e->facing * 32 : 0;      /* a dive at her */
    } else if (e->state == ES_ALIVE && dx > -220 && dx < 220) {
        e->facing = sign_of(dx);
        /* a spitter keeps its distance */
        b->vx = k == GK_SPIT && dx > -64 && dx < 64 ? -e->facing * 6 : e->facing * 10;
    } else {
        b->vx = 0;
    }
    /* bob up and down around the home height; the dive comes down on her */
    if (e->state == ES_DYING) b->vy = 12;      /* a beaten flyer drops */
    else if (e->ai == GA_STRIKE && e->hurt == 0 && k == GK_DIVE) b->vy = dy > 4 ? 24 : dy < -4 ? -16 : 0;
    else if (e->ai == GA_WALK && e->ai_t > 0 && k == GK_DIVE && (b->y >> 4) > e->home_y) b->vy = -12;  /* back up */
    else b->vy = ((g->tick + e->home_x) & 32) ? 8 : -8;
    b->x += b->vx; b->y += b->vy;
    grunt_blow(g, e, k);
    e->frame = grunt_frame(g, e, 4);
}
