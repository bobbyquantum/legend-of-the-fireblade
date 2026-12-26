/* The HUD */

static struct { int hearts, magic, right, boss, note, credits; u32 score; } hud;
static short boss_bar;                      /* px of the boss's bar: it fills up after his name */
static short coin_blink;
static void hud_reset(void) { memset(&hud, -1, sizeof(hud)); boss_bar = 1 << 14; }

static void bar(int x, int y, int cells_, int px, int pal)
{
    int i;
    put(x, y, pal << 12 | NFIX_BAR_LEFT);
    for (i = 0; i < cells_; i++, px -= 8) put(x + 1 + i, y, pal << 12 | (NFIX_BAR_FILL + (px >= 8 ? 8 : px > 0 ? px : 0)));
    put(x + 1 + cells_, y, pal << 12 | NFIX_BAR_RIGHT);
}

static void credit_line(int y)              /* "CREDIT 02", or what to do about there being none */
{
    char b[16];
    int c = credits_now(), i;
    static const char t[] = "CREDIT ";
    if (c == FREE_PLAY) { small(30, y, NPAL_GREY, "FREE PLAY"); return; }
    for (i = 0; t[i]; i++) b[i] = t[i];
    num(b + i, c, 2, '0');
    small(30, y, NPAL_GREY, b);
}

static void hud_note(const char *s)         /* a line of text in the HUD's place */
{
    blank(0, 1, 40, 3);
    big_mid(2, NPAL_WHITE, s);
}

static void update_hud(void)
{
    char b[12];
    int i, k, bhp = -1;
    const char *note = 0;
    int note_id = -1;
    if (game.credits) { k = game_credits_note(&game); note_id = 1000 + k; note = k < 0 ? "" : credits_notes[k]; }
    else if (dying() && game.ask) { note_id = 2000 + game.ask; note = game.ask == ASK_USE ? ASK_LINE_USE : ASK_LINE_KEEP; }
    else if (game.talk_t > 0 && game_levels[game.level].area < village_talk_areas) {
        note_id = game_levels[game.level].area * 2 + game.talk - 1; note = village_talk[note_id];
    }
    if (note_id != hud.note) {
        hud_reset();
        blank(0, 0, 40, 5); blank(0, 24, 40, 4);
        hud.note = note_id;
        if (note) hud_note(note);
    }
    if (game.demo) {                        /* (the words come and go) */
        k = (blanks >> 5) & 1;
        if (k != coin_blink) {
            coin_blink = k;
            blank(10, 6, 20, 2);
            if (k) big_mid(6, NPAL_GOLD, credits_now() ? "PRESS START" : "INSERT COIN");
        }
    }
    if (note) return;
    if (!game.demo && hud.score != score) {
        hud.score = score;
        small(1, 1, NPAL_RED, "SCORE"); small(7, 1, NPAL_WHITE, num(b, score, 7, ' '));
        small(16, 1, NPAL_RED, "HI"); small(19, 1, NPAL_WHITE, num(b, score > save.best[0].score ? score : save.best[0].score, 7, ' '));
    }
    k = credits_now();
    if (hud.credits != k) { hud.credits = k; credit_line(1); }
    k = game.p.hp | game.max_hp << 5 | game.half << 10;
    if (k != hud.hearts) {
        hud.hearts = k;
        for (i = 0; i < 10; i++) {
            int t = i >= game.max_hp ? 0 : i >= game.p.hp ? NFIX_HEART_EMPTY : game.half && i == game.max_hp - 1 ? NFIX_HEART_HALF : NFIX_HEART_FULL;
            put(1 + i, 2, t ? NPAL_HEARTS << 12 | t : ' ');
            put(1 + i, 3, t ? NPAL_HEARTS << 12 | (t + 1) : ' ');
        }
    }
    if (game.has_fire && (k = game.magic | game.has_ice << 8) != hud.magic) {
        if ((hud.magic ^ k) >> 8) icon(12, 2, game.has_ice ? NFIX_ICON_ICE : NFIX_ICON_FIRE);
        hud.magic = k;
        bar(14, 3, 6, game.magic * 48 / T_MAGIC_MAX, NPAL_MAGIC);
    }
    k = game.gold | game.lives << 16 | game.inf_lives << 24 | game.potion << 25;
    if (k != hud.right) {
        if (hud.right == -1) icon(24, 2, NFIX_ICON_GOLD);
        hud.right = k;
        big(26, 2, NPAL_GOLD, num(b, game.gold, 4, ' '));
        put(30, 3, game.potion ? NPAL_RED << 12 | '+' : ' ');
        for (i = 0; i < MAX_LIVES; i++) {   /* her head for each extra life (one and "--": they never end) */
            int t = game.inf_lives ? i == 2 : i < game.lives;
            put(38 - i, 2, t ? NPAL_ICONS << 12 | NFIX_LIFE : ' ');
            put(38 - i, 3, t ? NPAL_ICONS << 12 | (NFIX_LIFE + 1) : ' ');
        }
        if (game.inf_lives) big(37, 2, NPAL_WHITE, "--");
    }
    /* the boss: his name as he comes on, then his bar, at the foot of the screen */
    k = -1;
    if (game.boss >= 0 && game.e[game.boss].state == ES_ALIVE) {
        const Enemy *e = &game.e[game.boss];
        if (e->ai == BA_ROAR && !e->phase2) { k = 2000 + ((blanks >> 3) & 1); boss_bar = 0; }
        else {
            bhp = (u32)e->hp * 200 / e->max_hp;
            if (boss_bar < bhp) { bhp = boss_bar; boss_bar += 4; }
            k = bhp;
        }
        if (k != hud.boss) {
            if (hud.boss < 0 || (hud.boss >= 2000 && k < 2000)) {
                blank(0, 24, 40, 4);
                small_mid(24, NPAL_FIRE, boss_titles[e->boss]);
                if (k < 2000) icon(4, 25, NFIX_ICON_SKULL);
            }
            hud.boss = k;
            if (k < 2000) bar(6, 26, 25, bhp, NPAL_BOSS);
            else small_mid(24, k & 1 ? NPAL_WHITE : NPAL_FIRE, boss_titles[e->boss]);
        }
    } else if (hud.boss != -1) { hud.boss = -1; blank(0, 24, 40, 4); }
}
