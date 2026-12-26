/* The machine taken over from AmigaOS, and given back on the way out */

static struct { void *view, *window; u32 cache; u16 adk; u8 led; } os_had;    /* what it had (its DMA, interrupts: os_dma, os_int) */

COLD static void *workbench_message(void)   /* started from an icon: its message, to be answered last; else 0 */
{
    u8 *task = FindTask(0);
    if (*(u32 *)(task + PR_CLI)) return 0;
    WaitPort(task + PR_MSGPORT);
    return GetMsg(task + PR_MSGPORT);
}

COLD static int open_libraries(void)
{
    gfx_base = OpenLibrary("graphics.library", 0);
    dos_base = OpenLibrary("dos.library", 0);
    ciaa_res = OpenResource("ciaa.resource");
    ciab_res = OpenResource("ciab.resource");
    return gfx_base != 0;
}

COLD static void close_libraries(void)
{
    if (dos_base) CloseLibrary(dos_base);
    CloseLibrary(gfx_base);
}

/* the 68020's 256-byte instruction cache: without fast RAM every
 * instruction fetch otherwise goes to Chip RAM */
static int has_cache_control(void) { return *(u16 *)((u8 *)SysBase + LIB_VERSION) >= 37; }

COLD static void take_over(void)
{
    /* no requesters if the disk is taken out, and a vertical blank
     * server for the moments the OS reads it */
    void **window = (void **)((u8 *)FindTask(0) + PR_WINDOWPTR);
    os_had.window = *window;
    *window = (void *)-1;
    AddIntServer(INTB_VERTB, &vb_int);

    if (has_cache_control()) os_had.cache = CacheControl(1, 1);
    os_had.view = *(void **)((u8 *)gfx_base + GFX_ACTIVIEW);
    LoadView(gfx_base, 0);
    WaitTOF(gfx_base); WaitTOF(gfx_base);
    OwnBlitter(gfx_base);
    WaitBlit(gfx_base);
    Forbid();
    os_dma = CUSTOM_W(DMACONR) | 0x8000;
    os_int = CUSTOM_W(INTENAR) | 0x8000;
    os_had.adk = CUSTOM_W(ADKCONR) | 0x8000;
    wait_line(300);
    CUSTOM_W(INTENA) = 0x7fff;
    CUSTOM_W(INTREQ) = 0x7fff;
    CUSTOM_W(DMACON) = 0x7fff;
    show_copper(copper);
    CUSTOM_W(COPJMP1) = 0;
    CUSTOM_W(ADKCON) = 0x00ff;              /* no audio modulation */
    CUSTOM_W(DMACON) = 0x83e0;              /* DMAEN BPLEN COPEN BLTEN SPREN (no blitter priority: the CPU works while the queue blits); audio as needed */
    CUSTOM_W(POTGO) = 0xff00;
    bq_install();
    mod_irq_on();
    os_had.led = CIAA_PRA & 2;
    CIAA_PRA |= 2;                          /* the sound's low-pass filter off: the cymbals and the brass need the treble */
}

COLD static void give_back(void)
{
    mod_stop();
    wait_blit();
    wait_line(300);
    CUSTOM_W(DMACON) = 0x7fff;
    mod_irq_off();
    ciab_give_back();
    CIAA_PRA = (CIAA_PRA & ~2) | os_had.led;
    bq_remove();
    CUSTOM_W(INTENA) = 0x7fff;
    CUSTOM_W(INTREQ) = 0x7fff;
    CUSTOM_W(ADKCON) = 0x7fff;
    CUSTOM_W(ADKCON) = os_had.adk;
    CUSTOM_L(COP1LC) = *(u32 *)((u8 *)gfx_base + GFX_COPINIT);
    CUSTOM_W(COPJMP1) = 0;
    CUSTOM_W(DMACON) = os_dma;
    CUSTOM_W(INTENA) = os_int;
    Permit();
    LoadView(gfx_base, os_had.view);
    if (has_cache_control()) CacheControl(os_had.cache, 1);
    WaitTOF(gfx_base); WaitTOF(gfx_base);
    DisownBlitter(gfx_base);
    RemIntServer(INTB_VERTB, &vb_int);
    *(void **)((u8 *)FindTask(0) + PR_WINDOWPTR) = os_had.window;
}
