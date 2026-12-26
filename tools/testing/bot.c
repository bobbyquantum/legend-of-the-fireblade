/* Playtest bot: plays each level stage with the master logic and reports
 * whether it gets through, how long it takes and how often it dies. It is a
 * plain reflex player (run right, jump walls and pits, slash what is near,
 * roll or jump away from incoming shots, cast when it has magic), so a stage
 * it cannot finish is probably too hard or broken for a person as well.
 * Bosses it fights with its eyes open (duel.c), unless BOT_REFLEX is set.
 *
 * Build: see check_bot.sh. Usage: bot [STAGE | full]   (default: every level stage; full: the whole game from the title)
 *
 * What it does can be changed from the environment:
 *   BOT_SEED=n     another performance          BOT_SLOP=n    n% of the time it repeats its last input
 *   BOT_REACT=n    the duellist's reaction, in ticks           BOT_PLANS=n   how many plans it tries out
 *   BOT_REFLEX=1   bosses by reflex too         BOT_DODGE=1   only dodges, for a minute
 *   BOT_TANK=1     only stands and strikes      BOT_LIVES=1   no endless lives
 *   BOT_SKILL=n    SKILL_*                      BOT_BLADE=n   the sword sharpened n times
 *   BOT_FINDS=n    n hearts found on the way    BOT_HP=n      n hearts, the boss as he is
 *   BOT_PHASE2=1   the boss starts on his second phase
 * and what it tells:
 *   BOT_DUMP=file  its inputs, as a test script (BOT_DUMP_PLAY=1, with full: only those of the levels)
 *   BOT_HITS=1     what hit whom, in a boss fight (boss_report.py)
 *   BOT_TRACE=1    where she is, every second   BOT_DEATHS=1  where she died
 */
#include <stdio.h>
#include <stdlib.h>
#include "game.h"
#include "duel.h"

extern const Level game_levels[];
extern const Stage game_stages[];
extern const int game_num_stages;
extern const short area_route[];

static const Game *G;       /* the game being played: its room's tiles as broken open so far */

static int solid(const Level *l, int px, int py)
{
    int tx = px >> 4, ty = py >> 4;
    if (tx < 0 || tx >= l->w) return 1;
    if (ty < 0) return 0;
    if (ty >= l->h) return 0;
    return l->coll[G->room[ty * l->w + tx]] != 0;
}

static int tile_at(const Level *l, int px, int py)
{
    int tx = px >> 4, ty = py >> 4;
    if (tx < 0 || tx >= l->w || ty < 0 || ty >= l->h) return 0;
    return G->room[ty * l->w + tx];
}

/* the area's route (world px waypoints, from tools/levels/rooms.py), or 0 */
static const short *route_of(int area, int *n)
{
    int i = 0;
    while (area_route[i] >= 0) {
        if (game_levels[area_route[i]].area == area) { *n = area_route[i + 1]; return &area_route[i + 2]; }
        i += 2 + area_route[i + 1] * 2;
    }
    return 0;
}
static int wp;              /* the next waypoint */
static int wp_stuck, wp_best, wp_again, wp_far;  /* times lost since getting to the furthest one, wp_far */

/* Extra sloppiness (percent) the full run adds after dying again and again at
 * one checkpoint, since a reflex player who always does the same thing
 * repeats the same death forever where a person would try something else. */
static int retry_slop;
static int spins;           /* whirlwind cuts let go this stage */

