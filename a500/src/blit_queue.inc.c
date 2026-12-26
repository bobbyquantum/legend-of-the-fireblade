/* The blit queue: each blit is started by the interrupt of the one before */

typedef struct { u16 con0, con1, afwm, alwm; const void *c, *b, *a; void *d; u16 cmod, bmod, amod, dmod, size; } Blit;
#define BQ_MAX 96
static Blit bq[BQ_MAX];
Blit *volatile bq_head, *volatile bq_tail;
volatile u16 bq_busy;

static void wait_blit(void)
{
    while (bq_busy) {}
    (void)CUSTOM_W(DMACONR);
    while (CUSTOM_W(DMACONR) & 0x4000) {}
}

static Blit *blit_new(void)
{
    if (!bq_busy) bq_head = bq_tail = bq;
    else if (bq_tail == bq + BQ_MAX) { wait_blit(); bq_head = bq_tail = bq; }
    return bq_tail;
}

static void blit_add(void)
{
    CUSTOM_W(INTENA) = 0x0040;
    bq_tail++;
    if (!bq_busy) {
        CUSTOM_W(INTREQ) = 0x0040;
        bq_busy = 1;
        blit_start();
    }
    CUSTOM_W(INTENA) = 0x8040;
}

static void blit_copy(const void *a, void *d, int amod, int dmod, u16 size)
{
    Blit *b = blit_new();
    b->con0 = 0x09f0; b->con1 = 0; b->afwm = b->alwm = 0xffff;
    b->a = a; b->d = d; b->amod = amod; b->dmod = dmod; b->size = size;
    blit_add();
}

static void clear_chip(void *p, u32 bytes)  /* by the CPU: nothing is on show */
{
    u32 *q = p;
    for (bytes >>= 2; bytes; bytes--) *q++ = 0;
}
