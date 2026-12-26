/* Can she get into a wall? Random play from every spot she can stand on, in every room of every area: her body must never
 * overlap a solid tile, and a roll must never have hold of her for good. (Once a jump up a shaft found a "ledge"
 * where its wall went on in the room above, and the climb left her inside the rock, rolling for ever.)
 * Build: see check_walls.sh, which runs it. Usage: wall_check [runs per spot] */
#include <stdio.h>
#include <stdlib.h>
#include "game.c"                               /* (its insides: the rooms, the collisions) */

#define TICKS 240
#define SHOWN 20                                /* reports printed */

static unsigned rng = 1;
static int rnd(int n) { rng = rng * 1103515245u + 12345u; return (int)((rng >> 16) % (unsigned)n); }

static int in_wall(const Game *g)
{
    int bad;
    edge_open = L->open;
    bad = !box_free(g->p.b.x >> 4, g->p.b.y >> 4, PLAYER_W, g->p.b.h);
    edge_open = 0;
    return bad;
}

/* rolling in a place too low to stand up in: is there a way she can hold to come out of it? */
static int roll_ends(const Game *g)
{
    static Game q;
    int side, t;
    for (side = 0; side < 2; side++) {
        q = *g;
        for (t = 0; t < 300; t++) {
            game_tick(&q, side ? IN_LEFT : IN_RIGHT);
            if (q.mode != MODE_PLAY || q.p.state != PS_ROLL) return 1;
        }
    }
    return 0;
}

static int next_input(int lean)                 /* lean: the way she mostly goes, so that she gets somewhere */
{
    static const int keys[] = { 0, IN_LEFT, IN_RIGHT, IN_LEFT | IN_UP | IN_JUMP, IN_RIGHT | IN_UP | IN_JUMP, IN_UP | IN_JUMP,
        IN_DOWN, IN_LEFT | IN_DOWN, IN_RIGHT | IN_DOWN, IN_ATTACK, IN_ATTACK | IN_DOWN, IN_ATTACK | IN_LEFT, IN_ATTACK | IN_RIGHT };
    if (lean && rnd(3) == 0) return IN_UP | IN_JUMP | lean;
    return keys[rnd(sizeof(keys) / sizeof(keys[0]))];
}

int main(int argc, char **argv)
{
    static Game start, g;
    int runs = argc > 1 ? atoi(argv[1]) : 4, room, tx, ty, r, t, bad = 0, spots = 0;
    long ticks = 0;
    for (room = 0; room < game_num_levels; room++) {
        const Level *lv = &game_levels[room];
        if (lv->area == 0) continue;            /* an arena: one room, with walls round it */
        game_init(&start);
        for (t = 0; t < game_num_stages; t++)   /* the stage whose area it's in: her powers there */
            if (game_stages[t].kind == STAGE_LEVEL && game_levels[game_stages[t].level].area == lv->area) break;
        if (t == game_num_stages) continue;     /* (the credits) */
        game_warp(&start, t);
        start.has_dash = 1;
        for (ty = 5; ty < lv->h; ty++)
            for (tx = 1; tx < lv->w - 2; tx += 2) {
                load_room(&start, room);
                if (coll_at(tx, ty) == COLL_NONE || !box_free(tx * TILE, ty * TILE - PLAYER_H, PLAYER_W, PLAYER_H)) continue;
                start.p.b.x = tx * TILE << 4; start.p.b.y = (ty * TILE - PLAYER_H) << 4; start.p.b.h = PLAYER_H;
                start.p.b.vx = start.p.b.vy = 0; start.p.b.on_ground = 1; start.p.state = PS_NORMAL;
                spots++;
                for (r = 0; r < runs; r++) {
                    int in = 0, left = 0, rolled = 0, was = PS_NORMAL, from = room, lean = r % 3 == 0 ? 0 : r % 3 == 1 ? IN_LEFT : IN_RIGHT;
                    g = start;
                    for (t = 0; t < TICKS; t++) {
                        if (left-- == 0) { in = next_input(lean); left = in & IN_DOWN ? rnd(12) : 1 + rnd(30); }
                        was = g.p.state; from = g.level;
                        g.p.hp = g.max_hp;
                        game_tick(&g, in);
                        ticks++;
                        if (g.mode != MODE_PLAY || g.stage != start.stage) break;
                        rolled = g.p.state == PS_ROLL ? rolled + 1 : 0;
                        if (!in_wall(&g) && (rolled < 200 || roll_ends(&g))) continue;
                        if (bad++ < SHOWN)
                            printf("room %d (area %d), map column %d row %d: %s (from state %d in room %d)\n", g.level, L->area,
                                   (L->ox + (g.p.b.x >> 4)) / TILE, (L->oy + (g.p.b.y >> 4)) / TILE - 1,
                                   rolled < 200 ? "in the wall" : "rolling without end", was, from);
                        break;
                    }
                }
                L = &game_levels[start.level]; R = start.room; N = start.above;
            }
    }
    printf("%d spots, %ld ticks: %d times in a wall\n", spots, ticks, bad);
    return bad != 0;
}
