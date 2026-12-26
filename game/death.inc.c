/* Her death: the slow fall, the revive potion, lives */

/* back to the last checkpoint, briefly safe */
static void to_checkpoint(Game *g)
{
    load_level(g, g->check_level);
    g->p.b.x = g->check_x << 4; g->p.b.y = g->check_y << 4; g->p.top_y = g->check_y;
    g->p.invuln = 50;
    g->cam_x = g->check_x - SCREEN_W / 2;
    clamp_camera(g);
}

static int out_of_world(const Game *g) { return (g->p.b.y >> 4) > L->h * TILE; }

COLD static void start_dying(Game *g)
{
    Player *p = &g->p;
    if (p->state != PS_HURT && p->state != PS_LAND) {   /* (her last blow was still coming: nothing threw her back yet) */
        p->b.vx = -p->facing * T_HURT_BACK; p->b.vy = -48;
    }
    if (p->b.vy < 0) p->b.on_ground = 0;
    p->state = PS_DEAD; p->timer = 0; p->frame = KF_HURT;
    p->hp = 0; p->invuln = 0; p->visible = 1;
    g->dead_t = 0; g->ask = ASK_NONE; g->talk_t = 0;
    g->hitstop = T_DIE_STOP; g->shake = 14;
    g->sfx |= 1 << SFX_PLAYER_DIE;
}

COLD static void lose_life(Game *g)
{
    g->ask = ASK_NONE;
    g->deaths++;
    if (g->skill == SKILL_STORY && g->boss >= 0 && g->ease < MAX_EASE) g->ease++;
    if (!g->inf_lives && --g->lives < 0) {      /* no extra life left: game over */
        g->lives = 0;
        g->mode = MODE_OVER; g->mode_timer = 0; g->serial++;
        g->over_cur = game_over_has(g, OV_CONTINUE) ? OV_CONTINUE : OV_GIVE_UP;
        return;
    }
    to_checkpoint(g);
}

/* the potion: up from her knees where she fell; out of a pit, at the checkpoint. No life lost, no fall counted. */
COLD static void revive(Game *g)
{
    Player *p = &g->p;
    int x, y;
    g->ask = ASK_NONE; g->potion = 0;
    if (out_of_world(g)) to_checkpoint(g);
    else {
        p->state = PS_LAND; p->timer = 0; p->frame = KF_LAND_HARD;
        p->hp = g->max_hp; p->invuln = 100;
        p->top_y = p->b.y >> 4;
    }
    g->sfx |= 1 << SFX_PICKUP; g->shake = 10;
    x = (p->b.x >> 4) + PLAYER_W / 2; y = (p->b.y >> 4) + p->b.h;
    spawn_fx(g, FX_BURST, x, y - 24, 0, 0, 14);
    cinders(g, x, y, 0, 8);
}

COLD static void dead_tick(Game *g, int pressed)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int i, pit = out_of_world(g);
    if (g->ask) {                           /* everything waits for her answer */
        g->ask_t++;
        if (pressed & (IN_LEFT | IN_RIGHT | IN_UP | IN_DOWN)) {
            g->ask = g->ask == ASK_USE ? ASK_KEEP : ASK_USE;
            g->sfx |= 1 << SFX_CARD_ADVANCE;
        } else if (pressed & IN_ATTACK) {
            if (g->ask_t < T_ASK_WAIT) g->ask_t = 0;    /* still hammering away from the fight: not an answer */
            else if (g->ask == ASK_USE) revive(g);
            else lose_life(g);
        }
        return;
    }
    if (++p->timer % DIE_SLOW == 0) {
        fx_tick(g);
        for (i = 0; i < g->num_enemies; i++) enemy_tick(g, &g->e[i]);
        shots_tick(g);
        if (!pit) {
            edge_open = L->open;
            if (b->on_ground || b->x < 0 || (b->x >> 4) + PLAYER_W > L->w * TILE) b->vx = 0;
            fall(b);
            move_x(b);
            move_y(b);
            edge_open = 0;
            /* what she threw before she fell has felled him: the win is hers, she gets up */
            if (g->boss >= 0 && g->e[g->boss].state != ES_ALIVE) {
                p->hp = 1; p->state = PS_LAND; p->timer = 0; p->frame = KF_LAND_HARD; p->top_y = b->y >> 4;
                return;
            }
        }
    }
    if (pit || b->on_ground) g->dead_t++;
    if (!pit && g->dead_t) {
        p->frame = g->dead_t < T_DIE_KNEEL ? KF_LAND_HARD : KF_FALLEN;
        if (g->dead_t == T_DIE_KNEEL) { g->sfx |= 1 << SFX_LAND; g->shake = 4; }
    }
    i = pit ? T_DIE_PIT : T_DIE_DOWN;
    if ((pressed & IN_ATTACK) && g->dead_t >= (pit ? 0 : T_DIE_KNEEL) + T_DIE_SKIP) g->dead_t = i;
    if (g->dead_t < i && p->timer < T_DIE_MAX) return;
    if (g->potion) { g->ask = ASK_USE; g->ask_t = 0; }
    else lose_life(g);
}
