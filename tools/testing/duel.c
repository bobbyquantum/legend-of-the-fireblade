/* The playtest bot's boss player: see duel.h. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "game.h"
#include "duel.h"

#define QUEUE (DUEL_AHEAD + 128)

typedef struct { unsigned char in[DUEL_AHEAD]; } Plan;

static unsigned rng = 1;
static int react = -1, plans, dodge;
static unsigned char queue[QUEUE];          /* inputs already decided on: the next one first */
static unsigned char queue_hit[QUEUE];      /* ...and whether the plan they came from had a hit in it */
static int queued;
static Plan last;                           /* the last plan, less what has been handed out: the first one tried */
static int have_last;
static int foreseen;                        /* the plan this tick's input came from had a hit in it */

/* what hit her, by boss phase, his attack and what it was */
#define MAX_TALLY 64
static struct { int phase, ai, atk, what, count, forced; } tally[MAX_TALLY];
static int tallies;

static int rnd(int n)
{
    rng = rng * 1103515245u + 12345u;
    return (int)((rng >> 16) % (unsigned)n);
}

void duel_reset(unsigned seed)
{
    rng = seed * 2654435761u + 1;
    queued = 0; have_last = 0; foreseen = 0;
    if (react < 0) react = getenv("BOT_REACT") ? atoi(getenv("BOT_REACT")) : DUEL_REACT;
    if (react < 1) react = 1;
    dodge = getenv("BOT_DODGE") != 0;
    plans = getenv("BOT_PLANS") ? atoi(getenv("BOT_PLANS")) : DUEL_PLANS;
}

/* ---- plans */

static int put(Plan *p, int t, int in, int n)
{
    while (n-- > 0 && t < DUEL_AHEAD) p->in[t++] = in;
    return t;
}

/* one move, from tick t of the plan on: returns the tick after it */
static int add_move(const Game *g, Plan *p, int t)
{
    static const int dirs[3] = { IN_LEFT, 0, IN_RIGHT };
    int side = rnd(2) ? IN_LEFT : IN_RIGHT, dir = dirs[rnd(3)], n, k;
    switch (rnd(dodge ? 7 : g->has_fire ? 15 : 12) - 1) {
    case -1: return put(p, t, IN_DOWN, 6 + rnd(24));                /* duck */
    case 0: return put(p, t, 0, 4 + rnd(16));                       /* wait */
    case 1: case 2: return put(p, t, side, 4 + rnd(28));            /* run */
    case 3:                                                         /* jump, high or low */
        t = put(p, t, dir | IN_JUMP, 3 + rnd(20));
        return put(p, t, dir, 8 + rnd(24));
    case 4: case 5:                                                 /* roll */
        t = put(p, t, side, 1 + rnd(6));
        t = put(p, t, side | IN_DOWN, 2);
        return put(p, t, side, 10 + rnd(10));
    case 6: case 7:                                                 /* turn to a side, a combo */
        t = put(p, t, side, 1 + rnd(3));
        n = 1 + rnd(3);
        for (k = 0; k < n; k++) { t = put(p, t, IN_ATTACK, 2); t = put(p, t, 0, 9 + rnd(3)); }
        return t;
    case 8:                                                         /* a combo, the way she faces */
        n = 1 + rnd(3);
        for (k = 0; k < n; k++) { t = put(p, t, 0, 1); t = put(p, t, IN_ATTACK, 2); t = put(p, t, 0, 8 + rnd(3)); }
        return t;
    case 9:                                                         /* a jump and a blow in the air */
        t = put(p, t, dir | IN_JUMP, 4 + rnd(16));
        t = put(p, t, dir | IN_JUMP | IN_ATTACK, 2);
        return put(p, t, dir, 10 + rnd(16));
    case 10:                                                        /* a jump and a plunge */
        t = put(p, t, dir | IN_JUMP, 10 + rnd(16));
        t = put(p, t, dir, rnd(12));
        t = put(p, t, IN_DOWN | IN_ATTACK, 2);
        return put(p, t, dirs[rnd(3)], 12 + rnd(10));
    case 11:                                                        /* a fireball */
        t = put(p, t, side, 1);
        t = put(p, t, side | IN_DOWN | IN_ATTACK, 2);
        return put(p, t, 0, 10);
    case 12:                                                        /* the rising flame strike */
        t = put(p, t, side, 2);
        t = put(p, t, IN_DOWN, 2);
        t = put(p, t, side | IN_DOWN | IN_ATTACK, 2);
        return put(p, t, dir, 24);
    default:                                                        /* the flame dash */
        t = put(p, t, side, 2);
        t = put(p, t, 0, 2);
        return put(p, t, side, 8 + rnd(12));
    }
}

