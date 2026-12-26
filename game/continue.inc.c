/* Continuing after a game over, and going back to a village */

/* a continue starts the level again: from its second half if she got that far (the village stop is behind her),
 * and a boss is fought again from the level before his arena */
COLD static int continue_stage(int stage)
{
    for (; stage > 0; stage--) {
        const Stage *st = &game_stages[stage];
        const Level *lv;
        int n, arena = 0;
        if (st->kind != STAGE_LEVEL) continue;
        lv = &game_levels[st->level];
        for (n = 0; n < lv->num_spawns; n++)
            if (lv->spawns[n * 3] >= BOSS_KIND && lv->spawns[n * 3] < PICKUP_KIND) arena = 1;
        if (!arena) return stage;
    }
    return 0;
}

/* the stage she would come back to from a village: where she is, or after a game over the continue */
static int back_stage(const Game *g)
{
    return g->mode == MODE_OVER ? continue_stage(g->stage) : g->stage;
}

COLD int game_village(const Game *g)
{
    int s, from;
    if ((g->mode != MODE_PLAY && g->mode != MODE_OVER) || g->credits || g->demo || g->skill == SKILL_OLD) return -1;
    if (g->mode == MODE_PLAY && g->p.state == PS_DEAD) return -1;       /* (no way out of dying) */
    from = back_stage(g);
    if (village_stage(from) || g->ret_stage) return -1;
    for (s = from - 1; s > 0; s--)
        if (village_stage(s)) return s;
    return -1;
}

COLD int game_over_has(const Game *g, int choice)
{
    if (choice == OV_CONTINUE) return g->skill != SKILL_OLD || g->continues > 0;
    return choice != OV_VILLAGE || game_village(g) >= 0;
}

COLD void game_go_village(Game *g)
{
    int v = game_village(g), i;
    if (v < 0) return;
    if (g->mode == MODE_OVER) {             /* a continue: lives back, and the level from its start afterwards */
        g->lives = T_START_LIVES;
        g->ret_stage = continue_stage(g->stage);
        g->ret_level = game_stages[g->ret_stage].level;
        g->ret_x = game_levels[g->ret_level].player_x; g->ret_y = game_levels[g->ret_level].player_y;
        for (i = 0; i < 4; i++) g->ret_gates[i] = 0;
    } else {                                /* from the pause: back to her last checkpoint */
        g->ret_stage = g->stage;
        g->ret_level = g->check_level; g->ret_x = g->check_x; g->ret_y = g->check_y;
        for (i = 0; i < 4; i++) g->ret_gates[i] = g->gates[i];
    }
    g->sfx |= 1 << SFX_CARD_ADVANCE;
    enter_stage(g, v);
}

/* out of the village's gate: back on the road where she left it */
COLD static void go_back(Game *g)
{
    int i;
    enter_stage(g, g->ret_stage);
    g->ret_stage = 0;
    for (i = 0; i < 4; i++) g->gates[i] = g->ret_gates[i];
    g->check_level = g->ret_level; g->check_x = g->ret_x; g->check_y = g->ret_y;
    to_checkpoint(g);
}

/* Old School's price, lives back, and on: at a boss from the level before his arena, or (at_boss) from the arena itself */
COLD void game_continue(Game *g, int at_boss)
{
    if (g->skill == SKILL_OLD) { g->continues--; g->gold = 0; }
    g->lives = T_START_LIVES;
    enter_stage(g, at_boss ? g->stage : continue_stage(g->stage));
}

/* game over: continue (lives back, the level again), back to the village to shop, or give up */
COLD static void over_tick(Game *g, int pressed)
{
    if (g->mode_timer < T_OVER_WAIT) return;
    if (pressed & (IN_UP | IN_DOWN)) {
        int d = (pressed & IN_DOWN) ? 1 : NUM_OV - 1;
        do g->over_cur = (g->over_cur + d) % NUM_OV; while (!game_over_has(g, g->over_cur));
        g->sfx |= 1 << SFX_CARD_ADVANCE;
    } else if (pressed & IN_ATTACK) {
        g->sfx |= 1 << SFX_CARD_ADVANCE;
        if (g->over_cur == OV_GIVE_UP) enter_stage(g, 0);
        else if (g->over_cur == OV_VILLAGE) game_go_village(g);
        else game_continue(g, 0);
    }
}
