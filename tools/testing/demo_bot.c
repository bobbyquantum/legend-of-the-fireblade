/* Records Kaela's part in the demos (levels/demo_moves.txt, played when the title is left alone): she makes her way
 * through a level, or fights a boss, showing as many of her moves as she can. As in the credits (credits_bot.c) she
 * tries out many short plans on a copy of the game and starts on the best one.
 *
 * Usage: demo_bot DEMO SECONDS [SEED]   prints the demo's runs (see demo_bot.sh), and on stderr how it went.
 *        demo_bot check                 plays all the recordings, and tells whether they still hold (check_demos.sh) */
#include "show.h"

extern const short area_route[];

/* ---- the way through the level: world px waypoints (tools/levels/rooms.py), as the playtest bot's */
static const short *route;
static int route_n, way[64];                /* px from each waypoint to the last */

static void find_route(const Game *g)
{
    int i, area = game_levels[g->level].area;
    route = 0; route_n = 0;
    for (i = 0; area && area_route[i] >= 0; i += 2 + area_route[i + 1] * 2)
        if (game_levels[area_route[i]].area == area) { route_n = area_route[i + 1]; route = &area_route[i + 2]; }
    for (i = route_n - 2; i >= 0; i--)
        way[i] = way[i + 1] + abs(route[i * 2 + 2] - route[i * 2]) + abs(route[i * 2 + 3] - route[i * 2 + 1]);
}

/* px still to go, by way of waypoint *wp (moved on when she gets to it) */
static int to_go(const Game *g, int *wp)
{
    const Level *l = &game_levels[g->level];
    int x = l->ox + (g->p.b.x >> 4) + PLAYER_W / 2, y = l->oy + (g->p.b.y >> 4) + g->p.b.h - HUD_H + 8, d;
    for (;;) {
        d = abs(route[*wp * 2] - x) + abs(route[*wp * 2 + 1] - y);
        if (d > 40 || !g->p.b.on_ground || *wp + 1 >= route_n) return d + way[*wp];
        ++*wp;
    }
}

/* ---- how good a plan is */
static int used[PS_SPIN + 1];               /* the tick each move was last seen, */
static int times[PS_SPIN + 1];              /* and how often */
static int still;                           /* ticks she has stood about */
static int far, end;                        /* px of the whole way, and the ticks she has for it: she needn't hurry past a fight */
#define DOOR 60                             /* px before the way's end where the demo is over: she doesn't go out */

static int over(const Game *g)              /* the demo has ended, or the level is done */
{
    return !g->demo || g->mode != MODE_PLAY;
}

static int try_plan(Game *g, int wp)
{
    int room = g->level, t, score = 0, hp = g->p.hp, foes = alive(g), was = g->p.state, d, turns = 0, face = g->p.facing;
    int seen = 0, idle = still, boss = g->boss, gold = g->gold, go, best = boss < 0 ? to_go(g, &wp) : 0, taken = g->taken;
    for (t = 0; t < AHEAD; t++) {
        const Player *q = &g->p;
        game_tick(g, 0);
        if (over(g)) return score - 60000;          /* she died, or took something that brings up a card */
        if (q->hp < hp) score -= (hp - q->hp) * (2500 - t * 10);
        hp = q->hp;
        d = alive(g);
        if (g->level != room) { room = g->level; foes = d; }        /* (the next room's) */
        if (d < foes) score += (foes - d) * (300 - t);
        foes = d;
        if (boss >= 0 && g->e[boss].state != ES_ALIVE) return score + 20000 - t * 10;
        if (g->gold > gold) { score += 60; gold = g->gold; }
        if (g->taken != taken) { score += 400; taken = g->taken; }
        if (boss < 0) {
            d = to_go(g, &wp);
            if (d < best) best = d;
        }
        if (q->state != was) {
            if (q->state != PS_NORMAL && q->state != PS_HURT && q->state != PS_LAND && !(seen & 1 << q->state)) {
                /* a move not seen for a while, or hardly at all */
                d = g->demo_t - used[q->state];
                score += (d > 400 ? 400 : d) * (180 - t) / 200 / (1 + times[q->state] / 3);
                seen |= 1 << q->state;
            }
            was = q->state;
        }
        if (q->facing != face) { face = q->facing; if (++turns > 1) score -= boss >= 0 ? 15 : 60; }
        if (q->state == PS_NORMAL && q->b.on_ground && abs(q->b.vx) < 8) { if (++idle > 30) score -= 6; }
        else idle = 0;
        if (q->state == PS_LEDGE && q->timer > 20) score -= 8;
        if ((q->b.y >> 4) < HUD_H + 4) score -= 8;                  /* behind the HUD */
    }
    if (boss >= 0) {
        const Enemy *b = &g->e[boss];
        d = abs((b->b.x >> 4) + b->b.w / 2 - (g->p.b.x >> 4) - PLAYER_W / 2) - b->b.w / 2 - PLAYER_W / 2;
        return score - abs(d - 40);
    }
    /* on her way: keeping up with the clock counts, running ahead of it hardly does */
    go = far - (g->demo_t * (far / 16) / end) * 16;             /* where she should be by now */
    d = to_go(g, &wp);
    if (d > go) score -= (d - go) * 4;
    return score - (d + best) / 2;
}

