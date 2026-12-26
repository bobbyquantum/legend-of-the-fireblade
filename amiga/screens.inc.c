/* The screens made of text and boxes: story cards, game over, the shop, the pause map. Included by the A1200's main.c and
 * the A500's (a500/src/main.c), each with its own `bitmap` of 4 interleaved planes: BM_ROW bytes a plane's row, BM_LINE a
 * line. */
/* ---- text (cards) ---- */
static void draw_text(int x, int y, const char *s)
{
    const char *q;
    int pass, r, cx;
    /* pass 0: shadow in colour 1 one pixel down-right, pass 1: text in colour 15 */
    for (pass = 0; pass < 2; pass++)
        for (q = s, cx = x; *q; q++, cx += 8) {
            int c = *q - 32;
            if (c < 0 || c >= 95) c = 0;
            for (r = 0; r < 13; r++) {
                int px = cx + (pass ? 0 : 1), py = y + r + (pass ? 0 : 1);
                u32 bits = (u32)font_data[c * 13 + r] << (16 - (px & 7));
                u8 *d = bitmap + py * BM_LINE + (px >> 3);
                u8 b0 = bits >> 16, b1 = bits >> 8;
                if (!bits) continue;
                if (pass) {
                    int p;
                    for (p = 0; p < 4; p++) { d[p * BM_ROW] |= b0; d[p * BM_ROW + 1] |= b1; }
                } else {
                    int p;
                    d[0] |= b0; d[1] |= b1;
                    for (p = 1; p < 4; p++) { d[p * BM_ROW] &= ~b0; d[p * BM_ROW + 1] &= ~b1; }
                }
            }
        }
}

/* "TIME 12:34   FALLS 5" for the ending card */
COLD static const char *end_stats(void)
{
    static char buf[32];
    int secs = game.play_ticks / 50, i = 0, n, d;
    const char *a = "TIME ", *b = "   FALLS ";
    while (*a) buf[i++] = *a++;
    n = secs / 60;
    if (n > 999) n = 999;
    for (d = 100; d > 1 && n < d; d /= 10) {}
    for (; d; d /= 10) buf[i++] = '0' + n / d % 10;
    buf[i++] = ':'; buf[i++] = '0' + secs % 60 / 10; buf[i++] = '0' + secs % 10;
    while (*b) buf[i++] = *b++;
    n = game.deaths > 999 ? 999 : game.deaths;
    for (d = 100; d > 1 && n < d; d /= 10) {}
    for (; d; d /= 10) buf[i++] = '0' + n / d % 10;
    buf[i] = 0;
    return buf;
}

COLD static void draw_card(int stage)
{
    int k, n = stage_num_lines[stage], y0 = (256 - n * 14) >> 1;
    for (k = 0; k < n; k++) {
        const char *t = stage_lines[stage][k];
        int len = 0;
        if (k == 2 && game_stages[stage].kind == STAGE_END) t = end_stats();
        while (t[len]) len++;
        draw_text((320 - len * 8) >> 1, y0 + k * 14, t);
    }
}

/* The start menu (MODE_MENU), in the title's caption: four rows of 14 lines from y, under the picture. Its key says
 * when to draw it again. */
#define MENU_CARD_Y 121                     /* ...and on the title's text card, when its picture can't be read */
static int menu_shown;
static int menu_key(void) { return game.mode == MODE_MENU ? 1 + game.menu_page * 4 + game.menu_cur : 0; }

COLD static int menu_line(int k, char *line)   /* the text of its row k; 0 past the last */
{
    static const char *const t[2][4] = { { "START GAME", "CREDITS", 0, 0 }, { "STORY MODE", "STANDARD", "OLD SCHOOL", 0 } };
    const char *s = t[game.menu_page][k];
    if (!s) return 0;
    *line++ = k == game.menu_cur ? '>' : ' '; *line++ = ' ';
    while ((*line++ = *s++)) {}
    return 1;
}

