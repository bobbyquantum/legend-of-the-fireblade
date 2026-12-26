/* ---- cutscenes ----
 * A story card shows Bobby's picture, 320x160 in up to 239 colours, on the
 * map's 256-colour copper list, with its caption under it in colours of its
 * own. The pictures are in FB.pics on the disk (tools/assets/cutscenes.py): to
 * read one the OS is let back in for a moment (os_up), with a vertical blank
 * server that keeps the music playing and our copper list on screen, then
 * taken over again (os_down). It is read into the far end of the level
 * bitmap and unpacked (pic.c: about 5 seconds) straight into the screen's
 * rows. While a panel is on show the next one is unpacked behind it, or the
 * next level's region read (cut_read_ahead), so that only the first card of
 * a few is waited for. No file, or a bad one: the card shows its text.
 * Test builds never read them unless built with -DCUT_TEST. */
extern void vb_server(void);
extern const u8 cut_pics[];                 /* which picture of FB.pics each cut is */
extern const short map_pic;
extern const short stage_cut[], stage_num_cuts[], stage_num_caption[];
extern const char *const *const stage_caption[];

#define CUT_Y      20                       /* panel rows 20-179 */
#define CUT_H      160
#define CAP_Y      190                      /* caption: 4 lines of 14 */
#define PICS_NEAR  MAP_BYTES                /* while a picture is unpacked, in the bitmap after the screen: pic_show's table, */
#define PICS_WORK  (PICS_NEAR + PICSHOW_NEAR)   /* pic_decode's memory */
#define PICS_BUF   (PICS_WORK + PIC_WORK)   /* and the packed picture, */
#define PICS_MAX   (24 * 1024)              /* at most this long (cutscenes.py write_pics) */
#define CUT_BYTES  (CUT_H * MAP_LINE)
#define CUT_AHEAD  (PICS_BUF + PICS_MAX)    /* the next panel, unpacked while this one is on show */
_Static_assert(CUT_AHEAD + CUT_BYTES <= BM_SIZE, "a picture is unpacked within the bitmap");
#define CUT_AHEAD_AT 26                     /* frames into a panel: read ahead, and from then on FIRE turns the page */
enum { CC_SHADOW = PIC_COLOURS + 1, CC_RULE_DARK, CC_RULE, CC_RULE_HI, CC_TEXT };

static void *gfx_base, *dos_base;
static u16 os_dma, os_int;                  /* the OS's DMA and interrupts, as we found them */
static volatile int in_os;
/* The keyboard is read off CIA-A's interrupt flags (poll_keyboard), and reading them clears the two timers'
 * flags as well. Those timers are timer.device's: a flag taken while a request of trackdisk's was running
 * (a head step, a spin-up) would leave it waiting for ever, and the next file read with it, on a black screen.
 * So the flags taken are kept and handed back through cia.resource when the system is let in again. */
static void *ciaa_res, *ciab_res;
static u8 cia_eaten;
static struct { void *succ, *pred; u8 type; s8 pri; const char *name; void *data; void (*code)(void); }
    vb_int = { 0, 0, 2, -60, "Fireblade", 0, vb_server };
static u32 cut_pal[256];
static int cut_stage = -1, cut_k, cut_level, cut_dir, cut_timer, cut_swallow;
static u32 ahead_pal[256];
static int ahead_stage = -1, ahead_k;       /* the panel at CUT_AHEAD */
static volatile int ahead_on, ahead_free, ahead_input;  /* reading ahead; the buttons were let go; what was pressed since */
static int read_input(void);
static void load_region(int theme);
static int region_loaded;

/* ---- loading ----
 * While a file is read (a region's, a story picture's) and the new screen is built, Kaela runs on the spot in the dark
 * over the glow of embers at her feet, instead of a plain black screen. Her run frames go into her own slots
 * (kaela_unpack: no memory of its own), shown on sprites 0/1 by a copper list of the loader's own with the playfield
 * off, so the bitmap can be written meanwhile. The vertical blank server (vb_tick: it runs while the OS is let in and
 * while a screen is built) steps her frames, flickers the embers and fades her in; loader_hide fades her out. Only on
 * the Amiga: Godot has nothing to wait for. */
