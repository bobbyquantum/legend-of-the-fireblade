| A row of a picture's 8x8 blocks: pic.c's pic_row by hand (its C is what the build tools run, and says what is done
| here). A picture has 2400 blocks and some 100,000 binary decisions, and a 14 MHz 68020 without Fast RAM reads its memory
| at half its own speed: so the coder's state stays in registers, and the loop over the coefficients in the 256 bytes of the
| instruction cache.
|
| All through: a0 the packed bytes, d0 the range, d1 the code, a4 the PicState. BIT and RAW use d2-d4 besides.

	.set	K_IP, 0				| PicState
	.set	K_RANGE, 4
	.set	K_SIZES, 12
	.set	K_MANY, 16
	.set	K_DCS, 20
	.set	K_OUT, 24
	.set	K_BLOCKS, 28
	.set	K_Y, 32
	.set	K_BEFORE, 36
	.set	K_NEXT, 40			| where the block's pixels go
	.set	K_LEFT, 44			| blocks still to do
	.set	K_X, 48				| 0 in the first column
	.set	K_MEAN, 52
	.set	K_PLANE, 56
	.set	K_ROWS, 60
	.set	K_PLANES, 64
	.set	K_BUSY, 256
	.set	K_COEF, 336
	.set	K_FINE_P, 592
	.set	K_FINES, 596
	.set	K_FINE, 600
	.set	FINE, 512			| PIC_FINE
	.set	P_NZ, 0				| PicPlane
	.set	P_ONE, 4
	.set	P_MORE, 8
	.set	P_DC, 12
	.set	P_COUNT, 16
	.set	P_LEFT, 20
	.set	P_CORNER, 24
	.set	P_LMANY, 28
	.set	P_SCAN, 32
	.set	P_SIZE, 64
	.set	ROW, 384			| PIC_ROW

	.macro	RENORM	limit=#0x1000000
	cmp.l	\limit,%d0
	bcc.s	802f
801:	lsl.l	#8,%d0
	lsl.l	#8,%d1
	move.b	(%a0)+,%d1
	cmp.l	\limit,%d0
	bcs.s	801b
802:
	.endm

| the decision whose probability is at a1: goes to \one for a 1, to \zero for a 0
	.macro	BIT	one, zero, limit=#0x1000000
	move.w	(%a1),%d2
	move.l	%d0,%d3
	swap	%d3
	mulu.w	%d2,%d3			| the part of the range that means 1
	move.w	%d2,%d4
	cmp.l	%d3,%d1
	bcs.s	812f
	sub.l	%d3,%d1
	sub.l	%d3,%d0
	lsr.w	#5,%d4
	sub.w	%d4,%d2
	move.w	%d2,(%a1)
	RENORM	\limit
	bra	\zero
812:	move.l	%d3,%d0
	not.w	%d4
	lsr.w	#5,%d4
	add.w	%d4,%d2
	move.w	%d2,(%a1)
	RENORM	\limit
	bra	\one
	.endm

| an even chance: goes to \one for a 1 (RENORM is left to do)
	.macro	RAW	one
	lsr.l	#1,%d0
	cmp.l	%d0,%d1
	bcs.s	\one
	sub.l	%d0,%d1
	.endm

	.macro	INVERSE	S
	move.l	1*\S(%a0),%d1
	move.l	3*\S(%a0),%d3
	move.l	5*\S(%a0),%d5
	move.l	7*\S(%a0),%d7
	move.l	%d5,%d0
	sub.l	%d3,%d0
	sub.l	%d7,%d0
	move.l	%d7,%d2
	asr.l	#1,%d2
	sub.l	%d2,%d0				| e1
	move.l	%d1,%d2
	add.l	%d7,%d2
	sub.l	%d3,%d2
	move.l	%d3,%d4
	asr.l	#1,%d4
	sub.l	%d4,%d2				| e3
	move.l	%d7,%d4
	sub.l	%d1,%d4
	add.l	%d5,%d4
	move.l	%d5,%d6
	asr.l	#1,%d6
	add.l	%d6,%d4				| e5
	move.l	%d3,%d6
	add.l	%d5,%d6
	add.l	%d1,%d6
	asr.l	#1,%d1
	add.l	%d1,%d6				| e7
	move.l	%d6,%d1
	asr.l	#2,%d1
	add.l	%d0,%d1
	move.l	%d1,%a2				| f1
	asr.l	#2,%d0
	sub.l	%d0,%d6
	move.l	%d6,%a5				| f7
	move.l	%d4,%d3
	asr.l	#2,%d3
	add.l	%d2,%d3
	move.l	%d3,%a3				| f3
	asr.l	#2,%d2
	sub.l	%d4,%d2
	move.l	%d2,%a4				| f5
	move.l	(%a0),%d0
	move.l	2*\S(%a0),%d2
	move.l	4*\S(%a0),%d4
	move.l	6*\S(%a0),%d6
	move.l	%d0,%d1
	add.l	%d4,%d1				| e0
	sub.l	%d4,%d0				| e2
	move.l	%d2,%d3
	asr.l	#1,%d3
	sub.l	%d6,%d3				| e4
	asr.l	#1,%d6
	add.l	%d6,%d2				| e6
	move.l	%d1,%d4
	add.l	%d2,%d4				| f0
	sub.l	%d2,%d1				| f6
	move.l	%d0,%d5
	add.l	%d3,%d5				| f2
	sub.l	%d3,%d0				| f4
	.endm

