/* What the boot loader and the game tell each other. */
#ifndef BOOT_H
#define BOOT_H
#define IMAGE_MAGIC 0x46423549UL            /* "FB5I" */
typedef struct { u32 magic, size, relocs, total; } ImageHead;   /* total: with the bss */
typedef struct {
    u32 chip_top;                           /* Chip RAM is 0..chip_top (512 KB or more) */
    u32 mem_lo, mem_hi;                     /* what's left of the other half megabyte after the game's image */
    int cyl;                                /* where the drive's head was left (motor on) */
} BootInfo;                                 /* at $100, among the vectors nobody uses */
#endif
