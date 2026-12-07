* intro.asm: the intro (step N8c, docs/PLAN.md 4.8): INTRO.EXE's scenes replayed from the calls they make
* (tools/nintro.py: the oracle's recording of every call of the graphics driver, the pictures' loads, the palettes,
* the sound calls; the op stream and the pictures in the CoCo's colours on the card, INTRO.DAT), with the AdLib's
* music on the DAC (FM_SOUND: sndf.asm), or the DOS port's Tandy sound for it (FM=0).
*
* The rules' r_title (src/rules/startc.c) reads this block (INTRO.DAT's sectors 1 to 16) into CODE_BLK, maps it at
* $2000, writes INTRO.DAT's first sector at $2004 and calls $2000, before the title, with the level's pool free. It
* returns when the stream ends, a key goes down, or the harness asks ("SK" at $FE: lua/n1.lua twait), the MMU's
* slots 1 to 6 as it found them; the title sets the video and the palette again.
*
* The machine while it runs: slot 0 the kernel's low page (the direct page: the mixer's $00 to $47; the kernel's
* ide_lba; the stack; the mixer's sample code at $0200), slot 1 this block, slots 2 and 3 a source window ($4000),
* 4 and 5 a destination window ($8000), 6 the op stream ($C000), 7 the kernel (IDE_READ). A page is one of four (0
* the screen, 1 to 3 the PC's pages 2, 4, 6), each a set of four consecutive blocks (sets[]: SET_BLK + 4 n); a load
* reads into the spare set and swaps it in. The clock is the mixer's tick (72.8 a second, four to the PC's 18.2): an
* op runs at its WAIT's tick or later, so a burst of drawing that takes longer than the PC's runs late and the waits
* after it give the time back.
        INCLUDE intro.inc               (tools/nintro.py inc: the ops, the blocks, the stream's places)
        INCLUDE snd.inc
        INCLUDE splash.inc              (the start's loading screen: its bar moves with the reads, then ends here)
ide_lba         EQU     $79             (src/kern/rt.inc)
k_cpu           EQU     $7D             (src/kern/rt.inc: 1 a Hitachi 6309 in its native mode, boot1.asm)

* the mixer's direct page
ph0             EQU     $00
ph1             EQU     $02
ph2             EQU     $04
nph             EQU     $06             the noise's shift clock (its phase)
tk              EQU     $08             samples to the next tick
tkf             EQU     $09
        IFDEF   FM_SOUND
clk             EQU     $1A             word: the ticks since the start (the clock: src/kern/sndf.asm INTRO's)
        ELSE
clk             EQU     $0A             word: the ticks since the start (the clock)
        ENDC
spos            EQU     $0C             word: the stream's next byte ($A000 window: sblk at $A000, the next at $C000)
sblk            EQU     $0E
sidle           EQU     $0F             ticks left with no change
lfsr            EQU     $10             word: the noise's register (15 bits)
sv5             EQU     $12             slots 5 and 6 while a tick runs
sv6             EQU     $13
ntmp            EQU     $14
amp0            EQU     $15             the amplitudes: tones 0 to 2, the noise
amp1            EQU     $16
amp2            EQU     $17
ampn            EQU     $18
send            EQU     $19             the stream ended
sumtab          EQU     $20             16: the DAC's value for each set of halves (tone 0 high bit 3 ... the noise bit 0)
ptab            EQU     $30             18: the noise's new bit 14 (as 40h in the high byte) by the taps' bits 0 and 4
zt              EQU     $48             the player's: a temporary
zn              EQU     $49             a count
zr              EQU     $4A             rows left
TICK_N          EQU     71
TICK_F          EQU     223

        ORG     $2000
        jmp     start
        FCB     0,0                     $2004: INTRO.DAT's first sector, a u32 (r_title's), its low 24 bits lbase
lbase   FCB     0,0,0
hmark   FCB     0,0                     $2008: for the harness, the last MARK's number and the marks passed
hhold   FCB     0                       $200A: the harness's: a MARK waits until hack is the marks passed
hack    FCB     0                       $200B
hwhy    FCB     0                       $200C: why it stopped: 1 the harness's SK, 2 a key, 3 the card, 4 the end
        FCB     0,0,0,0,0               ($200D: spare)
hwait   FDB     0                       $2012: for the harness's timing (scripts/n1.sh introtime): the clock as a WAIT
hwn     FDB     0                       $2014: was reached, and the WAITs reached

* the header's fields (sector 0)
hdr     EQU     $3C00                   (the header's sector, 512 bytes, below the mixer's image)
H_OPS   EQU     hdr+4
H_OPSN  EQU     hdr+6
H_SND   EQU     hdr+7
H_SNDN  EQU     hdr+9
H_IMG   EQU     hdr+10

start   pshs    y,u                     (the C caller's)
        orcc    #$50
        sts     savs
        ldx     #$FFA1                  slots 1 to 6 kept
        ldu     #savmmu
@s      lda     ,x+
        anda    #$3F
        sta     ,u+
        cmpx    #$FFA7
        blo     @s
        ldd     $FEF4                   the FIRQ's jump kept
        std     savfj
        lda     $FEF6
        sta     savfj+2
        ldd     #$494E                  "IN" for the harness
        std     $FE
        clr     kup
        lbsr    spchk                   (the loading screen's bar: the saved game and this player were read)
        tst     <k_cpu                  a 6309: a JMP over the start of each of the busiest copies to its 6309's
        beq     @n63                    version (h63tab), so that a 6809 runs as it did
        ldx     #h63tab
@j      ldu     ,x++
        beq     @n63
        lda     #$7E
        sta     ,u
        ldd     ,x++
        std     1,u
        bra     @j
@n63
        ldx     #0                      the header
        lda     #CODE_BLK               (read through slot 4 to $8000, then copied)
        lbsr    setlba
        lda     #SET_BLK+16             (the spare set's first block)
        sta     $FFA4
        ldx     #$8000
        ldb     #1
        jsr     IDE_READ
        lbcs    quit
        ldb     #1
        lbsr    spbump
        ldx     #$8000
        ldu     #hdr
        ldy     #256
@h      ldd     ,x++
        std     ,u++
        leay    -1,y
        bne     @h
        lda     #OPS_BLK                (the op stream into the loading screen's block: the bar stopped, not written
        adda    H_OPSN                  over the stream)
        cmpa    #SPL_BLK
        bls     @ok
        clr     spon
@ok     lda     #OPS_BLK                the op stream
        ldb     H_OPSN
        ldx     H_OPS
        lbsr    rdblks
        lbcs    quit
        IFDEF   FM_SOUND
        lda     #FM_LOW                 (the AdLib's music) the sound: its first four blocks to $14 to $17, the rest
        ldb     #4                      to $28, $29 and $2B on (the interface's, which rescr reads back from
        ldx     H_SND                   START.IMG; not $2A, which holds one of boot1's 6309 patches)
        lbsr    rdblks
        lbcs    quit
        lda     #FM_HIGH
        ldb     #2
        ldx     H_SND
        leax    64,x
        lbsr    rdblks
        lbcs    quit
        lda     #FM_HIGH+3
        ldb     H_SNDN
        subb    #6
        ldx     H_SND
        leax    96,x
        lbsr    rdblks
        lbcs    quit
        ELSE
        lda     #SND_BLK                the sound
        ldb     H_SNDN
        ldx     H_SND
        lbsr    rdblks
        lbcs    quit
        ENDC
        clra                            the page sets: page n set n, the spare 4
        ldx     #sets
@p      sta     a,x
        inca
        cmpa    #5
        blo     @p
        clr     pend
        lbsr    spfill                  (the loading screen's bar full: its last frame before the intro's)
        lda     #SET_BLK                the screen black, shown
        lbsr    clrset
        ldx     #$FFB0
@k      clr     ,x+
        cmpx    #$FFC0
        blo     @k
        lda     #$80
        sta     $FF98
        lda     #$3E
        sta     $FF99
        clr     $FF9A
        clr     $FF9C
        clr     $FF9F
        lda     #SET_BLK*4
        sta     $FF9D
        clr     $FF9E
        lbsr    snd_on
        lda     #OPS_BLK                the op stream from its start
        sta     $FFA6
        sta     opblk
        ldu     #$C000

* run: the ops (U the next, in slot 6)
run     lda     ,u+
        cmpa    #$FF
        beq     o_next
        asla
        ldx     #optab
        jmp     [a,x]
optab   FDB     o_end,o_wait,o_load,o_pal,o_cpage,o_rect,o_clear,o_fill,o_cut,o_shape,o_diss,o_blit
        FDB     o_mark,o_hline,o_vline,o_cutr,o_shaper

o_next  inc     opblk                   (NEXT, FFh: the next block)
        lda     opblk
        sta     $FFA6
        ldu     #$C000
        bra     run

* WAIT t: the clock at t or later
o_wait  orcc    #$40                    (the clock as it is reached, for the timing)
        ldd     <clk
        andcc   #$BF
        std     hwait
        ldd     hwn
        addd    #1
        std     hwn
        ldd     ,u++
        lbsr    waitclk
        lbcs    quit
        bra     run

* LOAD p, img: the picture into the spare set, swapped in; the screen's shown at the next PAL
o_load  lda     sets+4                  the spare set's first block
        lsla
        lsla
        adda    #SET_BLK
        sta     ldblk
        ldd     1,u                     the picture's first sector: H_IMG + 64 img
        lslb
        rola
        lslb
        rola
        lslb
        rola
        lslb
        rola
        lslb
        rola
        lslb
        rola
        addd    H_IMG
        tfr     d,x
        lda     ldblk
        ldb     #4
        lbsr    rdblks
        lbcs    quit
        ldb     ,u                      swapped: page p takes the spare
        ldx     #sets
        lda     b,x
        pshs    a
        lda     4,x
        sta     b,x
        puls    a
        sta     4,x
        leau    3,u
        lbra    run

* PAL g[16]: at the next vertical sync, the sixteen colours and the screen's set
o_pal   lbsr    vsync
        lda     sets
        lsla
        lsla
        adda    #SET_BLK
        lsla
        lsla
        sta     $FF9D
        ldx     #$FFB0
@c      lda     ,u+
        sta     ,x+
        cmpx    #$FFC0
        blo     @c
        lbra    run

* COPYPAGE s, d
o_cpage lda     ,u+
        lbsr    base
        sta     sb
        lda     ,u+
        lbsr    base
        sta     db
        clr     tmp
@b      lda     sb
        adda    tmp
        sta     $FFA2
        lda     db
        adda    tmp
        sta     $FFA4
        ldx     #$4000
        ldy     #$8000
@c      ldd     ,x++
        std     ,y++
        ldd     ,x++
        std     ,y++
        cmpx    #$6000
        blo     @c
        inc     tmp
        lda     tmp
        cmpa    #4
        blo     @b
        lbra    run

* RECT sc, sy, dc, dy, cols, rows, s, d: rows of cols 8-pixel columns (the source walked in U by pulu, four bytes a
* turn, the destination in Y; a row on is 160 bytes on, a window's block moved on when the row passes into the next)
o_rect  stu     curop
        lda     ,u
        lsla
        lsla
        tfr     a,b
        clra
        tfr     d,x
        lda     6,u
        ldb     1,u
        lbsr    maps                    the source's first row
        stx     sp0
        lda     2,u
        lsla
        lsla
        tfr     a,b
        clra
        tfr     d,x
        lda     7,u
        ldb     3,u
        lbsr    mapd                    the destination's
        tfr     x,y
        lda     4,u
        sta     n2
        lsla
        lsla
        tfr     a,b
        clra
        std     n16
        ldd     #160                    the step to the next row's start, past the row
        subd    n16
        std     adv
        lda     5,u
        sta     <zr
        ldu     sp0
rect_r          EQU     *               (a 6309: rect_r63)
@r      ldb     n2                      (the count in zn, two columns a turn: pulu takes D)
        lsrb
        stb     <zn
        bcc     @e
        pulu    d,x                     an odd one first
        std     ,y
        stx     2,y
        leay    4,y
        tst     <zn
        beq     @x
@e
@c      pulu    d,x
        std     ,y
        stx     2,y
        pulu    d,x
        std     4,y
        stx     6,y
        leay    8,y
        dec     <zn
        bne     @c
@x
        ldd     adv
        leau    d,u
        leay    d,y
        cmpu    #$6000
        blo     @s
        leau    -$2000,u
        lbsr    snxt
@s      cmpy    #$A000
        blo     @d
        leay    -$2000,y
        lbsr    dnxt
@d      dec     <zr
        bne     @r
        ldu     curop
        leau    8,u
        lbra    run

* snxt, dnxt: the source's (destination's) window a block on
snxt    inc     scur
        lda     scur
        sta     $FFA2
        inca
        sta     $FFA3
        rts
dnxt    inc     dcur2
        lda     dcur2
        sta     $FFA4
        inca
        sta     $FFA5
        rts

* CLEAR p
o_clear lda     ,u+
        lbsr    base
        lbsr    clrset
        lbra    run

* FILL p, x1, y1, x2, y2, pe, po (x words): each row in its pattern (pe on even rows, po odd; the left pixel high), the
* rows walked from the first (160 bytes on, the window a block on as a row passes into the next)
o_fill  ldd     1,u                     x1's byte, row y1
        lsra
        rorb
        tfr     d,x
        lda     ,u
        ldb     3,u
        lbsr    mapd
        stx     dp0
        lda     3,u
        sta     fy
@r      ldb     fy
        lda     7,u                     the row's pattern
        bitb    #1
        beq     @e
        lda     8,u
@e      sta     pat
        ldd     4,u                     the pixels: x2 - x1 + 1
        subd    1,u
        addd    #1
        std     cnt
        ldx     dp0
        ldb     2,u
        lbsr    fillrow
        ldd     dp0
        addd    #160
        cmpd    #$A000
        blo     @k
        subd    #$2000
        std     dp0
        lbsr    dnxt
        bra     @n
@k      std     dp0
@n      inc     fy
        lda     fy
        cmpa    6,u
        bls     @r
        leau    9,u
        lbra    run

* fillrow: cnt pixels from X, the first odd if B's bit 0, in pat
fillrow bitb    #1
        beq     @f
        lda     ,x                      the first, odd: the low nibble
        anda    #$F0
        sta     ntmp2
        lda     pat
        anda    #$0F
        ora     ntmp2
        sta     ,x+
        ldd     cnt
        subd    #1
        std     cnt
@f      ldd     cnt
        lsra
        rorb
        tfr     d,y                     whole bytes
        leay    ,y
        beq     @l
fill_w          EQU     *               (a 6309: fill_w63, back at fill_l)
        lda     pat
@w      sta     ,x+
        leay    -1,y
        bne     @w
fill_l          EQU     *
@l      lda     cnt+1                   a last, even: the high nibble
        bita    #1
        beq     @x
        lda     ,x
        anda    #$0F
        sta     ntmp2
        lda     pat
        anda    #$F0
        ora     ntmp2
        sta     ,x
@x      rts

* HLINE p, y, pat: a whole row
o_hline lda     2,u
        sta     pat
        lda     ,u
        ldb     1,u
        ldx     #0
        lbsr    mapd
        lda     pat
        ldb     #160
@w      sta     ,x+
        decb
        bne     @w
        leau    3,u
        lbra    run

* VLINE p, x, pe, po: a whole column, walked down two rows a turn (its masks written into the code)
o_vline stu     curop
        ldd     1,u
        lsra
        rorb
        tfr     d,x
        lda     ,u
        clrb
        lbsr    mapd                    row 0's byte
        lda     #$F0                    the nibble written: x even the high one
        ldb     2,u
        andb    #1
        beq     @m
        lda     #$0F
@m      sta     msk
        coma
        sta     vk1+1
        sta     vk2+1
        lda     3,u
        anda    msk
        sta     vo1+1
        lda     4,u
        anda    msk
        sta     vo2+1
        lda     #100
        sta     <zn
@r      lda     ,x
vk1     anda    #0
vo1     ora     #0
        sta     ,x
        lda     160,x
vk2     anda    #0
vo2     ora     #0
        sta     160,x
        leax    320,x
        cmpx    #$A000
        blo     @k
        leax    -$2000,x
        lbsr    dnxt
@k      dec     <zn
        bne     @r
        leau    5,u
        lbra    run

* CUT p, col, y, cols, rows, at, at2: the rows into the arena at `at`; with at2 (not FFFFh) a copy a pixel right
* there too (each row a byte longer, 0 at both ends: drawn at an odd x, its pixel j + 1 is the shape's j), made from the
* first
o_cut   ldd     5,u
        std     aoff
        lda     4,u
        sta     crows
        lda     3,u
        lsla
        lsla
        sta     n2                      bytes a row
@r      lda     1,u
        lsla
        lsla
        tfr     a,b
        clra
        tfr     d,x
        lda     ,u
        ldb     2,u
        lbsr    maps
        pshs    x
        ldd     aoff
        lbsr    mapa                    the arena's place: Y, in slots 4 and 5
        puls    x
        ldb     n2
@c      lda     ,x+
        sta     ,y+
        decb
        bne     @c
        ldb     n2
        clra
        addd    aoff
        std     aoff
        inc     2,u
        dec     4,u
        bne     @r
        ldd     7,u                     the shifted copy
        cmpd    #$FFFF
        beq     @x
        std     aoff2
        ldd     5,u
        std     aoff
@s      ldd     aoff
        lbsr    maparc                  the row: X
        ldd     aoff2
        lbsr    mapa                    its copy: Y
        clr     <zt                     (the last byte's low nibble, to the next byte's high)
        ldb     n2
        stb     <zn
@b      lda     ,x+
        tfr     a,b
        lsra
        lsra
        lsra
        lsra
        ora     <zt
        sta     ,y+
        lslb
        lslb
        lslb
        lslb
        stb     <zt
        dec     <zn
        bne     @b
        lda     <zt
        sta     ,y
        ldb     n2
        clra
        addd    aoff
        std     aoff
        ldb     n2
        incb
        clra
        addd    aoff2
        std     aoff2
        dec     crows
        bne     @s
@x      leau    9,u
        lbra    run

* SHAPE p, at, stride, rows, dy, sx, cnt, dx, flip: rows of the shape at `at` (its first row shown), from its pixel
* sx (to the right, or the left when flipped) to the row dy and the pixel dx on, its 0s not drawn. (U after the op's
* code: p 0, at 1, stride 3, rows 4, dy 5, sx 6, cnt 8, dx 10, flip 12.) Where sx and dx have one parity and it is not
* flipped, bytes: an opaque byte stored, one with a 0 nibble merged (keep), a 0 byte passed; else pixel by pixel
o_shape stu     curop
        ldd     1,u
        lbsr    maparc                  the source's first row: X ($4000 window, acur)
        stx     sp0
        ldd     10,u
        lsra
        rorb
        tfr     d,x
        lda     ,u
        ldb     5,u
        lbsr    mapd                    the destination's: dx's byte
        stx     dp0
        lda     4,u
        sta     <zr
        clr     sfast
        lda     12,u
        bne     @r
        ldb     7,u
        eorb    11,u
        andb    #1
        bne     @r
        inc     sfast
        ldd     6,u                     sx's byte in the row
        lsra
        rorb
        stb     sxb
        ldd     8,u                     the whole bytes: (cnt - an odd first) / 2
        ldb     7,u
        andb    #1
        stb     sodd
        ldd     8,u
        subb    sodd
        sbca    #0
        lsra
        rorb
        stb     snb
        ldb     9,u
        subb    sodd
        andb    #1
        stb     slast
@r      ldy     dp0
        tst     sfast
        beq     @g
        ldx     sp0
        ldb     sxb
        abx
        tst     sodd
        beq     @a
        ldb     ,x+                     an odd first pixel: the low nibble
        andb    #$0F
        beq     @a1
        lda     ,y
        anda    #$F0
        stb     <zt
        ora     <zt
        sta     ,y
@a1     leay    1,y
@a      ldb     snb
        beq     @l
        stb     <zn
        ldu     #keep+128               (B as a signed offset: keep's order is the byte's with bit 7 flipped)
@b      ldb     ,x+
        beq     @z
        lda     b,u
        bne     @p
        stb     ,y+                     opaque
        dec     <zn
        bne     @b
        bra     @lu
@p      anda    ,y                      a 0 nibble: merged
        stb     <zt
        ora     <zt
        sta     ,y+
        dec     <zn
        bne     @b
        bra     @lu
@z      leay    1,y
        dec     <zn
        bne     @b
@lu     ldu     curop
@l      tst     slast                   a last even pixel: the high nibble
        beq     @n
        ldb     ,x
        andb    #$F0
        beq     @n
        lda     ,y
        anda    #$0F
        stb     <zt
        ora     <zt
        sta     ,y
        bra     @n
@g      lbsr    shapeg
@n      ldd     sp0                     the next rows
        addb    3,u
        adca    #0
        std     sp0
        cmpd    #$6000
        blo     @q
        subd    #$2000
        std     sp0
        lbsr    anxt
@q      ldd     dp0
        addd    #160
        std     dp0
        cmpd    #$A000
        blo     @k
        subd    #$2000
        std     dp0
        lbsr    dnxt
@k      dec     <zr
        lbne    @r
        leau    13,u
        lbra    run

* anxt: the arena's window (the source's) a block on
anxt    inc     acur
        lda     acur
        sta     $FFA2
        inca
        sta     $FFA3
        rts

* shapeg: the row pixel by pixel (sp0 the source row, Y the destination's first byte; sx and dx from the op)
shapeg  ldd     6,u
        std     sxp
        ldd     8,u
        std     cnt
        lda     11,u
        anda    #1
        sta     dpar
@p      ldd     sxp
        lsra
        rorb
        ldx     sp0
        abx
        ldb     ,x
        lda     sxp+1
        bita    #1
        bne     @o
        lsrb
        lsrb
        lsrb
        lsrb
@o      andb    #$0F
        beq     @s
        lda     dpar
        bne     @d
        lslb
        lslb
        lslb
        lslb
        lda     ,y
        anda    #$0F
        bra     @w
@d      lda     ,y
        anda    #$F0
@w      sta     ntmp2
        orb     ntmp2
        stb     ,y
@s      lda     dpar                    the next destination pixel
        eora    #1
        sta     dpar
        bne     @k
        leay    1,y
@k      ldd     sxp                     the next source pixel
        tst     12,u
        bne     @f
        addd    #1
        bra     @q
@f      subd    #1
@q      std     sxp
        ldd     cnt
        subd    #1
        std     cnt
        bne     @p
        rts

* DISSOLVE s, d, w, h, y0, X[w], Yinv[h], pace[h]: Dissolve (ovl0:2C0D)'s walk, a step-row of it at its tick or later.
* Step-row k copies, for each y, the columns c = Yinv[y - y0] - k (mod h), c + h, ... below w (X[c]: x / 2, and bit 15
* x's parity); here walked in y's order, the windows moved a block on as the row passes into the next (the screen at
* each step-row's end is Dissolve's)
o_diss  lda     ,u
        lbsr    base
        sta     sb
        lda     1,u
        lbsr    base
        sta     db
        ldd     2,u
        std     dw
        lda     4,u
        sta     dh
        lda     5,u
        sta     dyb
        leax    6,u
        stx     dX
        ldd     dw
        lslb
        rola
        leax    d,x
        stx     dxe                     (X's end)
        stx     dY                      Yinv
        ldb     dh
        abx
        stx     dP
        clra
        ldb     dh
        lslb
        rola
        std     dstep+2                 (the table's step: 2h, into leau)
        leax    d,x
        stx     dnext
        ldd     dxe
        std     dcmp+2
        clr     drow
@row    ldx     dP                      the step-row's tick
        clra
        ldb     drow
        lslb
        rola
        ldd     d,x
        lbsr    waitclk
        lbcs    quit
        ldb     dyb                     the windows at row y0
        clra
        lslb
        rola
        ldx     #rowoff
        ldd     d,x
        std     off
        lsra
        lsra
        lsra
        lsra
        lsra
        sta     dcur
        adda    sb
        sta     $FFA2
        inca
        sta     $FFA3
        lda     dcur
        adda    db
        sta     $FFA4
        inca
        sta     $FFA5
        ldd     off
        anda    #$1F
        std     off                     the row's offset in the windows
        ldx     dY
        stx     dyp
        clr     dyi                     y - y0
@y      ldx     dyp                     c = Yinv - k (mod h)
        ldb     ,x+
        stx     dyp
        subb    drow
        bcc     @c
        addb    dh
@c      clra
        lslb
        rola
        addd    dX
        tfr     d,u                     U: X[c]
@p      ldd     ,u
        bmi     @o
        addd    off                     an even x: the high nibble
        tfr     d,y
        lda     $4000,y
        anda    #$F0
        sta     <zt
        lda     $8000,y
        anda    #$0F
        ora     <zt
        sta     $8000,y
        bra     @n
@o      anda    #$7F                    an odd x: the low nibble
        addd    off
        tfr     d,y
        lda     $4000,y
        anda    #$0F
        sta     <zt
        lda     $8000,y
        anda    #$F0
        ora     <zt
        sta     $8000,y
dstep
@n      leau    $1000,u                 (2h: written above)
dcmp    cmpu    #$1000                  (X's end)
        blo     @p
        ldd     off                     the next row
        addd    #160
        cmpd    #$2000
        blo     @r
        subd    #$2000
        inc     dcur
        pshs    d
        lda     dcur
        adda    sb
        sta     $FFA2
        inca
        sta     $FFA3
        lda     dcur
        adda    db
        sta     $FFA4
        inca
        sta     $FFA5
        puls    d
@r      std     off
        inc     dyi
        lda     dyi
        cmpa    dh
        lblo    @y
        inc     drow
        lda     drow
        cmpa    dh
        lblo    @row
        ldu     dnext
        lbra    run

* BLIT x1, y1, x2, y2, wd, ht, mode (bytes, page 1: the PC's page 2, slot 3), mode 3 followed by its mask (wd bytes)
o_blit  clr     brow
        lda     6,u
        cmpa    #3
        beq     @m3
        cmpa    #2
        beq     @m2
* mode 1: two rows a turn, the high nibbles of the first, the low of the second
@m1     ldb     #$F0
        lbsr    brow1
        inc     1,u
        inc     3,u
        ldb     #$0F
        lbsr    brow1
        inc     1,u
        inc     3,u
        lda     5,u
        suba    #2
        sta     5,u
        bne     @m1
        leau    7,u
        lbra    run
* mode 2: the high nibbles of a row, the next row cleared, the source two rows on
@m2     ldb     #$F0
        lbsr    brow1
        inc     3,u
        clrb
        lbsr    brow1
        inc     1,u
        inc     1,u
        inc     3,u
        lda     5,u
        suba    #2
        sta     5,u
        bne     @m2
        leau    7,u
        lbra    run
* mode 3: rows 0, 3, 6 ... through the mask, the others cleared
@m3     lda     brow
@d3     cmpa    #3
        blo     @r3
        suba    #3
        bra     @d3
@r3     tsta
        bne     @z3
        lbsr    brow3
        bra     @n3
@z3     clrb
        lbsr    brow1
@n3     inc     1,u
        inc     3,u
        inc     brow
        lda     brow
        cmpa    5,u
        blo     @m3
        ldb     4,u
        leau    7,u
        leau    b,u
        lbra    run

* brow1: the row y2 (x2 on) = the row y1 (x1 on) AND B, wd bytes
brow1   stb     msk
        lbsr    bmap
@c      lda     ,x+
        anda    msk
        sta     ,y+
        dec     n2
        bne     @c
        rts

* brow3: through the mask after the op
brow3   lbsr    bmap
        leau    7,u
        stu     sp0
        leau    -7,u
        pshs    u
        ldu     sp0
@c      lda     ,x+
        anda    ,u+
        sta     ,y+
        dec     n2
        bne     @c
        puls    u,pc

* bmap: X the source row (x1, y1), Y the destination (x2, y2), n2 the bytes
bmap    lda     ,u
        tfr     a,b
        clra
        tfr     d,x
        lda     #1
        ldb     1,u
        lbsr    maps
        pshs    x
        lda     2,u
        tfr     a,b
        clra
        tfr     d,x
        lda     #1
        ldb     3,u
        lbsr    mapd
        tfr     x,y
        puls    x
        lda     4,u
        sta     n2
        rts

* CUTR p, col, y, cols, rows, at: the rows into the arena at `at` as runs (tools/nintro.py rle_row, which plans the
* arena with the same rule): each run at most 63 bytes of one class, transparent (n: passed), opaque (80h + n and the
* bytes) or with a transparent nibble (C0h + n and the bytes); 0 ends the row. (U after the code: p 0, col 1, y 2,
* cols 3, rows 4, at 5)
o_cutr  stu     curop
        ldd     5,u
        lbsr    mapa                    the arena: Y (slots 4 and 5)
        lda     3,u
        lsla
        lsla
        sta     n2                      bytes a row
@r      ldu     curop
        lda     1,u
        lsla
        lsla
        tfr     a,b
        clra
        tfr     d,x
        lda     ,u
        ldb     2,u
        lbsr    maps                    the row: X
        lda     n2
        sta     <zn                     its bytes left
@run    ldb     ,x
        lbsr    rcls
        sta     <zt                     the run's class
        stx     sp0                     its first byte
        clr     <zr                     its length
@cnt    inc     <zr
        leax    1,x
        dec     <zn
        beq     @emit
        lda     <zr
        cmpa    #63
        beq     @emit
        ldb     ,x
        lbsr    rcls
        cmpa    <zt
        beq     @cnt
@emit   lda     <zt
        bne     @d
        lda     <zr                     passed: n
        sta     ,y+
        bra     @nx
@d      ldb     <zr
        cmpa    #1
        bne     @m
        orb     #$80                    copied: 80h + n
        bra     @w
@m      orb     #$C0                    merged: C0h + n
@w      stb     ,y+
cutr_cp         EQU     *               (a 6309: cutr_cp63, back at cutr_nx)
        ldu     sp0
        ldb     <zr
@c      lda     ,u+
        sta     ,y+
        decb
        bne     @c
cutr_nx         EQU     *
@nx     tst     <zn
        bne     @run
        clr     ,y+                     the row's end
        cmpy    #$A000                  (the arena's window a block on)
        blo     @k
        leay    -$2000,y
        lbsr    dnxt
@k      ldu     curop
        inc     2,u
        dec     4,u
        bne     @r
        leau    7,u
        lbra    run
* rcls: B = a shape's byte: A = its class (0 transparent, 1 opaque, 2 a transparent nibble)
rcls    clra
        tstb
        beq     @x
        inca
        bitb    #$F0
        beq     @c2
        bitb    #$0F
        bne     @x
@c2     lda     #2
@x      rts

* SHAPER p, at, rows, dy, xb: the run-length shape's rows from `at` (CUTR's) to the row dy and the byte xb on: a pass
* moves on, a copy is stored two bytes a turn, a merge keeps the nibbles its bytes leave (keep). (U after the code: p 0,
* at 1, rows 3, dy 4, xb 5)
o_shaper stu    curop
        ldb     5,u
        clra
        tfr     d,x
        lda     ,u
        ldb     4,u
        lbsr    mapd                    the first row's place
        stx     dp0
        ldd     1,u
        lbsr    maparc                  the runs: X ($4000 window, acur)
        lda     3,u
        sta     <zr
        ldu     #keep+128
@r      ldy     dp0
shr_c           EQU     *
@c      ldb     ,x+
        beq     @e
        bmi     @cm
        leay    b,y                     passed
        bra     @c
@cm     cmpb    #$C0
        bhs     @mg
        andb    #$3F                    copied: two bytes a turn
shr_cp          EQU     *               (a 6309: shr_cp63, back at shr_c)
        lsrb
        bcc     @p
        lda     ,x+
        sta     ,y+
        tstb
        beq     @c
@p      stb     <zn
@pp     ldd     ,x++
        std     ,y++
        dec     <zn
        bne     @pp
        bra     @c
@mg     andb    #$3F                    merged
        stb     <zn
@mm     ldb     ,x+
        lda     b,u
        anda    ,y
        stb     <zt
        ora     <zt
        sta     ,y+
        dec     <zn
        bne     @mm
        bra     @c
@e      cmpx    #$6000                  the row's end: the runs' window a block on
        blo     @q
        leax    -$2000,x
        lbsr    anxt
@q      ldd     dp0                     the next row's place
        addd    #160
        cmpd    #$A000
        blo     @k
        subd    #$2000
        std     dp0
        lbsr    dnxt
        bra     @n
@k      std     dp0
@n      dec     <zr
        bne     @r
        ldu     curop
        leau    6,u
        lbra    run

* MARK n: for the harness (H_MARK); the screen stays as it is a while after
o_mark  lda     ,u+
        sta     hmark
        inc     hmark+1
@w      tst     hhold                   (the harness's shot: held until it is taken)
        beq     @x
        lbsr    chkab
        lbcs    quit
        lda     hack
        cmpa    hmark+1
        bne     @w
@x      lbra    run

o_end   lda     #4
        sta     hwhy
        lbsr    vsync

quit    lbsr    snd_off
        lbsr    rescr                   (the screens START.IMG gave the boot: the op stream was in them)
        ldx     #$FFB0                  (the title's palette comes after: black meanwhile)
@k      clr     ,x+
        cmpx    #$FFC0
        blo     @k
        ldx     #savmmu
        ldu     #$FFA1
@m      lda     ,x+
        sta     ,u+
        cmpu    #$FFA7
        blo     @m
        clr     $FE
        clr     $FF
        lds     savs
        puls    y,u,pc

* --- helpers ----------------------------------------------------------------------------------------------------------
* base: A = a page (0 to 3): A = its set's first block
base    ldx     #sets
        lda     a,x
        lsla
        lsla
        adda    #SET_BLK
        rts

* maps / mapd: A = a page, B = a row, X = a byte in the row: X = its address in the source window ($4000, slots 2
* and 3) or the destination's ($8000, slots 4 and 5)
maps    lbsr    rowblk
        stb     scur
        stb     $FFA2
        incb
        stb     $FFA3
        leax    $4000,x
        rts

mapd    lbsr    rowblk
        stb     dcur2
        stb     $FFA4
        incb
        stb     $FFA5
        leax    $8000,x
        rts

* rowblk: B = the block of the row's byte, X = its offset in that block
rowblk  pshs    a                       (the page)
        clra
        lslb
        rola
        pshs    x
        ldx     #rowoff
        ldd     d,x                     y * 160
        addd    ,s++                    and the byte
        pshs    d
        lda     2,s
        lbsr    base
        sta     ntmp2
        lda     ,s
        lsra
        lsra
        lsra
        lsra
        lsra
        adda    ntmp2
        sta     ntmp2
        puls    d
        anda    #$1F
        tfr     d,x
        ldb     ntmp2
        leas    1,s
        rts

* mapa: D = an arena offset: Y = its address in the destination window (the arena's block in slot 4, the next in 5)
mapa    pshs    d
        lsra
        lsra
        lsra
        lsra
        lsra
        adda    #ARENA_BLK
        sta     dcur2
        sta     $FFA4
        inca
        sta     $FFA5
        puls    d
        anda    #$1F
        addd    #$8000
        tfr     d,y
        rts

* maparc: the same in the source window: X
maparc  pshs    d
        lsra
        lsra
        lsra
        lsra
        lsra
        adda    #ARENA_BLK
        sta     acur
        sta     $FFA2
        inca
        sta     $FFA3
        puls    d
        anda    #$1F
        addd    #$4000
        tfr     d,x
        rts

* clrset: A = a set's first block: its four blocks 0
clrset  ldb     #4
        stb     tmp
@b      sta     $FFA4
        ldx     #$8000
        ldy     #0
@c      sty     ,x++
        sty     ,x++
        cmpx    #$A000
        blo     @c
        inca
        dec     tmp
        bne     @b
        rts

* --- a Hitachi 6309's versions (in native mode: boot1.asm). TFM moves W bytes at three cycles a byte; the mixer's FIRQ
* is taken between bytes. h63tab: where each 6309 version's JMP goes, and its address
h63tab  FDB     o_cpage,o_cpage63
        FDB     rect_r,rect_r63
        FDB     fill_w,fill_w63
        FDB     clrset,clrset63
        FDB     shr_cp,shr_cp63
        FDB     cutr_cp,cutr_cp63
        FDB     0

* COPYPAGE s, d: four blocks of 8 KB, a TFM each
o_cpage63 lda   ,u+
        lbsr    base
        sta     sb
        lda     ,u+
        lbsr    base
        sta     db
        clr     tmp
@b      lda     sb
        adda    tmp
        sta     $FFA2
        lda     db
        adda    tmp
        sta     $FFA4
        ldx     #$4000
        ldy     #$8000
        ldw     #$2000
        tfm     x+,y+
        inc     tmp
        lda     tmp
        cmpa    #4
        blo     @b
        lbra    run

* RECT's rows (from rect_r: U the source's row, Y the destination's, zr the rows): a row of n16 bytes a TFM
rect_r63 ldw    n16
        tfm     u+,y+
        ldd     adv
        leau    d,u
        leay    d,y
        cmpu    #$6000
        blo     @s
        leau    -$2000,u
        lbsr    snxt
@s      cmpy    #$A000
        blo     @d
        leay    -$2000,y
        lbsr    dnxt
@d      dec     <zr
        bne     rect_r63
        ldu     curop
        leau    8,u
        lbra    run

* fillrow's whole bytes (from fill_w: Y of them from X, not 0): a TFM from pat
fill_w63 tfr    y,w
        ldy     #pat
        tfm     y,x+
        jmp     fill_l

* CLEAR's four blocks from A: a TFM each from a zero
clrset63 ldb    #4
        stb     tmp
@b      sta     $FFA4
        ldx     #$8000
        ldy     #zero
        ldw     #$2000
        tfm     y,x+
        inca
        dec     tmp
        bne     @b
        rts
zero    FCB     0

* SHAPER's copied run (from shr_cp: B its bytes, 1 to 63, X the runs, Y the screen)
shr_cp63 clra
        tfr     d,w
        tfm     x+,y+
        jmp     shr_c

* CUTR's run copied into the arena (from cutr_cp: zr bytes from sp0 to Y)
cutr_cp63 ldu   sp0
        clra
        ldb     <zr
        tfr     d,w
        tfm     u+,y+
        jmp     cutr_nx

* rescr: the start's screens (blocks $30 to $37, which held the op stream) read again from START.IMG, the card's
* second file: its header sector names the blocks (tools/nbake.py image), the screens' first, then 16 sectors each
rescr   clr     <ide_lba                the directory's first sector
        ldd     #1
        std     <ide_lba+1
        lda     #SET_BLK+16
        sta     $FFA4
        ldx     #$8000
        ldb     #1
        jsr     IDE_READ
        lbcs    @x
        lda     $8020+22                entry 1 there
        anda    #1
        lbeq    @x
        ldd     $8020+14
        std     scrs+1
        lda     $8020+13
        sta     scrs
        lbsr    scrlba                  its header
        ldx     #$8000
        ldb     #1
        jsr     IDE_READ
        lbcs    @x
        ldx     #$8001                  the screens' blocks first, in order
        lda     #$30
@h      cmpa    ,x+
        lbne    @x
        inca
        cmpa    #$38
        blo     @h
        IFDEF   FM_SOUND
        ldu     #fmblks                 (the AdLib's music: the next eight, the interface's $28 to $2F, which held
        ldb     #8                      the sound)
@g      lda     ,x+
        sta     ,u+
        decb
        bne     @g
        ENDC
        lda     #$30
        sta     rdb
        ldb     #1                      (the first block after the header)
@b      clra
        addd    scrs+1
        std     scrs+1
        lda     scrs
        adca    #0
        sta     scrs
        lbsr    scrlba
        lda     rdb
        sta     $FFA4
        ldx     #$8000
        ldb     #16
        jsr     IDE_READ
        lbcs    @x
        ldb     #16                     (the next block's sectors)
        inc     rdb
        lda     rdb
        cmpa    #$38
        blo     @b
        IFDEF   FM_SOUND
        clr     fmk
@f      clra
        addd    scrs+1
        std     scrs+1
        lda     scrs
        adca    #0
        sta     scrs
        lbsr    scrlba
        ldx     #fmblks
        lda     fmk
        lda     a,x
        cmpa    #FM_HIGH+2              ($2A was left alone)
        beq     @k
        sta     $FFA4
        ldx     #$8000
        ldb     #16
        jsr     IDE_READ
        lbcs    @x
@k      ldb     #16
        inc     fmk
        lda     fmk
        cmpa    #8
        blo     @f
        ENDC
@x      rts
* scrlba: ide_lba = scrs
scrlba  ldd     scrs+1
        std     <ide_lba+1
        lda     scrs
        sta     <ide_lba
        rts

* setlba: ide_lba = lbase + X
setlba  pshs    a
        tfr     x,d
        addd    lbase+1
        std     <ide_lba+1
        lda     lbase
        adca    #0
        sta     <ide_lba
        puls    a,pc

* The start's loading screen (src/boot/boot1.asm, src/kern/splash.inc), in block SPL_BLK, mapped through slot 4 for a
* moment (slot 4 kept). spchk: the bar runs ("SP" in its state): spon, and the sectors read since boot1 (the kernel's
* saved game, 17, and this player, 16); spbump: B sectors more; spfill: the bar full and stopped
spchk   clr     spon
        lbsr    spmap
        ldd     $8000+SP_MAG
        cmpd    #$5350
        bne     spret
        inc     spon
        ldb     #17+16
        bra     spadd

spbump  tst     spon
        beq     @x
        lbsr    spmap
        bra     spadd
@x      rts

spadd   addb    $8000+SP_CNT
@l      cmpb    $8000+SP_K
        blo     @x
        subb    $8000+SP_K
        bsr     spcell
        bra     @l
@x      stb     $8000+SP_CNT
spret   puls    a                       (spmap's slot 4)
        sta     $FFA4
        rts

spfill  tst     spon
        beq     @x
        lbsr    spmap
        ldb     #SPL_W
@l      bsr     spcell
        decb
        bne     @l
        clr     $8000+SP_MAG
        clr     spon
        bra     spret
@x      rts

* spcell: one more cell done, if the bar has one (B kept)
spcell  lda     $8000+SP_N
        cmpa    #SPL_W
        bhs     @x
        inc     $8000+SP_N
        lsla
        ldx     #$8000+SPL_BAR+1
        pshs    b
        ldb     #A_FULL
        stb     a,x
        puls    b
@x      rts

* spmap: the loading screen's block in slot 4; slot 4's block left on the caller's caller's stack (spret takes it)
spmap   puls    x
        lda     $FFA4
        anda    #$3F
        pshs    a
        lda     #SPL_BLK
        sta     $FFA4
        jmp     ,x

* rdblks: B blocks from the sector lbase + X into the blocks from A on, 16 sectors each (through slot 4). Carry set: the
* card failed
rdblks  sta     rdb
        stb     rdn
        stx     rdx
@b      ldx     rdx
        lbsr    setlba
        lda     rdb
        sta     $FFA4
        ldx     #$8000
        ldb     #16
        jsr     IDE_READ
        bcs     @x
        ldb     #16
        lbsr    spbump
        inc     rdb
        ldd     rdx
        addd    #16
        std     rdx
        dec     rdn
        bne     @b
        clra
@x      rts

* waitclk: until the clock reaches D; carry set to stop (a key went down, or the harness's "SK")
waitclk std     want
@w      lbsr    chkab
        bcs     @x
        orcc    #$40
        ldd     <clk
        andcc   #$BF
        cmpd    want
        blo     @w
        andcc   #$FE
@x      rts

chkab   ldd     $FE
        cmpd    #$534B
        bne     @k
        lda     #1
        sta     hwhy
        bra     @a
@k
        clr     $FF02                   the keyboard: all columns
        lda     $FF00
        ora     #$80
        cmpa    #$FF
        bne     @d
        lda     #1                      all up
        sta     kup
        bra     @n
@d      tst     kup                     down after all were up
        beq     @n
        lda     #2
        sta     hwhy
        bra     @a
@n      andcc   #$FE
        rts
@a      orcc    #1
        rts

* vsync: the next vertical sync (PIA 0's CB1 flag)
vsync   lda     $FF02
@w      lda     $FF03
        bpl     @w
        lda     $FF02
        rts

* --- the mixer -------------------------------------------------------------------------------------------------------
        IFDEF   FM_SOUND
* snd_on: (the AdLib's music, src/kern/sndf.asm INTRO) the sample's code to $0200 from the sound's first block (its last
* 512 bytes), the mixer's state from nothing, the intro's stream asked for, the timer every FM_LINES lines
        INCLUDE fm/fmp.inc              (tools/nfm.py: FM_LINES, FM_TICK)
FM_LOW          EQU     $14             the sound's first four blocks: the tick's, the levels' rows, two of data
FM_HIGH         EQU     $28             the rest of its data ($28, $29, $2B to $2F)
snd_on  lda     $FFA4
        anda    #$3F
        pshs    a
        lda     #FM_LOW
        sta     $FFA4
        ldx     #$9E00
        ldu     #$0200
@c      ldd     ,x++
        std     ,u++
        cmpx    #$A000
        blo     @c
        puls    a
        sta     $FFA4
        ldx     #0
@z      clr     ,x+
        cmpx    #$48
        blo     @z
        lda     #FM_TICK                (tk: sndf.asm's TICK_N)
        sta     <$12
        lda     #$A1                    the intro's stream (S_RQ)
        sta     <$30
        lda     #1                      (S_LIVE, for the harness)
        sta     <$33
        lda     #$7E                    the FIRQ to $0203
        sta     $FEF4
        ldd     #$0203
        std     $FEF5
        lda     #FM_LINES
        suba    <s_k
        sta     $FF95
        clr     $FF94
        lda     #$7C
        sta     $FF90
        lda     #$20
        sta     $FF93
        lda     $FF93
        lda     $FF01                   the DAC to the sound's output, the sound on
        anda    #$F7
        sta     $FF01
        lda     $FF03
        anda    #$F7
        sta     $FF03
        lda     $FF23
        ora     #$08
        sta     $FF23
        andcc   #$BF
        rts

        ELSE
* snd_on: the sample's code to $0200 (the image's last 512 bytes), the stream's start, the timer every 3 lines
snd_on  ldx     #$3E00
        ldu     #$0200
@c      ldd     ,x++
        std     ,u++
        cmpx    #$4000
        blo     @c
        ldx     #0
@z      clr     ,x+
        cmpx    #$48
        blo     @z
        lda     #TICK_N
        sta     <tk
        ldd     #$A000
        std     <spos
        lda     #SND_BLK
        sta     <sblk
        ldd     #$4000
        std     <lfsr
        ldx     #ptab                   bit 0 xor bit 4 (white), or bit 0 (periodic: the taps' mask then 01h)
        clr     ,x
        lda     #$40
        sta     1,x
        sta     16,x
        clr     17,x
        lbsr    sums
        lda     #$7E                    the FIRQ to $0203
        sta     $FEF4
        ldd     #$0203
        std     $FEF5
        lda     #3
        suba    <s_k
        sta     $FF95
        clr     $FF94
        lda     #$7C
        sta     $FF90
        lda     #$20
        sta     $FF93
        lda     $FF93
        lda     $FF01                   the DAC to the sound's output, the sound on
        anda    #$F7
        sta     $FF01
        lda     $FF03
        anda    #$F7
        sta     $FF03
        lda     $FF23
        ora     #$08
        sta     $FF23
        andcc   #$BF
        rts

        ENDC
snd_off jsr     $0200
        ldd     savfj
        std     $FEF4
        lda     savfj+2
        sta     $FEF6
        rts

        IFNDEF  FM_SOUND
* tick: (from the FIRQ, slots 5 and 6 kept) the stream's next tick: its changes to the code and the sums
tick    lda     <sidle
        beq     @r
        dec     <sidle
        rts
@r      tst     <send
        lbne    @x
        lda     <sblk
        sta     $FFA5
        inca
        sta     $FFA6
        ldx     <spos
        lda     ,x+
        bne     @h
        lda     ,x+                     0 n: n ticks with no change (0: the end)
        bne     @i
        inc     <send
        bra     @o
@i      deca
        sta     <sidle
        bra     @o
@h      sta     ntmp
        lsr     ntmp
        bcc     @t1
        ldd     ,x++
        std     inc0+1
@t1     lsr     ntmp
        bcc     @t2
        ldd     ,x++
        std     inc1+1
@t2     lsr     ntmp
        bcc     @a0
        ldd     ,x++
        std     inc2+1
@a0     lsr     ntmp
        bcc     @a1
        lda     ,x+
        sta     <amp0
        inc     <send+1
@a1     lsr     ntmp
        bcc     @a2
        lda     ,x+
        sta     <amp1
        inc     <send+1
@a2     lsr     ntmp
        bcc     @n
        lda     ,x+
        sta     <amp2
        inc     <send+1
@n      lsr     ntmp
        bcc     @na
        lda     ,x+                     the noise: bit 0 white, bit 1 its register reset
        ldb     #$01
        bita    #1
        beq     @p
        ldb     #$11
@p      stb     tapm+1
        bita    #2
        beq     @s
        ldd     #$4000
        std     <lfsr
@s      ldd     ,x++
        std     ninc+1
@na     lsr     ntmp
        bcc     @e
        lda     ,x+
        sta     <ampn
        inc     <send+1
@e      tst     <send+1                 (an amplitude changed: the sums, and the silent not stepped)
        beq     @o
        clr     <send+1
        pshs    x                       (the stream's place: sums takes X)
        lbsr    sums
        puls    x
@o      cmpx    #$C000                  (the next block: the stream's place from $A000 again)
        blo     @k
        leax    -$2000,x
        inc     <sblk
@k      stx     <spos
@x      rts

* sums: sumtab[i] = the amplitudes of the halves set in i (bit 3 tone 0 ... bit 0 the noise) times 4, and the RS-232
* bit
sums    ldd     #$DC00+ph0              a silent tone: its phase not stepped (BRA over it), else LDD <ph
        tst     <amp0
        bne     @s0
        ldd     #$2005
@s0     std     tb0
        ldd     #$DC00+ph1
        tst     <amp1
        bne     @s1
        ldd     #$2005
@s1     std     tb1
        ldd     #$DC00+ph2
        tst     <amp2
        bne     @s2
        ldd     #$2005
@s2     std     tb2
        ldd     #$DC00+nph              a silent noise: not shifted
        tst     <ampn
        bne     @s3
        ldd     #$2000+nend-tb3-2
@s3     std     tb3
        ldx     #sumtab
        clrb
@t      clra
        bitb    #8
        beq     @b1
        adda    <amp0
@b1      bitb    #4
        beq     @b2
        adda    <amp1
@b2      bitb    #2
        beq     @b3
        adda    <amp2
@b3      bitb    #1
        beq     @b4
        adda    <ampn
@b4      lsla
        lsla
        ora     #2
        sta     b,x
        incb
        cmpb    #16
        blo     @t
        rts

* the variables
        ENDC
savs    FDB     0
savmmu  RMB     6
savfj   RMB     3
kup     FCB     0
spon    FCB     0                       the loading screen's bar runs
pend    FCB     0
sets    RMB     5
opblk   FCB     0
ldblk   FCB     0
sb      FCB     0
db      FCB     0
tmp     FCB     0
n2      FCB     0
sp0     FDB     0
fy      FCB     0
pat     FCB     0
cnt     FDB     0
n16     FDB     0
ntmp2   FCB     0
off     FDB     0
msk     FCB     0
aoff    FDB     0
sxp     FDB     0
dpar    FCB     0
curop   FDB     0
dw      FDB     0
dh      FCB     0
dX      FDB     0
dY      FDB     0
dP      FDB     0
dnext   FDB     0
drow    FCB     0
dyi     FCB     0
dn      FDB     0
dcur    FCB     0
dyp     FDB     0
brow    FCB     0
crows   FCB     0
aoff2   FDB     0
dyb     FCB     0
dxe     FDB     0
scur    FCB     0
dcur2   FCB     0
acur    FCB     0
adv     FDB     0
dp0     FDB     0
sfast   FCB     0
sxb     FCB     0
sodd    FCB     0
snb     FCB     0
slast   FCB     0
want    FDB     0
rdb     FCB     0
scrs    FCB     0,0,0
rdn     FCB     0
rdx     FDB     0
        IFDEF   FM_SOUND
fmblks  RMB     8                       (rescr: the blocks START.IMG names after the screens)
fmk     FCB     0
        ENDC
        INCLUDE introt.asm              (tools/nintro.py inc: rowoff, y * 160; keep, a shape byte's kept nibbles)

CODE_END
        IFGT    CODE_END-hdr
        ERROR   the player reaches the header's buffer
        ENDC

        IFNDEF  FM_SOUND
* the sample (copied to $0200 by snd_on): three tones and the noise, their halves an index into sumtab
        ORG     $0200
        jmp     sstop                   $0200: the sound off

firq    pshs    d,x                     $0203
        lda     $FF93
        dec     <tk
        beq     ftick
mix
tb0     ldd     <ph0
inc0    addd    #0
        std     <ph0
tb1     ldd     <ph1
inc1    addd    #0
        std     <ph1
tb2     ldd     <ph2
inc2    addd    #0
        std     <ph2
tb3     ldd     <nph
ninc    addd    #0
        std     <nph
        bcc     nend
        ldb     <lfsr+1                 the noise shifts: bit 14 from the taps
tapm    andb    #$01
        ldx     #ptab
        lda     b,x
        sta     <ntmp
        ldd     <lfsr
        lsra
        rorb
        ora     <ntmp
        std     <lfsr
nend    clrb
        lda     <ph0
        lsla
        rolb
        lda     <ph1
        lsla
        rolb
        lda     <ph2
        lsla
        rolb
        lda     <lfsr+1
        lsra
        rolb
        ldx     #sumtab
        lda     b,x
        sta     $FF20
        puls    d,x
        rti

ftick   lda     <tkf
        adda    #TICK_F
        sta     <tkf
        lda     #TICK_N
        adca    #0
        sta     <tk
        ldd     <clk
        addd    #1
        std     <clk
        pshs    y,u
        lda     $FFA5
        anda    #$3F
        sta     <sv5
        lda     $FFA6
        anda    #$3F
        sta     <sv6
        jsr     tick
        lda     <sv5
        sta     $FFA5
        lda     <sv6
        sta     $FFA6
        puls    y,u
        lbra    mix

sstop   orcc    #$40
        clr     $FF93
        clr     $FF95
        clr     $FF94
        lda     $FF93
        lda     #$82
        sta     $FF20
        rts

LOW_END
        IFGT    LOW_END-$0400
        ERROR   the sample's code passes $03FF
        ENDC
        ENDC