| the same when only the first 4 of them are there
	.macro	HALF	S
	move.l	1*\S(%a0),%d1
	move.l	3*\S(%a0),%d3
	move.l	%d1,%d6
	move.l	%d1,%d2
	asr.l	#1,%d6
	add.l	%d1,%d6
	add.l	%d3,%d6				| e7
	move.l	%d3,%d5
	asr.l	#1,%d5
	sub.l	%d3,%d2
	sub.l	%d5,%d2				| e3
	move.l	%d6,%d5
	asr.l	#2,%d5
	sub.l	%d3,%d5
	move.l	%d5,%a2				| f1
	neg.l	%d3
	asr.l	#2,%d3
	sub.l	%d3,%d6
	move.l	%d6,%a5				| f7
	move.l	%d1,%d4
	neg.l	%d4
	asr.l	#2,%d4
	add.l	%d2,%d4
	move.l	%d4,%a3				| f3
	asr.l	#2,%d2
	add.l	%d1,%d2
	move.l	%d2,%a4				| f5
	move.l	(%a0),%d0
	move.l	2*\S(%a0),%d2
	move.l	%d0,%d4
	add.l	%d2,%d4				| f0
	move.l	%d0,%d1
	sub.l	%d2,%d1				| f6
	asr.l	#1,%d2
	move.l	%d0,%d5
	add.l	%d2,%d5				| f2
	sub.l	%d2,%d0				| f4
	.endm

	.macro	PAIR	even, odd, a, b		| one pass's results back in their row
	move.l	\even,%d7
	add.l	\odd,%d7
	move.l	%d7,\a*4(%a0)
	sub.l	\odd,\even
	move.l	\even,\b*4(%a0)
	.endm

	.macro	PIXEL	reg, y
	asr.l	#6,\reg
	cmp.l	#234,\reg			| (PIC_HIGH - PIC_LOW)
	bls.s	821f
	tst.l	\reg
	spl	\reg
	and.b	#234,\reg
821:	addq.b	#7,\reg			| (PIC_LOW)
	move.b	\reg,(\y-3)*ROW(%a1)
	.endm

	.macro	PIXELS	even, odd, a, b
	move.l	\even,%d7
	add.l	\odd,%d7
	PIXEL	%d7, \a
	sub.l	\odd,\even
	PIXEL	\even, \b
	.endm


| back from the coefficients at a0: a pass along each row there is anything in, then down the columns and out as pixels
	.macro	TRANSFORM	kind
701:	\kind	4
	PAIR	%d4, %a5, 0, 7
	PAIR	%d5, %a4, 1, 6
	PAIR	%d0, %a3, 2, 5
	PAIR	%d1, %a2, 3, 4
	lea	32(%a0),%a0
	cmp.l	%a6,%a0
	bls	701b
	move.l	(%sp),%a4
	lea	K_COEF(%a4),%a0
	lea	32(%a0),%a6
	move.l	K_NEXT(%a4),%a1
	lea	3*ROW(%a1),%a1
702:	\kind	32
	PIXELS	%d4, %a5, 0, 7
	PIXELS	%d5, %a4, 1, 6
	PIXELS	%d0, %a3, 2, 5
	PIXELS	%d1, %a2, 3, 4
	addq.l	#4,%a0
	addq.l	#1,%a1
	cmp.l	%a6,%a0
	bcs	702b
	.endm

	.text
	.globl	pic_row
pic_row:
	movem.l	%d2-%d7/%a2-%a6,-(%sp)
	move.l	48(%sp),%a4
	move.l	%a4,-(%sp)			| (kept there for the transform, which uses all the registers)
	move.l	K_IP(%a4),%a0
	movem.l	K_RANGE(%a4),%d0-%d1
	move.l	K_OUT(%a4),K_NEXT(%a4)
	move.l	K_BLOCKS(%a4),K_LEFT(%a4)
	clr.l	K_X(%a4)
