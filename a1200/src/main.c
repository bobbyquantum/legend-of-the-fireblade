/* Legend of the Fireblade: Amiga A1200 front end.
 *
 * Display: dual playfield, 2x fetch. Playfield 1 is the level: 4 bitplanes,
 * interleaved, as wide as the widest level (tiles drawn once per level),
 * scrolled with bitplane pointers plus BPLCON1. Playfield 2 is the region's
 * parallax backdrop (4 bitplanes, a repeating 384 px strip) in bands of any
 * height: the copper re-points it at the first line of each, so each band
 * scrolls at its own rate. The top 16 lines come from a separate HUD bitmap:
 * the copper switches pointers, modulos and scroll at line 16. The copper also
 * paints the sky, a new colour 0 every 2 lines. Kaela is two AGA 64 px wide
 * attached sprite pairs (15 colours), the second one shared with her fireballs
 * and the effects. Enemies, bosses and projectiles are blitter objects with
 * background save/restore. Title, story cards and the ending are text drawn
 * into the playfield bitmap.
 *
 * The program takes over the machine OS-friendly-ish (LoadView(NULL),
 * OwnBlitter, Forbid, interrupts and DMA saved) and puts everything back on
 * exit, so it runs from Workbench, the Shell, or the boot disk.
 *
 * Controls: joystick in port 2. Left/right run, up or 2nd button jump, fire
 * attacks, down while running rolls, down+fire casts. F1-F10 on the title
 * screen start at that level, P pauses. Right mouse button or Esc quits.
 */
#include "amiga.h"
#include "tiles.h"
#include "game.h"
/* screens, set-up and other once-in-a-while code: built small (-Os), the disk is full */
#define COLD __attribute__((cold, noinline))
/* frame() has only main() to call it, which runs once: gcc would build it, and all it calls, small and slow */
#define HOT __attribute__((hot))

#include "mod.h"
#include "pic.h"

void *SysBase;
extern const char *const *const stage_lines[];
extern const int stage_num_lines[];
extern const short stage_theme[];
extern const short level_stage[];
extern const int num_level_stages;
extern const unsigned short kaela_palettes[];
static u16 *tile_bank;                     /* the region's tiles (from FB.<theme>), tile_positions x 64 words */
extern const u32 theme_palettes24[], theme_sky24[];
extern const u32 theme_flash_sky24[];     /* per theme: the sky goes half way to it in lightning */
extern const int tile_positions;
extern const u8 *const level_gfx[];
extern const u16 backdrop_bands[];     /* per theme, 16: first line << 8 | scroll rate in 1/16; 0 ends */
extern const u8 backdrop_bandpal24_z[];  /* per theme, per band (16), the 16 colours in effect in that band */
extern const int backdrop_bandpal24_n;
static u32 backdrop_bandpal24[8 * 256];   /* (unpacked at start-up: build_assets keeps the themes to 8) */
extern const u8 *backdrop_data[];        /* per theme, DEFLATE-packed in its loaded FB.<theme>, 0 = none */
extern const unsigned char *const kaela_sets[];   /* per sword: each frame's halves (build_assets.py), deflated */
extern const unsigned long kaela_set_bytes[];     /* each set's size unpacked */
extern const short kaela_part_rows[];             /* per set, frame and half: first row in the cell, height (0: empty) */
extern const unsigned long kaela_part_off[];      /* per set, frame and half: offset in the set, unpacked */
extern const unsigned long kaela_slot_words;      /* the most words one sprite of a half takes */
extern const u32 tune_size[];
void lz_decode(const u8 *in, u8 *out, u32 size);
void chunky4_planes(const u8 *in, u8 *out, int n, int plane, int next);     /* chunky.S */
int inflate(const u8 *in, u8 *out, u32 max);     /* raw DEFLATE (inflate.c): the art packed by build_assets.py */
#define KAELA_SLOTS 8                       /* her frames kept unpacked: a run's cycle, and a little more */
static u16 *kaela_buf[KAELA_SLOTS];
static int kaela_key[KAELA_SLOTS], kaela_age[KAELA_SLOTS], kaela_clock;
static u16 *sp_over[2];                     /* a line of hers the control words are over (sprites_show) */
static int kaela_shown;                     /* the slot on screen */
static int kaela_set = -1;
static u8 *kaela_blob;                      /* the sword's set in use, unpacked from kaela_sets */
static u32 kaela_blob_max;
static u8 bit_rev[256];                     /* each byte's bits in reverse order, for mirroring */
static u8 *tune_buf;
extern const unsigned char font_data[];
extern const unsigned int hud_palette24[];          /* the HUD's own 16 colours (tools/art/hud.py) */
extern const unsigned char hud_art[], hud_bar_rows[], hud_ice_icon[];
extern const unsigned short hud_hearts[];
extern const short hud_layout[];
extern const u8 *const tune_data[];  /* the tunes, deflated (mod.c says how they are laid out) */
extern const int num_tunes, num_samples;
extern const u16 sample_info[][4];
extern const u32 audio_raw_size, audio_packed_size;  /* FB.audio: the tunes' samples and the effects (build_assets.py) */
extern const u32 sfx_off[];          /* each effect's offset in it */
extern const int sfx_len[], num_sfx;
static u8 *audio_mem;                /* FB.audio unpacked (Chip RAM): the samples every tune shares, then the effects */
static const s8 *sfx_ptr[32];
extern const short stage_music[];