#define LOAD_RUN    6                       /* her run cycle, KF_RUN0.. */
#define LOAD_STEP   4                       /* frames per pose */
#define LOAD_X      128                     /* the half with her body: her middle on the screen's */
#define LOAD_FEET   176                     /* screen line under her feet */
#define LOAD_GLOW   12                      /* lines of glow below them */
#define LOAD_POOL   24                      /* colour changes across each (one copper move: 8 pixels) */
#define LOAD_FADE   8                       /* levels (frames) of fading in and out */
static u16 load_copper[2 * (7 + 16 + 16 + LOAD_GLOW * (LOAD_POOL + 2) + 1)] __attribute__((aligned(8)));
static u16 *load_spr[LOAD_RUN][2];
#define LOAD_COLS   (15 + LOAD_GLOW * LOAD_POOL)
static u16 load_rgb[LOAD_COLS];             /* 12-bit colours at full level: hers, then the pool of glow's */
static short load_col[LOAD_COLS];           /* where each one's word is in load_copper */
static short load_cl_spr;
static volatile short load_level, load_in, load_clock, load_pose, load_shown_level = -1;

static void load_set_level(void)            /* (only when the level changes: the pool is ~300 colours) */
{
    int i, lv = load_level;
    if (lv == load_shown_level) return;
    load_shown_level = lv;
    for (i = 0; i < LOAD_COLS; i++) {
        u16 c = load_rgb[i];
        load_copper[load_col[i]] = (((c >> 8) & 15) * lv / LOAD_FADE) << 8 |
                                   (((c >> 4) & 15) * lv / LOAD_FADE) << 4 | ((c & 15) * lv / LOAD_FADE);
    }
}

static void load_set_pose(int f)
{
    int s;
    for (s = 0; s < 2; s++) {
        u32 a = (u32)load_spr[f][s];
        load_copper[load_cl_spr + s * 4 + 1] = a >> 16;
        load_copper[load_cl_spr + s * 4 + 3] = a & 0xffff;
    }
}

static void loader_tick(void)               /* each vertical blank, from vb_tick */
{
    if (vb_cop != (u32)load_copper) return;
    if (++load_clock >= LOAD_STEP) {
        load_clock = 0;
        if (++load_pose >= LOAD_RUN) load_pose = 0;
        load_set_pose(load_pose);
    }
    if (load_in && load_level < LOAD_FADE) load_level++;
    load_set_level();
}