column:	move.l	K_FINES(%a4),%a2		| a block of the finer kind?
	moveq	#0,%d2
	move.b	(%a2),%d2
	tst.l	K_FINE(%a4)
	beq.s	1f
	addq.w	#1,%d2
1:	move.l	K_FINE_P(%a4),%a1
	add.w	%d2,%d2
	add.w	%d2,%a1
	BIT	2f, 3f
2:	move.b	#1,(%a2)+
	move.l	#FINE,K_FINE(%a4)
	bra.s	4f
3:	clr.b	(%a2)+
	clr.l	K_FINE(%a4)
4:	move.l	%a2,K_FINES(%a4)
	lea	K_PLANES(%a4),%a3

| ---- a block: its mean, foretold from those above and left
block:	move.l	%a3,K_PLANE(%a4)
	move.l	K_DCS(%a4),%a1
	move.w	(%a1),%d2
	ext.l	%d2
	move.l	K_MANY(%a4),%a2
	moveq	#0,%d4
	move.b	(%a2),%d4
	move.l	P_LEFT(%a3),%d3
	move.l	P_CORNER(%a3),%d5
	move.l	%d2,P_CORNER(%a3)
	tst.l	K_X(%a4)
	beq.s	2f
	tst.l	K_Y(%a4)
	beq.s	1f
	neg.l	%d5
	add.l	%d2,%d5
	add.l	%d3,%d5				| the slope carried on, but between the two
	cmp.l	%d3,%d2
	ble.s	5f
	exg	%d2,%d3
5:	cmp.l	%d3,%d5
	ble.s	6f
	move.l	%d3,%d5
6:	cmp.l	%d2,%d5
	bge.s	7f
	move.l	%d2,%d5
7:	add.l	P_LMANY(%a3),%d4
	lsr.w	#1,%d4
	bra.s	4f
1:	move.l	%d3,%d5
	move.l	P_LMANY(%a3),%d4
	bra.s	4f
2:	move.l	%d2,%d5
	tst.l	K_Y(%a4)
	bne.s	4f
	moveq	#0,%d5
	moveq	#0,%d4
4:	.word	0x183b, 0x4120			| move.b (act.w,%pc,%d4.w),%d4: gas only makes the short form
	.word	act-.+2
	lsl.w	#5,%d4
	move.l	P_DC(%a3),%a1
	add.w	%d4,%a1
	add.w	%d4,%d4
	add.w	%d4,%d4
	move.l	P_COUNT(%a3),%a2
	add.w	%d4,%a2
	BIT	newdc, samedc
newdc:	addq.l	#2,%a1
	moveq	#1,%d6
8:	BIT	9f, 11f
9:	addq.w	#1,%d6
	addq.l	#2,%a1
	cmp.w	#14,%d6
	bcs	8b
	bsr	large
	move.l	%d3,%d6
11:	RAW	12f
	bra.s	13f
12:	neg.l	%d6
13:	RENORM
	add.l	%d6,%d5
samedc:	move.l	K_DCS(%a4),%a1
	move.w	%d5,(%a1)+
	move.l	%a1,K_DCS(%a4)
	move.l	%d5,P_LEFT(%a3)
	move.l	P_SCAN(%a3),%a1
	muls.w	4(%a1),%d5
	add.l	#((128-7)<<6)+32,%d5		| (less PIC_LOW: the pixels are kept to 0 .. 234 and get it back)
	move.l	%d5,K_MEAN(%a4)

| how many coefficients: a binary tree of 6 levels
	moveq	#1,%d7
14:	add.w	%d7,%d7
	lea	(%a2,%d7.w),%a1
	BIT	15f, 16f
15:	addq.w	#1,%d7
16:	cmp.w	#64,%d7
	bcs	14b
	sub.w	#64,%d7
	move.l	K_MANY(%a4),%a1
	move.b	%d7,(%a1)+
	move.l	%a1,K_MANY(%a4)
	move.l	%d7,P_LMANY(%a3)
	beq	flat

| how busy it is round each: the sizes of the blocks above and left, and for Cb and Cr of the plane before
	move.l	K_SIZES(%a4),%a1
	lea	K_BUSY(%a4),%a2
	moveq	#0,%d4
	moveq	#15,%d6
	tst.l	K_X(%a4)
	beq.s	edge
	tst.l	K_Y(%a4)
	beq.s	edge
	lea	K_PLANES(%a4),%a5
	cmp.l	%a5,%a3
	bne.s	18f
