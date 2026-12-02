* sndf.asm: character creation's music on the AdLib's voices (the FM experiment, tools/nfm.py): Westwood's AdLib
* driver's own music (game sound 14h) and click (4Ch), as the OPL2 played them, reduced on the host to what the 6809
* mixes in real time. In place of src/kern/sndm.asm (the Tandy design), with its requests and its entries: the start's
* C (src/rules/cptr.c c_snd_on) reads FMM.BIN into physical blocks $14 to $18 and $03, copies the low code to $0200
* and points the FIRQ at $0203.
*
* A voice is a 16-bit phase, stepped at each sample (a FIRQ every 4 lines, 3,925 a second), bits 8 to 13 the index
* into its table: one period of the voice as the chip makes it at that tick, 64 bytes in low RAM (BUF, the dungeon's
* view's map's room: no view while the start runs), each value from 0 (a voice's lowest point at the DAC's bottom, so
* that silence is the bottom: the stick's reads mute the sound there). The live voices' blocks of code run one after
* another (the tick writes each one's operands: its phase's address, its step, its table) from the first, `chain`'s
* jump; their sum, held to 255, goes to the DAC.
*
* The tick (the AdLib driver's, 72.8 a second) runs in block $14 at $6000 with the samples going on under it: the
* start's request; a tick of each stream (the music's voices 0 to 7, the click's 8): per voice its base table, level,
* step, vibrato and tremolo, or silence; then each live voice's table copied from its base through its level's row of
* the levels' table (block $15 at $8000) where the base or the level (with the tremolo) changed, its step with the
* vibrato; then the voices' blocks written, each with the FIRQ masked. The streams and the base tables are the data's
* blocks (DBLK), one at a time in slot 5 ($A000).
*
* With INTRO defined it is the intro's (src/kern/intro.asm FM_SOUND): one stream, the whole intro's, which its snd_on
* asks for; the tick also counts the intro's clock.
        INCLUDE fmd.inc                 tools/nfm.py: TICK_N, TICK_F, VIB_N, TREM_N, the streams' starts

NV              EQU     9               the voices: the music's eight, the click's
ph              EQU     $00             the voices' phases (9 words: $00 to $11)
tk              EQU     $12             samples to the next tick
tkf             EQU     $13             and its fraction (/256)
tbusy           EQU     $14             a tick runs
tpend           EQU     $18             ticks due and not yet done
        IFDEF   INTRO
clk             EQU     $1A             (the intro, src/kern/intro.asm FM_SOUND) word: its clock, the ticks since its
*                                       start
        ENDC
ms3             EQU     $15             slots 3 to 5 while a tick runs
ms4             EQU     $16
ms5             EQU     $17
S_RQ            EQU     $30             a request from the start's C: A1h the music, A2h the click, A3h silence
S_MFLAG         EQU     $31             the music ended (WaitKeyOrPause's script flag)
S_BUSY          EQU     $32             the start's stick has the DAC
m_dac           EQU     $37             the DAC's last sample (the stick's reads give it back)
BUF             EQU     $0C00           the voices' tables (9 of 64 bytes)
CBLK            EQU     $14             the tick's block, in slot 3
VBLK            EQU     $15             the levels' table's, in slot 4
VOLW            EQU     $8000           its rows: level L's at VOLW + 256 L, the base value n at + 128 + n
DWIN            EQU     $A000           the data's window (slot 5)
VLEN            EQU     16              a voice's block of code

        ORG     $0200
        jmp     sstop                   $0200: the sound off
* firq: a sample: each live voice's phase stepped, its table's value added; the sum to the DAC
firq    pshs    d,x,u
        lda     $FF93                   acknowledge
        dec     <tk
        bne     mix
* tick: the next tick's count; the tick's blocks mapped and its work done there with the samples going on (a tick due
* while one still runs is counted, and done as soon as that one ends); then this sample
tick    lda     <tkf
        adda    #TICK_F
        sta     <tkf
        lda     #TICK_N
        adca    #0
        sta     <tk
        IFDEF   INTRO
        inc     <clk+1                  (the intro's clock: a tick due)
        bne     tclk
        inc     <clk
tclk
        ENDC
        lda     <tpend                  (a tick due while one runs is done right after it: the ticks keep time;
        cmpa    #4                      four behind, one is dropped, so that the start still runs)
        bhs     tcnt
        inc     <tpend
tcnt    tst     <tbusy
        bne     mix
        inc     <tbusy
        pshs    y
        lda     $FFA3
        anda    #$3F
        sta     <ms3
        lda     $FFA4
        anda    #$3F
        sta     <ms4
        lda     $FFA5
        anda    #$3F
        sta     <ms5
        lda     #CBLK
        sta     $FFA3
        lda     #VBLK
        sta     $FFA4
tmore   dec     <tpend
        andcc   #$BF
        jsr     TICK
        orcc    #$40
        tst     <tpend
        bne     tmore
        lda     <ms3
        sta     $FFA3
        lda     <ms4
        sta     $FFA4
        lda     <ms5
        sta     $FFA5
        puls    y
        clr     <tbusy
mix     ldu     #0
chain   jmp     out                     (the first live voice's block)
v0      ldd     <0                      phase (the operand: the voice's phase's address)
        addd    #0                      step
        std     <0
        anda    #$3F
        ldx     #BUF                    table
        ldb     a,x
        leau    b,u
v1      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v2      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v3      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v4      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v5      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v6      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v7      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
v8      ldd     <0
        addd    #0
        std     <0
        anda    #$3F
        ldx     #BUF
        ldb     a,x
        leau    b,u
out     tfr     u,d                     the sum, held to 255; bits 0 and 1 set (the RS-232 line's mark)
        tsta
        beq     opt
        ldb     #$FF
opt     orb     #3
        stb     <m_dac
        tst     <S_BUSY
        bne     ox
        stb     $FF20
ox      puls    d,x,u
        rti
        IFNE    v1-v0-VLEN
        ERROR   a voice's block is not VLEN bytes
        ENDC
        IFNE    out-v0-NV*VLEN
        ERROR   the voices' blocks do not end at out
        ENDC
* sstop: the sound off: the FIRQ masked, the timer stopped, the DAC at its bottom (silence)
sstop   orcc    #$40
        clr     $FF93
        clr     $FF95
        clr     $FF94
        lda     $FF93
        lda     #$03
        sta     $FF20
        rts
SNDF_END
        IFGT    SNDF_END-$0400
        ERROR   the mixer's code passes $03FF
        ENDC

        ORG     $6000
* TICK: the request; the streams' tick; the voices' tables and steps; their blocks
TICK    lda     <S_RQ
        beq     tk1
        clr     <S_RQ
        cmpa    #$A1
        bne     tq2
        ldx     #mstr                   A1h: the music from its start, its voices silent
        lbsr    sstart
        clr     <S_MFLAG
        bra     tk1
tq2     cmpa    #$A2
        bne     tq3
        ldx     #cstr                   A2h: the click from its start
        lbsr    sstart
        bra     tk1
tq3     cmpa    #$A3
        bne     tk1
        clr     mstr                    A3h: silence
        clr     cstr
        ldx     #v_on
        ldb     #NV
tq4     clr     ,x+
        decb
        bne     tq4
tk1     ldu     #mstr
        lbsr    sread
        ldu     #cstr
        lbsr    sread
        lbsr    settle
        lbra    patch

* a stream's record: live, its data block's index (DBLK), its next byte's address in DWIN (word), the ticks left with
* no event, its first voice, its voices, 1 to set S_MFLAG at its end; its start (the block's index, the address)
mstr    FCB     0,0,0,0,0,0,8,1,M_BLK
        FDB     M_ADDR
cstr    FCB     0,0,0,0,0,8,1,0,C_BLK
        FDB     C_ADDR
* sstart: the stream X from its start, its voices silent and their tables to be copied again
sstart  lda     #1
        sta     ,x
        lda     8,x
        sta     1,x
        ldd     9,x
        std     2,x
        clr     4,x
        ldb     5,x
        lda     6,x
ss1     ldy     #v_on
        clr     b,y
        ldy     #k_lev
        pshs    a
        lda     #$FF
        sta     b,y
        puls    a
        incb
        deca
        bne     ss1
        rts

* sread: a tick of the stream at U
sread   tst     ,u
        beq     sr0
        lda     4,u
        beq     sr1
        dec     4,u
sr0     rts
sr1     lda     1,u                     its block in the window
        ldx     #DBLK
        lda     a,x
        sta     $FFA5
        ldx     2,u
        lbsr    getb
        tsta
        bne     sr4
        lbsr    getb                    0 n: n ticks with no event, this one the first; 0 0: the end
        tsta
        beq     sr3
        deca
        sta     4,u
        bra     sr9
sr3     clr     ,u                      the end: its voices silent; the music's sets S_MFLAG
        ldb     5,u
        lda     6,u
        ldy     #v_on
sr5     clr     b,y
        incb
        deca
        bne     sr5
        tst     7,u
        beq     sr9
        inc     <S_MFLAG
        bra     sr9
sr4     sta     hbits                   H: the voices with an event, from the stream's first
        ldb     5,u
        stb     vcur
sr6     lsr     hbits
        bcc     sr7
        lbsr    event
sr7     inc     vcur
        tst     hbits
        bne     sr6
sr9     stx     2,u
        rts

* getb: the stream's next byte (A) at X, the window moved on to the next block at its end
getb    lda     ,x+
        cmpx    #DWIN+$2000
        blo     gb1
        pshs    a
        inc     1,u
        lda     1,u
        ldx     #DBLK
        lda     a,x
        sta     $FFA5
        ldx     #DWIN
        puls    a
gb1     rts

* event: voice vcur's event from the stream (X, U as getb's)
event   lbsr    getb
        ldb     vcur
        tsta
        bmi     ev1
        ldy     #v_lev                  E < 80h: its level
        sta     b,y
        rts
ev1     bita    #$08
        beq     ev2
        ldy     #v_on                   its silence
        clr     b,y
        rts
ev2     sta     evf
        bita    #$40
        beq     ev3
        lbsr    getb                    the table (bits 0 to 9), the vibrato (10, 11), the tremolo (12, 13)
        sta     tmp
        lbsr    getb
        sta     tmp+1
        ldb     vcur
        aslb
        ldy     #v_tab
        leay    b,y
        lda     tmp
        anda    #$03
        ldb     tmp+1
        std     ,y
        ldb     vcur
        lda     tmp
        lsra
        lsra
        anda    #$03
        ldy     #v_vib
        sta     b,y
        lda     tmp
        lsra
        lsra
        lsra
        lsra
        anda    #$03
        ldy     #v_trem
        sta     b,y
ev3     lda     evf
        bita    #$20
        beq     ev4
        lbsr    getb                    the step
        sta     tmp
        lbsr    getb
        ldb     vcur
        aslb
        ldy     #v_base
        leay    b,y
        sta     1,y
        lda     tmp
        sta     ,y
ev4     ldb     vcur
        lda     evf
        bita    #$10
        beq     ev5
        ldy     #v_rst                  the phase from 0
        lda     #1
        sta     b,y
ev5     lda     evf
        bita    #$01
        beq     ev6
        lbsr    getb                    the level
        ldb     vcur
        ldy     #v_lev
        sta     b,y
ev6     ldb     vcur
        ldy     #v_on
        lda     #1
        sta     b,y
        rts

* settle: each live voice's table (its base through its level's row, the tremolo added, where either changed) and its
* step (the base, the vibrato added: base * |v| / 8192 either way); the LFOs on a tick
settle  clr     vcur
st1     ldb     vcur
        ldy     #v_on
        tst     b,y
        lbeq    st9
        ldy     #v_trem                 the level, the tremolo's levels added, 31 at most
        lda     b,y
        ldb     #TREM_N
        mul
        addb    tt
        ldy     #TREMT
        lda     b,y
        ldb     vcur
        ldy     #v_lev
        adda    b,y
        cmpa    #31
        bls     st2
        lda     #31
st2     sta     lev
        ldy     #k_lev
        cmpa    b,y
        bne     st3
        aslb
        ldy     #v_tab
        ldd     b,y
        ldy     #k_tab
        pshs    d
        ldb     vcur
        aslb
        ldd     b,y
        cmpd    ,s++
        beq     st4
st3     lbsr    copy
st4     ldb     vcur                    the step
        ldy     #v_vib
        lda     b,y
        ldb     #VIB_N
        mul
        addb    vt
        ldy     #VIBT
        lda     b,y
        ldb     vcur
        aslb
        ldy     #v_base
        leay    b,y
        tsta
        bne     st5
        ldd     ,y                      no vibrato: the base
        bra     st8
st5     sta     vsgn
        bpl     st6
        nega
st6     sta     vabs
        ldb     1,y                     base * |v| / 8192: (hi * v + (lo * v) / 256) / 32
        exg     a,b
        mul
        sta     tmp
        lda     ,y
        ldb     vabs
        mul
        addb    tmp
        adca    #0
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        tst     vsgn
        bpl     st7
        coma
        comb
        addd    #1
st7     addd    ,y
st8     pshs    d
        ldb     vcur
        aslb
        ldy     #v_step
        puls    x
        stx     b,y
st9     inc     vcur
        lda     vcur
        cmpa    #NV
        lbne    st1
        lda     vt                      the LFOs
        inca
        cmpa    #VIB_N
        blo     st10
        clra
st10    sta     vt
        lda     tt
        inca
        cmpa    #TREM_N
        blo     st11
        clra
st11    sta     tt
        rts

* copy: voice vcur's table: its base (v_tab) through level lev's row; the key kept
copy    ldb     vcur
        aslb
        ldy     #v_tab
        ldd     b,y
        ldy     #k_tab
        pshs    d
        ldb     vcur
        aslb
        puls    x
        stx     b,y
        tfr     x,d                     the base's block (id / 128) and place ((id & 127) * 64)
        aslb
        rola
        sta     tmp                     (id * 2 / 256: id / 128)
        tfr     x,d
        andb    #$7F
        lda     #64
        mul
        addd    #DWIN
        tfr     d,x
        lda     tmp
        ldy     #DBLK
        lda     a,y
        sta     $FFA5
        lda     lev
        ldb     vcur
        ldy     #k_lev
        sta     b,y
        adda    #VOLW/256               the row: VOLW + 256 lev + 128
        ldb     #128
        tfr     d,y
        ldb     vcur                    the voice's table: BUF + 64 vcur
        lda     #64
        mul
        addd    #BUF
        tfr     d,u
        lda     #8
        sta     tmp
cp1     ldd     ,x++                    (two bytes a turn: A and B each through the row)
        lda     a,y
        ldb     b,y
        std     ,u++
        ldd     ,x++
        lda     a,y
        ldb     b,y
        std     ,u++
        ldd     ,x++
        lda     a,y
        ldb     b,y
        std     ,u++
        ldd     ,x++
        lda     a,y
        ldb     b,y
        std     ,u++
        dec     tmp
        bne     cp1
        rts

* patch: the live voices' blocks from the last back (each, with the FIRQ masked: its phase's address, its step, its
* table, its phase from 0 where asked), chain's jump to the first
patch   ldx     #out
        ldb     #NV-1
pt1     ldy     #v_on
        tst     b,y
        beq     pt3
        leax    -VLEN,x
        orcc    #$40                    (a voice's block whole between two samples)
        pshs    b
        aslb                            the phase's address
        stb     1,x
        stb     6,x
        ldy     #v_step
        ldy     b,y
        sty     3,x
        lsrb
        ldy     #v_rst
        tst     b,y
        beq     pt2
        clr     b,y
        aslb
        clra
        tfr     d,y
        clr     ,y
        clr     1,y
        lsrb
pt2     lda     #64                     the table: BUF + 64 b
        mul
        addd    #BUF
        std     10,x
        puls    b
        andcc   #$BF
pt3     decb
        bpl     pt1
        stx     chain+1
        rts

* the data: the blocks of the data's window (DBLK), the LFOs' rows (VIBT, TREMT)
        INCLUDE fmdt.inc
* the voices' state
k_lev   FCB     $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF     the level its table was copied at ($FF none)
v_on    RMB     NV              live
v_lev   RMB     NV              level (1.5 dB steps)
v_vib   RMB     NV              the vibrato's row (0 none, 1 7 cents, 2 14)
v_trem  RMB     NV              the tremolo's (0 none, 1 1 dB, 2 4.8 dB)
v_rst   RMB     NV              its phase from 0 at the next patch
v_tab   RMB     NV*2            its base table's id
k_tab   RMB     NV*2            the id its table was copied from
v_base  RMB     NV*2            its step
v_step  RMB     NV*2            its step with the vibrato
vcur    RMB     1
hbits   RMB     1
evf     RMB     1
lev     RMB     1
vt      RMB     1               the LFOs' ticks
tt      RMB     1
vsgn    RMB     1
vabs    RMB     1
tmp     RMB     3
TICK_END
        IFGT    TICK_END-$7E00
        ERROR   the tick's code reaches the image's last 512 bytes
        ENDC
