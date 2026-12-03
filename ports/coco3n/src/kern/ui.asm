* ui.asm: the interface (step N4, docs/PLAN.md 4.4): its drawing primitives, and the party blocks
* (RedrawMember, 1547:0991, gPanelMode 0, with the functions it calls), transcribed from tools/nui.py,
* the model the host port's shots prove.
*
* Colours (tools/npal.py solid_slot, picture_slot): a solid colour (ufill and the lines, utext) is a VGA
* index turned into a palette slot by its line's solid table, never dithered; a shape's pixel (ushape) by
* its line's dither table at its place in the 2 by 2 pattern. A line's band: the level's above the split
* (lines 0 to 119), the guard lines (120 to 123), the interface's (124 on). The tables, each 256-aligned:
* R_DTOP and R_STOP in RAM (the level's, copied at a level change by uilevel), U_DGRD, U_DBOT, U_SGRD,
* U_SBOT in the interface's data page. A dither table is 4 by 256 slots, by (line & 1) * 2 + (x & 1).
* Shapes (tools/nui.py shape_bytes): width, height, a byte a pixel (its VGA colour; 0 not drawn), at a
* directory entry of three bytes (physical block, address in the shape window).
* Interface mode (uion, uioff): $2000 the interface's data page (PHYS_UI), $4000 a shape's page, $6000 to
* $DFFF the screen drawn on, whole (200 lines of 160 bytes). Nothing is drawn below line u_ylim.

        INCLUDE level.inc
        INCLUDE ui.inc
        INCLUDE inv.inc                 the inventory's RAM (and uimask, h_bits: umask)

        SECTION code
        EXPORT  uion,uioff,uilevel,uiinit,uparty,ucopyp,umsg,utext,fillr,umask
        EXPORT  ushp,upanel,uhptx,itoa,div,vline
        EXPORT  uband,solid,ushape,hline
        IMPORT  tinit,tdraw,pshoff,pshon

R_DTOP          EQU     $1200           the level's dither table (4 by 256)
R_STOP          EQU     $1600           the level's solid table above the split
SCR             EQU     $6000
* the party as the blocks show it (src/rules/sync.c fills it from the game state): six members of 32 bytes
PARTY           EQU     $1700
P_STATUS        EQU     0               bit 0 a character, 1 poisoned, 2 paralysed
P_NAME          EQU     1               11
P_HP            EQU     12              signed
P_MAXHP         EQU     13
P_M1E           EQU     14              bit n: hand n busy
P_DMG           EQU     15              lastDamage
P_ACT           EQU     16              lastAction, two
P_ICON          EQU     18              the hands' icons, $FF none
P_CANUSE        EQU     20              CanUseHand's answer for each hand
P_EFF           EQU     22              effectFlags' low word (big-endian)
P_MDF           EQU     24
P_ME0           EQU     25
P_PORT          EQU     26              the portrait's entry in U_PORTS
P_SPELL         EQU     PARTY+192       gPartySpellFlags
P_BARS          EQU     PARTY+193       gBarGraphsOn
P_MOVING        EQU     PARTY+194       gMovingMember ($FF none)

PANEL_FILL      EQU     $84             SetUiPalette's VGA colours (src/EOV2.C:473)
PANEL_HI        EQU     $82
PANEL_SH        EQU     $87
BAR_EMPTY       EQU     $85
FAIL_LIGHT      EQU     $11
FAIL_SHADOW     EQU     $17
FAIL_FILL       EQU     $14

* the primitives' arguments and state (RAM: the direct page is the view's)
u_x             EQU     $1030           word
u_y             EQU     $1032
u_x1            EQU     $1033           word
u_y1            EQU     $1035
u_col           EQU     $1036           a VGA colour
u_bg            EQU     $1037           utext: the background's VGA colour, 0 none
u_str           EQU     $1038           word
u_sha           EQU     $103A           word: a shape's address in the shape window
u_ylim          EQU     $103C           the last line drawn
u_scr           EQU     $103D           the screen drawn on: its first physical block
u_yy            EQU     $103E
u_h             EQU     $103F
u_n             EQU     $1040
u_par           EQU     $1041           the pixel's place: 0 the high nibble, 1 the low
u_t             EQU     $1042
u_te            EQU     $1043           the line's table for an even x (its high byte), an odd x
u_to            EQU     $1044
u_src           EQU     $1045           word
u_w             EQU     $1047
u_s1            EQU     $1048
u_s2            EQU     $1049
u_k             EQU     $104A
u_g             EQU     $104B           word
u_bits          EQU     $104D
u_solid         EQU     $104E           ushape: 1 through the solid tables
u_pa            EQU     $104F           upanel's colours: top and right, left and bottom, the fill
u_pb            EQU     $1050
u_pf            EQU     $1051
u_pnf           EQU     $1052           1: no fill
* the block (umember)
p_sel           EQU     $1B08           ptr.asm's: gInventoryMember
b_who           EQU     $1053
b_p             EQU     $1054           word: the member's record
b_x             EQU     $1056           word: the block's left on screen
b_y             EQU     $1058
b_hx            EQU     $1059           word: a hand slot's corner
b_hy            EQU     $105B
b_hand          EQU     $105C
b_out           EQU     $105D           DrawMemberFrame's outline, hatch
b_hat           EQU     $105E
b_i             EQU     $105F
b_len           EQU     $1060
b_lx            EQU     $1061           word: the label's corner
b_ly            EQU     $1063
b_res           EQU     $1064
b_val           EQU     $1065           word: DrawRatioBar's value, max, part
b_max           EQU     $1067           word
b_part          EQU     $1069           word
b_st            EQU     $106B
u_gl            EQU     $106C           utext: the line's band (uband's A: 2 a guard line)
u_alt           EQU     $106D           utext: the text's slot by the contrast rule (U_SGRD's high nibble)
u_buf           EQU     $1070           16: a number or the hit points' text (to $1082)
u_comb          EQU     $1084
u_from          EQU     $1088           ucopyp: the screen copied from (its first physical block)
H_UI            EQU     $10F2           written for the harness (lua/n1.lua): the block started, $FF all done           4: utext's bytes for the pairs of a glyph's line

