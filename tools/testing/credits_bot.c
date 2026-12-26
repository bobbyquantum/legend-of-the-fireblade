/* Records Kaela's part in the credits (levels/credits_moves.txt): she keeps pace with the camera, climbs the names,
 * fights what comes at her, and shows as many of her moves as she can. Like the boss player (duel.c) she tries out many
 * short plans on a copy of the game and starts on the best one; what makes one good here is what is fun to watch.
 *
 * Usage: credits_bot ROOM [SEED]   prints the room's runs (see credits_bot.sh), and on stderr how the show went.
 *        credits_bot check         plays the recording: does she still come through them unhurt? (check_credits.sh)
 * PLANS=n: how many plans to try each time (1200); TRACE=1: where she is, twice a second. */
#include "show.h"

static int used[PS_SPIN + 1];               /* the tick each move was last seen, */
static int times[PS_SPIN + 1];              /* and how often */
static int still;                           /* ticks she has stood about */

/* where on the screen she should be: she wanders from one side to the other, not in step with anything */
static int want_x(const Game *g)
{
    int t = g->credits_t, a = t % 700, b = t % 430;
    a = a < 350 ? a : 700 - a; b = b < 215 ? b : 430 - b;
    return 70 + a * 90 / 350 + b * 60 / 215;
}

static int letters_under(const Game *g)     /* she stands on a name, or a role */
{
    return g->p.b.on_ground && (g->p.b.y >> 4) + PLAYER_H < 14 * TILE;
}

/* the last room's last act: she stands and reads the notice, till someone runs in */
#define READ_X  26                          /* where, on the screen */
static int last_act(const Game *g) { return g->credits == game_num_credits && g->credits_t > game_credits[g->credits - 1].stop - 60; }

static int try_plan(Game *g, const Plan *p)
{
    int t, score = 0, room = g->credits, hp = g->p.hp, foes = alive(g), was = g->p.state, x, d, turns = 0, face = g->p.facing;
    int seen = 0, idle = still;
    for (t = 0; t < AHEAD; t++) {
        const Player *q = &g->p;
        game_tick(g, 0);
        if (g->credits != room) break;
        x = (q->b.x >> 4) + PLAYER_W / 2 - g->cam_x;
        if (q->hp < hp) { score -= 2500 - t * 10; hp = q->hp; }
        else hp = q->hp;
        d = alive(g);
        if (d < foes) score += (foes - d) * (260 - t);
        foes = d;
        if (last_act(g)) {
            d = abs(x - READ_X);
            if (g->credits_t < game_credits[room - 1].cue + 30) {
                score -= d > 6 ? 4 + d / 8 : q->state != PS_NORMAL || q->b.vx ? 4 : 0;
                if (d <= 6 && q->facing < 0) score -= 2;
            } else if (foes == 0) score -= q->state != PS_NORMAL || q->b.vx ? 6 : 0;
            if (x > 200) score -= 20;
            continue;
        }
        if (x < 20) score -= (20 - x) * 6;
        else if (x > 296) score -= (x - 296) * 6;
        d = abs(x - want_x(g));
        if (d > 40) score -= (d - 40) / 12;
        if ((q->b.y >> 4) < HUD_H + 4) score -= 12;                 /* behind the HUD */
        if (letters_under(g)) score += 3;
        if (q->state != was) {
            if (q->state != PS_NORMAL && q->state != PS_HURT && q->state != PS_LAND && !(seen & 1 << q->state)) {
                /* a move not seen for a while, or hardly at all */
                d = g->credits_t - used[q->state];
                score += (d > 400 ? 400 : d) * (180 - t) / 200 / (1 + times[q->state] / 3);
                seen |= 1 << q->state;
            }
            was = q->state;
        }
        if (q->facing != face) { face = q->facing; if (++turns > 1) score -= 60; }
        if (q->state == PS_NORMAL && q->b.on_ground && abs(q->b.vx) < 8) { if (++idle > 45) score -= 5; }
        else idle = 0;
        if (q->state == PS_LEDGE && q->timer > 30) score -= 8;
    }
    return score;
}

