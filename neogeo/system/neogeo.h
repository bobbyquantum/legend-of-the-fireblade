/* The Neo Geo's registers, and the system's variables a cartridge shares with the system ROM. */
#ifndef NEOGEO_H
#define NEOGEO_H
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define REG8(a)  (*(volatile u8 *)(a))
#define REG16(a) (*(volatile u16 *)(a))
#define REG32(a) (*(volatile u32 *)(a))

#define P1CNT      REG8(0x300000)           /* D C B A right left down up, 0 = pressed */
#define DIPSW      REG8(0x300001)           /* the switches on the board, 0 = on; written: the watchdog */
#define SYSTYPE    REG8(0x300081)           /* bit 7: the test button, 0 = pressed */
#define SOUND      REG8(0x320000)
#define STATUS_A   REG8(0x320001)           /* coin 1, coin 2, service, 0 = in */
#define P2CNT      REG8(0x340000)
#define STATUS_B   REG8(0x380000)           /* start 1, select 1, start 2, select 2 (0 = pressed); bit 7: an arcade board */
#define COIN1_OPEN REG8(0x380065)           /* written: the slot takes coins (a machine starts with them shut) */
#define COIN2_OPEN REG8(0x380067)
#define SWPBIOS    REG8(0x3A0003)
#define SWPROM     REG8(0x3A0013)
#define NOSHADOW   REG8(0x3A0001)
#define SHADOW     REG8(0x3A0011)
#define BRDFIX     REG8(0x3A000B)           /* the system's letters and sound program, */
#define CRTFIX     REG8(0x3A001B)           /* or the cartridge's */
#define SRAMLOCK   REG8(0x3A000D)
#define SRAMUNLOCK REG8(0x3A001D)
#define PALBANK1   REG8(0x3A000F)
#define PALBANK0   REG8(0x3A001F)
#define PALETTE    ((volatile u16 *)0x400000)
#define VRAMADDR   REG16(0x3C0000)
#define VRAMRW     REG16(0x3C0002)
#define VRAMMOD    REG16(0x3C0004)
#define LSPCMODE   REG16(0x3C0006)
#define IRQACK     REG16(0x3C000C)
#define SCB2 0x8000
#define SCB3 0x8200
#define SCB4 0x8400
#define FIXMAP 0x7000
#define NUM_SPRITES 381                     /* 0 is not used */

/* the system's variables, in the last 3 KB of the work RAM */
#define BIOS_SYSTEM_MODE  REG8(0x10FD80)    /* 0: the system has the machine, 0x80: the game */
#define BIOS_MVS_FLAG     REG8(0x10FD82)
#define BIOS_COUNTRY      REG8(0x10FD83)
#define BIOS_GAME_DIP     ((volatile u8 *)0x10FD84)     /* two times, two counts, then ten choices */
#define BIOS_P1           ((volatile u8 *)0x10FD94)     /* status, previous, current, change, repeat, timer */
#define BIOS_P2           ((volatile u8 *)0x10FD9A)
#define BIOS_P1CURRENT    REG8(0x10FD96)
#define BIOS_P1CHANGE     REG8(0x10FD97)
#define BIOS_P1REPEAT     REG8(0x10FD98)
#define BIOS_P2CURRENT    REG8(0x10FD9C)
#define BIOS_P2CHANGE     REG8(0x10FD9D)
#define BIOS_STATCURNT    REG8(0x10FDAC)    /* start 1, select 1, start 2, select 2 */
#define BIOS_STATCHANGE   REG8(0x10FDAD)
#define BIOS_USER_REQUEST REG8(0x10FDAE)    /* 0: set the backup block up, 2: show the game off, 3: the title */
#define BIOS_USER_MODE    REG8(0x10FDAF)    /* 0: setting up, 1: showing off, 2: a game is on */
#define BIOS_CREDIT_DEC   ((volatile u8 *)0x10FDB0)
#define BIOS_START_FLAG   REG8(0x10FDB4)    /* players starting; cleared by the game if it can't have them */
#define CREDITS_P1        REG8(0xD00034)    /* decimal */
#endif
