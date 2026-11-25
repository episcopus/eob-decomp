* inv.asm: the inventory (step N4d, docs/PLAN.md 4.4): RedrawMember (1547:0991) case 1, transcribed from
* tools/nui.py's model (redraw_inventory and what it calls), which the host port's shots prove (nui.py
* inventory: opened, each member's, closed, every state it shows).
*
* The PC copies INVENT's panel (page 2, x 176 to 319, lines 0 to 167) and draws on it: the portrait at (B5h,
* 3), the name in shadowed text, the hit points (text, or the bar with gBarGraphsOn), the food bar, the
* status line, each of the 27 places' icons (none in the quiver, which shows its count; a ring 4 pixels up
* and left), then the quiver's frame and the cursor's place's. Here the panel is INVENT's area as the GIME
* shows it by the solid rule, encoded by lines (tools/nui.py encode_panel: bytes as they are, runs, and
* copies of the line above, 1.5 KB for 12 KB), drawn by idec; the rest through ui.asm's primitives.
* Closing it (irest) draws the play screen's own pixels of the area back the same way, then the blocks.
*
* This code lives in the inventory's page (PHYS_UIC) at $4000 with its data (I_ symbols, tools/nui.py
* ui_bake) and some of the item icons, put there by tools/bank.py; n1.asm's bank maps the page beside the
* interface's data page.
* ushape maps a shape's page at $4000, so the shapes are drawn through ui.asm's ushp, which maps this page
* back before it returns.

        INCLUDE level.inc
        INCLUDE ui.inc
        INCLUDE inv.inc

        SECTION uicode
        EXPORT  iinit,idraw,irest,itails
        IMPORT  ushp,utext,fillr,upanel,uhptx,itoa,div,vline

SCR             EQU     $6000
PARTY           EQU     $1700           ui.asm's party table: a member's 32 bytes
P_STATUS        EQU     0
P_NAME          EQU     1
P_HP            EQU     12
P_MAXHP         EQU     13
P_EFF           EQU     22
P_MDF           EQU     24
P_ME0           EQU     25
P_PORT          EQU     26
P_SPELL         EQU     PARTY+192       gPartySpellFlags
P_BARS          EQU     PARTY+193       gBarGraphsOn
p_sel           EQU     $1B08           ptr.asm's: gInventoryMember
PANEL_FILL      EQU     $84             SetUiPalette's VGA colours (src/EOV2.C:473)
PANEL_HI        EQU     $82
PANEL_SH        EQU     $87
BAR_EMPTY       EQU     $85
ALT_FILL        EQU     $B4
NO_ITEM         EQU     $FF
* ui.asm's
u_x             EQU     $1030
u_y             EQU     $1032
u_col           EQU     $1036
u_bg            EQU     $1037
u_solid         EQU     $104E
u_pa            EQU     $104F
u_pb            EQU     $1050
u_pf            EQU     $1051
u_pnf           EQU     $1052
b_p             EQU     $1054
u_buf           EQU     $1070
* this file's
i_row           EQU     $19D4           idraw: the place
i_fr            EQU     $19D5           irow: its frame drawn
i_kind          EQU     $19D6           irow: its kind (gInvSlotKind)
i_x             EQU     $19D7           word: irow's place, ishadow's text
i_y             EQU     $19D9
i_ln            EQU     $19DA           idec: lines left
i_left          EQU     $19DB           idec: the line's bytes left
i_n             EQU     $19DC           idec: the operation's
i_bx            EQU     $19DD           word: ibar's corner
i_by            EQU     $19DF
i_val           EQU     $19E0           word: ibar's value
i_max           EQU     $19E2           word
i_c             EQU     $19E4           ibar's filled colour, ishadow's text colour
i_part          EQU     $19E5           word
i_str           EQU     $19E7           word
i_bg            EQU     $19E9           ishadow's first shadow's background
i_p             EQU     $19EA           word: the member's inventory
i_st            EQU     $19EC           a bar's state
i_sz            EQU     $19ED           a place's box (gInvSlotBoxSize)
i_r2            EQU     $19EE           irow's place

* iinit: the party's first inventories from I_INIT, the blocks on screen
iinit   ldx     #I_INIT
        ldu     #INV
@c      ldd     ,x++
        std     ,u++
        cmpu    #INV+6*32
        blo     @c
        clr     i_mode
        clr     i_req
        clr     i_cur
        rts

