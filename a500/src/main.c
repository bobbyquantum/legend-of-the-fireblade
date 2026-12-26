/* Legend of the Fireblade: Amiga A500 front end (OCS, a 7 MHz 68000, 512 KB Chip RAM and 512 KB more).
 *
 * The game itself (game/) and the levels are every version's; the music and its player, the text screens and the HUD
 * (amiga/) are the A1200's too. This file shows it on the older chips:
 *
 *  - Dual playfield, 3 + 3 bitplanes. In front the level, enemies and shots in 7 colours chosen per region; behind
 *    it the parallax backdrop, whose 7 colours the copper changes on the way down the screen (a500/tools/build_a500.py).
 *  - The front playfield has three buffers shown in turn, a little wider than the screen, and a clean one without anything
 *    that moves. A frame puts back what it drew over from the clean buffer, copies in the tile columns that
 *    have come into view, and blits the bobs.
 *  - Kaela is all 8 hardware sprites, attached in pairs: 15 colours, up to 64 px across at any height. The screen is
 *    304 px wide in play (its left 16 hidden), so that the scrolling's extra fetch doesn't take a sprite away.
 *  - The game's clock is the vertical blank: when a frame takes longer than one, the next runs as many ticks of the
 *    game as have passed. It never slows down, it only shows fewer pictures than 50 a second.
 *  - No operating system: the boot loader (loader.c) leaves the whole machine to the game, files are read off the disk
 *    by disk.c.
 */
#include "amiga.h"
#include "tiles.h"
#include "game.h"
#include "mod.h"
#include "gfx500.h"
#include "disk.h"
#include "boot.h"
#define COLD __attribute__((cold, noinline))

extern const int game_num_levels, stage_num_lines[], num_level_stages;
extern const char *const *const stage_lines[];
extern const short level_stage[], stage_music[];
extern const u8 *const level_gfx[];
extern const u8 *const tune_data[];
extern const int num_tunes, num_samples;
extern const u16 sample_info[][4];
extern const u32 tune_size[], audio_raw_size, audio_packed_size, sfx_off[];
extern const int sfx_len[], num_sfx;
int inflate(const u8 *in, u8 *out, u32 max);
void tile_draw(const u16 *src, u8 *dst);                                       /* start.S */
void tile_clear(u8 *dst);
void copy_fast(const void *src, void *dst, u32 bytes);
void reverse_words(const u16 *src, u16 *dst, u32 words, const u8 *bit_rev);
void chunky3(const u8 *src, u16 *dst, u32 groups, int row, const void *tab);
void chunky6(const u8 *src, u8 *dst, u32 groups, const u32 *tab);
void blit_start(void);

/* the disk's files, in the Makefile's order */
enum { F_IMAGE, F_AUDIO, F_KAELA, F_REGION = F_KAELA + 3, F_MAP = F_REGION + NUM_THEMES, F_PICTURES };

#ifdef FIREBLADE_TEST
#include "test_inputs.h"
#else
#define TEST_STAGE 0
#endif

/* gcc may emit calls to these */
void *memset(void *d, int c, unsigned long n) { u8 *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }

static Game game;
void *SysBase;                              /* (amiga.h's; nothing calls it here) */

#include "serial.inc.c"           /* amiga/: the serial port */

static void ser_text(const char *s, u32 v)  /* a line: s and a number */
{
    ser_open();
    while (*s) ser_putc(*s++);
    ser_num(v);
    ser_putc('\n');
}

/* ---- memory: ours from end to end, handed out once ---- */
static u32 chip_at, chip_end, mem_at, mem_end;

static void halt(u16 c) { for (;;) CUSTOM_W(COLOR00) = c; }
u32 crash_pc[2];
void crashed(void) { ser_text("crash at ", crash_pc[0]); }

static void *chip(u32 n)
{
    void *p = (void *)chip_at;
    chip_at += (n + 7) & ~7UL;
    if (chip_at > chip_end) { ser_text("chip short ", chip_at - chip_end); halt(0x0f0); }
    return p;
}

static void *mem(u32 n)                     /* the other half megabyte */
{
    void *p = (void *)mem_at;
    mem_at += (n + 7) & ~7UL;
    if (mem_at > mem_end) { ser_text("mem short ", mem_at - mem_end); halt(0x00f); }
    return p;
}

