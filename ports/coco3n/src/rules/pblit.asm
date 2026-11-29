* pblit.asm: the pictures' lines over the view, for the event panels (step N7c2: src/rules/panels.c portrait, bank 12)
* and since step N7c4b the ending (src/rules/ending.c, bank 13), so in the common bank. r_npc_row(y, xb, n, src):
* line y of the screen on view, from byte xb (of 160), n (mask, pixels) pairs at src: each byte kept where its mask
* has it, the pixels put in the rest (as n1.asm spr draws a sprite). The line's two pages of the screen (the kernel's
* direct page byte `shown`, $008D: 0 screen A at PHYS_SCRA $30, 1 screen B at $34) are mapped at $A000 and $C000 for
* the line, where the game state is, then the state again: the interrupts touch only the direct page and the GIME
* (n1.asm irq, firq), and the pairs, the stack and this code are elsewhere
        INCLUDE rules.inc

K_SHOWN         EQU     $008D           n1.asm's shown (the direct page is $0000)
SCRA            EQU     $30             level.inc's PHYS_SCRA (PHYS_SCRB 4 more)
RBUF            EQU     $02A4           r_restore_row's line (panels.c's p_names, not in use once the ending runs)

        SECTION com_code
        EXPORT  _r_npc_row,_r_opaque_row,_r_restore_row

* r_opaque_row(y, xb, n, src) (step N7c4): the same with n bytes of pixels, put as they are (the portals' frames,
* CopyRegion's). Since N7c4 both take the pairs or pixels from src (BUF, or p_line for a line across two sectors).
* r_restore_row(y, xb, n) (step N7c4b): n bytes of line y from the hidden screen to the one on view, through RBUF (the
* ending's slide: EndingAnimation's gRestoreRectToPage, a line at a time, then the frame drawn over it)
_r_opaque_row
        pshs    u,y
        lda     #1
        bra     row
_r_restore_row
        pshs    u,y
        lda     #2
        bra     row
_r_npc_row
        pshs    u,y
        clra
row     sta     ,-s                     (0 masked, 1 opaque, 2 restored)
        lda     8,s                     y
        ldb     #160
        mul
        addb    10,s                    + xb
        adca    #0
        tfr     d,x                     the line's offset in the screen
        lda     ,s
        cmpa    #2
        bne     @v
        pshs    x
        lda     #1                      the hidden screen's bytes into RBUF
        bsr     smap
        ldb     14,s                    n
        ldu     #RBUF
@h      lda     ,x+
        sta     ,u+
        decb
        bne     @h
        puls    x
        clra
        bsr     smap
        ldu     #RBUF
        bra     @c
@v      clra
        bsr     smap
        ldu     13,s                    src
@c      ldb     12,s                    n
        tst     ,s
        bne     @o
@l      lda     ,x
        anda    ,u+
        ora     ,u+
        sta     ,x+
        decb
        bne     @l
        bra     @x
@o      lda     ,u+
        sta     ,x+
        decb
        bne     @o
@x      ldd     #PHYS_STATE*256+PHYS_STATE+1
        sta     $FFA5
        stb     $FFA6
        leas    1,s
        puls    u,y,pc

* smap: the two pages of a screen (A 0 the one on view, 1 the hidden one) that hold the line at offset X mapped at
* $A000 and $C000; X its address there (D lost)
smap    eora    K_SHOWN                 (0 screen A, 1 screen B)
        pshs    a
        tfr     x,d
        tfr     a,b
        lsrb
        lsrb
        lsrb
        lsrb
        lsrb                            its 8 KB page
        tst     ,s+
        beq     @a
        addb    #4
@a      addb    #SCRA
        stb     $FFA5
        incb
        stb     $FFA6
        tfr     x,d
        anda    #$1F
        addd    #$A000
        tfr     d,x
        rts

        ENDSECTION
