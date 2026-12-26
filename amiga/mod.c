/* The music player: four channels of ProTracker, and the sound effects, on Paula.
 *
 * While the game has the machine (mod_irq_on .. mod_irq_off) the music runs on
 * its own, from CIA-B's timers (level 6 interrupt): timer A ticks once a frame,
 * kept near one raster line (PHASE_LINE, when most frames' work is done), so
 * a frame the game drops never holds up the music. A note is started in three
 * steps (stop the channel's DMA; point it at the new sample and start it; give
 * it its loop) and timer B paces them, so nobody waits. Otherwise, with the
 * system let in to read a disk, mod_frame() is called once a frame and does
 * the same with short busy waits.
 *
 * Effects, as ProTracker plays them: 0 arpeggio, 1/2 slides, 3 tone
 * portamento, 4 vibrato, 5/6 (3/4 with a volume slide), A volume slide,
 * B position jump, C volume, D pattern break, E1/E2 fine slides, EA/EB fine
 * volume slides, EC note cut, ED note delay, F speed/tempo. The tempo is
 * rounded so that a beat (24 ticks) is a whole number of frames: every beat is
 * then exactly as long as the last.
 *
 * A tune (tools/assets/build_assets.py packs it from the .mod): byte 0 the number of
 * positions, then for each position the four channels' track numbers, then the
 * tracks: 64 notes (0 none, 1 = C-1 .. 36 = B-3), 64 sample numbers, 64
 * effects, 64 parameters. A track is stored once however often it is played.
 * The samples are the same for every tune (mod_init).
 *
 * Sound effects borrow channel 2 (chords and second tunes) while they play; the
 * music carries on underneath. When it gets the channel back in the middle of a
 * note, nothing may be struck anew: that would be a beep off the beat. A held
 * note swells back in from where it has got to, a plucked one stays silent until
 * the next.
 */
#include "amiga.h"
#include "mod.h"

#define AUD0LC  0x0a0
#define AUDLEN  4
#define AUDPER  6
#define AUDVOL  8
#define SFX_CH  2
#define PAULA_FRAME 71051UL                 /* its clocks in a frame: a byte takes a period of them */
#define SFX_PERIOD 322                      /* 3546895 / 11025 Hz, PAL */

typedef struct {
    const s8 *data;
    u16 len, rep, replen;                   /* words */
    u8 vol;
} Sample;

typedef struct {
    const Sample *smp;
    int period, out, vol;                   /* base period (slides move it); what Paula plays */
    int eff, par, porta_target, porta_speed;
    int vib_pos, vib_speed, vib_depth;
    int delay_per, delay_smp;               /* ED: the note waiting for its tick */
    int trigger, playing;                   /* playing: the period in Paula's register */
    u16 gone;                               /* bytes of the sample since the note began (channel SFX_CH's only) */
} Chan;

static const u8 vib_table[32] = {
    0, 24, 49, 74, 97, 120, 141, 161, 180, 197, 212, 224, 235, 244, 250, 253,
    255, 253, 250, 244, 235, 224, 212, 197, 180, 161, 141, 120, 97, 74, 49, 24 };

static const u16 periods[36] = {
    856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453,
    428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226,
    214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113 };

static const u8 *silence;                   /* a word of nothing, which Paula must be able to read: in the bank (mod_init) */
static Sample samples[32];
static Chan ch[4];
static const u8 *order, *tracks;
static int song_len, pos, row, tick, speed, beat, acc, looping;
static volatile int playing, irq_on, muted;
static int pend_on, pend_loop;              /* channels whose DMA is to start, and whose loop is to be set (bits) */
static int break_pos, break_row;
static int sfx_frames;
#define SWELL 8                             /* frames the music takes to come back in after an effect */
static volatile int hushed;                 /* mod_hush */
static int loud = 64;                       /* the music's volume, of 64: down to 0 while hushed */
static int swell;                           /* those left; its volume grows as they go */
static int resume;                          /* an effect is over: the channel is the music's again */
static const s8 *sfx_data[32];
static int sfx_len[32];

static void finish_notes(void);

static void wait_lines(int n)
{
    while (n--) {
        int l = beam_line();
        while (beam_line() == l) {}
    }
}

