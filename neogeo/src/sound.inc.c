/* Music and effects */

static int cur_tune = -1, quiet;
static void music(int t)
{
    if (t < 0 || t == cur_tune) return;
    cur_tune = t;
    sound(quiet ? SND_STOP_MUSIC : SND_TUNE + t);
}
static int dying(void) { return game.mode == MODE_PLAY && game.p.state == PS_DEAD; }
static void hush(void)                      /* the music dies away with her, and is back when she is */
{
    static int hushed;
    if (dying() == hushed) return;
    hushed = !hushed;
    if (hushed) { sound(SND_FADE_MUSIC); cur_tune = -1; }
    else if (game.mode == MODE_PLAY) music(stage_music[game.stage]);
}
static void update_sfx(int sfx)
{
    static const u8 first[] = {             /* the important ones first: at most three a tick */
        SFX_PLAYER_DIE, SFX_BOSS_DIE, SFX_PLAYER_HURT, SFX_PICKUP, SFX_THUNDER, SFX_ROCK_SLAM,
        SFX_WIND_GUST, SFX_BOSS_TELEGRAPH, SFX_BOSS_HIT, SFX_ENEMY_DIE, SFX_SHOT_HIT, SFX_SLASH_HIT,
        SFX_FIRE_CAST, SFX_ICE_CAST, SFX_CARD_ADVANCE, SFX_ROLL, SFX_SLASH, SFX_JUMP, SFX_LAND };
    int i, n = 3;
    if (!sfx || quiet) return;
    for (i = 0; i < (int)sizeof(first) && n; i++) if (sfx & 1 << first[i]) { sound(SND_SFX + first[i]); n--; }
}
