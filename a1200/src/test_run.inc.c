/* Test builds (make test): a script in place of the joystick, a freeze at tick TEST_FREEZE, and the timings shown in the
 * HUD there. XCFLAGS adds:
 *   -DTEST_SKILL=2     in Old School (SKILL_*)
 *   -DTEST_POTION      with a revive potion in her bag
 *   -DTEST_PAUSE       freeze on the pause map; =2: and back after 2 s
 *   -DTEST_PLAYONLY    the script is only the ticks spent playing (bot.c's BOT_DUMP_PLAY): cards and the map are clicked
 *                      through. With -DCUT_TEST, which shows the story's pictures too: a replay of the whole game
 *   -DTEST_VILLAGE     from the freeze off to the village, and freeze there; =2: and walk out of it, right */

#ifdef FIREBLADE_TEST
#include "test_inputs.h"
#define SCRIPT_TICK 64                      /* inputs2c.py's T */
static int frozen, script_pos, script_left;
static int max_lines, max_gfx, overruns, worst_tick;    /* lines of the longest frame, and of its drawing; frames too long */

/* start-up failed: lines 0-n white: largest free block, then red up to what we needed, 1 line per 4 KB */
static void fail_colour(u16 c, u32 need)
{
    u32 avail = AvailMem(MEMF_CHIP | MEMF_LARGEST) >> 12;
    u32 tot = AvailMem(MEMF_CHIP) >> 12;
    void *again = AllocMem(need, MEMF_CHIP);
    if (again) c = 0x00f;                   /* blue: a second try works */
    need >>= 12;
    CUSTOM_W(DMACON) = 0x0100;
    for (;;) {
        u32 v = CUSTOM_L(VPOSR), l = (v >> 8) & 0x1ff, h = v & 0xff;
        l = l < 0x2c ? 0 : l - 0x2c;
        CUSTOM_W(COLOR00) = h < 0x70 ? (l < avail ? 0xfff : 0) : h < 0xb0 ? (l < tot ? 0xff0 : 0) : (l < need ? c : 0);
    }
}

static void test_start(void)
{
    script_left = test_script[0];
#ifdef TEST_SKILL
    game.skill = TEST_SKILL;
#endif
    if (TEST_STAGE) game_warp(&game, TEST_STAGE);
#ifdef TEST_POTION
    game.potion = 1;
#endif
    if (TEST_DEMO) game_start_demo(&game, TEST_DEMO - 1);
}

static void script_next(void)
{
    while (script_left == 0 && test_script[script_pos * 2 + 2] >= 0) script_left = test_script[++script_pos * 2];
}

static int script_input(void)
{
    int in;
#ifdef TEST_PLAYONLY
    static int card_clock, was_play;
    if (game.mode != MODE_PLAY) {
        was_play = 0;
        return ++card_clock % 40 < 3 ? IN_ATTACK : 0;
    }
    if (!was_play) {                        /* "<tick> T": the tick this level started on when the script was made */
        script_next();
        if (test_script[script_pos * 2 + 1] == SCRIPT_TICK) { game.tick = script_left; script_left = 0; }
        was_play = 1;
    }
#endif
    script_next();
    in = script_left > 0 ? test_script[script_pos * 2 + 1] : 0;
    if (script_left > 0) script_left--;
    return in;
}

static void test_tick(int input)
{
    static u32 last_tod;
    u16 *r;
    int i;
    if (frozen) return;
    input = script_input();
#if defined(TEST_VILLAGE) && TEST_VILLAGE == 2
    if (game.tick >= TEST_FREEZE) input = IN_RIGHT;
#endif
    game_tick(&game, cut_frame(input));
    if (game.tick == 3) tod_start = cia_tod();
    r = rec[game.tick & (NREC - 1)];
    r[9] = frame_tod - last_tod;
    last_tod = frame_tod;
    for (i = 0, r[11] = 0; i < MAX_SHOTS; i++) r[11] += game.s[i].active;
    if (game.tick != TEST_FREEZE) return;
    frozen = 1;
    dropped = cia_tod() - tod_start - (TEST_FREEZE - 3);
    ser_dump();
#ifdef TEST_PAUSE
    key_pause = 1;
#endif
#ifdef TEST_VILLAGE
    game_go_village(&game);
    frozen = TEST_VILLAGE == 1;
#endif
}

