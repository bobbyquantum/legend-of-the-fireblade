/* Raw DEFLATE (RFC 1951) decoder: the program itself (tools/disk/crunch.py) and nearly all its data are packed with it.
 * Output goes to one flat buffer, so the history is just the bytes already written. Codes are read through a 9-bit lookup
 * table, with a canonical walk for the few longer ones; the loop over a block's codes is in inflate_codes.S. */
#include "amiga.h"

typedef struct {
    u16 fast[512];          /* by the next 9 bits: 0 a longer code, length << 8 | byte, or 0x8000 | length << 11 | symbol
                             * past the bytes (symbol - 256; for distances and lengths of codes just the symbol) */
    u16 count[16];          /* codes of each length */
    u16 sym[320];           /* symbols sorted by code */
} Huff;

static struct {             /* (inflate_codes.S has the offsets) */
    const u8 *ip;
    u32 bitbuf; int bitcnt;
    u8 *out, *end, *start;
    Huff lit, dist;
} s;
int inflate_codes(void *s);

static u32 bits(int n)
{
    u32 v;
    while (s.bitcnt < n) { s.bitbuf |= (u32)*s.ip++ << s.bitcnt; s.bitcnt += 8; }
    v = s.bitbuf & ((1u << n) - 1);
    s.bitbuf >>= n; s.bitcnt -= n;
    return v;
}

/* first: the first symbol that isn't a byte to put out */
static void build(Huff *h, const u8 *len, int n, int first)
{
    u16 offs[16];
    int i, l, code, k;
    for (i = 0; i < 16; i++) h->count[i] = 0;
    for (i = 0; i < n; i++) h->count[len[i]]++;
    h->count[0] = 0;
    offs[1] = 0;
    for (i = 1; i < 15; i++) offs[i + 1] = offs[i] + h->count[i];
    for (i = 0; i < n; i++) if (len[i]) h->sym[offs[len[i]]++] = i;
    for (i = 0; i < 256; i++) ((u32 *)h->fast)[i] = 0;
    /* fill the fast table: walk codes in canonical order */
    code = 0; k = 0;
    for (l = 1; l <= 9; l++) {
        for (i = 0; i < h->count[l]; i++, k++, code++) {
            /* reverse the l-bit code: the stream sends codes MSB first */
            int r = 0, c = code, j, v = h->sym[k];
            for (j = 0; j < l; j++) { r = (r << 1) | (c & 1); c >>= 1; }
            v = v < first ? l << 8 | v : 0x8000 | l << 11 | (v - first);
            for (j = r; j < 512; j += 1 << l) h->fast[j] = v;
        }
        code <<= 1;
    }
}

static const u8 clorder[19] = { 16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15 };

/* returns the number of bytes written, or -1 on a bad stream */
int inflate(const u8 *in, u8 *out, u32 max)
{
    static u8 l[320];
    int last, type, i, n;
    s.ip = in; s.bitbuf = 0; s.bitcnt = 0;
    s.out = s.start = out; s.end = out + max;
    do {
        last = bits(1);
        type = bits(2);
        if (type == 0) {
            s.ip -= s.bitcnt >> 3;      /* to the byte boundary, whole bytes already taken back */
            s.bitbuf = 0; s.bitcnt = 0;
            n = s.ip[0] | s.ip[1] << 8;
            s.ip += 4;
            if (s.out + n > s.end) return -1;
            while (n--) *s.out++ = *s.ip++;
            continue;
        }
        if (type == 1) {
            for (i = 0; i < 144; i++) l[i] = 8;
            for (; i < 256; i++) l[i] = 9;
            for (; i < 280; i++) l[i] = 7;
            for (; i < 288; i++) l[i] = 8;
            build(&s.lit, l, 288, 256);
            for (i = 0; i < 30; i++) l[i] = 5;
            build(&s.dist, l, 30, 0);
        } else if (type == 2) {
            u8 cl[19];
            int hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
            for (i = 0; i < 19; i++) cl[i] = 0;
            for (i = 0; i < hclen; i++) cl[clorder[i]] = bits(3);
            build(&s.lit, cl, 19, 0);
            for (n = 0; n < hlit + hdist;) {
                int k, rep = 0, v = 0;
                while (s.bitcnt < 9) { s.bitbuf |= (u32)*s.ip++ << s.bitcnt; s.bitcnt += 8; }
                k = s.lit.fast[s.bitbuf & 511];
                if (!k) return -1;      /* (codes here have 7 bits at most) */
                i = k >> 11 & 15; k &= 511;
                s.bitbuf >>= i; s.bitcnt -= i;
                if (k < 16) { l[n++] = k; continue; }
                if (k == 16) { if (!n) return -1; v = l[n - 1]; rep = 3 + bits(2); }
                else if (k == 17) rep = 3 + bits(3);
                else rep = 11 + bits(7);
                if (n + rep > hlit + hdist) return -1;
                while (rep--) l[n++] = v;
            }
            build(&s.dist, l + hlit, hdist, 0);
            build(&s.lit, l, hlit, 256);
        } else return -1;
        if (inflate_codes(&s)) return -1;
    } while (!last);
    return s.out - out;
}
