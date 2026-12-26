#ifndef PIC_H
#define PIC_H
/* Pictures packed as true-colour ones (tools/assets/pic.py): pic_decode unpacks, pic_show turns the pixels into a palette's
 * colours and planes. The build tools compile these same files for the PC. */
#ifdef __mc68000__
#include "amiga.h"
#else
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#endif
typedef signed short s16; typedef signed int s32;

#define PIC_ROW     384                     /* bytes from a line of the strip to the next, and the widest picture */
#define PIC_PLANE   (12 * PIC_ROW)          /* and from Y to Cb, and to Cr */
#define PIC_LOW     7                       /* the pixels go from here .. */
#define PIC_HIGH    241                     /* .. to here: room to smooth them (pic.c) and to add a dither of 0-7 */
#define PIC_COLOURS 239                     /* at most: 1 up to this (0 is black, the rest are for what's drawn on it) */
#define PIC_WORK    (38 * 1024)             /* bytes of scratch memory pic_decode needs, 4-byte aligned */

/* First called with lines = 0: the palette, rows[w] of Y, Cb, Cr by rising Y. Then for each few lines as they're done: rows
 * of Y, Cb and Cr, PIC_PLANE and PIC_ROW apart, w pixels wide. Y is PIC_LOW for black to PIC_HIGH, Cb and Cr are + 128.
 * It returns 0 to stop there */
typedef int PicStrip(void *arg, const u8 *rows, int w, int lines);
int pic_decode(const u8 *in, u8 *work, PicStrip *strip, void *arg);    /* 0: that's no picture */

/* a PicStrip (arg: a PicShow) that puts the picture on a 256-colour screen */
#define PICSHOW_ROW  44                     /* the screen's: bytes from a plane's line to the next plane's (main.c MAP_ROW) */
#define PICSHOW_NEAR 32768                  /* bytes of the table (it is cleared at the palette) */
typedef struct {
    u8 *near;                               /* for each cell of the colour cube the nearest colour, once looked for */
    u8 *screen;                             /* 8 planes, a line of each in turn */
    u32 *rgb;                               /* where the palette's colours go, 0xRRGGBB, from colour 1 on */
    s32 colours;                            /* how many. The offsets up to here and of pal and from: picline.S */
    u8 from[32];                            /* the first colour of at least each 8 of Y */
    u8 pal[PIC_COLOURS * 3 + 3];
    s32 y;                                  /* the next line */
} PicShow;
int pic_show(void *show, const u8 *rows, int w, int lines);

extern const u16 pic_step[2][64];           /* pic_tables.c: the coefficients' relative step sizes, x 64: Y, chroma */
extern const u8 pic_prior[];                /* where each probability starts (its top 8 bits): what the pictures share */
#endif
