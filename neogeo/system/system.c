/* A system ROM for the Neo Geo arcade board, written from scratch for Legend of the Fireblade, so that the game needs no
 * file of SNK's. It does what the game asks of the real one and no more: starts the cartridge, reads the controls, counts
 * coins, keeps the settings and the cartridge's saved block in the battery-backed RAM, and has a page to change the
 * settings on (the TEST button, or switch 1 on the board).
 *
 * The calls, the shared variables and the cartridge header are the machine's documented interface, so the cartridge side
 * (neogeo/src) reads the same whichever system ROM is in.
 */
#include "neogeo.h"
#include "gfx.h"
#define COLD __attribute__((cold, noinline))

void enter_cart(void) __attribute__((noreturn));
void call_cart(u32 at);

/* ours, in the system's part of the work RAM */
typedef struct {
    volatile u16 blanks;
    u8 coin_was, coin_was2;
    u8 menu;                                /* the settings page has been asked for */
} Vars;
#define V ((Vars *)0x10F800)

/* the battery-backed RAM, 64 KB */
typedef struct {
    char magic[16];
    u16 cart;                               /* the cartridge (its number) the rest belongs to */
    u16 block_size;
    u8 dip[16];                             /* its settings, as BIOS_GAME_DIP */
    u8 coins, free_play;                    /* coins to a credit; nothing to pay */
    u16 sum;                                /* of the block */
} Saved;
#define SAVED ((volatile Saved *)0xD00100)
#define BLOCK ((volatile u8 *)0xD01000)
#define PART_COINS REG8(0xD00036)           /* coins towards the next credit */
static const char MAGIC[16] = "FIREBLADE SYS 2";

/* the cartridge's header */
#define CART_ID    REG16(0x108)
#define CART_BLOCK REG32(0x10E)
#define CART_BLOCK_SIZE REG16(0x112)
#define CART_DIPS  REG32(0x11A)
#define CART_PLAYER_START 0x128
#define CART_COIN_SOUND   0x134

static int cart_there(void)
{
    static const char id[7] = "NEO-GEO";
    int i;
    for (i = 0; i < 7; i++) if (REG8(0x100 + i) != id[i]) return 0;
    return 1;
}

/* ---- the screen ---- */
COLD void c_fix_clear(void)
{
    int i;
    VRAMADDR = FIXMAP; VRAMMOD = 1;
    for (i = 0; i < 40 * 32; i++) VRAMRW = ' ';
}
COLD void c_lsp_1st(void)                   /* no sprites */
{
    int i;
    VRAMADDR = SCB3; VRAMMOD = 1;
    for (i = 0; i < NUM_SPRITES; i++) VRAMRW = 0;
    VRAMADDR = SCB2;
    for (i = 0; i < NUM_SPRITES; i++) VRAMRW = 0x0fff;
}
static void text(int x, int y, int pal, const char *s)
{
    VRAMADDR = FIXMAP + 2 + y + x * 32; VRAMMOD = 32;
    while (*s) VRAMRW = pal << 12 | (u8)*s++;
}
static void number(int x, int y, int pal, unsigned v, int digits)
{
    char b[8];
    b[digits] = 0;
    while (digits) { b[--digits] = '0' + v % 10; v /= 10; }
    text(x, y, pal, b);
}
COLD static void screen(void)
{
    int i;
    BRDFIX = 0; PALBANK0 = 0; NOSHADOW = 0;
    LSPCMODE = 0;
    c_lsp_1st();
    c_fix_clear();
    for (i = 0; i < 16 * 16; i++) PALETTE[i] = ng_fix_pal[i >> 4][i & 15];
    PALETTE[4095] = 0x8000;
}
static void wait(int n)
{
    while (n--) { u16 b = V->blanks; while (V->blanks == b) {} }
}