/* ---- the display's sizes ---- */
#define PF_W      22                        /* a playfield buffer's width in words: 20 on screen and one either side */
#define PF_ROW    (PF_W * 2)
#define PF_LINE   (PF_ROW * 3)
#define PF_H      240                       /* screen lines 16-255 */
#define PF_PAD    4                         /* bytes before the first: column -1 */
#define PF_SIZE   (PF_LINE * PF_H + 122 * 2 + PF_PAD + 4)   /* scrolling walks through it: a level is 120 words wide */
#define BG_PERIOD 384                       /* the backdrop repeats */
#define BG_ROW    ((BG_PERIOD + 320) / 8)
#define BG_LINE   (BG_ROW * 3)
#define BG_SIZE   (BG_LINE * PF_H)
#define HUD_ROW   40
#define HUD_LINE  (HUD_ROW * 4)
#define HUD_SIZE  (HUD_LINE * (HUD_H + BOSS_ROWS))
#define HUD_X     0
#define BM_ROW    40                        /* the text screens: 320x256, 4 planes */
#define BM_LINE   (BM_ROW * 4)
#define BM_SIZE   (BM_LINE * 256)
#define SPR_X0    0x80                      /* sprite position of screen pixel 0, 0 */
#define SPR_Y0    0x2c
#define KAELA_SLOTS 7
#define POOL_BYTES (150UL * 1024)           /* a level's bobs */

static volatile u32 blanks;                 /* vertical blanks since the start */
#define PF_SHOWN 3                          /* so that a frame can be drawn while the one before waits for the blank */
#define PF_CLEAN PF_SHOWN
static u8 *pf[PF_SHOWN + 1];                /* the ones shown in turn; PF_CLEAN */
static u8 *bitmap;                          /* the text screens' (over the playfield buffers) */
static u8 *hud, *backdrop, *flame_mem, *sheet_pool, *audio_mem;
#ifdef FIREBLADE_TEST
#define TIMED(what) ser_text(what, blanks)     /* how long loading takes, for the serial log */
#else
#define TIMED(what)
#endif
static u16 *play_cop, *text_cop, *blank_cop;
static u16 *null_sprite;
static u16 *disk_mem;                       /* a raw track: in PF_CLEAN, as nothing is read while a level is on show */
static u16 *kaela_slot[KAELA_SLOTS];
static u16 *tiles;                          /* TILE_COUNT + door tiles, 48 words each */
static u8 *kaela_side[2];                   /* the sword's frames: facing right, left */
static u8 *file_buf, *tune_buf;
static u8 *work;                            /* room to unpack a file's parts */
#define WORK_BYTES (320UL * 256 + 64)
static u32 file_max;
static u8 bit_rev[256];
static u16 chunky_tab[256 * 3];             /* start.S chunky3 */

#define TILE_WORDS 48
#define DOOR_TILE  TILE_COUNT               /* the tiles made of a door over what's behind it */
#define DOOR_TILES (255 - TILE_COUNT)

#include "joystick.inc.c"         /* amiga/: the joystick */
#include "beam.inc.c"             /* the beam and the vertical blank */
#include "blit_queue.inc.c"       /* the blit queue: each blit is started by the interrupt of the one before */
#include "files.inc.c"            /* files off the two disks */
#include "copper.inc.c"           /* palettes and the copper lists */
#include "fades.inc.c"            /* fades: every colour a copper list sets, scaled */
#include "tiles.inc.c"            /* a level's tiles */
#include "bobs.inc.c"             /* bobs: enemies, bosses and shots */
#include "kaela.inc.c"            /* Kaela's frames and sprites */
#include "camera.inc.c"           /* amiga/: camera shake */
#include "frame.inc.c"            /* a frame of play */

/* ---- the shared screens and HUD ---- */
static int hud_key = -1;
#include "screens.inc.c"          /* amiga/: cards, shop, game over, the pause map */
static u32 hud_away[HUD_LINE * HUD_H / 4];  /* the HUD's lines while they are redrawn */
static u8 *hud_held;
static void hud_hold(void) { hud_held = hud; hud = (u8 *)hud_away; }
static void hud_done(void)
{
    if (!hud_held) return;
    copy_fast(hud_away, hud_held, sizeof hud_away);
    hud = hud_held; hud_held = 0;
}
#define HUD_HOLD hud_hold
#define HUD_DONE hud_done
#include "hud.inc.c"              /* amiga/: the HUD and the boss's row */

static void show_hud(void)
{
    update_hud();
    play_cop[cl_boss] = boss_row ? COPJMP2 : COPNOP;
}

#include "pictures.inc.c"         /* the title, the story's pictures and the world map */
#include "region.inc.c"           /* a region's file */
#include "loading.inc.c"          /* loading: Kaela runs on the spot in the dark while the disk is read */
#include "screen_changes.inc.c"   /* changes of screen, and the pause */
#include "sfx_priority.inc.c"     /* amiga/: which effect is heard */
#include "sound.inc.c"            /* sound: which effect plays, and which tune */
#include "test_run.inc.c"         /* test builds: the scripted input, the timings and the freeze */