* ---- modes and tables

* uion: interface mode on the screen whose first physical block is u_scr; uioff: the level's tables back
uion    lda     #PHYS_UI
        sta     $FFA1
        lda     u_scr
        sta     $FFA3
        inca
        sta     $FFA4
        inca
        sta     $FFA5
        inca
        sta     $FFA6
        lda     #199
        sta     u_ylim
        rts
uioff   lda     #PHYS_LEVEL
        sta     $FFA1
        inca
        sta     $FFA2
        rts

* uilevel: the level's two tables (the level's tables mapped) to RAM
uilevel ldx     #L_DTOP
        ldu     #R_DTOP
@c      ldd     ,x++
        std     ,u++
        cmpu    #R_STOP+256
        bne     @c
        rts

* uiinit: the message window's state (text.asm); the party's table is the rules' (src/rules/sync.c r_sync, at boot)
uiinit  lbra    tinit

* umsg: X = a message, DrawText into the message window on both screens (text.asm, in the data page),
* the pointer off the screen on view meanwhile (ptr.asm); the level's tables mapped after it, the
* screens' window left as it was not
umsg    lbsr    uion
        pshs    x
        lbsr    pshoff
        puls    x
        lbsr    tdraw
        lbsr    pshon
        lbra    uioff

* uband: B = a line; X = its dither table, Y = its solid table
uband   lda     #0
        cmpb    #120
        blo     @t
        lda     #2
        cmpb    #124
        blo     @t
        lda     #4
@t      ldx     #udt
        ldx     a,x
        ldy     #ust
        ldy     a,y
        rts
udt     FDB     R_DTOP,U_DGRD,U_DBOT
ust     FDB     R_STOP,U_SGRD,U_SBOT

* solid: B = a VGA colour, Y = a solid table: A = its slot
solid   pshs    y
        clra
        leay    d,y
        lda     ,y
        anda    #$0F                    U_SGRD keeps the contrast rule's slot in the high nibble
        puls    y,pc

* ---- solid colours

* ufill: u_x..u_x1, u_y..u_y1 (inclusive) in u_col; nothing when x1 < x
ufill   ldd     u_x1
        cmpd    u_x
        lblt    @x
        lda     u_y
        sta     u_yy
@ln     lda     u_yy
        cmpa    u_ylim
        lbhi    @x
        ldb     u_yy
        lbsr    uband
        ldb     u_col
        lbsr     solid
        sta     u_s1
        ldb     u_yy
        lda     #160
        mul
        addd    #SCR
        std     u_src
        ldd     u_x
        lsra
        rorb
        addd    u_src
        tfr     d,u
        ldd     u_x1
        subd    u_x
        addd    #1
        std     u_g                     the pixels
        lda     u_x+1
        bita    #1
        beq     @full
        lda     ,u                      an odd first pixel: the low nibble
        anda    #$F0
        ora     u_s1
        sta     ,u+
        ldd     u_g
        subd    #1
        std     u_g
