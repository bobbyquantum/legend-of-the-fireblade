/* The vertical blank, coins and players */

static volatile u16 clock_;                 /* how far it is to the next tick, 16 bits of fraction */
static volatile u8 tick_in[16], tick_head;  /* the controls for each tick that has come up */
static u8 tick_tail;
static u8 held_in;                          /* pressed since the last tick (a press between two ticks isn't lost) */
static volatile u8 ready;                   /* a frame is there to be shown */
static u8 want_flash, want_dark;            /* it is shown in the other palettes, or darkened */
static u16 sp_y[384], sp_x[384];            /* every sprite's height and place, as SCB3 and SCB4 have them */
#define FIXQ 320
static u16 fixq_at[FIXQ], fixq_v[FIXQ];
static u8 fix_all;                          /* more has changed than that: all of it goes */
static int fixq_n;

#define SNDQ 16
static volatile u8 sndq[SNDQ], snd_head, snd_tail;
static void sound(int c)
{
    if ((u8)(snd_head - snd_tail) >= SNDQ) return;
    sndq[snd_head & (SNDQ - 1)] = c;
    snd_head++;
}
static void send_sound(void)
{
    if (snd_tail != snd_head) { SOUND = sndq[snd_tail & (SNDQ - 1)]; snd_tail++; }
}

/* the stick and buttons as the game's IN_*; C casts and D dodges by doing the stick's moves for her */
enum { MAC_NONE, MAC_FIRE, MAC_DODGE };
static volatile u8 pad, facing_left;
static u8 macro, macro_t, pad_was;
static int macro_input(int in)
{
    static const u8 fire[] = { 0, IN_DOWN, IN_DOWN | IN_RIGHT, IN_RIGHT, IN_RIGHT | IN_ATTACK, 255 };
    static const u8 dodge[] = { IN_RIGHT, IN_RIGHT | IN_DOWN, IN_RIGHT, 255 };
    const u8 *m = macro == MAC_FIRE ? fire : dodge;
    int k = m[macro_t++];
    if (k == 255) { macro = MAC_NONE; return in; }
    if ((k & IN_RIGHT) && facing_left) k ^= IN_RIGHT | IN_LEFT;
    return k;
}

void cart_vblank(void)
{
    if (ready) {
        int i;
        VRAMMOD = 1;
        VRAMADDR = SCB3; vram_words(sp_y, 384);
        VRAMADDR = SCB4; vram_words(sp_x, 384);
        for (i = 0; i < fixq_n; i++) { VRAMADDR = fixq_at[i]; VRAMRW = fixq_v[i]; }
        fixq_n = 0;
        if (want_flash) PALBANK1 = 0; else PALBANK0 = 0;
        if (want_dark) SHADOW = 0; else NOSHADOW = 0;
        ready = 0;
    }
    blanks++;
    send_sound();
}

#define TICK_STEP 55365                     /* 50 / 59.1856 of 65536 */
void cart_vblank_end(void)                  /* (the system has read the controls by now) */
{
    u8 p = BIOS_P1CURRENT, fresh = p & ~pad_was;
    u16 was = clock_;
    int in = p & 15 ? ((p & 1) ? IN_UP | IN_JUMP : 0) | ((p & 2) ? IN_DOWN : 0) | ((p & 4) ? IN_LEFT : 0) | ((p & 8) ? IN_RIGHT : 0) : 0;
    if (p & 0x10) in |= IN_ATTACK;
    if (p & 0x20) in |= IN_JUMP;
    pad = p; pad_was = p;
    if (!macro && (fresh & 0xc0)) { macro = (fresh & 0x40) ? MAC_FIRE : MAC_DODGE; macro_t = 0; }
    clock_ = was + TICK_STEP;
    if (clock_ < was) {
        in |= held_in;
        held_in = 0;
        if (macro) in = macro_input(in);
        tick_in[tick_head & 15] = in;
        tick_head++;
    } else held_in = in;
    send_sound();
}

/* ---- coins and players ---- */
static volatile u8 may_start, started, coin_in;
void player_start(void)                     /* START, with a credit there: take it, or not */
{
    if (may_start) { started = 1; may_start = 0; BIOS_USER_MODE = 2; }
    else BIOS_START_FLAG = 0;
}
void coin_sound(void) { coin_in = 1; sound(SND_COIN); }
#define FREE_PLAY 99
static int credits_now(void)
{
    u8 c = CREDITS_P1;
    int (*check)(void) = (int (*)(void))0xC00450;
    if (check() >= FREE_PLAY && c != 0x99) return FREE_PLAY;
    return (c >> 4) * 10 + (c & 15);
}

/* the frame that's been put together goes on show at the next blank */
static void fix_now(void);
static void show(void)
{
    if (fix_all) fix_now();
    ready = 1;
    while (ready) {}
}
static void wait(int n) { while (n--) { u16 b = blanks; while (blanks == b) {} } }
