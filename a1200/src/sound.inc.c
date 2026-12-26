/* Sound: which effect plays, and which tune */

static int cur_tune = -1, tune_changed;

static void update_sound(void)
{
    int want = stage_music[game.stage], sfx = first_sfx(game.sfx);
    mod_hush(game.mode == MODE_PLAY && game.p.state == PS_DEAD);
    if (want >= 0 && want != cur_tune) {      /* (-1: a mid-level card, the level's tune plays on) */
        cur_tune = want;
        mod_stop();
        inflate(tune_data[want], tune_buf, tune_size[want]);
        tune_changed = 1;                   /* a slow frame, like a screen change */
        mod_play(tune_buf, 1);
    }
    if (sfx >= 0) mod_sfx(sfx);
}