h63uf           EQU     *               (src/boot/p6309.asm: a 6309's patch from here to h63ufe)
@full   lda     u_s1
        ldb     #$11
        mul
        stb     u_t
        ldd     u_g                     the whole bytes: u_g / 2
        lsra
        rorb
        tfr     d,x
        lda     u_t
        cmpx    #0
        beq     @last
@f      sta     ,u+
        leax    -1,x
        bne     @f
h63ufe          EQU     *
@last   lda     u_g+1                   an odd count: one pixel left
        bita    #1
        beq     @nl
        lda     u_s1                    one pixel left: the high nibble
        lsla
        lsla
        lsla
        lsla
        sta     u_t
        lda     ,u
        anda    #$0F
        ora     u_t
        sta     ,u
@nl     lda     u_yy
        cmpa    u_y1
        beq     @x
        inc     u_yy
        lbra    @ln
@x      rts

* fillr: X = x0, Y = x1, A = y0, B = y1, u_col; hline: X..Y at line A; vline: column X, lines A..B
hline   tfr     a,b
fillr   stx     u_x
        sty     u_x1
        sta     u_y
        stb     u_y1
        lbra    ufill
vline   tfr     x,y
        bra     fillr

* upanel: DrawFilledPanel (082C:09D5): X = x1, Y = x2, A = y1, B = y2: the inside in u_pf (unless u_pnf),
* the top and the right in u_pa, the left and the bottom in u_pb
upanel  pshs    a,b,x,y
        tst     u_pnf
        bne     @nf
        lda     u_pf
        sta     u_col
        ldd     ,s
        inca
        decb
        ldx     2,s
        leax    1,x
        ldy     4,s
        leay    -1,y
        lbsr     fillr
@nf     lda     u_pa
        sta     u_col
        ldx     2,s                     the top: x1 + 1 .. x2 at y1
        leax    1,x
        ldy     4,s
        lda     ,s
        lbsr     hline
        ldx     4,s                     the right: x2 at y1 .. y2 - 1
        ldd     ,s
        decb
        lbsr     vline
        lda     u_pb
        sta     u_col
        ldx     2,s                     the left: x1 at y1 .. y2
        ldd     ,s
        lbsr     vline
        ldx     2,s                     the bottom: x1 .. x2 at y2
        ldy     4,s
        lda     1,s
        lbsr     hline
        puls    a,b,x,y,pc

* urect: DrawRect (082C:04C4): X = x1, Y = x2, A = y1, B = y2 in u_col: the top, the bottom, the left, the right
urect   pshs    a,b,x,y
        lbsr     hline
        lda     1,s
        ldx     2,s
        ldy     4,s
        lbsr     hline
        ldd     ,s
        ldx     2,s
        lbsr     vline
        ldd     ,s
        ldx     4,s
        lbsr     vline
        puls    a,b,x,y,pc

* utext: the string at X to (u_x, u_y) in the 6 by 6 font (U_FONT6: 128 glyphs of 6 lines, the pixels in
* bits 7 to 2), set pixels in u_col and, when u_bg is not 0, clear ones in u_bg (gDrawText, DrawGlyph)
utext   stx     u_str
@ch     ldx     u_str
        ldb     ,x+
        lbeq    @x
        stx     u_str
        andb    #$7F
        lda     #6
        mul
        addd    #U_FONT6
        std     u_g
        clr     u_k
@gl     ldb     u_y
        addb    u_k
        stb     u_yy
        cmpb    u_ylim
        lbhi    @nxl
        lbsr    uband
        sta     u_gl
        ldb     u_col
        lbsr    solid
        sta     u_s1
        ldb     u_col                   the contrast rule's slot (tools/npal.py guard_alt): on a guard line,
        clra                            text whose slot is what it covers takes it
        leax    d,y
        lda     ,x
        lsra
        lsra
        lsra
        lsra
        sta     u_alt
        ldb     u_bg
        beq     @nb
        lbsr    solid
        sta     u_s2
        cmpa    u_s1                    on its background's slot: the rule's
        bne     @nb
        lda     u_gl
        cmpa    #2
        bne     @nb
        lda     u_alt
        sta     u_s1
@nb     ldx     u_g
        ldb     u_k
        lda     b,x
        sta     u_bits
        ldb     u_yy
        lda     #160
        mul
        addd    #SCR
        std     u_src
        ldd     u_x
        lsra
        rorb
        addd    u_src
        tfr     d,u
        lda     u_x+1
        anda    #1
        sta     u_par
        bne     @slow
        tst     u_bg
        beq     @slow
        lda     u_s1                    x even, a background: each byte one of four (left bit, right bit)
        lsla
        lsla
        lsla
        lsla
        sta     u_comb+2
        ora     u_s1
        sta     u_comb+3
        anda    #$F0
        ora     u_s2
        sta     u_comb+2
        lda     u_s2
        lsla
        lsla
        lsla
        lsla
        sta     u_comb+1
        ora     u_s2
        sta     u_comb
        anda    #$F0
        ora     u_s1
        sta     u_comb+1
        ldx     #u_comb
        lda     u_bits
        ldb     #3
        stb     u_n
@fb     clrb
        lsla
        rolb
        lsla
        rolb
        ldb     b,x
        stb     ,u+
        dec     u_n
        bne     @fb
        bra     @nxl
@slow   lda     #6
        sta     u_n
@px     lsl     u_bits
        bcc     @clr
        lda     u_s1
        tst     u_bg
        bne     @put
        ldb     u_gl                    no background, a guard line: on the pixel's own slot, the rule's
        cmpb    #2
        bne     @put
        ldb     ,u
        tst     u_par
        bne     @lo
        lsrb
        lsrb
        lsrb
        lsrb
@lo     andb    #$0F
        cmpb    u_s1
        bne     @put
        lda     u_alt
        bra     @put
@clr    tst     u_bg
        beq     @nx
        lda     u_s2
@put    lbsr    nib
@nx     lbsr    nadv
        dec     u_n
        bne     @px
@nxl    inc     u_k
        lda     u_k
        cmpa    #6
        lblo    @gl
        ldd     u_x
        addd    #6
        std     u_x
        lbra    @ch
@x      rts

* nib: A = a slot into the pixel at U, u_par (0 the high nibble); nadv: the next pixel
nib     tst     u_par
        bne     @lo
        lsla
        lsla
        lsla
        lsla
        sta     u_t
        lda     ,u
        anda    #$0F
        ora     u_t
        sta     ,u
        rts
@lo     sta     u_t
        lda     ,u
        anda    #$F0
        ora     u_t
        sta     ,u
        rts
nadv    lda     u_par
        eora    #1
        sta     u_par
        bne     @x
        leau    1,u
@x      rts

* ---- shapes

* ushape: X -> a shape's directory entry: the shape at (u_x, u_y), through the dither tables (u_solid
* 0) or the solid ones
ushape  lda     ,x
        lbeq    @x                      no shape
        sta     $FFA2
        ldx     1,x
        ldd     ,x++
        sta     u_w
        stb     u_h
        stx     u_src
        lda     u_y
        sta     u_yy