/* ---- start ---- */
COLD static void make_tables(void)
{
    int i, k, r;
    for (i = 0; i < 256; i++) {
        for (k = r = 0; k < 8; k++) if (i & 1 << k) r |= 0x80 >> k;
        bit_rev[i] = r;
        ((u32 *)chunky_tab)[i] = (u32)((i >> 4 & 1) << 1 | (i & 1)) << 16 | ((i >> 5 & 1) << 1 | (i >> 1 & 1));
        chunky_tab[512 + i] = (i >> 6 & 1) << 1 | (i >> 2 & 1);
    }
}

COLD static void share_memory(const BootInfo *bi)
{
    u32 max = 0;
    int i;
    chip_at = 0x400; chip_end = bi->chip_top - 3 * 1024;       /* (the stack) */
    mem_at = (bi->mem_lo + 7) & ~7UL; mem_end = bi->mem_hi;
    null_sprite = chip(8); clear_chip(null_sprite, 8);
    play_cop = chip(PLAY_COP_WORDS * 2);
    text_cop = chip(TEXT_COP_WORDS * 2);
    load_cop = chip(LOAD_COP_WORDS * 2);
    load_text = chip(40 * 14);
    pic_cop = chip(PIC_COP_WORDS * 2);
    map_cop = text_cop;
    blank_cop = chip(64 * 2 + 48);
    hud = chip(HUD_SIZE);
    pf[0] = chip(PF_SIZE * (PF_SHOWN + 1UL));
    for (i = 0; i < PF_SHOWN; i++) pf[i + 1] = pf[i] + PF_SIZE;
    bitmap = pf[0];
    backdrop = chip(BG_SIZE);
    for (i = 0; i < KAELA_SLOTS; i++) kaela_slot[i] = chip(KAELA_MAX_BYTES);
    flame_mem = chip(FLAME_MAX_BYTES);
    sheet_pool = chip(POOL_BYTES);
    audio_mem = chip(audio_raw_size);
    disk_mem = (u16 *)pf[PF_CLEAN];
    tiles = mem((TILE_COUNT + DOOR_TILES) * TILE_WORDS * 2UL);
    door_mem = mem((u32)(door_size[0] * door_size[1] + door_size[2] * door_size[3]) / 8 * 3);
    kaela_side[0] = mem(KAELA_SET_BYTES); kaela_side[1] = mem(KAELA_SET_BYTES);
    for (i = 0; i < num_tunes; i++) if (tune_size[i] > max) max = tune_size[i];
    tune_buf = mem(max);
    for (i = 0; i < 2; i++) drive[i].dir = mem(512);
}

COLD static void start_chips(void)          /* a black screen, and the machine's interrupts */
{
    cw = blank_cop; cop_line = 0;
    cmove(BPLCON0, 0x0200); cop_sprites(); cmove(COLOR00, 0);
    *cw++ = 0xffff; *cw++ = 0xfffe;
    bq_head = bq_tail = bq;
    CUSTOM_L(COP1LC) = (u32)blank_cop;
    CUSTOM_W(COPJMP1) = 0;
    CUSTOM_W(ADKCON) = 0x00ff;
    CUSTOM_W(FMODE) = 0; CUSTOM_W(BPLCON3) = 0x0c00; CUSTOM_W(BPLCON4) = 0x0011; CUSTOM_W(BEAMCON0) = 0x0020;   /* newer chips: as the old ones */
    CUSTOM_W(POTGO) = 0xff00;
    CIAA_ICR = 0x7f; CIAA_CRA = 0;          /* its interrupts off: the keyboard is polled */
    CUSTOM_W(DMACON) = 0x83e0;              /* bitplanes, copper, blitter, sprites */
    CUSTOM_W(INTREQ) = 0x7fff;
    __asm volatile ("move.w #0x2000,%%sr" : : : "cc");
    CUSTOM_W(INTENA) = 0xc060;              /* vertical blank, blitter */
}

COLD static void start_disks(const BootInfo *bi)
{
    int i;
    for (i = 0; i < 2; i++) disk_init(&drive[i].disk, disk_mem, i);
    drive[0].exists = 1;
    drive[0].disk.cyl = bi->cyl; drive[0].disk.motor = 1;
    if (!look_in(0)) halt(0xf00);
    file_max = (u32)FILE_SECTORS * 512;
    file_buf = mem(file_max);
    work = mem(WORK_BYTES);
}

