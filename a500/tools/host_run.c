/* The game's logic on this machine with the inputs of a test disk (make test): prints the state the A500 should reach.
 * Built and run by a500/tools/check.sh. */
#include <stdio.h>
#include "game.h"
#include "state_sum.h"
#include "test_inputs.h"
static Game g;
int main(void)
{
    int pos = 0, left = test_script[0];
    game_init(&g);
    if (TEST_STAGE) game_warp(&g, TEST_STAGE);
#ifdef TEST_POTION
    g.potion = 1;
#endif
    if (TEST_DEMO) game_start_demo(&g, TEST_DEMO - 1);
    while (g.tick < TEST_FREEZE) {
        int in;
        while (left == 0 && test_script[pos * 2 + 2] >= 0) left = test_script[++pos * 2];
        in = left > 0 ? test_script[pos * 2 + 1] : 0;
        if (left > 0) left--;
        game_tick(&g, in);
    }
    printf("x %u y %u hp %u gold %u level %u rest %u\n", g.p.b.x, g.p.b.y, g.p.hp, g.gold, g.level, state_sum(&g));
    return 0;
}
