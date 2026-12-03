* ptr.asm: the pointer and the mouse (step N4c, docs/PLAN.md 4.4), transcribed from tools/nui.py's model
* (draw_pointer, dispatch_click, stick_pointer), which the host port's shots prove (nui.py pointer, walk).
*
* The mouse is the right joystick port: a joystick or the Color Mouse, read as the earlier CoCo port read it
* (ports/coco3 src/engine/input.asm): each axis by the 6-bit DAC and the comparator, 0 to 63, a reading
* taken when the same value comes twice in a row. The pointer is at x 5 * jx (0 to 315), y 25 * jy / 8
* (0 to 196); its button 1 is the mouse's left button, button 2 the right.
*
* Carrying an item (step N5b2, SetMouseItem through src/kern/n1.asm kptr) the pointer is the item's icon, hot spot
* (8, 8): pcut cuts it once for each parity of x into each screen byte's two VGA colours, and pidraw puts each pixel
* through its line's dither table at its place, as ushape does, clipped by the screen and, at the left, as the PC's
* DrawShape clips a 4-bit cell (tools/nui.py shape4).
*
* The pointer is the game's (ShowPointer, 1BBE:00ED): gItemIcons[0], hot spot (0, 0), over everything,
* clipped by the screen, with what it covers saved (16 lines of 9 bytes, fewer at the edges). Its four
* colours (0Ch to 0Fh) are each one slot at every place of the dither pattern in each band (tools/nbake.py
* and tools/nui.py check it), so the picture rule ui.asm's ushape applies pixel by pixel comes to this:
* pinit cuts the shape once for each parity of x into a screen byte's mask and its pair of colours (0 none,
* 1 to 4), and ptab makes for each band the 25 bytes those pairs become, when the level changes. A byte
* drawn is then (screen AND mask) OR the band's byte: a move of the pointer takes 7.8 ms, its copy onto a
* screen just drawn 5.7 (through ushape they took 16 and 12.7; lua/n1.lua's timing, MAME).
* The PC draws it on its one page; here it is on the screen on view, and moves with the flip:
* draw (n1.asm) puts it on the hidden screen just drawn before that is shown (pnew), and takes it off the
* other after (pold), so the screen drawn on never holds it. What draws on the screen on view takes it off
* first and puts it back after (ui.asm umsg, n1.asm blocks), as the PC's LockHidePointer does.
*
* A press of a button is offered to the map screen's nodes (list 1b, DispatchNodeEvent 16A5:00BD), in
* their order: the table U_NODES (tools/nui.py node_table), each node's box, the presses it takes, its
* callback's kind and argument. The callbacks done so far: the view's (ClickWallAhead, which goes on: no
* wall handler yet, N6), a member's select (SelectClickedMember: gInventoryMember when the slot holds a
* character, and the walk goes on; else it ends), a move or a turn (its key bits, returned for n1.asm's
* act). The others end the walk and do nothing yet (the inventory, the hands, the floor, the camp, the
* swap, the throw: N4d and on). The nodes called are kept for the harness (p_n, p_log).
*
* This code lives in the interface's data page with text.asm (at $3800 while the interface draws): it
* runs only between uion and uioff.

        INCLUDE level.inc
        INCLUDE ui.inc
        INCLUDE inv.inc
        INCLUDE menu.inc

        SECTION uitext
        EXPORT  pinit,ptick,pnew,pold,pshoff,pshon
        IMPORT  kkey,pbtn
        IMPORT  sbusy,sfree
        IMPORT  uion,uband,pcut

SCR             EQU     $6000
PARTY           EQU     $1700           ui.asm's party table: a member's 32 bytes, its status first
u_scr           EQU     $103D           ui.asm's: the screen uion maps
R_DTOP          EQU     $1200           ui.asm's: the level's dither table above the split (place 0 first)
shown           EQU     $8D             n1.asm's (the direct page): the screen on view, 0 A, 1 B
level           EQU     $91             and the level

        INCLUDE ptr.inc                 the pointer's RAM, shared with pcut.asm

* pinit: nothing drawn, no button down, member 0 selected (EnterMapScreen), the stick read until it is steady
pinit   clr     p_ra
        clr     p_rb
        clr     p_btn
        clr     p_lat
        clr     p_sel
        clr     p_clk
        clr     p_n
        clr     p_jx
        clr     p_jy
        lda     #$FF
        sta     p_rx
        sta     p_ry
        sta     p_blv
        lbsr    stick
        lbsr    stick
        lbsr    place
        stb     p_y
        ldd     p_nx
        std     p_x
        lbsr    pcut
        lda     #1
        sta     p_live
        rts

