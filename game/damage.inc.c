/* Hearts, and blows given and taken */

/* a heart found: one more, or half of one but in Story (two halves make a heart; she is as strong with the half) */
COLD static void more_hearts(Game *g)
{
    g->carry = 0;                               /* (and it heals her) */
    if (g->half) g->half = 0;
    else if (g->max_hp < (g->skill == SKILL_STORY ? T_MAX_HP : HALF_MAX_HP)) { g->max_hp++; g->half = g->skill != SKILL_STORY; }
}

/* the hearts she would have in Story (the bosses are as sturdy in the other modes) */
COLD static int hearts_found(const Game *g)
{
    int n = g->skill == SKILL_STORY ? g->max_hp
          : T_START_HP + 2 * (g->max_hp - (g->skill == SKILL_OLD ? OLD_START_HP : T_START_HP)) - g->half;
    return n > T_MAX_HP ? T_MAX_HP : n;
}

/* a new game's way to play */
COLD static void set_skill(Game *g, int skill)
{
    g->skill = skill;
    g->ease = 0; g->half = 0; g->carry = 0; g->continues = OLD_CONTINUES;
    if (skill == SKILL_STORY) g->inf_lives = 1;
    if (skill == SKILL_OLD) g->max_hp = OLD_START_HP;
}

static void hurt_player(Game *g, int from_x)
{
    Player *p = &g->p;
    int px = p->b.x >> 4;
    if (p->state == PS_DEAD || p->invuln > 0 || g->safe > 0 || p->state == PS_ROLL || p->state == PS_DASH
        || (p->state == PS_RISE && p->timer < T_RISE_SAFE)) return;
    if (g->boss >= 0 && g->e[g->boss].state != ES_ALIVE) return;   /* the boss is beaten: nothing hurts now */
    p->hp--;
    /* the warlock (the last fight, when she has every heart) takes two (Story: till he has felled her once) */
    if (p->hp > 0 && !g->ease && g->boss >= 0 && g->e[g->boss].boss == B_WARLOCK) p->hp--;
    g->sfx |= 1 << SFX_PLAYER_HURT;
    g->hitstop = 4; g->shake = 8;
    p->invuln = T_INVULN;
    /* her last heart gone as her blow comes down on a boss: the blow still lands (if it fells him, she lives) */
    if (p->hp <= 0 && g->boss >= 0 && p->state == PS_SLASH && p->timer <= T_SLASH_OFF) return;
    if (p->state == PS_SPIN) p->facing = p->spin_face;   /* (knocked out of a spin, facing the way it began) */
    p->state = PS_HURT; p->timer = 0; p->hold = 0;
    p->b.vx = (px + PLAYER_W / 2 < from_x) ? -T_HURT_BACK : T_HURT_BACK;
    p->b.vy = -48;
}

/* what her blow does to a boss as he stands: 0 it does nothing; else dmg is what it takes off him. Stunned, any of
 * them takes half as much again. The golem's boulders take the edge off a blow, and so do a hovering boss's wings and
 * winds. Neve is a swordswoman too: while she circles she turns every blow aside (and answers it), and a blade that
 * meets her dash stops it dead. */
static int boss_open(Game *g, Enemy *e, int *dmg)
{
    Player *p = &g->p;
    int by_blade = p->state == PS_SLASH || p->state == PS_SPIN, ex = (e->b.x >> 4) + e->b.w / 2, px = (p->b.x >> 4) + PLAYER_W / 2;
    int away = px < ex ? -1 : 1, near = (px < ex ? ex - px : px - ex) < 72;
    if (e->ai == BA_STUN) { *dmg += (*dmg + 1) / 2; return 1; }
    e->struck++;                                /* (the orc, the storm lord, the warlock: they won't stand there and take it) */
    if ((e->parts > 0 && *dmg < 6) || (boss_flies[e->boss] && (e->ai == BA_MOVE || e->ai == BA_RECOVER || (e->boss == B_WIND && e->ai == BA_ACT && e->atk == PA_B)))) {
        *dmg = (*dmg + 1) / 2;
        return 1;
    }
    if (e->boss == B_SISTER && e->ai == BA_MOVE) {
        spawn_fx(g, FX_FROST, ex + away * 18, (e->b.y >> 4) + 20, away * 24, -24, 10);
        spawn_fx(g, FX_SPARK, ex + away * 18, (e->b.y >> 4) + 20, 0, 0, 8);
        g->sfx |= 1 << SFX_SHOT_HIT;
        if (by_blade && near) {                    /* steel on steel: she's pushed off, and the answer comes at once */
            p->b.vx = away * 32;
            if (g->hitstop < 3) g->hitstop = 3;
            e->ai_t = 100;
        }
        return 0;
    }
    if (e->boss == B_SISTER && e->ai == BA_ACT && e->atk == PA_A && by_blade && near) {
        p->b.vx = away * 32;
        boss_stagger(g, e);                     /* the clash */
    }
    return 1;
}

