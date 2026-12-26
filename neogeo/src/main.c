/* Legend of the Fireblade: Neo Geo arcade front end (MVS board, a 12 MHz 68000, 64 KB of work RAM, everything else in ROM).
 *
 * The game itself (game/), the levels and the campaign are the Amiga versions' too. This file shows it on hardware
 * made for the job, and makes an arcade machine of it: coins, a continue countdown, scores, demos.
 *
 *  - Everything that moves or scrolls is sprites, each a column 16 px wide and up to 16 tiles tall: three layers of
 *    backdrop and the level, 22 columns each, that go round as rings; then Kaela, the enemies and the shots. Those have two
 *    banks of sprites that take turns, so that a frame's tiles can be written while the last one is still on show. The
 *    vertical blank then moves everything at once.
 *  - The fix layer (a grid of letters over it all) has the HUD, the texts, and the wipes between screens.
 *  - The game's clock is 50 ticks a second (game.c), the picture's 59.19. The two go on side by side: each frame shows
 *    everything on its way from the last tick to this one, so it moves smoothly at the speed it was made for.
 *  - 224 lines show of the game's 240: the view goes up and down a little with her.
 *  - The system ROM (neogeo/system, or the real one) counts coins and keeps the settings; cartridge and system talk as the
 *    machine's documents say.
 */
#include "neogeo.h"
#include "gfx.h"
#include "sound.h"
#include "game.h"
#define COLD __attribute__((cold, noinline))

extern const int stage_num_lines[];
extern const char *const *const stage_lines[];
extern const char *const *const stage_caption[];
extern const short stage_cut[], stage_num_caption[], stage_music[];
extern const char *const boss_titles[], *const village_talk[];
extern const int village_talk_areas;
void vram_words(const u16 *from, int n);

#ifdef FIREBLADE_TEST
#include "state_sum.h"
/* tools/check.py makes these from an input script, and reads what a test build has to say with a script in MAME */
extern const short test_script[], test_stage, test_demo;
int test_over(const Game *g);
typedef struct { u32 magic, done, state[6], tick, frames, blanks, played, late, lines[6], worst; } TestOut;
#define TOUT ((volatile TestOut *)0x10E400)
#endif

/* gcc may emit calls to these */
void *memset(void *d, int c, unsigned long n) { u8 *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }

static Game game;
static volatile u16 blanks;
#define SECOND 59                           /* blanks in one */

#ifdef FIREBLADE_TEST
/* where the time goes, in lines of the picture (264 to a frame): LAP(k) adds what went by since the last one to lines[k] */
static u32 lap_from;
static u32 line_now(void) { return (u32)blanks * 264 + ((LSPCMODE >> 7) - 0xF8); }
static void lap(int k) { u32 n = line_now(); if (k >= 0) TOUT->lines[k] += n - lap_from; lap_from = n; }
#define LAP(k) lap(k)
#else
#define LAP(k)
#endif

#include "settings.inc.c"         /* the settings, and what is kept in the battery-backed RAM */
#include "vblank.inc.c"           /* the vertical blank, coins and players */
#include "fix_layer.inc.c"        /* the fix layer: text and boxes, 40 x 28 cells */
#include "palettes.inc.c"         /* palettes */
#include "sprites.inc.c"          /* sprites */
#include "level.inc.c"            /* the level and the backdrop */
#include "frame.inc.c"            /* a frame of play */
#include "wipes.inc.c"            /* wipes: black grows from the edges in to a point, and back */
#include "pictures.inc.c"         /* the story's pictures */
#include "sound.inc.c"            /* music and effects */
#include "score.inc.c"            /* the score: what the game did in a tick, seen from here (game.c knows nothing of it) */
#include "hud.inc.c"              /* the HUD */
#include "screens.inc.c"          /* the other screens: cards, map, shop, pause */
#include "clock.inc.c"            /* the clock: runs the ticks that have come up, and says how far it is to the next */
#include "high_scores.inc.c"      /* taking a name for the scores, and the table */
#include "continue.inc.c"         /* continue? */
#include "play.inc.c"             /* a game */
#include "attract.inc.c"          /* when nobody plays: title, demos, scores */

int main(void)
{
    int i;
    static u8 demo;
    if (BIOS_USER_REQUEST == 0) { default_scores(); return 0; }
    if (save.magic != SAVE_MAGIC) default_scores();
    LSPCMODE = 6 << 8;                      /* the tiles that move by themselves: a picture every 7 blanks */
    VRAMMOD = 1;
    VRAMADDR = SCB2;
    for (i = 0; i < 384; i++) VRAMRW = 0x0fff;
    VRAMADDR = 0;                           /* nothing on any sprite */
    for (i = 0; i < 384 * 64; i++) { VRAMRW = 0; if (!(i & 255)) DIPSW = 0; }
    hide_all();
    for (i = 0; i < 16; i++) load_pal(i, ng_fix_pal[i], 1);
    load_pal(PAL_FX, ng_sheets[NSHEET_FX].colours, ng_sheets[NSHEET_FX].npal);
    load_pal(PAL_SHOTS, ng_sheets[NSHEET_PROJECTILES].colours, ng_sheets[NSHEET_PROJECTILES].npal);
    fix_wipe_clean();
    for (i = 0; i < 40; i++) { int k; for (k = 0; k < 32; k++) fix_mem[i][k] = NPAL_WIPE << 12 | (NFIX_WIPE + 15); }
    fix_now();
    fix_wipe_clean();
#ifdef FIREBLADE_TEST
    TOUT->magic = 0xF1BE7E57;
#endif
    __asm volatile ("move.w #0x2000,%%sr" : : : "cc");
#ifdef FIREBLADE_TEST
    may_start = 0;
    play();
#endif
    for (;;) {
        may_start = 1; started = 0;
        BIOS_USER_MODE = 1;
        title();
        if (!started) { show_demo(demo); if (++demo >= game_num_demos) demo = 0; }
        if (!started && !coin_in) show_scores();
        may_start = 0;
        if (started) {
            started = 0;
            play();
            close_screen();
            sound(SND_STOP_MUSIC); wait(4);
            return 0;                       /* the system saves the scores, and starts us again */
        }
    }
}
