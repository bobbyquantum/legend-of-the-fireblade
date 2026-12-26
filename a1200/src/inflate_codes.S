| The loop of inflate.c that does nearly all of its work: the literals and matches of a block, by hand.
| int inflate_codes(Inflate *s): 0 at the block's end, -1 on a bad stream
| (Inflate: ip, bitbuf, bitcnt, out, end, start: a long each; then the tables of lit and dist, HUFF bytes each)
	.set	IP, 0
	.set	BUF, 4
	.set	CNT, 8
	.set	OUT, 12
	.set	END, 16
	.set	START, 20
	.set	LIT, 24
	.set	HUFF, 1024+32+640		| Huff: fast[512], count[16], sym[320], all words
	.set	COUNT, 1024
	.set	SYM, 1024+32

	.macro	WORD
	moveq	#0,%d2
	move.w	(%a0)+,%d2			| (maybe at an odd address: 68020)
	ror.w	#8,%d2
	lsl.l	%d1,%d2
	or.l	%d2,%d0
	add.w	#16,%d1
	.endm

| at least 16 bits in d0 (d1: how many; what's above them is 0)
	.macro	NEED
	cmp.w	#16,%d1
	bcc.s	801f
	WORD
801:
	.endm

| \n extra bits, added to \to
	.macro	EXTRA	n, to
	cmp.w	\n,%d1			| (the code before them may have left fewer)
	bcc.s	802f
	WORD
802:	moveq	#0,%d2
	bset	\n,%d2
	subq.l	#1,%d2
	and.l	%d0,%d2
	add.l	%d2,\to
	lsr.l	\n,%d0
	sub.w	\n,%d1
	.endm

	.text
	.globl	inflate_codes
inflate_codes:
	movem.l	%d2-%d7/%a2-%a6,-(%sp)
	move.l	48(%sp),%a6
	movem.l	(%a6),%a0/%a1
	move.l	%a1,%d0
	move.l	CNT(%a6),%d1
	movem.l	OUT(%a6),%a1/%a4
	lea	LIT(%a6),%a2
	lea	HUFF(%a2),%a3
	move.w	#511,%d7
	bra.s	next

literal:cmp.l	%a4,%a1
	bcc	bad
	move.b	%d3,(%a1)+
	lsr.w	#8,%d3
	lsr.l	%d3,%d0
	sub.w	%d3,%d1
next:	NEED
	move.w	%d0,%d2
	and.w	%d7,%d2
	move.w	(%a2,%d2.w*2),%d3		| a literal: its length, its byte
	bgt.s	literal
	beq	long				| none: a code of more than 9 bits
	moveq	#0,%d4				| else 1, 4 bits of length, 256 and up less 256
	move.w	%d3,%d4
	and.w	#0x1ff,%d3
	lsr.w	#8,%d4
	lsr.w	#3,%d4
	and.w	#15,%d4
	lsr.l	%d4,%d0
	sub.w	%d4,%d1
match:	tst.w	%d3
	beq	done
	move.l	(lens-4,%pc,%d3.w*4),%d5	| extra bits, length
	cmp.w	#29,%d3
	bhi	bad
	move.w	%d5,%d6
	swap	%d5
	ext.l	%d6
	tst.w	%d5
	beq.s	1f
	EXTRA	%d5, %d6
1:	NEED
	move.w	%d0,%d2
	and.w	%d7,%d2
	move.w	(%a3,%d2.w*2),%d3
	bpl	2f
	moveq	#0,%d4
	move.w	%d3,%d4
	and.w	#0x1ff,%d3
	lsr.w	#8,%d4
	lsr.w	#3,%d4
	and.w	#15,%d4
	lsr.l	%d4,%d0
	sub.w	%d4,%d1
3:	cmp.w	#30,%d3
	bcc	bad
	move.l	(dists,%pc,%d3.w*4),%d5
	moveq	#0,%d3
	move.w	%d5,%d3
	swap	%d5
	tst.w	%d5
	beq.s	4f
	EXTRA	%d5, %d3
4:	move.l	%a1,%a5
	sub.l	%d3,%a5
	cmp.l	START(%a6),%a5
	bcs	bad
	move.l	%a4,%d2
	sub.l	%a1,%d2
	cmp.l	%d6,%d2
	bcs	bad
	moveq	#4,%d2				| far enough back, 4 at a time
	cmp.l	%d2,%d3
	bcs.s	7f
	move.w	%d6,%d2
	lsr.w	#2,%d2
	beq.s	7f
	subq.w	#1,%d2
6:	move.l	(%a5)+,(%a1)+
	dbf	%d2,6b
	and.w	#3,%d6
	beq	next
7:	subq.w	#1,%d6
8:	move.b	(%a5)+,(%a1)+
	dbf	%d6,8b
	bra	next

2:	lea	next_dist(%pc),%a5
	move.l	%a3,%d5
	bra.s	walk
long:	lea	next_lit(%pc),%a5
	move.l	%a2,%d5
| a code of 10 bits and more, from the table at d5: bit by bit, as they're counted out in the order of length
walk:	movem.l	%d6/%a2/%a6,-(%sp)
	move.l	%d5,%a2
	lea	COUNT+2(%a2),%a6
	moveq	#0,%d2				| the code
	moveq	#0,%d3				| the first of this length
	moveq	#0,%d4				| where that is among the symbols
	moveq	#15,%d6
9:	lsr.l	#1,%d0
	addx.w	%d2,%d2
	subq.w	#1,%d1
	add.w	%d3,%d3
	move.w	%d2,%d5
	sub.w	%d3,%d5				| how far past the first
	cmp.w	(%a6),%d5
	bcs.s	10f
	add.w	(%a6),%d4
	add.w	(%a6)+,%d3
	subq.w	#1,%d6
	bne.s	9b
	movem.l	(%sp)+,%d6/%a2/%a6
	bra.s	bad
10:	add.w	%d5,%d4
	move.w	(SYM,%a2,%d4.w*2),%d3
	movem.l	(%sp)+,%d6/%a2/%a6
	jmp	(%a5)
next_dist:
	bra	3b
next_lit:
	cmp.w	#256,%d3
	bcs.s	11f
	sub.w	#256,%d3
	bra	match
11:	cmp.l	%a4,%a1
	bcc.s	bad
	move.b	%d3,(%a1)+
	bra	next

bad:	moveq	#-1,%d2
	bra.s	12f
done:	moveq	#0,%d2
12:	move.l	%a0,IP(%a6)
	move.l	%d0,BUF(%a6)
	move.l	%d1,CNT(%a6)
	move.l	%a1,OUT(%a6)
	move.l	%d2,%d0
	movem.l	(%sp)+,%d2-%d7/%a2-%a6
	rts

	.balign	4
lens:	.word	0,3, 0,4, 0,5, 0,6, 0,7, 0,8, 0,9, 0,10, 1,11, 1,13, 1,15, 1,17, 2,19, 2,23, 2,27, 2,31
	.word	3,35, 3,43, 3,51, 3,59, 4,67, 4,83, 4,99, 4,115, 5,131, 5,163, 5,195, 5,227, 0,258
dists:	.word	0,1, 0,2, 0,3, 0,4, 1,5, 1,7, 2,9, 2,13, 3,17, 3,25, 4,33, 4,49, 5,65, 5,97, 6,129, 6,193, 7,257, 7,385
	.word	8,513, 8,769, 9,1025, 9,1537, 10,2049, 10,3073, 11,4097, 11,6145, 12,8193, 12,12289, 13,16385, 13,24577
	.section .note.GNU-stack,"",%progbits
