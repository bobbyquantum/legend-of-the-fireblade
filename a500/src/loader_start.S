| The loader's first code: into supervisor mode for good, interrupts off, a stack at the top of the first 512 KB.
	.section .text.start,"ax"
	.globl	_start
_start:
	move.l	4.w,%a6
	move.l	%a6,%a4
	lea	super(%pc),%a5
	move.w	#0x7fff,0xdff09a
	jmp	-30(%a6)		| Supervisor
super:	move.w	#0x2700,%sr
	btst	#0,297(%a4)		| 68010 and up: the vectors back at 0
	beq.s	1f
	moveq	#0,%d0
	.word	0x4e7b,0x0801		| movec %d0,%vbr
1:	lea	_start(%pc),%a0
	lea	_end(%pc),%a1
	lea	0x80000,%sp		| (not under the loader, wherever it is: 4 KB clear)
	move.l	%sp,%d0
	sub.l	#0x1000,%d0
	cmp.l	%d0,%a1
	bls.s	2f
	cmp.l	%sp,%a0
	bcc.s	2f
	lea	0x20000,%sp
2:	move.l	%a1,-(%sp)
	move.l	%a0,-(%sp)
	move.l	%a4,-(%sp)
	bsr	loader_main
	.section .note.GNU-stack,"",%progbits
