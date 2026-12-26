/* Which of a tick's effects is heard: only one plays at a time */

static const u8 sfx_priority[] = {          /* most important first */
    SFX_PLAYER_DIE, SFX_BOSS_DIE, SFX_PLAYER_HURT, SFX_PICKUP, SFX_THUNDER, SFX_ROCK_SLAM,
    SFX_WIND_GUST, SFX_BOSS_TELEGRAPH, SFX_BOSS_HIT, SFX_ENEMY_DIE, SFX_SHOT_HIT, SFX_SLASH_HIT,
    SFX_FIRE_CAST, SFX_ICE_CAST, SFX_CARD_ADVANCE, SFX_ROLL, SFX_SLASH, SFX_JUMP, SFX_LAND };

static int first_sfx(int sfx)               /* of the bits set in sfx (Game.sfx); -1 none */
{
    int i;
    if (sfx)
        for (i = 0; i < (int)sizeof(sfx_priority); i++)
            if (sfx & 1 << sfx_priority[i]) return sfx_priority[i];
    return -1;
}
