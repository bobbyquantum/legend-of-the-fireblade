/* Test builds (make test): a script in place of the joystick, a freeze at tick TEST_FREEZE, and the timings and the
 * game's state sent out of the serial port there (tools/check.sh reads them). XCFLAGS adds:
 *   -DTEST_SKILL=2     in Old School (SKILL_*)
 *   -DTEST_POTION      with a revive potion in her bag */

#ifdef FIREBLADE_TEST
#include "state_sum.h"
#define NREC 1024
static struct { u16 tick, ticks, game, draw, blit, blanks; } rec[NREC];     /* a picture: lines each part of it took */
static int nrec;
static int script_pos, script_left;
static u32 ticks_from, drawn_from, drawn_to;
static int ticks_due;

static u32 now_lines(void)
{
    u32 b;
    int l;
    do { b = blanks; l = beam_line(); } while (b != blanks);
    return b * 313 + l;
}

static void ser_dump(void)
{
    int i;
    for (i = nrec > NREC ? nrec - NREC : 0; i < nrec; i++) {
        ser_num(rec[i & (NREC - 1)].tick); ser_num(rec[i & (NREC - 1)].ticks); ser_num(rec[i & (NREC - 1)].game);
        ser_num(rec[i & (NREC - 1)].draw); ser_num(rec[i & (NREC - 1)].blit); ser_num(rec[i & (NREC - 1)].blanks);
        ser_putc('\n');
    }
    /* the game's state, to compare with the same inputs' on another machine (tools/host_run.c) */
    ser_text("state x ", game.p.b.x); ser_text("state y ", game.p.b.y); ser_text("state hp ", game.p.hp);
    ser_text("state gold ", game.gold); ser_text("state level ", game.level); ser_text("state rest ", state_sum(&game));
    ser_putc('E'); ser_putc('\n');
}

static void test_start(void)
{
#ifdef TEST_SKILL
    game.skill = TEST_SKILL;
#endif
    if (TEST_STAGE) game_warp(&game, TEST_STAGE);
#ifdef TEST_POTION
    game.potion = 1;
#endif
    if (TEST_DEMO) game_start_demo(&game, TEST_DEMO - 1);
    script_left = test_script[0];
}

static int test_input(int input)            /* the script's, whatever the joystick says */
{
    while (script_left == 0 && test_script[script_pos * 2 + 2] >= 0) script_left = test_script[++script_pos * 2];
    input = script_left > 0 ? test_script[script_pos * 2 + 1] : 0;
    if (script_left > 0) script_left--;
    return input;
}

static int test_over(void) { return game.tick >= TEST_FREEZE; }

static void test_ticks(int n) { ticks_from = now_lines(); ticks_due = n; }
static void test_drawing(void) { drawn_from = now_lines(); }
static void test_drawn(void) { drawn_to = now_lines(); }

static void test_shown(void)
{
    static u32 was;
    int i = nrec++ & (NREC - 1);
    rec[i].tick = game.tick; rec[i].ticks = ticks_due;
    rec[i].game = drawn_from - ticks_from; rec[i].draw = drawn_to - drawn_from; rec[i].blit = now_lines() - drawn_to;
    rec[i].blanks = blanks - was; was = blanks;
    if (test_over()) { ser_dump(); for (;;) {} }
}

#else                                       /* the game itself: nothing of it */
static void test_start(void) {}
static int test_input(int input) { return input; }
static int test_over(void) { return 0; }
static void test_ticks(int n) { (void)n; }
static void test_drawing(void) {}
static void test_drawn(void) {}
static void test_shown(void) {}
#endif
