/* Runs the master game logic (game/game.c) on the host against
 * inputs.txt and prints the state each tick. The Godot build prints the same
 * lines with --parity; check_parity.sh diffs the two. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "game.h"

static void print_state(const Game *g)
{
    int i;
    printf("%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d", g->tick, g->mode, g->stage, g->level,
           g->p.b.x, g->p.b.y, g->p.b.vx, g->p.b.vy, g->p.state, g->p.frame, g->p.hp,
           g->magic, g->cam_x, g->deaths, g->serial);
    printf(" x%d h%d,%d l%d g%d r%d", g->sfx, g->hitstop, g->shake, g->lives, g->gold, g->ret_stage);
    printf(" k%d,%d,%d,%d m%d,%d", g->skill, g->half, g->continues, g->ease, g->menu_page, g->menu_cur);
    printf(" q%d,%d,%d", g->potion, g->ask, g->dead_t);
    printf(" v%d,%d c%d o%d t%d,%d b%d,%d", g->p.facing, g->p.visible, g->cam_look, g->over_cur, g->talk, g->talk_t,
           g->shop_cur, g->shop_msg);
    for (i = 0; i < g->num_enemies; i++)
        printf(" %d,%d,%d,%d,%d,%d,%d", g->e[i].b.x, g->e[i].b.y, g->e[i].state, g->e[i].hp, g->e[i].frame,
               g->e[i].facing, g->e[i].visible);
    for (i = 0; i < MAX_SHOTS; i++)
        if (g->s[i].active) printf(" s%d,%d,%d,%d", i, g->s[i].type, g->s[i].x, g->s[i].y);
    for (i = 0; i < MAX_FX; i++)
        if (g->fx[i].life > 0) printf(" f%d,%d,%d,%d,%d", i, g->fx[i].type, g->fx[i].x, g->fx[i].y, g->fx[i].life);
    printf("\n");
}

int main(int argc, char **argv)
{
    static Game g;
    char line[256];
    FILE *f = fopen(argc > 1 ? argv[1] : "inputs.txt", "r");
    if (!f) { perror("inputs"); return 1; }
    game_init(&g);
    /* optional: start at a given stage (for testing later levels) */
    if (argc > 3) g.skill = atoi(argv[3]);      /* and in Story or Old School (SKILL_*) */
    if (argc > 2) game_warp(&g, atoi(argv[2]));
    while (fgets(line, sizeof line, f)) {
        int n, in = 0, i, go = 0;
        char keys[64];
        if (line[0] == '#' || sscanf(line, "%d %63s", &n, keys) != 2) continue;
        for (i = 0; keys[i]; i++)
            switch (keys[i]) {
            case 'L': in |= IN_LEFT; break;   case 'R': in |= IN_RIGHT; break;
            case 'U': in |= IN_UP; break;     case 'D': in |= IN_DOWN; break;
            case 'J': in |= IN_JUMP; break;   case 'A': in |= IN_ATTACK; break;
            case 'P': g.potion = 1; break;    /* a revive potion in her bag */
            case 'S': g.blade++; break;       /* her blade sharpened once by the trader */
            case 'V': go = 1; break;          /* off to the village first (as fire on the pause map) */
            }
        if (go) game_go_village(&g);
        while (n--) {
            game_tick(&g, in);
            print_state(&g);
        }
    }
    return 0;
}
