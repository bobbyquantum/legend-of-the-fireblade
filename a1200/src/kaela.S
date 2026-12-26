| Kaela's sprite lines unpacked, as kaela.inc.c's kaela_half asks: from tools/assets/build_assets.py's packing, a mask byte per line
| (bit 3 the first of the line's four longs, two per plane) and then only the longs that aren't zero. There's no Fast RAM,
| so every instruction the 68020's 256-byte cache doesn't hold is a Chip RAM fetch: these loops are small enough to stay in
| it (the same in C, inlined and spilling to the stack, took 135 raster lines a mirrored frame).
|
| const u32 *kaela_lines(const u8 *masks, const u32 *longs, u32 *out, int lines)
| const u32 *kaela_lines_mirrored(const u8 *masks, const u32 *longs, u32 *out, int lines, const u8 *bit_rev)
| Both return where the longs end. Mirrored, a plane's two longs are swapped and each one's bits reversed, a byte at a time
| through bit_rev (256 bytes, each byte's bits in reverse order).

	.text
	.globl	kaela_lines
kaela_lines:
	movem.l	%d2-%d6/%a2,-(%sp)
	move.l	28(%sp),%a0
	move.l	32(%sp),%a1
	move.l	36(%sp),%a2
	move.l	40(%sp),%d6
	bra.s	.Lr_next
.Lr_line:
	move.b	(%a0)+,%d0
	moveq	#0,%d1
	btst	#3,%d0
	beq.s	1f
	move.l	(%a1)+,%d1
1:	moveq	#0,%d2
	btst	#2,%d0
	beq.s	2f
	move.l	(%a1)+,%d2
2:	moveq	#0,%d3
	btst	#1,%d0
	beq.s	3f
	move.l	(%a1)+,%d3
3:	moveq	#0,%d4
	btst	#0,%d0
	beq.s	4f
	move.l	(%a1)+,%d4
4:	move.l	%d1,(%a2)+
	move.l	%d2,(%a2)+
	move.l	%d3,(%a2)+
	move.l	%d4,(%a2)+
.Lr_next:
	subq.l	#1,%d6
	bpl.s	.Lr_line
	move.l	%a1,%d0			| a pointer: returned in a0 too, as m68k Linux's ABI has it
	move.l	%a1,%a0
	movem.l	(%sp)+,%d2-%d6/%a2
	rts

	.globl	kaela_lines_mirrored
kaela_lines_mirrored:
	movem.l	%d2-%d7/%a2-%a4,-(%sp)
	move.l	40(%sp),%a0
	move.l	44(%sp),%a1
	move.l	48(%sp),%a2
	move.l	52(%sp),%d7
	move.l	56(%sp),%a4
	moveq	#0,%d2			| the table index: only its low byte is ever written
	bra.s	.Lm_next
.Lm_line:
	move.b	(%a0)+,%d0
	moveq	#0,%d3
	btst	#3,%d0
	beq.s	1f
	move.l	(%a1)+,%d3
1:	moveq	#0,%d4
	btst	#2,%d0
	beq.s	2f
	move.l	(%a1)+,%d4
2:	moveq	#0,%d5
	btst	#1,%d0
	beq.s	3f
	move.l	(%a1)+,%d5
3:	moveq	#0,%d6
	btst	#0,%d0
	beq.s	4f
	move.l	(%a1)+,%d6
4:	move.l	%d4,%d0
	bsr.s	.Lrev
	move.l	%d1,(%a2)+
	move.l	%d3,%d0
	bsr.s	.Lrev
	move.l	%d1,(%a2)+
	move.l	%d6,%d0
	bsr.s	.Lrev
	move.l	%d1,(%a2)+
	move.l	%d5,%d0
	bsr.s	.Lrev
	move.l	%d1,(%a2)+
.Lm_next:
	subq.l	#1,%d7
	bpl.s	.Lm_line
	move.l	%a1,%d0			| a pointer: returned in a0 too, as m68k Linux's ABI has it
	move.l	%a1,%a0
	movem.l	(%sp)+,%d2-%d7/%a2-%a4
	rts

| d1 = d0 with its 32 bits in reverse order (d0 is used up). The top bytes of d1 start as d0's and are shifted out.
.Lrev:
	move.l	%d0,%d1
	beq.s	5f
	move.b	%d0,%d2
	move.b	(%a4,%d2.w),%d1
	lsr.l	#8,%d0
	lsl.l	#8,%d1
	move.b	%d0,%d2
	move.b	(%a4,%d2.w),%d1
	lsr.l	#8,%d0
	lsl.l	#8,%d1
	move.b	%d0,%d2
	move.b	(%a4,%d2.w),%d1
	lsr.l	#8,%d0
	lsl.l	#8,%d1
	move.b	%d0,%d2
	move.b	(%a4,%d2.w),%d1
5:	rts

	.section .note.GNU-stack,"",%progbits