static int check(void)                      /* the credits as recorded, start to end */
{
    static Game g;
    int room = 0, hp = 0, hurt = 0, bad = 0;
    game_init(&g);
    game_open_credits(&g);
    do {
        if (g.credits != room) { room = g.credits; hp = g.p.hp; hurt = 0; }
        game_tick(&g, 0);
        if (g.credits == room && g.p.hp < hp) hurt += hp - g.p.hp;
        hp = g.p.hp;
        if (g.credits != room || g.mode != MODE_PLAY) {
            printf("credits room %d: hurt %d: %s\n", room - 1, hurt, hurt ? "OUT OF STEP" : "ok");
            if (hurt) bad = 1;
        }
    } while (g.mode == MODE_PLAY);
    if (room != game_num_credits) { printf("they end after room %d of %d\n", room, game_num_credits); bad = 1; }
    return bad;
}

int main(int argc, char **argv)
{
    static Game g, now;
    static Plan best, p, last;
    static unsigned char out[4000];
    int room = argc > 1 ? atoi(argv[1]) : 0, plans = getenv("PLANS") ? atoi(getenv("PLANS")) : 1200;
    int n = 0, i, k, have = 0, hurt = 0, hp, foes, on = 0, first;
    if (argc > 1 && !strcmp(argv[1], "check")) return check();
    rng = (argc > 2 ? atoi(argv[2]) : 1) * 2654435761u + room * 7919u + 1;
    game_init(&g);
    game_open_credits(&g);
    /* on to the room, whatever is recorded so far */
    while (g.credits - 1 != room) game_tick(&g, 0);
    for (i = 0; i <= PS_SPIN; i++) used[i] = -400;
    first = alive(&g);
    hp = g.p.hp;
    while (g.credits - 1 == room && g.mode == MODE_PLAY) {
        int score, best_score = -(1 << 30);
        now = g;
        for (k = 0; k < plans; k++) {
            next_plan(&p, &last, &best, k, plans, have);
            g = now;
            set_moves(&g, &p);
            score = try_plan(&g, &p);
            if (score > best_score) { best_score = score; best = p; }
        }
        g = now;
        set_moves(&g, &best);
        for (i = 0; i < STEP && g.credits - 1 == room && g.mode == MODE_PLAY; i++) {
            int was = g.p.state;
            game_tick(&g, 0);
            out[n++] = best.in[i];
            if (g.credits - 1 != room || g.mode != MODE_PLAY) break;
            if (g.p.hp < hp) hurt++;
            hp = g.p.hp;
            if (letters_under(&g)) on++;
            if (g.p.state != was) { used[g.p.state] = g.credits_t; times[g.p.state]++; }
            still = g.p.state == PS_NORMAL && g.p.b.on_ground && abs(g.p.b.vx) < 8 ? still + 1 : 0;
            if (g.credits_t % 25 == 0 && getenv("TRACE"))
                fprintf(stderr, "%4d x %3d y %3d state %2d hp %d foes %d\n", g.credits_t, (g.p.b.x >> 4) - g.cam_x, g.p.b.y >> 4, g.p.state, g.p.hp, alive(&g));
        }
        rest_of(&last, &best);
        have = 1;
    }
    foes = room == game_num_credits - 1 ? 0 : alive(&now);
    printf("room %d\n", room);
    print_runs(out, n);
    fprintf(stderr, "room %d: %d ticks, %d on the letters, hurt %d times, foes' health %d -> %d; moves:", room, n, on, hurt, first, foes);
    for (i = 1; i <= PS_SPIN; i++) if (times[i]) fprintf(stderr, " %s %d", move_names[i], times[i]);
    fputc('\n', stderr);
    return 0;
}
