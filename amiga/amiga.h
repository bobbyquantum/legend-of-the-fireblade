/* Minimal AmigaOS + custom chip access for a freestanding GCC build.
 * No NDK needed: just the library vector offsets and structure offsets we use. */
#ifndef AMIGA_H
#define AMIGA_H

typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned long  u32;
typedef signed char    s8;

#define CUSTOM_W(off) (*(volatile u16 *)(0xdff000 + (off)))
#define CUSTOM_L(off) (*(volatile u32 *)(0xdff000 + (off)))
#define CIAA_PRA  (*(volatile u8 *)0xbfe001)
#define CIAA_SDR  (*(volatile u8 *)0xbfec01)
#define CIAA_ICR  (*(volatile u8 *)0xbfed01)
#define CIAA_CRA  (*(volatile u8 *)0xbfee01)

/* custom chip register offsets */
#define DMACONR 0x002
#define VPOSR   0x004
#define VHPOSR  0x006
#define JOY1DAT 0x00c
#define ADKCONR 0x010
#define POTGOR  0x016
#define SERDATR 0x018
#define INTENAR 0x01c
#define INTREQR 0x01e
#define BLTCON0 0x040
#define BLTCON1 0x042
#define BLTAFWM 0x044
#define BLTALWM 0x046
#define BLTCPT  0x048
#define BLTBPT  0x04c
#define BLTAPT  0x050
#define BLTDPT  0x054
#define BLTSIZE 0x058
#define BLTCMOD 0x060
#define BLTBMOD 0x062
#define BLTAMOD 0x064
#define BLTDMOD 0x066
#define COP1LC  0x080
#define COPJMP1 0x088
#define COP2LC  0x084
#define COPJMP2 0x08a
#define COPNOP  0x1fe      /* a register that does nothing */
#define DIWSTRT 0x08e
#define DIWSTOP 0x090
#define DIWHIGH 0x1e4
#define DDFSTRT 0x092
#define DDFSTOP 0x094
#define DMACON  0x096
#define INTENA  0x09a
#define INTREQ  0x09c
#define ADKCON  0x09e
#define SERDAT  0x030
#define SERPER  0x032
#define POTGO   0x034
#define BPL1PTH 0x0e0
#define BPL1PTL 0x0e2
#define BPL2PTH 0x0e4
#define BPL2PTL 0x0e6
#define BPLCON0 0x100
#define BPLCON1 0x102
#define BPLCON2 0x104
#define BPLCON3 0x106
#define BPL1MOD 0x108
#define BPL2MOD 0x10a
#define BPLCON4 0x10c
#define SPR0PTH 0x120
#define COLOR00 0x180
#define BEAMCON0 0x1dc
#define FMODE   0x1fc

static inline int beam_line(void) { return (CUSTOM_L(VPOSR) >> 8) & 0x1ff; }    /* the raster line being drawn */

extern void *SysBase;

/* ---- exec.library / graphics.library calls via inline asm ---- */
#define LVO_Forbid        -132
#define LVO_Permit        -138
#define LVO_FindTask      -294
#define LVO_AllocMem      -198
#define LVO_FreeMem       -210
#define LVO_AvailMem      -216
#define LVO_GetMsg        -372
#define LVO_ReplyMsg      -378
#define LVO_WaitPort      -384
#define LVO_CloseLibrary  -414
#define LVO_OpenLibrary   -552
#define LVO_LoadView      -222
#define LVO_WaitBlit      -228
#define LVO_WaitTOF       -270
#define LVO_OwnBlitter    -456
#define LVO_DisownBlitter -462
#define LVO_CacheControl  -648
#define LVO_AddIntServer  -168
#define LVO_RemIntServer  -174
#define LVO_Open          -30               /* dos.library */
#define LVO_Close         -36
#define LVO_Read          -42
#define LVO_Seek          -66
#define MODE_OLDFILE      1005
#define OFFSET_BEGINNING  -1
#define INTB_VERTB        5

#define MEMF_CHIP  (1UL << 1)
#define MEMF_CLEAR (1UL << 16)
#define MEMF_LARGEST (1UL << 17)

/* The system wants the library in a6, which the compiler may be using as the frame pointer (it does once main() is big
 * enough, whatever -fomit-frame-pointer says) without seeing that a call changes it: so a6 is put back after each. */
#define LIB_CALL "move.l %%a6,-(%%sp)\n\tmove.l %[base],%%a6\n\tjsr %c[lvo](%%a6)\n\tmove.l (%%sp)+,%%a6"

