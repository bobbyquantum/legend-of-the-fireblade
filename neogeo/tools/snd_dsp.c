/* The number crunching of build_sound.py, compiled by it at build time: Paula's four channels as a waveform, a decimating
 * filter, and encoders for the YM2610's two kinds of ADPCM. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* The module as Paula plays it, at `rate` samples per tick of the player: each output sample is the average of the
 * stepped waveform over its time. fr: per tick and channel: sample, period, volume, struck. smp: per sample number:
 * offset in data, length, loop start, loop length (bytes, 0 no loop). Channels 0 and 3 into a, 1 and 2 into b. */
void paula(const int32_t *fr, int ticks, const int32_t *smp, const int8_t *data, double rate, double paula_per_tick,
           int64_t n, float *a, float *b)
{
    int c;
    memset(a, 0, n * sizeof(float));
    memset(b, 0, n * sizeof(float));
    for (c = 0; c < 4; c++) {
        float *out = c == 0 || c == 3 ? a : b;
        const int8_t *d = 0;
        double pos = 0, end = 0, ls = 0, ll = 0;
        int64_t i = 0;
        int t;
        for (t = 0; t < ticks && i < n; t++) {
            const int32_t *f = fr + (t * 4 + c) * 4;
            int64_t to = (int64_t)ceil((t + 1) * rate);
            double step = paula_per_tick / f[1] / rate, g = f[2] / 64.0 / 256.0;
            if (to > n) to = n;
            if (f[3] && f[0] && smp[f[0] * 4 + 1]) {
                const int32_t *s = smp + f[0] * 4;
                d = data + s[0]; end = s[1]; ls = s[2]; ll = s[3];
                pos = 0;
            }
            if (!d) { i = to; continue; }
            for (; i < to; i++) {
                double q = pos + step;
                int k;
                if (pos >= end) {
                    if (ll <= 0) { i = to; break; }
                    while (pos >= end) pos -= end - ls;         /* (the first time from the sample's end, */
                    end = ls + ll;                              /* then from the loop's: they are the same here) */
                    q = pos + step;
                }
                k = (int)pos;
                if (q <= k + 1) out[i] += g * d[k];
                else {
                    int m = k + 1;
                    double v = m < end ? d[m] : ll > 0 ? d[(int)ls] : 0;
                    out[i] += g * (d[k] * (m - pos) + v * (q - m)) / step;
                }
                pos = q;
            }
        }
    }
}

/* out[n] = the filter h (length nh, odd) round in[at + n * r] */
void decimate(const float *in, int64_t nin, const float *h, int nh, int64_t at, int r, float *out, int64_t nout)
{
    int64_t n;
    int k, j, half = nh / 2;
    for (n = 0; n < nout; n++) {
        int64_t s = at + n * r - half;
        float acc[8] = { 0 }, t = 0;
        int k0 = 0, k1 = nh;
        if (s < 0) k0 = -s < nh ? -s : nh;
        if (s + nh > nin) k1 = nin - s > 0 ? nin - s : 0;
        for (k = k0; k + 8 <= k1; k += 8) for (j = 0; j < 8; j++) acc[j] += in[s + k + j] * h[k + j];
        for (; k < k1; k++) t += in[s + k] * h[k];
        for (j = 0; j < 8; j++) t += acc[j];
        out[n] = t;
    }
}

/* ---- ADPCM ----
 * Both by beam search: the BEAM best ways to have coded everything so far are kept, by the energy of the error passed
 * through 1 - shape / z (more weight on the treble, where hiss is heard). Both start from the chip's state after a
 * key on: 0 and the smallest step. Returns the decoded signal in dec. */
#define BEAM 16
typedef struct { double cost; int acc, step; float err; } State;
typedef struct { double cost; int acc, step, from, nib; float err; } Cand;

static const int b_scale[8] = { 57, 57, 57, 57, 77, 102, 128, 153 };
static const int a_index[8] = { -1, -1, -1, -1, 2, 5, 7, 9 };
static const int a_steps[49] = { 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143,
    157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552 };