static void test_paused(void)
{
#if defined(TEST_PAUSE) && TEST_PAUSE == 2
    static int frames;
    if (paused && ++frames == 100) key_pause = 1;
#endif
}

static void test_frame_begins(void)
{
    prof_t0 = beam_line();
    frame_tod = cia_tod();                  /* (here, not after the tick: that can fall on either side of the count) */
}

static int frame_lines(void)                /* of work since the frame began */
{
    int used = beam_line() - FRAME_LINE;
    return used < 0 ? used + 313 : used;
}

static void test_frame_drawn(void)
{
    int used = frame_lines();
    if (game.tick > 2 && !redrawn && used > max_gfx) max_gfx = used;
}

static void hud_line_bar(int row, int px)   /* px pixels (up to 300) of one of the HUD's lines */
{
    u8 *d = hud + HUD_X / 8 + row * HUD_LINE;
    int i, p;
    for (i = 0; i < px && i < 300; i++)
        for (p = 0; p < 4; p++) d[p * HUD_ROW + (i >> 3)] |= 0x80 >> (i & 7);
}

/* the timings in the HUD's rows, 1 px a raster line unless it says otherwise, and a red sky if a frame ever missed its
 * vertical blank. Ticks 0-2 are skipped. */
static void show_timings(void)
{
    int i;
    for (i = 0; i < 16 * HUD_LINE; i++) hud[i] = 0;     /* bare rows, so the bars can be measured */
    hud_line_bar(0, max_lines);             /* the worst frame, all of it */
    hud_line_bar(1, max_gfx);               /* its drawing alone */
    hud_line_bar(2, unpack_max[0]);         /* Kaela's longest unpacking, facing right */
    hud_line_bar(3, worst_tick / 4);        /* when the worst frame was: 4 ticks a px */
    hud_line_bar(4, unpack_max[1]);         /* ...and left */
    hud_line_bar(5, free_at_start >> 12);   /* largest free block before our allocations, 4 KB a px */
    hud_line_bar(6, prof_max[1]);           /* rows 6, 8, 10: the worst of parts 1, 2, 4 */
    hud_line_bar(7, free_after >> 12);      /* ...and after them */
    hud_line_bar(8, prof_max[2]);
    hud_line_bar(9, dropped);               /* frames dropped, 1 px each */
    hud_line_bar(10, prof_max[4]);
    for (i = 0; i < 5; i++)                 /* rows 11-15: the parts' mean, 4 px a line */
        if (prof_n[i]) hud_line_bar(11 + i, prof_sum[i] * 4 / prof_n[i]);
    if (overruns) for (i = 1; i < SKY_STEPS; i++) set_rgb(cl_sky[i], cl_sky[i] + 4, 0xff0000);
}

static void test_frame_done(void)
{
    int used;
    if (tune_changed) { tune_changed = 0; redrawn = 1; }
    used = frame_lines();
    if (game.tick > 2 && !redrawn && used > max_lines) { max_lines = used; worst_tick = game.tick; }
    if (used > 290 && !redrawn) overruns++;   /* ran into the next frame */
    if (frozen && game.serial == shown_serial) show_timings();
}

#else                                       /* the game itself: only the tick */
enum { frozen = 0 };
static void fail_colour(u16 c, u32 need) { (void)c; (void)need; }
static void test_start(void) {}
static void test_tick(int input) { game_tick(&game, cut_frame(input)); }
static void test_paused(void) {}
static void test_frame_begins(void) {}
static void test_frame_drawn(void) {}
static void test_frame_done(void) {}
#endif