static int bot_input(const Game *g, unsigned *rng)
{
    const Level *l = &game_levels[g->level];
    const Player *p = &g->p;
    int px = (p->b.x >> 4) + PLAYER_W / 2, py = p->b.y >> 4, feet = py + p->b.h;
    int in = 0, i, dir = 1, near = 9999, near_dx = 0, boss = g->boss >= 0 && g->e[g->boss].state == ES_ALIVE;
    int k, hold_attack = 0, safe = 1, n_route = 0, tdx = 0, tdy = 0, lower = 0, higher = 0;
    const short *route = l->area ? route_of(l->area, &n_route) : 0;
    G = g;
    *rng = *rng * 1103515245u + 12345u;
    if (route && wp < n_route) {
        /* where the next waypoint is, from her feet (waypoints sit just above a floor) */
        int wx = l->ox + px, wy = l->oy + feet - HUD_H + 16 - 8;
        tdx = route[wp * 2] - wx; tdy = route[wp * 2 + 1] - wy;
        if (abs(tdx) < 16 && abs(tdy) < 26 && (p->b.on_ground || p->state == PS_LEDGE)) {
            wp++; wp_stuck = 0; wp_best = 1 << 30;
            if (wp < n_route) { tdx = route[wp * 2] - wx; tdy = route[wp * 2 + 1] - wy; }
        }
        if (abs(tdx) + abs(tdy) < wp_best) { wp_best = abs(tdx) + abs(tdy); wp_stuck = 0; }
        else wp_stuck++;
        dir = tdx > 4 ? 1 : tdx < -4 ? -1 : 0;
        higher = tdy < -24; lower = tdy > 56;
    }

    /* nearest living enemy */
    for (i = 0; i < g->num_enemies; i++) {
        const Enemy *e = &g->e[i];
        int ex = (e->b.x >> 4) + e->b.w / 2, dx = ex - px;
        int dy = ((e->b.y >> 4) + e->b.h / 2) - (py + PLAYER_H / 2);
        if (e->state != ES_ALIVE) continue;
        if (e->type != ET_BOSS && abs(dy) > 40) continue;      /* out of reach: ignore */
        if (abs(dx) + abs(dy) / 2 < near) { near = abs(dx) + abs(dy) / 2; near_dx = dx; }
    }
    if (boss) {
        const Enemy *b = &g->e[g->boss];
        int gap = abs(near_dx) - b->b.w / 2 - PLAYER_W / 2;      /* edge to edge */
        dir = near_dx > 0 ? 1 : -1;
        /* stand just inside sword reach; back off while it attacks */
        if (b->ai == BA_ACT || b->ai == BA_TELE) {
            if (gap < 48) in |= dir > 0 ? IN_LEFT : IN_RIGHT;
        } else if (gap > 20) in |= dir > 0 ? IN_RIGHT : IN_LEFT;
        else if (gap < 6) in |= dir > 0 ? IN_LEFT : IN_RIGHT;
        near = gap < 24 && b->ai != BA_ACT ? 0 : 9999;
        if (b->b.vy > 16 && b->ai == BA_ACT && abs(near_dx) < 112 && p->b.on_ground) {
            /* a flyer swooping at her: run at it and roll under */
            in = (in & ~(IN_LEFT | IN_RIGHT)) | (dir > 0 ? IN_RIGHT : IN_LEFT);
            if (p->b.vx > 8 || p->b.vx < -8) in |= IN_DOWN;
        } else if (b->b.vx != 0 && abs(near_dx) < 120 && (b->b.vx > 0) == (near_dx < 0) && p->b.on_ground) in |= IN_JUMP;
    } else if (route) {
        /* standing on a ledge's end right above the waypoint below: step off it (it would wait there for ever) */
        if (!dir && lower && p->b.on_ground && wp_stuck > 40) dir = tdx > 0 ? 1 : tdx < 0 ? -1 : p->facing;
        if (dir) in |= dir > 0 ? IN_RIGHT : IN_LEFT;
        else dir = p->facing;
        /* hanging: up if the way is up, else let go */
        if (p->state == PS_LEDGE) return (higher || abs(tdx) > 24) && !(g->prev_input & IN_UP) ? IN_UP : higher || abs(tdx) > 24 || (g->prev_input & IN_DOWN) ? 0 : IN_DOWN;   /* a fresh press lets go */
        /* the way is up and close: jump for it, holding on towards it (ledges are grabbed) */
        if (higher && abs(tdx) < 40 && p->b.on_ground) in |= IN_JUMP;
        /* lost (fell off the way, say): carry on from the waypoint nearest her that is not ahead of the one she was on */
        if (wp_stuck > 250) {
            int j, best = 1 << 30, bj = wp, wx = l->ox + px, wy = l->oy + feet - HUD_H + 8, last;
            /* lost again and again without getting any further (she fell past one, say): try the ones after it too */
            if (wp > wp_far) { wp_far = wp; wp_again = 0; }
            last = wp_far + (++wp_again > 3 ? wp_again / 2 : 0);
            for (j = 0; j <= last && j < n_route; j++) {
                int d = abs(route[j * 2] - wx) + 2 * abs(route[j * 2 + 1] - wy);
                if (d < best && !(wp_again > 3 && j == wp)) { best = d; bj = j; }
            }
            wp = bj; wp_stuck = 0; wp_best = 1 << 30;
        }
        /* falling hard: down, to roll out of the landing */
        if (!p->b.on_ground && p->b.vy >= T_MAX_FALL - 12 && (g->tick & 1)) in |= IN_DOWN;
        /* a low gap ahead (wall at head height, room at the floor): roll into it */
        if (p->b.on_ground && solid(l, px + dir * (PLAYER_W / 2 + 6), py + 8) && !solid(l, px + dir * (PLAYER_W / 2 + 6), feet - 8)
            && !solid(l, px + dir * (PLAYER_W / 2 + 6), feet - 24)) {
            if (p->b.vx > 8 || p->b.vx < -8) in |= IN_DOWN;
            else if ((g->tick & 31) < 14)   /* stopped against it: back off for a run-up, as a person would */
                in = (in & ~(IN_LEFT | IN_RIGHT | IN_JUMP)) | (dir > 0 ? IN_LEFT : IN_RIGHT);
        }
        /* gates: hit what can be broken */
        for (k = 4; k <= 20; k += 8) {
            int t = tile_at(l, px + dir * (PLAYER_W / 2 + k), feet - 8), u = tile_at(l, px + dir * (PLAYER_W / 2 + k), feet - 40);
            if (t == TILE_CRATE || u == TILE_CRATE || ((t == TILE_THORN || u == TILE_THORN) && g->has_fire)) {
                if ((g->tick & 3) == 0) in |= IN_ATTACK;
                in &= ~(IN_LEFT | IN_RIGHT);
                in |= dir > 0 ? IN_RIGHT : IN_LEFT;
            }
            if ((t == TILE_CRACK || u == TILE_CRACK) && g->has_dash && p->b.on_ground) {
                int ph = g->tick % 10;          /* the flame dash: tap forward twice */
                in &= ~(IN_LEFT | IN_RIGHT | IN_DOWN);
                if (ph < 2 || ph >= 4) in |= dir > 0 ? IN_RIGHT : IN_LEFT;
                hold_attack |= 2;               /* (no jumping at the wall) */
            }
        }
        /* a wall of fire: stand and cast until the water wave comes round */
        for (k = 4; k <= 52; k += 16) {
            int t = tile_at(l, px + dir * (PLAYER_W / 2 + k), feet - 8);
            if (t == TILE_BARRIER && g->has_ice && p->b.on_ground) {
                in &= ~(IN_LEFT | IN_RIGHT | IN_JUMP);
                if (p->facing != dir) in |= dir > 0 ? IN_RIGHT : IN_LEFT;
                else if ((p->b.vx > 8 || p->b.vx < -8) && p->state != PS_CHARGE) ;   /* stop first (down would roll) */
                else {                          /* hold down + fire to charge the ice, then forward and let go */
                    int ph = g->tick % 40;
                    if (ph == 0) in |= IN_DOWN;
                    else if (ph < 30) { in |= IN_DOWN | IN_ATTACK; hold_attack = 1; }
                    else if (ph < 32) in |= dir > 0 ? IN_RIGHT : IN_LEFT;
                }
                break;
            }
        }
        /* stuck: try a jump */
        if (wp_stuck > 120 && (wp_stuck & 31) < 8 && p->b.on_ground) in |= IN_JUMP;
    } else {
        in |= IN_RIGHT;
    }
    /* down while running rolls (casting too): never roll into a pit */
    for (k = 8; k <= 72; k += 16) if (!solid(l, px + dir * (PLAYER_W / 2 + k), feet + 2)) safe = 0;
    /* attack when something is in reach, face it first */
    if (near < 56) {
        if ((near_dx > 0) != (p->facing > 0) && near_dx != 0) in = (in & ~(IN_LEFT | IN_RIGHT)) | (near_dx > 0 ? IN_RIGHT : IN_LEFT);
        if ((g->tick & 3) == 0) in |= IN_ATTACK;
    } else if (safe && g->has_fire && g->magic >= T_MAGIC_COST && near < 200 && (p->facing > 0) == (near_dx > 0)
               && (g->tick & 15) == 0) {
        in |= IN_DOWN | IN_ATTACK;
    }
    /* the whirlwind cut (outside boss fights): now and then hold fire as a grunt comes, let go when it's close */
    if (g->has_spin && !boss && p->state != PS_LEDGE && p->state != PS_CLIMB) {
        if (p->hold > 0) {
            if (p->hold < T_SPIN_CHARGE || ((near > (g->has_fire ? 52 : 40) || !p->b.on_ground) && p->hold < 150)) {
                in = (in | IN_ATTACK) & ~IN_DOWN; hold_attack |= 1;
            } else in &= ~IN_ATTACK;
        } else if (near >= 72 && near < 180 && p->b.on_ground && p->state == PS_NORMAL && !(g->prev_input & IN_ATTACK)
                   && !higher && !lower && abs(tdy) < 24          /* (not on a climb: a person charges on the flat) */
                   && ((*rng >> 12) & 7) == 0) {
            in = (in | IN_ATTACK) & ~IN_DOWN; hold_attack |= 1;
        }
    }
    /* walls and pits ahead */
    if (!boss || near > 60) {
        int ahead = px + dir * (PLAYER_W / 2 + 10);
        if (solid(l, ahead, feet - 8) || solid(l, ahead, feet - 24)) in |= IN_JUMP;
        /* a pit: jump from its edge (the faster she runs, the earlier) */
        if (p->b.on_ground && !solid(l, ahead, feet + 2) && !solid(l, ahead, feet + 18)
            && !solid(l, ahead, feet + 34) && !lower) in |= IN_JUMP;
    }
    /* dodge hostile shots coming at her */
    for (i = 0; i < MAX_SHOTS; i++) {
        const Shot *s = &g->s[i];
        int sx, sy, dx;
        if (!s->active || !s->hostile) continue;
        sx = (s->x >> 4) + SHOT_W / 2; sy = (s->y >> 4) + SHOT_H / 2; dx = sx - px;
        if (s->type == SH_MARK) {               /* something will strike here: get out */
            if (abs(dx) < 28) in = (in & ~(IN_LEFT | IN_RIGHT)) | (dx > 0 ? IN_LEFT : IN_RIGHT);
            continue;
        }
        if (abs(dx) < 64 && sy > py - 8 && sy < feet + 4 && (s->vx == 0 || (s->vx > 0) == (dx < 0))) {
            if (safe && p->b.on_ground && (*rng >> 16) % 3 == 0 && (p->b.vx > 8 || p->b.vx < -8)) in |= IN_DOWN;
            else in |= IN_JUMP;
        }
    }
    /* hold jump for a while once started; a new jump needs a fresh press */
    if (!p->b.on_ground && p->b.vy < 0) in |= IN_JUMP;
    else if ((p->b.on_ground || p->state == PS_LEDGE) && (g->prev_input & IN_JUMP)) in &= ~IN_JUMP;
    if ((in & IN_ATTACK) && (g->prev_input & IN_ATTACK) && !(hold_attack & 1)) in &= ~IN_ATTACK;
    if (hold_attack & 2) in &= ~IN_JUMP;
    /* BOT_SLOP=n: a sloppier player, who repeats the last tick's input n% of the time */
    if (getenv("BOT_SLOP") && (int)((*rng >> 8) % 100) < atoi(getenv("BOT_SLOP"))) return g->prev_input;
    if (retry_slop && (int)((*rng >> 8) % 100) < retry_slop) return g->prev_input;
    return in;
}

