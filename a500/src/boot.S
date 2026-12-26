| Boot block of the A500 disk. Kickstart reads these two sectors and calls the code with a6 = exec and a1 = the open
| trackdisk request. It reads the loader (loader.c, from sector 2) with that and jumps to it; from there on the
| machine is the game's own.
	.text
	.ascii	"DOS\0"
	.long	0			| checksum (tools/mkdisk.py)
	.long	880
	movem.l	%a1/%a6,-(%sp)
	move.l	#LOADER_SECTORS*512,%d0
	moveq	#2,%d1			| MEMF_CHIP (trackdisk 1.x reads to Chip RAM only)
	jsr	-198(%a6)		| AllocMem
	movem.l	(%sp)+,%a1/%a6
	tst.l	%d0
	beq.s	fail
	move.l	%d0,%a3
	move.w	#2,28(%a1)		| io_Command: CMD_READ
	move.l	#LOADER_SECTORS*512,36(%a1)
	move.l	%a3,40(%a1)
	move.l	#2*512,44(%a1)
	jsr	-456(%a6)		| DoIO
	tst.l	%d0
	bne.s	fail
	jmp	(%a3)
fail:	move.w	#0x0f00,0xdff180
	bra.s	fail
