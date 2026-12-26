/* A new level or card is drawn */

/* unpack a region's backdrop (one period wide) and repeat it across the
 * backdrop bitmap; theme -1 clears it */
static void load_backdrop(int theme)
{
    int y, p, k;
    if (theme == backdrop_theme) return;
    backdrop_theme = theme;
    wait_blit();
    CUSTOM_W(BLTCON0) = 0x0100; CUSTOM_W(BLTCON1) = 0;
    CUSTOM_W(BLTDMOD) = 0;
    CUSTOM_L(BLTDPT) = (u32)backdrop;
    CUSTOM_W(BLTSIZE) = ((BG_SIZE / 128) << 6) | 0;     /* rows of 64 words */
    wait_blit();
    flame_theme = -1;
    if (theme < 0 || !backdrop_data[theme]) return;
    inflate(backdrop_data[theme], save_buf, BG_SRC_ROW * 4 * 240);
    for (y = 0; y < 240; y++) {
        u8 *line = backdrop + (16 + y) * BG_LINE;
        chunky4_planes(save_buf + y * BG_SRC_ROW * 4, line, BG_PERIOD / 16, BG_ROW, 2);
        for (p = 0; p < 4; p++) {
            u32 *d = (u32 *)(line + p * BG_ROW);
            for (k = 0; k < BG_SRC_ROW / 4; k++) d[k + BG_SRC_ROW / 4] = d[k];
        }
    }
    load_flames(theme);
}

COLD static void refresh_screen(void)
{
    int theme, i;
    int from_map = shown_mode == MODE_MAP;
    if (game.serial == shown_serial) return;
    shown_serial = game.serial;
    shown_mode = game.mode;
    if (cut_stage >= 0) {                    /* leaving a panel: fade it out first */
        cut_fade_out();
        cut_stage = -1;
        from_map = 1;                       /* its own copper list is on show */
    }
    single_buffer();                        /* the bitmap is redrawn: nothing to restore */
    hud_key = -1;
    if (ahead_stage != game.stage || game.mode != MODE_CARD) {
        ahead_stage = -1;
        clear_bitmap();
    }                                       /* (else the card's picture is in there: cut_read_ahead) */
    if (game.mode == MODE_MAP) {
        show_map(game_stages[game.stage].map);
        return;
    }
    if ((game.mode == MODE_CARD || game.mode == MODE_TITLE || game.mode == MODE_MENU) && stage_cut[game.stage] >= 0 &&
        cut_show(game.stage, 0)) {
        load_backdrop(-1);
        return;
    }
    if (from_map) show_copper(copper);     /* back from the map or a panel (a fade shows blank_copper) */
    if (game.mode == MODE_PLAY) {
        const Level *lv = &game_levels[game.level];
        region_loaded = 0;
        load_region(lv->theme);
        draw_level(lv, game.level);
        double_buffer(lv);
        for (i = 0; i < 4; i++) shown_gates[i] = game.gates[i];
        prepare_level_sheets(game.level);
        i = game.has_ice ? 2 : game.has_fire ? 1 : 0;   /* wooden sword, Fireblade, both blades */
        if (i != kaela_set) {               /* her frames are unpacked from it as they're shown */
            kaela_load_set(i);
        }
        theme = lv->theme;
        load_backdrop(theme);
        set_theme(theme, 1);
        /* (a region's file was read: the loader stays on show until the main loop fades her out) */
    } else {
        if (game.mode == MODE_OVER) draw_over();
        else if (game.mode == MODE_SHOP) draw_shop();
        else draw_card(game.stage);
        menu_shown = 0;
        load_backdrop(-1);
        set_theme(stage_theme[game.mode == MODE_OVER || game.mode == MODE_SHOP ? 1 : game.stage], 0);   /* (a story card's colours) */
    }
}
