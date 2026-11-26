; start.s: the bake-off's startup for vbcc (step N5.0, tools/bakeoff.py). Linked first, so it sits at the image's
; origin; lua/bakeoff.lua has set the stack and turned the interrupts off, and the image is loaded as linked, so
; there is no data to copy (driver.c clears its own state).
	.text
	.global	__start
__start:
	jsr	main
l1:	bra	l1
