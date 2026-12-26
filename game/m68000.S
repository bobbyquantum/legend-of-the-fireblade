| The 32-bit arithmetic gcc calls for: Ubuntu's m68k libgcc is built for the 68020. Arguments on the stack, result in d0.
	.text
	.globl	__mulsi3
__mulsi3:
	move.w	4(%sp),%d0		| a.hi
	beq.s	1f
	mulu	10(%sp),%d0		| a.hi * b.lo
1:	move.w	8(%sp),%d1		| b.hi
	beq.s	2f
	mulu	6(%sp),%d1		| b.hi * a.lo
	add.w	%d1,%d0
2:	swap	%d0
	clr.w	%d0
	move.w	6(%sp),%d1
	mulu	10(%sp),%d1
	add.l	%d1,%d0
	rts

	.globl	__udivsi3
__udivsi3:
	move.l	4(%sp),%d0
	move.l	8(%sp),%d1
	bsr	udivmod
	rts
	.globl	__umodsi3
__umodsi3:
	move.l	4(%sp),%d0
	move.l	8(%sp),%d1
	bsr	udivmod
	move.l	%d1,%d0
	rts

| d0 / d1 -> d0, remainder d1. Uses a0/a1 only besides.
udivmod:
	cmp.l	#0x10000,%d1
	bcc.s	2f
	move.l	%d0,%a0
	swap	%d0
	tst.w	%d0
	beq.s	1f			| a quotient of 16 bits, most often
	and.l	#0xffff,%d0
	divu	%d1,%d0			| high word: q.hi, r.hi
	move.w	%d0,%a1			| (sign-extends: only the low word is used)
	move.w	%a0,%d0			| r.hi : a.lo
	divu	%d1,%d0
	moveq	#0,%d1
	swap	%d0
	move.w	%d0,%d1			| the remainder
	move.w	%a1,%d0
	swap	%d0
	rts
1:	move.l	%a0,%d0
	divu	%d1,%d0
	moveq	#0,%d1
	swap	%d0
	move.w	%d0,%d1
	clr.w	%d0
	swap	%d0
	rts
2:	movem.l	%d2-%d3,-(%sp)		| a divisor over 16 bits: bit by bit, the quotient is under 65536
	move.l	%d1,%d2
	move.l	%d0,%d1
	clr.w	%d1
	swap	%d1			| the remainder starts with the dividend's top 16 bits
	swap	%d0
	clr.w	%d0			| the other 16 come in one at a time, quotient bits behind them
	moveq	#15,%d3
3:	add.l	%d0,%d0
	addx.l	%d1,%d1
	cmp.l	%d2,%d1
	bcs.s	4f
	sub.l	%d2,%d1
	addq.w	#1,%d0
4:	dbf	%d3,3b
	and.l	#0xffff,%d0
	movem.l	(%sp)+,%d2-%d3
	rts

	.globl	__divsi3
__divsi3:
	move.l	4(%sp),%d0
	move.l	8(%sp),%d1
	bpl.s	1f
	neg.l	%d1
	tst.l	%d0
	bpl.s	3f
	neg.l	%d0
	bra	udivmod
1:	tst.l	%d0
	bpl	udivmod
2:	neg.l	%d0
3:	bsr	udivmod
	neg.l	%d0
	rts

	.globl	__modsi3
__modsi3:
	move.l	4(%sp),%d0
	move.l	8(%sp),%d1
	bpl.s	1f
	neg.l	%d1
1:	tst.l	%d0
	bpl.s	2f
	neg.l	%d0
	bsr	udivmod
	move.l	%d1,%d0
	neg.l	%d0
	rts
2:	bsr	udivmod
	move.l	%d1,%d0
	rts
	.section .note.GNU-stack,"",%progbits
