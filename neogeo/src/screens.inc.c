/* The other screens: cards, map, shop, pause */

static char *put_num(char *d, u32 v)        /* as many digits as it needs; past its end */
{
    u32 k = 1;
    while (v / k >= 10) k *= 10;
    for (; k; k /= 10) *d++ = '0' + (int)(v / k % 10);
    return d;
}
static char *put_str(char *d, const char *s) { while (*s) *d++ = *s++; return d; }

/* a card's line, with this machine's buttons in it: FIRE is A, and some lines are better said another way */
COLD static const char *card_line(const char *s)
{
    static const char *const said[][2] = {
        { "LEFT/RIGHT run  UP jump  FIRE sword", "A: sword    B: jump    D: dodge" },
        { "DOWN duck  DOWN + LEFT/RIGHT dodge", "STICK: run, UP jumps, DOWN ducks" },
        { "blood. DOWN-FORWARD + FIRE: fireball.", "blood. C or DOWN-FORWARD + A: fireball" },
    };
    static char b[41];
    char *d = b;
    int i, k;
    for (i = 0; i < 3; i++) {
        for (k = 0; s[k] && s[k] == said[i][0][k]; k++) {}
        if (!s[k] && !said[i][0][k]) return said[i][1];
    }
    while (*s && d < b + 40) {
        if (s[0] == 'F' && s[1] == 'I' && s[2] == 'R' && s[3] == 'E' && (s[4] < 'A' || s[4] > 'Z')) { *d++ = 'A'; s += 4; }
        else *d++ = *s++;
    }
    *d = 0;
    return b;
}

COLD static void draw_card(void)
{
    int s = game.stage, i, n = stage_num_caption[s];
    if (stage_cut[s] >= 0) {
        picture(&ng_cuts[stage_cut[s]], 0);
        for (i = 0; i < n; i++) big_mid(20 + (4 - n) + i * 2, NPAL_WHITE, card_line(stage_caption[s][i]));
        return;
    }
    n = stage_num_lines[s];
    back_colour(0x8000);
    for (i = 0; i < n; i++) {
        const char *t = stage_lines[s][i];
        char b[40], *d = b;
        if (i == 2 && game_stages[s].kind == STAGE_END) {
            int secs = game.play_ticks / 50;
            d = put_str(d, "TIME "); d = put_num(d, secs / 60); *d++ = ':';
            *d++ = '0' + secs % 60 / 10; *d++ = '0' + secs % 10;
            d = put_str(d, "   FALLS "); d = put_num(d, game.deaths); *d = 0;
            t = b;
        }
        big_mid(14 - n + i * 2, i ? NPAL_WHITE : NPAL_FIRE, card_line(t));
    }
}

COLD static void draw_shop(void)
{
    static const char *const names[NUM_SHOP] = { "EXTRA LIFE", "REVIVE POTION", "SHARPER BLADE", "LEAVE" };
    static const char *const about[NUM_SHOP] = { "One more try before the end.", "When you fall, rise again.",
                                                 "Cuts deeper. Stun bosses first.", "Back to the road." };
    static const char *const msg[4] = { "", "Thank you, traveller!", "Not enough gold.", "You can't carry more." };
    char b[40], *d;
    int k;
    box(3, 1, 34, 26);
    big_mid(2, NPAL_FIRE, "THE TRADER");
    for (k = 0; k < NUM_SHOP; k++) {
        int price = k == SHOP_LIFE ? PRICE_LIFE : k == SHOP_POTION ? PRICE_POTION : PRICE_BLADE * (game.blade + 1);
        int sold = (k == SHOP_POTION && game.potion) || (k == SHOP_BLADE && game.blade >= MAX_BLADE), pal = k == game.shop_cur ? NPAL_GOLD : NPAL_WHITE;
        big(6, 6 + k * 2, pal, k == game.shop_cur ? ">" : " ");
        big(8, 6 + k * 2, pal, names[k]);
        if (k == SHOP_LEAVE) continue;
        d = sold ? put_str(b, "OWNED") : put_str(put_num(b, price), "G");
        *d = 0;
        big(28, 6 + k * 2, pal, b);
    }
    d = b; d = put_str(d, about[game.shop_cur]); *d = 0;
    big_mid(16, NPAL_GREY, b);
    if (game.shop_msg) big_mid(19, game.shop_msg == 1 ? NPAL_GREEN : NPAL_RED, msg[game.shop_msg]);
    d = put_str(b, "GOLD "); d = put_num(d, game.gold); d = put_str(d, "   EXTRA LIVES ");
    d = game.inf_lives ? put_str(d, "--") : put_num(d, game.lives); *d = 0;
    big_mid(22, NPAL_GOLD, b);
    small_mid(25, NPAL_GREY, "UP DOWN: CHOOSE    A: BUY");
}

/* the world map, 256 lines of it: it slides to where the path is */
static int map_near, map_from, map_y;
static void update_map(void)
{
    int dest = game_stages[game.stage].map, i, s, t, y;
    t = map_from + game.mode_timer - T_MAP_DELAY;
    if (t < map_from) t = map_from;
    if (t > map_stops[dest]) t = map_stops[dest];
    map_near = t;
    y = map_path[t * 2 + 1] - 112;
    y = y < 0 ? 0 : y > 32 ? 32 : y;
    if (map_y < 0) map_y = y; else if (map_y != y && (blanks & 1)) map_y += map_y < y ? 1 : -1;
    picture_at(&ng_pic_map, -map_y);
    begin_objs();
    for (i = 0; i <= t; i += 6) draw_frame(NSHEET_MAP, NMAP_DOT, 0, map_path[i * 2], map_path[i * 2 + 1] - map_y);
    for (i = map_stops[dest] + 8; i < MAP_PATH_LEN; i += 8) draw_frame(NSHEET_MAP, NMAP_TRAIL, 0, map_path[i * 2], map_path[i * 2 + 1] - map_y);
    for (s = 0; s < MAP_NUM_STOPS; s++) {
        const u16 *c = map_path + map_stops[s] * 2;
        draw_frame(NSHEET_MAP, s < dest ? NMAP_VISITED : s > dest ? NMAP_FUTURE : (game.mode_timer >> 4) & 1 ? NMAP_CUR_BRIGHT : NMAP_CUR,
                   0, c[0], c[1] - map_y);
    }
    end_objs();
}

static int shown_serial = -1;
static int shop_key(void) { return game.shop_cur | game.shop_msg << 3 | game.gold << 6 | game.lives << 20 | game.blade << 24 | game.potion << 27; }
static int shop_shown;

COLD static void refresh_screen(void)
{
    close_screen();
    shown_serial = game.serial;
    if (game.mode == MODE_PLAY) {
        load_kaela();
        load_region(game_levels[game.level].theme);
        load_room();
        hud_reset(); hud.note = -1;
        keep_places();
        view_y = game.credits ? 24 : (game.p.b.y >> 4) + game.p.b.h >= 144 ? 32 : 16;
        update_hud();
        render(); end_objs();
        open_screen(((game.p.b.x >> 4) + 9 - game.cam_x) >> 3, ((game.p.b.y >> 4) + 27 - view_y) >> 3);
        return;
    }
    if (game.mode == MODE_MAP) {
        int dest = game_stages[game.stage].map;
        picture(&ng_pic_map, 0);
        map_from = dest > 0 ? map_stops[dest - 1] : 0;
        map_y = -1;
        update_map();
    } else if (game.mode == MODE_SHOP) { back_colour(BOX_FILL); shop_shown = shop_key(); draw_shop(); }
    else draw_card();
    open_screen(20, 14);
}