/* ---- controls ---- */
static void read_pad(volatile u8 *p, u8 now)    /* status, previous, current, change, repeat, timer */
{
    u8 was = p[2];
    p[0] = 1; p[1] = was; p[2] = now; p[3] = now & ~was;
    if (now != was) { p[4] = now & ~was; p[5] = 16; }
    else if (!--p[5]) { p[4] = now; p[5] = 8; } else p[4] = 0;
}
static void read_controls(void)
{
    u8 was = BIOS_STATCURNT, now = ~STATUS_B & 15;
    read_pad(BIOS_P1, ~P1CNT);
    read_pad(BIOS_P2, ~P2CNT);
    BIOS_STATCURNT = now; BIOS_STATCHANGE = now & ~was;
}

static u8 bcd(int v) { return v / 10 << 4 | v % 10; }
static int from_bcd(u8 v) { return (v >> 4) * 10 + (v & 15); }

/* A coin counts when its switch has been in for two blanks and then lets go or not: on the way in. */
static int read_coins(void)                 /* the switches that went in now: 1 and 2 the slots, 4 the service button */
{
    u8 raw = ~STATUS_A & 7, seen, fresh;
    int bought = 0;
    seen = raw & V->coin_was;               /* in for two blanks */
    fresh = seen & ~V->coin_was2;
    V->coin_was = raw; V->coin_was2 = seen;
    if (fresh & 4) bought++;                /* the service button: a credit for nothing */
    if (fresh & 3) {
        PART_COINS = PART_COINS + (fresh & 1) + (fresh >> 1 & 1);
        while (PART_COINS >= SAVED->coins) { PART_COINS = PART_COINS - SAVED->coins; bought++; }
    }
    if (bought) {
        int c = from_bcd(CREDITS_P1) + bought;
        CREDITS_P1 = bcd(c > 99 ? 99 : c);
    }
    return fresh & 7;
}

static int all_free(void) { return SAVED->free_play || !(DIPSW & 0x40); }  /* the setting, or switch 7 on the board */
int c_credit_check(void) { return all_free() ? 99 : from_bcd(CREDITS_P1); }
void c_credit_down(void)
{
    int c = from_bcd(CREDITS_P1) - BIOS_CREDIT_DEC[0];
    if (!all_free()) CREDITS_P1 = bcd(c < 0 ? 0 : c);
}

/* once a blank, by the game */
void c_system_io(void)
{
    SRAMUNLOCK = 0;
    read_controls();
    if (read_coins()) call_cart(CART_COIN_SOUND);
    if ((BIOS_STATCHANGE & 1) && c_credit_check() >= 1) {
        BIOS_START_FLAG = 1;
        BIOS_CREDIT_DEC[0] = 1;
        call_cart(CART_PLAYER_START);
        if (BIOS_START_FLAG & 1) c_credit_down();
        BIOS_START_FLAG = 0;
    }
    if (!(SYSTYPE & 0x80)) {                /* TEST: the settings, from the start again after them */
        V->menu = 1;
        SWPBIOS = 0;
        __asm volatile ("jmp 0xC00444");
    }
}

void c_vblank(void)                         /* while the system has the machine */
{
    V->blanks++;
    read_controls();
    read_coins();
}

/* ---- settings ----
 * The cartridge's list, as the machine's documents have it: its name (16), two times and two counts (6, not used here),
 * ten bytes of default << 4 | number of choices, then 12 letters for each setting's name followed by its choices'. */
#define MAX_DIPS 10
static const u8 *dip_list(void) { return (const u8 *)CART_DIPS; }
static int dip_count(int k) { return dip_list()[22 + k] & 15; }
static const char *dip_text(int k, int choice)      /* choice -1: the setting's own name */
{
    const char *s = (const char *)dip_list() + 32;
    int i;
    for (i = 0; i < k; i++) s += 12 * (1 + dip_count(i));
    return s + 12 * (choice + 1);
}
COLD static void default_settings(void)
{
    int i;
    for (i = 0; i < 6; i++) SAVED->dip[i] = dip_list()[16 + i];
    for (i = 0; i < 10; i++) SAVED->dip[6 + i] = dip_list()[22 + i] >> 4;
    SAVED->coins = 1; SAVED->free_play = 0;
}
static void copy12(char *d, const char *s) { int i; for (i = 0; i < 12; i++) d[i] = s[i]; d[12] = 0; }

