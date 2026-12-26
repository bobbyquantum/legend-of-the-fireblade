/* The A500's own floppy loader (disk.h). Built into both the boot loader and the game, so: no global data (the boot
 * loader runs wherever it was loaded) and no calls to anything outside this file. */
#include "disk.h"

#define CIAB_PRB (*(volatile u8 *)0xbfd100)
#define PRB_STEP  0x01
#define PRB_DIR   0x02                      /* 1: towards track 0 */
#define PRB_SIDE  0x04                      /* 0: upper head */
#define PRB_MTR   0x80                      /* 0: on, taken as the drive is selected */
#define DSKPT     0x020
#define DSKLEN    0x024
#define DSKSYNC   0x07e
#define MFM_MASK  0x55555555UL

static void lines(int n)                    /* 64 us each */
{
    while (n--) {
        u8 l = CUSTOM_W(VHPOSR) >> 8;
        while ((u8)(CUSTOM_W(VHPOSR) >> 8) == l) {}
    }
}

static u8 prb(const Disk *d) { return 0x7f & ~(8 << d->drive) & ~PRB_DIR & ~PRB_SIDE; }

void disk_motor(Disk *d, int on)
{
    u8 m = on ? 0 : PRB_MTR;
    if (d->motor == on) return;
    CIAB_PRB = 0x7f | m;                    /* nothing selected, the motor line as it should be... */
    lines(1);
    CIAB_PRB = (0x7f & ~(8 << d->drive)) | m;   /* ...which the drive takes as it's selected */
    lines(1);
    d->motor = on;
    if (on) {                               /* up to speed: DSKRDY, or half a second (some drives never say) */
        int t;
        for (t = 0; t < 8000 && (CIAA_PRA & 0x20); t += 16) lines(16);
    } else CIAB_PRB = 0xff;
}

void disk_init(Disk *d, u16 *mfm, int drive)
{
    d->mfm = mfm; d->drive = drive; d->cyl = -1; d->motor = 0;
    CIAB_PRB = 0xff;
    CUSTOM_W(DSKLEN) = 0x4000;
}

static void step(const Disk *d, int out, int side)
{
    u8 b = prb(d) | (out ? PRB_DIR : 0) | (side ? 0 : PRB_SIDE);
    CIAB_PRB = b; lines(1);
    CIAB_PRB = b & ~PRB_STEP; lines(1);
    CIAB_PRB = b;
    lines(50);                              /* 3 ms between steps */
}

static void seek(Disk *d, int cyl, int side)
{
    int n, moved = d->cyl != cyl;
    if (d->cyl < 0) {                       /* find track 0 */
        CIAB_PRB = prb(d) | PRB_SIDE | PRB_DIR; lines(1);
        for (n = 0; n < 90 && (CIAA_PRA & 0x10); n++) step(d, 1, side);
        lines(300);
        d->cyl = 0;
    }
    if (d->cyl != cyl && ((cyl > d->cyl) != 0)) lines(1);
    while (d->cyl < cyl) { step(d, 0, side); d->cyl++; }
    if (d->cyl > cyl) lines(300);           /* turning round: the head needs to settle */
    while (d->cyl > cyl) { step(d, 1, side); d->cyl--; }
    CIAB_PRB = prb(d) | (side ? 0 : PRB_SIDE);
    lines(moved ? 290 : 2);                 /* settled after 18 ms; the side takes 100 us */
}

int disk_exists(Disk *d)
{
    int n;
    CIAB_PRB = prb(d) | PRB_SIDE | PRB_DIR; lines(1);
    for (n = 0; n < 90 && (CIAA_PRA & 0x10); n++) step(d, 1, 0);    /* a drive says when it's at track 0 */
    CIAB_PRB = 0xff;
    return n < 90;
}

