* sndm.asm: character creation's sound (step N8b, docs/PLAN.md 4.8): the Tandy design (ports/dos/sound, the DOS port's
* SN.DAT) mixed in software on the 6-bit DAC, as the sound study chose for the musical scenes. The start runs before
* the dungeon's interrupts (src/kern/snd.asm, from the rules' r_boot), so it has the GIME's timer to itself: a FIRQ
* every 3 lines (5,233 a second, the count 3 - s_k: the boot's measure, src/rules/rcom.asm calib), nothing else.
*
* The sounds are streams of the chip's three tones as the DOS port's player writes them (tools/nsound.py start, from
* sndat.py's Player, SNPLAY.ASM call for call): each tick (72.8 a second: 71 or 72 samples) the tones it wrote, as
* the mixer's phase steps and amplitudes. The music is game sound 14h, the click 4Ch (FlashPanelIcon's). The tones are
* shared as the DOS player shares the chip's channels (Player.owns, release, claim_cost): each has an owner, none, the
* music or the click; a write takes a tone nobody holds, the click's from the music too; a click's tones go, as it
* starts, to the free tones first, then the music's, the lowest first; at a sound's end each tone it held goes to the
* other if that sounds there, else to nobody (silent). At the music's end S_MFLAG is set, as the DOS player sets the
* AdLib driver's script flag: character creation's WaitKeyOrPause starts it again.
*
* The sample's code runs from low RAM $0200 (the dungeon's draw list's room: no view while the start runs), copied
* there by the start (src/rules/cptr.c c_snd_on, which starts the timer) from the image's last 512 bytes; the data
* and the tick's code are physical blocks $14 and $15 (the levels' pool, which the start leaves alone), mapped in
* slots 3 and 4 ($6000 to $9FFF) for a tick and given back. The start's stick sets S_BUSY while it uses the DAC. The
* start's C asks through S_RQ: A1h the music, A2h the click, A3h silence (values no stray write of the start's makes).
        INCLUDE snd.inc

