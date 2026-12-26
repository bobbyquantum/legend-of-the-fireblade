/* The score: what the game did in a tick, seen from here (game.c knows nothing of it) */

static u32 score;
static struct { u8 state[MAX_ENEMIES]; int gold, taken, serial, level; } seen;
static void score_keep(void)
{
    int i;
    for (i = 0; i < MAX_ENEMIES; i++) seen.state[i] = i < game.num_enemies ? game.e[i].state : 0;
    seen.gold = game.gold; seen.taken = game.taken; seen.serial = game.serial; seen.level = game.level;
}
static void score_tick(void)
{
    int i;
    if (game.serial == seen.serial && game.level == seen.level) {
        for (i = 0; i < game.num_enemies; i++)
            if (seen.state[i] == ES_ALIVE && game.e[i].state == ES_DYING)
                score += game.e[i].type == ET_BOSS ? 10000 : game.e[i].type == ET_FLYER ? 200 : 100;
        if (game.gold > seen.gold) score += (game.gold - seen.gold) * 10;
        if (game.taken & ~seen.taken) score += 1000;
    }
    score_keep();
}