typedef struct {
    const u16 *gfx, *mask;
    const u8 *rows;                         /* per frame: first used row, rows used */
    short fw, fh, n, ox, oy;                /* frame size, frames per facing, draw offset */
    u8 *cols;                               /* per frame, both facings (start-up): first word used, words used */
} Sheet;
extern Sheet bob_sheets_src[];              /* gfx: packed right-facing frames, no masks (grunts: from FB.<theme>) */
extern const int num_bob_sheets;
static Sheet bob_sheets[48];                /* both facings + masks, built at start-up */
extern const short boss_sheet[], walker_a_sheet[], walker_b_sheet[], flyer_sheet[], npc_sheet[];
extern const short rock_chunk_sheet, shrine_sheet[4], shots_sheet[];
extern const signed char shots_frame[];         /* [region * NUM_SF + SF_*]: its place in the region's sheet, or -1 */
enum { SHEET_PROJECTILES };                 /* the first of them (sheets.py SHEETS) */

#define LEVEL_PX_W   (120 * 16)
#define BM_W         (LEVEL_PX_W + 64)      /* a spare long for the scroll fetch, and one for bobs
                                             * overhanging the left edge (they spill into the
                                             * previous row's end, which is never on screen) */
#define BOB_X_MIN    (-32)
#define BM_ROW       (BM_W / 8)             /* bytes per plane row */
#define BM_LINE      (BM_ROW * 4)           /* interleaved: 4 plane rows per line */
#define BM_SIZE      (BM_LINE * 256)
#define FETCH_BYTES  44                     /* 11 longs: 2x fetch from DDFSTRT */
#define DDF_START    0x0028
#define DDF_STOP     0x00c8
#define SCROLL_H     32                     /* bitmap pixels fetched left of the window */
/* BPLCON1 scroll field for a lowres delay of 0-63 px (AGA: PFxH5-2 + PFxH7-6) */
#define pf1_delay(d) (((d) & 15) | (((d) & 0x30) << 6))
#define pf2_delay(d) ((((d) & 15) << 4) | (((d) & 0x30) << 10))
#define HUD_X        SCROLL_H               /* HUD bitmap pixel shown at column 0 */
#define BG_PERIOD    384                    /* backdrop repeats every 384 px */
#define BG_W         (BG_PERIOD + 384)      /* period + one fetch, a multiple of 32 */
#define BG_ROW       (BG_W / 8)
#define BG_LINE      (BG_ROW * 4)
#define BG_SIZE      (BG_LINE * 256)
#define BG_SRC_ROW   (BG_PERIOD / 8)        /* packed backdrop: one period, lines 16-255 */
#define HUD_ROW      FETCH_BYTES
#define HUD_LINE     (HUD_ROW * 4)
#define HUD_SIZE     (HUD_LINE * (HUD_H + BOSS_ROWS))
#define MAX_BOBS     (MAX_ENEMIES + 2 * MAX_SHOTS + GOLEM_PARTS + 1)
#define MAX_SLOTS    (6 * MAX_BOBS)
#define SAVE_SIZE    (48 * 1024)            /* backgrounds under this frame's bobs, packed */
/* the one block with the level's bitmap, the HUD, the bobs' backgrounds, the backdrop and its flames */
#define SCREENS_SIZE (BM_SIZE + HUD_SIZE + SAVE_SIZE + BG_SIZE + flame_buf_bytes)
#define SPR_X0       0x80                   /* sprite position of screen pixel 0, 0 */
#define SPR_Y0       0x2c
#define SPR_TOP      0x1a                   /* the first line a sprite can be on */

#define FRAME_LINE   301                    /* below the display: a frame begins (raster line) */

/* gcc may emit calls to these */
void *memset(void *d, int c, unsigned long n) { u8 *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }

static u16 null_sprite[16] __attribute__((aligned(8)));
static Game game;
static u8 *bitmap, *hud, *save_buf, *backdrop;
static int backdrop_theme = -1;
typedef struct { u8 *dest, *save; u16 size, mod; } Slot;
static Slot slots[2][MAX_SLOTS];  /* what goes back: a bob's cleared and saved parts */
/* A boss's arena is small enough for the level bitmap to hold it three times side by side: two that take turns on the
 * screen, and one without anything that moves, which what the bobs covered is put back from. So there the next frame is
 * drawn out of sight and shown when it is done: nothing can flicker, however full the fight. Elsewhere (longer rooms)
 * the bobs are drawn into the bitmap on show, ahead of the beam. */
#define PF_COPY      ((BM_ROW / 3) & ~7)    /* bytes from one of the three to the next */
#define PF_CLEAN     (2 * PF_COPY)
static int dbl, pf_draw, pf_show;           /* a room held three times? The copy drawn into and the one on show (bytes) */
static u32 save_used;
static int num_slots[2];                    /* one list for each of the two on show (else only the first) */
static int shown_serial = -1, hud_key = -1, shown_mode = -1;
static int redrawn;                         /* this frame draws a new screen (its timing doesn't count) */
static int bg_played;                       /* the vertical blank played this frame's music (music_bg) */
static int paused, pause_fire;
static int draw_cam;                        /* camera plus screen shake */

#include "profile.inc.c"          /* test builds: how long each part of a frame took */
#include "copper.inc.c"           /* the copper list, built at start-up */
#include "blit_queue.inc.c"       /* the blit queue */
#include "playfield.inc.c"        /* the level's bitmap: tiles, gates, flames, scrolling */
#include "backdrop_fx.inc.c"      /* living backdrops: colour effects from backdrops.json "fx" */
#include "camera.inc.c"           /* amiga/: camera shake */
#include "weather.inc.c"          /* ambient particles */
#include "theme.inc.c"            /* a region's colours */

static void load_backdrop(int theme);
#include "screens.inc.c"          /* amiga/: cards, shop, game over, the pause map */

#include "hud.inc.c"              /* amiga/: the HUD and the boss's row */

#include "bobs.inc.c"             /* bobs: enemies, bosses and shots */
#include "sheets.inc.c"           /* a level's sheets of frames, unpacked for the blitter */
#include "kaela.inc.c"            /* Kaela's frames, unpacked for the sprites */
#include "sprites.inc.c"          /* the sprite chains: Kaela, her fireballs, the effects */
#include "world_map.inc.c"        /* the world map (MODE_MAP) */
#include "flames.inc.c"           /* animated flames in the backdrop */
#include "cutscenes.inc.c"        /* the story's pictures, and the loading screen */
#include "region.inc.c"           /* a region's file */
#include "screen_changes.inc.c"   /* a new level or card is drawn */
#include "transitions.inc.c"      /* fading out of the old picture and into the new one */
#include "sfx_priority.inc.c"     /* amiga/: which effect is heard */
#include "sound.inc.c"            /* sound: which effect plays, and which tune */
#include "joystick.inc.c"         /* amiga/: the joystick */
#include "input.inc.c"            /* the keyboard */
#include "takeover.inc.c"         /* the machine taken over from AmigaOS, and given back */
#include "test_run.inc.c"         /* test builds: the scripted input, the freeze and what it shows */
#include "menus.inc.c"            /* the pause, the shop, game over and the start menu */

/* ---- memory ---- */
static u8 *sheets_mem;                      /* the block with everything unpacked: Kaela's frames, tunes, tiles, sheets */
static u32 sheets_size;

/* all the memory the game needs, and the sounds read into it; 0 if there isn't enough, or FB.audio can't be had */
COLD static int alloc_memory(void)
{
    u32 tune_max;
    int i;
#ifdef FIREBLADE_TEST
    free_at_start = AvailMem(MEMF_CHIP | MEMF_LARGEST);
#endif
    bitmap = AllocMem(SCREENS_SIZE, MEMF_CHIP | MEMF_CLEAR);
    if (!bitmap) { fail_colour(0xf00, SCREENS_SIZE); return 0; }
    hud = bitmap + BM_SIZE;
    save_buf = hud + HUD_SIZE;
    backdrop = save_buf + SAVE_SIZE;
    flame_buf = backdrop + BG_SIZE;
    map_mem = AllocMem(MAP_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!map_mem) { fail_colour(0xff0, MAP_BYTES); return 0; }
    for (i = 0, sheets_size = 0; i < game_num_levels; i++)
        if (level_sheet_bytes(i) > sheets_size) sheets_size = level_sheet_bytes(i);
    for (i = 0, tune_max = 0; i < num_tunes; i++) if (tune_size[i] > tune_max) tune_max = tune_size[i];
    tune_max = (tune_max + 7) & ~7;
    for (i = 0, kaela_blob_max = 0; i < 3; i++)
        if (kaela_set_bytes[i] > kaela_blob_max) kaela_blob_max = (kaela_set_bytes[i] + 7) & ~7;
    sheets_size += region_file_max;          /* the region's file, at the pool's far end */
    sheets_size += tile_positions * 128;    /* the region's tiles */
    sheets_size += KAELA_SLOTS * 4 * kaela_slot_words * 2 + kaela_blob_max + tune_max;
    sheets_mem = AllocMem(sheets_size, MEMF_CHIP);
    if (!sheets_mem) { fail_colour(0x0f0, sheets_size); return 0; }
    for (i = 0; i < KAELA_SLOTS; i++) {     /* 8-byte aligned, as AGA sprites need */
        kaela_buf[i] = (u16 *)sheets_mem + i * 4 * kaela_slot_words;
        kaela_key[i] = -1;
    }
    kaela_blob = sheets_mem + KAELA_SLOTS * 4 * kaela_slot_words * 2;
    tune_buf = kaela_blob + kaela_blob_max;
    for (i = 0; i < 256; i++) {
        int k, r = 0;
        for (k = 0; k < 8; k++) if (i & (1 << k)) r |= 0x80 >> k;
        bit_rev[i] = r;
    }
    tile_bank = (u16 *)(tune_buf + tune_max);
    region_buf = (u8 *)tile_bank + tile_positions * 128;
    sheet_pool = region_buf + region_file_max;

    /* the music's samples and the sound effects: FB.audio, read into the (still empty) sheet pool and unpacked into
     * Chip RAM of their own; the file is delta-coded, each byte the change from the one before */
    audio_mem = AllocMem(audio_raw_size, MEMF_CHIP);
    if (!audio_mem) { fail_colour(0x00f, audio_raw_size); return 0; }
    {
        u32 fh = dos_base ? DosOpen(dos_base, "PROGDIR:FB.audio", MODE_OLDFILE) : 0;
        int n = 0;
        u8 acc = 0;
        if (fh) {
            if ((u32)(sheets_mem + sheets_size - sheet_pool) >= audio_packed_size)
                n = DosRead(dos_base, fh, sheet_pool, audio_packed_size);
            DosClose(dos_base, fh);
        }
        if (n != (int)audio_packed_size || inflate(sheet_pool, audio_mem, audio_raw_size) != (int)audio_raw_size) {
            fail_colour(0xf0f, audio_raw_size);
            return 0;
        }
        for (i = 0; i < (int)audio_raw_size; i++) { acc += audio_mem[i]; audio_mem[i] = acc; }
        for (i = 0; i < num_sfx && i < 32; i++) sfx_ptr[i] = (const s8 *)(audio_mem + sfx_off[i]);
    }

#ifdef FIREBLADE_TEST
    free_after = AvailMem(MEMF_CHIP | MEMF_LARGEST);
#endif
    return 1;
}

COLD static void free_memory(void)
{
    if (audio_mem) FreeMem(audio_mem, audio_raw_size);
    if (sheets_mem) FreeMem(sheets_mem, sheets_size);
    if (map_mem) FreeMem(map_mem, MAP_BYTES);
    if (bitmap) FreeMem(bitmap, SCREENS_SIZE);
}

/* ---- one frame ---- */

/* does the picture on show fade into the next one? Not to or from the map or a panel, which have copper lists of
 * their own */
static int fades(void)
{
    return shown_serial >= 0 && shown_mode != MODE_MAP && game.mode != MODE_MAP && cut_stage < 0;
}

/* a transition: only the colours change, the game waits. 1 if this frame is part of one */
static int transition(void)
{
    if (fade_out || fade_in) {
        if (fade_out) trans_set(--fade_out * 256 / trans_frames());
        else trans_set((trans_frames() - --fade_in) * 256 / trans_frames());
        if (!fade_out && !fade_in) return 0;
        mod_frame();
        return 1;
    }
    if (game.serial == shown_serial || !fades()) return 0;
    fade_snapshot();                        /* the old picture fades out first */
    trans_iris = shown_mode == MODE_PLAY && game.mode == MODE_PLAY;
    fade_out = trans_frames();
    return 1;
}

/* until the beam is below the display, where it is safe to change things */
static void wait_frame(void)
{
    if (dbl_drawn) {                        /* the frame drawn out of sight: shown once it is done */
        wait_blit();
        if (beam_line() < FRAME_LINE) wait_line(FRAME_LINE);    /* (done just after the line: still in time) */
        dbl_drawn = 0;
    } else
        wait_line(FRAME_LINE);
    test_frame_begins();
}

/* what the copper reads at the top of the frame: the scroll, the sprites */
static void show_view(int play)
{
    draw_cam = play ? shake_cam() : game.cam_x;
    set_scroll(play ? draw_cam : 0, play);
    update_sprites(redrawn);
    if (!redrawn) PROF(8);
    iris_track();
    update_weather(cur_theme, game.tick, draw_cam, play);
}

/* a new screen, drawn in the dark */
static void draw_new_screen(void)
{
    int faded = fades();
    if (faded) show_blank();
    music_bg(1);
    refresh_screen();
    loader_hide();                          /* (if a file was read: the loader's list stays on, black) */
    music_bg(0);
    bg_played = 1;
    if (!faded && region_loaded) show_copper(copper);
    region_loaded = 0;
    if (faded && cut_stage < 0) {           /* now fade in (a panel shown instead fades itself in) */
        fade_snapshot();
        trans_set(0);
        fade_in = trans_frames();
        show_copper(copper);
    }
    show_view(game.mode == MODE_PLAY);
}

/* the level: what moves in it, the effects and the HUD */
static void draw_play(void)
{
    clear_gates();
    if (!dbl) animate_tiles(game.tick, draw_cam);
    animate_flames(game.tick, draw_cam);
    if (!dbl || redrawn) bobs_draw();
    PROF(2);
    if (!fade_in) update_fx(cur_theme, game.tick);
    if (!frozen && !paused) update_hud();
}

/* The order matters. First what the copper reads at the top of the frame
 * (scroll, sprite pointers), within the ~12 lines before it does. Then the
 * bobs, straight away: the bitmap is the one on show, so a bob must be back
 * before the beam reaches it (later, birds near the top of the screen
 * flicker). In a boss's arena (dbl) they are drawn already, by draw_ahead. */
static void draw_frame(void)
{
    int play = game.mode == MODE_PLAY && !redrawn && !paused;
    if (!redrawn) show_view(play);
    PROF(1);
    if (!dbl) bobs_restore();
    if (redrawn) {
        draw_new_screen();
        play = game.mode == MODE_PLAY;
    }
    PROF(0);
    if (game.mode == MODE_MAP) { wait_blit(); update_map(); }
    if (!redrawn) update_menus();
    if (play) draw_play();
    if (!paused && !bg_played) mod_frame();
    bg_played = 0;
    PROF(3);
    test_frame_drawn();
}

/* the game's tick, and what the next frame needs made while there is no hurry */
static void run_tick(int input)
{
    test_tick(input);
    if (game.boss >= 0) golem_prepare(&game.e[game.boss]);   /* (none: no golem) */
    PROF(5);
    sprites_build(1);
    PROF(4);
    update_sound();
    test_frame_done();
}

/* one frame; 0 to quit */
HOT static int frame(void)
{
    int input;
    wait_frame();
    if (transition()) {
        poll_keyboard();
        return !quit_pressed();
    }
    redrawn = game.serial != shown_serial;
    draw_frame();
    poll_keyboard();
    if (quit_pressed()) return 0;
    input = read_input();
    if (!warp_key()) {
        pause_keys(input);
        if (!paused) run_tick(input);
    }
    return 1;
}

/* ---- start ---- */
COLD static void start_game(void)
{
    int i;
    theme_init();
    fx_init();
    build_copper();
    build_map_copper();
    mod_init(num_samples, sample_info, audio_mem);
    mod_init_sfx(num_sfx, sfx_ptr, sfx_len);
    game_init(&game);
    test_start();
    for (i = 4; i < 8; i++) set_ptr(cl_spr + i * 4, null_sprite);
    set_scroll(0, 0);
    update_sprites(1);
}

int main(void)
{
    void *message = workbench_message();
    if (open_libraries()) {
        if (alloc_memory()) {
            start_game();
            take_over();
            while (frame()) {}
            give_back();
        }
        free_memory();
        close_libraries();
    }
    if (message) { Forbid(); ReplyMsg(message); }
    return 0;
}
