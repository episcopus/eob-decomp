* ptr.asm: the pointer and the mouse (step N4c, docs/PLAN.md 4.4), transcribed from tools/nui.py's model
* (draw_pointer, dispatch_click, stick_pointer), which the host port's shots prove (nui.py pointer, walk).
*
* The mouse is the right joystick port: a joystick or the Color Mouse, read as the earlier CoCo port read it
* (ports/coco3 src/engine/input.asm): each axis by the 6-bit DAC and the comparator, 0 to 63, a reading
* taken when the same value comes twice in a row. The pointer is at x 5 * jx (0 to 315), y 25 * jy / 8
* (0 to 196); its button 1 is the mouse's left button, button 2 the right.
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
        IMPORT  uion

SCR             EQU     $6000
PARTY           EQU     $1700           ui.asm's party table: a member's 32 bytes, its status first
u_scr           EQU     $103D           ui.asm's: the screen uion maps
R_DTOP          EQU     $1200           ui.asm's: the level's dither table above the split (place 0 first)
shown           EQU     $8D             n1.asm's (the direct page): the screen on view, 0 A, 1 B
level           EQU     $91             and the level

p_x             EQU     $1B00           word: the pointer (its hot spot, the shape's corner)
p_y             EQU     $1B02
p_btn           EQU     $1B03           the buttons down at the last look: bit 0 the left, bit 1 the right
p_rx            EQU     $1B04           the axes' last readings, and the values taken
p_ry            EQU     $1B05
p_jx            EQU     $1B06
p_jy            EQU     $1B07
p_sel           EQU     $1B08           gInventoryMember
p_clk           EQU     $1B09           the presses offered to the nodes (for the harness)
p_n             EQU     $1B0A           the nodes the last one called (to 8, in p_log)
p_log           EQU     $1B0B
p_c             EQU     $1B13           prect: a line's bytes; pdisp: the press
p_r             EQU     $1B14           prect: the lines; pdisp: the node
pr_x            EQU     $1B15           word: prect's corner
pr_y            EQU     $1B17
p_nx            EQU     $1B18           word: place's x
p_blv           EQU     $1B1A           the level ptab made p_tb for ($FF none)
p_k             EQU     $1B1B           counters
p_k2            EQU     $1B1C
p_k3            EQU     $1B1D
p_t             EQU     $1B1E
p_cnt           EQU     $1B1F           pdisp: the list's nodes
p_ra            EQU     $1B20           screen A's: drawn (1), its x (word) and y, then what it covers (144)
p_rb            EQU     $1BB4           screen B's (to $1C47)
p_pd            EQU     $1C48           the shape cut for x even, then odd: 16 lines of 9 (mask, pair) (to $1E87)
p_tb            EQU     $1E88           the pairs' bytes above the split, on the guard lines, below (3 by 25)

* pinit: nothing drawn, no button down, member 0 selected (EnterMapScreen), the stick read until it is steady
pinit   clr     p_ra
        clr     p_rb
        clr     p_btn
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
* the shape cut: for parity p, line r, byte k, the pixels 2k - p and 2k - p + 1 (none outside 0 to 15)
        ldx     #U_PTR
        lda     ,x
        sta     $FFA2
        ldx     1,x
        leax    2,x                     past its width and height
        ldu     #p_pd
        clr     p_k
@p      clr     p_k2
@r      clr     p_k3
@b      lda     p_k3
        lsla
        suba    p_k
        bsr     pix
        pshs    a
        lda     p_k3
        lsla
        suba    p_k
        inca
        bsr     pix
        tfr     a,b
        puls    a
        bsr     pair
        inc     p_k3
        lda     p_k3
        cmpa    #9
        blo     @b
        inc     p_k2
        lda     p_k2
        cmpa    #16
        blo     @r
        inc     p_k
        lda     p_k
        cmpa    #2
        blo     @p
        rts

* pix: A = a pixel's place on line p_k2 of the shape at X (-1 to 17): A = its colour, 0 none
pix     tsta
        bmi     @z
        cmpa    #16
        bhs     @z
        ldb     p_k2
        lslb
        lslb
        lslb
        lslb
        pshs    b
        adda    ,s+
        pshs    x
        tfr     a,b
        abx
        lda     ,x
        puls    x,pc
@z      clra
        rts

* pair: A, B = a byte's two pixels' colours (0 none): U <- its mask (the nibbles kept), its pair (5 * the
* first's index + the second's: 0 none, 1 to 4 for 0Ch to 0Fh)
pair    pshs    d
        clrb
        lda     ,s
        bne     @h
        orb     #$F0
@h      lda     1,s
        bne     @l
        orb     #$0F
@l      stb     ,u+
        lda     ,s
        beq     @k1
        suba    #$0B
@k1     ldb     #5
        mul
        stb     p_t
        lda     1,s
        beq     @k2
        suba    #$0B
@k2     adda    p_t
        sta     ,u+
        puls    d,pc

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
* key bits (0 none)
ptick   bsr     stick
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
@bt     lda     #$FF                    the buttons: every column high, button 1 PA0, button 2 PA2 (low)
        sta     $FF02
        lda     $FF00
        coma
        anda    #$05
        bita    #$04
        beq     @b1
        eora    #$06                    PA2 to bit 1
@b1     tfr     a,b
        lda     p_btn
        stb     p_btn
        coma
        pshs    a
        andb    ,s+                     the presses: down now, not before
        bitb    #1
        bne     @l
        bitb    #2
        bne     pdisp
        clra
        rts
@l      ldb     #1
        bra     pdisp

* stick: the right port's axes to p_jx, p_jy (the sound's mux off while the DAC is busy)
stick   lda     $FF23
        anda    #$F7
        sta     $FF23
        lda     $FF03                   SEL2 = 0: the right port
        anda    #$F7
        sta     $FF03
        lda     $FF01                   SEL1 = 0: X
        anda    #$F7
        sta     $FF01
        bsr     adc
        cmpa    p_rx
        beq     @x1
        sta     p_rx
        bra     @y
