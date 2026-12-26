| Smoothing the edges between quiet blocks (pic.c says what it does). Four pixels are changed at once by one 32-bit add: the
| pixels are 7 .. 241 and change by 7 at the most, so each byte's sum is right even though the changes have signs.
	.set	ROW, 384			| (PIC_ROW)
	.set	QUIET, 1			| (PIC_QUIET)
	.set	FAR, 12				| (PIC_SMOOTH)

	.text
	.even
	.globl	pic_smooth_across, pic_smooth_down

| void pic_smooth_across(u8 *at, const u8 *many, int edges)
pic_smooth_across:
	movem.l	%d2-%d3/%a2-%a3,-(%sp)
	movem.l	20(%sp),%a0-%a1
	move.l	28(%sp),%d3
	lea	across+FAR*8(%pc),%a2
	moveq	#QUIET,%d2
	bra	9f
1:	cmp.b	(%a1),%d2
	bcs	8f
	cmp.b	3(%a1),%d2
	bcs	8f
	.set	i, 0
	.rept	8
	moveq	#0,%d0
	move.b	i*ROW(%a0),%d0
	moveq	#0,%d1
	move.b	i*ROW-1(%a0),%d1
	sub.l	%d1,%d0
	moveq	#FAR,%d1
	add.l	%d0,%d1
	cmp.l	#2*FAR,%d1
	bhi.s	2f
	lea	(%a2,%d0.l*8),%a3
	move.l	(%a3)+,%d0
	add.l	%d0,i*ROW-4(%a0)
	move.l	(%a3),%d0
	sub.l	%d0,i*ROW(%a0)
2:
	.set	i, i+1
	.endr
8:	addq.l	#8,%a0
	addq.l	#3,%a1
9:	dbra	%d3,1b
	movem.l	(%sp)+,%d2-%d3/%a2-%a3
	rts

| void pic_smooth_down(u8 *at, const u8 *many, const u8 *above, int blocks)
pic_smooth_down:
	movem.l	%d2-%d7/%a2-%a5,-(%sp)
	movem.l	44(%sp),%a0-%a2
	move.l	56(%sp),%d7
	lea	down+FAR*16(%pc),%a3
	bra	9f
1:	cmp.b	#QUIET,(%a1)
	bhi	8f
	cmp.b	#QUIET,(%a2)
	bhi	8f
	.set	i, 0
	.rept	2				| four pixels across at a time
	moveq	#0,%d2				| what the lines 4, 3, 2 and 1 from the edge change by
	moveq	#0,%d3
	moveq	#0,%d4
	moveq	#0,%d5
	.set	j, 0
	.rept	4
	.if	j
	lsl.l	#8,%d2
	lsl.l	#8,%d3
	lsl.l	#8,%d4
	lsl.l	#8,%d5
	.endif
	moveq	#0,%d0
	move.b	i+j(%a0),%d0
	moveq	#0,%d1
	move.b	i+j-ROW(%a0),%d1
	sub.l	%d1,%d0
	moveq	#FAR,%d1
	add.l	%d0,%d1
	cmp.l	#2*FAR,%d1
	bhi.s	2f
	lsl.l	#4,%d0
	lea	(%a3,%d0.l),%a4
	add.l	(%a4)+,%d2
	add.l	(%a4)+,%d3
	add.l	(%a4)+,%d4
	add.l	(%a4),%d5
2:
	.set	j, j+1
	.endr
	add.l	%d2,i-4*ROW(%a0)
	add.l	%d3,i-3*ROW(%a0)
	add.l	%d4,i-2*ROW(%a0)
	add.l	%d5,i-ROW(%a0)
	sub.l	%d5,i(%a0)
	sub.l	%d4,i+ROW(%a0)
	sub.l	%d3,i+2*ROW(%a0)
	sub.l	%d2,i+3*ROW(%a0)
	.set	i, i+4
	.endr
8:	addq.l	#8,%a0
	addq.l	#3,%a1
	addq.l	#3,%a2
9:	dbra	%d7,1b
	movem.l	(%sp)+,%d2-%d7/%a2-%a5
	rts

| for a step of -FAR .. FAR: the changes (step x 1, 3, 5, 7 sixteenths, rounded)
	.set	d, 0
	.macro	SETP				| (gas shifts and divides only positive numbers the same everywhere)
	.set	p1, (d+8+256)/16-16
	.set	p3, (d*3+8+256)/16-16
	.set	p5, (d*5+8+256)/16-16
	.set	p7, (d*7+8+256)/16-16
	.endm
	.balign	4
across:	.set	d, -FAR
	.rept	2*FAR+1
	SETP
	.long	(p1<<24)+(p3<<16)+(p5<<8)+p7, (p7<<24)+(p5<<16)+(p3<<8)+p1
	.set	d, d+1
	.endr
down:	.set	d, -FAR
	.rept	2*FAR+1
	SETP
	.long	p1, p3, p5, p7
	.set	d, d+1
	.endr
	.section .note.GNU-stack,"",@progbits
