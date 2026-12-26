/* Game logic master spec. See game.h. Keep game_logic.gd in step:
 * every function here has one there, in the same order and of the same name (less the game_ of those in game.h).
 *
 * One translation unit in parts, for the compiler's sake: it sees everything at once, so the Amiga's program stays small
 * and quick. The parts (*.inc.c) are included below in the order they build on each other. */
#include "game.h"
/* screens, set-up and other once-in-a-while code: built small (-Os), the disk is full */
#define COLD __attribute__((cold, noinline))

static const Level *L;
static int overlap(int ax, int ay, int aw, int ah, int bx, int by, int bw, int bh);
static void spawn_shot(Game *g, int type, int x, int y, int vx, int vy, int hostile, int life, int payload);
static void boss_stagger(Game *g, Enemy *e);
static const unsigned char *R;   /* the room's tiles (Game.room) */
static const unsigned char *N;   /* what is solid past its top and bottom (Game.above, then .below) */
static int edge_open;            /* while Kaela moves: the room's open edges lead on (L->open) */

/* per boss: hit points, and whether he flies */
static const int boss_hp[NUM_BOSSES]    = { 24, 34, 64, 36, 48, 56, 62 };   /* the golem's armour crumbles first */
static const int boss_flies[NUM_BOSSES] = { 0, 0, 0, 1, 1, 0, 0 };
/* hit boxes, sized to the art; spawn points are for a BOSS_W x BOSS_H box on the ground */
static const int boss_w[NUM_BOSSES]     = { 40, 40, 48, 40, 36, 24, 32 };
static const int boss_h[NUM_BOSSES]     = { 80, 88, 80, 72, 72, 56, 76 };

#include "collision.inc.c"        /* tiles, gates, and moving a box among them */
#include "effects.inc.c"          /* the small effects: sparks, embers, dust */
#include "damage.inc.c"           /* hearts, and blows given and taken */
#include "shots.inc.c"            /* shots, launched and in flight: hers, the grunts' and the bosses' */
#include "rooms.inc.c"            /* entering a level, and walking from room to room */
#include "campaign.inc.c"         /* recordings, the credits, and going from stage to stage */
#include "player.inc.c"           /* Kaela: running, jumping, climbing, rolling, blows and spells */
#include "grunts.inc.c"           /* the walkers and flyers */
#include "orc_warlord.inc.c"      /* the orc warlord, and what every boss does alike */
#include "bosses.inc.c"           /* the other bosses, and what every enemy does in a tick */
#include "villages.inc.c"         /* talking to villagers, and the shop */
#include "death.inc.c"            /* her death: the slow fall, the revive potion, lives */
#include "play.inc.c"             /* a tick of play */
#include "continue.inc.c"         /* continuing after a game over, and going back to a village */
#include "menus.inc.c"            /* the start menu, the demos and the credits */

void game_tick(Game *g, int input)
{
    int pressed = input & ~g->prev_input;
    g->prev_input = input;
    L = &game_levels[g->level]; R = g->room; N = g->above;        /* (the bots play on copies of the game) */
    g->sfx = 0;
    if (g->mode == MODE_PLAY) {
        if (g->credits) credits_tick(g, pressed);
        else if (g->demo) demo_tick(g, pressed);
        else play_tick(g, input, pressed);
    } else {
        g->mode_timer++;
        g->idle = input ? 0 : g->idle + 1;
        if (g->idle >= T_DEMO_WAIT && (g->mode == MODE_TITLE || g->mode == MODE_MENU) && game_num_demos) {
            game_start_demo(g, g->demo_next);
            return;
        }
        if (g->mode == MODE_TITLE) cheat_tick(g, pressed);
        if (g->mode == MODE_SHOP) shop_tick(g, pressed);
        else if (g->mode == MODE_MENU) menu_tick(g, pressed);
        else if (g->mode == MODE_OVER) over_tick(g, pressed);
        else if (g->mode_timer >= T_CARD_WAIT && (pressed & (IN_ATTACK | IN_JUMP))) screen_done(g, input);
    }
    g->tick++;
}