static int next_b(int *acc, int *step, int nib)
{
    int m = nib & 7, d = (2 * m + 1) * *step / 8, v = nib & 8 ? *acc - d : *acc + d;
    *acc = v < -32768 ? -32768 : v > 32767 ? 32767 : v;
    v = *step * b_scale[m] / 64;
    *step = v < 127 ? 127 : v > 24576 ? 24576 : v;
    return 1;
}

static int next_a(int *acc, int *step, int nib)     /* (step: its index) */
{
    int m = nib & 7, d = (2 * m + 1) * a_steps[*step] / 8, v = nib & 8 ? *acc - d : *acc + d;
    if (v < -2047 || v > 2047) return 0;            /* the chip's 12 bits wrap round (and -v has to fit too) */
    *acc = v;
    v = *step + a_index[m];
    *step = v < 0 ? 0 : v > 48 ? 48 : v;
    return 1;
}

void encode(const float *x, int64_t n, int kind_a, double shape, uint8_t *nibs, int16_t *dec)
{
    uint8_t *from = malloc(n * BEAM), *nib = malloc(n * BEAM);
    State s[BEAM], t[BEAM];
    int ns = 1, i, j, k;
    int64_t p;
    memset(s, 0, sizeof(s));
    s[0].step = kind_a ? 0 : 127;
    for (p = 0; p < n; p++) {
        Cand best[BEAM];
        int nb = 0;
        double base = s[0].cost;
        for (i = 0; i < ns; i++) {
            double d = x[p] - s[i].acc;
            int neg = d < 0, st = kind_a ? a_steps[s[i].step] : s[i].step, m = (int)(fabs(d) * 4 / st);
            if (m > 8) m = 8;
            for (j = -1; j <= 3; j++) {
                int c = m + j, sg = neg;
                Cand q;
                float e;
                if (j == 3) { if (m > 0) break; c = 0; sg = !neg; }        /* the other side, when it's close */
                else if (c < 0) continue;
                else if (c > 7) break;
                q.acc = s[i].acc; q.step = s[i].step; q.nib = c | sg << 3; q.from = i;
                if (!(kind_a ? next_a : next_b)(&q.acc, &q.step, q.nib)) {
                    int z, ok = 0;                  /* it would wrap: the biggest that doesn't */
                    for (z = c - 1; z >= 0 && !ok; z--) {
                        q.acc = s[i].acc; q.step = s[i].step; q.nib = z | sg << 3;
                        ok = next_a(&q.acc, &q.step, q.nib);
                    }
                    if (!ok) { q.nib = !sg << 3; next_a(&q.acc, &q.step, q.nib); }
                }
                e = x[p] - q.acc;
                q.err = e;
                e -= shape * s[i].err;
                q.cost = s[i].cost - base + (double)e * e;
                for (k = 0; k < nb; k++) if (best[k].acc == q.acc && best[k].step == q.step) break;
                if (k < nb) {
                    if (best[k].cost <= q.cost) continue;
                    for (; k < nb - 1; k++) best[k] = best[k + 1];
                    nb--;
                }
                if (nb == BEAM) { if (best[nb - 1].cost <= q.cost) continue; nb--; }
                for (k = nb++; k > 0 && best[k - 1].cost > q.cost; k--) best[k] = best[k - 1];
                best[k] = q;
            }
        }
        for (i = 0; i < nb; i++) {
            t[i].cost = best[i].cost; t[i].acc = best[i].acc; t[i].step = best[i].step; t[i].err = best[i].err;
            from[p * BEAM + i] = best[i].from; nib[p * BEAM + i] = best[i].nib;
        }
        memcpy(s, t, sizeof(State) * nb);
        ns = nb;
    }
    for (p = n - 1, i = 0; p >= 0; p--) { nibs[p] = nib[p * BEAM + i]; i = from[p * BEAM + i]; }
    {
        int acc = 0, step = kind_a ? 0 : 127;
        for (p = 0; p < n; p++) { (kind_a ? next_a : next_b)(&acc, &step, nibs[p]); dec[p] = acc; }
    }
    free(from); free(nib);
}
