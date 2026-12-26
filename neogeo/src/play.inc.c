/* A game */

COLD static void play(void)
{
    int idle = 0;
    quiet = 0; cur_tune = -1;
    sound(SND_STOP_MUSIC);
    sound(SND_START);
    score = 0; continues_used = 0;
    save.plays++;
    game_init(&game);
    /* the start menu's choice, made by the settings */
    game.mode = MODE_MENU; game.menu_page = MENU_SKILL; game.menu_cur = rules(); game.mode_timer = 10; game.prev_input = 0;
    game_tick(&game, IN_ATTACK);
    game.lives = dip(DIP_LIVES);
#ifdef FIREBLADE_TEST
    game_init(&game);
    if (test_stage) game_warp(&game, test_stage);
#ifdef TEST_POTION                          /* -DTEST_POTION: with a revive potion in her bag */
    game.potion = 1;
#endif
    if (test_demo) game_start_demo(&game, test_demo - 1);
#endif
    score_keep();
    for (;;) {
        if (game.serial != shown_serial) {
            if (game.mode == MODE_TITLE) break;             /* the credits are over */
            if (game.mode == MODE_OVER) {
                if (ask_continue()) continue;
                game_over();
                return;
            }
            music(stage_music[game.stage]);
            refresh_screen();
            forget_ticks();
            idle = 0;
        }
        update_sfx(run_ticks(1));
#ifdef FIREBLADE_TEST
        if (test_over(&game)) {
            TOUT->state[0] = game.p.b.x; TOUT->state[1] = game.p.b.y; TOUT->state[2] = game.p.hp; TOUT->state[3] = game.gold;
            TOUT->state[4] = game.level; TOUT->state[5] = state_sum(&game);
            if (game.serial == shown_serial) play_frame();
            TOUT->tick = game.tick; TOUT->blanks = blanks; TOUT->done = 1;
            for (;;) {}
        }
#endif
        hush();
        if (game.serial != shown_serial) continue;
        /* a story card left alone goes on by itself, and so does the potion's question */
#ifndef FIREBLADE_TEST
        if (pad) idle = 0; else idle++;
#endif
        if (((dying() && game.ask) || game.mode == MODE_CARD || game.mode == MODE_MAP || game.mode == MODE_END) && idle > (game.mode == MODE_MAP ? 5 : 10) * SECOND) {
            idle = 0;
            game.prev_input = 0;
            game_tick(&game, IN_ATTACK);
            continue;
        }
        play_frame();
    }
    enter_name();
}