/* ---- the interrupt ---- */
#define CIAB(r)  (*(volatile u8 *)(0xbfd000 + (r) * 0x100))
enum { TALO = 4, TAHI, TBLO, TBHI, ICR = 13, CRA, CRB };
#define FRAME_E    14210                    /* a frame (313 lines of 227 colour clocks) in the CIA's clock, a fifth of that */
#define PHASE_LINE 250
#define LINES_E(n) ((n) * 45 + (n) / 2)     /* raster lines in the CIA's clock */
extern void mod_irq(void);                  /* start.S: level 6, calls mod_irq_c */
extern u32 get_vbr(void);
static volatile void **l6_vec;
void *old_l6;

static void lock(void)   { if (irq_on) CUSTOM_W(INTENA) = 0x2000; }
static void unlock(void) { if (irq_on) CUSTOM_W(INTENA) = 0xa000; }

static void after(int e)                    /* timer B, once, e ticks from now */
{
    CIAB(TBLO) = e & 0xff;
    CIAB(TBHI) = e >> 8;                    /* (one-shot: writing the high byte starts it) */
}

void mod_irq_on(void)
{
    int e;
    if (irq_on) return;
    if (!l6_vec) l6_vec = (volatile void **)(get_vbr() + 0x78);
    old_l6 = (void *)*l6_vec;
    CIAB(CRA) = 0; CIAB(CRB) = 0x08;        /* stopped; B one-shot */
    CIAB(ICR) = 0x7f; (void)CIAB(ICR);
    *l6_vec = (void *)mod_irq;
    e = PHASE_LINE - beam_line();
    if (e <= 4) e += 313;
    e = LINES_E(e);
    CIAB(TALO) = e & 0xff; CIAB(TAHI) = e >> 8;
    CIAB(CRA) = 0x11;                       /* load and run, continuous */
    CIAB(TALO) = FRAME_E & 0xff; CIAB(TAHI) = FRAME_E >> 8;     /* from the first tick on */
    CIAB(ICR) = 0x83;
    CUSTOM_W(INTREQ) = 0x2000;
    irq_on = 1;
    CUSTOM_W(INTENA) = 0xe000;              /* master + CIA-B */
}

void mod_irq_off(void)
{
    if (!irq_on) return;
    CUSTOM_W(INTENA) = 0x2000;
    irq_on = 0;
    CIAB(ICR) = 0x03;                       /* our two timers' interrupts off */
    CIAB(CRA) = 0; CIAB(CRB) = 0;
    (void)CIAB(ICR);
    *l6_vec = old_l6;
    CUSTOM_W(INTREQ) = 0x2000;
    finish_notes();                         /* a note half started */
}

void mod_init_sfx(int n, const s8 *const *data, const int *len)
{
    int i;
    for (i = 0; i < n && i < 32; i++) { sfx_data[i] = data[i]; sfx_len[i] = len[i]; }
}

/* the samples every tune plays: n of { length, volume, loop start, loop length } (words), one after the other in bank (Chip
 * RAM). The first one's first word becomes the silence that loops when a sound is over: a variable of the program's would
 * do on the A1200, but the A500's program is in memory Paula can't read, and she beeps with whatever she finds instead. */
void mod_init(int n, const u16 (*info)[4], u8 *bank)
{
    int i;
    *(u16 *)bank = 0;
    silence = bank;
    for (i = 1; i <= n && i < 32; i++, info++) {
        samples[i].data = (const s8 *)bank;
        samples[i].len = info[0][0];
        samples[i].vol = info[0][1];
        samples[i].rep = info[0][2];
        samples[i].replen = info[0][3];
        bank += samples[i].len * 2;
    }
}

void mod_stop(void)
{
    lock();
    playing = 0;
    pend_on = pend_loop = resume = swell = 0;
    CUSTOM_W(DMACON) = 0x000f & ~(sfx_frames > 0 ? (1 << SFX_CH) : 0);
    for (int c = 0; c < 4; c++)
        if (c != SFX_CH || sfx_frames <= 0) CUSTOM_W(AUD0LC + c * 16 + AUDVOL) = 0;
    unlock();
}