COLD static void draw_menu(int y)
{
    char line[16];
    int r, p, i, n;
    for (r = y + 7; r < y + 56; r++)        /* (the words are in columns 13 to 24, "PRESS FIRE" too) */
        for (p = 0; p < 4; p++)
            for (i = 12; i < 27; i++) bitmap[r * BM_LINE + p * BM_ROW + i] = 0;
    for (n = 0; menu_line(n, line); n++) {}
    for (i = 0; i < n; i++) {
        menu_line(i, line);
        draw_text(104, y + (4 - n) * 7 + i * 14, line);
    }
    menu_shown = menu_key();
}

/* game over (MODE_OVER): what she can do now, the cursor on one (redrawn when it moves) */
COLD static void draw_over(void)
{
    static const char *const t[NUM_OV] = { "CONTINUE", "BACK TO THE VILLAGE", "GIVE UP" };
    char line[32];
    int k, n, y = 128;
    draw_text(124, 100, "GAME OVER");
    for (k = 0; k < NUM_OV; k++) {
        if (!game_over_has(&game, k)) continue;
        line[0] = k == game.over_cur ? '>' : ' '; line[1] = ' ';
        for (n = 0; t[k][n]; n++) line[2 + n] = t[k][n];
        if (k == OV_CONTINUE && game.skill == SKILL_OLD) {
            const char *q = " (0 LEFT)";
            for (; *q; q++, n++) line[2 + n] = *q == '0' ? '0' + game.continues : *q;
        }
        line[2 + n] = 0;
        draw_text(80, y, line);
        y += 16;
    }
    draw_text(52, 228, "UP/DOWN: CHOOSE   FIRE: GO");
}

/* the trader's shop (MODE_SHOP): his wares, prices, what the cursor's on, her gold; redrawn when any of it changes */
COLD static void draw_shop(void)
{
    static const char *const names[NUM_SHOP] = { "EXTRA LIFE", "REVIVE POTION", "SHARPER BLADE", "LEAVE" };
    static const char *const about[NUM_SHOP] = { "One more try before the end.", "When you fall, rise again.",
                                                 "Cuts deeper. Stun bosses first.", "Back to the road." };
    static const char *const msg[4] = { "", "Thank you, traveller!", "Not enough gold.", "You can't carry more." };
    char line[40];
    int k, i, n, d;
    draw_text(120, 36, "THE TRADER");
    for (k = 0; k < NUM_SHOP; k++) {
        int price = k == SHOP_LIFE ? PRICE_LIFE : k == SHOP_POTION ? PRICE_POTION : PRICE_BLADE * (game.blade + 1);
        int sold = (k == SHOP_POTION && game.potion) || (k == SHOP_BLADE && game.blade >= MAX_BLADE);
        for (i = 0; i < 32; i++) line[i] = ' ';
        line[0] = k == game.shop_cur ? '>' : ' ';
        for (i = 0; names[k][i]; i++) line[2 + i] = names[k][i];
        n = 22;
        if (k != SHOP_LEAVE && sold) { line[n] = 'O'; line[n + 1] = 'W'; line[n + 2] = 'N'; line[n + 3] = 'E'; line[n + 4] = 'D'; n += 5; }
        else if (k != SHOP_LEAVE) {
            for (d = 1000; d > 1 && price < d; d /= 10) {}
            for (; d; d /= 10) line[n++] = '0' + price / d % 10;
            line[n++] = 'G';
        }
        line[n] = 0;
        draw_text(48, 70 + k * 16, line);
    }
    draw_text(48, 146, about[game.shop_cur]);
    for (i = 0; msg[game.shop_msg][i]; i++) ;
    draw_text((320 - i * 8) >> 1, 170, msg[game.shop_msg]);
    {   /* GOLD 120   EXTRA LIVES 2 */
        int g = game.gold;
        i = 0;
        line[i++] = 'G'; line[i++] = 'O'; line[i++] = 'L'; line[i++] = 'D'; line[i++] = ' ';
        for (d = 1000; d > 1 && g < d; d /= 10) {}
        for (; d; d /= 10) line[i++] = '0' + g / d % 10;
        line[i++] = ' '; line[i++] = ' '; line[i++] = ' ';
        for (d = 0; d < 12; d++) line[i++] = "EXTRA LIVES "[d];
        if (game.inf_lives) { line[i++] = '-'; line[i++] = '-'; } else line[i++] = '0' + game.lives % 10;
        line[i] = 0;
        draw_text((320 - i * 8) >> 1, 200, line);
    }
    draw_text(52, 228, "UP/DOWN: CHOOSE   FIRE: BUY");
}

