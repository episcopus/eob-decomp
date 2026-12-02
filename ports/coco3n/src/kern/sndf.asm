* sndf.asm: character creation's music on the AdLib's voices (the FM experiment, tools/nfm.py): Westwood's AdLib
* driver's own music (game sound 14h) and click (4Ch), as the OPL2 played them, reduced on the host to what the 6809
* mixes in real time. In place of src/kern/sndm.asm (the Tandy design), with its requests and its entries: the start's
* C (src/rules/cptr.c c_snd_on) reads FMM.BIN into physical blocks $14 to $18 and $03, copies the low code to $0200
* and points the FIRQ at $0203.
*
* A voice is a 16-bit phase, stepped at each sample (a FIRQ every FM_LINES lines), its high byte (masked) the index
* into its table: one period of the voice as the chip makes it at that tick, 64 bytes in low RAM (BUF, the dungeon's
* view's map's room: no view while the start runs), or 128 for a low note of the intro (with 64, a low note's steps are
* heard). The live voices' blocks of code run one after another from the first; their sum, held to 0 to 255, goes to the
* DAC. There are two lists of blocks: the tick writes a new set of live voices into the one at rest, then turns chain's
* jump to it; a step that changes is written where its block is.
*
* In character creation each value goes from 0 (a voice's lowest point at the DAC's bottom, so that silence is the
* bottom: the stick's reads mute the sound there). The intro reads no stick: its values are about 128 (BIAS), a list's
* start takes the live voices' 128s off again, and silence is the DAC's middle, so that a level's change moves nothing
* but the wave.
*
* The tick (the AdLib driver's, 72.8 a second) runs in block $14 at $6000 with the samples going on under it: the
* start's request; a tick of each stream (the music's voices from 0, the click's the last): per voice its base table,
* level, step, vibrato and tremolo, or silence; then, for each live voice with an event or an LFO, its table copied
* from its base through its level's row of the levels' table (block $15 at $8000) where the base or the level (with the
* tremolo) changed, and its step with the vibrato; then a new list where the live voices changed. The streams and the
* base tables are the data's blocks (DBLK), one at a time in slot 5 ($A000).
*
* With INTRO defined it is the intro's (src/kern/intro.asm FM_SOUND): one stream, the whole intro's, which its snd_on
* asks for; the tick also counts the intro's clock.
        INCLUDE fmd.inc                 tools/nfm.py: NV (the voices), TICK_N, TICK_F, BIAS, VIB_N, TREM_N, the streams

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
BUF             EQU     $0C00           the voices' tables (NV of BUFN bytes)
CBLK            EQU     $14             the tick's block, in slot 3
VBLK            EQU     $15             the levels' table's, in slot 4
VOLW            EQU     $8000           its rows: level L's at VOLW + 256 L, the base value n at + 128 + n
DWIN            EQU     $A000           the data's window (slot 5)
VLEN            EQU     15              a voice's block of code
LLEN            EQU     3+NV*VLEN       a list: its start (ldx) and its blocks

        ORG     $0200
        jmp     sstop                   $0200: the sound off
* firq: a sample: each live voice's phase stepped, its table's value added; the sum to the DAC
firq    pshs    d,x,u
        lda     $FF93                   acknowledge
        dec     <tk
        beq     tick
chain   jmp     lstart                  (the live list's start)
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
        bne     chain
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
        bra     chain
* sstop: the sound off: the FIRQ masked, the timer stopped, the DAC at its bottom (silence; the intro's, its middle)
sstop   orcc    #$40
        clr     $FF93
        clr     $FF95
        clr     $FF94
        lda     $FF93
        lda     #DACOFF
        sta     $FF20
        rts
* the two lists: the last voice's block runs on into out (the first list's jumps there). A voice's block, as the tick
* writes it (vproto):
*       ldd     <phase                  5
*       addd    #step                   4
*       std     <phase                  5
*       anda    #mask                   2
*       ldu     #table                  3
*       ldb     a,u                     5
*       abx                             3
l1      RMB     LLEN                    (blocks fill a list from its end, its start before them)
l1e     jmp     out
l2      RMB     LLEN
l2e
out     tfr     x,d                     the sum, held to 0 to 255; bits 0 and 1 set (the RS-232 line's mark)
        tsta
        bne     sat
opt     orb     #3
        IFNDEF  INTRO
        stb     <m_dac
        tst     <S_BUSY
        bne     ox
        ENDC
        stb     $FF20
ox      puls    d,x,u
        rti
sat     bmi     sat0
        ldb     #$FF
        bra     opt
sat0    clrb
        bra     opt
lstart  ldx     #BIAS                   (no voice: before the first tick)
        jmp     out
SNDF_END
        IFGT    SNDF_END-$0400
        ERROR   the mixer's code passes $03FF
        ENDC

        ORG     $6000
* TICK: the request; the streams' tick; the voices' tables and steps; a new list where the live voices changed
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
        inc     chg
        ldx     #vrec
        ldb     #NV
tq4     clr     V_ON,x
        leax    VRLEN,x
        decb
        bne     tq4
tk1     ldu     #mstr
        lbsr    sread
        ldu     #cstr
        lbsr    sread
        lbsr    settle
        tst     chg
        beq     tk2
        lbsr    newlist
tk2     inc     tickn                   (the harness's: a tick done)
        rts

* a voice's record
V_ON    EQU     0               live
V_DIRTY EQU     1               an event since the last tick
V_VIB   EQU     2               the vibrato's row (0 none, 1 7 cents, 2 14)
V_TREM  EQU     3               the tremolo's (0 none, 1 1 dB, 2 4.8 dB)
V_LEV   EQU     4               level (1.5 dB steps)
V_RST   EQU     5               its phase from 0
V_TAB   EQU     6               word: its base table's id, bit 14 a long one (128 bytes)
K_TAB   EQU     8               word: the id its table was copied from
K_LEV   EQU     10              the level it was copied at ($FF none)
V_MASK  EQU     11              the index's mask
V_BASE  EQU     12              word: its step
V_STEP  EQU     14              word: its step with the vibrato
V_BLK   EQU     16              word: its block in the live list (0 none)
V_BUF   EQU     18              word: its table
V_PH    EQU     20              word: its phase's address
VRLEN   EQU     22

* a stream's record: live, its data block's index (DBLK), its next byte's address in DWIN (word), the ticks left with
* no event, its first voice's record (word), its voices, 1 to set S_MFLAG at its end; its start (the block's index, the
* address)
mstr    FCB     0,0,0,0,0
        FDB     vrec
        FCB     MUS_N,1,M_BLK
        FDB     M_ADDR
cstr    FCB     0,0,0,0,0
        FDB     vrec+(NV-1)*VRLEN
        FCB     1,0,C_BLK
        FDB     C_ADDR
S_V     EQU     5
S_N     EQU     7
S_FL    EQU     8
S_ST    EQU     9
* sstart: the stream X from its start, its voices silent and their tables to be copied again
sstart  lda     #1
        sta     ,x
        lda     S_ST,x
        sta     1,x
        ldd     S_ST+1,x
        std     2,x
        clr     4,x
        ldb     S_N,x
        ldx     S_V,x
        inc     chg
ss1     clr     V_ON,x
        lda     #$FF
        sta     K_LEV,x
        leax    VRLEN,x
        decb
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
        inc     chg
        ldb     S_N,u
        ldy     S_V,u
sr5     clr     V_ON,y
        leay    VRLEN,y
        decb
        bne     sr5
        tst     S_FL,u
        beq     sr9
        inc     <S_MFLAG
        bra     sr9
sr4     sta     hbits                   H: the voices with an event, from the stream's first
        ldy     S_V,u
sr6     lsr     hbits
        bcc     sr7
        bsr     event
sr7     leay    VRLEN,y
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

* event: the voice at Y's event from the stream (X, U as getb's)
event   bsr     getb
        ldb     #1
        stb     V_DIRTY,y
        tsta
        bmi     ev1
        sta     V_LEV,y                 E < 80h: its level
        rts
ev1     bita    #$08
        beq     ev2
        clr     V_ON,y                  its silence
        inc     chg
        rts
ev2     sta     evf
        bita    #$40
        beq     ev3
        bsr     getb                    the table (bits 0 to 9, 14: long), the vibrato (10, 11), the tremolo (12, 13)
        sta     tmp
        bsr     getb
        tfr     a,b
        lda     tmp
        anda    #$43
        std     V_TAB,y
        ldb     #$3F                    (the index's mask)
        bita    #$40
        beq     ev7
        ldb     #$7F
ev7     stb     V_MASK,y
        lda     tmp
        lsra
        lsra
        tfr     a,b
        anda    #$03
        sta     V_VIB,y
        lsrb
        lsrb
        andb    #$03
        stb     V_TREM,y
ev3     lda     evf
        bita    #$20
        beq     ev4
        bsr     getb                    the step
        sta     V_BASE,y
        bsr     getb
        sta     V_BASE+1,y
ev4     lda     evf
        bita    #$10
        beq     ev5
        inc     V_RST,y                 the phase from 0
ev5     lda     evf
        bita    #$01
        beq     ev6
        lbsr    getb                    the level
        sta     V_LEV,y
ev6     tst     V_ON,y
        bne     ev8
        inc     V_ON,y
        inc     chg
ev8     rts

* settle: each live voice with an event or an LFO: its table (its base through its level's row, the tremolo added, where
* either changed) and its step (the base, the vibrato added: base * |v| / 8192 either way), written where its block is;
* the LFOs on a tick
settle  ldx     #vrec
        lda     #NV
        sta     vcnt
st1     tst     V_ON,x
        lbeq    st9
        lda     V_DIRTY,x
        ora     V_VIB,x
        ora     V_TREM,x
        lbeq    st9
        clr     V_DIRTY,x
        lda     V_TREM,x                the level, the tremolo's levels added, 31 at most
        beq     st0
        ldb     #TREM_N
        mul
        addb    tt
        ldu     #TREMT
        lda     b,u
st0     adda    V_LEV,x
        cmpa    #31
        bls     st2
        lda     #31
st2     cmpa    K_LEV,x
        bne     st3
        ldu     V_TAB,x
        cmpu    K_TAB,x
        beq     st4
st3     sta     K_LEV,x
        lbsr    copy
st4     ldd     V_BASE,x                the step
        tst     V_VIB,x
        beq     st8
        lda     V_VIB,x
        ldb     #VIB_N
        mul
        addb    vt
        ldu     #VIBT
        lda     b,u
        bne     st5
        ldd     V_BASE,x
        bra     st8
st5     sta     vsgn
        bpl     st6
        nega
st6     sta     vabs
        ldb     V_BASE+1,x              base * |v| / 8192: (hi * v + (lo * v) / 256) / 32
        mul
        sta     tmp
        lda     V_BASE,x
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
st7     addd    V_BASE,x
st8     std     V_STEP,x
        ldu     V_BLK,x                 (no block yet: newlist's to write)
        beq     st9
        std     3,u
        lda     V_MASK,x
        sta     8,u
        tst     V_RST,x
        beq     st9
        clr     V_RST,x
        ldu     V_PH,x
        ldd     #0
        std     ,u
st9     leax    VRLEN,x
        dec     vcnt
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

* copy: the voice at X's table: its base (V_TAB) through level K_LEV's row; the key kept
copy    ldd     V_TAB,x
        std     K_TAB,x
        pshs    x
        anda    #$03
        pshs    b
        aslb                            the base's block (id / 128) and place ((id & 127) * 64)
        rola
        ldu     #DBLK
        lda     a,u
        sta     $FFA5
        puls    b
        andb    #$7F
        lda     #64
        mul
        addd    #DWIN
        pshs    d
        lda     K_LEV,x                 the row: VOLW + 256 K_LEV + 128
        adda    #VOLW/256
        ldb     #128
        tfr     d,y
        ldu     V_BUF,x
        lda     #4                      (turns of 16 bytes: 64, or 128 for a long one)
        ldb     V_TAB,x
        bitb    #$40
        beq     cp0
        lda     #8
cp0     sta     tmp
        puls    x
cp1     ldd     ,x                      (two bytes: A and B each through the row)
        lda     a,y
        ldb     b,y
        std     ,u
        ldd     2,x
        lda     a,y
        ldb     b,y
        std     2,u
        ldd     4,x
        lda     a,y
        ldb     b,y
        std     4,u
        ldd     6,x
        lda     a,y
        ldb     b,y
        std     6,u
        ldd     8,x
        lda     a,y
        ldb     b,y
        std     8,u
        ldd     10,x
        lda     a,y
        ldb     b,y
        std     10,u
        ldd     12,x
        lda     a,y
        ldb     b,y
        std     12,u
        ldd     14,x
        lda     a,y
        ldb     b,y
        std     14,u
        leax    16,x
        leau    16,u
        dec     tmp
        bne     cp1
        puls    x,pc

* newlist: the list at rest: the live voices' blocks from its end back, its start before them; then chain's jump to it
newlist clr     chg
        ldu     #l1e
        lda     which
        eora    #1
        sta     which
        beq     nl0
        ldu     #l2e
nl0     ldd     #BIAS
        std     nbase
        ldx     #vrec+(NV-1)*VRLEN
        lda     #NV
        sta     vcnt
nl1     ldd     #0
        tst     V_ON,x
        beq     nl3
        leau    -VLEN,u
        lda     #$DC                    ldd <phase
        ldb     V_PH+1,x
        std     ,u
        lda     #$C3                    addd #step
        sta     2,u
        ldy     V_STEP,x
        sty     3,u
        lda     #$DD                    std <phase
        std     5,u
        lda     #$84                    anda #mask
        ldb     V_MASK,x
        std     7,u
        lda     #$CE                    ldu #table
        sta     9,u
        ldy     V_BUF,x
        sty     10,u
        ldd     #$E6C6                  ldb a,u
        std     12,u
        lda     #$3A                    abx
        sta     14,u
        tst     V_RST,x
        beq     nl2
        clr     V_RST,x
        ldy     V_PH,x
        ldd     #0
        std     ,y
nl2     ldd     nbase
        subd    #BIAS
        std     nbase
        tfr     u,d
nl3     std     V_BLK,x
        leax    -VRLEN,x
        dec     vcnt
        bne     nl1
        lda     #$8E                    ldx #base
        sta     -3,u
        ldd     nbase
        std     -2,u
        leau    -3,u
        stu     chain+1
        rts

* the data: the blocks of the data's window (DBLK), the LFOs' rows (VIBT, TREMT)
        INCLUDE fmdt.inc
* the voices' records
vrec
        INCLUDE fmv.inc
chg     FCB     0               the live voices changed
which   FCB     0               the live list (0 the first, 1 the second)
tickn   FCB     0
hbits   RMB     1
evf     RMB     1
vcnt    RMB     1
nbase   RMB     2
vt      FCB     0               the LFOs' ticks
tt      FCB     0
vsgn    RMB     1
vabs    RMB     1
tmp     RMB     3
TICK_END
        IFGT    TICK_END-$7E00
        ERROR   the tick's code reaches the image's last 512 bytes
        ENDC