* ptab: p_tb for the level, if it changed: each band's 25 bytes, the pairs' slots (place 0 of each dither
* table: the same at every place for these colours)
ptab    lda     <level
        cmpa    p_blv
        beq     @x
        sta     p_blv
        ldu     #p_tb
        ldx     #R_DTOP
        bsr     @one
        ldx     #U_DGRD
        bsr     @one
        ldx     #U_DBOT
@one    clr     p_k
@h      clr     p_k2
@l      clrb
        lda     p_k
        beq     @h0
        adda    #$0B
        ldb     a,x
        lslb
        lslb
        lslb
        lslb
@h0     stb     p_t
        clrb
        lda     p_k2
        beq     @l0
        adda    #$0B
        ldb     a,x
@l0     orb     p_t
        stb     ,u+
        inc     p_k2
        lda     p_k2
        cmpa    #5
        blo     @l
        inc     p_k
        lda     p_k
        cmpa    #5
        blo     @h
@x      rts

* place: the pointer from the stick's values: p_nx its x, B its y
place   lda     p_jy
        ldb     #25
        mul
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        pshs    b
        lda     p_jx
        ldb     #5
        mul
        std     p_nx
        puls    b
        rts

* ptick: a frame: the pointer moved to where the stick is, a press offered to the nodes. A = the move's
* key bits (0 none). With the mouse off nothing is read but the keys. A press the irq kept (p_lat: made while the
* rules ran) is taken where the pointer was drawn then, the stick read at the next look
ptick   tst     p_moff                  (step N9b) the mouse off (gMouseDisabled): keys alone
        bne     @kb
        tst     p_lat
        bne     @bt
        bsr     stick
        bsr     place
        cmpb    p_y
        bne     @mv
        pshs    b
        ldd     p_nx
        cmpd    p_x
        puls    b
        beq     @bt
@mv     pshs    b
        lbsr    pshoff
        puls    b
        stb     p_y
        ldd     p_nx
        std     p_x
        lbsr    pshon
@bt     pshs    cc                      the presses: newly down (src/kern/n1.asm pbtn), and those the irq saw
        orcc    #$10                    (its look kept out meanwhile: a press is seen once, by the first look to
        jsr     pbtn                    find it down)
        orb     p_lat
        clr     p_lat
        puls    cc
        bitb    #1
        bne     @l
        bitb    #2
        bne     pdisp
@kb     jmp     kkey                    no press: a key (step N5b7, src/kern/n1.asm kkey, inv.asm pkey)
@l      ldb     #1
        bra     pdisp

