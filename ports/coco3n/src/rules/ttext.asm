* ttext.asm: the start's text, a glyph's row at a time (the host's playing: character creation's text was slow; title.c
* t_text drew each pixel pair with shifts by a variable, CMOC's runtime). Bank 14, beside title.c, which calls it for each
* line of a string's glyphs.
*
* t_gtab(): the masks of every font byte, built once at the title (title.c t_title): at GT_EVEN, four bytes for a glyph
* row drawn from a byte's high pixel (a pair of pixels a byte: F0h the left set, 0Fh the right); at GT_ODD, five for
* one drawn a pixel right (the first byte's right pixel the glyph's first). In the level's tables' page, past the
* start's variables (start.h struct tvars, $2000 to about $2860).
*
* t_glyphs(q, s, n, frow, gw, odd, pat, bpat, setm, backm): the n characters at s, their glyphs' row frow (the font's
* first glyph's row: a glyph's is frow + c * gw, c the character's low 7 bits) from the byte q on, gw pixels a glyph
* (8 or 6), from q's high pixel or, odd, its low one; a set pixel in pat's nibble (setm FFh, else left), an unset one
* within the glyph's width in bpat's (backm FFh, else left).
        SECTION b14_code
        EXPORT  _t_glyphs,_t_gtab

GT_EVEN EQU     $3000                   256 x 4
GT_ODD  EQU     $3400                   256 x 5

T_Q     EQU     0                       (the locals)
T_N     EQU     2                       the characters left
T_K     EQU     3                       the bytes left in the glyph
T_NB    EQU     4                       a glyph's bytes on (gw / 2)
T_C0F   EQU     5                       with backm: the byte's value for each mask (set the right, set the left)
T_CF0   EQU     6
T_LAST  EQU     7                       odd: the glyph's last byte (an edge)
LOC     EQU     8
A_Q     EQU     LOC+6                   (the arguments: after U, Y and the return)
A_S     EQU     LOC+8
A_N     EQU     LOC+11
A_FR    EQU     LOC+12
A_GW    EQU     LOC+15
A_ODD   EQU     LOC+17
A_PAT   EQU     LOC+19
A_BPAT  EQU     LOC+21
A_SETM  EQU     LOC+23
A_BACKM EQU     LOC+25

_t_glyphs pshs  u,y
        leas    -LOC,s
        lda     A_N,s
        lbeq    @x
        sta     T_N,s
        lda     A_SETM,s
        ora     A_BACKM,s
        lbeq    @x
        ldd     A_Q,s
        std     T_Q,s
        lda     A_GW,s
        lsra
        sta     T_NB,s
        lda     A_PAT,s                 the constants written into the code
        sta     vff+1
        sta     vf1+1
        anda    #$0F
        sta     vlo+1
        sta     vlo2+1
        lda     A_PAT,s
        anda    #$F0
        sta     vhi+1
        sta     vhi2+1
        lda     A_BPAT,s
        sta     v00+1
        anda    #$F0
        ora     vlo+1
        sta     T_C0F,s
        sta     v0f+1
        lda     A_BPAT,s
        anda    #$0F
        ora     vhi+1
        sta     T_CF0,s
        sta     vf0+1
        lda     A_BPAT,s                (the edges' nibbles of the background)
        anda    #$0F
        sta     blo+1
        lda     A_BPAT,s
        anda    #$F0
        sta     bhi+1
        ldu     A_S,s
@ch     ldb     ,u+                     the glyph's row: frow[(c & 7Fh) * gw]
        andb    #$7F
        lda     A_GW,s
        mul
        ldx     A_FR,s
        ldb     d,x
        ldx     T_Q,s
        tst     A_ODD,s
        bne     @od
        lda     #4                      even: GT_EVEN + 4f
        mul
        addd    #GT_EVEN
        tfr     d,y
        lda     T_NB,s
        sta     T_K,s
        lbsr    bytes
        bra     @nc
@od     lda     #5                      odd: GT_ODD + 5f; the first byte's right pixel, the middle, the last's left
        mul
        addd    #GT_ODD
        tfr     d,y
        ldb     ,y+
        lbsr    edgelo
        leax    1,x
        lda     T_NB,s
        deca
        sta     T_K,s
        beq     @l
        lbsr    bytes
@l      ldb     ,y
        lbsr    edgehi
@nc     ldx     T_Q,s                   the next glyph: gw / 2 bytes on
        ldb     T_NB,s
        abx
        stx     T_Q,s
        dec     T_N,s
        lbne    @ch
@x      leas    LOC,s
        puls    u,y,pc

* bytes: T_K whole pairs of pixels from Y's masks to X on (the stack's locals 2 deeper)
bytes   tst     A_SETM+2,s
        beq     @ns
        tst     A_BACKM+2,s
        bne     @bk
@b      ldb     ,y+                     no background: a set pixel's nibble, the rest left
        beq     @n
        cmpb    #$FF
        bne     @h
vff     lda     #0
        sta     ,x+
        dec     T_K+2,s
        bne     @b
        rts
@h      cmpb    #$F0
        bne     @lo
        lda     ,x
        anda    #$0F
vhi     ora     #0
        sta     ,x+
        dec     T_K+2,s
        bne     @b
        rts
@lo     lda     ,x
        anda    #$F0
vlo     ora     #0
        sta     ,x+
        dec     T_K+2,s
        bne     @b
        rts
@n      leax    1,x
        dec     T_K+2,s
        bne     @b
        rts
@bk     ldb     ,y+                     a background: every byte one of four values
        beq     @z
        cmpb    #$FF
        bne     @k1
vf1     lda     #0
        bra     @w
@k1     cmpb    #$F0
        bne     @k2
vf0     lda     #0
        bra     @w
@k2
v0f     lda     #0
        bra     @w
@z
v00     lda     #0
@w      sta     ,x+
        dec     T_K+2,s
        bne     @bk
        rts
@ns     ldb     ,y+                     colour 0: the set pixels left, the rest of the glyph's the background's
        stb     T_LAST+2,s
        lda     ,x
        anda    T_LAST+2,s
        comb
        andb    A_BPAT+2,s
        stb     T_C0F+2,s
        ora     T_C0F+2,s
        sta     ,x+
        dec     T_K+2,s
        bne     @ns
        rts

* edgelo, edgehi: an odd glyph's first byte (its right pixel: B 0Fh set, 0 not) and last (its left: F0h, 0)
edgelo  tstb
        bne     @s
        tst     A_BACKM+2,s
        beq     @x
        lda     ,x
        anda    #$F0
blo     ora     #0
        sta     ,x
@x      rts
@s      tst     A_SETM+2,s
        beq     @x
        lda     ,x
        anda    #$F0
vlo2    ora     #0
        sta     ,x
        rts

edgehi  tstb
        bne     @s
        tst     A_BACKM+2,s
        beq     @x
        lda     ,x
        anda    #$0F
bhi     ora     #0
        sta     ,x
@x      rts
@s      tst     A_SETM+2,s
        beq     @x
        lda     ,x
        anda    #$0F
vhi2    ora     #0
        sta     ,x
        rts

* t_gtab: the tables (GT_EVEN, GT_ODD)
_t_gtab pshs    u,y
        ldx     #GT_EVEN
        ldu     #GT_ODD
        clrb
@f      pshs    b                       f: the even masks, a pair from the top
        lda     #4
        sta     ,-s
@e      clra
        lslb
        rola
        lslb
        rola
        ldy     #pm
        lda     a,y
        sta     ,x+
        dec     ,s
        bne     @e
        leas    1,s
        ldb     ,s                      the odd: pixel -1 (none) and 0, 1 and 2, ... 7 and none
        clra
        lslb
        rola                            (A = pixel 0, the first byte's right)
        ldy     #pm
        lda     a,y
        sta     ,u+
        lda     #3
        sta     ,-s
@o      clra
        lslb
        rola
        lslb
        rola
        lda     a,y
        sta     ,u+
        dec     ,s
        bne     @o
        leas    1,s
        clra                            (pixel 7, the last byte's left)
        lslb
        rola
        lsla
        lda     a,y
        sta     ,u+
        puls    b
        incb
        bne     @f
        puls    u,y,pc
pm      FCB     $00,$0F,$F0,$FF         a pair of pixels' bits (the left high) as the byte's nibbles