/* ---- the pause map: the rooms of this area she has been in, the one she's in, her, the way out ---- */
static void map_rect(int x, int y, int w, int h, int col)
{
    int r, c, p;
    if (w <= 0 || h <= 0) return;
    for (r = y; r < y + h; r++)
        for (c = x; c < x + w; c++) {
            u8 *d = bitmap + r * BM_LINE + (c >> 3), bit = 0x80 >> (c & 7);
            for (p = 0; p < 4; p++) {
                if (col & (1 << p)) d[p * BM_ROW] |= bit;
                else d[p * BM_ROW] &= ~bit;
            }
        }
}

#define PMAP_X 16
#define PMAP_Y 40
#define PMAP_W 288
#define PMAP_H 168
COLD static void draw_pause_map(void)
{
    const Level *cur = &game_levels[game.level];
    int i, x0 = 1 << 30, y0 = 1 << 30, x1 = -(1 << 30), y1 = -(1 << 30), sc, ax, ay;
    for (i = 0; i < game_num_levels; i++) {
        const Level *lv = &game_levels[i];
        if (lv->area != cur->area) continue;
        if (lv->ox < x0) x0 = lv->ox;
        if (lv->oy < y0) y0 = lv->oy;
        if (lv->ox + lv->w * 16 > x1) x1 = lv->ox + lv->w * 16;
        if (lv->oy + lv->h * 16 - HUD_H > y1) y1 = lv->oy + lv->h * 16 - HUD_H;
    }
    sc = (x1 - x0 + PMAP_W - 1) / PMAP_W;               /* world px per map px */
    i = (y1 - y0 + PMAP_H - 1) / PMAP_H;
    if (i > sc) sc = i;
    if (sc < 4) sc = 4;
    ax = PMAP_X + (PMAP_W - (x1 - x0) / sc) / 2;
    ay = PMAP_Y + (PMAP_H - (y1 - y0) / sc) / 2;
    draw_text(144, 16, "MAP");
    for (i = 0; i < game_num_levels; i++) {
        const Level *lv = &game_levels[i];
        int rx, ry, rw, rh, here = i == game.level;
        if (lv->area != cur->area || !(game.seen[i >> 5] & (1u << (i & 31)))) continue;
        rx = ax + (lv->ox - x0) / sc; ry = ay + (lv->oy - y0) / sc;
        rw = lv->w * 16 / sc; rh = (lv->h * 16 - HUD_H) / sc;
        map_rect(rx, ry, rw, rh, here ? 6 : 4);          /* an edge, then the inside */
        map_rect(rx + 1, ry + 1, rw - 2, rh - 2, here ? 3 : 2);
        if (lv->gate) {                                  /* the way out (a door) */
            int gx = rx + (lv->gate_x + 32) / sc, gy = ry + (lv->gate_y - HUD_H + 40) / sc;
            map_rect(gx - 2, gy - 3, 5, 6, lv->gate == 2 ? 12 : 7);
        }
    }
    {   /* her */
        int kx = ax + (cur->ox + (game.p.b.x >> 4) + PLAYER_W / 2 - x0) / sc;
        int ky = ay + (cur->oy + (game.p.b.y >> 4) - HUD_H + game.p.b.h / 2 - y0) / sc;
        map_rect(kx - 2, ky - 2, 5, 5, 1);
        map_rect(kx - 1, ky - 1, 3, 3, 15);
    }
    if (game_village(&game) >= 0) {
        draw_text(112, 220, "P: CARRY ON");
        draw_text(36, 236, "FIRE: BACK TO THE VILLAGE");
    } else draw_text(112, 228, "P: CARRY ON");
}

/* what the shop's or game over's screen shows: it is drawn again when this changes */
static int shop_key(void)
{
    if (game.mode == MODE_OVER) return 1 << 30 | game.over_cur;
    return game.shop_cur | game.shop_msg << 3 | game.gold << 6 | game.lives << 20 | game.blade << 24 | game.potion << 27;
}