/* BOT_TANK=1: she goes up to the boss and strikes, whatever he does, till one of them falls */
static int tank_input(const Game *g, unsigned *rng)
{
    const Enemy *b = &g->e[g->boss];
    const Player *p = &g->p;
    int dx = (b->b.x >> 4) + b->b.w / 2 - (p->b.x >> 4) - PLAYER_W / 2, in = 0;
    if (abs(dx) > b->b.w / 2 + 20 || (dx < 0) != (p->facing < 0)) in |= dx < 0 ? IN_LEFT : IN_RIGHT;
    if ((b->b.y >> 4) + b->b.h < (p->b.y >> 4) + 8 || (!p->b.on_ground && p->b.vy < 0)) in |= IN_JUMP;     /* he hovers */
    if (!(g->prev_input & IN_ATTACK) && abs(dx) < b->b.w / 2 + 40) in |= IN_ATTACK;
    if (p->b.on_ground && (g->prev_input & IN_JUMP)) in &= ~IN_JUMP;
    *rng = *rng * 1103515245 + 12345;
    if (getenv("BOT_SLOP") && (int)((*rng >> 8) % 100) < atoi(getenv("BOT_SLOP"))) return g->prev_input;
    return in;
}

/* the hearts found so far, from those she has (game.c's hearts_found) */
static int hearts_found(const Game *g)
{
    int n = g->skill == SKILL_STORY ? g->max_hp : T_START_HP + 2 * (g->max_hp - (g->skill == SKILL_OLD ? OLD_START_HP : T_START_HP)) - g->half;
    return n > T_MAX_HP ? T_MAX_HP : n;
}