COLD static void load_sounds(void)          /* the tunes' samples and the effects */
{
    static const s8 *sfx_ptr[32];
    int i;
    /* longer than any other file: it runs on from file_buf into `work`, the next piece of memory */
    if (audio_packed_size + 511 > file_max + WORK_BYTES) halt(0x00f);
    load_file(F_AUDIO, file_buf);
    motors_off();
    TIMED("audio read ");
    drive[1].exists = disk_exists(&drive[1].disk);
    if (inflate(file_buf, audio_mem, audio_raw_size) != (int)audio_raw_size) halt(0xf0f);
    for (i = 1; i < (int)audio_raw_size; i++) audio_mem[i] += audio_mem[i - 1];
    for (i = 0; i < num_sfx && i < 32; i++) sfx_ptr[i] = (const s8 *)(audio_mem + sfx_off[i]);
    mod_init(num_samples, sample_info, audio_mem);
    mod_init_sfx(num_sfx, sfx_ptr, sfx_len);
    mod_irq_on();                           /* the music on the clock of its own from here (level 6) */
}

COLD static void set_up(void)
{
    const BootInfo *bi = (const BootInfo *)0x100;
    make_tables();
    share_memory(bi);
    start_chips();
    pictures_init();
    start_disks(bi);
    if (!TEST_STAGE) show_picture(0, 0);    /* the title; its music and all the sounds are still to come */
    load_sounds();
    load_kaela(0);
    motors_off();
    ser_text("set up ", blanks);
    ser_text("free chip ", chip_end - chip_at);
    ser_text("free mem ", mem_end - mem_at);
}

/* ---- the main loop ---- */
static u32 clock_at;                        /* the vertical blank the game has been played up to */

/* the title or a card is up: the next level is read behind it */
static void read_ahead(void)
{
    u32 since = blanks;
    in_seen = 0;
    load_ahead();
    clock_at = blanks - 1;
    since = clock_at - since;               /* (the game's clock ran on: enough of it for the card to take a press) */
    for (since = since > 60 ? 60 : since; since; since--) game_tick(&game, 0);
    if (in_seen & (IN_ATTACK | IN_JUMP)) in_ring[clock_at & (IN_RING - 1)] |= in_seen;
}

static void new_screen(void)
{
    update_music();
    refresh_screen();
    clock_at = blanks - 1;
#ifndef FIREBLADE_TEST
    if (game.mode == MODE_CARD || game.mode == MODE_TITLE) read_ahead();
#endif
}

/* the ticks that have come up since the last picture: at least one, and at most 4 (after that the game slows down) */
static int ticks_to_run(void)
{
    int n;
    while (blanks == clock_at) {}
    n = blanks - clock_at;
    if (n > 4) { clock_at += n - 4; n = 4; }
    return n;
}

/* F1..F10 on the title: straight to that level. 1 if she went */
static int warp_key(void)
{
    int k = key_code - KEY_F1;
    if (k < 0) return 0;
    key_code = -1;
    if (game.mode != MODE_TITLE || k >= num_level_stages || k >= 10) return 0;
    game_warp(&game, level_stage[k]);
    return 1;
}

static void run_ticks(int n)
{
    int sfx = 0;
    test_ticks(n);
    for (; n > 0 && game.serial == shown_serial; n--) {
        int in = test_input(in_ring[clock_at++ & (IN_RING - 1)]);
        if (warp_key()) break;
        game_tick(&game, in);
        sfx |= game.sfx;
        if (test_over()) break;
    }
    update_sfx(sfx);
    mod_hush(game.mode == MODE_PLAY && game.p.state == PS_DEAD);
}

static void draw(void)
{
    if (game.mode == MODE_PLAY) {
        test_drawing();
        render();
        show_hud();
        test_drawn();
        wait_blit();
        flip();
        test_shown();
    } else if (game.mode == MODE_SHOP || game.mode == MODE_OVER) update_menus();
    else if (game.mode == MODE_MAP) update_map();
    else if (game.mode == MODE_MENU && menu_shown != menu_key()) draw_menu(shown_list == pic_cop ? CAP_Y : MENU_CARD_Y);
}

int main(void)
{
    set_up();
    game_init(&game);
    test_start();
    update_music();
    clock_at = blanks;
    for (;;) {
        if (game.serial != shown_serial) new_screen();
        if (key_code == KEY_P && game.mode == MODE_PLAY && !game.credits && !game.demo) { pause(); continue; }
        run_ticks(ticks_to_run());
        if (game.serial == shown_serial) draw();
    }
}
