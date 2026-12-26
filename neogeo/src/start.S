| The cartridge's vectors and header (the machine's documented layout), and the vertical blank.
	.section .header,"ax"
	.long	0x0010F300, 0x00C00402
	.long	0x00C00408, 0x00C0040E, 0x00C0040E, 0x00C0040E, 0x00C0040E, 0x00C0040E
	.rept	16
	.long	0x00C00426
	.endr
	.long	0x00C00432			| 0x60: spurious
	.long	vblank, timer, irq3		| levels 1-3
	.long	0x00C00432, 0x00C00432, 0x00C00432, 0x00C00432
	.rept	32
	.long	0x00C00426
	.endr
	.org	0x100
	.ascii	"NEO-GEO"
	.byte	0
	.word	0xF1BE				| the game's number
	.long	0x100000			| the program's size
	.long	save				| the block the system keeps for us, and its size
	.word	SAVE_SIZE
	.byte	2, 0				| no system logo
	.long	dips, dips, dips
	.org	0x122
	jmp	user
	.org	0x128
	jmp	player_start_
	.org	0x12e
	jmp	demo_end
	.org	0x134
	jmp	coin_sound_
	.org	0x182
	.long	0

	.org	0x200
	.globl	user
user:	move.w	#0x2700,%sr
	lea	0x10F300,%sp
	move.b	%d0,0x300001
	move.w	#7,0x3C000C
	lea	_bss,%a0
	lea	_ebss,%a1
1:	clr.l	(%a0)+
	cmp.l	%a1,%a0
	bcs	1b
	lea	_data_rom,%a0
	lea	_data,%a1
	lea	_edata,%a2
2:	cmp.l	%a2,%a1
	bcc	3f
	move.w	(%a0)+,(%a1)+
	bra	2b
3:	jsr	main
	jmp	0xC00444			| SYSTEM_RETURN

vblank:	btst	#7,0x10FD80
	bne	1f
	jmp	0xC00438			| the system has the machine
1:	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	move.w	#4,0x3C000C
	move.b	%d0,0x300001
	jsr	cart_vblank
	jsr	0xC0044A			| SYSTEM_IO
	jsr	cart_vblank_end
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rte
timer:	move.w	#2,0x3C000C
	rte
irq3:	move.w	#1,0x3C000C
	rte

player_start_:
	jmp	player_start
coin_sound_:
	jmp	coin_sound
demo_end:
	rts

| void vram_words(const u16 *from, int n): n (a multiple of 8) words, wherever VRAMADDR points
	.text
	.globl	vram_words
vram_words:
	move.l	4(%sp),%a0
	move.l	8(%sp),%d0
	lea	0x3C0002,%a1
	lsr.w	#3,%d0
	subq.w	#1,%d0
1:	.rept	8
	move.w	(%a0)+,(%a1)
	.endr
	dbra	%d0,1b
	rts
	.section .note.GNU-stack,"",@progbits
