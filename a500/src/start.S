| The game's first code, called by the boot loader in supervisor mode with interrupts off; and the parts that have to be
| fast on a 7 MHz 68000.
	.section .text.start,"ax"
	.globl	_start
_start:
	move.w	#0x2700,%sr
	move.l	0x100.w,%sp		| BootInfo.chip_top: the stack
	lea	stray(%pc),%a0		| every exception and interrupt nobody handles: ignored, or shown
	lea	0x8.w,%a1
	moveq	#(0xc0-8)/4-1,%d0
1:	move.l	%a0,(%a1)+
	dbf	%d0,1b
	lea	quiet(%pc),%a0
	move.l	%a0,0x60.w
	move.l	%a0,0x64.w
	move.l	%a0,0x68.w
	move.l	%a0,0x70.w
	move.l	%a0,0x74.w
	move.l	%a0,0x78.w
	move.l	%a0,0x7c.w
	move.l	#level3,0x6c.w
	jsr	main
2:	bra.s	2b

quiet:	move.w	#0x7f8f,0xdff09c	| not level 3's
	rte
stray:	move.w	#0x2700,%sr		| a crash: red and yellow bars (test builds say where, crash_pc)
	move.l	2(%sp),crash_pc
	move.w	(%sp),crash_pc+4
	jsr	crashed
3:	move.w	#0xf00,0xdff180
	move.w	#0xff0,0xdff180
	bra.s	3b

| Level 3: the blitter has finished (start the next queued blit), or the vertical blank
	.globl	level3
level3:
	btst	#6,0xdff01f
	beq.s	4f
	movem.l	%d0/%a0-%a1,-(%sp)
	lea	0xdff000,%a1
	move.w	#0x0040,0x9c(%a1)
	move.l	bq_head,%a0
	cmp.l	bq_tail,%a0
	beq.s	3f
	bsr.s	blit_go
	move.l	%a0,bq_head
	movem.l	(%sp)+,%d0/%a0-%a1
	btst	#5,0xdff01f
	bne.s	4f
	rte
3:	clr.w	bq_busy
	movem.l	(%sp)+,%d0/%a0-%a1
	btst	#5,0xdff01f
	bne.s	4f
	rte
4:	btst	#5,0xdff01f
	beq.s	5f
	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	move.w	#0x0020,0xdff09c
	jsr	vblank
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rte
5:	move.w	#0x0010,0xdff09c	| (the copper's: not used)
	rte

| Level 6: the music's timers (CIA-B, mod.c; mod_irq_on puts this in place)
	.globl	mod_irq
mod_irq:
	movem.l	%d0-%d1/%a0-%a1,-(%sp)
	jsr	mod_irq_c
	movem.l	(%sp)+,%d0-%d1/%a0-%a1
	move.w	#0x2000,0xdff09c
	tst.w	0xdff01e		| a read, so the INTREQ write has landed before the interrupt ends
	rte

	.globl	get_vbr
get_vbr:
	moveq	#0,%d0			| (a 68000's vectors don't move)
	rts

| The queued blit at a0 into the blitter (a1 = custom); a0 moves on to the next. Layout: blit_queue.inc.c Blit.
blit_go:
	move.l	(%a0)+,0x40(%a1)	| BLTCON0, 1
	move.l	(%a0)+,0x44(%a1)	| first and last word masks
	move.l	(%a0)+,0x48(%a1)	| C
	move.l	(%a0)+,0x4c(%a1)	| B
	move.l	(%a0)+,0x50(%a1)	| A
	move.l	(%a0)+,0x54(%a1)	| D
	move.l	(%a0)+,0x60(%a1)	| modulos C, B
	move.l	(%a0)+,0x64(%a1)	| A, D
	move.w	(%a0)+,0x58(%a1)	| size: go
	rts

| void blit_start(void): the queue's first blit, from the main program (level 3 off or the blitter known to be idle)
	.globl	blit_start
blit_start:
	move.l	bq_head,%a0
	lea	0xdff000,%a1
	bsr.s	blit_go
	move.l	%a0,bq_head
	rts

| void tile_draw(const u16 *src, u8 *dst): 16 lines of 3 planes, a word each, planes 44 bytes apart
	.globl	tile_draw
tile_draw:
	move.l	4(%sp),%a0
	move.l	8(%sp),%a1
	.set	o,0
	.rept	48
	move.w	(%a0)+,o(%a1)
	.set	o,o+44
	.endr
	rts

| void tile_clear(u8 *dst)
	.globl	tile_clear
tile_clear:
	move.l	4(%sp),%a1
	moveq	#0,%d0
	.set	o,0
	.rept	48
	move.w	%d0,o(%a1)
	.set	o,o+44
	.endr
	rts

