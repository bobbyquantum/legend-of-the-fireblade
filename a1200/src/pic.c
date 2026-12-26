/* Picture decoder (see tools/assets/pic.py). A picture is kept as a true-colour one, not as the dithered pixels the
 * screen shows: dither is noise and hardly packs, the picture under it packs to a third. The Amiga unpacks it and dithers
 * it itself (picshow.c).
 *
 * Y, Cb and Cr, all at full size, in blocks of 8x8: H.264's 8x8 transform (adds and shifts only), the coefficients coded
 * with adaptive binary probabilities. Everything is in whole numbers, so the build tools, which run this same file, get
 * the very same pixels. On the Amiga the rows of blocks, where the time goes, are done by hand in picrow.S: what
 * pic_row does here says what it does. */
#include "pic.h"
#include "picmodel.h"

typedef struct { u16 cls; u8 z, band; u16 step, z4; } PicScan;

/* what the plane at hand has of its own (picrow.S has the offsets) */
typedef struct {
    u16 *nz, *one, *more, *dc, *count;      /* 0, 4, 8, 12, 16: its models */
    s32 left_dc, corner_dc;                 /* 20, 24: of the block to the left, and of the one above that */
    s32 left_many;                          /* 28 */
    PicScan *scan;                          /* 32: per place in the zigzag (and PIC_FINE further on the same for fine blocks) */
    s32 unused[7];
} PicPlane;                                 /* 64 bytes */

typedef struct {
    const u8 *ip;                           /* 0: the range coder */
    u32 range, code;                        /* 4, 8 */
    u8 *sizes;                              /* 12: 64 a block and plane: what the row above left, then this one's own */
    u8 *many;                               /* 16: how many coefficients each had */
    s16 *dcs;                               /* 20: and its mean */
    u8 *out;                                /* 24: the pixels */
    s32 blocks;                             /* 28: how many across */
    s32 y;                                  /* 32: 0 in the first row */
    u32 before;                             /* 36: picrow.S's own */
    u8 *next_out;                           /* 40 */
    u32 spare[5];
    PicPlane plane[3];                      /* 64, 128, 192 */
    u32 busy[20];                           /* 256: how busy it is round each coefficient (bytes) */
    s32 coef[64];                           /* 336: all 0 between blocks */
    u16 *fine;                              /* 592: its model */
    u8 *fines;                              /* 596: which blocks of the row above were fine, then which of this one */
    s32 is_fine;                            /* 600: what to add to a plane's scan for this one: 0, or PIC_FINE */
    s32 spare2;
} PicState;
#define PIC_FINE 512                        /* bytes of a scan table: a plane's coarse one, then its fine one */

/* one binary decision. Probabilities are of a 1, in 16 bits; range stays above 2^24, so its top word times a probability is
 * all the multiplying there is (one mulu.w) */
static int bit(PicState *k, u16 *s)
{
    u32 p = *s, bound = (k->range >> 16) * p;
    int b = k->code < bound;
    if (b) { k->range = bound; p += (65535 - p) >> 5; }
    else { k->code -= bound; k->range -= bound; p -= p >> 5; }
    *s = p;
    while (k->range < 1u << 24) { k->range <<= 8; k->code = k->code << 8 | *k->ip++; }
    return b;
}

static int raw(PicState *k)                 /* an even chance */
{
    int b = 0;
    k->range >>= 1;
    if (k->code < k->range) b = 1; else k->code -= k->range;
    while (k->range < 1u << 24) { k->range <<= 8; k->code = k->code << 8 | *k->ip++; }
    return b;
}

static int size_of(PicState *b, u16 *one, u16 *more)
{
    int k, x = 1, e = 0;
    if (!bit(b, one)) return 1;
    for (k = 2; k < 14; k++) if (!bit(b, more + k - 2)) return k;
    while (raw(b)) e++;
    while (e--) x = x << 1 | raw(b);
    return x + 13;
}

/* Where two quiet blocks meet (few coefficients both), the step between them is an error of the mean's rounding, and shows in
 * a plain sky: it is spread over the 4 pixels on either side. pic_smooth_across does it from block to block of a row (at:
 * the second block's pixels), pic_smooth_down from the row above. many: how many coefficients, a plane's every 3 bytes. */
