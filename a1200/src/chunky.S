| void chunky4_planes(const u8 *in, u8 *out, int n, int plane, int next)
| 16 pixels (8 bytes, the left one in the high half of each) to a word for each of 4 planes, plane bytes apart: n times, from
| out on, next bytes from one to the next. In place too (out = in, plane 2, next 8).

| swaps the bits of \x at the mask in d6 with those \shift (a register) above them; d7 scratch
	.macro	CROSS	shift, x
	move.l	\x,%d7
	lsr.l	%d\shift,%d7
	eor.l	\x,%d7
	and.l	%d6,%d7
	eor.l	%d7,\x
	lsl.l	%d\shift,%d7
	eor.l	%d7,\x
	.endm

	.text
	.globl	chunky4_planes
chunky4_planes:
	movem.l	%d2-%d7/%a2-%a4,-(%sp)
	movem.l	40(%sp),%a0-%a4
	moveq	#14,%d2
	moveq	#7,%d3
	moveq	#2,%d4
	moveq	#1,%d5
	bra	2f
1:	move.l	(%a0)+,%d0
	move.l	(%a0)+,%d1
	move.l	#0x0000cccc,%d6
	CROSS	2, %d0
	CROSS	2, %d1
	move.l	#0x00aa00aa,%d6
	CROSS	3, %d0
	CROSS	3, %d1
	move.l	#0x0c0c0c0c,%d6
	CROSS	4, %d0
	CROSS	4, %d1
	move.l	#0x22222222,%d6
	CROSS	5, %d0
	CROSS	5, %d1
	move.l	#0x00ff00ff,%d6			| d0, d1: a byte a plane, 3 first
	move.l	%d1,%d7
	and.l	%d6,%d7				| planes 2 and 0 of the right half
	eor.l	%d7,%d1
	lsr.l	#8,%d1				| 3 and 1
	and.l	%d0,%d6
	eor.l	%d6,%d0
	or.l	%d0,%d1				| 3 and 1, both halves
	lsl.l	#8,%d6
	or.l	%d6,%d7				| 2 and 0
	move.l	%a1,%d0
	move.w	%d7,(%a1)
	add.l	%a3,%a1
	move.w	%d1,(%a1)
	add.l	%a3,%a1
	swap	%d7
	swap	%d1
	move.w	%d7,(%a1)
	move.w	%d1,(%a1,%a3.l)
	move.l	%d0,%a1
	add.l	%a4,%a1
2:	subq.l	#1,%a2
	move.l	%a2,%d0
	bpl	1b
	movem.l	(%sp)+,%d2-%d7/%a2-%a4
	rts
	.section .note.GNU-stack,"",%progbits
