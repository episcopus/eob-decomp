; start.s: the bake-off's startup for lwtools' gcc6809 (step N5.0, tools/bakeoff.py), linked first so it sits at
; the image's origin; lua/bakeoff.lua has set the stack and turned the interrupts off, and driver.c clears its
; own state.
	section	.text
	export	__start
	import	_main
__start	jsr	_main
l1	bra	l1