int disk_present(Disk *d)
{
    int there, changed = 0;
    disk_motor(d, 1);
    CIAB_PRB = prb(d) | PRB_SIDE; lines(1);
    /* /CHNG stays low from the disk's removal until a step with a disk in */
    if (!(CIAA_PRA & 0x04)) {
        int c = d->cyl;
        changed = 1;
        step(d, c > 0, 0);
        if (c >= 0) d->cyl = c > 0 ? c - 1 : 1;
        lines(300);
    }
    there = (CIAA_PRA & 0x04) != 0;
    if (!there) d->cyl = -1;
    return there ? 1 + changed : 0;
}

/* read the track under the head; 1 if the DMA finished */
static int raw_track(Disk *d)
{
    int t;
    CUSTOM_W(DSKLEN) = 0x4000;
    CUSTOM_L(DSKPT) = (u32)d->mfm;
    CUSTOM_W(DSKSYNC) = 0x4489;
    CUSTOM_W(ADKCON) = 0x7f00;
    CUSTOM_W(ADKCON) = 0x9500;              /* MFM, sync on a word, 2 us cells */
    CUSTOM_W(DMACON) = 0x8210;
    CUSTOM_W(INTREQ) = 0x0002;
    CUSTOM_W(DSKLEN) = 0x8000 | DISK_MFM_WORDS;
    CUSTOM_W(DSKLEN) = 0x8000 | DISK_MFM_WORDS;
    for (t = 0; t < 8000 && !(CUSTOM_W(INTREQR) & 2); t += 4) lines(4);     /* half a second at most */
    CUSTOM_W(DSKLEN) = 0x4000;
    CUSTOM_W(DMACON) = 0x0010;
    CUSTOM_W(INTREQ) = 0x0002;
    return t < 8000;
}

/* the sectors of the raw track that are wanted (first..first + n - 1 of its 11), decoded; a bit for each got */
static int decode(const Disk *d, int track, int first, int n, u8 *to)
{
    const u16 *p = d->mfm, *end = p + DISK_MFM_WORDS - 540;
    int got = 0, all = ((1 << n) - 1);
    while (p < end && got != all) {
        u32 odd, even, info, sum, want;
        int s, i;
        const u32 *o;
        u32 *w;
        /* the DMA starts after a sync word, so the first sector's own may be missing: its header follows at once */
        if (p != d->mfm) {
            while (p < end && *p != 0x4489) p++;
            if (p >= end) break;
        }
        while (*p == 0x4489) p++;
        odd = ((const u32 *)p)[0]; even = ((const u32 *)p)[1];
        info = (odd & MFM_MASK) << 1 | (even & MFM_MASK);
        s = (int)(info >> 8 & 255) - first;
        if (info >> 24 != 0xff || (int)(info >> 16 & 255) != track || s < 0 || s >= n || (got & 1 << s)) { p += 4; continue; }
        o = (const u32 *)(p + 24);          /* info 4, label 16 words, then two checksums of 4 */
        want = (o[0] & MFM_MASK) << 1 | (o[1] & MFM_MASK);
        o += 2;
        w = (u32 *)(to + s * 512);
        for (sum = 0, i = 128; i; i--, o++) {
            u32 a = o[0] & MFM_MASK, b = o[128] & MFM_MASK;
            sum ^= a ^ b;
            *w++ = a << 1 | b;
        }
        if (sum == want) got |= 1 << s;
        p = (const u16 *)(o + 128);
    }
    return got == all;
}

int disk_read(Disk *d, int sector, int count, u8 *to)
{
    disk_motor(d, 1);
    while (count > 0) {
        int track = 0, first, n, tries;
        u16 rem = sector;
        while (rem >= 11) { rem -= 11; track++; }
        first = rem;
        n = 11 - first < count ? 11 - first : count;
        for (tries = 0; tries < 6; tries++) {
            if (tries == 3) d->cyl = -1;
            seek(d, track >> 1, track & 1);
            if (raw_track(d) && decode(d, track, first, n, to)) break;
        }
        if (tries == 6) return 0;
        sector += n; count -= n; to += n * 512;
    }
    return 1;
}
