| Entry point: first code in the hunk. AmigaDOS calls it with a6 = SysBase
| not guaranteed, so load it from address 4. Saves all registers the C code
| may clobber and returns main()'s result in d0 as the DOS return code.
	.section .text.start,"ax"
	.globl	_start
_start:
	movem.l	%d2-%d7/%a2-%a6,-(%sp)
| The addresses in the image are still counted from its start: elf2hunk.py has left where they are at __bss_start, much
| smaller than AmigaDOS's own list. The steps from one to the next, in words: a byte, or 0 and two bytes; 0, 0, 0 ends
| them (so does a bss that is clear already, in the packed build). Nothing up to the jsr may need one itself.
	lea	(__bss_start.l,%pc),%a0
	lea	_start(%pc),%a1
	move.l	%a1,%d2
1:	moveq	#0,%d0
	move.b	(%a0)+,%d0
	bne.s	2f
	move.b	(%a0)+,%d0
	lsl.w	#8,%d0
	move.b	(%a0)+,%d0
	tst.w	%d0
	beq.s	3f
2:	add.l	%d0,%d0
	add.l	%d0,%a1
	add.l	%d2,(%a1)
	bra.s	1b
3:	move.l	4.w,%a6
	cmp.w	#37,20(%a6)		| no old code left in a fast CPU's caches: CacheClearU
	bcs.s	4f
	jsr	-636(%a6)
4:
	lea	__bss_start,%a0		| the bss isn't in the file (elf2hunk.py): clear it
	lea	_end,%a1
1:	cmp.l	%a1,%a0
	bcc.s	2f
	clr.l	(%a0)+
	bra.s	1b
2:	move.l	4.w,%a6
	move.l	%a6,SysBase
	jsr	main
	movem.l	(%sp)+,%d2-%d7/%a2-%a6
	rts
	.section .note.GNU-stack,"",%progbits
