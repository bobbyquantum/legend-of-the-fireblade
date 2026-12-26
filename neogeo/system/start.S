| The system ROM's vectors, its call table where every cartridge expects it, and the glue around system.c.
	.text
	.globl	_start
_start:
	.long	0x0010F300, reset		| the stack's top, where it starts
	.rept	22
	.long	fault
	.endr
	.long	ignore, vblank, timer, ignore	| spurious; vertical blank (1), timer (2), power on (3)
	.long	ignore, ignore, ignore, ignore
	.rept	224
	.long	fault
	.endr

	.org	0x402
	jmp	reset				| C00402: a cartridge's reset vector
	.org	0x408
	jmp	fault
	.org	0x40e
	jmp	fault
	.org	0x414
	jmp	fault
	.org	0x41a
	jmp	fault
	.org	0x420
	jmp	fault
	.org	0x426
	jmp	fault
	.org	0x42c
	jmp	ignore
	.org	0x432
	jmp	ignore
	.org	0x438
	jmp	vblank				| SYSTEM_INT1
	.org	0x43e
	jmp	timer				| SYSTEM_INT2
	.org	0x444
	jmp	system_return			| SYSTEM_RETURN
	.org	0x44a
	jmp	system_io			| SYSTEM_IO
	.org	0x450
	jmp	credit_check			| CREDIT_CHECK
	.org	0x456
	jmp	credit_down			| CREDIT_DOWN
	.org	0x4c2
	jmp	fix_clear			| FIX_CLEAR
	.org	0x4c8
	jmp	lsp_1st				| LSP_1ST

	.org	0x500
reset:	move.w	#0x2700,%sr
	lea	0x10F300,%sp
	move.b	%d0,0x300001			| the watchdog
	move.b	%d0,0x3A0003			| our vectors, not the cartridge's
	move.w	#7,0x3C000C
	move.w	#0,0x3C0006
	jmp	c_boot

fault:	move.w	#0x2700,%sr
	move.b	%d0,0x3A0003
	move.l	2(%sp),%d0
	lea	0x10F300,%sp
	move.l	%d0,-(%sp)
	jsr	c_fault
1:	bra	1b

vblank:	movem.l	%d0-%d1/%a0-%a1,-(%sp)
	move.b	%d0,0x300001
	move.w	#4,0x3C000C
	jsr	c_vblank
	movem.l	(%sp)+,%d0-%d1/%a0-%a1
	rte
timer:	move.w	#2,0x3C000C
	rte
ignore:	move.w	#1,0x3C000C
	rte

system_io:
	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	jsr	c_system_io
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rts
system_return:
	move.w	#0x2700,%sr
	move.b	%d0,0x3A0003
	lea	0x10F300,%sp
	jmp	c_system_return
credit_check:
	movem.l	%d1-%d7/%a0-%a6,-(%sp)
	jsr	c_credit_check
	movem.l	(%sp)+,%d1-%d7/%a0-%a6
	rts
credit_down:
	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	jsr	c_credit_down
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rts
fix_clear:
	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	jsr	c_fix_clear
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rts
lsp_1st:
	movem.l	%d0-%d7/%a0-%a6,-(%sp)
	jsr	c_lsp_1st
	movem.l	(%sp)+,%d0-%d7/%a0-%a6
	rts

| void enter_cart(void): into the cartridge, its vectors in place
	.globl	enter_cart, call_cart
enter_cart:
	move.b	%d0,0x3A0013
	jmp	0x122
| void call_cart(u32 at): a routine of the cartridge's, from SYSTEM_IO; it keeps nothing
call_cart:
	movem.l	%d2-%d7/%a2-%a6,-(%sp)
	move.l	48(%sp),%a0
	jsr	(%a0)
	movem.l	(%sp)+,%d2-%d7/%a2-%a6
	rts
	.section .note.GNU-stack,"",@progbits
