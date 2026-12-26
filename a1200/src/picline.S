| A line of a picture to the 256-colour screen: picshow.c's pic_line by hand, 4 pixels at a time.
| pic_line(in, out, w, s, dither)
	.set	ROW, 384			| PIC_ROW
	.set	OUT, 44				| PICSHOW_ROW

| a cell not met before
	.macro	LOOK	cell
	move.w	\cell,%a5
	bsr	look
	.endm

	.macro	PLANE	n, reg
	move.b	\reg,\n*OUT(%a2)
	.endm

| 4 pixels to colours in d5, from a0 on with the dither at \d(a3)
	.macro	FOUR	d
	move.l	12*ROW(%a0),%d1			| (PIC_PLANE)
	move.l	24*ROW(%a0),%d2
	move.l	(%a0)+,%d0
	add.l	\d(%a3),%d0
	add.l	\d+8(%a3),%d1
	add.l	\d+16(%a3),%d2
	and.l	%d7,%d0
	and.l	%d7,%d1
	and.l	%d7,%d2
	move.l	%d1,%d3				| bytes yyyyybbb and bbrrrrr0
	lsr.l	#5,%d3
	and.l	#0x07070707,%d3
	or.l	%d3,%d0
	lsl.l	#3,%d1
	and.l	#0xc0c0c0c0,%d1
	lsr.l	#2,%d2
	or.l	%d2,%d1
	move.l	#0x00ff00ff,%d3			| words of one of each: pixels 0 and 2, and 1 and 3
	move.l	%d1,%d4
	and.l	%d3,%d4
	eor.l	%d4,%d1
	lsr.l	#8,%d1
	move.l	%d0,%d2
	and.l	%d3,%d2
	eor.l	%d2,%d0
	or.l	%d0,%d1
	lsl.l	#8,%d2
	or.l	%d2,%d4
	lsr.l	#1,%d1
	lsr.l	#1,%d4
	swap	%d1
	swap	%d4
	move.b	(%a1,%d1.w),%d5
	bne.s	81f
	LOOK	%d1
81:	lsl.w	#8,%d5
	move.b	(%a1,%d4.w),%d5
	bne.s	82f
	LOOK	%d4
82:	swap	%d5
	swap	%d1
	swap	%d4
	move.b	(%a1,%d1.w),%d5
	bne.s	83f
	LOOK	%d1
83:	lsl.w	#8,%d5
	move.b	(%a1,%d4.w),%d5
	bne.s	84f
	LOOK	%d4
84:
	.endm

	.text
	.globl	pic_line
pic_line:
	movem.l	%d2-%d7/%a2-%a5,-(%sp)
	move.l	44(%sp),%a0
	move.l	48(%sp),%a2
	move.l	52(%sp),%d6
	move.l	56(%sp),%a4
	move.l	60(%sp),%a3
	move.l	(%a4),%a1
	move.l	#0xf8f8f8f8,%d7
	lsr.w	#3,%d6
	subq.w	#1,%d6
1:	FOUR	0
	move.l	%d5,-(%sp)
	FOUR	4
	move.l	(%sp)+,%d0			| d0, d5: 8 pixels -> 8 planes' bytes
	move.l	%d5,%d1
	lsr.l	#4,%d1
	eor.l	%d0,%d1
	and.l	#0x0f0f0f0f,%d1
	eor.l	%d1,%d0
	lsl.l	#4,%d1
	eor.l	%d1,%d5
	moveq	#14,%d3
	move.l	%d0,%d1
	lsr.l	%d3,%d1
	eor.l	%d0,%d1
	and.l	#0x0000cccc,%d1
	eor.l	%d1,%d0
	lsl.l	%d3,%d1
	eor.l	%d1,%d0
	move.l	%d5,%d1
	lsr.l	%d3,%d1
	eor.l	%d5,%d1
	and.l	#0x0000cccc,%d1
	eor.l	%d1,%d5
	lsl.l	%d3,%d1
	eor.l	%d1,%d5
	move.l	%d0,%d1
	lsr.l	#7,%d1
	eor.l	%d0,%d1
	and.l	#0x00aa00aa,%d1
	eor.l	%d1,%d0
	lsl.l	#7,%d1
	eor.l	%d1,%d0
	move.l	%d5,%d1
	lsr.l	#7,%d1
	eor.l	%d5,%d1
	and.l	#0x00aa00aa,%d1
	eor.l	%d1,%d5
	lsl.l	#7,%d1
	eor.l	%d1,%d5
	PLANE	4, %d0
	PLANE	0, %d5
	lsr.w	#8,%d0
	lsr.w	#8,%d5
	PLANE	5, %d0
	PLANE	1, %d5
	swap	%d0
	swap	%d5
	PLANE	6, %d0
	PLANE	2, %d5
	lsr.w	#8,%d0
	lsr.w	#8,%d5
	PLANE	7, %d0
	PLANE	3, %d5
	addq.l	#1,%a2
	dbf	%d6,1b
	movem.l	(%sp)+,%d2-%d7/%a2-%a5
	rts