COLD static void loader_show(void)
{
    static const u32 glow_top = 0xb04010, glow_mid = 0x601804;
    int n = 0, f, s, i;
    u16 *c = load_copper;
    if (kaela_set < 0) kaela_load_set(0);   /* before the game starts (the title's picture): the wooden sword's */
    for (f = 0; f < LOAD_RUN; f++) {
        int slot = kaela_unpack(KF_RUN0 + f, 0), k = KAELA_HALF(KF_RUN0 + f, 0), h = kaela_part_rows[k * 2 + 1];
        u16 *spr = kaela_buf[slot];
        if (!h) { load_spr[f][0] = load_spr[f][1] = null_sprite; continue; }
        for (s = 0; s < 2; s++, spr += 16 + h * 8) {
            sprite_ctl(spr, LOAD_X, LOAD_FEET - 64 + kaela_part_rows[k * 2], h, s);
            load_spr[f][s] = spr;
        }
    }
#define LCM(r, v) (c[n++] = (r), c[n++] = (v))
    LCM(FMODE, 0x000d); LCM(BPLCON0, 0x0201); LCM(BPLCON3, 0x0c02); LCM(BPLCON4, 0x0011);   /* BRDSPRT: with no playfield it is all border */
    LCM(DIWSTRT, 0x2c81); LCM(DIWSTOP, 0x2cc1); LCM(DIWHIGH, 0x2100);
    load_cl_spr = n;
    for (i = 0; i < 8; i++) {
        LCM(SPR0PTH + i * 4, (u32)null_sprite >> 16);
        LCM(SPR0PTH + i * 4 + 2, (u32)null_sprite & 0xffff);
    }
    LCM(COLOR00, 0);
    for (i = 0; i < 15; i++) {
        load_rgb[i] = kaela_palettes[kaela_set * 16 + 1 + i];
        load_col[i] = n + 1;
        LCM(COLOR00 + (17 + i) * 2, 0);
    }
    /* a pool of light under her feet: bright at the top and in the middle, dying away down and to the sides.
     * Each line waits for the pool's left edge, then a move per 8 pixels across it (the copper's own pace). */
    for (i = 0; i < LOAD_GLOW; i++) {
        int t = i * 256 / LOAD_GLOW, j;
        u32 g = t < 48 ? mix24(glow_top, glow_mid, t * 256 / 48) : mix24(glow_mid, 0, (t - 48) * 256 / 208);
        LCM((0x2c + LOAD_FEET + i) << 8 | ((0x81 + 160 - LOAD_POOL * 4) >> 1 & 0xfe) | 1, 0xfffe);
        for (j = 0; j < LOAD_POOL; j++) {
            int d = (2 * j + 1 - LOAD_POOL) * 256 / LOAD_POOL, w = 256 - (d < 0 ? -d : d);   /* 1 middle .. 0 edges */
            u32 rgb = mix24(0, g, w * w >> 8);
            load_rgb[15 + i * LOAD_POOL + j] = ((rgb >> 20) & 15) << 8 | ((rgb >> 12) & 15) << 4 | ((rgb >> 4) & 15);
            load_col[15 + i * LOAD_POOL + j] = n + 1;
            LCM(COLOR00, 0);
        }
        LCM(COLOR00, 0);
    }
    c[n++] = 0xffff; c[n++] = 0xfffe;
#undef LCM
    load_level = 0; load_shown_level = -1; load_clock = 0; load_pose = 0; load_in = 1;
    load_set_pose(0);
    show_copper(load_copper);
}

/* fade her out (blocking, a few frames): the loader's list stays on show, all black */
static void loader_hide(void)
{
    if (vb_cop != (u32)load_copper) return;
    load_in = 0;
    while (load_level > 0) {
        wait_line(301);
        load_level--;
        load_set_level();
#ifndef NO_SOUND
        if (!in_os) mod_frame();
#endif
    }
}

void vb_tick(void)
{
    loader_tick();
    if (!in_os) return;
    if (ahead_on && !ahead_input) {
        int in = read_input();
        if (!(in & (IN_ATTACK | IN_JUMP))) ahead_free = 1;
        else if (ahead_free) ahead_input = in;
    }
#ifndef NO_SOUND
    mod_frame();
#endif
    CUSTOM_L(COP1LC) = vb_cop;              /* graphics' own server has just put the system's list back */
}

/* While a screen is built (a region unpacked, a level drawn: seconds, on a real A1200) the music is played from
 * the vertical blank interrupt, the only one let through; the system stays shut out (Forbid). Before this the
 * player simply wasn't called and the last notes hung until the new screen was ready. */
static int bg_music;
static void music_bg(int on)
{
    bg_music = on;
    if (on) {
        in_os = 1;
        CUSTOM_W(INTREQ) = 0x0020;
        CUSTOM_W(INTENA) = 0xc020;          /* master + vertical blank */
    } else {
        CUSTOM_W(INTENA) = 0x0020;          /* (the blitter's stays on: the blit queue) */
        in_os = 0;
    }
}

