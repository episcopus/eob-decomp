* snd.asm: the GIME timer shared by the palette split and the sound (step N8a, docs/PLAN.md 4.8), in the constant page
* ($FE00 to $FEED: the program's physical block, always seen, whatever the MMU holds; RAM, so the code is patched).
*
* The timer counts lines and interrupts (FIRQ) at each expiry, where it reloads itself from its registers. Nothing
* writes $FF94 but a start (sndp.asm resync): a write there starts the count again from the write (MAME's gime.cpp
* reset_timer), so the FIRQs write only $FF95, the count the next reload takes; the time a FIRQ takes then never
* lengthens an interval and the expiries keep the frame's time exactly (the count is n - s_k for n lines; s_k and F,
* the frame's lines, are measured at the boot: src/rules/rcom.asm calib). A frame's expiries start at line 2 (from
* the timeline's start: the vertical border at the boot or at a resync) and end at line 260 (LAST_LINE); the split is
* at line 182 (SPLIT_LINE: the interface's ten colours). While the tone sounds the expiries are every 3 lines (dense:
* 87 samples a frame, 5,240 a second), else only those three (sparse). The player (sndp.asm, at the vertical border)
* writes each frame's list a frame ahead: at the expiries it names, records: W n, the next in n expiries; L v, the
* count v to $FF95; S, the split; M1 and M0, the border's mark (on at the frame's last expiry, off at the next
* frame's first: the border's interrupt checks it); T step level, the tone; N, the frame's end: the other list, its
* first count to $FF95.
*
* The tone: the PC speaker's square wave (the player's) from a 16-bit phase stepped at each sample, its top bit the
* high or the low half: 2 + 8A or 2 on the DAC ($FF20 bits 7 to 2; bit 1, RS-232's output, kept 1), A the level
* (the swing the same as the first design's $82 +- 4A; silence at the bottom, the muted level: snd.inc SND_LOW). Its pitch is exact on average, as an edge timed for each half period would be, without the edges' scheduling
* around the split, which here cost more than the samples (docs/PLAN.md 4.8). ptr.asm's stick sets s_busy while it
* uses the DAC: the FIRQ then leaves it alone.
        INCLUDE snd.inc
NSHARED         EQU     6               the registers both palettes share (tools/npal.py NSHARED)
palb            EQU     $D4             n1.asm's: the sixteen below the split

        SECTION cpage

        EXPORT  firq,sbusy,sfree

* firq: an expiry: the records due, then the sample
firq    sta     fsa+1
        stb     fsb+1
        lda     $FF93                   acknowledge
        dec     <s_n
        beq     spec
dds     ldd     <s_ph
dinc    addd    #0                      (the step: T's)
        std     <s_ph
        bmi     dhi
dlo     lda     #SND_LOW                (the low half: the DAC's bottom)
        bra     dw
dhi     lda     #SND_LOW                (the high half: T's)
dw      sta     <s_dac
        tst     <s_busy
        bne     fsa
        sta     $FF20
fsa     lda     #0
fsb     ldb     #0
        rti
* spec: the list's records for this expiry, to its W or N
spec    stx     fsx+1
        ldx     <s_lp
rec     lda     ,x+
        beq     @w                      0 W n
        deca
        beq     @l                      1 L v
        deca
        beq     @s                      2 S
        deca
        beq     @m1                     3 M1
        deca
        beq     @m0                     4 M0
        deca
        beq     @t                      5 T step level
        cmpx    #LB                     6 N: the other list, its first count
        ldx     #LB
        blo     @n
        ldx     #LA
@n      lda     ,x+
        sta     $FF95
        lda     #1
@w2     sta     <s_n
        stx     <s_lp
fsx     ldx     #0
        bra     dds
@w      lda     ,x+
        bra     @w2
@l      lda     ,x+
        sta     $FF95
        bra     rec
@m1     lda     #1
        sta     <s_mark
        bra     rec
@m0     clr     <s_mark
        bra     rec
@t      ldd     ,x++
        std     dinc+1
        lda     ,x+
        sta     dhi+1
        bra     rec
@s      pshs    x,u                     the split: the interface's registers
        ldu     #palb+NSHARED
        pulu    d,x
        std     $FFB0+NSHARED
        stx     $FFB2+NSHARED
        pulu    d,x
        std     $FFB4+NSHARED
        stx     $FFB6+NSHARED
        pulu    d
        std     $FFB8+NSHARED           the tenth, $FFBF (the six shared: tools/npal.py NSHARED)
        puls    x,u
        bra     rec

* sbusy: ptr.asm's stick takes the DAC: the FIRQ leaves it alone; the sound off, SEL2 0 (the right port)
sbusy   lda     #1
        sta     <s_busy
        lda     $FF23
        anda    #$F7
        sta     $FF23
        lda     $FF03
        anda    #$F7
        sta     $FF03
        rts
* sfree: the mux (SEL1 0) to the DAC, its last sample back on it (not the stick's last trial, which the next sample
* would replace only at the next expiry: up to 80 lines in a silent frame), the sound on
sfree   lda     $FF01
        anda    #$F7
        sta     $FF01
        lda     <s_dac
        sta     $FF20
        clr     <s_busy
        lda     $FF23
        ora     #$08
        sta     $FF23
        rts