static void make_plan(const Game *g, Plan *p, int from)
{
    int t = from;
    while (t < DUEL_AHEAD) t = add_move(g, p, t);
}

/* ---- trying a plan */

/* one tick ahead, against a boss who shows nothing new: a stalking one goes on stalking */
static void tick_ahead(Game *g, int in)
{
    Enemy *b = &g->e[g->boss];
    if (b->ai == BA_MOVE && b->ai_t > 0) b->ai_t = 0;
    game_tick(g, in);
}

/* how good the plan is, played from g as it stands (g is left changed) */
static int try_plan(Game *g, const Plan *p, int *hit)
{
    int t, score = 0, hp = g->p.hp, bhp = g->e[g->boss].hp, gap;
    const Enemy *b;
    *hit = 0;
    for (t = 0; t < DUEL_AHEAD; t++) {
        tick_ahead(g, p->in[t]);
        if (g->mode != MODE_PLAY || g->p.state == PS_DEAD) { *hit = 1; return score - 60000; }
        b = &g->e[g->boss];
        if (b->state != ES_ALIVE) return score + 40000 - t * 20;
        if (b->hp < bhp) { score += (bhp - b->hp) * (400 - t * 2); bhp = b->hp; }
        if (g->p.hp < hp) { score -= (hp - g->p.hp) * (3000 - t * 12); hp = g->p.hp; *hit = 1; }
    }
    /* near enough to strike next, and not in a corner */
    b = &g->e[g->boss];
    gap = abs((b->b.x >> 4) + b->b.w / 2 - (g->p.b.x >> 4) - PLAYER_W / 2) - b->b.w / 2 - PLAYER_W / 2;
    score -= abs(gap - 40);
    if ((g->p.b.x >> 4) < 64 || (g->p.b.x >> 4) > game_levels[g->level].w * TILE - 64 - PLAYER_W) score -= 40;
    if (dodge) return score + abs(gap - 40) - abs(gap - 90);     /* (only staying out of harm's way) */
    if (g->magic < T_MAGIC_COST) score -= 20;
    return score;
}

int duel_input(Game *g)
{
    static Game seen, ahead;
    static Plan best, p;
    int i, k, in, hit, best_hit = 0, score, best_score = -(1 << 30);
    while (queued < react) { queue_hit[queued] = 0; queue[queued++] = 0; }        /* (the fight's first moments: still taking it in) */
    if (queued < react + DUEL_STEP) {
        seen = *g;
        /* what is already decided on happens first */
        for (i = 0; i < queued && g->mode == MODE_PLAY && g->e[g->boss].state == ES_ALIVE && g->p.state != PS_DEAD; i++)
            tick_ahead(g, queue[i]);
        if (i == queued && g->mode == MODE_PLAY && g->e[g->boss].state == ES_ALIVE && g->p.state != PS_DEAD) {
            ahead = *g;
            for (k = 0; k < plans; k++) {
                if (k == 0 && have_last) p = last;
                else if (k < plans / 4 && have_last) { p = best; make_plan(g, &p, rnd(DUEL_AHEAD)); }  /* a change of mind part way */
                else make_plan(g, &p, 0);
                score = try_plan(g, &p, &hit);
                *g = ahead;
                if (score > best_score) { best_score = score; best = p; best_hit = hit; }
            }
        } else { memset(&best, 0, sizeof best); have_last = 0; }
        *g = seen;
        for (i = 0; i < DUEL_STEP; i++) { queue_hit[queued] = best_hit; queue[queued++] = best.in[i]; }
        memmove(last.in, best.in + DUEL_STEP, DUEL_AHEAD - DUEL_STEP);
        memset(last.in + DUEL_AHEAD - DUEL_STEP, 0, DUEL_STEP);
        have_last = 1;
    }
    in = queue[0]; foreseen = queue_hit[0];
    queued--;
    memmove(queue, queue + 1, queued);
    memmove(queue_hit, queue_hit + 1, queued);
    if (getenv("BOT_SLOP") && rnd(100) < atoi(getenv("BOT_SLOP"))) in = g->prev_input;
    return in;
}

