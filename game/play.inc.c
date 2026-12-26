/* A tick of play */

COLD static void go_back(Game *g);

/* out of hearts, or out of the world? Returns 1 if the tick ends there: a heart lost to a fall, or she is dying */
static int check_death(Game *g)
{
    Player *p = &g->p;
    int fell = out_of_world(g), hearts, magic;
    if (p->hp > 0 && !fell) return 0;
    if (p->hp <= 0 && g->boss >= 0 && !fell) {
        if (g->e[g->boss].state != ES_ALIVE) { p->hp = 1; return 0; }           /* felled together: the win is hers */
        if (p->state == PS_SLASH && p->timer <= T_SLASH_OFF) return 0;          /* her last blow is still coming */
    }
    if (p->hp > 1 && g->boss < 0) {         /* a fall costs a heart, not a life, while she has one to spare */
        hearts = p->hp - 1; magic = g->magic;
        g->sfx |= 1 << SFX_PLAYER_HURT; g->shake = 10;
        to_checkpoint(g);
        p->hp = hearts; g->magic = magic;
    } else start_dying(g);
    return 1;
}

/* a checkpoint every 16 tiles she travels, or a new room, on solid ground under both feet */
static void save_checkpoint(Game *g)
{
    const Player *p = &g->p;
    int px = p->b.x >> 4, py = p->b.y >> 4, row = (py + PLAYER_H) >> 4;
    if (g->boss >= 0 || !p->b.on_ground || p->state != PS_NORMAL || p->b.h != PLAYER_H) return;
    if (g->level == g->check_level && px < g->check_x + 256 && px > g->check_x - 256) return;
    if (coll_at(px >> 4, row) == COLL_SOLID && coll_at((px + PLAYER_W - 1) >> 4, row) == COLL_SOLID
        && coll_at((px - 16) >> 4, row) == COLL_SOLID && coll_at((px + PLAYER_W + 15) >> 4, row) == COLL_SOLID) {
        g->check_x = px; g->check_y = py; g->check_level = g->level;
    }
}

/* is the level over? At its way out, or in an arena a while after the boss is gone (with Neve, once they have met) */
static int level_done(Game *g)
{
    const Enemy *e;
    if (L->exit_x > 0) return (g->p.b.x >> 4) >= L->exit_x;
    if (g->boss < 0) return 0;
    e = &g->e[g->boss];
    if (e->state == ES_DYING && e->boss == B_SISTER) return g->clear_t >= T_NEVE_STAY || e->ai_t >= 400;
    return e->state == ES_OFF && ++g->clear_t >= T_CLEAR_WAIT;
}

/* the camera follows with look-ahead, eased by 1/8 per frame; the look-ahead swings over gently when she turns */
static void follow_camera(Game *g)
{
    const Player *p = &g->p;
    int look = (p->state == PS_SPIN ? p->spin_face : p->facing) * CAM_LOOK;
    int turn = p->b.vx > 8 || p->b.vx < -8 ? CAM_TURN : CAM_TURN / 2;
    if (g->cam_look < look) g->cam_look = g->cam_look + turn < look ? g->cam_look + turn : look;
    else if (g->cam_look > look) g->cam_look = g->cam_look - turn > look ? g->cam_look - turn : look;
    g->cam_x += (mid_x(&p->b) - SCREEN_W / 2 + g->cam_look - g->cam_x) >> 3;
    clamp_camera(g);
}

static void play_tick(Game *g, int input, int pressed)
{
    int i;
    g->play_ticks++;
    if (g->shake > 0) g->shake--;
    if (g->safe > 0) g->safe--;
    /* impact freeze: presses made during it are kept for after (a combo's next blow, a motion's fire) */
    if (g->hitstop > 0) { g->hitstop--; g->stop_press |= pressed; return; }
    pressed |= g->stop_press; g->stop_press = 0;
    if (g->p.state == PS_DEAD) { dead_tick(g, pressed); return; }
    fx_tick(g);
    if (g->boss >= 0 && g->e[g->boss].state == ES_DYING && g->e[g->boss].boss == B_SISTER
        && g->e[g->boss].timer <= T_BOSS_DIE - T_NEVE_WALK) {
        input = neve_walk(g, &g->e[g->boss]); pressed = 0;
    }
    if (g->talk_t > 0) g->talk_t--;
    if ((pressed & IN_ATTACK) && !g->credits && near_npc(g) >= 0) {   /* fire beside a villager: words, not a blow */
        talk_to(g, &g->e[near_npc(g)]);
        pressed &= ~IN_ATTACK; input &= ~IN_ATTACK;
        if (g->mode != MODE_PLAY) return;
    }
    player_tick(g, input, pressed);
    for (i = 0; i < g->num_enemies; i++) {
        /* in the credits they wait in the wings till the screen gets to them, or for their cue */
        if (g->credits && (g->e[i].b.x >> 4) > g->cam_x + SCREEN_W + 16 && g->credits_t < game_credits[g->credits - 1].cue) continue;
        enemy_tick(g, &g->e[i]);
    }
    shots_tick(g);
    /* near a boss gate: the ground shakes, something roars beyond it */
    if (L->gate == GATE_BOSS && !g->warned && (g->p.b.x >> 4) + PLAYER_W >= L->gate_x - 128) {
        g->warned = 1; g->shake = 20; g->sfx |= 1 << SFX_ROCK_SLAM;
    }
    if (g->credits) {                       /* no way out, no falling: only the show (credits_tick moves the camera) */
        if (g->p.hp < 2) g->p.hp = 2;
        return;
    }
    if (change_room(g) || check_death(g)) return;
    save_checkpoint(g);
    if (level_done(g)) {
        /* Old School: on with the hearts she has left; only a boss beaten, a village, a heart or a new life heals her */
        if (g->skill == SKILL_OLD && g->boss < 0) g->carry = g->p.hp;
        if (g->ret_stage) go_back(g);       /* a village she came back to shop in */
        else enter_stage(g, g->stage + 1);
        return;
    }
    follow_camera(g);
}
