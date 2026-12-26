	.text
| Vertical blank interrupt server, for while the OS is let back in to read a file (cutscenes.inc.c os_up; while a screen
| is built, blit_irq does its work). vb_tick plays the music, keeps our copper list on screen and moves the loading
| screen. Called with a1 = is_Data; d0/d1/a0/a1/a5/a6 are scratch.
	.globl	vb_server
vb_server:
	movem.l	%d2-%d7/%a2-%a4,-(%sp)
	jsr	vb_tick
	movem.l	(%sp)+,%d2-%d7/%a2-%a4
	moveq	#0,%d0
	rts

| u32 get_vbr(void): the 68010+ vector base (0 on a 68000), read in supervisor mode through exec Supervisor()
	.globl	get_vbr
get_vbr:
	movem.l	%a5-%a6,-(%sp)
	move.l	SysBase,%a6
	moveq	#0,%d0
	btst	#0,297(%a6)		| AttnFlags: AFB_68010
	beq.s	1f
	lea	2f(%pc),%a5
	jsr	-30(%a6)		| Supervisor
1:	movem.l	(%sp)+,%a5-%a6
	rts
2:	movec	%vbr,%d0
	rte

| Level 3 interrupt while the game runs (blit_queue.inc.c). The blitter has finished: start the next queued blit, a
| count of (register, value) word pairs, the last one BLTSIZE. Or it is the vertical blank, let through while a screen is
| built (music_bg). None of it may go on to the system's handler: that looks at INTREQ for itself, and would take a blit
| that finished since we looked, and the queue would wait for it for ever.
	.globl	blit_irq
blit_irq:
	btst	#6,0xdff01f		| INTREQR: BLIT
	beq.s	4f
	move.w	#0x0040,0xdff09c	| INTREQ: done with it (twice: a fast CPU can get here again before it lands)
	move.w	#0x0040,0xdff09c
	movem.l	%d0-%d1/%a0-%a1,-(%sp)
	move.l	bq_head,%a0
	cmp.l	bq_tail,%a0
	beq.s	3f
	lea	0xdff000,%a1
	move.w	(%a0)+,%d0
	subq.w	#1,%d0
1:	move.w	(%a0)+,%d1
	move.w	(%a0)+,(%a1,%d1.w)
	dbf	%d0,1b
	move.l	%a0,bq_head
	movem.l	(%sp)+,%d0-%d1/%a0-%a1
	rte
3:	clr.w	bq_busy
	movem.l	(%sp)+,%d0-%d1/%a0-%a1
	rte
4:	move.w	#0x0030,0xdff09c	| the vertical blank (and the copper's, which nobody asked for)
	move.w	#0x0030,0xdff09c
	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	jsr	vb_tick
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rte

| Level 6 interrupt while the game runs (mod.c): CIA-B's timers play the music. Anything else goes to the system's.
	.globl	mod_irq
mod_irq:
	movem.l	%d0-%d1/%a0-%a1,-(%sp)
	jsr	mod_irq_c
	tst.l	%d0
	movem.l	(%sp)+,%d0-%d1/%a0-%a1	| (movem leaves the flags alone)
	beq.s	1f
	tst.w	0xdff01e		| a read, so the INTREQ write has landed before the interrupt ends
	rte
1:	move.l	old_l6,-(%sp)
	rts

	.section .note.GNU-stack,"",%progbits