| pic_nearest by hand: the colour nearest cell a5 to its place in the table a1 and to d5. a4 the PicShow; the rest kept
	.set	S_PAL, 48
	.set	S_COLOURS, 12
	.set	S_FROM, 16
	.macro	SEARCH	way, past
91:	cmp.l	%a1,%a0
	\past	93f
	move.b	(%a0),%d0
	move.w	(%a2,%d0.w*2),%d1		| (squares, from a table that has 0 where the cell's own value is)
	add.w	%d1,%d1
	cmp.w	%d2,%d1
	bcc.s	93f
	move.b	1(%a0),%d0
	add.w	(%a3,%d0.w*2),%d1
	cmp.w	%d2,%d1
	bcc.s	92f
	move.b	2(%a0),%d0
	add.w	(%a6,%d0.w*2),%d1
	cmp.w	%d2,%d1
	bcc.s	92f
	move.w	%d1,%d2
	move.l	%a0,%d3
92:	add.w	#\way,%a0
	bra.s	91b
93:
	.endm
look:	movem.l	%d0-%d4/%a0-%a3/%a6,-(%sp)
	move.w	%a5,%d0
	lea	squares+510,%a6
	move.w	#0x1f0,%d1
	move.w	%d0,%d2
	lsr.w	#6,%d2
	and.w	%d1,%d2				| Y x 2
	move.l	%a6,%a2
	sub.w	%d2,%a2
	lsr.w	#4,%d2
	moveq	#0,%d4
	move.b	(S_FROM,%a4,%d2.w),%d4
	move.w	%d0,%d2
	lsr.w	#1,%d2
	and.w	%d1,%d2
	move.l	%a6,%a3
	sub.w	%d2,%a3
	lsl.w	#4,%d0
	and.w	%d1,%d0
	sub.w	%d0,%a6
	lea	S_PAL(%a4),%a0
	add.w	%d4,%a0
	add.w	%d4,%d4
	add.w	%d4,%a0
	move.l	%a0,%d4
	lea	S_PAL(%a4),%a1
	move.l	S_COLOURS(%a4),%d0
	add.l	%d0,%a1
	add.l	%d0,%d0
	add.l	%d0,%a1
	moveq	#-1,%d2
	moveq	#0,%d0
	SEARCH	3, bcc.s
	move.l	%d4,%a0
	subq.l	#3,%a0
	lea	S_PAL(%a4),%a1
	SEARCH	-3, bcs.s
	sub.l	%a1,%d3
	divu.w	#3,%d3
	addq.w	#1,%d3
	move.b	%d3,%d5
	movem.l	(%sp)+,%d0-%d4/%a0-%a3/%a6
	move.b	%d5,(%a1,%a5.w)
	rts
squares:				| of -255 .. 255, and no more than 16000
	.set	i, -255
	.rept	511
	.if	i*i > 16000
	.word	16000
	.else
	.word	i*i
	.endif
	.set	i, i+1
	.endr
	.section .note.GNU-stack,"",%progbits
