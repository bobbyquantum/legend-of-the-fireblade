/* When nobody plays: title, demos, scores */

static int interrupted(void)                /* START pressed with a credit there, or a coin just in */
{
    return started || coin_in;
}

COLD static void title(void)
{
    int k, blink = -1, n, c = -1;
    const NgSheet *logo = &ng_sheets[NSHEET_LOGO];
    const NgFrame *f = logo->f;
    int mx = 17 + f->x + f->w * 8, my = 4 + f->y + f->h * 8;
    game_init(&game);
    close_screen();
    quiet = dip(DIP_DEMO_SOUND) == 1 && !credits_now();
    picture(&ng_pic_title, 0);
    load_pal(logo->pal, logo->colours, logo->npal);
    coin_in = 0;
    open_screen(20, 14);
    music(stage_music[0]);
    for (k = 1; k < 16 && !interrupted(); k++) {            /* the name comes at her out of the dark */
        for (n = 0; n < 2; n++) { begin_objs(); draw_shrunk(NSHEET_LOGO, 0, mx, my, k); end_objs(); show(); }
    }
    begin_objs(); draw_frame(NSHEET_LOGO, 0, 0, 17, 4); end_objs();
    want_flash = 0;
    for (n = 0; n < (credits_now() ? 40 : 14) * SECOND && !started; n++) {
        int now = credits_now();
        if (coin_in) { coin_in = 0; n = 0; if (quiet) { quiet = 0; cur_tune = -1; music(stage_music[0]); } }
        k = (blanks >> 5) & 1;
        if (k != blink || now != c) {
            blink = k; c = now;
            blank(13, 23, 14, 2);
            if (k) big_mid(23, NPAL_GOLD, now ? "PRESS START" : "INSERT COIN");
            credit_line(26);
            small(1, 26, NPAL_GREY, "BOBBY QUANTUM 2026");
        }
        show();
    }
}

COLD static void show_scores(void)
{
    int n;
    close_screen();
    back_colour(0x8000);
    draw_scores(-1);
    open_screen(20, 14);
    for (n = 0; n < 7 * SECOND && !interrupted(); n++) { credit_line(26); show(); }
}

COLD static void show_demo(int n)
{
    game_init(&game);
    game_start_demo(&game, n);
    quiet = dip(DIP_DEMO_SOUND) == 1;
    cur_tune = -1;
    coin_blink = -1;
    while (game.mode == MODE_PLAY && !interrupted()) {
        if (game.serial != shown_serial) {
            music(stage_music[game.stage]);
            refresh_screen();
            forget_ticks();
        }
        update_sfx(run_ticks(0));
        if (game.mode != MODE_PLAY || game.serial != shown_serial) continue;
        play_frame();
    }
    game.mode = MODE_PLAY;                  /* (the wipe closes on her) */
}
