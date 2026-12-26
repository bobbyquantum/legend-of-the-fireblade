/* Changes of screen, and the pause */

static int shown_serial = -1;

static int kaela_now(void) { return game.has_ice ? 2 : game.has_fire ? 1 : 0; }

COLD static void text_screen(void)          /* a clean one, and its colours */
{
    wait_blit();
    clear_chip(bitmap, BM_SIZE);
    build_text_copper();
}

static void fade_out_shown(void)
{
    if (!shown_list) return;
    if (shown_list == pic_cop) pic_roll(PIC_H);
    fade_take(shown_list);
    fade(0);
    show_copper(blank_cop);
    shown_list = 0;
}

static void fade_in_list(u16 *list)
{
    fade_take(list);
    fade_level(0);
    show_copper(list);
    shown_list = list;
    fade(1);
}

COLD static void refresh_screen(void)
{
    int mode = game.mode;
    shown_serial = game.serial;
    if (mode == MODE_TITLE && shown_list == pic_cop) {  /* the picture's been there since the start */
        draw_caption(game.stage);
        return;
    }
    fade_out_shown();
    wait_blit();
    flip_ready = 0;
    hud_key = -1;
    if (mode == MODE_PLAY) {
        load_kaela(kaela_now());
        load_region(game.level);
        draw_room();
        build_play_copper(cur_theme);
        show_hud();
        slot_shown = slot_next = 0;
        back = 0;
        render();
        wait_blit();
        flip();
        wait_blank();
        loader_hide();
        fade_in_list(play_cop);
        return;
    }
    if ((mode == MODE_CARD || mode == MODE_TITLE || mode == MODE_MENU) && stage_cut[game.stage] >= 0) {
        loader_show();
        if (show_picture(game.stage, 1)) return;
    }
    if (mode == MODE_MAP) {
        loader_show();
        if (show_map(game_stages[game.stage].map)) { loader_hide(); fade_in_list(map_cop); return; }
    }
    loader_hide();
    text_screen();
    if (mode == MODE_OVER) draw_over();
    else if (mode == MODE_SHOP) draw_shop();
    else draw_card(game.stage);
    menu_shown = 0;
    fade_in_list(text_cop);
}

/* While the title or a story picture is on show, the next level is read behind it, until fire is pressed. */
static void load_ahead(void)
{
    int s = game.stage;
    if (game_stages[s].reward & RW_INLINE) return;          /* (back to the level it's in the middle of) */
    while (++s < 64 && game_stages[s].kind != STAGE_LEVEL) if (game_stages[s].kind == STAGE_END) return;
    quiet = 1;
    if (load_kaela(game.mode == MODE_TITLE ? 0 : kaela_now())) load_region(game_stages[s].level);
    quiet = 0;
    motors_off();
}

/* ---- pause: the area's map; P again, or fire to go back to the last village ---- */
COLD static void pause(void)
{
    int village = game_village(&game) >= 0;
    music_on = 0;
    mod_silence();
    wait_blank();
    fade_out_shown();
    text_screen();
    draw_pause_map();
    fade_in_list(text_cop);
    key_code = -1;
    while (in_ring[(blanks - 1) & (IN_RING - 1)] & IN_ATTACK) {}
    in_seen = 0;
    while (key_code != KEY_P && !(village && (in_seen & IN_ATTACK))) {}
    if (key_code != KEY_P) { game_go_village(&game); game.prev_input = IN_ATTACK; }
    else shown_serial = -1;                 /* the room is drawn again */
    key_code = -1;
    music_on = 1;
}

static void update_menus(void)              /* the shop and game over, drawn again when something changes */
{
    static int key = -1;
    int k = shop_key();
    if (k == key) return;
    key = k;
    clear_chip(bitmap, BM_SIZE);
    if (game.mode == MODE_OVER) draw_over(); else draw_shop();
}