@row    ldb     u_yy
        cmpb    u_ylim
        lbhi    @x
        lbsr    uband
        tst     u_solid
        beq     @d
        tfr     y,d                     a solid table for both places
        sta     u_te
        sta     u_to
        bra     @t
@d      tfr     x,d                     the dither tables of the line's parity
        ldb     u_yy
        andb    #1
        lslb
        pshs    b
        adda    ,s+
        sta     u_te
        inca
        sta     u_to
@t      ldb     u_yy
        lda     #160
        mul
        addd    #SCR
        std     u_g
        ldd     u_x
        lsra
        rorb
        addd    u_g
        tfr     d,u
        lda     u_x+1
        anda    #1
        sta     u_par
        ldx     u_src
        lda     u_w
        tst     u_par
        lbne    @odd
        lsra                            x even: a screen byte a pair of pixels
        sta     u_n
@pp     ldd     ,x++                    the two pixels' colours, 0 not drawn
        tsta
        beq     @lt
        tstb
        beq     @lt
        ldb     -1,x                    both drawn: the byte made whole, the screen not read
        lda     u_to
        tfr     d,y
        lda     ,y
        sta     u_s2
        ldb     -2,x
        lda     u_te
        tfr     d,y
        lda     ,y
        lsla
        lsla
        lsla
        lsla
        ora     u_s2
        sta     ,u+
        dec     u_n
        bne     @pp
        bra     @nr
@lt     ldb     -2,x                    one or none: each drawn on its own
        beq     @l1
        lda     u_te
        tfr     d,y
        lda     ,y
        lsla
        lsla
        lsla
        lsla
        sta     u_t
        lda     ,u
        anda    #$0F
        ora     u_t
        sta     ,u
@l1     ldb     -1,x
        beq     @l2
        lda     u_to
        tfr     d,y
        lda     ,y
        sta     u_t
        lda     ,u
        anda    #$F0
        ora     u_t
        sta     ,u
@l2     leau    1,u
        dec     u_n
        bne     @pp
        bra     @nr
@odd    sta     u_n                     x odd: a pixel at a time
@px     ldb     ,x+                     the pixel's colour, 0 not drawn
        beq     @nx
        lda     u_te
        tst     u_par
        beq     @e
        lda     u_to
@e      pshs    x
        tfr     d,x
        lda     ,x
        puls    x
        lbsr    nib
@nx     lbsr    nadv
        dec     u_n
        bne     @px
@nr     stx     u_src
        inc     u_yy
        dec     u_h
        lbne    @row
@x      rts

* ushp: ushape for the inventory's code (inv.asm), which runs in the page at $4000 that ushape maps away:
* the inventory's page back before it returns
ushp    lbsr    ushape
        lda     #PHYS_UIC
        sta     $FFA2
        rts

* ucopy: a block's background (U_BGPAGE: 32 bytes by 50 lines, already the GIME's) at X to the screen
* at (u_x, u_y), u_x even
ucopy   lda     #U_BGPAGE
        sta     $FFA2
        ldb     u_y
        lda     #160
        mul
        addd    #SCR
        std     u_g
        ldd     u_x
        lsra
        rorb
        addd    u_g
        tfr     d,u
        lda     #50
        sta     u_n
@ln     ldb     #16
@c      ldy     ,x++
        sty     ,u++
        decb
        bne     @c
        leau    160-32,u
        dec     u_n
        bne     @ln
        rts

* ---- numbers

* itoa: B = a signed byte: its decimal digits at u_buf, ended by 0; B their count
itoa    ldu     #u_buf
        tstb
        bpl     @p
        lda     #'-
        sta     ,u+
        negb
