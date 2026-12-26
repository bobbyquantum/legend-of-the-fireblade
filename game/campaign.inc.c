/* Recordings, the credits, and going from stage to stage */

static void tape_start(Game *g, const unsigned short *moves)
{
    g->tape = moves; g->tape_left = 0; g->tape_prev = 0;
}

/* The next tick's input of the recording; -1 at its end */
static int tape_input(Game *g)
{
    if (g->tape_left == 0) {
        if (!*g->tape) return -1;
        g->tape_left = *g->tape >> 6; g->tape_in = *g->tape++ & 63;
    }
    g->tape_left--;
    return g->tape_in;
}

/* nothing left over from the play before: a recording must always start from the same state */
COLD static void settle(Game *g)
{
    g->hitstop = 0; g->shake = 0; g->safe = 0; g->lift = 0; g->stop_press = 0;
    g->fx_next = 0; g->fx_seed = 0;
}

/* ---- the credits ---- */
/* Room n of the credits, always from the same state, so that the recording comes out the same each time. */
COLD static void credits_room(Game *g, int n)
{
    g->mode = MODE_PLAY;
    g->credits = n + 1; g->credits_t = 0;
    tape_start(g, game_credits[n].moves);
    g->max_hp = T_START_HP; g->has_fire = 1; g->has_ice = 0; g->has_dash = 1; g->has_spin = 1;
    g->blade = 0; g->potion = 0; g->talk_t = 0; g->ret_stage = 0; g->warned = 0;
    settle(g);
    clear_bytes(g->gates, sizeof(g->gates));
    clear_bytes(g->gone_id, sizeof(g->gone_id)); g->gone_next = 0;
    load_level(g, game_credits[n].level);
    g->check_level = g->level; g->check_x = g->p.b.x >> 4; g->check_y = g->p.b.y >> 4;
}

COLD int game_credits_note(const Game *g)
{
    int i, k = -1;
    for (i = 0; credits_note_at[i * 2] < g->credits; i++)
        if (credits_note_at[i * 2] == g->credits - 1 && credits_note_at[i * 2 + 1] <= g->credits_t) k = i;
    return k;
}

/* is stage a village's (a level with a trader in it)? */
COLD static int village_stage(int stage)
{
    const Level *lv;
    int n;
    if (stage <= 0 || stage >= game_num_stages || game_stages[stage].kind != STAGE_LEVEL) return 0;
    lv = &game_levels[game_stages[stage].level];
    for (n = 0; n < lv->num_spawns; n++)
        if (lv->spawns[n * 3] == NPC_KIND + NPC_SHOP) return 1;
    return 0;
}

COLD static void enter_stage(Game *g, int stage)
{
    const Stage *st;
    int i;
    while (stage < game_num_stages && (game_stages[stage].reward & RW_INLINE)) stage++;   /* shown mid-level only */
    if (stage >= game_num_stages) stage = 0;
    g->stage = stage;
    st = &game_stages[stage];
    g->mode_timer = 0;
    if (st->kind == STAGE_CREDITS) {
        credits_room(g, 0);
        return;
    }
    if (st->kind == STAGE_TITLE) {
        g->mode = MODE_TITLE; g->credits = 0; g->demo = 0; g->idle = 0;
        settle(g);
        g->max_hp = T_START_HP; g->has_fire = 0; g->has_ice = 0; g->has_dash = 0; g->has_spin = 0; g->taken = 0;
        g->deaths = 0; g->play_ticks = 0;
        g->lives = T_START_LIVES; g->inf_lives = 0; g->cheat_pos = 0; g->gold = 0;
        g->potion = 0; g->blade = 0; g->talk_t = 0; g->ret_stage = 0;
        set_skill(g, SKILL_STANDARD);
        for (i = 0; i < 4; i++) g->seen[i] = 0;
        g->serial++;
    } else if (st->kind == STAGE_LEVEL) {
        g->mode = MODE_PLAY;
        g->warned = 0;
        clear_bytes(g->gates, sizeof(g->gates));
        clear_bytes(g->gone_id, sizeof(g->gone_id)); g->gone_next = 0;
        load_level(g, st->level);
        if (g->carry && !village_stage(stage)) g->p.hp = g->carry;    /* (a village heals her) */
        g->carry = 0;
        g->check_level = st->level; g->check_x = g->p.b.x >> 4; g->check_y = g->p.b.y >> 4;
    } else {
        g->mode = st->kind == STAGE_END ? MODE_END : MODE_CARD;
        if (st->reward & RW_MAXHP) more_hearts(g);
        if (st->reward & RW_FIRE) g->has_fire = 1;
        if (st->reward & RW_ICE) g->has_ice = 1;
        if (st->reward & (RW_MAXHP | RW_FIRE | RW_ICE)) g->sfx |= 1 << SFX_PICKUP;
        g->serial++;
    }
}

COLD static void open_menu(Game *g, int page, int cur)      /* (in the title's caption: no new screen, so no serial) */
{
    g->mode = MODE_MENU; g->mode_timer = 0; g->menu_page = page; g->menu_cur = cur;
}

COLD void game_open_credits(Game *g)
{
    int i;
    g->credits_menu = g->mode == MODE_MENU;
    enter_stage(g, 0);
    for (i = 0; i < game_num_stages; i++)
        if (game_stages[i].kind == STAGE_CREDITS) enter_stage(g, i);
}

/* and back: to the menu they were picked from, or after THE END to the title */
COLD static void leave_credits(Game *g)
{
    enter_stage(g, 0);
    if (g->credits_menu) open_menu(g, MENU_MAIN, MAIN_CREDITS);
}

COLD void game_init(Game *g)
{
    clear_bytes(g, sizeof(Game));
    L = &game_levels[0]; R = g->room; N = g->above;
    enter_stage(g, 0);
}

/* Jump straight to a stage with the rewards of every card before it
 * (level select on the title screen, and per-stage parity tests). */
COLD void game_warp(Game *g, int stage)
{
    int i, r, inf = g->inf_lives, skill = g->skill;
    enter_stage(g, 0);
    set_skill(g, skill);                        /* (always Standard from the title: the tests set it) */
    g->inf_lives |= inf;                        /* (the cheat holds for a level picked on the title) */
    for (i = 1; i < stage && i < game_num_stages; i++) {
        r = game_stages[i].reward;
        if (game_stages[i].kind != STAGE_CARD) continue;
        if (r & RW_MAXHP) more_hearts(g);
        if (r & RW_FIRE) g->has_fire = 1;
        if (r & RW_ICE) g->has_ice = 1;
    }
    /* and the hearts and abilities found in the areas before it */
    for (i = 1; i < stage && i < game_num_stages; i++) {
        int a, n;
        if (game_stages[i].kind != STAGE_LEVEL) continue;
        a = game_levels[game_stages[i].level].area;
        for (r = 0; r < game_num_levels; r++) {
            if (game_levels[r].area != a || !a) continue;
            for (n = 0; n < game_levels[r].num_spawns; n++) {
                int k = game_levels[r].spawns[n * 3] - PICKUP_KIND;
                if (k < 0 || k >= NPC_KIND - PICKUP_KIND) continue;   /* (villagers are not pickups) */
                if ((k & 3) == PU_HEART) more_hearts(g);
                if ((k & 3) == PU_BLADE) g->has_fire = 1;
                if ((k & 3) == PU_DASH) g->has_dash = 1;
                if ((k & 3) == PU_SPIN) g->has_spin = 1;
            }
        }
    }
    enter_stage(g, stage);
}
