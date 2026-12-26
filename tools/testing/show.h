/* What the show-off players share (credits_bot.c, demo_bot.c): plans made of her moves, played on a copy of the game as
 * its recording, and the best one's inputs written down as runs of ticks and keys. */
#ifndef SHOW_H
#define SHOW_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "game.h"

#define AHEAD 130       /* ticks of a plan */
#define STEP  10        /* ...of which this many are played before thinking again */
#define UP (IN_UP | IN_JUMP)

typedef struct { unsigned char in[AHEAD]; } Plan;

static unsigned rng = 1;
static int rnd(int n) { rng = rng * 1103515245u + 12345u; return (int)((rng >> 16) % (unsigned)n); }

static int put(Plan *p, int t, int in, int n)
{
    while (n-- > 0 && t < AHEAD) p->in[t++] = in;
    return t;
}

static int add_move(Plan *p, int t)
{
    static const int dirs[3] = { IN_LEFT, 0, IN_RIGHT };
    int side = rnd(4) ? IN_RIGHT : IN_LEFT, dir = dirs[rnd(3)], n, k;
    switch (rnd(20)) {
    case 0: return put(p, t, 0, 10 + rnd(30));                      /* a look round */
    case 1: case 2: case 3: return put(p, t, side, 12 + rnd(36));   /* run */
    case 4: case 5: case 6: case 7:                                 /* a jump, held toward what she may catch hold of */
        t = put(p, t, side | UP, 14 + rnd(14));
        t = put(p, t, side, 10 + rnd(24));
        return rnd(2) ? put(p, t, side | UP, 3) : t;                /* (and up onto it) */
    case 8: t = put(p, t, UP, 4); return put(p, t, 0, 20);          /* up from a ledge */
    case 9:                                                         /* roll */
        t = put(p, t, side, 4);
        t = put(p, t, side | IN_DOWN, 2);
        return put(p, t, side, 18);
    case 10: case 11: case 12:                                      /* the combo */
        t = put(p, t, side, 1 + rnd(4));
        n = 1 + rnd(3);
        for (k = 0; k < n; k++) { t = put(p, t, IN_ATTACK, 2); t = put(p, t, 0, 9 + rnd(3)); }
        return t;
    case 13:                                                        /* a rising slash */
        t = put(p, t, dir | UP, 4 + rnd(10));
        t = put(p, t, dir | UP | IN_ATTACK, 2);
        return put(p, t, dir, 16 + rnd(16));
    case 14:                                                        /* the plunge */
        t = put(p, t, dir | UP, 14 + rnd(12));
        t = put(p, t, dir, rnd(8));
        t = put(p, t, IN_DOWN | IN_ATTACK, 2);
        return put(p, t, dirs[rnd(3)], 20 + rnd(10));
    case 15:                                                        /* a fireball */
        t = put(p, t, side, 2);
        t = put(p, t, side | IN_DOWN | IN_ATTACK, 2);
        return put(p, t, 0, 14);
    case 16:                                                        /* the rising flame strike */
        t = put(p, t, side, 2);
        t = put(p, t, IN_DOWN, 2);
        t = put(p, t, side | IN_DOWN | IN_ATTACK, 2);
        return put(p, t, dir, 30);
    case 17:                                                        /* the flame dash */
        t = put(p, t, side, 2);
        t = put(p, t, 0, 2);
        return put(p, t, side, 14 + rnd(12));
    case 18:                                                        /* the whirlwind cut */
        t = put(p, t, IN_ATTACK, T_SPIN_CHARGE + 4);
        return put(p, t, 0, 24);
    default: return put(p, t, side, 4);
    }
}

/* the plan becomes the recording of a copy of the game, which it is then played on */
static unsigned short moves[AHEAD + 2];
static void set_moves(Game *g, const Plan *p)
{
    int i;
    for (i = 0; i < AHEAD; i++) moves[i] = 1 << 6 | p->in[i];
    moves[AHEAD] = 0;
    g->tape = moves; g->tape_left = 0;
}

/* the next plan to try: the last one going on, that or the best so far with a change of mind part way, or a new one */
static void next_plan(Plan *p, const Plan *last, const Plan *best, int k, int plans, int have)
{
    int t = 0;
    if (k == 0 && have) { *p = *last; return; }
    if (k < plans / 4 && have) { *p = *last; t = rnd(AHEAD); }
    else if (k < plans / 2) { *p = *best; t = rnd(AHEAD); }
    while (t < AHEAD) t = add_move(p, t);
}

/* what is left of the plan once its first STEP ticks are played */
static void rest_of(Plan *last, const Plan *best)
{
    memmove(last->in, best->in + STEP, AHEAD - STEP);
    memset(last->in + AHEAD - STEP, 0, STEP);
}

static int alive(const Game *g)             /* the health left in everyone who's against her */
{
    int i, n = 0;
    for (i = 0; i < g->num_enemies; i++) if (g->e[i].state == ES_ALIVE) n += g->e[i].hp;
    return n;
}

static void print_runs(const unsigned char *in, int n)      /* as the scripts in tools/testing: "12 RJ" */
{
    int i, k, b;
    for (i = 0; i < n; i += k) {
        for (k = 1; i + k < n && in[i + k] == in[i]; k++) ;
        printf("%d ", k);
        if (!in[i]) putchar('-');
        else for (b = 0; b < 6; b++) if (in[i] & 1 << b) putchar("LRUDJA"[b]);
        putchar('\n');
    }
}

static const char *const move_names[] = { "", "slash", "hurt", "roll", "cast", "ledge", "climb", "dash", "lower", "vault", "land",
                                          "charge", "rise", "plunge", "spin" };
#endif