@p      clr     u_t                     (a digit written: the zeros after it are written)
        lda     #100
        bsr     @dig
        lda     #10
        bsr     @dig
        addb    #'0
        stb     ,u+
        clr     ,u
        tfr     u,d
        subd    #u_buf
        rts
@dig    sta     u_k
        clra
@d      cmpb    u_k
        blo     @w
        subb    u_k
        inca
        bra     @d
@w      tsta
        bne     @put
        tst     u_t
        beq     @r
@put    adda    #'0
        sta     ,u+
        inc     u_t
@r      rts

* div: D / X (unsigned): D the quotient
div     pshs    x
        ldx     #0
@l      cmpd    ,s
        blo     @x
        subd    ,s
        leax    1,x
        bra     @l
@x      tfr     x,d
        leas    2,s
        rts

* ucopyp: the screen's right part (x 176 to 319, lines 0 to 167: the party blocks or the inventory) from the screen u_from to
* u_scr, a line at a time, each through two slots that hold its block and the next (a line may cross); the
* level's tables back after
ucopyp  clr     u_yy
        lda     #$FF
        sta     u_k
@ln     ldb     u_yy
        lda     #160
        mul
        addd    #88
        std     u_g
        lsra                            the line's 8 KB block of the screen
        lsra
        lsra
        lsra
        lsra
        cmpa    u_k
        beq     @m
        sta     u_k
        tfr     a,b
        addb    u_from
        stb     $FFA1
        incb
        stb     $FFA2
        tfr     a,b
        addb    u_scr
        stb     $FFA3
        incb
        stb     $FFA4
@m      ldd     u_g
        anda    #$1F
        addd    #$2000
        tfr     d,x
        leau    $4000,x
