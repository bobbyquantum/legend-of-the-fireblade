/* The game's logic on this machine with the inputs of a test (tools/check.py): prints the state the Neo Geo should reach.
 * With -DLIST and no test: the names of all the tests there are. */
#include <stdio.h>
#include "game.h"
#include "state_sum.h"
#ifdef LIST
int main(void)
{
    int i;
    for (i = 0; i < game_num_stages; i++) if (game_stages[i].kind == STAGE_LEVEL) printf("%d\n", i);
    for (i = 1; i <= game_num_credits; i++) printf("%d.%d\n", game_num_stages - 1, i);
    for (i = 1; i <= game_num_demos; i++) printf("d%d\n", i);
    return 0;
}
#else
extern const short test_script[], test_stage, test_demo;
int test_over(const Game *g);
static Game g;
int main(void)
{
    int pos = 0, left = test_script[0];
    game_init(&g);
    if (test_stage) game_warp(&g, test_stage);
#ifdef TEST_POTION
    g.potion = 1;
#endif
    if (test_demo) game_start_demo(&g, test_demo - 1);
    while (!test_over(&g)) {
        int in;
        while (left == 0 && test_script[pos * 2 + 2] >= 0) left = test_script[++pos * 2];
        in = left > 0 ? test_script[pos * 2 + 1] : 0;
        if (left > 0) left--;
        game_tick(&g, in);
    }
    printf("%u %u %u %u %u %u\n", g.p.b.x, g.p.b.y, g.p.hp, g.gold, g.level, state_sum(&g));
    return 0;
}
#endif