#define PIC_QUIET  1
#define PIC_SMOOTH 12                       /* a bigger step than this is meant */
#ifdef __mc68000__
void pic_row(PicState *k);
void pic_smooth_across(u8 *at, const u8 *many, int edges);                              /* picsmooth.S */
void pic_smooth_down(u8 *at, const u8 *many, const u8 *above, int blocks);
#else
static void inverse1(s32 *a, int s)
{
    int e0 = a[0] + a[4 * s], e2 = a[0] - a[4 * s];
    int e4 = (a[2 * s] >> 1) - a[6 * s], e6 = a[2 * s] + (a[6 * s] >> 1);
    int f0 = e0 + e6, f6 = e0 - e6, f2 = e2 + e4, f4 = e2 - e4;
    int o1 = a[s], o3 = a[3 * s], o5 = a[5 * s], o7 = a[7 * s];
    int e1 = o5 - o3 - o7 - (o7 >> 1), e3 = o1 + o7 - o3 - (o3 >> 1);
    int e5 = o7 - o1 + o5 + (o5 >> 1), e7 = o3 + o5 + o1 + (o1 >> 1);
    int f1 = e1 + (e7 >> 2), f7 = e7 - (e1 >> 2), f3 = e3 + (e5 >> 2), f5 = (e3 >> 2) - e5;
    a[0] = f0 + f7; a[7 * s] = f0 - f7;
    a[s] = f2 + f5; a[6 * s] = f2 - f5;
    a[2 * s] = f4 + f3; a[5 * s] = f4 - f3;
    a[3 * s] = f6 + f1; a[4 * s] = f6 - f1;
}

static void pic_row(PicState *k)
{
    int x, p, i, j;
    for (x = 0; x < k->blocks; x++) {
        i = *k->fines + (k->is_fine != 0);
        *k->fines = bit(k, k->fine + i);
        k->is_fine = *k->fines++ ? PIC_FINE : 0;
        for (p = 0; p < 3; p++, k->sizes += 64, k->many++, k->dcs++) {
            PicPlane *t = &k->plane[p];
            u8 *own = k->sizes, *left = own - 3 * 64, *luma = p ? own - 64 : 0, *busy = (u8 *)k->busy;
            u8 *o = k->out + p * PIC_PLANE + x * 8;
            int act, dc, n, before = 0;
            PicScan *scan = (PicScan *)((u8 *)t->scan + k->is_fine);
            /* the mean: changed from what the blocks above and left make likely? */
            if (k->y && x) {
                int u = *k->dcs, v = t->left_dc, g = u + v - t->corner_dc, mx = u > v ? u : v, mn = u < v ? u : v;
                act = (*k->many + t->left_many) >> 1;
                dc = g > mx ? mx : g < mn ? mn : g;
            } else if (k->y) { act = *k->many; dc = *k->dcs; }
            else if (x) { act = t->left_many; dc = t->left_dc; }
            else act = dc = 0;
            act = pic_act_of[act];
            t->corner_dc = *k->dcs;
            if (bit(k, t->dc + act * 16)) {
                int v = size_of(k, t->dc + act * 16 + 1, t->dc + act * 16 + 2);
                dc += raw(k) ? -v : v;
            }
            *k->dcs = t->left_dc = dc;
            /* how many coefficients: a binary tree */
            for (n = 1; n < 64;) n += n + bit(k, t->count + act * 64 + n);
            *k->many = t->left_many = n -= 64;
            for (i = 0; i < 64; i++) {
                busy[i] = (k->y && x ? own[i] + left[i] : k->y ? own[i] * 2 : x ? left[i] * 2 : 0) + (p ? luma[i] >> 1 : 0);
                own[i] = 0;
                k->coef[i] = 0;
            }
            k->coef[0] = dc * scan[0].step + (128 << 6) + 32;
            for (i = 1; n; i++) {
                int z = scan[i].z, c = pic_ctx_of[busy[z]], v, rest = 64 - i;
                if (n < rest) {
                    int r = 2 * n > rest ? 2 : 4 * n > rest ? 1 : 0;
                    if (!bit(k, t->nz + scan[i].cls / 2 + c * PM_LEFT + r)) continue;
                }
                v = size_of(k, t->one + scan[i].band / 2 + before + c, t->more + c * 16);
                before = v > 1 ? 64 : 0;
                k->coef[z] = raw(k) ? -v * scan[i].step : v * scan[i].step;
                if (v > 7) v = 7;
                own[z] = v * 4;             /* (x 4, as the sums of them count) */
                busy[z + 1] += v * 2; busy[z + 8] += v * 2;
                busy[z + 9] += v; busy[z + 2] += v; busy[z + 16] += v;
                n--;
            }
            for (i = 0; i < 64; i += 8) inverse1(k->coef + i, 1);
            for (i = 0; i < 8; i++) inverse1(k->coef + i, 8);
            for (i = 0; i < 64; i += 8, o += PIC_ROW)
                for (j = 0; j < 8; j++) {
                    int v = k->coef[i + j] >> 6;
                    o[j] = v < PIC_LOW ? PIC_LOW : v > PIC_HIGH ? PIC_HIGH : v;
                }
        }
    }
}

static int push(int d, int k) { return (d * k + 8) >> 4; }

static void smooth(u8 *at, int step)        /* across an edge: at is just past it, step from a pixel to the next */
{
    int d = at[0] - at[-step], i;
    if (d < -PIC_SMOOTH || d > PIC_SMOOTH) return;
    for (i = 0; i < 4; i++) {
        at[-(i + 1) * step] += push(d, 7 - 2 * i);
        at[i * step] -= push(d, 7 - 2 * i);
    }
}