COLD static void clear_block(void) { SAVED->sum = ~SAVED->sum; }

COLD static void settings_page(void)
{
    int cur = 0, n = 0, i, drawn = 0, step;
    char b[14];
    while (n < MAX_DIPS && dip_count(n)) n++;
    step = n > 5 ? 1 : 2;
    screen();
    text(6, 2, NPAL_FIRE, "DIP SETTINGS");
    copy12(b, (const char *)dip_list()); text(22, 2, NPAL_WHITE, b);
    text(4, 24, NPAL_GREY, "UP DOWN      CHOOSE A SETTING");
    text(4, 25, NPAL_GREY, "LEFT RIGHT   CHANGE IT");
    text(4, 26, NPAL_GREY, "START        SAVE AND GO");
    for (;;) {
        u8 c;
        if (!drawn) {
            for (i = 0; i < n + 5; i++) {
                int y = 4 + i * step, p = i == cur ? NPAL_GOLD : NPAL_WHITE;
                text(3, y, p, i == cur ? ">" : " ");
                if (i < n) {
                    copy12(b, dip_text(i, -1)); text(5, y, p, b);
                    copy12(b, dip_text(i, SAVED->dip[6 + i])); text(20, y, p, b);
                } else if (i == n) { text(5, y, p, "COINS PER CREDIT"); number(23, y, p, SAVED->coins, 1); }
                else if (i == n + 1) { text(5, y, p, "FREE PLAY"); text(23, y, p, SAVED->free_play ? "ON " : "OFF"); }
                else text(5, y, p, i == n + 2 ? "FACTORY SETTINGS" : i == n + 3 ? "CLEAR THE SCORES" : "SAVE AND GO");
            }
            drawn = 1;
        }
        wait(1);
        c = BIOS_P1REPEAT | (BIOS_P1CHANGE & 0xf0);       /* (the stick repeats) */
        if (BIOS_STATCHANGE & 1) break;
        if (c & 3) { cur = (cur + ((c & 2) ? 1 : n + 4)) % (n + 5); drawn = 0; }
        if (c & 0x1c) {
            int d = (c & 4) ? -1 : 1;
            if (cur < n) SAVED->dip[6 + cur] = (SAVED->dip[6 + cur] + dip_count(cur) + d) % dip_count(cur);
            else if (cur == n) SAVED->coins = (SAVED->coins + 8 + d) % 9 + 1;
            else if (cur == n + 1) SAVED->free_play = !SAVED->free_play;
            else if (c & 0x10) {
                if (cur == n + 4) break;
                if (cur == n + 2) default_settings(); else clear_block();
                text(26, 4 + cur * step, NPAL_GREEN, "DONE");
            }
            drawn = 0;
        }
    }
    text(28, 26, NPAL_GREEN, "SAVED");
    wait(30);
}

/* ---- the cartridge's saved block: in its own RAM while it runs, in the battery-backed RAM when it hands over ---- */
static u16 block_sum(void)
{
    u16 s = 0x5a17, n = SAVED->block_size, i;
    for (i = 0; i < n; i++) s = (s << 1 | s >> 15) + BLOCK[i];
    return s;
}
COLD static void save_block(void)
{
    volatile u8 *from = (volatile u8 *)CART_BLOCK;
    u16 n = CART_BLOCK_SIZE, i;
    for (i = 0; i < n; i++) BLOCK[i] = from[i];
    SAVED->block_size = n;
    SAVED->sum = block_sum();
}
COLD static int load_block(void)
{
    volatile u8 *to = (volatile u8 *)CART_BLOCK;
    u16 n = CART_BLOCK_SIZE, i;
    if (SAVED->block_size != n || SAVED->sum != block_sum()) return 0;
    for (i = 0; i < n; i++) to[i] = BLOCK[i];
    return 1;
}