void mod_play(const u8 *tune, int loop)
{
    int i;
    mod_stop();                             /* (the interrupt leaves everything here alone until `playing`) */
    song_len = tune[0];
    order = tune + 1;
    tracks = order + song_len * 4;
    for (i = 0; i < 4; i++) {
        Chan *h = &ch[i];
        h->smp = 0; h->vol = 0; h->period = h->out = 0; h->eff = h->par = 0;
        h->porta_target = h->porta_speed = 0; h->vib_pos = h->vib_speed = h->vib_depth = 0; h->delay_per = 0;
        h->trigger = 0; h->gone = 0;
    }
    pos = 0; row = 0; tick = 0; speed = 6; beat = 24; acc = 0;
    break_pos = -1; break_row = 0;
    looping = loop;
    playing = 1;
}

static int find_note(int per)
{
    int i;
    for (i = 0; i < 36; i++) if (periods[i] <= per) return i;
    return 35;
}

static void start_note(Chan *h, int s, int per)
{
    if (s) { h->smp = &samples[s]; h->vol = samples[s].vol; }
    if (per) { h->period = h->out = per; h->trigger = 1; h->vib_pos = 0; h->gone = 0; }
}

static void vol_slide(Chan *h, int par)
{
    h->vol += (par >> 4) ? (par >> 4) : -(par & 15);
    if (h->vol < 0) h->vol = 0;
    if (h->vol > 64) h->vol = 64;
}

static void porta(Chan *h)
{
    if (!h->porta_target) return;
    if (h->period < h->porta_target) {
        h->period += h->porta_speed;
        if (h->period >= h->porta_target) { h->period = h->porta_target; h->porta_target = 0; }
    } else {
        h->period -= h->porta_speed;
        if (h->period <= h->porta_target) { h->period = h->porta_target; h->porta_target = 0; }
    }
    h->out = h->period;
}

static void vibrato(Chan *h)
{
    int d = (vib_table[h->vib_pos & 31] * h->vib_depth) >> 7;
    h->out = h->period + ((h->vib_pos & 32) ? -d : d);
    h->vib_pos = (h->vib_pos + h->vib_speed) & 63;
}

static void new_row(void)
{
    const u8 *o = order + pos * 4;
    int c;
    for (c = 0; c < 4; c++) {
        Chan *h = &ch[c];
        const u8 *r = tracks + (*o++ << 8) + row;
        int per = r[0] ? periods[r[0] - 1] : 0, s = r[64];
        h->eff = r[128]; h->par = r[192];
        h->out = h->period;                 /* an arpeggio or vibrato ends with its row */
        if (h->eff == 0x0e && (h->par >> 4) == 0x0d && (h->par & 15)) {
            h->delay_per = per; h->delay_smp = s;   /* the note waits for its tick */
            continue;
        }
        if (h->eff == 3 || h->eff == 5) {
            if (s) { h->smp = &samples[s]; h->vol = samples[s].vol; }
            if (per) h->porta_target = per;
            if (h->eff == 3 && h->par) h->porta_speed = h->par;
        } else
            start_note(h, s, per);
        switch (h->eff) {
        case 0x04:
            if (h->par >> 4) h->vib_speed = h->par >> 4;
            if (h->par & 15) h->vib_depth = h->par & 15;
            break;
        case 0x0b: break_pos = h->par; break_row = 0; break;
        case 0x0c: h->vol = h->par > 64 ? 64 : h->par; break;
        case 0x0d: if (break_pos < 0) break_pos = pos + 1;
                   break_row = (h->par >> 4) * 10 + (h->par & 15); break;
        case 0x0e:
            switch (h->par >> 4) {
            case 0x1: h->period -= h->par & 15; if (h->period < 113) h->period = 113; h->out = h->period; break;
            case 0x2: h->period += h->par & 15; if (h->period > 856) h->period = 856; h->out = h->period; break;
            case 0xa: vol_slide(h, (h->par & 15) << 4); break;
            case 0xb: vol_slide(h, h->par & 15); break;
            case 0xc: if (!(h->par & 15)) h->vol = 0; break;
            }
            break;
        case 0x0f: if (h->par == 0) break;
                   if (h->par < 32) speed = h->par;
                   else { beat = (6000 / h->par + 1) >> 1; acc = 0; }   /* 3000 / tempo, rounded: frames a beat */
                   break;
        }
    }
}

