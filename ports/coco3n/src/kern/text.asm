* text.asm: the message window (step N4b, docs/PLAN.md 4.4): the text console's DrawText (1DE7:060A) and
* DrawTextLine (1DE7:03B2) for text window 7, transcribed from tools/nui.py TextWindow, the model the host
* port's walk proves (nui.py walk).
*
* The window: gRegions[7], x 8 to 279, lines 179 to 196, three lines of the 6 by 6 font, 45 characters a
* line; the text in gTextAttr1 (0Fh) on gTextAttr2 (0Ch), VGA colours turned into slots by ui.asm's solid
* tables (the interface's, below the split). A line past the third scrolls the window up one font height
* (a copy of lines 185 to 196 to 179) and fills the last line. Every line is drawn on both screens, so
* the window never depends on which one is shown.
*
* The window's sizes in pixels become character counts here (the font is 6 wide, the window 272):
* (n) * 6 <= 272 is n <= 45, (n) * 6 >= 272 is n >= 46, 272 - 6 >= (n) * 6 is n <= 44, and
* 272 - 6 < 6 * col is col >= 45; a cursor row past the second (18 - 6 < 6 * row) is row >= 3.
* gTextRow only grows in the original (an int); from 3 on every row acts the same, so it stops at 3 here.
*
* This code lives in the interface's data page (PHYS_UI, at $3800 while the interface draws; tools/bank.py
* moves it there from GAME.BIN): it runs only between uion and uioff (ui.asm umsg).

        INCLUDE level.inc
        INCLUDE ui.inc

        SECTION uitext
        EXPORT  tinit,tdraw,m_block,m_step
        IMPORT  uion,fillr,utext

SCR             EQU     $6000
u_x             EQU     $1030           ui.asm's: utext's corner (u_x a word), colours
u_y             EQU     $1032
u_col           EQU     $1036
u_bg            EQU     $1037
u_scr           EQU     $103D

T_LEFT          EQU     8               the window in pixels
T_TOP           EQU     179
T_CHARS         EQU     45              the characters a line holds

t_col           EQU     $1800           gTextCol
t_row           EQU     $1801           gTextRow (to 3)
t_a1            EQU     $1802           gTextAttr1: the text's colour
t_a2            EQU     $1803           gTextAttr2: the fill's
t_lc            EQU     $1804           DrawText's col
t_wl            EQU     $1805           its word's length
t_ll            EQU     $1806           its line's
t_stop          EQU     $1807           the last byte was read (bit 7)
t_p             EQU     $1808           word: the string's next byte
t_nl            EQU     $180A           dline: a new line after
t_n             EQU     $180B           dline: the length
t_s             EQU     $180C           word: dline: the text
t_k             EQU     $180E           2: scroll's counts
t_ln            EQU     $1810           DrawText's line (to $188F)
t_wd            EQU     $1890           and word (to $190F)

* the game's strings (the PC's literals)
m_block FCC     "You can't go that way."        MoveBlocked (0ACD:0008)
        FCB     $0D,0
m_step  FCB     $0D,0                           MoveParty (122E:0001), ds:5AB5

* tinit: SetTextWindow(7) as EnterMapScreen leaves it: the cursor at (0, 0), the record's colours
tinit   clr     t_col
        clr     t_row
        ldd     #$0F0C
        std     t_a1
        rts

* tdraw: DrawText: X = a string, 0-ended
tdraw   stx     t_p
        clr     t_wl
        clr     t_ll
        clr     t_stop
        lda     t_col
        sta     t_lc
@next   tst     t_stop
        lbne    @end
        ldx     t_p
        lda     ,x+
        stx     t_p
        tsta                            (stx set the flags from X)
        lbeq    @end
        bita    #$80
        beq     @c
        anda    #$7F
        inc     t_stop
@c      cmpa    #$0D
        bne     @n1
        lda     #1                      0Dh: the line ends
        lbsr    commit
        clr     t_lc
        bra     @next
@n1     cmpa    #$02
        beq     @at
        cmpa    #$06
        bne     @n2
@at     pshs    a                       02h, 06h: the next byte is the fill's or the text's colour
        clra
        lbsr    commit
        lda     t_col
        sta     t_lc
        ldx     t_p
        ldb     ,x+
        stx     t_p
        puls    a
        cmpa    #$02
        bne     @a1
        stb     t_a2
        bra     @next
@a1     stb     t_a1
        bra     @next
@n2     cmpa    #$09
        bne     @n3
        clra                            09h: the next byte is the column
        lbsr    commit
        ldx     t_p
        lda     ,x+
        stx     t_p
        cmpa    #T_CHARS
        blo     @t1
        clra
@t1     sta     t_col
        sta     t_lc
        bra     @next
@n3     cmpa    #$13
        bne     @n4
        ldx     t_p                     13h: spaces to the column the next byte gives
        lda     ,x+
        stx     t_p
        suba    t_col
        lbls   @next
        tfr     a,b
        lda     t_wl
        ldx     #t_wd
        leax    a,x
        lda     #$20
@pad    sta     ,x+
        inc     t_wl
        decb
        bne     @pad
        lda     t_lc
        adda    t_wl
        sta     t_lc
        lbsr    catw
        lbra    @next
