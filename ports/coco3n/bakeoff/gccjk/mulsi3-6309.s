; mulsi3-6309.s: __mulsi3 for the 6309 builds of the bake-off (tools/bakeoff.py), linked ahead of libgcc. JKBert's
; libgcc (20261124, config/m6809/mul.S) builds a 32-bit product from MULD as if MULD were unsigned; the HD6309's
; MULD is signed, so the low halves' full product is short by b_lo (when a_lo >= $8000) and by a_lo (when b_lo >=
; $8000) in its high word. Same frame and ABI as theirs (a at 2,s, b at 6,s; the product in D:W); the two
; corrections added to the cross term.
	.text
	.globl	__mulsi3
__mulsi3:
	leas	-6,s		; 0,s P1_hi, 2,s P1_lo, 4,s cross; a_hi 8,s a_lo 10,s b_hi 12,s b_lo 14,s
	ldd	10,s
	muld	14,s		; Q = a_lo * b_lo, signed
	std	0,s
	stw	2,s
	ldd	8,s
	muld	14,s		; W = a_hi * b_lo, low 16 bits (the same signed or unsigned)
	stw	4,s
	ldd	10,s
	muld	12,s		; W = a_lo * b_hi, low 16 bits
	addw	4,s
	tst	10,s		; a_lo >= $8000: the signed product lacks b_lo << 16
	bpl	1f
	addw	14,s
1:	tst	14,s		; b_lo >= $8000: it lacks a_lo << 16
	bpl	2f
	addw	10,s
2:	stw	4,s
	ldd	0,s
	addd	4,s		; D = the high word
	ldw	2,s		; W = the low word
	leas	6,s
	rts
