/* Unpacker for tools/disk/lz.py's format (what has to be unpacked quickly) */
#include "amiga.h"

void lz_decode(const u8 *in, u8 *out, u32 size)
{
    u8 *end = out + size;
    while (out < end) {
        u8 tok = *in++;
        u32 lit = tok >> 4, len;
        const u8 *m;
        if (lit == 15) { u8 b; do { b = *in++; lit += b; } while (b == 255); }
        while (lit--) *out++ = *in++;
        if (out >= end) break;
        m = out - ((in[0] << 8) | in[1]);
        in += 2;
        len = tok & 15;
        if (len == 15) { u8 b; do { b = *in++; len += b; } while (b == 255); }
        len += 4;
        while (len--) *out++ = *m++;
    }
}