static void effects_tick(void)
{
    int c;
    for (c = 0; c < 4; c++) {
        Chan *h = &ch[c];
        switch (h->eff) {
        case 0x00:
            if (h->par) {
                int n = find_note(h->period), k = tick % 3;
                int add = k == 1 ? h->par >> 4 : k == 2 ? h->par & 15 : 0;
                n += add; if (n > 35) n = 35;
                h->out = add ? periods[n] : h->period;
            }
            break;
        case 0x01: h->period -= h->par; if (h->period < 113) h->period = 113; h->out = h->period; break;
        case 0x02: h->period += h->par; if (h->period > 856) h->period = 856; h->out = h->period; break;
        case 0x03: porta(h); break;
        case 0x04: vibrato(h); break;
        case 0x05: porta(h); vol_slide(h, h->par); break;
        case 0x06: vibrato(h); vol_slide(h, h->par); break;
        case 0x0a: vol_slide(h, h->par); break;
        case 0x0e:
            if ((h->par >> 4) == 0x0c && tick == (h->par & 15)) h->vol = 0;
            if ((h->par >> 4) == 0x0d && tick == (h->par & 15)) start_note(h, h->delay_smp, h->delay_per);
            break;
        }
    }
}

static void advance_row(void)
{
    if (break_pos >= 0) {
        pos = break_pos; row = break_row; break_pos = -1;
    } else if (++row >= 64) {
        row = 0; pos++;
    }
    if (pos >= song_len) {
        if (!looping) { mod_stop(); return; }
        pos = 0;
    }
}

/* A note starts in three steps. First its channel stops: Paula finishes the two bytes it is on before it notices, so the
 * next step waits two periods of the old note: the low notes of the bass need twice what the high ones do. Returns that
 * wait, in the CIA's clock; 0 if no note starts. */
static int notes_stop(void)
{
    int c, dma = 0, slow = 0;
    for (c = 0; c < 4; c++) {
        Chan *h = &ch[c];
        if (c == SFX_CH) {
            if (sfx_frames > 0) { h->trigger = 0; continue; }
            if (h->trigger) resume = swell = 0;             /* a note of its own */
            else if (resume && h->smp && h->smp->replen > 1) { h->trigger = 1; swell = SWELL; }
            else resume = 0;                                /* plucked: the effect's silence goes on */
        }
        if (h->trigger && h->smp && h->smp->len) {
            dma |= 1 << c;
            if (h->playing > slow) slow = h->playing;
        }
        h->trigger = 0;
    }
    if (dma) CUSTOM_W(DMACON) = dma;
    for (c = 0; c < 4; c++) {
        Chan *h = &ch[c];
        if (c == SFX_CH && sfx_frames > 0) continue;
        h->playing = h->out ? h->out : 428;
        if (c == SFX_CH && swell) {
            CUSTOM_W(AUD0LC + c * 16 + AUDVOL) = (h->vol * (SWELL - swell) / SWELL * loud) >> 6;
            swell--;
        } else
            CUSTOM_W(AUD0LC + c * 16 + AUDVOL) = (h->vol * loud) >> 6;
        if (dma & (1 << c)) {
            const Sample *s = h->smp;
            u16 from = 0, len = s->len;     /* words */
            if (c == SFX_CH && resume) {
                from = h->gone >> 1;
                len = s->len - from;
                if (from >= s->rep) { from = s->rep; len = s->replen; }
                resume = 0;
            }
            CUSTOM_L(AUD0LC + c * 16) = (u32)(s->data + from * 2UL);
            CUSTOM_W(AUD0LC + c * 16 + AUDLEN) = len;
        } else
            CUSTOM_W(AUD0LC + c * 16 + AUDPER) = h->playing;
    }
    pend_on = dma;
    return dma ? slow * 2 / 5 + 40 : 0;
}

static void notes_start(void)
{
    int c;
    for (c = 0; c < 4; c++)
        if (pend_on & (1 << c)) CUSTOM_W(AUD0LC + c * 16 + AUDPER) = ch[c].playing;
    if (pend_on) CUSTOM_W(DMACON) = 0x8000 | pend_on;
    pend_loop = pend_on;
    pend_on = 0;
}