17:	move.l	(%a1),%d2
	add.l	-3*64(%a1),%d2
	move.l	%d2,(%a2)+
	move.l	%d4,(%a1)+			| (its own go there: none yet)
	dbf	%d6,17b
	bra.s	scan
18:	move.l	-64(%a1),%d2
	lsr.l	#1,%d2
	add.l	(%a1),%d2
	add.l	-3*64(%a1),%d2
	move.l	%d2,(%a2)+
	move.l	%d4,(%a1)+
	dbf	%d6,18b
	bra.s	scan
edge:	move.l	%d4,%d2				| the first row and column
	tst.l	K_X(%a4)
	beq.s	19f
	move.l	-3*64(%a1),%d2
19:	tst.l	K_Y(%a4)
	beq.s	20f
	move.l	(%a1),%d2
20:	add.l	%d2,%d2
	lea	K_PLANES(%a4),%a5
	cmp.l	%a5,%a3
	beq.s	21f
	move.l	-64(%a1),%d3
	lsr.l	#1,%d3
	add.l	%d3,%d2
21:	move.l	%d2,(%a2)+
	move.l	%d4,(%a1)+
	dbf	%d6,edge

| ---- the coefficients. d6: the places left; d5: the context x 8; d7: how many are still to come, and in its top half
| their places, ored
scan:	lea	K_BUSY(%a4),%a2
	move.l	P_NZ(%a3),%a6
	move.l	P_SCAN(%a3),%a3
	addq.l	#8,%a3
	add.l	K_FINE(%a4),%a3
	move.l	#0x1000000,%a5
	moveq	#64,%d6
	moveq	#0,%d5
	move.w	%d5,K_BEFORE(%a4)
next:	subq.w	#1,%d6
	move.l	(%a3)+,%d4			| class x 64, place, band x 16
	addq.l	#4,%a3				| (step size, place x 4)
	move.w	%d4,%d3
	lsr.w	#8,%d3
	moveq	#0,%d2
	move.b	(%a2,%d3.w),%d2
	.word	0x1a3b, 0x2120			| move.b (ctx8.w,%pc,%d2.w),%d5
	.word	ctx8-.+2
	cmp.w	%d6,%d7
	beq	some				| all that are left aren't zero
	swap	%d4
	add.w	%d5,%d4
	lea	(%a6,%d4.w),%a1
	move.w	%d7,%d2
	add.w	%d2,%d2
	cmp.w	%d6,%d2
	bhi.s	22f
	add.w	%d2,%d2
	cmp.w	%d6,%d2
	bls.s	23f
	subq.l	#2,%a1
22:	addq.l	#4,%a1
23:	BIT	some, next, %a5

some:	moveq	#0,%d2
	move.b	-5(%a3),%d2
	add.w	K_BEFORE(%a4),%d2
	move.w	%d5,%d3
	lsr.w	#2,%d3
	add.w	%d3,%d2
	move.l	K_PLANE(%a4),%a1
	move.l	P_ONE(%a1),%a1
	add.w	%d2,%a1
	BIT	big, 24f, %a5
24:	moveq	#1,%d3
	clr.w	K_BEFORE(%a4)

have:	move.w	-4(%a3),%d4			| d3: its size
	mulu.w	%d3,%d4
	RAW	25f
	bra.s	26f
25:	neg.l	%d4
26:	RENORM	%a5
	move.w	-2(%a3),%d2
	move.l	%d4,(K_COEF-K_BUSY,%a2,%d2.w)
	lsr.w	#2,%d2
	swap	%d7
	or.w	%d2,%d7
	swap	%d7
	cmp.w	#7,%d3
	bls.s	27f
	moveq	#7,%d3
27:	lea	(%a2,%d2.w),%a1			| those round it are likelier now: by 2 to the right and below, 1 further off
	add.b	%d3,16(%a1)
	move.w	%d3,%d4
	lsl.w	#8,%d4
	add.w	%d4,%d4
	or.w	%d3,%d4
	add.w	%d4,8(%a1)
	add.w	%d4,1(%a1)			| (at an odd address: 68020)
	lsl.w	#2,%d3
	move.l	K_SIZES(%a4),%a1
	move.b	%d3,(%a1,%d2.w)
	subq.w	#1,%d7
	bne	next

	move.l	%a0,K_IP(%a4)
	movem.l	%d0-%d1,K_RANGE(%a4)
	lea	K_COEF(%a4),%a0
	move.l	K_MEAN(%a4),(%a0)
	swap	%d7
	moveq	#0x24,%d2
	and.w	%d7,%d2				| (zero: nothing past the first 4 rows and columns)
	and.w	#0x38,%d7
	lsl.w	#2,%d7
	lea	(%a0,%d7.w),%a6			| the last row with anything in it
	move.l	%a6,K_ROWS(%a4)
	tst.w	%d2
	beq	few
	TRANSFORM	INVERSE
	bra	clean
