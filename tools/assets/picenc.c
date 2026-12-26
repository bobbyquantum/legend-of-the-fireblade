/* Picture encoder: true-colour pixels in, a1200/src/pic.c's format out. Run by tools/assets/pic.py.
 *
 *   picenc in.rgb WIDTH HEIGHT STEP LAMBDA palette out.pic [counts]
 *
 * in.rgb: 8-bit R, G, B a pixel; width and height multiples of 8. palette: 3 bytes a colour, Y / 2, Cb / 4 and Cr / 4 by
 * rising Y. STEP (1/8 levels) is the coarseness. Each block's coefficients are chosen by what they cost against what they
 * gain (LAMBDA), the costs from the adaptive model itself. counts: how often each decision came out 0 and 1, for
 * pic.py --train. Prints the size in bytes. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pic.h"
#include "picmodel.h"
typedef uint64_t u64;

/* ---- the range coder (the decoder's `bit` turned round) ---- */
static u8 *out;
static int n_out, cached, pending;
static u32 range = ~0u;
static u64 low;

static void put(u8 c) { out[n_out++] = c; }
static void shift_low(void)
{
    if ((u32)low < 0xff000000u || low >> 32) {
        int carry = low >> 32;
        if (cached >= 0) put(cached + carry);
        while (pending) { put(0xff + carry); pending--; }
        cached = (u32)low >> 24;
    } else pending++;
    low = (u32)((u32)low << 8);
}

static PicModel m;
static float counted[sizeof(PicModel) / 2][2];

static void step_state(u16 *s, int b)
{
    counted[s - (u16 *)&m][b]++;
    if (b) *s += (65535 - *s) >> 5; else *s -= *s >> 5;
}

static void bit(u16 *s, int b)
{
    u32 bound = (range >> 16) * *s;
    if (b) range = bound; else { low += bound; range -= bound; }
    step_state(s, b);
    while (range < 1u << 24) { range <<= 8; shift_low(); }
}

static void raw(int b)
{
    range >>= 1;
    if (!b) low += range;
    while (range < 1u << 24) { range <<= 8; shift_low(); }
}

static void put_size(u16 *one, u16 *more, int v)
{
    int k, e = 0, x;
    bit(one, v > 1);
    if (v == 1) return;
    for (k = 2; k < 14; k++) { bit(more + k - 2, v > k); if (v == k) return; }
    x = v - 13;
    while (x >> (e + 1)) e++;
    for (k = 0; k < e; k++) raw(1);
    raw(0);
    for (k = e - 1; k >= 0; k--) raw(x >> k & 1);
}

static void put_tree(u16 *s, int v)          /* 6 bits */
{
    int t = 1, i;
    for (i = 5; i >= 0; i--) { bit(s + t, v >> i & 1); t = t * 2 | (v >> i & 1); }
}

static void put_palette(const u8 *c, int n)
{
    int y = 0;
    for (; n--; c += 3) {
        put_size(m.pal_y, m.pal_y + 1, c[0] - y + 1);
        y = c[0];
        put_tree(m.pal_cb, c[1]);
        put_tree(m.pal_cr[c[1] >> 3], c[2]);
    }
}

/* ---- costs in bits ---- */
static float bits_of[8193];
static float cost(const u16 *s, int b) { int p = *s >> 3; return bits_of[b ? p : 8192 - p]; }
static float size_cost(const u16 *one, const u16 *more, int v)
{
    float c = cost(one, v > 1);
    int k;
    if (v == 1) return c;
    for (k = 2; k < 14 && k <= v; k++) c += cost(more + k - 2, v > k);
    if (v >= 14) c += 2 * floor(log2(v - 13)) + 1;
    return c;
}