/* this tick's input while playing: in a boss fight, the duellist's */
static int play_input(Game *g, unsigned *rng)
{
    static int fight = -1;
    int id = g->boss >= 0 && g->e[g->boss].state == ES_ALIVE && !getenv("BOT_REFLEX") ? g->stage * 1000 + g->deaths : -1;
    if (id >= 0 && id != fight) duel_reset(*rng + id);
    fight = id;
    G = g;
    if (id >= 0 && getenv("BOT_TANK")) return tank_input(g, rng);
    return id >= 0 ? duel_input(g) : bot_input(g, rng);
}

/* a tick of the game, with the duellist watching what hits her */
static void play_tick_watched(Game *g, int in)
{
    static Game before;
    int watch = g->mode == MODE_PLAY && g->boss >= 0 && getenv("BOT_HITS");
    if (watch) before = *g;
    game_tick(g, in);
    if (watch) duel_watch(&before, g);
}

/* between levels: through the menus (BOT_SKILL: Story 0, Standard 1, Old School 2) and the cards */
static int screen_input(const Game *g, int t)
{
    int want = getenv("BOT_SKILL") ? atoi(getenv("BOT_SKILL")) : SKILL_STANDARD;
    if (g->mode == MODE_SHOP) return (t % 40) == 0 ? IN_DOWN : (t % 40) == 20 ? IN_ATTACK : 0;
    if (t % 30) return 0;
    return g->mode == MODE_MENU && g->menu_page == MENU_SKILL && g->menu_cur != want ? IN_DOWN : IN_ATTACK;
}

