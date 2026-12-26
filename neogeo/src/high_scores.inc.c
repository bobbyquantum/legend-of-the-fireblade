/* Taking a name for the scores, and the table */

static int rank_of(u32 s) { int i; for (i = 0; i < NUM_SCORES; i++) if (s > save.best[i].score) return i; return -1; }

COLD static void default_scores(void)
{
    static const char names[NUM_SCORES][4] = { "KAE", "NEV", "FRE", "BOB", "ORC", "TRE", "WIS", "ELD" };
    int i, k;
    save.magic = SAVE_MAGIC;
    for (i = 0; i < NUM_SCORES; i++) {
        save.best[i].score = (NUM_SCORES - i) * 5000;
        for (k = 0; k < 4; k++) save.best[i].name[k] = names[i][k];
        save.best[i].stage = 0; save.best[i].skill = SKILL_OLD;
    }
}

static int score_row(int i) { return i ? 8 + i * 2 : 7; }
COLD static void draw_scores(int mark)
{
    int i, y;
    char b[12];
    big_mid(3, NPAL_FIRE, "THE BRAVEST OF ALL");
    for (i = 0; i < NUM_SCORES; i++) {
        const Score *s = &save.best[i];
        y = score_row(i);
        int pal = i == mark ? NPAL_GOLD : i == 0 ? NPAL_WHITE : NPAL_BLUE;
        num(b, i + 1, 1, ' ');
        big(5, y, pal, b);
        b[0] = s->name[0]; b[1] = s->name[1]; b[2] = s->name[2]; b[3] = 0;
        big(9, y, pal, b);
        big(14, y, pal, num(b, s->score, 7, ' '));
        big(24, y, pal, s->skill == SKILL_OLD ? "OLD SCHOOL" : s->skill == SKILL_STANDARD ? "STANDARD" : "STORY MODE");
    }
}

static u8 pressed_now(void)                 /* buttons and stick freshly down, for the arcade's own screens */
{
    static u8 before;
    u8 p = pad, f = p & ~before;
    before = p;
    return f;
}

COLD static void enter_name(void)
{
    static const char set[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ.!- ";
    int r = rank_of(score), i, at = 0, cur = 0, left = 30 * SECOND, hold = 0;
    if (r < 0) return;
    for (i = NUM_SCORES - 1; i > r; i--) save.best[i] = save.best[i - 1];
    save.best[r].score = score; save.best[r].stage = game.stage; save.best[r].skill = rules();
    for (i = 0; i < 4; i++) save.best[r].name[i] = 0;
    save.best[r].name[0] = 'A'; save.best[r].name[1] = save.best[r].name[2] = ' ';
    close_screen();
    draw_scores(r);
    small_mid(26, NPAL_GREY, "STICK: LETTER    A: NEXT");
    open_screen(20, 14);
    pressed_now();
    while (at < 3 && left--) {
        u8 p = pressed_now();
        int d = 0;
        char b[2];
        if (pad & 15) hold++; else hold = 0;
        if ((p & 9) || (hold > 20 && !(hold & 7) && (pad & 9))) d = 1;
        else if ((p & 6) || (hold > 20 && !(hold & 7) && (pad & 6))) d = -1;
        if (d) { cur = (cur + d + 30) % 30; sound(SND_BLIP); }
        save.best[r].name[at] = set[cur];
        if (p & 0xf0) { sound(SND_SFX + SFX_CARD_ADVANCE); at++; if (at < 3) save.best[r].name[at] = set[cur]; }
        b[1] = 0;
        for (i = 0; i < 3; i++) {
            b[0] = i > at ? ' ' : save.best[r].name[i];
            if (i == at && b[0] == ' ') b[0] = '_';
            big(9 + i, score_row(r), i == at && (blanks & 16) ? NPAL_WHITE : NPAL_GOLD, b);
        }
        show();
    }
    wait(60);
}