/* The music (mod.c) turned all of CIA-B's interrupts off: back on with those the system had, but for the two timers,
 * which are ours */
static void ciab_give_back(void)
{
    if (ciab_res) *(volatile u8 *)0xbfdd00 = 0x80 | (AbleICR(ciab_res, 0) & 0x1c);
}

static void os_up(void)
{
    mod_irq_off();
    ciab_give_back();
    bq_remove();
    in_os = 1;
    DisownBlitter(gfx_base);
    CUSTOM_W(INTREQ) = 0x07f0;              /* ours only (audio, blitter, copper, blank): the system's stay pending */
    CUSTOM_W(DMACON) = os_dma;              /* the OS's channels (disk) back on, ours stay on */
    CUSTOM_W(INTENA) = os_int;
    if (ciaa_res && (cia_eaten & 0x07)) SetICR(ciaa_res, 0x80 | (cia_eaten & 0x07));
    cia_eaten = 0;
    Permit();
}

static void os_down(void)
{
    Forbid();
    OwnBlitter(gfx_base);
    WaitBlit(gfx_base);
    CUSTOM_W(INTENA) = 0x7fff;              /* what the system has pending stays so until os_up */
    bq_install();
    mod_irq_on();
    in_os = 0;
    CUSTOM_W(DMACON) = 0x0010;              /* disk DMA off */
    CUSTOM_W(DMACON) = 0x83e0;
    if (bg_music) music_bg(1);
}

static void cut_set_level(int lv)           /* 0 black .. 16 full */
{
    int i;
    for (i = 0; i <= CC_TEXT; i++) {
        u32 c = cut_pal[i];
        map_set_colour(i, ((((c >> 16) & 255) * lv >> 4) << 16) | ((((c >> 8) & 255) * lv >> 4) << 8) |
                          ((c & 255) * lv >> 4));
    }
}

static void cut_text(int x, int y, const char *s)
{
    int pass, r, p;
    const char *q;
    int cx;
    for (pass = 0; pass < 2; pass++)
        for (q = s, cx = x; *q; q++, cx += 8) {
            int c = *q - 32;
            if (c < 0 || c >= 95) c = 0;
            for (r = 0; r < 13; r++) {
                int px = cx + MAP_SCROLL_H + (pass ? 0 : 1), py = y + r + (pass ? 0 : 1);
                u32 bits = (u32)font_data[c * 13 + r] << (16 - (px & 7));
                u8 *d = bitmap + py * MAP_LINE + (px >> 3);
                u8 b0 = bits >> 16, b1 = bits >> 8;
                int col = pass ? CC_TEXT : CC_SHADOW;
                if (!bits) continue;
                for (p = 0; p < 8; p++, d += MAP_ROW)
                    if (col & (1 << p)) { d[0] |= b0; d[1] |= b1; } else { d[0] &= ~b0; d[1] &= ~b1; }
            }
        }
}

static void cut_rule(int y, int col)
{
    int x, p;
    for (x = 16; x < 304; x++) {
        u8 *d = bitmap + y * MAP_LINE + ((x + MAP_SCROLL_H) >> 3);
        u8 m = 0x80 >> ((x + MAP_SCROLL_H) & 7);
        int c = (x < 40 || x >= 280) ? CC_RULE_DARK : col;
        for (p = 0; p < 8; p++, d += MAP_ROW) if (c & (1 << p)) *d |= m; else *d &= ~m;
    }
}

/* the start menu in the title's caption (draw_menu, in the panels' 8 planes) */
COLD static void cut_menu(void)
{
    char line[16];
    int r, i, n;
    for (r = (CAP_Y + 7) * 8; r < (CAP_Y + 56) * 8; r++)
        for (i = 0; i < 15; i++) bitmap[r * MAP_ROW + ((96 + MAP_SCROLL_H) >> 3) + i] = 0;
    for (n = 0; menu_line(n, line); n++) {}
    for (i = 0; i < n; i++) {
        menu_line(i, line);
        cut_text(104, CAP_Y + (4 - n) * 7 + i * 14, line);
    }
    menu_shown = menu_key();
}