static void pic_smooth_across(u8 *at, const u8 *many, int edges)
{
    int y;
    for (; edges--; at += 8, many += 3)
        if (many[0] <= PIC_QUIET && many[3] <= PIC_QUIET)
            for (y = 0; y < 8; y++) smooth(at + y * PIC_ROW, 1);
}

static void pic_smooth_down(u8 *at, const u8 *many, const u8 *above, int blocks)
{
    int x;
    for (; blocks--; at += 8, many += 3, above += 3)
        if (many[0] <= PIC_QUIET && above[0] <= PIC_QUIET)
            for (x = 0; x < 8; x++) smooth(at + x, PIC_ROW);
}
#endif

/* its colours, by rising Y: how much more Y than the last, in 2s, then Cb and Cr in 4s, 6 bits each */
static void palette(PicState *k, PicModel *m, u8 *pal, int n)
{
    int y = 0, cb, cr;
    while (n--) {
        y += (size_of(k, m->pal_y, m->pal_y + 1) - 1) * 2;
        for (cb = 1; cb < 64;) cb += cb + bit(k, m->pal_cb + cb);
        for (cr = 1; cr < 64;) cr += cr + bit(k, m->pal_cr[cb >> 3 & 7] + cr);
        *pal++ = y; *pal++ = (cb - 64) * 4; *pal++ = (cr - 64) * 4;
    }
}

int pic_decode(const u8 *in, u8 *work, PicStrip *strip, void *arg)
{
    int w = in[2] * 8, h = in[3] * 8, q = in[4] << 8 | in[5], bw = in[2], y, p, i;
    PicState *k = (PicState *)work;
    PicModel *m = (PicModel *)(k + 1);
    u8 *scan = (u8 *)(m + 1);                       /* two PicPlane.scan, each coarse and fine */
    u8 *rows = scan + 4 * PIC_FINE;                 /* the strip of each plane: the last 4 lines of the one before, and 8 new ones */
    u8 *sizes = rows + PIC_PLANE * 3;
    u8 *many = sizes + bw * 3 * 64;
    s16 *dcs = (s16 *)(many + bw * 4);
    u8 *fines = (u8 *)(dcs + bw * 3), *above = fines + bw;
    if (in[0] != 'F' || in[1] != 'P' || w > PIC_ROW) return 0;
    for (i = 0; i < (int)(sizeof *m / 2); i++) ((u16 *)m)[i] = pic_prior[i] << 8;
    k->ip = in + 7;
    k->range = ~0u;
    for (i = 0; i < 4; i++) k->code = k->code << 8 | *k->ip++;
    palette(k, m, rows, in[6]);
    strip(arg, rows, in[6], 0);
    for (p = 0; p < 3; p++) {
        PicPlane *t = &k->plane[p];
        int c = p ? 1 : 0;
        t->nz = m->nz[p][0][0]; t->one = m->one[p][0]; t->more = m->more[p][0]; t->dc = m->dc[c][0]; t->count = m->count[c][0];
        t->scan = (void *)(scan + c * 2 * PIC_FINE);
        for (i = 0; i < 128; i++) {
            int j = i & 63, z = pic_zigzag[j], step = pic_step[c][z] * q >> 6;
            t->scan[i].cls = pic_pos_class[j] * PM_CTX * PM_LEFT * 2;
            t->scan[i].z = z; t->scan[i].z4 = z * 4;
            t->scan[i].band = pic_band[j] * PM_CTX * 2;
            t->scan[i].step = i > 64 ? PM_FINE(step) : step;
        }
    }
    for (i = 0; i < 64; i++) k->coef[i] = 0;
    for (i = 0; i < bw; i++) fines[i] = 0;
    k->fine = m->fine;
    k->blocks = bw;
    k->out = rows + 4 * PIC_ROW;
    for (y = 0; y < h; y += 8) {
        k->sizes = sizes; k->many = many; k->dcs = dcs; k->fines = fines; k->is_fine = 0;
        k->y = y;
        for (i = 0; i < bw * 3; i++) above[i] = many[i];
        pic_row(k);
        for (p = 0; p < 3; p++) {
            u8 *r = k->out + p * PIC_PLANE;
            pic_smooth_across(r + 8, many + p, bw - 1);
            if (y) pic_smooth_down(r, many + p, above + p, bw);
        }
        /* (its last 4 lines may still change) */
        if (!(y ? strip(arg, rows, w, 8) : strip(arg, rows + 4 * PIC_ROW, w, 4))) return 0;
        for (p = 0; p < 3; p++) {
            u32 *a = (u32 *)(rows + p * PIC_PLANE), *b = a + 8 * PIC_ROW / 4;
            for (i = 0; i < 4 * PIC_ROW / 4; i++) *a++ = *b++;
        }
    }
    return strip(arg, rows, w, 4);
}