/* ---- the transform's opposite: a projection on its basis ---- */
static double basis[8][8], norm[8];
static void make_basis(void)
{
    int k, x;
    for (k = 0; k < 8; k++) {
        double a[8] = { 0 }, e[8], o[8], f[8];
        a[k] = 1;
        e[0] = a[0] + a[4]; e[2] = a[0] - a[4]; e[4] = a[2] / 2 - a[6]; e[6] = a[2] + a[6] / 2;
        f[0] = e[0] + e[6]; f[6] = e[0] - e[6]; f[2] = e[2] + e[4]; f[4] = e[2] - e[4];
        o[1] = a[5] - a[3] - a[7] * 1.5; o[3] = a[1] + a[7] - a[3] * 1.5; o[5] = a[7] - a[1] + a[5] * 1.5; o[7] = a[3] + a[5] + a[1] * 1.5;
        f[1] = o[1] + o[7] / 4; f[7] = o[7] - o[1] / 4; f[3] = o[3] + o[5] / 4; f[5] = o[3] / 4 - o[5];
        basis[k][0] = f[0] + f[7]; basis[k][7] = f[0] - f[7]; basis[k][1] = f[2] + f[5]; basis[k][6] = f[2] - f[5];
        basis[k][2] = f[4] + f[3]; basis[k][5] = f[4] - f[3]; basis[k][3] = f[6] + f[1]; basis[k][4] = f[6] - f[1];
        for (norm[k] = x = 0; x < 8; x++) norm[k] += basis[k][x] * basis[k][x];
    }
}

static int W, H, bw;
static double *src[3], lambda;
static int dq_all[2][2][64];                    /* luma, chroma; a coarse block's and a fine one's */
static double weight_of = 1;                /* what an error in this block counts */

static void forward(int p, int bx, int by, double *o)     /* in the decoder's units (pixels x 64) */
{
    double t[64];
    int x, y, k, l;
    for (y = 0; y < 8; y++) for (k = 0; k < 8; k++) {
        double s = 0;
        for (x = 0; x < 8; x++) s += basis[k][x] * src[p][(by * 8 + y) * W + bx * 8 + x];
        t[y * 8 + k] = s / norm[k];
    }
    for (l = 0; l < 8; l++) for (k = 0; k < 8; k++) {
        double s = 0;
        for (y = 0; y < 8; y++) s += basis[l][y] * t[y * 8 + k];
        o[l * 8 + k] = s / norm[l] * 64;
    }
}

static void busy(u8 *ac, int z, int v)      /* a coefficient of size v (at most 7) makes those round it likelier */
{
    ac[z + 1] += v * 2; ac[z + 8] += v * 2; ac[z + 9] += v; ac[z + 2] += v; ac[z + 16] += v;
}
static int left_class(int n, int rest) { return 2 * n > rest ? 2 : 4 * n > rest ? 1 : 0; }
static int min7(int v) { return v > 7 ? 7 : v; }

static void expect(u8 *acc, const u8 *a, const u8 *l, int y, int x)
{
    int i;
    memset(acc, 0, 80);
    for (i = 0; i < 64; i++) acc[i] = y && x ? a[i] + l[i] : y ? a[i] * 2 : x ? l[i] * 2 : 0;
}

/* choose the levels lv[1..63] for the coefficients co, given what's expected (acc0) */
static double choose(int p, int fine, const double *co, const u8 *acc0, int act, int *lv)
{
    const int *dq = (dq_all[p > 0][fine]);
    int c = p > 0, i, n, pass, total = 0;
    double cnt[64], weight[64], J_all = 0;
    for (n = 0; n < 64; n++) {
        int t = 1;
        for (cnt[n] = 0, i = 5; i >= 0; i--) { cnt[n] += cost(&m.count[c][act][t], n >> i & 1); t = t * 2 | (n >> i & 1); }
    }
    for (i = 1; i < 64; i++) {
        int z = pic_zigzag[i];
        weight[i] = norm[z & 7] * norm[z >> 3] / 4096. * weight_of;     /* squared error in pixels of one unit */
        lv[z] = floor(fabs(co[z]) / dq[z] + .5);
        total += lv[z] != 0;
    }
    for (pass = 0; pass < 2; pass++) {       /* (the second time with the first's idea of how many there are) */
        u8 ac[80];
        double J = 0, tail = 0, best;
        int left = total, before = 0, end = 0, k = 0;
        memcpy(ac, acc0, 80);
        for (i = 1; i < 64; i++) tail += co[pic_zigzag[i]] * co[pic_zigzag[i]] * weight[i];
        best = tail + lambda * cnt[0];
        for (i = 1; i < 64; i++) {
            int z = pic_zigzag[i], t = pic_ctx_of[ac[z]], top = floor(fabs(co[z]) / dq[z] + .5), v, pick = 0;
            const u16 *nz = &m.nz[p][pic_pos_class[i]][t][left_class(left < 1 ? 1 : left, 64 - i)];
            double x = fabs(co[z]), d0 = x * x * weight[i], bj = d0 + lambda * cost(nz, 0);
            for (v = top; v >= 1 && v >= top - 1; v--) {
                double e = x - v * dq[z];
                double j = e * e * weight[i] + lambda * (1 + cost(nz, 1) + size_cost(&m.one[p][pic_band[i] + before][t], m.more[p][t], v));
                /* (what it does to the blocks after this one: a zero keeps them quiet) */
                if (j + lambda * .35 < bj) { bj = j - 0; pick = v; }
            }
            tail -= d0;
            J += bj;
            lv[z] = pick;
            if (pick) {
                k++;
                if (left > 1) left--;
                before = pick > 1 ? 8 : 0;
                busy(ac, z, min7(pick));
                if (J + tail + lambda * cnt[k] < best) { best = J + tail + lambda * cnt[k]; end = i; }
            }
        }
        for (i = end + 1; i < 64; i++) lv[pic_zigzag[i]] = 0;
        J_all = best;
        for (total = 0, i = 1; i < 64; i++) total += lv[pic_zigzag[i]] != 0;
    }
    for (i = 1; i < 64; i++) if (co[i] < 0) lv[i] = -lv[i];
    return J_all;
}