/* as if she had found n hearts on the way (a boss is as sturdy as they make him) */
static void set_finds(Game *g, int n)
{
    int had = hearts_found(g), i;
    g->max_hp = g->skill == SKILL_OLD ? OLD_START_HP : T_START_HP; g->half = 0;
    for (i = 0; i < n; i++) {
        if (g->half) g->half = 0;
        else if (g->max_hp < (g->skill == SKILL_STORY ? T_MAX_HP : HALF_MAX_HP)) { g->max_hp++; g->half = g->skill != SKILL_STORY; }
    }
    g->p.hp = g->max_hp;
    if (g->boss >= 0) {
        Enemy *b = &g->e[g->boss];
        b->hp = b->max_hp = b->hp * (hearts_found(g) + T_BOSS_HP_ADD) / (had + T_BOSS_HP_ADD);
    }
}

/* a tick's inputs as a line of a test script (tools/testing/inputs) */
static void dump_input(FILE *f, int in)
{
    int k;
    fprintf(f, "1 ");
    for (k = 0; k < 6; k++) if (in & (1 << k)) fputc("LRUDJA"[k], f);
    fprintf(f, in ? "\n" : "-\n");
}

static void run_stage(int st)
{
    static Game g;
    unsigned rng = 12345 + st + (getenv("BOT_SEED") ? atoi(getenv("BOT_SEED")) * 7919 : 0);
    int t, lv, start_deaths, taken = 0;
    game_init(&g);
    if (getenv("BOT_SKILL")) g.skill = atoi(getenv("BOT_SKILL"));    /* SKILL_*: Story, Standard or Old School */
    g.inf_lives = !getenv("BOT_LIVES");     /* the cheat's endless lives, unless BOT_LIVES (then game overs continue) */
    game_warp(&g, st);
    wp = 0; wp_best = 1 << 30; wp_stuck = 0; wp_far = 0; wp_again = 0; spins = 0;
    lv = g.level;
    if (getenv("BOT_FINDS")) set_finds(&g, atoi(getenv("BOT_FINDS")));
    if (getenv("BOT_HP")) g.max_hp = g.p.hp = atoi(getenv("BOT_HP"));    /* that many hearts, and the boss as he is */
    if (getenv("BOT_BLADE")) g.blade = atoi(getenv("BOT_BLADE"));    /* sharpened by the trader */
    if (getenv("BOT_PHASE2") && g.boss >= 0) g.e[g.boss].hp = g.e[g.boss].max_hp * 3 / 8;
    start_deaths = g.deaths;
    FILE *dump = getenv("BOT_DUMP") ? fopen(getenv("BOT_DUMP"), "w") : 0;   /* its inputs, as a test script */
    if (dump) fprintf(dump, "# bot inputs for stage %d\n", st);
    for (t = 0; t < 50 * 60 * (getenv("BOT_DODGE") ? 1 : 6); t++) {
        int d0 = g.deaths, lx = g.p.b.x >> 4, ly = g.p.b.y >> 4, lhp = g.p.hp;
        int in = g.mode == MODE_PLAY ? play_input(&g, &rng) : screen_input(&g, t);   /* a mid-level card: on */
        if (dump) dump_input(dump, in);
        if (g.boss >= 0 && g.e[g.boss].state == ES_DYING && getenv("BOT_DUMP") && g.e[g.boss].timer == T_BOSS_DIE - 1 && g.hitstop == 11)
            printf("  boss defeated at tick %d\n", g.tick);
        play_tick_watched(&g, in);
        if (g.p.hp < lhp) taken += lhp - g.p.hp;
        if (g.p.state == PS_SPIN && g.p.timer == 1) spins++;
        if (getenv("BOT_DEATHS") && g.deaths != d0)
            printf("  death at t=%d x=%d y=%d hp=%d\n", t, lx, ly, lhp);
        if (g.stage != st && !(game_stages[g.stage].reward & RW_INLINE)) break;
        if (getenv("BOT_TRACE") && t % 50 == 0)
            printf("  t=%d wp=%d lv=%d st=%d vx=%d gnd=%d in=%d x=%d y=%d hp=%d deaths=%d boss=%d bhp=%d by=%d\n", t, wp, g.level, g.p.state, g.p.b.vx, g.p.b.on_ground, g.prev_input, g.p.b.x >> 4, g.p.b.y >> 4,
                   g.p.hp, g.deaths, g.boss, g.boss >= 0 ? g.e[g.boss].hp : -1, g.boss >= 0 ? g.e[g.boss].b.y >> 4 : -1);
    }
    if (dump) fclose(dump);
    if (g.stage == st && g.mode == MODE_PLAY) {
        const Level *l = &game_levels[g.level];
        printf("  stuck at map column %d, row %d (room %d), waypoint %d\n", (l->ox + (g.p.b.x >> 4) + PLAYER_W / 2) >> 4,
               (l->oy + (g.p.b.y >> 4) + g.p.b.h - HUD_H + 16 - 1) >> 4, g.level, wp);
    }
    printf("stage %2d level %2d: %-8s %5.1f s, %d deaths, max hp %d%s%s%s\n", st, lv,
               g.stage != st ? "cleared" : "STUCK", t / 50.0, g.deaths - start_deaths, g.max_hp,
               g.stage == st && g.boss >= 0 ? " (boss alive)" : "", g.has_spin ? ", tome" : "",
               spins ? ", spun" : "");
    if (getenv("BOT_TANK")) printf("  took %d\n", taken);
    if (getenv("BOT_HITS")) duel_report();
}