/* ---- the recordings, played by the game as they are: do they still hold? */
static int check(void)
{
    static Game g;
    int n, k, bad = 0;
    for (n = 0; n < game_num_demos; n++) {
        const unsigned short *m = game_demos[n].moves;
        int ticks = 0, t, hp, hurt = 0, foes, boss, room, felled = 0, wp = 0, start = 0, best = 0, ok;
        for (k = 0; m[k]; k++) ticks += m[k] >> 6;
        game_init(&g);
        game_start_demo(&g, n);
        find_route(&g);
        foes = alive(&g); hp = g.p.hp; boss = g.boss; room = g.level;
        if (boss < 0) start = best = to_go(&g, &wp);
        for (t = 0; t < ticks; t++) {
            game_tick(&g, 0);
            if (over(&g)) break;
            if (g.p.hp < hp) hurt += hp - g.p.hp;
            hp = g.p.hp;
            k = alive(&g);
            if (g.level != room) { room = g.level; foes = k; }
            if (k < foes) felled += foes - k;
            foes = k;
            if (boss < 0 && (k = to_go(&g, &wp)) < best) best = k;
        }
        /* good enough to show: she comes through nearly unhurt, beats the boss, or gets on (half a px a tick) and fights */
        ok = ticks && t == ticks && hurt <= 2 && (boss >= 0 ? foes == 0 : start - best >= ticks / 2 && felled >= 6);
        printf("demo %d (stage %d): %d of %d ticks, hurt %d, dealt %d, ", n, game_demos[n].stage, t, ticks, hurt, felled);
        if (boss >= 0) printf(foes ? "the boss still stands: " : "the boss beaten: ");
        else printf("%d px on her way: ", start - best);
        puts(ok ? "ok" : "OUT OF STEP");
        if (!ok) bad = 1;
        else {                                  /* and at its end, back to the title */
            game_tick(&g, 0);
            if (g.mode != MODE_TITLE) { printf("demo %d does not go back to the title\n", n); bad = 1; }
        }
    }
    return bad;
}

int main(int argc, char **argv)
{
    static Game g, now;
    static Plan best, p, last;
    static unsigned char out[8000];
    int demo = argc > 1 ? atoi(argv[1]) : 0, plans = getenv("PLANS") ? atoi(getenv("PLANS")) : 1200;
    int n = 0, i, k, have = 0, hurt = 0, hp, first, wp = 0, done = 0;
    if (argc > 1 && !strcmp(argv[1], "check")) return check();
    rng = (argc > 3 ? atoi(argv[3]) : 1) * 2654435761u + demo * 7919u + 1;
    game_init(&g);
    game_start_demo(&g, demo);
    find_route(&g);
    end = 50 * (argc > 2 ? atoi(argv[2]) : 30);
    if (g.boss < 0) far = to_go(&g, &wp);
    for (i = 0; i <= PS_SPIN; i++) used[i] = -400;
    first = alive(&g); hp = g.p.hp;
    while (n < end && !done) {
        int score, best_score = -(1 << 30);
        now = g;
        for (k = 0; k < plans; k++) {
            next_plan(&p, &last, &best, k, plans, have);
            g = now;
            set_moves(&g, &p);
            score = try_plan(&g, wp);
            if (score > best_score) { best_score = score; best = p; }
        }
        g = now;
        set_moves(&g, &best);
        for (i = 0; i < STEP && n < end; i++) {
            int was = g.p.state;
            game_tick(&g, 0);
            if (over(&g)) { fprintf(stderr, "demo %d: she fell at tick %d\n", demo, n); return 1; }
            out[n++] = best.in[i];
            if (g.boss < 0 && to_go(&g, &wp) < DOOR) done = 1;
            if (g.p.hp < hp) hurt += hp - g.p.hp;
            hp = g.p.hp;
            if (g.p.state != was) { used[g.p.state] = g.demo_t; times[g.p.state]++; }
            still = g.p.state == PS_NORMAL && g.p.b.on_ground && abs(g.p.b.vx) < 8 ? still + 1 : 0;
            if (g.demo_t % 25 == 0 && getenv("TRACE"))
                fprintf(stderr, "%4d go %d room %d x %3d y %3d state %2d hp %d foes %d wp %d\n", g.demo_t, g.boss < 0 ? to_go(&g, &wp) : 0, g.level, g.p.b.x >> 4, g.p.b.y >> 4, g.p.state, g.p.hp, alive(&g), wp);
            if (g.boss >= 0 && g.e[g.boss].state != ES_ALIVE) done = 1;
            if (done) break;
        }
        rest_of(&last, &best);
        have = 1;
    }
    if (done) for (i = 0; i < (g.boss < 0 ? 40 : T_BOSS_DIE + 40); i++) out[n++] = 0;       /* he falls, and she stands there a moment */
    print_runs(out, n);
    fprintf(stderr, "demo %d: %d ticks, hurt %d, foes' health %d -> %d; moves:", demo, n, hurt, first, alive(&g));
    for (i = 1; i <= PS_SPIN; i++) if (times[i]) fprintf(stderr, " %s %d", move_names[i], times[i]);
    fputc('\n', stderr);
    return 0;
}
