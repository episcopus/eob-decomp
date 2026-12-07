* sndp.asm: the dungeon's sound player (step N8a, docs/PLAN.md 4.8), the PC speaker's driver (src/E1948.ASM) for its
* one voice. It runs from physical block SND_PAGE (the levels' pool's last; tools/nbake.py keeps every level below
* SND_ROOM there, n1.asm loadlvl reads no further), which the vertical border's IRQ maps in slot 3 to call it.
* START.IMG carries it (tools/bank.py), with its data from PCGAMESN.DAT (sndd.asm, tools/nsound.py asm: the songs in
* the CoCo's form, an E6's frequency word made its tone's phase step).
*
* border: the frame's mark checked (the border must fall between the last expiry of a frame and the first of the
* next: src/kern/snd.asm), else the timeline started again from here (resync); then frame: the next frame's list for
* the FIRQ. The ticks of the PC's driver (291 Hz: 53.89 lines, 862 in 12.4) that fall in the next frame, each one
* _SoundTick (1948:0050) for voice 0, the tone after it compared with the last: a change is a T record at the
* frame's sample (every 3 lines from line 2) at or after the tick. A song asked for (S_REQ, from the rules' k_snd)
* starts at the frame's first tick, as StartSound's (1948:0418) at the driver's next. The tone is a phase step for a
* sample of 3 lines (5,240 a second), a pitch over 2.6 kHz an octave down as often as needed (made so in the data);
* its level is the one the request gave (the distance's: the rules). A frame with the tone sounding at any point is
* dense (a sample every 3 lines), else sparse (the split and the frame's ends only).
        INCLUDE snd.inc

TICK16          EQU     862             the driver's tick in lines, 12.4 (12,288 counts of 279.365 ns: 1024/19 lines)

        ORG     SND_BASE
* border: from irq (n1.asm): the mark (src/kern/snd.asm M1, M0), then the next frame's list
border  lda     <s_mark
        bne     frame
* resync: the timeline from here: the first expiry at the split (SPLIT_LINE), then a sparse frame's end, in list A
resync  orcc    #$40
        inc     <s_syncs
        lda     #SPLIT_LINE
        suba    <s_k
        sta     $FF95
        clr     $FF94                   (the count from here: the only write of $FF94)
        lda     <s_c78
        sta     $FF95                   (the reload at the split's: to the frame's last)
        ldx     #LA+1
        ldd     #$0201                  S, L the wrap's count, W 1; M1, N
        std     ,x++
        lda     <s_wrap
        ldb     #0
        std     ,x++
        ldd     #$0103
        std     ,x++
        lda     #6
        sta     ,x
        ldd     #LA+1
        std     <s_lp
        lda     #1
        sta     <s_n
        ldd     #LB
        std     <s_lb
        andcc   #$BF
* frame: the ticks of the next frame into EV, then its list into s_lb
frame   ldx     #EV
        stx     ev_p
        lda     o_inc
        ora     o_inc+1
        sta     o_on0
@t      ldd     <s_tph
        cmpd    <s_f16
        bge     @e
        lbsr    tick
        ldd     <s_tph
        addd    #TICK16
        std     <s_tph
        bra     @t
@e      subd    <s_f16
        std     <s_tph
        lda     #$FF
        sta     [ev_p]
        ldu     <s_lb
        tst     o_on0                   dense: the tone on at the start, or put on by a change
        bne     dense
        ldx     #EV
@d      lda     ,x
        cmpa    #$FF
        beq     sparse
        ldd     1,x
        bne     dense
        leax    4,x
        bra     @d
sparse  lda     <s_c180                 the first's count; M0, L 78's, W 1; S, L the wrap's, W 1; M1, N
        sta     ,u+
        ldd     #$0401
        std     ,u++
        lda     <s_c78
        ldb     #0
        std     ,u++
        ldd     #$0102
        std     ,u++
        ldd     #$0100
        std     ,u
        lda     <s_wrap
        sta     1,u
        clr     2,u
        ldd     #$0103
        std     3,u
        lda     #6
        sta     5,u
        bra     done
dense   lda     <s_c3                   the first's count (3 lines); M0, the tone's at sample 0
        sta     ,u+
        lda     #4
        sta     ,u+
        ldx     #EV
        ldy     #SPT
        clr     ,-s                     (the sample now)
@z      lda     ,x
        bne     @nx
        bsr     putt
        bra     @z
@nx     lda     ,x                      the next stop: a change's sample or a record's
        cmpa    ,y
        bls     @st
        lda     ,y
@st     tfr     a,b
        subb    ,s
        sta     ,s
        clr     ,u+                     W n
        stb     ,u+
@ze     lda     ,x                      the changes there
        cmpa    ,s
        bne     @sp
        bsr     putt
        bra     @ze
@sp     lda     ,y                      and the record there
        cmpa    ,s
        bne     @nx
        lda     1,y
        sta     ,u+
        cmpa    #1
        bne     @n3
        lda     <s_wrap
        sta     ,u+
        bra     @nr
@n3     cmpa    #3
        bne     @nr
        lda     #6
        sta     ,u+
        bra     @end
@nr     leay    2,y
        bra     @nx
@end    leas    1,s
done    ldd     <s_lb
        eorb    #LB
        std     <s_lb
        inc     <s_frm
        rts
* putt: X's change as a T record at U
putt    lda     #5
        sta     ,u+
        ldd     1,x
        std     ,u++
        lda     3,x
        sta     ,u+
        leax    4,x
        rts

tick    ldd     <S_REQ                  a song asked for: its address here (the rules' g_snd_song), its level
        cmpa    #$FF
        beq     @run
        std     v_p
        ldd     #$FFFF
        std     <S_REQ
        lda     <S_LEV
        sta     v_hi
        inc     <s_nst
        lda     #1
        sta     v_rn
        sta     v_play
        sta     v_mul
        clr     v_dur
        clr     v_dur+1
@run    tst     v_play
        lbeq    out
        tst     v_rn
        lbeq    rest
        ldx     v_p
rd      lda     ,x
        bmi     cmd
        cmpa    #$5F
        lbhi    endv                    (60h to 7Fh: muted for good, 1948:010B)
        tfr     a,b
        clra
        lslb
        rola
        ldy     #S_INC
        ldd     d,y
        bra     tone
cmd     ldy     #v_r1
        cmpa    #$CE                    CE, D2: a loop's end
        beq     loop
        cmpa    #$CD                    CD, D1: its count (0 is 1)
        beq     setb
        cmpa    #$E2                    E2: the length's multiplier (0 is 1)
        bne     @a
        ldy     #v_mul
        bra     setb
@a      leay    1,y
        cmpa    #$D2
        beq     loop
        cmpa    #$D1
        beq     setb
        cmpa    #$E6                    E6: a note by its step (the CoCo's form)
        bne     @e8
        leax    2,x
        ldd     -1,x
tone    beq     @z
        std     v_inc
        lda     #1
        sta     v_on
        bra     @d
@z      clr     v_on
@d      ldb     1,x                     the duration: (d + 1) * multiplier - 1
        leax    2,x
        incb
        lda     v_mul
        mul
        subd    #1
        std     v_dur
        stx     v_p
        clr     v_rn
        bra     out
@e8     ldb     1,x
        cmpa    #$E8
        bne     @e9
        negb                            (no clamp: 1948:0228)
        addb    v_mul
        bra     @m
@e9     cmpa    #$E9
        bne     endv
        addb    v_mul
        bvc     @m
        ldb     #$FF                    (only a signed overflow saturates: 1948:0242)
@m      stb     v_mul
        bra     skip2
loop    dec     ,y
        bne     @j
        leax    3,x
        lbra    rd
@j      ldd     1,x                     back to its place + 1 - the word
        pshs    d
        tfr     x,d
        addd    #1
        subd    ,s++
        tfr     d,x
        lbra    rd
setb    ldb     1,x
        bne     @s
        incb
@s      stb     ,y
skip2   leax    2,x
        lbra    rd
endv    clr     v_on                    the song's end: the voice off, and with it the song (gVoiceCount 1)
        clr     v_play
        bra     out
rest    ldd     v_dur                   checkRestart: the note held while the count is 0 or more, or -1
        subd    #1
        std     v_dur
        bpl     out
        cmpd    #$FFFF
        beq     out
        lda     #1
        sta     v_rn
* out: the tone after the tick; a change into EV, at the first sample at or after the tick (sample i at line 2 + 3i:
* i = line / 3, as (line * 171) >> 9, at most 86)
out     ldb     #SND_LOW
        pshs    b
        ldd     #0
        tst     v_on
        beq     @c
        lda     v_hi
        sta     ,s
        ldd     v_inc
@c      cmpd    o_inc
        bne     @p
        cmpd    #0
        beq     @x
        lda     ,s
        cmpa    o_hi
        beq     @x
        ldd     o_inc
@p      std     o_inc
        ldx     ev_p
        std     1,x
        lda     ,s
        sta     o_hi
        sta     3,x
        ldd     <s_tph
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        pshs    a
        lda     #171
        mul
        tst     ,s+
        beq     @n
        adda    #171
@n      lsra
        cmpa    #86
        bls     @i
        lda     #86
@i      sta     ,x
        leax    4,x
        stx     ev_p
@x      leas    1,s
        rts

* the voice and the frame's work (from $6E00 on: the levels' loads leave them; tools/nbake.py SND_READ)
v_p     FDB     0                       the voice: its place in the song
v_rn    FCB     0                       gVoiceReadNext
v_play  FCB     0                       gPlaying (voice 0's song not ended)
v_mul   FCB     0                       gVoiceLengthMul
v_r1    FCB     0                       gVoiceRepeat1, gVoiceRepeat2: never reset (1948:007C)
v_r2    FCB     0
v_dur   FDB     0                       gVoiceDuration
v_on    FCB     0                       the speaker's gate (port 61h's bits)
v_inc   FDB     0                       its pitch (channel 2's divisor, as the phase's step)
v_hi    FCB     SND_LOW                 the song's level
o_inc   FDB     0                       the tone the last record gave (0 off)
o_hi    FCB     SND_LOW
ev_p    FDB     0                       the next event in EV
o_on0   FCB     0                       the tone sounded at the frame's start
EV      RMB     4*6+1                   the frame's changes: the sample, the step, the level; $FF after the last
SPT     FCB     60,2,85,1,86,3          the dense frame's records but the tone's: the split, the wrap's count, M1 and N

        INCLUDE sndd.asm
        IFGT    S_CODE_END-S_DATA
        ERROR   the player's code reaches its songs
        ENDC
