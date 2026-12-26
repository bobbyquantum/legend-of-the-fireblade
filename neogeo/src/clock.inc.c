/* The clock: runs the ticks that have come up, and says how far it is to the next */

#ifdef FIREBLADE_TEST
static int script_pos, script_left = -1;
static int script_tick(void)
{
    int in;
    if (script_left < 0) script_left = test_script[0];
    while (script_left == 0 && test_script[script_pos * 2 + 2] >= 0) script_left = test_script[++script_pos * 2];
    in = script_left > 0 ? test_script[script_pos * 2 + 1] : 0;
    if (script_left > 0) script_left--;
    return in;
}
#endif

static int run_ticks(int player)            /* player: his controls, or none; -> the sounds the ticks made */
{
    int sfx = 0, n;
    u8 head;
    __asm volatile ("move.w #0x2700,%%sr" : : : "cc");
    head = tick_head; part = clock_ >> 8;
    __asm volatile ("move.w #0x2000,%%sr" : : : "cc");
    n = (u8)(head - tick_tail);
    if (n > 4) { tick_tail = head - 4; n = 4; }
    for (; n && game.serial == shown_serial; n--) {
        int in = tick_in[tick_tail++ & 15];
        keep_places();
#ifdef FIREBLADE_TEST
        in = script_tick();
#endif
        game_tick(&game, player ? in : 0);
        sfx |= game.sfx;
        if (player) score_tick();
#ifdef FIREBLADE_TEST
        if (test_over(&game)) break;
#endif
    }
    facing_left = game.p.facing < 0;
    return sfx;
}
static void forget_ticks(void) { tick_tail = tick_head; keep_places(); }

static void play_frame(void)                /* a frame of whatever the game is doing */
{
    if (game.mode == MODE_PLAY) {
        LAP(0);
        render(); end_objs();
        LAP(3);
        update_hud();
        LAP(4);
    } else if (game.mode == MODE_MAP) update_map();
    else if (game.mode == MODE_SHOP && shop_shown != shop_key()) {
        shop_shown = shop_key();
        blank(4, 16, 32, 5); draw_shop();
    }
#ifdef FIREBLADE_TEST
    TOUT->frames++;
    if (game.mode == MODE_PLAY) {
        static u16 b;
        static short serial = -1;
        static u32 done;
        u32 n = line_now() - done;
        if (serial == game.serial) {
            TOUT->played++;
            if (blanks != b) TOUT->late++;
            if (n > TOUT->worst) TOUT->worst = n;
        }
        show();
        serial = game.serial; b = blanks; done = line_now();
        LAP(5);
        return;
    }
#endif
    show();
}
