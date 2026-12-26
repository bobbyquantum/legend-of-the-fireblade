/* The orc warlord, and what every boss does alike */

/* on to the next thing he does (BA_*), from its start */
static void boss_turns(Enemy *e, int ai)
{
    e->ai = ai; e->ai_t = 0;
}

/* he winds up for a blow, and she is warned */
static void boss_warns(Game *g, Enemy *e)
{
    boss_turns(e, BA_TELE);
    e->b.vx = 0;
    g->sfx |= 1 << SFX_BOSS_TELEGRAPH;
}

/* his health is down far enough: he roars, and is fiercer from then on (BA_ROAR sends out phase 2's first blow) */
static void boss_rages(Game *g, Enemy *e)
{
    e->phase2 = 1;
    boss_turns(e, BA_ROAR);
    e->b.vx = 0;
    g->sfx |= 1 << SFX_BOSS_TELEGRAPH;
}

/* beaten: down, then lying still; one who flew falls */
static void boss_dies(Enemy *e)
{
    e->b.vx = 0;
    e->frame = e->timer > T_BOSS_DIE / 2 ? BF_DOWN : BF_DEAD;
    if (e->boss == B_SISTER) e->frame = e->timer > T_BOSS_DIE - 10 ? BF_HURT : BF_DOWN;     /* Neve slumps to the ground */
    fall(&e->b);
    move_y(&e->b);
}

/* he flinches from a blow, unless he is in the middle of his own */
static void boss_flinches(Enemy *e)
{
    if (e->hurt > T_BOSS_GUARD - T_BOSS_FLINCH && (e->ai == BA_MOVE || e->ai == BA_RECOVER)) e->frame = BF_HURT;
}

/* into the wall at full tilt: stunned */
static void boss_hits_wall(Game *g, Enemy *e, int shake)
{
    boss_turns(e, BA_STUN);
    g->shake = shake; g->sfx |= 1 << SFX_ROCK_SLAM;
}

/* stunned: stars go round his head */
static void stun_stars(Game *g, const Enemy *e)
{
    int k = (e->ai_t >> 3) & 7;
    if ((e->ai_t & 7) == 0)
        spawn_fx(g, FX_SPARK, mid_x(&e->b) + ring_x[k], (e->b.y >> 4) - 2 + (ring_y[k] >> 2), 0, 0, 12);
}

/* burning beams, or stones, come down from the roof round her */
static void things_fall(Game *g)
{
    int px = mid_x(&g->p.b);
    spawn_shot(g, SH_ROCK, px - 56, HUD_H + 8, 0, 0, 1, 90, 0);
    spawn_shot(g, SH_ROCK, px - SHOT_W / 2, HUD_H - 24, 0, 0, 1, 90, 0);
    spawn_shot(g, SH_ROCK, px + 44, HUD_H + 8, 0, 0, 1, 90, 0);
}

/* ---- the orc warlord ----
 * He stalks her; close up, an overhead cleave whose blow sends fire running along the ground; further off, a shoulder
 * charge (a wall stuns him: hit him then) or a leap that lands in a burst of fire both ways. Struck three times he
 * springs back and charges, however close she is. With half his health gone he roars (no blow hurts him meanwhile) and
 * fire bursts out of him both ways; after that he is quicker, his blows send fire both ways and the charge brings
 * burning beams down. */
enum { OA_CLEAVE, OA_CHARGE, OA_LEAP };
static const unsigned char orc_tele[2][3] = { { 44, 38, 28 }, { 36, 28, 22 } };   /* wind-up ticks, per phase (the axe held up long enough to read) */

/* fire running along the ground at his feet from x, its middle, one way or both */
static void ground_fire(Game *g, const Enemy *e, int x, int dir, int both)
{
    int y = (e->b.y >> 4) + e->b.h - SHOT_H;
    spawn_shot(g, SH_FIRE, x - SHOT_W / 2, y, dir * 40, 0, 1, 80, 0);
    if (both) spawn_shot(g, SH_FIRE, x - SHOT_W / 2, y, -dir * 40, 0, 1, 80, 0);
}

/* he stalks her (gap: px between them) till it's time for a blow */
static void orc_stalk(Game *g, Enemy *e, int gap, int dir)
{
    Body *b = &e->b;
    int ph = e->phase2;
    e->facing = dir;
    b->vx = gap > 8 ? dir * (ph ? 14 : 10) : 0;
    e->frame = b->vx ? BF_WALK0 + ((e->ai_t >> 3) & 3) : BF_WALK0;
    if ((gap >= 40 || e->ai_t < 16) && e->ai_t < (ph ? 40 : 64)) return;
    e->atk = e->struck >= 3 ? OA_CHARGE : gap < 56 ? OA_CLEAVE : (e->timer++ & 1) ? OA_LEAP : OA_CHARGE;
    if (e->atk == OA_CHARGE) e->struck = 0;
    boss_warns(g, e);
    /* a flash where the blow will come from: the axe above his head, or his shoulder */
    spawn_shot(g, SH_SPARK, mid_x(b) + e->facing * (b->w / 2) - SHOT_W / 2,
               (b->y >> 4) + (e->atk == OA_CHARGE ? 24 : -8), 0, 0, 0, 10, 0);
}

