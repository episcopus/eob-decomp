* pcut.asm: the pointer's shape cut (src/kern/ptr.asm), in the resident program: called when the pointer is set up
* (ptr.asm pinit) and when the carried item changes (n1.asm kptr), it maps the shape's page at $4000 while it reads
* it. Moved out of ptr.asm's bank at $3800 when the carried item's draw (step N5b2) filled it.

        INCLUDE ui.inc
        INCLUDE inv.inc
        INCLUDE ptr.inc

        SECTION code
        EXPORT  pcut

* pcut: the pointer's shape cut, the arrow (U_PTR) or the carried item's icon (U_ICONS, p_icn): for parity p, line r,
* byte k, the pixels 2k - p and 2k - p + 1 (none outside 0 to 15); the arrow's as a mask and a pair, an icon's as
* the two colours
pcut    ldx     #U_PTR
        ldb     p_icn
        beq     @a
        lda     #3
        mul
        ldx     #U_ICONS
        leax    d,x
@a      lda     ,x
        sta     $FFA2
        ldx     1,x
        leax    2,x                     past its width and height
        ldu     #p_pd
        clr     p_k
@p      clr     p_k2
@r      clr     p_k3
@b      lda     p_k3
        lsla
        suba    p_k
        bsr     pix
        pshs    a
        lda     p_k3
        lsla
        suba    p_k
        inca
        bsr     pix
        tfr     a,b
        puls    a
        tst     p_icn
        bne     @raw
        bsr     pair
        bra     @nb
@raw    std     ,u++                    an icon's: the two colours
@nb     inc     p_k3
        lda     p_k3
        cmpa    #9
        blo     @b
        inc     p_k2
        lda     p_k2
        cmpa    #16
        blo     @r
        inc     p_k
        lda     p_k
        cmpa    #2
        blo     @p
        rts

* pix: A = a pixel's place on line p_k2 of the shape at X (-1 to 17): A = its colour, 0 none
pix     tsta
        bmi     @z
        cmpa    #16
        bhs     @z
        ldb     p_k2
        lslb
        lslb
        lslb
        lslb
        pshs    b
        adda    ,s+
        pshs    x
        tfr     a,b
        abx
        lda     ,x
        puls    x,pc
@z      clra
        rts

* pair: A, B = a byte's two pixels' colours (0 none): U <- its mask (the nibbles kept), its pair (5 * the
* first's index + the second's: 0 none, 1 to 4 for 0Ch to 0Fh)
pair    pshs    d
        clrb
        lda     ,s
        bne     @h
        orb     #$F0
@h      lda     1,s
        bne     @l
        orb     #$0F
@l      stb     ,u+
        lda     ,s
        beq     @k1
        suba    #$0B
@k1     ldb     #5
        mul
        stb     p_t
        lda     1,s
        beq     @k2
        suba    #$0B
@k2     adda    p_t
        sta     ,u+
        puls    d,pc

        ENDSECTION