few:	TRANSFORM	HALF
clean:	move.l	(%sp),%a4			| the coefficients all 0 again
	move.l	K_ROWS(%a4),%a1
	lea	32(%a1),%a1
	lea	K_COEF(%a4),%a0
	moveq	#0,%d2
	moveq	#0,%d3
	moveq	#0,%d4
	moveq	#0,%d5
	moveq	#0,%d6
	moveq	#0,%d7
	move.l	%d2,%a2
	move.l	%d2,%a3
28:	movem.l	%d2-%d7/%a2-%a3,-(%a1)
	cmp.l	%a0,%a1
	bhi.s	28b
	move.l	K_IP(%a4),%a0
	movem.l	K_RANGE(%a4),%d0-%d1
	move.l	K_PLANE(%a4),%a3

done:	add.l	#64,K_SIZES(%a4)
	add.l	#12*ROW,K_NEXT(%a4)		| (PIC_PLANE)
	lea	P_SIZE(%a3),%a3
	lea	K_PLANES+3*P_SIZE(%a4),%a1
	cmp.l	%a1,%a3
	bcs	block
	sub.l	#3*12*ROW-8,K_NEXT(%a4)
	addq.l	#1,K_X(%a4)
	subq.l	#1,K_LEFT(%a4)
	bne	column
	move.l	%a0,K_IP(%a4)
	movem.l	%d0-%d1,K_RANGE(%a4)
	addq.l	#4,%sp
	movem.l	(%sp)+,%d2-%d7/%a2-%a6
	rts

big:	move.w	#128,K_BEFORE(%a4)
	move.w	%d5,%d2
	lsl.w	#2,%d2
	move.l	K_PLANE(%a4),%a1
	move.l	P_MORE(%a1),%a1
	add.w	%d2,%a1
	add.l	#0x20000,%d6			| (d6's top half counts)
29:	BIT	30f, 31f, %a5
30:	add.l	#0x10000,%d6
	addq.l	#2,%a1
	cmp.l	#0xe0000,%d6
	bcs	29b
	bsr.s	large
	swap	%d6
	clr.w	%d6
	swap	%d6
	bra	have
31:	swap	%d6
	move.w	%d6,%d3
	clr.w	%d6
	swap	%d6
	bra	have

| 14 and more, to d3: as many 1s as it has bits after the first, then those
large:	moveq	#0,%d4
	moveq	#1,%d3
32:	RAW	33f
	RENORM
	bra.s	34f
33:	RENORM
	addq.w	#1,%d4
	bra.s	32b
34:	subq.w	#1,%d4
	bmi.s	37f
	add.w	%d3,%d3
	RAW	35f
	bra.s	36f
35:	addq.w	#1,%d3
36:	RENORM
	bra.s	34b
37:	add.w	#13,%d3
	rts

| ---- no coefficients: one colour
flat:	move.l	K_SIZES(%a4),%a1
	moveq	#0,%d2
	.rept	16
	move.l	%d2,(%a1)+
	.endr
	move.l	K_MEAN(%a4),%d2
	asr.l	#6,%d2
	cmp.l	#234,%d2			| (PIC_HIGH - PIC_LOW)
	bls.s	38f
	tst.l	%d2
	spl	%d2
	and.b	#234,%d2
38:	addq.b	#7,%d2				| (PIC_LOW)
38:	move.b	%d2,%d3
	lsl.w	#8,%d3
	move.b	%d2,%d3
	move.w	%d3,%d2
	swap	%d3
	move.w	%d2,%d3
	move.l	K_NEXT(%a4),%a1
	.set	i, 0
	.rept	8
	move.l	%d3,i*ROW(%a1)
	move.l	%d3,i*ROW+4(%a1)
	.set	i, i+1
	.endr
	bra	done

ctx8:						| how busy -> context x 8 (picmodel.h, pic_ctx_of)
	.byte	0, 8, 8, 16, 16, 24, 24, 32, 32, 40, 40, 40, 40, 48, 48, 48, 48, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56
	.byte	56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56
	.byte	56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56
	.byte	56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56
act:						| pic_act_of
	.byte	0, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6
	.byte	6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7
	.section .note.GNU-stack,"",%progbits
