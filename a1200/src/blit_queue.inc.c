/* The blit queue.
 * A frame's bobs, animated tiles and backdrop flames are queued, not blitted while the CPU waits: the blitter's
 * interrupt (interrupts.S blit_irq) starts each next one, so the CPU goes on with the effects sprites and the game's
 * tick meanwhile (the chip bus is shared, but neither keeps it busy alone). A queued blit is a count of
 * (register, value) pairs, the last one BLTSIZE. Everything else that blits waits for the queue first (wait_blit). */
#define BQ_WORDS 6144
static u16 bq_buf[BQ_WORDS];
u16 *volatile bq_head, *volatile bq_tail;   /* (interrupts.S) the next blit to start; the end of the queue */
volatile u16 bq_busy;                       /* a queued blit is running */
static void *old_l3;                        /* the system's level 3 handler */
static u16 *bq_w;                           /* the blit being written */
static volatile void **l3_vec;
extern void blit_irq(void);
extern u32 get_vbr(void);

static void wait_blit(void)
{
    while (bq_busy) {}
    hw_wait_blit();
}

#define BQ(reg, val) (bq_w[0] = (reg), bq_w[1] = (val), bq_w += 2)
#define BQL(reg, ptr) (BQ((reg), (u32)(ptr) >> 16), BQ((reg) + 2, (u32)(ptr)))

static void bq_new(void)
{
    if (!bq_busy) bq_head = bq_tail = bq_buf;   /* all done: from the start again */
    else if (bq_tail + 64 > bq_buf + BQ_WORDS) { wait_blit(); bq_head = bq_tail = bq_buf; }
    bq_w = bq_tail + 1;
}

static void bq_go(void)
{
    u16 *b = bq_tail;

    *b = (bq_w - b - 1) / 2;
    CUSTOM_W(INTENA) = 0x0040;              /* the interrupt can't run while the queue is changed */
    bq_tail = bq_w;
    if (!bq_busy) {                         /* the blitter's free (or doing a blit of its own): start it */
        u16 *q = bq_head;
        int n = *q++;
        hw_wait_blit();
        CUSTOM_W(INTREQ) = 0x0040;          /* (a blit of its own that ended isn't ours) */
        bq_busy = 1;
        while (n--) { CUSTOM_W(q[0]) = q[1]; q += 2; }
        bq_head = q;
    }
    CUSTOM_W(INTENA) = 0x8040;
}

static void bq_install(void)
{
    if (!l3_vec) l3_vec = (volatile void **)(get_vbr() + 0x6c);
    old_l3 = (void *)*l3_vec;
    *l3_vec = (void *)blit_irq;
    CUSTOM_W(INTREQ) = 0x0040;
    CUSTOM_W(INTENA) = 0xc040;              /* master + blitter */
}

static void bq_remove(void)
{
    wait_blit();
    CUSTOM_W(INTENA) = 0x0040;
    *l3_vec = old_l3;
}