static inline u32 os_call(void *base, int lvo, u32 d0v, u32 d1v, void *a0v, void *a1v)
{
    register u32 d0 __asm("d0") = d0v;
    register u32 d1 __asm("d1") = d1v;
    register void *a0 __asm("a0") = a0v;
    register void *a1 __asm("a1") = a1v;
    __asm volatile (LIB_CALL
                    : "+r"(d0), "+r"(d1), "+r"(a0), "+r"(a1)
                    : [base] "r"(base), [lvo] "i"(lvo)
                    : "cc", "memory");
    return d0;
}

#define Forbid()             os_call(SysBase, LVO_Forbid, 0, 0, 0, 0)
#define Permit()             os_call(SysBase, LVO_Permit, 0, 0, 0, 0)
#define FindTask(n)          ((void *)os_call(SysBase, LVO_FindTask, 0, 0, 0, (void *)(n)))
#define AllocMem(sz, f)      ((void *)os_call(SysBase, LVO_AllocMem, (sz), (f), 0, 0))
#define AvailMem(f)          os_call(SysBase, LVO_AvailMem, (f), 0, 0, 0)
#define FreeMem(p, sz)       os_call(SysBase, LVO_FreeMem, (sz), 0, 0, (void *)(p))
#define GetMsg(port)         ((void *)os_call(SysBase, LVO_GetMsg, 0, 0, (void *)(port), 0))
#define ReplyMsg(m)          os_call(SysBase, LVO_ReplyMsg, 0, 0, 0, (void *)(m))
#define WaitPort(port)       os_call(SysBase, LVO_WaitPort, 0, 0, (void *)(port), 0)
#define OpenLibrary(n, v)    ((void *)os_call(SysBase, LVO_OpenLibrary, (v), 0, 0, (void *)(n)))
#define CloseLibrary(b)      os_call(SysBase, LVO_CloseLibrary, 0, 0, 0, (void *)(b))
#define LoadView(g, v)       os_call((g), LVO_LoadView, 0, 0, 0, (void *)(v))
#define WaitTOF(g)           os_call((g), LVO_WaitTOF, 0, 0, 0, 0)
#define WaitBlit(g)          os_call((g), LVO_WaitBlit, 0, 0, 0, 0)
#define OwnBlitter(g)        os_call((g), LVO_OwnBlitter, 0, 0, 0, 0)
#define DisownBlitter(g)     os_call((g), LVO_DisownBlitter, 0, 0, 0, 0)
#define CacheControl(b, m)   os_call(SysBase, LVO_CacheControl, (b), (m), 0, 0)  /* exec 37+ */

/* dos.library takes its arguments in d1-d3 */
static inline u32 dos_call(void *base, int lvo, u32 d1v, u32 d2v, u32 d3v)
{
    register u32 d0 __asm("d0") = (u32)base;
    register u32 d1 __asm("d1") = d1v;
    register u32 d2 __asm("d2") = d2v;
    register u32 d3 __asm("d3") = d3v;
    __asm volatile (LIB_CALL
                    : "+r"(d0), "+r"(d1), "+r"(d2), "+r"(d3)
                    : [base] "r"(d0), [lvo] "i"(lvo)
                    : "a0", "a1", "cc", "memory");
    return d0;
}
#define DosOpen(b, n, m)     dos_call((b), LVO_Open, (u32)(n), (m), 0)
#define DosClose(b, f)       dos_call((b), LVO_Close, (f), 0, 0)
#define DosSeek(b, f, at, m) dos_call((b), LVO_Seek, (f), (at), (u32)(m))
#define DosRead(b, f, p, n)  ((int)dos_call((b), LVO_Read, (f), (u32)(p), (n)))
#define OpenResource(n)      ((void *)os_call(SysBase, -498, 0, 0, 0, (void *)(n)))
#define AbleICR(r, m)        os_call((r), -18, (m), 0, 0, 0)     /* cia.resource */
#define SetICR(r, m)         os_call((r), -24, (m), 0, 0, 0)
#define AddIntServer(n, i)   os_call(SysBase, LVO_AddIntServer, (n), 0, 0, (void *)(i))
#define RemIntServer(n, i)   os_call(SysBase, LVO_RemIntServer, (n), 0, 0, (void *)(i))

/* structure offsets */
#define LIB_VERSION   20   /* Library->lib_Version */
#define GFX_ACTIVIEW  34   /* GfxBase->ActiView */
#define GFX_COPINIT   38   /* GfxBase->copinit  */
#define PR_MSGPORT    92   /* Process->pr_MsgPort */
#define PR_CLI        172  /* Process->pr_CLI */
#define PR_WINDOWPTR  184  /* Process->pr_WindowPtr: -1 = no "insert disk" requesters */

#endif
