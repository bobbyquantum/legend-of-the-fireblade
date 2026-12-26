/* Continue? */

static int continues_used;
COLD static int ask_continue(void)          /* 1: another coin's worth of lives */
{
    int left = 11 * SECOND - 1, shown = -1, mode = dip(DIP_CONTINUES);
    const NgSheet *big_ = &ng_sheets[NSHEET_WORDS];
    if (mode == 2 || (mode == 1 && continues_used >= 3)) return 0;
    close_screen();
    load_pal(big_->pal, big_->colours, big_->npal);
    picture(&ng_pic_over, 0);
    started = 0; coin_in = 0;
    begin_objs(); draw_frame(NSHEET_WORDS, NWORD_CONTINUE, 0, 160, 8); end_objs();
    open_screen(20, 14);
    may_start = 1;
    sound(SND_FADE_MUSIC); cur_tune = -1;
    pressed_now();
    while (left > 0 && !started) {
        int n = left / SECOND, k = (blanks >> 4) & 1;
        if (coin_in) { coin_in = 0; left = 11 * SECOND - 1; }
        if ((pressed_now() & 0xf0) && left > SECOND) left = n * SECOND;     /* a button hurries it */
        left--;
        if (n > 9) n = 9;
        if (n != shown) { shown = n; sound(SND_TICK); }
        begin_objs();
        draw_frame(NSHEET_WORDS, NWORD_CONTINUE, 0, 160, 8);
        draw_frame(NSHEET_DIGITS, n, 0, 144, 48);
        end_objs();
        big_mid(22, k ? NPAL_GOLD : NPAL_WHITE, credits_now() ? "PRESS START" : "INSERT COIN");
        credit_line(26);
        show();
    }
    may_start = 0;
    if (!started) { sound(SND_TIMEUP); wait(40); return 0; }
    sound(SND_START);
    continues_used++;
    score++;                                /* (the last figure tells how many coins it took) */
    /* game.c's own continue, whatever it thinks is left (Old School: her gold is the price, the limit is the coins') */
    game.over_cur = OV_CONTINUE; game.continues = OLD_CONTINUES;
    game.mode_timer = T_OVER_WAIT; game.prev_input = 0;
    game_tick(&game, IN_ATTACK);
    game.lives = dip(DIP_LIVES);              /* (the setting counts the one she is on, game.lives doesn't) */
    score_keep();
    return 1;
}

COLD static void game_over(void)
{
    close_screen();
    back_colour(0x8000);
    begin_objs(); draw_frame(NSHEET_WORDS, NWORD_GAME_OVER, 0, 160, 96); end_objs();
    open_screen(20, 14);
    wait(150);
    enter_name();
}