static void notes_loop(void)                /* what each plays when it gets to its sample's end */
{
    int c;
    for (c = 0; c < 4; c++) {
        const Sample *s = ch[c].smp;
        if (!(pend_loop & (1 << c))) continue;
        if (s->replen > 1) {
            CUSTOM_L(AUD0LC + c * 16) = (u32)(s->data + s->rep * 2);
            CUSTOM_W(AUD0LC + c * 16 + AUDLEN) = s->replen;
        } else {
            CUSTOM_L(AUD0LC + c * 16) = (u32)silence;
            CUSTOM_W(AUD0LC + c * 16 + AUDLEN) = 1;
        }
    }
    pend_loop = 0;
}

#define START_E 200                         /* from a channel's start to its loop: the DMA has fetched the pointer by then */

static void finish_notes(void)
{
    if (pend_on) { wait_lines(9); notes_start(); }
    if (pend_loop) { wait_lines(5); notes_loop(); }
}

/* a frame of the music; what notes_stop returns */
static int frame(void)
{
    if (sfx_frames > 0 && --sfx_frames == 0) {
        CUSTOM_W(AUD0LC + SFX_CH * 16 + AUDVOL) = 0;
        ch[SFX_CH].playing = SFX_PERIOD;
        resume = 1;                         /* the music takes its channel back */
    }
    if (hushed) { if (loud > 0) loud -= 2; } else if (loud < 64) loud += 4;
    if (!playing || muted) return 0;
    if (ch[SFX_CH].out && ch[SFX_CH].gone < 0x8000) ch[SFX_CH].gone += PAULA_FRAME / (u16)ch[SFX_CH].out;
    acc += 24;
    while (acc >= beat && playing) {
        acc -= beat;
        if (tick == 0) new_row(); else effects_tick();
        if (++tick >= speed) { tick = 0; advance_row(); }
    }
    return playing ? notes_stop() : 0;
}

/* Level 6 (mod_irq, in each Amiga's assembler). Returns 0 if it was neither of our timers: the system's handler has it then. */
int mod_irq_c(void)
{
    int icr = CIAB(ICR) & 3, e;
    if (!icr) return 0;
    CUSTOM_W(INTREQ) = 0x2000;
    if (icr & 2) {
        if (pend_on) { notes_start(); after(START_E); }
        else notes_loop();
    }
    if (icr & 1) {
        int off = beam_line() - PHASE_LINE;  /* lines late: the next frame but one makes up half of it */
        if (off > 12) off = 12;
        if (off < -12) off = -12;
        off = FRAME_E - off * 23;
        CIAB(TALO) = off & 0xff; CIAB(TAHI) = off >> 8;
        if (pend_on) notes_start();
        if (pend_loop) notes_loop();
        e = frame();
        if (e) after(e);
    }
    return 1;
}

void mod_silence(void)
{
    int c;
    lock();
    muted = 1;
    for (c = 0; c < 4; c++) CUSTOM_W(AUD0LC + c * 16 + AUDVOL) = 0;
    unlock();
}

void mod_frame(void)
{
    muted = 0;
    if (irq_on) return;                     /* it plays by itself */
    if (frame()) finish_notes();
}

void mod_hush(int on) { hushed = on; }

void mod_sfx(int n)
{
    const s8 *d = sfx_data[n];
    int len = sfx_len[n] >> 1;
    if (!d || len < 2) return;
    lock();
    pend_on &= ~(1 << SFX_CH); pend_loop &= ~(1 << SFX_CH);     /* (a note of the music's half started there) */
    CUSTOM_W(DMACON) = 1 << SFX_CH;
    CUSTOM_L(AUD0LC + SFX_CH * 16) = (u32)d;
    CUSTOM_W(AUD0LC + SFX_CH * 16 + AUDLEN) = len;
    CUSTOM_W(AUD0LC + SFX_CH * 16 + AUDPER) = SFX_PERIOD;
    CUSTOM_W(AUD0LC + SFX_CH * 16 + AUDVOL) = 64;
    wait_lines(5);
    CUSTOM_W(DMACON) = 0x8000 | (1 << SFX_CH);
    wait_lines(4);
    CUSTOM_L(AUD0LC + SFX_CH * 16) = (u32)silence;  /* then loop silence */
    CUSTOM_W(AUD0LC + SFX_CH * 16 + AUDLEN) = 1;
    resume = swell = 0;
    sfx_frames = (sfx_len[n] * 50) / 11025 + 2;
    unlock();
}