h63uc           EQU     *               (src/boot/p6309.asm: a 6309's patch from here to h63uce)
        ldb     #36
@c      ldy     ,x++
        sty     ,u++
        decb
        bne     @c
h63uce          EQU     *
        inc     u_yy
        lda     u_yy
        cmpa    #168
        blo     @ln
        lbra    uioff

* ---- the party blocks (RedrawMember, gPanelMode 0)

* uparty: the six blocks on the screen u_scr (interface mode on and off here)
uparty  lbsr    uion
        clr     b_who
@m      lda     b_who
        lbsr     umember
        inc     b_who
        lda     b_who
        cmpa    #6
        blo     @m
        lda     #$FF                    (the blocks are done)
        sta     H_UI
        lbra    uioff

* umask: the blocks of the members whose bits are set in uimask (src/rules/sync.c k_member, step N5b3) on the screen
* u_scr (interface mode on and off here)
umask   lbsr    uion
        lda     uimask
        sta     h_bits
        clr     b_who
@m      lsr     h_bits
        bcc     @n
        lda     b_who
        lbsr    umember
@n      inc     b_who
        lda     b_who
        cmpa    #6
        blo     @m
        lda     #$FF
        sta     H_UI
        lbra    uioff

* umember: A = a member: RedrawMember (1547:0991) case 0, drawn straight to the screen at the block's
* place (the PC composes it on page 2 and copies the 64 by 50 block; nothing below the block is drawn)
umember sta     H_UI                    (for the harness: a block starts)
        ldb     #32
        mul
        addd    #PARTY
        std     b_p
        tfr     d,x
        lda     P_STATUS,x              MemberIs(who, 1)
        bita    #1
        lbeq    @x
        lda     b_who                   the block: gMemberScreenCol * 8, gMemberBlockY
        ldx     #184
        bita    #1
        beq     @c0
        ldx     #256
@c0     stx     b_x
        lsra
        ldx     #mblocky
        lda     a,x
        sta     b_y
        adda    #49
        sta     u_ylim
        ldd     b_x                     the background: INVENT's two pieces
        std     u_x
        lda     b_y
        sta     u_y
        ldx     #U_BG0
        cmpa    #106
        bne     @bg
        ldx     #U_BG1
@bg     lbsr    ucopy
        ldx     b_p                     the name: 0Ch, 8 when poisoned or paralysed, or "Swapping"
        lda     #$0C
        ldb     P_STATUS,x
        bitb    #6
        beq     @nc
        lda     #8
@nc     sta     u_col
        lda     #PANEL_FILL
        sta     u_bg
        ldd     b_x
        addd    #2
        std     u_x
        lda     b_y
        adda    #2
        sta     u_y
        leax    P_NAME,x
        lda     P_MOVING
        cmpa    b_who
        bne     @nm
        lda     #8
        sta     u_col
        ldx     #sswap
@nm     lbsr    utext
        bsr     uport
        clr     b_hand
        lbsr    uhand
        inc     b_hand
        lbsr    uhand
        lbsr    uhp
        lbsr    uframe
        ldx     b_p                     the last damage: gThrownIcon3 and the number
        ldb     P_DMG,x
        ble     @x
        lbsr    itoa
        stb     b_len
        ldd     b_x
        addd    #13
        std     u_x
        lda     b_y
        adda    #30
        sta     u_y
        clr     u_solid
        ldx     #U_SMALL+9
        lbsr    ushape
        ldb     b_len                   x + 22h - strlen * 3
        lda     #3
        mul
        pshs    b
        ldd     b_x
        addd    #34
        subb    ,s+
        sbca    #0
        std     u_x
        lda     b_y
        adda    #42
        sta     u_y
        lda     #$0F
        sta     u_col
        clr     u_bg
        ldx     #u_buf
        lbsr    utext
@x      rts
        SECTION cpage                   (step N9b: two pieces of data in the constant page, the program's being full)
mblocky FCB     2,54,106
sswap   FCC     "Swapping"
        FCB     0
        SECTION code

* uport: DrawMemberPortrait (1547:0544) at (x, y + 9): dead, invisible (filled in 0Ch), or the portrait
* and, at hit points below 1, the unconscious icon over it
uport   ldd     b_x
        std     u_x
        lda     b_y
        adda    #9
        sta     u_y
        clr     u_solid
        ldx     b_p
        lda     P_HP,x
        cmpa    #-10
        bne     @nd
        ldx     #U_SMALL
        lbra    ushape
@nd     lda     P_EFF+1,x
        bita    #4
        beq     @np
        lda     #$0C
        sta     u_col
        ldx     b_x
        leay    31,x
        lda     u_y
        tfr     a,b
        addb    #31
        lbra    fillr
@np     ldb     P_PORT,x
        lda     #3
        mul
        ldx     #U_PORTS
        abx
        lbsr    ushape
        ldx     b_p
        lda     P_HP,x
        cmpa    #1
        bge     @x
        ldx     #U_SMALL+3
        lbra    ushape
@x      rts

* uhand: DrawHandSlot (1547:07E7) for hand b_hand at (x + 32, y + 9 + 16 * hand): the panel, then the
* last action's label, or the item's icon (or the empty hand's) and the shade when the hand cannot act.
* With the mouse off (step N9b) the selected member's hand under the cursor has the panel's frame in 0Fh (DrawRect over
* it)
uhand   ldd     b_x
        addd    #32
        std     b_hx
        lda     b_hand
        lsla
        lsla
        lsla
        lsla
        adda    b_y
        adda    #9
        sta     b_hy
        ldx     #PANEL_HI*256+PANEL_SH
        tst     p_moff
        beq     @pn
        lda     b_who
        cmpa    p_sel
        bne     @pn
        lda     b_hand
        cmpa    i_cur
        bne     @pn
        ldx     #$0F0F
@pn     stx     u_pa                    (u_pb after it)
        lda     #PANEL_FILL
        sta     u_pf
        clr     u_pnf
        ldx     b_hx
        leay    30,x
        lda     b_hy
        tfr     a,b
        addb    #15
        lbsr    upanel
        ldx     b_p
        ldb     b_hand
        abx
        ldb     P_ACT,x
        beq     @icon
        stb     b_res
        ldd     b_hx
        std     b_lx
        lda     b_hy
        sta     b_ly
        lbra    ulabel
@icon   ldd     b_hx
        addd    #8
        std     u_x
        lda     b_hy
        sta     u_y
        clr     u_solid
        ldb     P_ICON,x
        cmpb    #$FF
        bne     @it
        ldb     #$55                    the empty hand's icon: gItemIcons[55h + hand]
        addb    b_hand
@it     lda     #3
        mul
        ldx     #U_ICONS
        leax    d,x
        lbsr    ushape
        ldx     b_p                     the shade: busy, CanUseHand 0, hp at or below 0, paralysed
        lda     P_M1E,x
        ldb     b_hand
        beq     @b0
        lsra
@b0     bita    #1
        bne     @sh
        ldb     b_hand
        abx
        tst     P_CANUSE,x
        beq     @sh
        ldx     b_p
        lda     P_HP,x
        ble     @sh
        lda     P_STATUS,x
        bita    #4
        beq     @x
@sh     ldd     b_hx
        std     u_x
        lda     b_hy
        sta     u_y
        ldx     #U_SMALL+6
        lbra    ushape
@x      rts

* ulabel: DrawActionLabel (1547:0642) at (b_lx, b_ly) for the result b_res: the thrown icon at x - 1 when
* above -3, else a panel; MISS (one line down), HACK, CAN'T REACH, NO AMMO, or the number, in 0Fh, centred
ulabel  ldb     b_res
        cmpb    #-3
        ble     @pan
        ldd     b_lx
        subd    #1
        std     u_x
        lda     b_ly
        sta     u_y
        clr     u_solid
        ldx     #U_SMALL+12
        lbsr    ushape
        bra     @txt
@pan    lda     #FAIL_LIGHT
        sta     u_pa
        lda     #FAIL_SHADOW
        sta     u_pb
        lda     #FAIL_FILL
        sta     u_pf
        clr     u_pnf
        ldx     b_lx
        leay    30,x
        lda     b_ly
        tfr     a,b
        addb    #15
        lbsr    upanel
@txt    lda     #$0F
        sta     u_col
        clr     u_bg
        ldb     b_res
        ldx     #smiss
        cmpb    #-1
        bne     @l2
        inc     b_ly
        bra     @one
@l2     ldx     #shack
        cmpb    #-2
        beq     @one
        ldx     #scant
        cmpb    #-3
        beq     @two
        ldx     #sno
        cmpb    #-4
        beq     @two
        lbsr    itoa
        ldx     #u_buf
@one    lda     #5
        bsr     @line
        rts
@two    lda     #2
        bsr     @line
        leax    6,x                     the second word, six bytes on
        lda     #9
@line   adda    b_ly                    X: a word, A: its line from the label's top
        sta     u_y
        pshs    x
        clrb
@len    tst     ,x+
        beq     @l
        incb
        bra     @len
@l      lda     #3                      indent: 10h - strlen * 6 / 2
        mul
        negb
        addb    #16
        sex
        addd    b_lx
        std     u_x
        puls    x
        pshs    x
        lbsr    utext
        puls    x,pc
smiss   FCC     "MISS"
        FCB     0,0
shack   FCC     "HACK"
        FCB     0,0
scant   FCC     "CAN'T"
        FCB     0
        FCC     "REACH"
        FCB     0
sno     FCC     "NO"
        FCB     0,0,0,0
        FCC     "AMMO"
        FCB     0

* uhp: DrawMemberHp (1547:033F), gPanelMode 0: at (x + 15, y + 44): with gBarGraphsOn the label HP and a
* ratio bar of hp + 10 over maxHp + 10 in its wound state's colour; else "%3d of %-3d"
uhp     ldx     b_p
        lda     #$0C
        sta     u_col
        lda     #PANEL_FILL
        sta     u_bg
        ldd     b_x
        addd    #2
        std     u_x
        lda     b_y
        adda    #43
        sta     u_y
        tst     P_BARS
        lbeq    uhptx
        ldx     #shp                    "HP" at x - 0Dh, y - 1
        lbsr    utext
        ldx     b_p                     value, max, the wound state
        ldb     P_HP,x
        sex
        addd    #10
        std     b_val
        ldb     P_MAXHP,x
        sex
        addd    #10
        std     b_max
        ldx     #3
        lbsr    div
        clr     b_st
        cmpd    b_val
        ble     @s1
        lda     #1
        sta     b_st
@s1     ldd     b_val
        cmpd    #10
        bgt     @s2
        lda     #2
        sta     b_st
@s2     ldx     #mhpcol
        ldb     b_st
        lda     b,x
        sta     u_k                     the filled colour
* DrawRatioBar (1547:028C) at (x + 15, y + 44), 38 wide, 3 high
        ldd     b_max
        cmpd    #1
        lblt    @x
        ldd     b_val                   amount, within 0 .. max
        bge     @a0
        ldd     #0
@a0     cmpd    b_max
        ble     @a1
        ldd     b_max
@a1     std     b_val
        lda     #38                     part = 38 * amount / max
        ldb     b_val+1
        mul
        ldx     b_max
        lbsr    div
        std     b_part
        bne     @p1
        ldd     b_val
        beq     @p1
        ldd     #1
        std     b_part
@p1     lda     #PANEL_SH               the sunken panel, not filled
        sta     u_pa
        lda     #PANEL_HI
        sta     u_pb
        lda     #1
        sta     u_pnf
        ldd     b_x
        addd    #14
        tfr     d,x
        leay    40,x
        lda     b_y
        adda    #43
        tfr     a,b
        addb    #4
        lbsr    upanel
        ldd     b_part
        beq     @e
        lda     u_k
        sta     u_col
        ldd     b_x
        addd    #15
        tfr     d,x
        addd    b_part
        tfr     d,y
        lda     b_y
        adda    #44
        tfr     a,b
        addb    #2
        lbsr    fillr
@e      ldd     b_part
        cmpd    #38
        bge     @x
        lda     #BAR_EMPTY
        sta     u_col
        ldd     b_x
        addd    #15
        addd    b_part
        tfr     d,x
        ldd     b_x
        addd    #15+38
        tfr     d,y
        lda     b_y
        adda    #44
        tfr     a,b
        addb    #2
        lbra    fillr
@x      rts
sof     FCC     " of "
        FCB     0
shp     FCC     "HP"
        FCB     0
mhpcol  FCB     3,5,8                   gHpBarColours

* uhptx: the hit points as text, "%3d of %-3d", of the member b_p at u_x, u_y in u_col on u_bg (uhp's,
* and the inventory's: inv.asm)
uhptx   ldx     b_p
        ldu     #u_buf+8                "%3d of %-3d", built after u_buf (itoa's)
        ldb     P_HP,x
        lbsr    itoa
        ldu     #u_buf+8
        subb    #3
        negb                            the padding: 3 - digits, at least 0
        ble     @n1
        lda     #$20                    a space
@pd     sta     ,u+
        decb
        bne     @pd
@n1     ldx     #u_buf
@cp     lda     ,x+
        beq     @of
        sta     ,u+
        bra     @cp
@of     ldx     #sof
@cp2    lda     ,x+
        beq     @mx
        sta     ,u+
        bra     @cp2
@mx     pshs    u
        ldx     b_p
        ldb     P_MAXHP,x
        lbsr    itoa
        puls    u
        ldx     #u_buf
        pshs    b
@cp3    lda     ,x+
        beq     @pad
        sta     ,u+
        bra     @cp3
@pad    puls    b
        subb    #3
        negb
        ble     @end
        lda     #$20                    a space
@pd2    sta     ,u+
        decb
        bne     @pd2
@end    clr     ,u
        ldx     #u_buf+8
        lbra    utext

* uframe: DrawMemberFrame (1547:0009): the plain frame (the top 82h, the bottom 87h, the sides 0Ch; the
* sides run to y + 33h on the PC's page 2, and only the block's 50 lines are copied), or a rectangle in 6
* (outline: effectFlags 302h, mDF, mE0) or 5 (hatch: effectFlags 4C8h, gPartySpellFlags 30h), or both
* alternating
uframe  ldx     b_p
        clr     b_out
        clr     b_hat
        ldd     P_EFF,x
        anda    #$03
        andb    #$02
        bne     @o
        tsta
        bne     @o
        tst     P_MDF,x
        bne     @o
        tst     P_ME0,x
        beq     @h
@o      inc     b_out
@h      ldd     P_EFF,x
        anda    #$04
        andb    #$C8
        bne     @hh
        tsta
        bne     @hh
        lda     P_SPELL
        bita    #$30
        beq     @k
@hh     inc     b_hat
@k      tst     b_out
        bne     @nf
        tst     b_hat
        bne     @nf
        lda     #PANEL_HI               the plain frame
        sta     u_col
        ldx     b_x
        leay    62,x
        lda     b_y
        lbsr    hline
        lda     #PANEL_SH
        sta     u_col
        ldx     b_x
        leay    62,x
        lda     b_y
        adda    #49
        lbsr    hline
        lda     #$0C                    the sides, to y + 33h: the block's 50 lines (the two after: inv.asm
        sta     u_col                   itails, when the inventory closes)
        ldx     b_x
        lda     b_y
        tfr     a,b
        addb    #51
        lbsr    vline
        ldd     b_x
        addd    #63
        tfr     d,x
        lda     b_y
        tfr     a,b
        addb    #51
        lbra    vline
@nf     tst     b_hat
        bne     @nr
        lda     #6                      outline only
        bra     @rc
@nr     tst     b_out
        bne     @both
        lda     #5                      hatch only
@rc     sta     u_col
        ldx     b_x
        leay    63,x
        lda     b_y
        tfr     a,b
        addb    #49
        lbra    urect
@both   clr     b_i                     the top and bottom in 16-pixel steps
@hz     ldd     b_x
        addb    b_i
        adca    #0
        std     b_hx
        tst     b_out
        beq     @hz2
        lda     #6
        sta     u_col
        ldx     b_hx
        leay    7,x
        lda     b_y
        lbsr    hline
        ldx     b_hx
        leax    8,x
        leay    7,x
        lda     b_y
        adda    #49
        lbsr    hline
@hz2    tst     b_hat
        beq     @hz3
        lda     #5
        sta     u_col
        ldx     b_hx
        leax    8,x
        leay    7,x
        lda     b_y
        lbsr    hline
        ldx     b_hx
        leay    7,x
        lda     b_y
        adda    #49
        lbsr    hline
@hz3    lda     b_i
        adda    #16
        sta     b_i
        cmpa    #64
        blo     @hz
        lda     #1                      the sides in 12-line steps
        sta     b_i
@vt     lda     b_y
        adda    b_i
        deca
        sta     b_hy                    yy = y + i - 1
        tst     b_hat
        beq     @vt2
        lda     #5
        sta     u_col
        ldx     b_x
        lda     b_hy
        tfr     a,b
        inca
        addb    #6
        lbsr    vline
        ldd     b_x
        addd    #63
        tfr     d,x
        lda     b_hy
        tfr     a,b
        adda    #7
        addb    #12
        lbsr    vline
@vt2    tst     b_out
        beq     @vt3
        lda     #6
        sta     u_col
        ldx     b_x
        lda     b_hy
        tfr     a,b
        adda    #7
        addb    #12
        lbsr    vline
        ldd     b_x
        addd    #63
        tfr     d,x
        lda     b_hy
        tfr     a,b
        inca
        addb    #6
        lbsr    vline
@vt3    lda     b_i
        adda    #12
        sta     b_i
        cmpa    #48
        blo     @vt
        rts

        ENDSECTION
