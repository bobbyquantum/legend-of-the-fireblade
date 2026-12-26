/* The A500 boot loader: read by the boot block, runs wherever it landed (built -mpcrel). It finds the machine's
 * second half megabyte, shuts Kickstart out for good, reads the game's packed image from disk with disk.c, unpacks
 * and relocates it there, and starts it. */
#include "disk.h"
#include "boot.h"

static void __attribute__((noreturn)) fail(u16 c)
{
    for (;;) CUSTOM_W(COLOR00) = c;
}

static void unpack(const u8 *in, u8 *out, u32 size)      /* tools/disk/lz.py */
{
    u8 *end = out + size;
    while (out < end) {
        u8 tok = *in++;
        u32 lit = tok >> 4, len;
        const u8 *m;
        if (lit == 15) { u8 b; do { b = *in++; lit += b; } while (b == 255); }
        while (lit--) *out++ = *in++;
        if (out >= end) break;
        m = out - (in[0] << 8 | in[1]);
        in += 2;
        len = tok & 15;
        if (len == 15) { u8 b; do { b = *in++; len += b; } while (b == 255); }
        len += 4;
        while (len--) *out++ = *m++;
    }
}

/* reads the game into lo..hi and starts it; self..self_end is this loader, wherever it is now */
static void __attribute__((noreturn, noinline)) load(u32 lo, u32 hi, u32 chip, u32 self, u32 self_end)
{
    u32 at, i;
    DiskDir *dir;
    Disk disk;
    ImageHead *h;
    u8 *image, *packed;
    BootInfo *bi;
    u32 *rel;

    CUSTOM_W(INTENA) = 0x7fff; CUSTOM_W(INTREQ) = 0x7fff;
    CUSTOM_W(DMACON) = 0x7fff;
    CUSTOM_W(COLOR00) = 0;
    CUSTOM_W(DMACON) = 0x8200;
    /* 16 KB of Chip RAM away from this loader for the directory and the raw track */
    at = self_end <= 0x40000 || self >= 0x44000 ? 0x40000 : 0x50000;
    dir = (DiskDir *)at;
    disk_init(&disk, (u16 *)(at + 1024), 0);
    if (!disk_read(&disk, DISK_DIR, 1, (u8 *)dir) || dir->magic != DISK_MAGIC) fail(0xf00);
    /* the packed image goes at the end of the memory it's unpacked to */
    packed = (u8 *)(hi - (u32)dir->f[0].count * 512);
    if (!disk_read(&disk, dir->f[0].sector, dir->f[0].count, packed)) fail(0xf80);
    h = (ImageHead *)packed;
    if (h->magic != IMAGE_MAGIC || lo + h->size + h->relocs * 4 > (u32)packed - 64) fail(0xff0);
    image = (u8 *)lo;
    {
        ImageHead hd = *h;
        unpack(packed + sizeof(hd), image, hd.size + hd.relocs * 4);
        rel = (u32 *)(image + hd.size);
        for (i = 0; i < hd.relocs; i++) *(u32 *)(image + rel[i]) += lo;
        for (i = hd.size; i < hd.total; i += 4) *(u32 *)(image + i) = 0;
        bi = (BootInfo *)0x100;
        bi->chip_top = chip == 0x80000 || lo == 0x80000 ? 0x80000 : chip;
        bi->mem_lo = lo + hd.total; bi->mem_hi = hi;
        bi->cyl = disk.cyl;
        ((void (*)(void))image)();
    }
    for (;;) {}
}

/* in supervisor mode, all interrupts off, on a stack of our own; self..self_end is this loader */
void __attribute__((noreturn)) loader_main(const u8 *exec, u32 self, u32 self_end)
{
    const u8 *mh;
    u32 lo = 0, hi = 0, chip = *(const u32 *)(exec + 62), i;         /* exec MaxLocMem */

    /* the biggest piece of memory that isn't Chip RAM (the "slow" expansion, or real Fast RAM), else the second half of
     * a megabyte of Chip RAM */
    for (mh = *(const u8 *const *)(exec + 322); *(const u32 *)mh; mh = *(const u8 *const *)mh) {
        u32 a = *(const u32 *)(mh + 20) & ~0xffffUL, b = (*(const u32 *)(mh + 24) + 0xffff) & ~0xffffUL;
        if (*(const u16 *)(mh + 14) & 2) {               /* MEMF_CHIP */
            if (b > chip && b <= 0x200000) chip = b;
            continue;
        }
        if ((a >= 0xa00000 && a < 0xc00000) || (a >= 0xd80000 && a < 0x1000000)) continue;   /* no RAM: AROS lists its ROMs */
        if (b - a > hi - lo) { lo = a; hi = b; }
    }
    if (chip < 0x80000 || chip > 0x200000) chip = 0x80000;
    if (hi - lo < 0x80000) {
        if (chip < 0x100000) fail(0xf0f);                 /* 512 KB only: pink */
        lo = 0x80000; hi = 0x100000;
    }
    if (self < hi && self_end > lo) {       /* it's where the game is to go: down out of the way */
        u32 to = 0x60000, n = self_end - self, there = (u32)load;
        for (i = 0; i < n; i += 2) *(u16 *)(to + i) = *(const u16 *)(self + i);
        __asm volatile ("" : "+a" (there));                   /* (where it is now, which the compiler can't fold) */
        ((void (*)(u32, u32, u32, u32, u32))(there + (to - self)))(lo, hi, chip, to, to + n);
    }
    load(lo, hi, chip, self, self_end);
}
