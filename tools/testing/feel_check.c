/* Checks Kaela's handling with the master logic: each case presses a few
 * buttons and looks at what she does, and the jump and the roll are measured
 * (the levels are built round them). Exits 1 if anything is off.
 *
 * Build and run: check_feel.sh.
 */
#include <stdio.h>
#include <string.h>
#include "game.h"

static Game g;
static int fails;

/* a level's start, on open ground, nobody about */
static void start(int stage)
{
    game_init(&g);
    game_warp(&g, stage);
    g.num_enemies = 0; g.boss = -1;
    for (int i = 0; i < 30; i++) game_tick(&g, 0);
}

static void hold(int in, int n)
{
    while (n--) game_tick(&g, in);
}

static void check(int ok, const char *what)
{
    printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
    fails += !ok;
}

/* one grunt, dx px from her, that walks towards her and does not strike */
static Enemy *dummy(int dx)
{
    Enemy *e = &g.e[0];
    memset(e, 0, sizeof *e);
    g.num_enemies = 1;
    e->type = ET_WALKER; e->state = ES_ALIVE; e->hp = e->max_hp = 99; e->facing = -1; e->ai = GA_WALK; e->ai_t = 9999;
    e->b.w = ENEMY_W; e->b.h = ENEMY_H;
    e->b.x = g.p.b.x + dx * 16; e->b.y = g.p.b.y + (PLAYER_H - ENEMY_H) * 16;
    return e;
}

static int jump_height(int ticks)
{
    int y0 = g.p.b.y, top = y0, i;
    for (i = 0; i < 80; i++) {
        game_tick(&g, i < ticks ? IN_UP | IN_JUMP : 0);
        if (g.p.b.y < top) top = g.p.b.y;
    }
    return (y0 - top) >> 4;
}