@n4     cmpa    #$20
        bne     @n5
        lda     t_wl                    a space: the word joins the line, or the line is drawn and the
        adda    t_lc                    word starts the next
        cmpa    #T_CHARS
        bhi     @s2
        cmpa    #T_CHARS-1
        bhi     @s1
        tsta
        beq     @s1
        lbsr    addsp
@s1     lda     t_wl
        adda    t_lc
        sta     t_lc
        lbsr    catw
        lbra    @next
@s2     lda     t_wl
        beq     @s3
        cmpa    #T_CHARS-1
        bhi     @s3
        lbsr    addsp
@s3     lda     #1
        lbsr    drawl
        lda     t_wl
        sta     t_lc
        lbsr    catw
        lbra    @next
@n5     ldb     t_wl                    any other byte joins the word; a word as wide as the window is
        cmpb    #T_CHARS+1              drawn on its own first
        blo     @o1
        pshs    a
        tst     t_ll
        beq     @o2
        lda     #1
        lbsr    drawl
@o2     lbsr    catw
        lda     #1
        lbsr    drawl
        clr     t_lc
        puls    a
@o1     ldb     t_wl
        ldx     #t_wd
        abx
        sta     ,x
        inc     t_wl
        lbra    @next
@end    lda     t_wl                    the rest: on the line if it fits with a character to spare
        ora     t_ll
        beq     @x
        lda     t_wl
        adda    t_lc
        cmpa    #T_CHARS-1
        bhi     @e2
        bsr     catw
        clra
        bra     drawl
@e2     lda     #1
        bsr     drawl
        clra
        bra     draww
@x      rts

* commit: a control code's flush, A = the new line flag of the last draw: the line with the word if
* they fit, else the line and then the word
commit  pshs    a
        lda     t_wl
        adda    t_lc
        cmpa    #T_CHARS
        bhi     @no
        bsr     catw
        puls    a
        bra     drawl
@no     lda     #1
        bsr     drawl
        puls    a
        bra     draww

* addsp: a space on the word
addsp   ldb     t_wl
        ldx     #t_wd
        abx
        lda     #$20
        sta     ,x
        inc     t_wl
        rts

* catw: the word on the end of the line, the word emptied
catw    ldb     t_wl
        beq     @x
        ldx     #t_wd
        ldu     #t_ln
        lda     t_ll
        leau    a,u
@c      lda     ,x+
        sta     ,u+
        decb
        bne     @c
        lda     t_ll
        adda    t_wl
        sta     t_ll
        clr     t_wl
@x      rts

* drawl, draww: the line or the word through dline (A = its new line flag), then emptied
drawl   ldx     #t_ln
        ldb     t_ll
        clr     t_ll
        bra     dline
draww   ldx     #t_wd
        ldb     t_wl
        clr     t_wl

* dline: DrawTextLine: X = a text, B = its length, A = 1 for a new line after it
dline   sta     t_nl
        stb     t_n
        clr     b,x
        stx     t_s
        lda     #PHYS_SCRA
@scr    sta     u_scr
        lbsr    uion
        lda     t_row
        cmpa    #3
        blo     @pl
        bsr     scroll                  past the last line: the window up a line, the text on the last
        ldd     #T_LEFT
        std     u_x
        lda     #T_TOP+12
        bra     @dr
@pl     lda     t_col                   else at the cursor
        ldb     #6
        mul
        addd    #T_LEFT
        std     u_x
        lda     t_row
        ldb     #6
        mul
        addb    #T_TOP
        tfr     b,a
@dr     sta     u_y
        ldd     t_a1
        sta     u_col
        stb     u_bg
        ldx     t_s
        lbsr    utext
        lda     u_scr
        cmpa    #PHYS_SCRA
        bne     @cur
        lda     #PHYS_SCRB
        bra     @scr
@cur    lda     t_nl                    the cursor
        bne     @nl
        lda     t_row
        cmpa    #3
        blo     @adv
        lda     #2                      after a scroll: the last line
        sta     t_row
@adv    lda     t_col
        adda    t_n
        sta     t_col
        cmpa    #T_CHARS
        blo     @x
@nl     clr     t_col
        lda     t_row
        cmpa    #3
        bhs     @x
        inc     t_row
@x      rts

* scroll: lines 185 to 196 of the window to 179 (bytes 4 to 139 of each), and the last line filled
scroll  ldx     #SCR+(T_TOP+6)*160+4
        ldu     #SCR+T_TOP*160+4
        lda     #12
        sta     t_k
h63sc           EQU     *               (src/boot/p6309.asm: a 6309's patch from here to h63sce)
@ln     lda     #17                     68 words, four at a time
        sta     t_k+1
@w      ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        dec     t_k+1
        bne     @w
        leax    160-136,x
        leau    160-136,u
        dec     t_k
        bne     @ln
h63sce          EQU     *
        lda     t_a2
        sta     u_col
        ldx     #T_LEFT
        ldy     #T_LEFT+271
        ldd     #(T_TOP+12)*256+T_TOP+17
        lbra    fillr

        ENDSECTION