* irest: the play screen's own pixels of the inventory's area on the screen u_scr (the blocks go over them),
* read from their page (I_PFPG) mapped at $2000 for the while
irest   lda     #I_PFPG
        sta     $FFA1
        ldx     #I_PF
        lbsr    idec
        lda     #PHYS_UI
        sta     $FFA1
        rts

* itails: what RestorePortraitPanel leaves below each block whose frame is plain (no outline: effectFlags
* 302h, mDF, mE0; no hatch: 4C8h, gPartySpellFlags 30h): its sides' last two lines, y + 50 and 51, in 0Ch
* (tools/nui.py tailed: the PC copies page 2's whole area once; later blocks copy their 50 lines)
itails  clr     i_row
@m      lda     i_row
        ldb     #32
        mul
        addd    #PARTY
        tfr     d,x
        lda     P_STATUS,x
        bita    #1
        lbeq    @nx
        ldd     P_EFF,x
        anda    #$07
        andb    #$CA
        lbne    @nx
        tsta
        lbne    @nx
        tst     P_MDF,x
        lbne    @nx
        tst     P_ME0,x
        lbne    @nx
        lda     P_SPELL
        bita    #$30
        lbne    @nx
        lda     #$0C
        sta     u_col
        ldb     i_row
        lsrb
        ldx     #tly
        lda     b,x
        sta     i_y
        ldx     #184
        lda     i_row
        bita    #1
        beq     @l
        ldx     #256
@l      stx     i_x
        lda     i_y
        tfr     a,b
        incb
        lbsr    vline
        ldd     i_x
        addd    #63
        tfr     d,x
        lda     i_y
        tfr     a,b
        incb
        lbsr    vline
@nx     inc     i_row
        lda     i_row
        cmpa    #6
        blo     @m
        rts
tly     FCB     52,104,156              gMemberFrameY + 50

* idec: the area encoded at X (tools/nui.py encode_panel) to the screen u_scr: x 176 to 319, lines 0 to 167
idec    ldu     #SCR+88
        lda     #168
        sta     i_ln
@ln     lda     #72
        sta     i_left
@op     lda     ,x+
        bmi     @up
        bita    #$40
        bne     @run
        inca                            00h + n - 1: n bytes as they are
        bsr     @sub
@lt     ldb     ,x+
        stb     ,u+
        dec     i_n
        bne     @lt
        bra     @nx
@run    anda    #$3F                    40h + n - 1: a byte n times
        inca
        bsr     @sub
        ldb     ,x+
@rr     stb     ,u+
        dec     i_n
        bne     @rr
        bra     @nx
@up     anda    #$7F                    80h + n - 1: n bytes as on the line above
        inca
        bsr     @sub
@uu     ldb     -160,u
        stb     ,u+
        dec     i_n
        bne     @uu
@nx     tst     i_left
        bne     @op
        leau    160-72,u
        dec     i_ln
        bne     @ln
        rts
@sub    sta     i_n                     A = n: the line's bytes left less n
        ldb     i_left
        pshs    a
        subb    ,s+
        stb     i_left
        rts

* idraw: RedrawMember case 1 for gInventoryMember (p_sel) on the screen u_scr (interface mode, this page at $4000)
idraw   lda     p_sel
        ldb     #32
        mul
        addd    #PARTY
        std     b_p
        tfr     d,x
        lda     P_STATUS,x              MemberIs(who, 1)
        bita    #1
        lbeq    @x
        lda     p_sel
        ldb     #32
        mul
        addd    #INV
        std     i_p
        ldx     #I_BG                   INVENT's panel
        lbsr    idec
        clr     u_solid                 DrawMemberPortrait at (B5h, 3): dead, or the portrait and below 1 hit
        ldx     b_p                     point the unconscious face (the invisible one's fill is gPanelMode 0's)
        lda     P_HP,x
        cmpa    #-10
        bne     @nd
        ldx     #U_SMALL
        lbsr    @pt
        bra     @nm
@nd     ldb     P_PORT,x
        lda     #3
        mul
        ldx     #U_PORTS
        abx
        lbsr    @pt
        ldx     b_p
        lda     P_HP,x
        cmpa    #1
        bge     @nm
        ldx     #U_SMALL+3
        lbsr    @pt
@nm     ldx     b_p                     the name, shadowed: 6 when poisoned or paralysed, else 0Fh
        lda     #$0F
        ldb     P_STATUS,x
        bitb    #6
        beq     @c
        lda     #6
@c      sta     i_c
        lda     #PANEL_FILL
        sta     i_bg
        ldd     #$DB
        std     i_x
        lda     #6
        sta     i_y
        leax    P_NAME,x
        lbsr    ishadow
        ldd     #$FA                    DrawMemberHp at (FAh, 10h): "%3d of %-3d" in 0Ch on the fill, or the bar
        std     u_x
        std     i_bx
        lda     #$10
        sta     u_y
        sta     i_by
        tst     P_BARS
        bne     @hb
        lda     #$0C
        sta     u_col
        lda     #PANEL_FILL
        sta     u_bg
        lbsr    uhptx
        bra     @fd
@hb     ldx     b_p                     hp + 10 against maxHp + 10, its state's colour (gHpBarColours)
        ldb     P_HP,x
        sex
        addd    #10
        std     i_val
        ldb     P_MAXHP,x
        sex
        addd    #10
        std     i_max
        ldx     #3
        lbsr    div
        clr     i_st
        cmpd    i_val
        ble     @s1
        lda     #1
        sta     i_st
@s1     ldd     i_val
        cmpd    #10
        bgt     @s2
        lda     #2
        sta     i_st
@s2     lbsr    ibarc
@fd     ldx     i_p                     DrawMemberFood at (FAh, 19h): the food against 100 (gFoodBarColours)
        ldb     I_FOOD,x
        clr     i_st                    the state: 1 under 21h, 2 under 14h
        cmpb    #$21
        bhs     @f1
        inc     i_st
        cmpb    #$14
        bhs     @f1
        inc     i_st
@f1     clra
        std     i_val
        ldd     #100
        std     i_max
        lda     #$19
        sta     i_by
        lbsr    ibarc
        ldx     b_p                     the status line at y 9Eh in 6 on the other fill
        lda     P_HP,x
        cmpa    #-10
        bne     @un
        ldx     #sdead
        ldd     #$F7
        bra     @sl
@un     cmpa    #-9
        blt     @ps
        cmpa    #0
        bgt     @ps
        ldx     #sunc
        ldd     #$E2
        bra     @sl
@ps     ldb     P_STATUS,x
        bitb    #2
        beq     @pa
        lda     P_EFF+1,x
        bita    #$80
        beq     @po
        ldx     #sslow
        ldd     #$DC
        bra     @sl
@po     ldx     #spois
        ldd     #$EB
        bra     @sl
@pa     bitb    #4
        beq     @it
        ldx     #spar
        ldd     #$E8
@sl     std     i_x
        lda     #$9E
        sta     i_y
        lda     #6
        sta     i_c
        lda     #ALT_FILL
        sta     i_bg
        lbsr    ishadow
@it     clr     i_row                   DrawItemRow for each place, then the quiver's frame and the cursor's
@ir     lda     i_row
        clrb
        bsr     irow
        inc     i_row
        lda     i_row
        cmpa    #27
        blo     @ir
        lda     #16
        ldb     #1
        bsr     irow
        lda     i_cur
        ldb     #1
        bra     irow
@x      rts
@pt     ldd     #$B5
        std     u_x
        lda     #3
        sta     u_y
        lbra    ushp
sdead   FCC     "DEAD"
        FCB     0
sunc    FCC     "UNCONSCIOUS"
        FCB     0
sslow   FCC     "POISON (SLOW)"
        FCB     0
spois   FCC     "POISONED"
        FCB     0
spar    FCC     "PARALYZED"
        FCB     0

* irow: DrawItemRow (0BD2:0917): A = the place, B = its frame drawn too: the frame (not filled for the
* quiver, which gets its count), then the icon (none in the quiver; a ring at -4, -4)
irow    sta     i_r2
        stb     i_fr
        ldb     #3
        mul
        ldx     #I_SLOTS
        abx
        ldb     ,x                      x - 176, y, kind
        clra
        addd    #176
        std     i_x
        lda     1,x
        sta     i_y
        lda     2,x
        sta     i_kind
        tst     i_fr
        lbeq    @ic
        ldb     #16                     gInvSlotBoxSize
        lda     i_kind
        cmpa    #2
        bne     @s
        ldb     #8
@s      stb     i_sz
        lda     #PANEL_HI
        sta     u_pa
        lda     #PANEL_SH
        sta     u_pb
        lda     #PANEL_FILL
        sta     u_pf
        clr     u_pnf
        lda     i_kind
        cmpa    #1
        bne     @f
        inc     u_pnf
@f      ldd     i_x                     (x - 1, y - 1) to (x + size, y + size)
        subd    #1
        tfr     d,x
        ldd     i_x
        addb    i_sz
        adca    #0
        tfr     d,y
        lda     i_y
        deca
        ldb     i_y
        addb    i_sz
        lbsr    upanel
        lda     i_kind
        cmpa    #1
        bne     @ic
        lda     #$0C                    the quiver's count: a fill in 0Ch, the number in 0Fh at E9h (E3h from 10)
        sta     u_col
        ldx     #$E3
        ldy     #$EE
        lda     #$41
        ldb     #$45
        lbsr    fillr
        ldx     i_p
        ldb     I_QUIV,x
        pshs    b
        lbsr    itoa
        puls    b
        ldx     #$E9
        cmpb    #10
        blo     @n
        ldx     #$E3
@n      stx     u_x
        lda     #$41
        sta     u_y
        lda     #$0F
        sta     u_col
        clr     u_bg
        ldx     #u_buf
        lbra    utext
@ic     lda     i_kind
        cmpa    #1
        beq     @x
        ldx     i_p
        ldb     i_r2
        lda     b,x
        cmpa    #NO_ITEM
        beq     @x
        ldb     #3
        mul
        ldx     #U_ICONS
        leax    d,x
        ldd     i_x
        std     u_x
        lda     i_y
        sta     u_y
        lda     i_kind
        cmpa    #2
        bne     @d
        ldd     i_x
        subd    #4
        std     u_x
        lda     i_y
        suba    #4
        sta     u_y
@d      clr     u_solid
        lbra    ushp
@x      rts

* ishadow: DrawShadowText (082C:0898): the string at X at (i_x, i_y): its shadow in 0Ch at (x - 1, y) on
* i_bg, at (x, y + 1) and (x - 1, y + 1), then the string in i_c
ishadow stx     i_str
        lda     #$0C
        sta     u_col
        lda     i_bg
        sta     u_bg
        ldx     i_x
        leax    -1,x
        ldb     i_y
        bsr     @t
        clr     u_bg
        ldx     i_x
        ldb     i_y
        incb
        bsr     @t
        ldx     i_x
        leax    -1,x
        ldb     i_y
        incb
        bsr     @t
        lda     i_c
        sta     u_col
        ldx     i_x
        ldb     i_y
@t      stx     u_x
        stb     u_y
        ldx     i_str
        lbra    utext

* ibarc: DrawRatioBar (1547:028C) at (i_bx, i_by), 51 by 5, i_val against i_max, filled in the colour of
* state i_st (gHpBarColours and gFoodBarColours are the same three), the rest in BAR_EMPTY: a sunken panel
* (x - 1, y - 1) to (x + 52, y + 5), not filled, then the part (51 * value / max, at least 1 for a value) and
* the rest, lines y to y + 4
ibarc   ldx     #barcol
        ldb     i_st
        lda     b,x
        sta     i_c
        ldd     i_max
        cmpd    #1
        lblt    @x
        ldd     i_val                   the value within 0 .. max
        bge     @a0
        ldd     #0
@a0     cmpd    i_max
        ble     @a1
        ldd     i_max
@a1     std     i_val
        lda     #51
        ldb     i_val+1
        mul
        ldx     i_max
        lbsr    div
        std     i_part
        bne     @p1
        ldd     i_val
        beq     @p1
        ldd     #1
        std     i_part
@p1     lda     #PANEL_SH
        sta     u_pa
        lda     #PANEL_HI
        sta     u_pb
        lda     #1
        sta     u_pnf
        ldx     i_bx
        leax    -1,x
        leay    53,x
        lda     i_by
        deca
        tfr     a,b
        addb    #6
        lbsr    upanel
        ldd     i_part
        beq     @e
        lda     i_c
        sta     u_col
        ldd     i_bx
        addd    i_part
        tfr     d,y
        ldx     i_bx
        lda     i_by
        tfr     a,b
        addb    #4
        lbsr    fillr
@e      ldd     i_part
        cmpd    #51
        bge     @x
        lda     #BAR_EMPTY
        sta     u_col
        ldd     i_bx
        addd    i_part
        tfr     d,x
        ldd     i_bx
        addd    #51
        tfr     d,y
        lda     i_by
        tfr     a,b
        addb    #4
        lbra    fillr
@x      rts
barcol  FCB     3,5,8