/* beaten: a grunt drops a jewel, a boss lies where he fell */
static void fell_enemy(Game *g, Enemy *e, int dir)
{
    int cx = mid_x(&e->b), cy = (e->b.y >> 4) + e->b.h / 2, j;
    e->state = ES_DYING;
    if (e->type == ET_BOSS) {
        e->timer = T_BOSS_DIE;
        g->sfx |= 1 << SFX_BOSS_DIE; g->hitstop = 12; g->shake = 24;
        for (j = 0; j < MAX_SHOTS; j++) if (g->s[j].hostile) g->s[j].active = 0;     /* his shots die with him */
        if (e->boss == B_SISTER) { g->p.invuln = 0; e->ai_t = 0; }                  /* Neve is beaten, not killed */
    } else {
        e->timer = T_ENEMY_DIE;
        g->sfx |= 1 << SFX_ENEMY_DIE; g->hitstop = 5;
        if (g->shake < 4) g->shake = 4;
        /* the jewel hops away from her blow */
        spawn_shot(g, SH_GEM, cx - SHOT_W / 2, cy - SHOT_H / 2, dir * 16, -72, 0, T_GEM_LIFE, 4 + L->theme);
        /* remembered: it stays dead a while if she comes back */
        g->gone_id[g->gone_next] = g->level * 64 + e->spawn + 1;
        g->gone_t[g->gone_next] = g->play_ticks;
        g->gone_next = (g->gone_next + 1) % MAX_GONE;
    }
    spawn_fx(g, FX_BURST, cx, cy, 0, 0, 10);
    cinders(g, cx, cy, 0, g->has_fire ? 5 : 2);
}

static void damage_enemy(Game *g, int i, int dmg, int dir)
{
    Enemy *e = &g->e[i];
    int is_boss = e->type == ET_BOSS;
    /* a burst of sparks on the side she struck from; with the Fireblade, burning cinders fly on (only looks) */
    int hx = mid_x(&e->b) - dir * (e->b.w / 4), hy = (e->b.y >> 4) + e->b.h / 3;
    spawn_fx(g, FX_SPARK, hx, hy, 0, 0, 8);
    if (g->has_fire) cinders(g, hx, hy, dir, dmg >= 4 ? 4 : 2);
    /* roaring, or struck a moment ago: blows glance off a boss */
    if (is_boss && (e->ai == BA_ROAR || e->hurt > 0 || !boss_open(g, e, &dmg))) return;
    e->hp -= dmg;
    e->hurt = is_boss ? T_BOSS_GUARD : T_ENEMY_HURT;
    /* the heavier the blow, the longer the action stops on it (a boss's fight keeps its own rhythm) */
    g->hitstop = is_boss ? 3 : 2 + (dmg >= 3) + (dmg >= 4);
    if (dmg >= 4 && g->shake < 4) g->shake = 4;
    g->sfx |= 1 << (is_boss ? SFX_BOSS_HIT : SFX_SLASH_HIT);
    if (!is_boss) {
        e->b.vx = dir * T_KNOCK_X;
        e->b.vy = e->type == ET_FLYER ? 0 : -T_KNOCK_Y;
    }
    if (e->hp <= 0) fell_enemy(g, e, dir);
}

/* the part of a blow that is the trader's sharpening, when it doesn't count: on a boss it bites only while he is stunned,
 * or she could stand and strike till he falls (Story: always) */
static int sharp_lost(const Game *g, const Enemy *e)
{
    return e->type == ET_BOSS && e->ai != BA_STUN && g->skill != SKILL_STORY ? g->blade : 0;
}

/* a boss knocked off his stride: he stands (or falls) stunned, and her blows bite deeper */
static void boss_stagger(Game *g, Enemy *e)
{
    if (e->state != ES_ALIVE || e->ai == BA_ROAR) return;
    e->ai = BA_STUN; e->ai_t = 0; e->b.vx = 0;
    if (g->shake < 14) g->shake = 14;
    g->sfx |= 1 << SFX_ROCK_SLAM;
    spawn_fx(g, FX_BURST, (e->b.x >> 4) + e->b.w / 2, (e->b.y >> 4) + e->b.h / 3, 0, 0, 12);
}
