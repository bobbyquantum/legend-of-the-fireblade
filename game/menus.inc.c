/* The start menu, the demos and the credits */

COLD static void menu_tick(Game *g, int pressed)
{
    int n = g->menu_page == MENU_MAIN ? NUM_MAIN : NUM_SKILLS;
    if (g->mode_timer < 10) return;
    if (pressed & (IN_UP | IN_DOWN)) {
        g->menu_cur = (g->menu_cur + ((pressed & IN_DOWN) ? 1 : n - 1)) % n;
        g->sfx |= 1 << SFX_CARD_ADVANCE;
    } else if (pressed & IN_ATTACK) {
        g->sfx |= 1 << SFX_CARD_ADVANCE;
        if (g->menu_page == MENU_SKILL) {
            set_skill(g, g->menu_cur);
            enter_stage(g, g->stage + 1);
        } else if (g->menu_cur == MAIN_START) open_menu(g, MENU_SKILL, SKILL_STANDARD);
        else game_open_credits(g);
    }
}

/* the title's cheat, pressed on the stick: left, left, right, right, left, right, down, down: deaths cost no life */
static const unsigned char cheat_seq[8] = { IN_LEFT, IN_LEFT, IN_RIGHT, IN_RIGHT, IN_LEFT, IN_RIGHT, IN_DOWN, IN_DOWN };

COLD static void cheat_tick(Game *g, int pressed)
{
    int k = pressed & (IN_LEFT | IN_RIGHT | IN_DOWN);
    if (!k) return;
    if (k == cheat_seq[g->cheat_pos]) g->cheat_pos++;
    else g->cheat_pos = k != IN_LEFT ? 0 : g->cheat_pos > 0 && cheat_seq[g->cheat_pos - 1] == IN_LEFT ? 2 : 1;
    if (g->cheat_pos == 8) { g->inf_lives = 1; g->cheat_pos = 0; g->sfx |= 1 << SFX_PICKUP; }
}

/* fire on the title, a story card, the map or THE END: on to what follows */
COLD static void screen_done(Game *g, int input)
{
    const Stage *st = &game_stages[g->stage];
    g->sfx |= 1 << SFX_CARD_ADVANCE;
    if (g->mode == MODE_END) game_open_credits(g);
    else if (g->mode == MODE_TITLE) open_menu(g, MENU_MAIN, MAIN_START);
    else if (g->mode == MODE_CARD && (st->reward & RW_INLINE)) {
        g->stage = g->card_ret;             /* a mid-level card: back to the level as it was */
        g->mode = MODE_PLAY;
        g->serial++;
    } else if (g->mode == MODE_CARD && (input & IN_DOWN)) {
        /* down + fire skips the rest of the story (its rewards still count) */
        do enter_stage(g, g->stage + 1); while (g->mode == MODE_CARD);
    } else if (g->mode == MODE_CARD && st->map >= 0) {
        /* the world map: the path draws on to the next stop */
        g->mode = MODE_MAP;
        g->mode_timer = 0;
        g->serial++;
    } else enter_stage(g, g->stage + 1);
}

/* ---- the demos ---- */
COLD void game_start_demo(Game *g, int n)
{
    set_skill(g, SKILL_STANDARD);           /* (game_warp keeps the way to play, and the cheat) */
    g->inf_lives = 0;
    game_warp(g, game_demos[n].stage);
    g->demo = n + 1; g->demo_t = 0;
    g->demo_next = (n + 1) % game_num_demos;
    tape_start(g, game_demos[n].moves);
}

int game_demo_note(const Game *g)
{
    return g->demo && g->demo_t % 300 >= 180;       /* (not at first: a boss's name goes there) */
}

/* A tick of a demo: it is over at the recording's end, at any press, or when the play leaves the level (or she dies,
 * if the recording has gone out of step). */
static void demo_tick(Game *g, int pressed)
{
    int in = tape_input(g), press = in & ~g->tape_prev, stage = g->stage;
    if (!pressed && in >= 0) {
        if (g->demo_t == 0) g->tick = 0;    /* (things that bob go by it) */
        g->tape_prev = in;
        g->demo_t++;
        play_tick(g, in, press);
        if (g->mode == MODE_PLAY && g->stage == stage && !g->deaths) return;
    }
    enter_stage(g, 0);
    if (!(pressed & (IN_ATTACK | IN_JUMP))) return;
    g->sfx |= 1 << SFX_CARD_ADVANCE;
    open_menu(g, MENU_MAIN, MAIN_START);
}

/* A tick of the credits: Kaela plays her recording; fire (the player's own) leaves them. */
static void credits_tick(Game *g, int pressed)
{
    const Credits *c = &game_credits[g->credits - 1];
    int in = tape_input(g), press;
    if (in < 0) in = 0;                     /* (it may stop before the room's end) */
    press = in & ~g->tape_prev;
    if ((pressed & IN_ATTACK) && (g->credits > 1 || g->credits_t >= T_CARD_WAIT)) {
        g->sfx |= 1 << SFX_CARD_ADVANCE;
        leave_credits(g);
        return;
    }
    if (g->credits_t == 0) g->tick = 0;     /* (things that bob go by it) */
    g->tape_prev = in;
    g->credits_t++;
    play_tick(g, in, press);
    g->sfx &= ~(1 << SFX_PICKUP);           /* she picks up dozens of coins, and their chime isn't in the tune's key */
    g->cam_x = g->credits_t < c->stop ? g->credits_t : c->stop;     /* a pixel a tick, through a hit's freeze too */
    if (g->credits_t < c->end) return;
    if (g->credits < game_num_credits) credits_room(g, g->credits);
    else leave_credits(g);
}