/* ---- what hit her */

static int dealt[6][PS_DEAD + 1];           /* what she took off him, by what he was doing and what she was */

void duel_watch(const Game *before, const Game *after)
{
    const Enemy *b;
    int i, what = -1;
    if (before->boss >= 0 && before->boss == after->boss && before->e[before->boss].state == ES_ALIVE
        && after->e[after->boss].hp < before->e[before->boss].hp)
        dealt[before->e[before->boss].ai][after->p.state] += before->e[before->boss].hp - after->e[after->boss].hp;
    if (before->boss < 0 || (after->p.hp >= before->p.hp && after->deaths == before->deaths)) return;
    b = &before->e[before->boss];
    if (b->state != ES_ALIVE) return;
    if (after->deaths == before->deaths)        /* the shot that burst on her (none: his blow or his body) */
        for (i = 0; i < MAX_SHOTS; i++)
            if (before->s[i].active && before->s[i].hostile && !after->s[i].active
                && abs((before->s[i].x >> 4) + SHOT_W / 2 - (before->p.b.x >> 4) - PLAYER_W / 2) < 28) what = before->s[i].type;
    if (after->deaths != before->deaths && after->p.hp >= before->p.hp) return;    /* (counted when the blow landed) */
    for (i = 0; i < tallies; i++)
        if (tally[i].phase == b->phase2 && tally[i].ai == b->ai && tally[i].atk == b->atk && tally[i].what == what) break;
    if (i == tallies) {
        if (tallies == MAX_TALLY) return;
        tally[tallies].phase = b->phase2; tally[tallies].ai = b->ai; tally[tallies].atk = b->atk; tally[tallies].what = what;
        tallies++;
    }
    tally[i].count++;
    tally[i].forced += foreseen;
}

void duel_report(void)
{
    static const char *const ais[] = { "stalking", "winding up", "striking", "resting", "roaring", "stunned" };
    static const char *const shots[] = { "fire", "ice", "rock", "gust", "bolt", "shard", "orb", "mark", "root", "water" };
    static const char *const moves[] = { "a shot or none", "blows", "hurt", "roll", "casting", "ledge", "climb", "dash", "lower", "vault",
                                         "landing", "charging", "rising strike", "plunge", "whirlwind" };
    int i, k;
    for (i = 0; i < 6; i++)
        for (k = 0; k <= PS_SPIN; k++) {
            if (dealt[i][k]) printf("    dealt %d while %s, by %s\n", dealt[i][k], ais[i], moves[k]);
            dealt[i][k] = 0;
        }
    for (i = 0; i < tallies; i++)
        printf("    hit %dx (%d forced) in phase %d by %s, while %s (attack %d)\n", tally[i].count, tally[i].forced,
               tally[i].phase + 1, tally[i].what < 0 ? "his blow or body" : tally[i].what < 10 ? shots[tally[i].what] : "?",
               ais[tally[i].ai], tally[i].atk);
    tallies = 0;
}