int main(void)
{
    int x, i, h, n, wood = 4, fire = 42;

    start(wood); x = g.p.b.x;
    hold(IN_RIGHT | IN_DOWN, 1);
    check(g.p.state == PS_ROLL && g.p.facing == 1, "right + down from standing: rolls right");
    for (n = 1; g.p.state == PS_ROLL; n++) hold(0, 1);
    x = (g.p.b.x - x) >> 4;
    printf("      the roll: %d px in %d ticks\n", x, n);
    check(x >= 52 && x <= 58 && n <= 20, "the roll's length is as the low gaps need it");
    check(g.p.b.h == PLAYER_H, "she is up again after it");
    hold(IN_LEFT | IN_DOWN, 1); hold(IN_LEFT, 12);
    check(g.p.state == PS_ROLL && g.p.facing == -1, "a dodge pressed as the last one ends comes, the other way");

    start(wood); hold(IN_DOWN, 1);
    check(g.p.state == PS_NORMAL && g.p.b.h == DUCK_H && g.p.frame == KF_DUCK, "down: ducks");
    n = (g.p.b.y >> 4) + g.p.b.h; hold(0, 2);
    check(g.p.b.h == PLAYER_H && (g.p.b.y >> 4) + g.p.b.h == n, "let go: stands up, feet where they were");

    start(wood);
    for (i = 0, n = 0; i < 60; i++) {           /* mashing, faster than the blows come */
        int c = g.p.combo, t = g.p.timer;
        hold(i % 6 == 0 ? IN_ATTACK : 0, 1);
        if (g.p.state == PS_SLASH && (g.p.combo != c || g.p.timer < t)) n++;
    }
    printf("      mashing fire for 60 ticks: %d blows\n", n);
    check(n >= 5, "mashed presses are not lost");

    start(wood); hold(IN_ATTACK, 1); hold(0, 6);
    hold(IN_LEFT | IN_DOWN, 1); hold(IN_LEFT, 4);
    check(g.p.state == PS_ROLL && g.p.facing == -1, "a dodge pressed during a blow comes as soon as it has landed");

    start(wood); hold(IN_RIGHT | IN_DOWN, 1); hold(IN_RIGHT, 9); hold(IN_RIGHT | IN_UP | IN_JUMP, 5);
    check(g.p.b.vy < -64 && g.p.b.h == PLAYER_H, "a jump pressed in a roll comes out of it");

    start(wood); h = jump_height(40); printf("      jump held: %d px\n", h);
    check(h >= 5 * TILE && h < 6 * TILE - 4, "a held jump clears 5 rows and not 6");
    start(wood); h = jump_height(3); printf("      jump tapped: %d px\n", h);
    check(h < 3 * TILE, "a tapped jump is a hop");

    start(fire); hold(IN_RIGHT | IN_DOWN, 3); hold(IN_RIGHT | IN_DOWN | IN_ATTACK, 1);
    check(g.p.state == PS_CAST && g.p.b.h == PLAYER_H, "down-forward, then fire: a fireball, not a roll");
    start(fire); hold(IN_RIGHT, 20); hold(IN_RIGHT | IN_DOWN, 3); hold(IN_RIGHT | IN_DOWN | IN_ATTACK, 1);
    check(g.p.state == PS_CAST, "...running too");
    start(fire); hold(IN_RIGHT, 4); hold(IN_DOWN, 3); hold(IN_RIGHT | IN_DOWN, 2); hold(IN_RIGHT | IN_DOWN | IN_ATTACK, 1);
    check(g.p.state == PS_RISE, "forward, down, down-forward + fire: the rising strike");

    start(wood); dummy(30); hold(IN_RIGHT | IN_DOWN, 1); h = g.p.hp;
    for (i = 0; i < 24; i++) hold(IN_RIGHT, 1);
    check(g.p.hp == h, "rolls through a grunt and out of the far side unhurt");

    start(wood); hold(IN_DOWN, 2); h = g.p.hp;
    g.s[0] = (Shot){ 1, SH_SHARD, 1, g.p.b.x + 60 * 16, ((g.p.b.y >> 4) + g.p.b.h - 46) * 16, -56, 0, 60, 0, 0 };
    hold(IN_DOWN, 40);
    check(g.p.hp == h, "ducks a knife thrown at her head");
    start(wood); h = g.p.hp;
    g.s[0] = (Shot){ 1, SH_SHARD, 1, g.p.b.x + 60 * 16, ((g.p.b.y >> 4) + g.p.b.h - 46) * 16, -56, 0, 60, 0, 0 };
    hold(0, 40);
    check(g.p.hp == h - 1, "...and is hit by it standing");

    start(wood);                                /* a plank under her, 5 rows up */
    {
        const Level *l = &game_levels[g.level];
        int plank = 0, tx = g.p.b.x >> 8, ty = ((g.p.b.y >> 4) + PLAYER_H) / TILE - 5;
        while (l->coll[plank] != COLL_ONEWAY) plank++;
        for (i = -1; i <= 3; i++) g.room[ty * l->w + tx + i] = plank;
        g.p.b.y = (ty * TILE - PLAYER_H) * 16; g.p.b.on_ground = 1;
        hold(0, 5); x = g.p.b.y;
        hold(IN_DOWN, 4); hold(0, 20);
        check(g.p.b.y == x, "down on a plank: ducks, stays on it");
        hold(IN_DOWN, 2); hold(0, 3); hold(IN_DOWN, 2); hold(0, 30);
        check(g.p.b.y >> 4 == (x >> 4) + 5 * TILE && g.p.b.on_ground, "down twice: drops through it");
    }

    start(wood);                                /* a dead end too low to stand in, just ahead */
    {
        const Level *l = &game_levels[g.level];
        int rock = 0, tx = (g.p.b.x >> 8) + 3, ty = ((g.p.b.y >> 4) + PLAYER_H) / TILE;
        while (l->coll[rock] != COLL_SOLID) rock++;
        for (i = 0; i < 6; i++) g.room[(ty - 3) * l->w + tx + i] = rock;
        g.room[(ty - 1) * l->w + tx + 5] = g.room[(ty - 2) * l->w + tx + 5] = rock;
        hold(IN_RIGHT | IN_DOWN, 1); hold(IN_RIGHT, 100);
        check(g.p.state == PS_ROLL, "a dead end too low to stand in: she's still rolling");
        hold(IN_LEFT, 60);
        check(g.p.state == PS_NORMAL && g.p.b.h == PLAYER_H, "...and rolls back out of it when she's turned round");
    }

    printf(fails ? "%d FAILED\n" : "all good\n", fails);
    return fails != 0;
}
