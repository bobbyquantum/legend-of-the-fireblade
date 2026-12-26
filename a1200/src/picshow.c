/* A picture's strips (pic.c) -> the 256-colour screen: an ordered dither of an eighth of a level each way, so that a
 * table of 32 x 32 x 32 cells gives the nearest colour of the picture's palette, then planes. The build tools run this too
 * (Godot draws the very same pixels); on the Amiga the lines are done in picline.S. */
#include "pic.h"

/* 0-7, spread evenly over 8x8; Cb's is Y's from the other side and Cr's turned, or the three would add up to dots */
static const u8 dither[8][3][8] = {
    { { 0, 4, 1, 5, 0, 4, 1, 5 }, { 5, 1, 4, 0, 5, 1, 4, 0 }, { 5, 3, 4, 2, 5, 3, 4, 2 } },
    { { 6, 2, 7, 3, 6, 2, 7, 3 }, { 3, 7, 2, 6, 3, 7, 2, 6 }, { 0, 6, 1, 7, 0, 6, 1, 7 } },
    { { 1, 5, 0, 4, 1, 5, 0, 4 }, { 4, 0, 5, 1, 4, 0, 5, 1 }, { 4, 2, 5, 3, 4, 2, 5, 3 } },
    { { 7, 3, 6, 2, 7, 3, 6, 2 }, { 2, 6, 3, 7, 2, 6, 3, 7 }, { 1, 7, 0, 6, 1, 7, 0, 6 } },
    { { 0, 4, 1, 5, 0, 4, 1, 5 }, { 5, 1, 4, 0, 5, 1, 4, 0 }, { 5, 3, 4, 2, 5, 3, 4, 2 } },
    { { 6, 2, 7, 3, 6, 2, 7, 3 }, { 3, 7, 2, 6, 3, 7, 2, 6 }, { 0, 6, 1, 7, 0, 6, 1, 7 } },
    { { 1, 5, 0, 4, 1, 5, 0, 4 }, { 4, 0, 5, 1, 4, 0, 5, 1 }, { 4, 2, 5, 3, 4, 2, 5, 3 } },
    { { 7, 3, 6, 2, 7, 3, 6, 2 }, { 2, 6, 3, 7, 2, 6, 3, 7 }, { 1, 7, 0, 6, 1, 7, 0, 6 } }
};

#ifdef __mc68000__
void pic_line(const u8 *in, u8 *out, int w, PicShow *s, const u8 *dither);
#else
/* the colour nearest a cell: from those of its own Y outwards, until Y alone is too far */
static int square(int d) { d *= d; return d > 16000 ? 16000 : d; }
static int pic_nearest(const PicShow *s, int cell)
{
    int y = cell >> 10 << 3, cb = (cell >> 5 & 31) << 3, cr = (cell & 31) << 3, best = 65535, k = 0, way, i, d;
    for (way = 1; way >= -1; way -= 2)
        for (i = s->from[y >> 3] - (way < 0); i >= 0 && i < s->colours; i += way) {
            const u8 *p = s->pal + i * 3;
            d = 2 * square(p[0] - y);
            if (d >= best) break;
            d += square(p[1] - cb) + square(p[2] - cr);
            if (d < best) { best = d; k = i; }
        }
    return k + 1;
}

static void pic_line(const u8 *in, u8 *out, int w, PicShow *s, const u8 *dith)
{
    int x, i, p;
    for (x = 0; x < w; x += 8, out++)
        for (i = 0; i < 8; i++, in++) {
            int cell = (in[0] + dith[i]) >> 3 << 10 | (in[PIC_PLANE] + dith[8 + i]) >> 3 << 5 | (in[PIC_PLANE * 2] + dith[16 + i]) >> 3;
            if (!s->near[cell]) s->near[cell] = pic_nearest(s, cell);
            for (p = 0; p < 8; p++)
                out[p * PICSHOW_ROW] = (out[p * PICSHOW_ROW] & ~(128 >> i)) | (s->near[cell] >> p & 1) << (7 - i);
        }
}
#endif

static int clip(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }

static void set_palette(PicShow *s, const u8 *pal, int n)
{
    int i, k = 0;
    s->colours = n;
    for (i = 0; i < PICSHOW_NEAR / 4; i++) ((u32 *)s->near)[i] = 0;
    for (i = 0; i < n * 3; i++) s->pal[i] = pal[i];
    for (i = 0; i < n; i++, pal += 3) {
        int y = (pal[0] - PIC_LOW) * 279 >> 8, cb = pal[1] - 128, cr = pal[2] - 128;    /* (255 / (PIC_HIGH - PIC_LOW)) */
        s->rgb[i] = clip(y + (359 * cr >> 8)) << 16 | clip(y - ((88 * cb + 183 * cr) >> 8)) << 8 | clip(y + (454 * cb >> 8));
    }
    for (i = 0; i < 32; i++) {
        while (k < n && s->pal[k * 3] < i * 8) k++;
        s->from[i] = k;
    }
}

int pic_show(void *show, const u8 *rows, int w, int lines)
{
    PicShow *s = show;
    if (!lines) { set_palette(s, rows, w); s->y = 0; return 1; }
    for (; lines--; s->y++, rows += PIC_ROW, s->screen += PICSHOW_ROW * 8) pic_line(rows, s->screen, w, s, dither[s->y & 7][0]);
    return 1;
}
