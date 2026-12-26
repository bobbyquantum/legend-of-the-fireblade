/* The pause, the shop, game over and the start menu */

COLD static void show_pause_map(void)
{
    wait_blit();
    single_buffer();                        /* the bitmap is drawn over: nothing to restore */
    clear_bitmap();
    draw_pause_map();
    load_backdrop(-1);
    set_theme(stage_theme[1], 0);
    set_scroll(0, 0);
}

/* P pauses and goes on again; paused, fire goes back to the last village, to shop */
static void pause_keys(int input)
{
    if (key_pause && game.mode == MODE_PLAY && !game.credits && !game.demo) {
        paused = !paused;
        if (paused) {
            hud_banner("PAUSED", 136);
            ask_shown = 0;                  /* (up again after it) */
            mod_silence();
            show_pause_map();
            pause_fire = input & IN_ATTACK;
        } else shown_serial = -1;           /* the room is drawn again */
    }
    key_pause = 0;
    if (!paused) return;
    if ((input & IN_ATTACK) && !pause_fire && game_village(&game) >= 0) {
        game_go_village(&game);
        game.prev_input = input;
        paused = 0;                         /* (the map fades out, the village in) */
    }
    pause_fire = input & IN_ATTACK;
    test_paused();
}

/* the shop and game over redraw (the whole screen) when the cursor moves or she buys. That takes frames, so the music
 * is played from the vertical blank meanwhile: else it would stall, and the tune stretch */
COLD static void update_shop(void)
{
    static int key = -1;
    int k = shop_key();
    if (k == key && shown_serial == game.serial) return;
    key = k;
    music_bg(1);
    wait_blit();
    clear_bitmap();
    if (game.mode == MODE_OVER) draw_over(); else draw_shop();
    music_bg(0);
    bg_played = 1;
}

static void update_menus(void)
{
    if (game.mode == MODE_SHOP || game.mode == MODE_OVER) { wait_blit(); update_shop(); }
    if (game.mode == MODE_MENU && menu_shown != menu_key()) {
        music_bg(1);
        if (cut_stage >= 0) cut_menu(); else draw_menu(MENU_CARD_Y);
        music_bg(0);
        bg_played = 1;
    }
}
