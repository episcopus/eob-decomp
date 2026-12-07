; start.s: the bake-off's startup for JKBert's gcc6809 (step N5.0, tools/bakeoff.py), placed first by bake.ld;
; lua/bakeoff.lua has set the stack and turned the interrupts off, and driver.c clears its own state.
	.section .text.start,"ax"
	.globl	__start
__start:
	jsr	main
1:	bra	1b

; __umodqi3: the 8-bit unsigned modulo the compiler calls for a u8 % u8 and its libgcc (20261124) does not
; define. Ours, for the bake-off: both bytes widened and handed to libgcc's __umodhi3 (arguments on the
; stack, the dividend first; the result in D). Its own arguments are bytes at 2,s and 3,s; its result in A.
	.text
	.globl	__umodqi3
__umodqi3:
	clra
	ldb	3,s
	pshs	d
	ldb	4,s
	pshs	d
	jsr	__umodhi3
	leas	4,s
	tfr	b,a
	rts
