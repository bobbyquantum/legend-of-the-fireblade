/* The keyboard, and the mouse button that quits */

static int key_esc, key_f, key_pause;

static void poll_keyboard(void)
{
    u8 icr = CIAA_ICR;                      /* reading it clears every flag in it, the system's timers' too */
    cia_eaten |= icr;
    if (icr & 0x08) {
        u8 raw = ~CIAA_SDR;
        int code = (raw >> 1) | ((raw & 1) << 7);
        int l = beam_line();
        CIAA_CRA |= 0x40;                   /* handshake: SP low for ~85 us */
        while (beam_line() == l) {}
        l = beam_line();
        while (beam_line() == l) {}
        CIAA_CRA &= ~0x40;
        if (code == 0x45) key_esc = 1;
        if (code == 0x19) key_pause = 1;    /* P down */
        if (code >= 0x50 && code <= 0x59) key_f = code - 0x50 + 1;   /* F1..F10 down */
    }
}

/* F1..F10 on the title: straight to that level. 1 if she went */
static int warp_key(void)
{
    int level = key_f;
    key_f = 0;
    if (!level || game.mode != MODE_TITLE || level > num_level_stages) return 0;
    game_warp(&game, level_stage[level - 1]);
    return 1;
}

static int quit_pressed(void)
{
    return !(CUSTOM_W(POTGOR) & 0x0400) || key_esc;   /* right mouse button, port 1 */
}