static void orc_wind_up(Game *g, Enemy *e, int gap, int dir)
{
    Body *b = &e->b;
    int ph = e->phase2;
    /* the charge's line is set as he crouches; close up, he springs back from her first */
    b->vx = e->atk == OA_CHARGE && e->ai_t <= 14 && gap < 72 ? -e->facing * 48 : 0;
    if (e->atk != OA_CHARGE) e->facing = dir;
    e->frame = e->atk == OA_CHARGE ? BF_WIND_B : BF_WIND_A;
    if (e->ai_t < orc_tele[ph][e->atk] + g->ease * T_EASE_TELE) return;
    boss_turns(e, BA_ACT);
    if (e->atk == OA_CHARGE) b->vx = e->facing * (ph ? 72 : 56);
    else if (e->atk == OA_LEAP) {
        b->vy = -104;
        b->vx = (mid_x(&g->p.b) - mid_x(b)) * 16 / 70;
        if (b->vx > 40) b->vx = 40;
        if (b->vx < -40) b->vx = -40;
    } else g->sfx |= 1 << SFX_SLASH;
}

/* the blow itself: a cleave, the charge or the leap */
static void orc_act(Game *g, Enemy *e)
{
    Body *b = &e->b;
    const Player *p = &g->p;
    int ph = e->phase2, x;
    if (e->atk == OA_CLEAVE) {
        e->frame = BF_HIT_A;
        if (e->ai_t == 1) {
            g->shake = 8; g->sfx |= 1 << SFX_ROCK_SLAM;
            ground_fire(g, e, mid_x(b) + e->facing * (b->w / 2 + 16), e->facing, ph);
        }
        if (e->ai_t <= 6) {                     /* the axe's hit box while the blow lands */
            x = e->facing > 0 ? (b->x >> 4) + b->w : (b->x >> 4) - 40;
            if (p->invuln == 0 && overlap(x, (b->y >> 4) - 16, 40, b->h + 16, p->b.x >> 4, p->b.y >> 4, PLAYER_W, p->b.h))
                hurt_player(g, mid_x(b));
        }
        if (e->ai_t >= (ph ? 18 : 26)) boss_turns(e, BA_RECOVER);
    } else if (e->atk == OA_CHARGE) {
        e->frame = BF_HIT_B;
        if (e->ai_t >= 70) boss_turns(e, BA_RECOVER);
    } else {
        e->frame = b->on_ground && e->ai_t > 4 ? BF_HIT_A : BF_WIND_A;
        if (e->ai_t > 4 && b->on_ground) {
            b->vx = 0; g->shake = 12; g->sfx |= 1 << SFX_ROCK_SLAM;
            ground_fire(g, e, mid_x(b), 1, 1);
            boss_turns(e, BA_RECOVER);
            if (!ph) e->ai_t = -8;
        } else if (e->ai_t >= 100) boss_turns(e, BA_RECOVER);
    }
}

static void orc_tick(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int dx = mid_x(&g->p.b) - mid_x(b), dir = sign_of(dx), gap = dx * dir - b->w / 2 - PLAYER_W / 2, blocked;
    if (e->state == ES_DYING) { boss_dies(e); return; }
    if (e->hurt > 0) e->hurt--;
    if (!e->phase2 && e->hp * 2 <= e->max_hp) boss_rages(g, e);
    e->ai_t++;
    switch (e->ai) {
    case BA_ROAR:
        e->frame = BF_ROAR;
        if (!e->phase2 && e->ai_t == 0) { g->shake = 16; g->sfx |= 1 << SFX_BOSS_TELEGRAPH; }
        if (e->phase2 && e->ai_t == 24) { ground_fire(g, e, mid_x(b), 1, 1); g->shake = 16; g->sfx |= 1 << SFX_FIRE_CAST; }
        if (e->ai_t >= T_BOSS_ROAR) boss_turns(e, BA_MOVE);
        break;
    case BA_MOVE: orc_stalk(g, e, gap, dir); break;
    case BA_TELE: orc_wind_up(g, e, gap, dir); break;
    case BA_ACT: orc_act(g, e); break;
    case BA_STUN:
        e->frame = BF_HURT;
        b->vx = 0;
        stun_stars(g, e);
        if (e->ai_t >= (e->phase2 ? 50 : 70)) boss_turns(e, BA_RECOVER);
        break;
    case BA_RECOVER:
        b->vx = toward_zero(b->vx, 8);
        e->frame = e->atk == OA_CLEAVE ? BF_HIT_A : BF_WALK0;
        if (e->ai_t >= (e->phase2 ? 16 : 28) + g->ease * T_EASE_REST) boss_turns(e, BA_MOVE);
        break;
    }
    boss_flinches(e);
    fall(b);
    blocked = move_x(b);
    move_y(b);
    if (blocked && e->ai == BA_ACT && e->atk == OA_CHARGE) {
        boss_hits_wall(g, e, 16);
        if (e->phase2) things_fall(g);
    }
}