/* How much an error shows: less where there's much going on (the plainest quarter of the block counts most), more
 * in the dark, where the faint detail would go first */
static double shows(int bx, int by)
{
    double least = 1e9, mean = 128;
    int q, x, y;
    for (q = 0; q < 4; q++) {
        double s = 0, t = 0;
        for (y = 0; y < 4; y++) for (x = 0; x < 4; x++) {
            double v = src[0][(by * 8 + (q >> 1) * 4 + y) * W + bx * 8 + (q & 1) * 4 + x];
            s += v; t += v * v;
        }
        t = t / 16 - s * s / 256;
        if (t < least) least = t;
        mean += s / 64;
    }
    return pow(150 / (least + 4), .25) * pow(100 / (mean + 20), .6);
}

int main(int argc, char **argv)
{
    int i, p, x, y, q, colours;
    u8 pal[256 * 3], *im, *above, *many;
    int *dcs, fines[256] = { 0 };
    FILE *f;
    if (argc != 8 && argc != 9) return 2;
    W = atoi(argv[2]); H = atoi(argv[3]); q = atoi(argv[4]); bw = W / 8;
    lambda = atof(argv[5]) * q * q / 64.;       /* (a step of 1 is 1/8 of a pixel level) */
    im = malloc(W * H * 3); out = malloc(W * H * 6 + 64);
    if (!(f = fopen(argv[1], "rb")) || fread(im, 1, W * H * 3, f) != (size_t)(W * H * 3)) return 2;
    fclose(f);
    if (!(f = fopen(argv[6], "rb"))) return 2;
    colours = fread(pal, 3, PIC_COLOURS, f);
    fclose(f);
    make_basis();
    for (i = 1; i < 8193; i++) bits_of[i] = -log2(i / 8192.);
    bits_of[0] = 20;
    for (p = 0; p < 3; p++) src[p] = malloc(W * H * sizeof(double));
    for (i = 0; i < W * H; i++) {
        double r = im[i * 3], g = im[i * 3 + 1], b = im[i * 3 + 2], l = .299 * r + .587 * g + .114 * b;
        src[0][i] = PIC_LOW + l * (PIC_HIGH - PIC_LOW) / 255 - 128; src[1][i] = (b - l) * .564; src[2][i] = (r - l) * .713;
    }
    for (p = 0; p < 2; p++) for (i = 0; i < 64; i++) {
        dq_all[p][0][i] = pic_step[p][i] * q >> 6;
        dq_all[p][1][i] = i ? PM_FINE(dq_all[p][0][i]) : dq_all[p][0][i];
    }
    for (i = 0; i < (int)(sizeof m / 2); i++) ((u16 *)&m)[i] = pic_prior[i] << 8;
    above = calloc(bw * 3, 64); many = calloc(bw * 3, 1); dcs = calloc(bw * 3, sizeof(int));
    put('F'); put('P'); put(W / 8); put(H / 8); put(q >> 8); put(q); put(colours);
    cached = -1;
    put_palette(pal, colours);
    for (y = 0; y < H / 8; y++) {
        u8 left[3][64] = { { 0 } }, lmany[3] = { 0 };
        int ldc[3] = { 0 }, cdc[3] = { 0 }, left_fine = 0;
        for (x = 0; x < bw; x++) {
        double co[3][64], J[2] = { 0, 0 };
        int fine;
        weight_of = shows(x, y);
        for (p = 0; p < 3; p++) forward(p, x, y, co[p]);
        for (fine = 0; fine < 2; fine++) {          /* which kind of block comes out better? */
            J[fine] = lambda * cost(&m.fine[fines[x] + left_fine], fine);
            for (p = 0; p < 3; p++) {
                int lv[64] = { 0 };
                u8 acc[80];
                expect(acc, above + (x * 3 + p) * 64, left[p], y, x);
                if (p) for (i = 0; i < 64; i++) acc[i] += left[p - 1][i] >> 1;    /* (as good as this block's own) */
                J[fine] += choose(p, fine, co[p], acc, pic_act_of[y && x ? (many[x * 3 + p] + lmany[p]) >> 1 : y ? many[x * 3 + p] : x ? lmany[p] : 0], lv);
            }
        }
        fine = J[1] < J[0];
        bit(&m.fine[fines[x] + left_fine], fine);
        fines[x] = left_fine = fine;
        for (p = 0; p < 3; p++) {
            const int *dq = dq_all[p > 0][fine];
            int lv[64] = { 0 }, c = p > 0, act, dc, d, v, n = 0, k = x * 3 + p, before = 0;
            u8 acc[80], *a = above + k * 64, *l = left[p];
            expect(acc, a, l, y, x);
            act = y && x ? (many[k] + lmany[p]) >> 1 : y ? many[k] : x ? lmany[p] : 0;
            act = pic_act_of[act];
            if (y && x) {
                int g = dcs[k] + ldc[p] - cdc[p], mx = dcs[k] > ldc[p] ? dcs[k] : ldc[p], mn = dcs[k] < ldc[p] ? dcs[k] : ldc[p];
                dc = g > mx ? mx : g < mn ? mn : g;
            } else dc = y ? dcs[k] : x ? ldc[p] : 0;
            if (p) for (i = 0; i < 64; i++) acc[i] += left[p - 1][i] >> 1;
            choose(p, fine, co[p], acc, act, lv);
            v = lrint(co[p][0] / dq[0]);
            d = v - dc;
            bit(&m.dc[c][act][0], d != 0);
            if (d) { put_size(&m.dc[c][act][1], &m.dc[c][act][2], abs(d)); raw(d < 0); }
            cdc[p] = dcs[k];
            dcs[k] = ldc[p] = v;
            for (i = 1; i < 64; i++) n += lv[i] != 0;
            put_tree(m.count[c][act], n);
            many[k] = lmany[p] = n;
            memset(l, 0, 64);
            for (i = 1; n; i++) {
                int z = pic_zigzag[i], t = pic_ctx_of[acc[z]], s = abs(lv[z]);
                if (n < 64 - i) {
                    bit(&m.nz[p][pic_pos_class[i]][t][left_class(n, 64 - i)], s != 0);
                    if (!s) continue;
                }
                put_size(&m.one[p][pic_band[i] + before][t], m.more[p][t], s);
                raw(lv[z] < 0);
                before = s > 1 ? 8 : 0;
                l[z] = min7(s) * 4;
                busy(acc, z, min7(s));
                n--;
            }
            memcpy(a, l, 64);
        }
        }
    }
    for (i = 0; i < 5; i++) shift_low();
    if (!(f = fopen(argv[7], "wb"))) return 2;
    fwrite(out, 1, n_out, f);
    fclose(f);
    if (argc == 9 && (f = fopen(argv[8], "wb"))) { fwrite(counted, 1, sizeof counted, f); fclose(f); }
    printf("%d\n", n_out);
    return 0;
}