static void cut_fade_out(void);

/* now and then while reading ahead: once the player is done with the panel, the rest is waited for as usual */
static void ahead_poll(void)
{
    if (ahead_on && ahead_input && cut_level) { cut_fade_out(); loader_show(); }
}

static int pics_strip(void *show, const u8 *rows, int w, int lines)
{
    if (ahead_on && (ahead_input & IN_DOWN)) return 0;      /* DOWN + FIRE: the story is skipped */
    ahead_poll();
    return pic_show(show, rows, w, lines);
}

/* read picture i of FB.pics (the OS is in) and unpack it, from `screen` on, its colours to rgb[1..]; 0 if it can't be had */
COLD static int pics_show(int i, u8 *screen, u32 *rgb)
{
    static PicShow show;
    u8 *buf = bitmap + PICS_BUF;
    u32 fh = dos_base ? DosOpen(dos_base, "PROGDIR:FB.pics", MODE_OLDFILE) : 0, at[2];
    int ok = 0;
    if (!fh) return 0;
    DosSeek(dos_base, fh, i * 4, OFFSET_BEGINNING);
    if (DosRead(dos_base, fh, at, 8) == 8 && at[1] - at[0] <= PICS_MAX) {
        DosSeek(dos_base, fh, at[0], OFFSET_BEGINNING);
        ok = DosRead(dos_base, fh, buf, at[1] - at[0]) == (int)(at[1] - at[0]);
    }
    DosClose(dos_base, fh);
    show.near = bitmap + PICS_NEAR;
    show.screen = screen + MAP_SCROLL_H / 8;
    show.rgb = rgb + 1;
    return ok && pic_decode(buf, bitmap + PICS_WORK, pics_strip, &show);
}

COLD static void map_unpack(void)
{
    int up = in_os;
    if (!up) os_up();
    pics_show(map_pic, map_mem, map_palette24);
    if (!up) os_down();
    map_ready = 1;
}

/* get what comes after the card on show: the next panel, or the next level's region. Gives back the input the player
 * made meanwhile */
COLD static int cut_read_ahead(void)
{
    int stage = cut_stage, k = cut_k + 1;
    if (k >= stage_num_cuts[stage]) {
        if (game_stages[stage].reward & RW_INLINE) return 0;    /* (back to the level it came in the middle of) */
        for (stage++, k = 0; game_stages[stage].reward & RW_INLINE; stage++) {}
    }
    ahead_input = ahead_free = 0;
    ahead_on = 1;
    if (game_stages[stage].kind == STAGE_LEVEL) load_region(game_levels[game_stages[stage].level].theme);
    else if (stage_cut[stage] >= 0) {
        os_up();
        if (pics_show(cut_pics[stage_cut[stage] + k], bitmap + CUT_AHEAD, ahead_pal)) { ahead_stage = stage; ahead_k = k; }
        os_down();
    }
    ahead_on = 0;
    region_loaded = 0;                      /* (that is for a level about to be shown) */
    if (ahead_input && !cut_level) { loader_hide(); show_copper(map_copper); }
    return ahead_input;
}