ph0             EQU     $00             the tones' phases (words)
ph1             EQU     $02
ph2             EQU     $04
tk              EQU     $06             samples to the next tick
tkf             EQU     $07             and its fraction (/256)
m_pos           EQU     $08             word: the music's next tick in its stream, 0 none
m_idle          EQU     $0A             ticks left with no write
e_pos           EQU     $0B             word: the click's, 0 none
e_idle          EQU     $0D
m_inc           EQU     $10             the music's steps (3 words), then its amplitudes (3 bytes)
m_amp           EQU     m_inc+6
e_inc           EQU     $19             the click's, by its own tones
e_amp           EQU     e_inc+6
m_saved         EQU     $22             slots 3 and 4 while a tick runs (word)
own             EQU     $24             each chip tone's owner (3 bytes): 0 none, 1 the music, 2 the click
sumtab          EQU     $28             the DAC's value for each set of tones in their high half (8 bytes)
S_RQ            EQU     $30             a request from the start's C: A1h the music, A2h the click, A3h silence
S_MFLAG         EQU     $31             the music ended (WaitKeyOrPause's script flag)
S_BUSY          EQU     $32             the start's stick has the DAC
cmap            EQU     $34             the click's tones: the chip tone of each (3 bytes)
m_dac           EQU     $37             the DAC's last sample
MIX_PAGE        EQU     $14             the data's first block
TICK_N          EQU     71              samples a tick, and a fraction (223/256: 5,233.3 / 72.82 = 71.87)
TICK_F          EQU     223

        ORG     $0200
        jmp     sstop                   $0200: the sound off (the start's C, src/rules/cptr.c c_snd_off; c_snd_on
*                                       starts it, the FIRQ's jump to firq, $0203)
* firq: a sample: the three phases stepped (the steps written into the code at a tick), their top bits an index into
* sumtab, its value to the DAC
firq    sta     fsa+1
        stb     fsb+1
        stx     fsx+1
        lda     $FF93                   acknowledge
        dec     <tk
        beq     tick
mix     ldd     <ph0
inc0    addd    #0
        std     <ph0
        ldd     <ph1
inc1    addd    #0
        std     <ph1
        ldd     <ph2
inc2    addd    #0
        std     <ph2
        clrb
        lda     <ph0
        lsla
        rolb
        lda     <ph1
        lsla
        rolb
        lda     <ph2
        lsla
        rolb
        ldx     #sumtab
        lda     b,x
        sta     <m_dac                  (the last sample: the stick's reads give it back, src/rules/cptr.c)
        tst     <S_BUSY
        bne     fsa
        sta     $FF20
fsa     lda     #0
fsb     ldb     #0
fsx     ldx     #0
        rti
* tick: the next tick's count; the data mapped and the tick's work done there (TICK); then the sample
tick    lda     <tkf
        adda    #TICK_F
        sta     <tkf
        lda     #TICK_N
        adca    #0
        sta     <tk
        pshs    y,u
        lda     $FFA3
        anda    #$3F
        ldb     $FFA4
        andb    #$3F
        std     <m_saved
        ldd     #MIX_PAGE*256+MIX_PAGE+1
        sta     $FFA3
        stb     $FFA4
        jsr     TICK
        ldd     <m_saved
        sta     $FFA3
        stb     $FFA4
        puls    y,u
        bra     mix
* sstop: the sound off: the FIRQ masked, the timer stopped, the DAC at its middle
sstop   orcc    #$40
        clr     $FF93
        clr     $FF95
        clr     $FF94
        lda     $FF93
        lda     #$82
        sta     $FF20
        rts
amp0    FCB     0                       the amplitudes in use
amp1    FCB     0
amp2    FCB     0
SNDM_END
        IFGT    SNDM_END-$0400
        ERROR   the mixer's code passes $03FF
        ENDC

        ORG     $6000
        INCLUDE sndmd.asm
SNDM_DATA_END

        ORG     $9B00
        IFGT    SNDM_DATA_END-$9B00
        ERROR   the streams reach the tick's code
        ENDC
* TICK: a request; the music's tick, then the click's, each taking the tones it writes; at a sound's end its tones
* given back; then the code's steps and the sums
TICK    lda     <S_RQ
        lbeq    run
        clr     <S_RQ
        cmpa    #$A1
        bne     @c2
        ldx     <m_pos                  A1h: the music from its start (a music that plays gives its tones back
        beq     @m                      first)
        lda     #1
        lbsr    rel
@m      ldd     #S_MUS
        std     <m_pos
        clr     <m_idle
        clr     <S_MFLAG
        clr     <m_amp
        clr     <m_amp+1
        clr     <m_amp+2
        lbra    run
@c2     cmpa    #$A2
        bne     @c3
        ldx     <e_pos                  A2h: the click from its start (one that plays gives its tones back first)
        beq     @k
        lda     #2
        lbsr    rel
@k      clrb                            its tones: the free first, then the music's, the lowest first (B the
        ldx     #cmap                   chip tones taken)
        bsr     pick
        bsr     pick
        bsr     pick
        ldd     #S_CLK
        std     <e_pos
        clr     <e_idle
        clr     <e_amp
        clr     <e_amp+1
        clr     <e_amp+2
        bra     run
@c3     cmpa    #$A3
        bne     run
        ldx     #m_pos                  A3h: silence
@z      clr     ,x+
        cmpx    #own+3
        blo     @z
        bra     run
* pick: the next of the click's tones (X) to the lowest chip tone not in B (bit 0 tone 0) that nobody holds, else
* the music's; B gains it, X on
pick    pshs    b
        clra                            the owner sought: none, then the music
@po      ldu     #own
        ldb     #1
@pc      bitb    ,s
        bne     @pn
        cmpa    ,u
        bne     @pn
        orb     ,s
        stb     ,s
        tfr     u,d
        subd    #own
        stb     ,x+
        puls    b,pc
@pn      leau    1,u
        lslb
        cmpb    #8
        blo     @pc
        inca
        cmpa    #3
        blo     @po
        puls    b,pc
run     ldx     <m_pos                  the music's tick
        beq     @e
        ldu     #m_inc
        lda     <m_idle
        lbsr    step
        sta     <m_idle
        stx     <m_pos
        bne     @mw
        inc     <S_MFLAG                (its end: the script flag, its tones silent and given back)
        clr     <m_amp
        clr     <m_amp+1
        clr     <m_amp+2
        lda     #1
        lbsr    rel
        bra     @e
@mw     ldx     #own                    the tones it wrote and nobody holds are the music's
        lda     #1
@m0     lsrb
        bcc     @m1
        tst     ,x
        bne     @m1
        sta     ,x
@m1     leax    1,x
        cmpx    #own+3
        blo     @m0
@e      ldx     <e_pos                  the click's
        beq     @o
        ldu     #e_inc
        lda     <e_idle
        lbsr    step
        sta     <e_idle
        stx     <e_pos
        bne     @ew
        lda     #2                      (its end: its tones given back)
        lbsr    rel
        bra     @o
@ew     ldx     #cmap                   the chip tones of the click's tones it wrote are its
        ldu     #own
@e0     lsrb
        bcc     @e1
        lda     ,x
        pshs    b
        ldb     #2
        stb     a,u
        puls    b
@e1     leax    1,x
        cmpx    #cmap+3
        blo     @e0
* each chip tone: its owner's step and amplitude, none's silent
@o      clrb
@k0     ldx     #own
        lda     b,x
        beq     @none
        cmpa    #1
        bne     @clk
        ldx     #m_inc                  the music's tone b
        pshs    b
        lslb
        ldx     b,x
        puls    b
        ldu     #m_amp
        lda     b,u
        bra     @put
@clk    ldx     #cmap                   the click's tone whose chip tone is b
        clra
@f      cmpb    a,x
        beq     @g
        inca
        cmpa    #3
        blo     @f
        bra     @none
@g      ldx     #e_inc
        pshs    a,b
        lsla
        ldx     a,x
        puls    a,b
        ldu     #e_amp
        lda     a,u
        bra     @put
@none   ldx     #0
        clra
@put    ldu     #incs                   to the code's operand and the amplitude
        pshs    b
        lslb
        ldu     b,u
        stx     ,u
        puls    b
        ldu     #amp0
        sta     b,u
        incb
        cmpb    #3
        blo     @k0
        ldx     #sumtab                 sumtab[b0 b1 b2]: the high tones' amplitudes, times 4, and the RS-232 bit
        clrb
@t      clra
        bitb    #4
        beq     @t1
        adda    amp0
@t1     bitb    #2
        beq     @t2
        adda    amp1
@t2     bitb    #1
        beq     @t3
        adda    amp2
@t3     lsla
        lsla
        ora     #2
        sta     b,x
        incb
        cmpb    #8
        blo     @t
        rts
incs    FDB     inc0+1,inc1+1,inc2+1

* rel: the tones owned by A (1 the music, 2 the click) given to the other if it plays and sounds there (amplitude
* not 0), else to nobody
rel     ldx     #own
        clrb
@r      cmpa    b,x
        bne     @n
        pshs    a,b
        cmpa    #1
        bne     @fc
        ldu     <e_pos                  the music's: to the click, if it sounds there
        beq     @no
        ldu     #cmap
        clra
@cl     cmpb    a,u
        beq     @cs
        inca
        cmpa    #3
        blo     @cl
        bra     @no
@cs     ldu     #e_amp
        tst     a,u
        beq     @no
        lda     #2
        bra     @set
@fc     ldu     <m_pos                  the click's: to the music, if it sounds there
        beq     @no
        ldu     #m_amp
        tst     b,u
        beq     @no
        lda     #1
        bra     @set
@no     clra
@set    ldb     1,s
        sta     b,x
        puls    a,b
@n      incb
        cmpb    #3
        blo     @r
        rts

* step: one tick of a stream at X, A its idle ticks left, U its steps then its amplitudes. Out: A the idle ticks
* left, B the tones it wrote (bit 0 tone 0), X its next tick (0 at its end)
step    clrb
        tsta
        beq     @r
        deca
        rts
@r      lda     ,x+
        bne     @h
        lda     ,x+                     0 n: n ticks with no write, this one the first
        deca
        rts
@h      cmpa    #$80
        bne     @v
        ldx     #0
        clra
        rts
@v      sta     ,-s                     the steps written (bits 0 to 2), then the amplitudes (3 to 5)
        lsr     ,s
        bcc     @i1
        ldd     ,x++
        std     ,u
        ldb     #1
@i1     lsr     ,s
        bcc     @i2
        pshs    b
        ldd     ,x++
        std     2,u
        puls    b
        orb     #2
@i2     lsr     ,s
        bcc     @a0
        pshs    b
        ldd     ,x++
        std     4,u
        puls    b
        orb     #4
@a0     lsr     ,s
        bcc     @a1
        lda     ,x+
        sta     6,u
        orb     #1
@a1     lsr     ,s
        bcc     @a2
        lda     ,x+
        sta     7,u
        orb     #2
@a2     lsr     ,s
        bcc     @x
        lda     ,x+
        sta     8,u
        orb     #4
@x      leas    1,s
        clra
        rts
TICK_END
        IFGT    TICK_END-$9E00
        ERROR   the tick's code reaches the image's last 512 bytes
        ENDC
