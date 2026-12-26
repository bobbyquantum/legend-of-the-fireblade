/* Checks Kaela's death with the master logic: how long it takes, what fire can hurry, the revive potion's question and
 * both of its answers, on the ground and out of a pit. Exits 1 if anything is off.
 *
 * Build and run: check_death.sh.
 */
#include <stdio.h>
#include <string.h>
#include "game.h"

static Game g;
static int fails;

enum { FOREST = 7, ORC = 5 };               /* stages: open ground, a boss's arena */

static void hold(int in, int n) { while (n--) game_tick(&g, in); }

static void check(int ok, const char *what)
{
    printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
    fails += !ok;
}

/* on her last heart, a hostile shot on her; nobody else about (a boss stays) */
static void start(int stage, int potion)
{
    game_init(&g);
    game_warp(&g, stage);
    if (g.boss < 0) g.num_enemies = 0;
    hold(0, 30);
    g.p.hp = 1; g.p.invuln = 0; g.safe = 0; g.potion = potion;
}

static void shoot(int x, int y, int vx, int hostile)
{
    Shot *s = &g.s[0];
    memset(s, 0, sizeof *s);
    s->active = 1; s->type = SH_ROCK; s->hostile = hostile;
    s->x = x; s->y = y; s->vx = vx; s->life = 200;
}

static void kill(void) { shoot(g.p.b.x, g.p.b.y + 20 * 16, 8, 1); }

/* ticks till she is no longer dying, or is asked; -1 never. fire: pressed every other tick */
static int dying(int fire)
{
    int i;
    for (i = 0; i < 600; i++) {
        if (g.mode != MODE_PLAY || (i > 5 && g.p.state != PS_DEAD) || g.ask) return i;
        game_tick(&g, fire && (i & 1) ? IN_ATTACK : 0);
    }
    return -1;
}

static void press(int in) { hold(in, 2); hold(0, 2); }

int main(void)
{
    int n, m, x, lives;

    start(FOREST, 0); lives = g.lives; kill(); hold(0, 3);
    check(g.p.state == PS_DEAD && g.p.hp == 0 && g.lives == lives, "her last heart: she is dying, no life gone yet");
    check(game_village(&g) < 0, "no slipping off to the village meanwhile");
    n = dying(0);
    printf("      the death: %d ticks\n", n);
    check(n >= 150 && n <= 250, "it takes three to five seconds");
    check(g.lives == lives - 1 && g.deaths == 1 && g.p.hp == g.max_hp && g.p.state == PS_NORMAL, "then a life, and the checkpoint");
    start(FOREST, 0); kill(); m = dying(1);
    printf("      hurried: %d ticks\n", m);
    check(m >= 100 && m < n, "fire hurries the end of it, not the fall");

    start(FOREST, 1); lives = g.lives; kill(); dying(0);
    check(g.ask == ASK_USE && g.potion, "a potion in her bag: she's asked");
    x = g.p.b.x; hold(0, 500);
    check(g.ask == ASK_USE, "...and it waits");
    press(IN_ATTACK);
    check(!g.ask && !g.potion && g.p.hp == g.max_hp && g.lives == lives && g.deaths == 0 && g.p.b.x == x && g.p.invuln > 0,
          "use it: up where she fell, all her hearts, no life lost");
    hold(0, 60); check(g.p.state == PS_NORMAL, "...and on her feet");

    start(FOREST, 1); kill(); dying(0); hold(0, 40);
    press(IN_RIGHT); check(g.ask == ASK_KEEP, "right: the other answer");
    press(IN_LEFT); check(g.ask == ASK_USE, "left: back");
    press(IN_UP | IN_JUMP); press(IN_ATTACK);
    check(!g.ask && g.potion && g.lives == lives - 1 && g.deaths == 1, "keep it: a life lost, the potion still hers");
    kill(); g.p.hp = 1; g.p.invuln = 0; dying(0);
    check(g.ask == ASK_USE, "...and asked again the next time");

    start(FOREST, 1); kill(); dying(1);
    for (n = 0; n < 100; n++) hold(n & 1 ? IN_ATTACK : 0, 4);
    check(g.ask == ASK_USE && g.potion, "hammering fire from the fight on answers nothing");

    start(FOREST, 1); g.lives = 0; kill(); dying(0); hold(0, 40); press(IN_DOWN); press(IN_ATTACK);
    check(g.mode == MODE_OVER && g.potion, "keep it with no extra life left: game over, the potion still hers");

    start(FOREST, 1); lives = g.lives; g.p.b.y = (game_levels[g.level].h * TILE + 40) << 4; n = dying(0);
    check(g.ask == ASK_USE && n < 120, "fallen out of the world on her last heart: asked too, sooner");
    hold(0, 40); press(IN_ATTACK);
    check(!g.potion && g.lives == lives && g.p.hp == g.max_hp && g.p.b.x >> 4 == g.check_x, "use it: at the checkpoint, no life lost");

    start(ORC, 0); g.e[g.boss].hp = 1; g.e[g.boss].ai = BA_MOVE; g.e[g.boss].hurt = 0; kill(); hold(0, 2);
    check(g.p.state == PS_DEAD, "the orc's arena: dying");
    hold(0, 30);
    shoot(g.e[g.boss].b.x + 300, g.e[g.boss].b.y + 300, 8, 0); g.s[0].type = SH_FIRE; g.s[0].payload = 4; g.e[g.boss].hurt = 0; g.e[g.boss].ai = BA_RECOVER; g.e[g.boss].ai_t = 0; hold(0, 30);
    check(g.e[g.boss].state != ES_ALIVE && g.p.hp == 1 && g.p.state != PS_DEAD, "her own last shot fells him: she gets up, the win is hers");

    printf(fails ? "%d FAILED\n" : "all good\n", fails);
    return fails != 0;
}