* stick: the right port's axes to p_jx, p_jy (the sound's mux off while the DAC is busy; step N8a, src/kern/snd.asm
* sbusy and sfree: the sound's DAC kept meanwhile and given back)
stick   jsr     sbusy                   (step N8a: the sound's DAC held, the sound off, SEL2 = 0: the right port)
        lda     $FF01                   SEL1 = 0: X
        anda    #$F7
        sta     $FF01
        bsr     adc
        ldx     #p_rx
        bsr     pfilt
        lda     $FF01                   SEL1 = 1: Y
        ora     #$08
        sta     $FF01
        bsr     adc
        ldx     #p_ry
        bsr     pfilt
        jmp     sfree                   (the sound's DAC back, the mux to it, the sound on)
* pfilt: A = an axis's reading, X its last reading (p_rx or p_ry; the value taken 2 on): taken when it is the last
* reading again (it stays) or 2 or more from the value taken (it moves: the host's playing found the pointer stopped
* while the stick moved, when every reading had to be read twice), never a step of 1 back and forth (the comparator's
* noise at an edge)
pfilt   cmpa    ,x
        beq     @t
        sta     ,x
        suba    2,x
        bpl     @p
        nega
@p      cmpa    #2
        blo     @x
        lda     ,x
@t      sta     2,x
@x      rts

* adc: A = the selected axis, 0 to 63, by successive approximation on the 6-bit DAC ($FF20 bits 7 to 2,
* the comparator in $FF00 bit 7)
adc     clr     ,-s
        ldb     #$80
@t      tfr     b,a
        ora     ,s
        ora     #$02                    (the RS-232 output bit kept at its idle level)
        sta     $FF20
        nop                             (the comparator's time to settle: four, so that a 6309 in its native mode,
        nop                             one cycle a NOP, waits as long as a 6809 did with two)
        nop
        nop
        tst     $FF00
        bpl     @lo
        anda    #$FC
        sta     ,s
@lo     lsrb
        cmpb    #$02
        bhs     @t
        puls    a
        lsra
        lsra
        rts

K_SMODE         EQU     $1EFD           (step N5f) the rules' nodes: 1 the spell panel's, 4 a member's being moved (N9b),
*                                       5 the target's (rules.h)
* pdisp: B = the press (1 the left button, 2 the right) at the pointer, offered to the screen's nodes in
* order: list 1b's (U_NODES) on the map screen, list 2b's (I_NODES, in the inventory's page, which bank maps
* at $4000) while the inventory is up, list 3b's (I_NODES3) on the character information (while the camp menu is
* up, menu.asm's loop takes the press instead, c_prs); each node x, x + w, y, y + h, the presses taken, the callback's kind,
* its argument (tools/nui.py node_table). A = a move's key bits, 0 none. The inventory's callbacks set
* i_mode, p_sel and i_req, and n1.asm draws the screen's right part again
pdisp   stb     p_c
        clr     p_n
        clr     p_r
        tst     c_on                    the camp menu's loop up (menu.asm): the press is its
        beq     @g0
        stb     c_prs
        lbra    @st
@g0     lda     K_SMODE                 (step N5f) the spell panel up: its fourteen nodes first (list 1a's, and
        beq     @go                     list 2a's, whose two key nodes no press reaches), or the target's prompt:
        cmpa    #1                      list 5 alone, or a member being moved: list 4 (K_SMODE); with the character information up,
        bne     @t                      none of them: list 3a
        ldb     i_mode
        cmpb    #2
        beq     @go
@t      ldx     #I_NSP
        ldb     #14
        cmpa    #4
        blo     @s1
        ldx     #I_N4                   (step N9b)
        ldb     #7
        cmpa    #4
        beq     @s1
        ldx     #I_N5
@s1     stb     p_cnt
@sp     lda     6,x
        anda    p_c
        beq     @sx
        ldd     p_x
        cmpd    ,x
        blo     @sx
        cmpd    2,x
        bhs     @sx
        lda     p_y
        cmpa    4,x
        blo     @sx
        cmpa    5,x
        bhs     @sx
        lda     7,x                     a hit: its kind (14 to 17) and its argument for the rules
        suba    #5
        lbra    @hd
@sx     leax    9,x
        dec     p_cnt
        bne     @sp
        lda     K_SMODE
        cmpa    #1
        beq     @go
        lbra    @st
@go     ldx     #U_NODES
        lda     #NNODES
        ldb     i_mode
        beq     @l
        ldx     #I_NODES
        lda     #NNODES2
        decb
        beq     @l
        ldx     #I_NODES3               (list 3b, the character information's, step N4e; with the spell panel
        lda     #NNODES3                up, list 3a: its first 19, tools/nui.py info_nodes_coco)
        ldb     K_SMODE
        beq     @l
        lda     #19
@l      sta     p_cnt
@n      lda     6,x
        anda    p_c
        lbeq    @nx
        ldd     p_x
        cmpd    ,x
        lblo    @nx
        cmpd    2,x
        lbhs    @nx
        lda     p_y
        cmpa    4,x
        lblo    @nx
        cmpa    5,x
        lbhs    @nx
        ldb     p_n                     a hit: logged
        cmpb    #8
        bhs     @cb
        ldu     #p_log
        lda     p_r
        sta     b,u
        inc     p_n
@cb     lda     7,x
        lbeq    @nx                     0, the view: ClickWallAhead's 0, the walk goes on
        deca
        bne     @mo
        lda     8,x                     1, a member's select: the slot, when it holds a character
        lbsr    @mem
        lbeq    @st
        lda     8,x
        sta     p_sel
        lbra    @nx
@mo     deca
        bne     @k3
        lda     8,x                     2, a move or a turn: its key bits
        lbra    @end
@k3     deca                            3: the walk ends (the others: later steps)
        lbeq     @st
        deca
        bne     @k5
        lda     8,x                     4, OpenInventory: the slot's inventory, when it holds a character
        lbsr    @mem
        beq     @st
        lda     8,x
        sta     p_sel
        lda     #1
        sta     i_mode
        bra     @rq
@k5     deca                            5, 6: SelectNextMember, SelectPrevMember: the next character, wrapping
        cmpa    #5
        bhs     @hd
        cmpa    #4
        beq     @cp
        cmpa    #3
        beq     @tg
        cmpa    #2
        beq     @cl
        ldb     p_sel
@sn     tsta
        bne     @dn
        incb
        cmpb    #6
        blo     @ck
        clrb
        bra     @ck
@dn     decb
        bpl     @ck
        ldb     #5
@ck     pshs    a,b
        tfr     b,a
        lbsr    @mem
        puls    a,b
        beq     @sn
        stb     p_sel
        bra     @rq
@tg     lda     #3                      8, ToggleCharacterInfo: the inventory and its information, one for the
        suba    i_mode                  other
        sta     i_mode
        bra     @rq
@cp     lda     #1                      9, RunCampMenu: n1.asm's loop opens the camp (menu.asm), the
        sta     c_req                   inventory closed first
        tst     i_mode
        beq     @st
@cl     clr     i_mode                  7, RestorePortraitPanel: the blocks again, gCursorSlot 0
        clr     i_cur
@rq     lda     #1
        sta     i_req
        bra     @st
@hd     adda    #5                      10 ClickHandSlot (step N5b3), 11 ClickInventorySlot, 12 the eat box
        sta     h_req                   (N5b4, N5b5): n1.asm's loop has the rules run it
        lda     8,x
        sta     h_slot
        lda     p_y
        sta     h_y
        lda     p_c
        sta     h_btn
@st     clra                            the walk ends
        bra     @end
@nx     leax    9,x
        inc     p_r
        lda     p_r
        cmpa    p_cnt
        lblo    @n
        clra
@end    inc     p_clk
        rts
@mem    ldb     #32                     A = a slot: Z clear when it holds a character (MemberIs(slot, 1))
        mul
        ldu     #PARTY
        lda     d,u
        bita    #1
        rts

* pshoff, pshon: the pointer off the screen on view, on it at p_x, p_y; pnew: on the hidden screen (draw,
* before the flip); pold: off it (after)
pshoff  bsr     pshown
        lbra    poff
pshon   bsr     pshown
        bra     pon
pnew    bsr     pshown
        eora    #PHYS_SCRA^PHYS_SCRB
        bra     pon
pold    bsr     pshown
        eora    #PHYS_SCRA^PHYS_SCRB
        lbra    poff

* pshown: A = the screen on view's first block
pshown  lda     #PHYS_SCRA
        tst     <shown
        beq     @a
        lda     #PHYS_SCRB
@a      rts

* pidx: X = the record of the screen whose first block is A
pidx    ldx     #p_ra
        cmpa    #PHYS_SCRB
        bne     @a
        ldx     #p_rb
@a      rts

* pon: A = a screen: the pointer drawn on it at p_x, p_y (nothing if it is there already, or with the mouse off), what it
* covers saved first
pon     sta     u_scr
        bsr     pidx
        lda     ,x
        ora     p_moff                  (step N9b) none with the mouse off
        lbne    @x
        lbsr    uion
        inc     ,x
        lbsr    pcorner                 the rectangle saved: from the shape's corner, within the screen
        ldd     pr_x
        std     1,x
        lda     pr_y
        sta     3,x
        lbsr    prect
        leay    4,x
@r      ldb     p_c
        pshs    u
@c      lda     ,u+
        sta     ,y+
        decb
        bne     @c
        puls    u
        leau    160,u
        dec     p_r
        bne     @r
        tst     p_icn
        lbne    pidraw                  a carried item's icon
        lbsr    ptab                    then drawn: each line through its band's bytes
        lbsr    prect
        ldx     #p_pd
        lda     p_x+1
        anda    #1
        beq     @e
        leax    144+144,x
@e      lda     p_y
        sta     p_k
@ln     ldy     #p_tb
        lda     p_k
        cmpa    #120
        blo     @bd
        leay    25,y
        cmpa    #124
        blo     @bd
        leay    25,y
@bd     lda     p_c
        sta     p_k2
        pshs    x,u
@by     lda     ,u
        anda    ,x+
        ldb     ,x+
        ora     b,y
        sta     ,u+
        dec     p_k2
        bne     @by
        puls    x,u
        leax    18,x
        leau    160,u
        inc     p_k
        dec     p_r
        bne     @ln
@x      rts

* poff: A = a screen: what the pointer covers there put back (nothing if it is not drawn there)
poff    sta     u_scr
        lbsr    pidx
        tst     ,x
        beq     @x
        lbsr    uion
        clr     ,x
        ldd     1,x
        std     pr_x
        lda     3,x
        sta     pr_y
        lbsr    prect
        leay    4,x
@r      ldb     p_c
        pshs    u
@c      lda     ,y+
        sta     ,u+
        decb
        bne     @c
        puls    u
        leau    160,u
        dec     p_r
        bne     @r
@x      rts

* pcorner: pr_x, pr_y the rectangle the pointer may cover, from the shape's corner: the arrow's is the pointer's place;
* an icon's is 8 pixels up and left (p_cx, p_cy), the rectangle from 0 where that is below 0 (the icon then covers
* less of the 9 bytes and 16 lines than it saves)
pcorner ldd     p_x
        tst     p_icn
        bne     @i
        std     pr_x
        lda     p_y
        sta     pr_y
        rts
@i      subd    #8
        std     p_cx
        bpl     @x0
        ldd     #0
@x0     std     pr_x
        ldb     p_y
        clra
        subd    #8
        std     p_cy
        bpl     @y0
        clrb
@y0     stb     pr_y
        rts

* pidraw: the carried item's icon (p_pd, the cut for the corner's parity: 16 lines of 9 bytes' two VGA colours, 0
* none) at (p_cx, p_cy) on the screen uion maps (u_scr), each pixel through its line's dither table at its place
* (uband; the table's page + 2 for an odd line, + 1 for an odd x), clipped by the screen; at an odd x below 0 the
* icon's last two columns are not drawn (DrawShape's left clip of a 4-bit cell, tools/nui.py shape4): in the cut of
* parity 1 those are byte 7's second pixel and byte 8's first
pidraw  ldx     #p_pd
        ldd     p_cx
        clr     p_q
        bitb    #1
        beq     @ev
        leax    288,x
        tsta
        bpl     @ev
        inc     p_q
@ev     stx     p_src
        asra                            the first byte: the corner's x / 2, rounded down
        rorb
        std     p_b0
        clr     p_k                     the icon's line
@ln     ldb     p_k
        clra
        addd    p_cy
        tsta
        lbmi    @nx                     above the screen
        cmpd    #200
        lbge    @x                      below it: done
        stb     p_yy
        lbsr    uband                   X: the line's dither tables
        tfr     x,d
        ldb     p_yy
        andb    #1
        lslb
        pshs    b
        adda    ,s+
        sta     p_te
        inca
        sta     p_to
        lda     p_yy
        ldb     #160
        mul
        addd    #SCR
        std     p_ln
        clr     p_k2                    the byte
@by     ldb     p_k2
        clra
        addd    p_b0
        tsta
        lbmi    @nb                     left of the screen
        cmpd    #160
        lbge    @nx                     right of it: the line is done
        addd    p_ln
        tfr     d,u
        lda     p_k
        ldb     #18
        mul
        addd    p_src
        tfr     d,x
        ldb     p_k2
        lslb
        abx
        ldd     ,x                      A the first pixel's colour, B the second's (0 none)
        tst     p_q
        beq     @nq
        pshs    a
        lda     p_k2
        cmpa    #8
        puls    a
        lbeq    @nb                     the quirk: column 15 not drawn
        pshs    a
        lda     p_k2
        cmpa    #7
        puls    a
        bne     @nq
        clrb                            nor column 14
@nq     std     p_lr
        tsta
        beq     @or
        tfr     a,b                     the first pixel's slot, to the high nibble
        lda     p_te
        tfr     d,y
        lda     ,y
        lsla
        lsla
        lsla
        lsla
        sta     p_t
        ldb     p_lr+1
        beq     @ol
        lda     p_to                    both: the byte made whole
        tfr     d,y
        lda     ,y
        ora     p_t
        sta     ,u
        bra     @nb
@ol     lda     ,u                      the first only
        anda    #$0F
        ora     p_t
        sta     ,u
        bra     @nb
@or     ldb     p_lr+1                  the second only
        beq     @nb
        lda     p_to
        tfr     d,y
        lda     ,y
        sta     p_t
        lda     ,u
        anda    #$F0
        ora     p_t
        sta     ,u
@nb     inc     p_k2
        lda     p_k2
        cmpa    #9
        lblo    @by
@nx     inc     p_k
        lda     p_k
        cmpa    #16
        lblo    @ln
@x      rts

* prect: the rectangle at (pr_x, pr_y): U its first byte on the screen, p_c its bytes a line (9, fewer at
* the right edge), p_r its lines (16, fewer at the bottom); X kept
prect   lda     pr_y
        ldb     #160
        mul
        addd    #SCR
        tfr     d,u
        ldd     pr_x
        lsra
        rorb
        leau    d,u
        stb     p_c
        lda     #160
        suba    p_c
        cmpa    #9
        bls     @c
        lda     #9
@c      sta     p_c
        lda     #200
        suba    pr_y
        cmpa    #16
        bls     @r
        lda     #16
@r      sta     p_r
        rts

        ENDSECTION