@x1     sta     p_jx
@y      lda     $FF01                   SEL1 = 1: Y
        ora     #$08
        sta     $FF01
        bsr     adc
        cmpa    p_ry
        beq     @y1
        sta     p_ry
        rts
@y1     sta     p_jy
        rts

* adc: A = the selected axis, 0 to 63, by successive approximation on the 6-bit DAC ($FF20 bits 7 to 2,
* the comparator in $FF00 bit 7)
adc     clr     ,-s
        ldb     #$80
@t      tfr     b,a
        ora     ,s
        ora     #$02                    (the RS-232 output bit kept at its idle level)
        sta     $FF20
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
        beq     @go
        stb     c_prs
        clra
        lbra    @end
@go     ldx     #U_NODES
        lda     #NNODES
        ldb     i_mode
        beq     @l
        ldx     #I_NODES
        lda     #NNODES2
        decb
        beq     @l
        ldx     #I_NODES3               (list 3b, the character information's, step N4e)
        lda     #NNODES3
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
        beq     @st
        lda     8,x
        sta     p_sel
        bra     @nx
@mo     deca
        bne     @k3
        lda     8,x                     2, a move or a turn: its key bits
        bra     @end
@k3     deca                            3: the walk ends (the others: later steps)
        beq     @st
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

* pon: A = a screen: the pointer drawn on it at p_x, p_y (nothing if it is there already), what it covers
* saved first
pon     sta     u_scr
        bsr     pidx
        tst     ,x
        lbne    @x
        lbsr    uion
        inc     ,x
        ldd     p_x
        std     1,x
        std     pr_x
        lda     p_y
        sta     3,x
        sta     pr_y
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
        bsr     prect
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