| void copy_fast(const void *src, void *dst, u32 bytes): even addresses, a multiple of 4 bytes
	.globl	copy_fast
copy_fast:
	move.l	4(%sp),%a0
	move.l	8(%sp),%a1
	move.l	12(%sp),%d0
	movem.l	%d2-%d7/%a2-%a6,-(%sp)
	bra.s	2f
1:	movem.l	(%a0)+,%d1-%d7/%a2-%a4	| 40 bytes
	movem.l	%d1-%d7/%a2-%a4,(%a1)
	lea	40(%a1),%a1
2:	sub.l	#40,%d0
	bpl.s	1b
	add.w	#40,%d0
	lsr.w	#2,%d0
	bra.s	4f
3:	move.l	(%a0)+,(%a1)+
4:	dbf	%d0,3b
	movem.l	(%sp)+,%d2-%d7/%a2-%a6
	rts

| void reverse_words(const u16 *src, u16 *dst, u32 words, const u8 *bit_rev): every word's 16 bits the other way round
	.globl	reverse_words
reverse_words:
	movem.l	%d2-%d3/%a2,-(%sp)
	movem.l	16(%sp),%a0-%a1
	move.l	24(%sp),%d3
	move.l	28(%sp),%a2
	moveq	#0,%d0
	moveq	#0,%d1
	bra.s	2f
1:	move.b	(%a0)+,%d0
	move.b	(%a0)+,%d1
	move.b	(%a2,%d1.w),(%a1)+
	move.b	(%a2,%d0.w),(%a1)+
2:	subq.l	#1,%d3
	bpl.s	1b
	movem.l	(%sp)+,%d2-%d3/%a2
	rts

| void chunky3(const u8 *src, u16 *dst, u32 groups, int row, const u32 *tab): groups of 8 bytes (16 pixels, two a byte)
| into a word for each of 3 planes, `row` bytes apart; dst moves on a word a group. tab: 256 longs, a byte's two pixels'
| bits of plane 0 in bits 16-17, plane 1 in 0-1, then 256 words, plane 2.
	.globl	chunky3
chunky3:
	movem.l	%d2-%d7/%a2-%a4,-(%sp)
	movem.l	40(%sp),%a0-%a1
	move.l	48(%sp),%d7
	move.l	52(%sp),%d6
	move.l	56(%sp),%a2
	lea	1024(%a2),%a3
	bra.w	2f
1:	moveq	#0,%d2			| planes 0 (high), 1
	moveq	#0,%d3			| plane 2
	.rept	8
	moveq	#0,%d0
	move.b	(%a0)+,%d0
	add.w	%d0,%d0
	add.w	%d3,%d3
	add.w	%d3,%d3
	or.w	(%a3,%d0.w),%d3
	add.w	%d0,%d0
	add.l	%d2,%d2
	add.l	%d2,%d2
	or.l	(%a2,%d0.w),%d2
	.endr
	move.l	%a1,%a4
	add.l	%d6,%a4
	move.w	%d2,(%a4)
	add.l	%d6,%a4
	move.w	%d3,(%a4)
	swap	%d2
	move.w	%d2,(%a1)+
2:	subq.l	#1,%d7
	bpl.w	1b
	movem.l	(%sp)+,%d2-%d7/%a2-%a4
	rts

| void chunky6(const u8 *src, u8 *dst, u32 groups, const u32 *tab): groups of 8 pixels, a byte each (its value times 4),
| into a byte for each of 6 planes, 40 bytes apart. tab: 64 longs, a value's planes 0-3 in their bytes' lowest bits, then
| 64 longs, planes 4 and 5 in bits 8 and 0.
	.globl	chunky6
chunky6:
	movem.l	%d2-%d5/%a2-%a3,-(%sp)
	movem.l	28(%sp),%a0-%a1
	move.l	36(%sp),%d5
	move.l	40(%sp),%a2
	lea	256+2(%a2),%a3
	moveq	#0,%d0
	bra	2f
1:	moveq	#0,%d2
	moveq	#0,%d3
	.rept	8
	move.b	(%a0)+,%d0
	add.l	%d2,%d2
	add.w	%d3,%d3
	or.l	(%a2,%d0.w),%d2
	or.w	(%a3,%d0.w),%d3
	.endr
	move.b	%d2,120(%a1)
	move.b	%d3,200(%a1)
	lsr.w	#8,%d2
	lsr.w	#8,%d3
	move.b	%d2,80(%a1)
	move.b	%d3,160(%a1)
	swap	%d2
	move.b	%d2,40(%a1)
	lsr.w	#8,%d2
	move.b	%d2,(%a1)+
2:	subq.l	#1,%d5
	bpl	1b
	movem.l	(%sp)+,%d2-%d5/%a2-%a3
	rts
	.section .note.GNU-stack,"",%progbits
