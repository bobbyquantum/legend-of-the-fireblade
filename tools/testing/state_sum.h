/* A number that tells whether two runs of the game have come to the same place (test builds, and each machine's tools/host_run.c) */
static unsigned state_sum(const Game *g)
{
    unsigned h = 5381;
    int i;
#define MIX(v) (h = h * 33 + (unsigned)(v))
    MIX(g->p.b.x); MIX(g->p.b.y); MIX(g->p.hp); MIX(g->p.frame); MIX(g->cam_x); MIX(g->mode); MIX(g->boss);
    for (i = 0; i < g->num_enemies; i++) { MIX(g->e[i].b.x); MIX(g->e[i].b.y); MIX(g->e[i].hp); MIX(g->e[i].state); MIX(g->e[i].frame); }
    for (i = 0; i < MAX_SHOTS; i++) if (g->s[i].active) { MIX(g->s[i].x); MIX(g->s[i].y); MIX(g->s[i].type); }
#undef MIX
    return h & 0x7fffffff;
}
