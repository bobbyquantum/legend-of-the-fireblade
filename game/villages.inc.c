/* Talking to villagers, and the shop */

/* the villager she stands beside (an enemy slot), or -1 */
static int near_npc(Game *g)
{
    int i, px = g->p.b.x >> 4, py = g->p.b.y >> 4;
    if (!g->p.b.on_ground || g->p.state != PS_NORMAL) return -1;
    for (i = 0; i < g->num_enemies; i++) {
        const Enemy *e = &g->e[i];
        if (e->state == ES_NPC && overlap(px - NPC_REACH, py, PLAYER_W + 2 * NPC_REACH, PLAYER_H,
                                          e->b.x >> 4, e->b.y >> 4, e->b.w, e->b.h)) return i;
    }
    return -1;
}

COLD static void talk_to(Game *g, Enemy *e)
{
    g->sfx |= 1 << SFX_CARD_ADVANCE;
    if (e->boss == NPC_SHOP) {              /* the shopkeeper: his wares */
        g->mode = MODE_SHOP; g->mode_timer = 0; g->shop_cur = 0; g->shop_msg = SM_NONE; g->talk_t = 0;
        g->serial++;
    } else { g->talk = e->boss; g->talk_t = T_TALK; }
}

/* the price of what the shop's cursor is on (0: not for sale) */
static int shop_price(const Game *g, int item)
{
    return item == SHOP_LIFE ? PRICE_LIFE : item == SHOP_POTION ? PRICE_POTION
         : item == SHOP_BLADE ? PRICE_BLADE * (g->blade + 1) : 0;
}

COLD static void shop_tick(Game *g, int pressed)
{
    int item = g->shop_cur, price = shop_price(g, item), full;
    if (g->mode_timer < 10) return;
    if (pressed & IN_DOWN) { g->shop_cur = (item + 1) % NUM_SHOP; g->shop_msg = SM_NONE; g->sfx |= 1 << SFX_CARD_ADVANCE; }
    if (pressed & IN_UP) { g->shop_cur = (item + NUM_SHOP - 1) % NUM_SHOP; g->shop_msg = SM_NONE; g->sfx |= 1 << SFX_CARD_ADVANCE; }
    if (!(pressed & IN_ATTACK)) return;
    if (item == SHOP_LEAVE) {
        g->mode = MODE_PLAY; g->serial++; g->sfx |= 1 << SFX_CARD_ADVANCE;
        return;
    }
    full = item == SHOP_LIFE ? g->lives >= MAX_LIVES || g->inf_lives : item == SHOP_POTION ? g->potion : g->blade >= MAX_BLADE;
    if (full) g->shop_msg = SM_FULL;
    else if (g->gold < price) g->shop_msg = SM_POOR;
    else {
        g->gold -= price;
        if (item == SHOP_LIFE) g->lives++;
        else if (item == SHOP_POTION) g->potion = 1;
        else g->blade++;
        g->shop_msg = SM_BOUGHT;
        g->sfx |= 1 << SFX_PICKUP;
        return;
    }
    g->sfx |= 1 << SFX_SHOT_HIT;
}