/* the whole game from the title: cards are clicked through */
static void run_full(void)
{
    static Game g;
    unsigned rng = 1 + (getenv("BOT_SEED") ? atoi(getenv("BOT_SEED")) * 7919 : 0);
    int t, last = -1, same = 0, cx = -1, cy = -1, was_play = 0;
    FILE *dump = getenv("BOT_DUMP") ? fopen(getenv("BOT_DUMP"), "w") : 0;
    game_init(&g);
    g.inf_lives = !getenv("BOT_LIVES");
    for (t = 0; t < 50 * 60 * 60; t++) {
        int in = g.mode == MODE_PLAY ? play_input(&g, &rng) : screen_input(&g, t), d0 = g.deaths;
        /* BOT_DUMP=file: its inputs, as a test script; BOT_DUMP_PLAY: only the ticks spent playing (for a test
         * disk built with -DTEST_PLAYONLY, which clicks through the cards itself: with a picture on it, a
         * card takes a different number of ticks) */
        if (dump && getenv("BOT_DUMP_PLAY") && g.mode == MODE_PLAY && !was_play) fprintf(dump, "%d T\n", g.tick);   /* the tick a level starts on */
        was_play = g.mode == MODE_PLAY;
        if (dump && (g.mode == MODE_PLAY || !getenv("BOT_DUMP_PLAY"))) dump_input(dump, in);
        play_tick_watched(&g, in);
        /* three deaths in a row at one checkpoint: start fumbling a little */
        if (g.deaths != d0) {
            same = g.check_x == cx && g.check_y == cy && g.stage == last ? same + 1 : 0;
            cx = g.check_x; cy = g.check_y;
            retry_slop = same >= 2 ? 15 : 0;
        }
        if (g.stage != last && !(game_stages[g.stage].reward & RW_INLINE)) { wp = 0; wp_best = 1 << 30; wp_stuck = 0; wp_far = 0; wp_again = 0; last = g.stage; retry_slop = 0; same = 0; if (getenv("BOT_TRACE")) printf("  t=%d stage %d deaths %d\n", t, g.stage, g.deaths); }
        if (g.mode == MODE_END) break;
    }
    if (dump) fclose(dump);
    if (g.mode != MODE_END) printf("  stuck in stage %d at x=%d y=%d check=%d,%d hp=%d\n", g.stage, g.p.b.x >> 4, g.p.b.y >> 4, g.check_x, g.check_y, g.p.hp);
    printf("full run: %s at %.1f s (%d:%02d), %d deaths\n", g.mode == MODE_END ? "reached the ending" : "DID NOT FINISH",
           t / 50.0, t / 3000, (t / 50) % 60, g.deaths);
}

int main(int argc, char **argv)
{
    int st;
    if (argc > 1 && argv[1][0] == 'f') { run_full(); return 0; }
    if (argc > 1) { run_stage(atoi(argv[1])); return 0; }
    for (st = 0; st < game_num_stages; st++)
        if (game_stages[st].kind == STAGE_LEVEL) run_stage(st);
    return 0;
}
