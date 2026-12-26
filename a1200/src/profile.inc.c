/* Test builds: how long each part of a frame took, shown in the HUD and sent out of the serial port. Nothing in the game
 * itself. */

#ifdef FIREBLADE_TEST
static u32 free_at_start, free_after;    /* largest Chip RAM block before and after our allocations */
static u32 tod_start, dropped, frame_tod;
static int prof_max[9], prof_t0;
static int unpack_max[2];                     /* longest unpacking of one of Kaela's frames: facing right, left */
static u32 prof_sum[9], prof_n[9];            /* worst lines per part of the frame (test builds) */
/* per tick, sent out of the serial port at the freeze (tools/testing/emulator/frames.py reads it): raster lines of the frame's
 * parts, each up to the end of: 0 restore, 1 scroll and sprites, 2 bobs, 3 effects/HUD/music, 5 the game's tick, 4 what
 * is made for the next frame (an arena's picture, sprites), 8 scroll and sprites alone; 7 bob words x lines; 9 vertical blanks the tick took (1: on time); 10 bobs; 11 shots */
#define NREC 1024
static u16 rec[NREC][12];
#define PROF(k) do { int d_ = beam_line() - prof_t0; if (d_ < 0) d_ += 313; \
    if (game.tick > 2 && !redrawn) { if (d_ > prof_max[k]) prof_max[k] = d_; prof_sum[k] += d_; prof_n[k]++; } \
    rec[game.tick & (NREC - 1)][k] = d_; \
    prof_t0 = beam_line(); } while (0)              /* vblanks (CIA-A TOD) from tick 3 to the freeze, less the ticks */

static u32 cia_tod(void)
{
    volatile u8 *c = (volatile u8 *)0xbfe001;
    u32 hi = c[0xa00], mid = c[0x900], lo = c[0x800];     /* reading hi latches; lo unlatches */
    return (hi << 16) | (mid << 8) | lo;
}
#include "serial.inc.c"          /* amiga/ */
/* "tick" and rec's 12 columns, a line per tick still recorded, then "E" */
static void ser_dump(void)
{
    int t, k;
    ser_open();
    for (t = game.tick - NREC + 1; t < game.tick; t++) {
        if (t < 3) continue;
        ser_num(t);
        for (k = 0; k < 12; k++) ser_num(rec[t & (NREC - 1)][k]);
        ser_putc('\n');
    }
    ser_putc('E'); ser_putc('\n');
}
#else
#define PROF(k) do {} while (0)
#endif
