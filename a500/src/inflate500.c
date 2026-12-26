/* Raw DEFLATE for a 7 MHz 68000: the same job as a1200/src/inflate.c, with the loop that decodes a block's codes in
 * assembly (inflate_run.S). The data is the game's own disk's, checked by its sectors, so the loop trusts it. */
#include "amiga.h"

typedef struct {
    u16 fast[512];          /* by the next 9 bits: symbol << 8 | length of its code; 0: a longer one. In the literals'
                             * table, symbols from 256 on are less 256 and have the length's bit 7 set. */
    u16 count[16];          /* codes of each length */
    u16 sym[320];           /* symbols sorted by code */
} Huff;

struct { const u8 *ip; u8 *out; u32 buf; int cnt; Huff lit, dist; } inf;      /* inflate_run.S knows this layout */
void inflate_run(void);

static u32 bits(int n)
{
    u32 v;
    while (inf.cnt < n) { inf.buf |= (u32)*inf.ip++ << inf.cnt; inf.cnt += 8; }
    v = inf.buf & ((1UL << n) - 1);
    inf.buf >>= n; inf.cnt -= n;
    return v;
}

static void build(Huff *h, const u8 *len, int n, int literals)
{
    u16 offs[17];
    int i, r = 0, l;
    const u16 *s = h->sym;
    u32 *z = (u32 *)h->fast;
    for (i = 0; i < 16; i++) h->count[i] = 0;
    for (i = 0; i < n; i++) h->count[len[i]]++;
    h->count[0] = 0;
    offs[1] = 0;
    for (i = 1; i < 16; i++) offs[i + 1] = offs[i] + h->count[i];
    for (i = 0; i < n; i++) if (len[i]) h->sym[offs[len[i]]++] = i;
    for (i = 256; i; i--) *z++ = 0;
    /* walk the codes in order: r is the code as the stream has it, its first bit lowest */
    for (l = 1; l <= 9; l++)
        for (i = h->count[l]; i; i--) {
            u16 v = *s++, *f = h->fast + r;
            int step = 1 << l, k = 512 >> l, b = 1 << (l - 1);
            v = literals && v > 255 ? (u16)(v - 256) << 8 | 0x80 | l : (u16)(v << 8) | l;
            for (; k; k--, f += step) *f = v;
            while (r & b) b >>= 1;
            r = b ? (r & (b - 1)) + b : 0;
        }
}

static int code_length(void)                /* one symbol of the table that codes the tables (its codes: 7 bits at most) */
{
    u16 f;
    while (inf.cnt < 9) { inf.buf |= (u32)*inf.ip++ << inf.cnt; inf.cnt += 8; }
    f = inf.lit.fast[inf.buf & 511];
    inf.buf >>= f & 15; inf.cnt -= f & 15;
    return f >> 8;
}

int inflate(const u8 *in, u8 *out, u32 max)
{
    static const u8 order[19] = { 16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15 };
    static u8 l[320];
    int last, i, n;
    inf.ip = in; inf.out = out; inf.buf = 0; inf.cnt = 0;
    do {
        int type;
        last = bits(1);
        type = bits(2);
        if (type == 0) {
            inf.ip -= inf.cnt >> 3;
            inf.buf = 0; inf.cnt = 0;
            n = inf.ip[0]; n |= (int)inf.ip[1] << 8;
            inf.ip += 4;
            while (n--) *inf.out++ = *inf.ip++;
            continue;
        }
        if (type == 1) {
            for (i = 0; i < 144; i++) l[i] = 8;
            for (; i < 256; i++) l[i] = 9;
            for (; i < 280; i++) l[i] = 7;
            for (; i < 288; i++) l[i] = 8;
            build(&inf.lit, l, 288, 1);
            for (i = 0; i < 30; i++) l[i] = 5;
            build(&inf.dist, l, 30, 0);
        } else {
            u8 cl[19];
            int hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
            for (i = 0; i < 19; i++) cl[i] = 0;
            for (i = 0; i < hclen; i++) cl[order[i]] = bits(3);
            build(&inf.lit, cl, 19, 0);
            for (n = 0; n < hlit + hdist;) {
                int s = code_length(), rep, v = 0;
                if (s < 16) { l[n++] = s; continue; }
                if (s == 16) { v = l[n - 1]; rep = 3 + bits(2); }
                else if (s == 17) rep = 3 + bits(3);
                else rep = 11 + bits(7);
                while (rep--) l[n++] = v;
            }
            build(&inf.dist, l + hlit, hdist, 0);
            build(&inf.lit, l, hlit, 1);
        }
        inflate_run();
        if (inf.out > out + max) return -1;
    } while (!last);
    return inf.out - out;
}
