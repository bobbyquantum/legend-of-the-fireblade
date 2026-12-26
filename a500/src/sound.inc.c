/* Sound: which effect plays, and which tune */

static int cur_tune = -1;

static void update_music(void)
{
    int want = stage_music[game.stage];
    if (want < 0 || want == cur_tune) return;
    cur_tune = want;
    music_on = 0;
    mod_stop();
    TIMED("tune ");
    inflate(tune_data[want], tune_buf, tune_size[want]);
    TIMED("unpacked ");
    mod_play(tune_buf, 1);
    music_on = 1;
}

static void update_sfx(int sfx)
{
    int s = first_sfx(sfx);
    if (s >= 0) sfx_wanted = s;
}
