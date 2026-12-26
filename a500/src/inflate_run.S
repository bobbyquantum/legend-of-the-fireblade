| void inflate_run(void): the codes of a DEFLATE block, up to its end code. `inf` is inflate500.c's.
| d7 = the next bits, first one lowest; d6 = how many there are, less 16 (never below 0 when a code is looked up)
| a0 = input (even), a1 = output, a2 = literal and length table, a3 = distance table, a6 = bases and extra bits
	.equ	IP,0
	.equ	OUT,4
	.equ	BUF,8
	.equ	CNT,12
	.equ	LIT,16
	.equ	HUFF,1024+32+640	| sizeof(Huff)
	.equ	DIST,LIT+HUFF
	.equ	COUNT,1024+2		| count[1]
	.equ	SYM,1024+32
	.equ	DTAB,32*8

	.macro	refill			| if fewer than 16 bits are left: the next word (the stream is low byte first)
	bpl.s	9f
	moveq	#0,%d0
	move.w	(%a0)+,%d0
	ror.w	#8,%d0
	add.w	#16,%d6
	lsl.l	%d6,%d0
	or.l	%d0,%d7
9:
	.endm

	.text
	.globl	inflate_run
inflate_run:
	movem.l	%d2-%d7/%a2-%a6,-(%sp)
	lea	inf,%a5
	move.l	(%a5),%a0
	move.l	OUT(%a5),%a1
	move.l	BUF(%a5),%d7
	move.l	CNT(%a5),%d6
	lea	LIT(%a5),%a2
	lea	DIST(%a5),%a3
	lea	tables(%pc),%a6
	move.w	#0x1ff,%d5
	move.l	%a0,%d0
	btst	#0,%d0
	beq.s	1f
	moveq	#0,%d0
	move.b	(%a0)+,%d0
	lsl.l	%d6,%d0
	or.l	%d0,%d7
	addq.w	#8,%d6
1:	sub.w	#16,%d6
	bra.s	first

next:	move.w	%d7,%d0
	and.w	%d5,%d0
	add.w	%d0,%d0
	move.b	1(%a2,%d0.w),%d1
	ble.s	other
	move.b	(%a2,%d0.w),(%a1)+	| a literal
	lsr.l	%d1,%d7
	sub.b	%d1,%d6
	bpl.s	next
first:	refill
	bra.s	next

other:	beq.w	longlit
	moveq	#0,%d2
	move.b	(%a2,%d0.w),%d2
	lsr.l	%d1,%d7			| (by its low six bits)
	and.b	#15,%d1
	sub.b	%d1,%d6
length:	refill
	lsl.w	#3,%d2
	beq.w	done
	move.w	(%a6,%d2.w),%d3
	move.w	2(%a6,%d2.w),%d1
	beq.s	1f
	move.w	%d7,%d0
	and.w	4(%a6,%d2.w),%d0
	add.w	%d0,%d3
	lsr.l	%d1,%d7
	sub.b	%d1,%d6
	refill
1:	move.w	%d7,%d0
	and.w	%d5,%d0
	add.w	%d0,%d0
	move.b	1(%a3,%d0.w),%d1
	beq.w	longdist
	moveq	#0,%d2
	move.b	(%a3,%d0.w),%d2
	lsr.l	%d1,%d7
	sub.b	%d1,%d6
dist:	refill
	lsl.w	#3,%d2
	add.w	#DTAB,%d2
	moveq	#0,%d4
	move.w	(%a6,%d2.w),%d4
	move.w	2(%a6,%d2.w),%d1
	beq.s	2f
	move.w	%d7,%d0
	and.w	4(%a6,%d2.w),%d0
	add.w	%d0,%d4
	lsr.l	%d1,%d7
	sub.b	%d1,%d6
	refill
2:	move.l	%a1,%a4
	sub.l	%d4,%a4
	move.w	%d3,%d0			| length: whole sixteens, and into the row of moves for the rest
	neg.w	%d0
	and.w	#15,%d0
	add.w	%d0,%d0
	add.w	#15,%d3
	lsr.w	#4,%d3
	subq.w	#1,%d3
	jmp	3f(%pc,%d0.w)
3:	.rept	16
	move.b	(%a4)+,(%a1)+
	.endr
	dbf	%d3,3b
	bra.w	next

longlit:
	move.l	%a2,%a4
	bsr.s	walk
	cmp.w	#256,%d0
	bcc.s	1f
	move.b	%d0,(%a1)+
	tst.b	%d6
	bra.w	first
1:	move.w	%d0,%d2
	sub.w	#256,%d2
	tst.b	%d6
	bra.w	length
longdist:
	move.l	%a3,%a4
	move.w	%d3,-(%sp)
	bsr.s	walk
	move.w	(%sp)+,%d3
	move.w	%d0,%d2
	tst.b	%d6
	bra.w	dist

| a code longer than 9 bits, bit by bit: its symbol in d0 (a4 = the Huff)
walk:	move.l	%a4,-(%sp)
	moveq	#0,%d1			| code
	moveq	#0,%d2			| the first code of this length
	moveq	#0,%d4			| and its symbol's place
	add.w	#COUNT,%a4
1:	subq.b	#1,%d6
	lsr.l	#1,%d7
	addx.w	%d1,%d1
	move.w	(%a4)+,%d3
	move.w	%d1,%d0
	sub.w	%d2,%d0
	cmp.w	%d3,%d0
	bcs.s	2f
	add.w	%d3,%d4
	add.w	%d3,%d2
	add.w	%d2,%d2
	bra.s	1b
2:	add.w	%d4,%d0
	add.w	%d0,%d0
	move.l	(%sp)+,%a4
	add.w	%d0,%a4
	move.w	SYM(%a4),%d0
	rts

done:	add.b	#16,%d6
	ext.w	%d6
	ext.l	%d6
	move.l	%a0,(%a5)
	move.l	%a1,OUT(%a5)
	move.l	%d7,BUF(%a5)
	move.l	%d6,CNT(%a5)
	movem.l	(%sp)+,%d2-%d7/%a2-%a6
	rts

	.macro	entry base,ext
	.word	\base,\ext,(1<<\ext)-1,0
	.endm
	.even
tables:	entry	0,0
	.irp	b,3,4,5,6,7,8,9,10
	entry	\b,0
	.endr
	.irp	b,11,13,15,17
	entry	\b,1
	.endr
	.irp	b,19,23,27,31
	entry	\b,2
	.endr
	.irp	b,35,43,51,59
	entry	\b,3
	.endr
	.irp	b,67,83,99,115
	entry	\b,4
	.endr
	.irp	b,131,163,195,227
	entry	\b,5
	.endr
	entry	258,0
	entry	0,0
	entry	0,0
	entry	1,0
	entry	2,0
	entry	3,0
	entry	4,0
	.set	n,1
	.set	at,5
	.rept	13
	entry	at,n
	entry	at+(1<<n),n
	.set	at,at+(2<<n)
	.set	n,n+1
	.endr
	.section .note.GNU-stack,"",%progbits