COLD static void run(int request)
{
    int i;
    __asm volatile ("move.w #0x2700,%%sr" : : : "cc");
    for (i = 0; i < 16; i++) BIOS_GAME_DIP[i] = SAVED->dip[i];
    c_fix_clear(); c_lsp_1st();
    CRTFIX = 0;
    BIOS_SYSTEM_MODE = 0x80;
    BIOS_USER_REQUEST = request;
    BIOS_USER_MODE = request ? 1 : 0;
    BIOS_START_FLAG = 0;
    enter_cart();
}

COLD static void to_cart(void)              /* the block as it was, or a new one of the game's making */
{
    run(load_block() ? 2 : 0);
}

COLD void c_system_return(void)
{
    if (V->menu) {
        V->menu = 0;
        BIOS_SYSTEM_MODE = 0;
        SOUND = 3;
        __asm volatile ("move.w #0x2000,%%sr" : : : "cc");
        settings_page();
        to_cart();
    }
    save_block();
    run(2);
}

COLD void c_boot(void)
{
    volatile u16 *w;
    int i;
    for (w = (volatile u16 *)0x100000; w < (volatile u16 *)0x10F200; w++) {
        *w = 0;
        if (!((u32)w & 0x3ff)) DIPSW = 0;
    }
    for (w = (volatile u16 *)0x10F300; w < (volatile u16 *)0x110000; w++) *w = 0;
    DIPSW = 0;
    SRAMUNLOCK = 0;
    COIN1_OPEN = 0; COIN2_OPEN = 0;
    BIOS_MVS_FLAG = 0x80; BIOS_COUNTRY = 2;
    screen();
    DIPSW = 0;
    SOUND = 3;
    IRQACK = 7;
    __asm volatile ("move.w #0x2000,%%sr" : : : "cc");
    if (!cart_there()) { text(13, 13, NPAL_RED, "NO CARTRIDGE"); for (;;) {} }
    for (i = 0; i < 16; i++) if (SAVED->magic[i] != MAGIC[i]) break;
    if (i < 16 || SAVED->cart != CART_ID) {
        for (i = 0; i < 16; i++) SAVED->magic[i] = MAGIC[i];
        SAVED->cart = CART_ID;
        default_settings();
        SAVED->block_size = 0; SAVED->sum = 0;
        CREDITS_P1 = 0; PART_COINS = 0;
    }
    if (SAVED->coins < 1 || SAVED->coins > 9) SAVED->coins = 1;
    text(10, 11, NPAL_FIRE, "FIREBLADE SYSTEM ROM");
    text(10, 13, NPAL_GREY, "RAM OK   CARTRIDGE OK");
    text(7, 24, NPAL_GREY, "TEST BUTTON: DIP SETTINGS");
    for (i = 0; i < 100; i++) {
        wait(1);
        if (!(SYSTYPE & 0x80)) V->menu = 1;
        if (BIOS_STATCHANGE & 1) break;
    }
    if (V->menu || !(DIPSW & 1)) { V->menu = 0; settings_page(); }
    to_cart();
}

COLD void c_fault(u32 pc)
{
    static const char hex[] = "0123456789ABCDEF";
    char b[9];
    int i;
    screen();
    for (i = 7; i >= 0; i--, pc >>= 4) b[i] = hex[pc & 15];
    b[8] = 0;
    text(12, 12, NPAL_RED, "FAULT AT"); text(21, 12, NPAL_RED, b);
    text(9, 14, NPAL_GREY, "SWITCH OFF AND ON AGAIN");
    for (i = 0; i < 600; i++) { volatile int k; for (k = 0; k < 500; k++) {} DIPSW = 0; }
    __asm volatile ("jmp 0xC00402");
}

/* gcc may emit calls to these */
void *memset(void *d, int c, unsigned long n) { u8 *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }
