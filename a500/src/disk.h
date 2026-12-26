/* The A500's own floppy loader: whole tracks by disk DMA, decoded by the CPU, no operating system. */
#ifndef DISK_H
#define DISK_H
#include "amiga.h"

#define DISK_MFM_WORDS 6600                 /* a turn of the disk and a little more */
/* where the files are on a disk: sector 2 + LOADER_SECTORS holds the directory (tools/mkdisk.py) */
#define DISK_DIR       (2 + LOADER_SECTORS)
#define DISK_MAGIC     0x46423541UL         /* "FB5A" */
typedef struct { u16 sector, count; u32 size; } DiskFile;                 /* size in bytes as stored */
typedef struct { u32 magic; u16 disk, files; DiskFile f[62]; } DiskDir;  /* one sector */

typedef struct {
    u16 *mfm;                               /* DISK_MFM_WORDS words of Chip RAM */
    int drive, cyl, motor;                  /* cyl -1: not known */
} Disk;

void disk_init(Disk *d, u16 *mfm, int drive);
void disk_motor(Disk *d, int on);
int disk_exists(Disk *d);                   /* 1 if there's such a drive */
int disk_present(Disk *d);                  /* 0: no disk in the drive; 2: one was put in since the last look; 1: the same as then */
int disk_read(Disk *d, int sector, int count, u8 *to);   /* 1 if all of it was read */
#endif