/* read and show panel k of the stage's card; 0 if it can't be had */
COLD static int cut_show(int stage, int k)
{
    int i, ok, lines;
#if defined(FIREBLADE_TEST) && !defined(CUT_TEST)
    return 0;
#endif
    for (i = 0; i < 256; i++) map_set_colour(i, 0);
    if (ahead_stage == stage && ahead_k == k) {
        for (i = 0; i < CUT_BYTES / 4; i++) ((u32 *)(bitmap + CUT_Y * MAP_LINE))[i] = ((u32 *)(bitmap + CUT_AHEAD))[i];
        for (i = 0; i < 256; i++) cut_pal[i] = ahead_pal[i];
        ok = 1;
    } else {
        loader_show();                      /* Kaela runs while the picture is read */
        os_up();
        for (i = 0; i < 256; i++) cut_pal[i] = 0;
        ok = pics_show(cut_pics[stage_cut[stage] + k], bitmap + CUT_Y * MAP_LINE, cut_pal);
        if (!map_ready) map_unpack();       /* (with the title's: nobody minds a longer wait there) */
        os_down();
    }
    ahead_stage = -1;
    loader_hide();
    show_copper(map_copper);                /* (all black: the panel fades in) */
    if (!ok) {
        show_copper(copper);
        return 0;
    }
    /* the caption, centred in its 4 lines, between two gold rules */
    for (i = 0; i < 256 * MAP_LINE / 4; i++)
        if (i < CUT_Y * MAP_LINE / 4 || i >= (CUT_Y + CUT_H) * MAP_LINE / 4) ((u32 *)bitmap)[i] = 0;
    cut_pal[CC_SHADOW] = 0x000000; cut_pal[CC_RULE_DARK] = 0x402008;
    cut_pal[CC_RULE] = 0xb07820; cut_pal[CC_RULE_HI] = 0xf8d070; cut_pal[CC_TEXT] = 0xf8ecd0;
    cut_rule(CUT_Y - 4, CC_RULE); cut_rule(CUT_Y - 3, CC_RULE_HI);
    cut_rule(CUT_Y + CUT_H + 2, CC_RULE_HI); cut_rule(CUT_Y + CUT_H + 3, CC_RULE);
    lines = stage_num_caption[stage];
    menu_shown = 0;
    if (game.mode == MODE_MENU) cut_menu();
    else if (k == stage_num_cuts[stage] - 1 || k == 0)
        for (i = 0; i < lines; i++) {
            const char *t = stage_caption[stage][i];
            int len = 0;
            while (t[len]) len++;
            cut_text((320 - len * 8) >> 1, CAP_Y + (4 - lines) * 7 + i * 14, t);
        }
    cut_stage = stage; cut_k = k; cut_level = 0; cut_dir = 1; cut_timer = 0;
    return 1;
}

/* blocking fade to black of the panel on show (between panels, and when the card ends) */
static void cut_fade_out(void)
{
    int lv;
    for (lv = cut_level; lv >= 0; lv -= 2) {
        wait_line(301);
        cut_set_level(lv);
#ifndef NO_SOUND
        if (!in_os) mod_frame();
#endif
    }
    cut_level = 0;
}

/* once a frame on a panel: fade in; FIRE on a card with more panels shows the next.
 * Returns the input the game should see (FIRE swallowed while held). */
static int cut_frame(int input)
{
    if (cut_stage < 0 || (game.mode != MODE_CARD && game.mode != MODE_TITLE && game.mode != MODE_MENU) || game.stage != cut_stage)
        return input;
    if (cut_dir > 0 && cut_level < 16) cut_set_level(cut_level += 2);
    cut_timer++;
    if (cut_timer == CUT_AHEAD_AT && game.mode == MODE_CARD) {
        int in = cut_read_ahead();
        if (in) { input = in; game.prev_input = 0; cut_swallow = 0; }
    }
    if (cut_swallow) {
        if (input & (IN_ATTACK | IN_JUMP)) return input & ~(IN_ATTACK | IN_JUMP);
        cut_swallow = 0;
    }
    if ((input & (IN_ATTACK | IN_JUMP)) && !(input & IN_DOWN) && cut_k + 1 < stage_num_cuts[cut_stage] &&
        cut_timer >= CUT_AHEAD_AT) {
        cut_fade_out();
        cut_swallow = 1;
        if (!cut_show(cut_stage, cut_k + 1)) { game.serial++; cut_stage = -1; }
        return input & ~(IN_ATTACK | IN_JUMP);
    }
    return input;
}
