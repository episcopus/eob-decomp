* menu.asm: the camp menu (step N4f, docs/PLAN.md 4.4): RunCampMenu (ovl1:1ACD) and the button lists it builds
* (BuildMenuButtons ovl1:1153, DrawListNode ovl1:1551, DrawFramedPanel 0D1C:0C21), transcribed from tools/nui.py's
* model (camp_pass, build_menu, draw_list_node, framed_panel), which the host port's shots prove (nui.py camp).
*
* The camp's window is text window 10, the view and the option field under it (x 0 to 175, lines 0 to 143). A
* menu is built on the hidden screen and copied to the one on view, as the PC builds it on page 2; a button lit,
* let go or flashed is drawn on the screen on view, the pointer off it meanwhile. Each frame the pointer moves
* (ptr.asm ptick, whose pdisp leaves a press here while c_on is set) and one pass of the PC's loop runs: the menu
* asked for built; a press on a button flashes it and acts; else the selectable button under the pointer is the
* one to light; then it is lit. The buttons that act: the Exits, Preferences, Game Options, and the tunes, the
* sounds and the bar graphs (the blocks drawn again, n1.asm mpanel). The others (rest, spells, scrolls, load,
* save, drop, quit: step N7; the mouse, which would leave keyboard play) are flashed and do nothing. On the way
* out the option field goes back on both screens; n1.asm's camp then draws the view (DrawViewFrame).
*
* This code lives in the camp's page (PHYS_MENU) at $5400, above its data (M_ symbols, tools/nui.py menu_bake),
* mapped at $4000 by n1.asm's camp; it calls the primitives of ui.asm (which leave $4000 alone) and the pointer's
* routines, in the interface's data page at $3800.

        INCLUDE level.inc
        INCLUDE ui.inc
        INCLUDE inv.inc
        INCLUDE menu.inc
        INCLUDE rt.inc                  ide_lba (mitems, mlsave read the card)
        INCLUDE rules.inc               ST_BASE, R_BSS (mlsave)

        SECTION menucode
        EXPORT  mcamp,mitems,mlsave,spanel,sclose
        IMPORT  ptick,pshoff,pshon,uion,uband,solid,upanel,fillr,mpanel,ide_read,start,utext,vline,uioff

FILL            EQU     $84             gPanelFillColour, gPanelHighlight, gPanelShadow (SetUiPalette)
HILITE          EQU     $82
SHADE           EQU     $87
WHITE           EQU     $0F             DrawListNode's label, and lit
LIT             EQU     6
DARK            EQU     $0C             DrawShadowText's shadow
P_BARS          EQU     $1700+193       gBarGraphsOn (ui.asm)
shown           EQU     $8D             n1.asm's (the direct page): the screen on view, 0 A, 1 B
H_FRAMES        EQU     $F6             and the vertical syncs seen (word)
p_x             EQU     $1B00           ptr.asm's: the pointer
p_y             EQU     $1B02
u_x             EQU     $1030           ui.asm's
u_y             EQU     $1032
u_col           EQU     $1036
u_bg            EQU     $1037           ui.asm's: utext's background (0 none)
u_scr           EQU     $103D
u_par           EQU     $1041
u_pa            EQU     $104F
u_pb            EQU     $1050
u_pf            EQU     $1051
u_pnf           EQU     $1052
* the camp's scratch
m_i             EQU     $1FB0           a button
m_n             EQU     $1FB1           a count
m_d             EQU     $1FB2           word: a button's record
m_f             EQU     $1FB4           DrawListNode's first, highlight, second
m_h             EQU     $1FB5
m_s             EQU     $1FB6
m_str           EQU     $1FB7           word: a string
m_p             EQU     $1FB9           word: mtext's
m_cx            EQU     $1FBB           word
m_g             EQU     $1FBD           word: a glyph
m_k             EQU     $1FBF
m_yy            EQU     $1FC0
m_s1            EQU     $1FC1
m_bits          EQU     $1FC2
m_t2            EQU     $1FC3           word
m_t             EQU     $1FC5
m_in            EQU     $1FC6           framed's inset
m_fr            EQU     $1FC7           word: framed's box
m_y1            EQU     $1FC9
m_y2            EQU     $1FCA
m_hov           EQU     $1FCB           hit's test: 0 a press's, 1 the pointer over
m_r             EQU     $1FCC           mcopy's line
m_m             EQU     $1FCD           a menu
m_hi            EQU     $1FCE           mtext's slot in the high nibble
m_par           EQU     $1FCF           and the pixel's place: 0 the high nibble, $FF the low

* mcamp: RunCampMenu: the option field saved, the Camp menu, the loop until an Exit leaves it
mcamp   lda     #1
        sta     c_on
        clr     c_prs
        lbsr    pshoff                  SaveOptionField, from the screen on view (pshoff maps it)
        ldx     #$6000+120*160
        ldu     #M_SAVE
        lda     #24
        sta     m_n
@sv     ldb     #44
@sw     ldy     ,x++
        sty     ,u++
        decb
        bne     @sw
        leax    72,x
        dec     m_n
        bne     @sv
        lbsr    pshon
        clr     c_next                  nextMenu MENU_CAMP, curMenu -1, none lit
        lda     #$FF
        sta     c_cur
        sta     c_lit
        sta     c_hot
@loop   clr     H_CMP
        ldd     <H_FRAMES               a frame
@w      cmpd    <H_FRAMES
        beq     @w
        lbsr    ptick                   the pointer, and a press left in c_prs
        lbsr    mpass
        tst     c_on
        bne     @loop
        clr     H_CMP
        lda     K_CLK                   the menu's time not the game's (step N5c: the PC's clock stops for
        ora     #2                      the camp; src/rules/kern.c r_clock)
        sta     K_CLK
        rts

* mpass: one pass of the loop
mpass   lda     c_next
        cmpa    #$FF
        beq     @np
        lbsr    build                   the menu asked for; its first button to light when it is another
        lda     c_next
        cmpa    c_cur
        beq     @sm
        lbsr    mrec
        lda     ,x
        sta     c_hot
        lda     #$FF
        sta     c_lit
@sm     lda     c_next
        sta     c_cur
        lda     #$FF
        sta     c_next
@np     ldb     c_prs
        clr     c_prs
        cmpb    #1                      a left press (the nodes take only those, flags 1100h) on a button
        bne     @hv
        clr     m_hov
        lbsr    hit
        cmpa    #$FF
        beq     @hv
        sta     m_i
        lbsr    flash
        lbsr    act
        bra     @end
@hv     lda     #1                      else the selectable button under the pointer, the one to light
        sta     m_hov
        lbsr    hit
        cmpa    #$FF
        beq     @end
        sta     c_hot
@end    tst     c_on                    the one to light lit, the one lit before let go
        beq     @x
        lda     c_next
        cmpa    #$FF
        bne     @x
        lda     c_lit
        cmpa    c_hot
        beq     @x
        lda     #1
        sta     H_CMP
        lbsr    pshoff
        lda     c_lit
        ldb     #1
        lbsr    nodes
        lda     c_hot
        ldb     #3
        lbsr    nodes
        lbsr    pshon
        lda     c_hot
        sta     c_lit
@x      rts

* flash: button m_i pressed: the one lit let go, m_i drawn pressed, 5 frames, drawn let go and lit
flash   lda     #1
        sta     H_CMP
        lbsr    pshoff
        lda     c_lit
        ldb     #1
        lbsr    nodes
        lda     m_i
        ldb     #7
        lbsr    nodes
        ldb     #5                      WaitFrames(5)
@f      ldx     <H_FRAMES
@w      cmpx    <H_FRAMES
        beq     @w
        decb
        bne     @f
        lda     m_i
        ldb     #3
        lbsr    nodes
        lbsr    pshon
        lda     #$FF
        sta     c_lit
        lda     m_i
        sta     c_hot
        rts

* act: what button m_i does (RunCampMenu's switch)
act     lda     m_i
        cmpa    #6                      the Exits: from the Camp, out; from the others, the Camp
        beq     @ex
        cmpa    #11
        beq     @ex
        cmpa    #16
        beq     @ex
        cmpa    #4                      Preferences, Game Options
        beq     @pr
        cmpa    #5
        beq     @go
        cmpa    #12                     the tunes, the sounds
        beq     @tu
        cmpa    #13
        beq     @so
        cmpa    #14                     the bar graphs, and the blocks again
        bne     @x
        lda     P_BARS
        eora    #1
        sta     P_BARS
        lbsr    mpanel
        bra     @pr
@tu     lda     #1
        bra     @tg
@so     lda     #2
@tg     eora    P_PREFS
        sta     P_PREFS
@pr     lda     #2
        sta     c_next
@x      rts
@go     lda     #1
        sta     c_next
        rts
@ex     tst     c_cur
        beq     @out
        clr     c_next
        rts
@out    lda     #1                      out of the camp: the option field back on both screens
        sta     H_CMP
        lbsr    pshoff
        lbsr    frest
        lbsr    pshon
        lbsr    mhid
        lbsr    frest
        clr     c_on
        rts
frest   ldx     #$6000+120*160          DrawOptionField: M_SAVE to lines 120 to 143 of the screen mapped
        ldu     #M_SAVE
        lda     #24
        sta     m_n
@l      ldb     #44
@c      ldy     ,u++
        sty     ,x++
        decb
        bne     @c
        leax    72,x
        dec     m_n
        bne     @l
        rts

* menu: X = the menu record of c_cur (M_MENUS: first, count, the header's colour, its string)
menu    lda     c_cur
mrec    ldb     #5
        mul
        ldx     #M_MENUS
        abx
        rts

* hit: A = the button of the menu up whose box holds the pointer, $FF none: a press's test (m_hov 0: x to
* x + w - 1, DispatchNodeEvent's) or the pointer over a selectable one (1: x to x + w, IsPointInRect's)
hit     bsr     menu
        lda     ,x
        sta     m_i
        lda     1,x
        sta     m_n
@l      lda     m_i
        ldb     #12
        mul
        addd    #M_DEFS
        tfr     d,x
        tst     m_hov
        beq     @t
        lda     4,x
        bita    #2
        beq     @nx
@t      ldb     ,x                      x <= px < x + w (+ 1 for the pointer over)
        clra
        std     m_t2
        ldd     p_x
        cmpd    m_t2
        blo     @nx
        ldb     ,x
        clra
        addb    2,x
        adca    #0
        addb    m_hov
        adca    #0
        std     m_t2
        ldd     p_x
        cmpd    m_t2
        bhs     @nx
        lda     1,x                     the same for y
        adda    3,x
        adda    m_hov
        sta     m_t
        lda     p_y
        cmpa    1,x
        blo     @nx
        cmpa    m_t
        bhs     @nx
        lda     m_i
        rts
@nx     inc     m_i
        dec     m_n
        bne     @l
        lda     #$FF
        rts

* mhid, mshw: the hidden screen, the one on view, as u_scr, mapped
mhid    lda     #PHYS_SCRB
        tst     <shown
        beq     @s
        lda     #PHYS_SCRA
@s      sta     u_scr
        lbra    uion
mshw    lda     #PHYS_SCRA
        tst     <shown
        beq     @t
        lda     #PHYS_SCRB
@t      sta     u_scr
        lbra    uion

* build: BuildMenuButtons(A) on the hidden screen (window 10 cleared in the fill and framed, the header with its
* shadow at (5, 5), each button as let go), then copied to the screen on view (CopyRegion)
build   sta     m_m
        lda     #1
        sta     H_CMP
        lbsr    mhid
        lda     #FILL
        sta     u_col
        ldx     #0
        ldy     #175
        clra
        ldb     #143
        lbsr    fillr
        clr     m_f
        clr     m_s
        ldx     #M_WIN
        lbsr    framed
        lda     m_m
        lbsr    mrec
        lda     2,x
        sta     u_col
        ldd     3,x
        std     m_str
        ldd     #5
        std     u_x
        lda     #5
        sta     u_y
        lbsr    mshad
        lda     m_m
        lbsr    mrec
        lda     ,x
        sta     m_i
        lda     1,x
        sta     m_n
@b      lda     m_i
        clrb
        lbsr    nodes
        inc     m_i
        dec     m_n
        bne     @b
        lbsr    pshoff                  copied, 8 lines at a time through M_BUF
        clr     m_r
@ch     lbsr    mhid
        lbsr    @ln
        ldu     #M_BUF
        lbsr    @rd
        lbsr    mshw
        lbsr    @ln
        ldu     #M_BUF
        lbsr    @wr
        lda     m_r
        adda    #8
        sta     m_r
        cmpa    #144
        blo     @ch
        lbra    pshon
@ln     lda     m_r
        ldb     #160
        mul
        addd    #$6000
        tfr     d,x
        lda     #8
        sta     m_k
        rts
@rd     ldb     #44
@r      ldy     ,x++
        sty     ,u++
        decb
        bne     @r
        leax    72,x
        dec     m_k
        bne     @rd
        rts
@wr     ldb     #44
@v      ldy     ,u++
        sty     ,x++
        decb
        bne     @v
        leax    72,x
        dec     m_k
        bne     @wr
        rts

* nodes: DrawListNode(A, B bit 2 first, bit 1 highlight, bit 0 second) on the screen mapped; A $FF nothing
nodes   cmpa    #$FF
        lbeq    @x
        clr     m_f
        clr     m_h
        clr     m_s
        lsrb
        rol     m_s
        lsrb
        rol     m_h
        lsrb
        rol     m_f
        ldb     #12
        mul
        addd    #M_DEFS
        tfr     d,x
        stx     m_d
        lda     4,x                     a frame, when the button has one
        bita    #1
        beq     @lb
        lbsr    framed
@lb     ldx     m_d                     the label: for a setting, its ON or OFF form
        ldy     8,x
        lda     5,x
        beq     @s
        cmpa    #4                      the mouse: on (keyboard play is not done)
        beq     @s
        cmpa    #3
        bne     @tp
        tst     P_BARS
        bne     @s
        bra     @off
@tp     anda    P_PREFS                 1 the tunes (bit 0), 2 the sounds (bit 1)
        bne     @s
@off    ldy     10,x
@s      cmpy    #0
        beq     @x
        sty     m_str
        clr     u_x
        lda     6,x
        sta     u_x+1
        lda     7,x
        sta     u_y
        lda     #WHITE
        tst     m_h
        beq     @c
        lda     #LIT
@c      sta     u_col
        lda     m_f
        ora     m_s
        lbne    mtext
        lbra    mshad
@x      rts

* framed: DrawFramedPanel(X -> x, y, w, h; m_f first, m_s second): the outer bevel (flat in the fill when first),
* the inner one inside it, filled unless second
framed  stx     m_fr
        lda     #HILITE
        ldb     #SHADE
        tst     m_f
        beq     @o
        lda     #FILL
        tfr     a,b
@o      sta     u_pa
        stb     u_pb
        lda     #1
        sta     u_pnf
        clr     m_in
        lbsr    @box
        lda     #HILITE
        sta     u_pa
        lda     #SHADE
        sta     u_pb
        lda     #FILL
        sta     u_pf
        lda     m_s
        sta     u_pnf
        inc     m_in
@box    ldx     m_fr                    upanel(x + in, y + in, x + w - 1 - in, y + h - 1 - in)
        ldb     ,x
        clra
        addb    m_in
        adca    #0
        pshs    d
        ldb     ,x
        clra
        addb    2,x
        adca    #0
        subd    #1
        subb    m_in
        sbca    #0
        pshs    d
        lda     1,x
        adda    m_in
        sta     m_y1
        lda     1,x
        adda    3,x
        deca
        suba    m_in
        sta     m_y2
        puls    y
        puls    x
        lda     m_y1
        ldb     m_y2
        lbra    upanel

* mshad: DrawShadowText(m_str, u_x, u_y, u_col, 0) in the 8 by 8 font: the shadow in 0Ch at (x - 1, y),
* (x - 1, y + 1) and (x, y + 1), then the text
mshad   lda     u_col
        pshs    a
        lda     #DARK
        sta     u_col
        ldd     u_x
        subd    #1
        std     u_x
        lbsr    mtext
        inc     u_y
        lbsr    mtext
        ldd     u_x
        addd    #1
        std     u_x
        lbsr    mtext
        dec     u_y
        puls    a
        sta     u_col

* mtext: the string m_str at (u_x, u_y) in u_col, the 8 by 8 font (M_FONT: a byte a line), set pixels only
* (gDrawText with no background), each line's colour by its solid table (ui.asm uband, solid). A glyph's blank
* lines are skipped, and a line ends at its last set pixel
mtext   ldx     m_str
        stx     m_p
        ldd     u_x
        std     m_cx
@ch     ldx     m_p
        ldb     ,x+
        lbeq    @x
        stx     m_p
        andb    #$7F
        lda     #8
        mul
        addd    #M_FONT
        std     m_g
        clr     m_k
@row    ldx     m_g
        ldb     m_k
        lda     b,x
        beq     @nl                     a blank line
        sta     m_bits
        ldb     u_y
        addb    m_k
        stb     m_yy
        lbsr    uband
        ldb     u_col
        lbsr    solid
        sta     m_s1
        lsla
        lsla
        lsla
        lsla
        sta     m_hi
        ldb     m_yy
        lda     #160
        mul
        addd    #$6000
        std     m_t2
        ldd     m_cx
        lsra
        rorb
        addd    m_t2
        tfr     d,u
        clr     m_par
        lda     m_cx+1
        lsra
        bcc     @ev
        com     m_par
@ev     ldb     m_bits
@px     lslb
        bcc     @nx
        tst     m_par
        bne     @lo
        lda     ,u
        anda    #$0F
        ora     m_hi
        sta     ,u
        bra     @nx
@lo     lda     ,u
        anda    #$F0
        ora     m_s1
        sta     ,u
@nx     com     m_par
        bne     @np
        leau    1,u
@np     tstb
        bne     @px
@nl     inc     m_k
        lda     m_k
        cmpa    #8
        blo     @row
        ldd     m_cx
        addd    #8
        std     m_cx
        lbra    @ch
@x      rts

* ---- the floor's items (step N5b6) and the saved game: code the program calls rarely, kept here out of its room
* at $E000 (n1.asm kitems and the boot map this page at $4000 for it)

PHYS_ICACHE     EQU     $3E             the floor pictures' cache: the pictures a level's pack does not hold
CBUF            EQU     $0400           a sector (n1.asm's BUF)
pakbase         EQU     $E5             n1.asm's: LEVELS.PAK's first sector (3 bytes)
level           EQU     $91             and the level on view
mi_src          EQU     $1EEB           word: the rules' lists
mi_n            EQU     $1EED           the items left of a cell's list
c_ptr           EQU     $1EEE           word: the cache's bytes used
c_lvl           EQU     $1EF0           the level the cache holds pictures for
mi_ent          EQU     $1EF1           word: the picture's entries in I_PICS
mi_y            EQU     $1EF3           word: the list item

* mitems: X = the rules' lists (src/rules/floor.c r_post: each cell, its count and items, ended by the cell 0FFFFh)
* into the window's first two pages, mapped at $6000 and $8000 for it: I_CELLS cleared, each list copied into
* I_LISTS and its cell pointed at it; each picture a list names that the window has no block for (its entry's block
* 0) read from the level's pack into the cache (mload); an item whose picture does not fit is not drawn (its place
* 0FFh, which n1.asm's items passes). The caller (kserv) maps the rules' pages back after
mitems  cmpx    #0                      no lists: the end of the game (k_end)
        lbeq    mend
        stx     mi_src
        lda     <level                  a level not the cache's: the cache emptied
        cmpa    c_lvl
        beq     @lv
        sta     c_lvl
        clr     c_ptr
        clr     c_ptr+1
@lv     lda     #PHYS_WIN
        sta     $FFA3
        inca
        sta     $FFA4
        ldx     #I_CELLS
        ldd     #0
@cz     std     ,x++
        cmpx    #I_CELLS+2048
        blo     @cz
        ldy     #I_LISTS
        ldx     mi_src
@rec    ldd     ,x++                    a cell, or the end
        cmpa    #$FF
        beq     @x
        lslb
        rola
        addd    #I_CELLS
        tfr     d,u
        sty     ,u
        lda     ,x+
        sta     ,y+
        sta     mi_n
        beq     @rec
@it     ldb     #5
@cp     lda     ,x+
        sta     ,y+
        decb
        bne     @cp
        ldu     -2,y                    its picture's entries
        tst     ,u
        bne     @nx
        pshs    x
        sty     mi_y
        stu     mi_ent
        bsr     mload
        ldy     mi_y
        puls    x
        bcc     @nx
        lda     #$FF                    not loaded: not drawn
        sta     -5,y
@nx     dec     mi_n
        bne     @it
        bra     @rec
@x      rts

* mend: the end of the game (src/rules/rcom.asm k_end, from CheckPartyWiped, step N5c): its message is in the
* message window; once no key or button is down, then one is, the program from its start, the saved game read
* again. (The PC clears the screen's lower part for the message and returns to DOS)
mend    bsr     @any
        bne     mend
@w      bsr     @any
        beq     @w
        jmp     start
@any    clr     $FF02                   every column: a key, or a button (rows 0 and 1 whatever the columns)
        lda     $FF00
        ldb     #$FF
        stb     $FF02
        coma
        anda    #$7F
        rts

* mload: the picture whose entries are at mi_ent (I_PICS + 20 * p) read from the level's pack (I_PSRC + 3 * p: its
* first sector from the pack's first and its count) into the cache at c_ptr, and its four entries made the cache's
* (block PHYS_ICACHE, address $6000 + c_ptr + the sprite's offset in the picture). Carry set: it does not fit
mload   ldd     mi_ent                  p = (the entries - I_PICS) / 20
        subd    #I_PICS
        ldx     #0
@dv     subd    #20
        bcs     @p
        leax    1,x
        bra     @dv
@p      tfr     x,d
        lda     #3
        mul
        addd    #I_PSRC
        tfr     d,u
        ldb     2,u                     the sectors
        lslb                            (512 each: the cache's bytes after them)
        clra
        addd    c_ptr
        cmpd    #$2000
        bls     @fit
        orcc    #1
        rts
@fit    pshs    u
        clr     <ide_lba                the directory, then LEVELS.PAK's index
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        lbcs    mfail
        lda     <pakbase
        sta     <ide_lba
        ldd     <pakbase+1
        std     <ide_lba+1
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        lbcs    mfail
        ldb     <level                  the level's pack's first sector: LEVELS.PAK's, plus the index's word
        lslb
        ldx     #CBUF
        abx
        ldd     ,x
        puls    u
        addd    ,u                      plus the picture's
        addd    <pakbase+1
        std     <ide_lba+1
        lda     <pakbase
        adca    #0
        sta     <ide_lba
        lda     #PHYS_ICACHE
        sta     $FFA5
        ldd     #$A000
        addd    c_ptr
        tfr     d,x
        ldb     2,u
        pshs    b
        lbsr    ide_read
        lbcs    mfail
        ldu     mi_ent                  the entries: the cache's block, and its address for the block window
        ldb     #4
@en     lda     #PHYS_ICACHE
        sta     ,u
        pshs    b
        ldd     1,u
        addd    #$6000
        addd    c_ptr
        std     1,u
        puls    b
        leau    5,u
        decb
        bne     @en
        puls    b
        lslb
        clra
        addd    c_ptr
        std     c_ptr
        andcc   #$FE
        rts
mfail   lda     #$24                    the card failed: a red border, stopped
        sta     $FF9A
@h      bra     @h

* mlsave: the saved game (SAVE.DAT, the card directory's fourth entry: tools/nsave.py, the PC's EOBDATA.SAV as the
* native state, then its level's monsters at ST_MONS) into the state's pages, mapped in slots 5 and 6: its 19 sectors
* from ST_BASE, which end at R_BSS; then the rules' bank 6 (step N5e)
mlsave  clr     <ide_lba
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        bcs     mfail
        lda     CBUF+96+13              SAVE.DAT's first sector (its low three bytes)
        sta     <ide_lba
        ldd     CBUF+96+14
        std     <ide_lba+1
        ldx     #ST_BASE
        ldb     #(R_BSS-ST_BASE)/512
        lbsr    ide_read
        bcs     mfail
        lda     CBUF+128+13             (step N5e) then the rules' bank in a page boot1 ran in (PHYS_RB6: RULES3B.BIN,
        sta     <ide_lba                the card's fifth file, 8 KB) through slot 3
        ldd     CBUF+128+14
        std     <ide_lba+1
        lda     #PHYS_RB6
        bsr     mbank
        bcs     mfail
        lda     CBUF+160+13             (step N5f) and bank 7 (PHYS_RB7: RULES3C.BIN, the sixth file)
        sta     <ide_lba
        ldd     CBUF+160+14
        std     <ide_lba+1
        lda     #PHYS_RB7
        bsr     mbank
        bcs     mfail
        lda     CBUF+192+13             and bank 8 (PHYS_RB8: RULES3D.BIN, the seventh file)
        sta     <ide_lba
        ldd     CBUF+192+14
        std     <ide_lba+1
        lda     #PHYS_RB8
        bsr     mbank
        bcs     mfail
        rts
* mbank: A = a physical block: 16 sectors from ide_lba into it, through slot 3 (put back after); carry on a fault
mbank   ldb     $FFA3
        pshs    b
        sta     $FFA3
        ldx     #$6000
        ldb     #16
        lbsr    ide_read
        puls    a
        sta     $FFA3
        rts

* ---- the spell panel (step N5f)
* spanel: DrawSpellPanel (0EF3:2295) from the rules' rows (X: the level, the slot, then seven 0-ended rows:
* src/rules/spellui.c post), on both screens, the pointer off the one on view meanwhile: the area filled, the five
* level tabs (the selected one raised in the panel's colours, the others in the unselected tabs'), their labels, the
* inner panel, the six rows and ABORT SPELL (the slot's on the highlight 0Bh), the line at its left
sp_buf          EQU     $1FB0           (the camp's scratch: the camp is not up meanwhile) word: the rows
sp_i            EQU     $1FB2
sp_p            EQU     $1FB3           word
spanel  stx     sp_buf
        lbsr    uion
        lbsr    pshoff
        lda     #PHYS_SCRA
        bsr     @one
        lda     #PHYS_SCRB
        bsr     @one
        lbsr    pshon
        lbra    uioff
@one    sta     u_scr
        lda     #FILL                   gFillRect(46h, 7Ah, 0AFh, 0AFh, the fill)
        sta     u_col
        ldx     #70
        ldy     #175
        lda     #122
        ldb     #175
        lbsr    fillr
        clr     sp_i                    the tabs: gSpellCells (71 + 21i, 122) to (91 + 21i, 130)
@tab    ldx     sp_buf
        lda     ,x
        cmpa    sp_i
        bne     @un
        ldd     #HILITE*256+SHADE
        std     u_pa
        lda     #FILL
        bra     @tf
@un     ldd     #$B1B8
        std     u_pa
        lda     #$B4
@tf     sta     u_pf
        clr     u_pnf
        lda     sp_i
        ldb     #21
        mul
        addd    #71
        tfr     d,x
        leay    20,x
        lda     #122
        ldb     #130
        lbsr    upanel
        lda     sp_i                    its label (1ST .. 5TH) at (73 + 21i, 124), 0Ch
        ldb     #21
        mul
        addd    #73
        std     u_x
        lda     #124
        sta     u_y
        lda     #$0C
        sta     u_col
        clr     u_bg
        ldb     sp_i
        lda     #4
        mul
        ldx     #sp_lab
        abx
        lbsr    utext
        inc     sp_i
        lda     sp_i
        cmpa    #5
        blo     @tab
        ldd     #HILITE*256+SHADE       the inner panel (71, 131) to (175, 174)
        std     u_pa
        lda     #FILL
        sta     u_pf
        ldx     #71
        ldy     #175
        lda     #131
        ldb     #174
        lbsr    upanel
        ldx     sp_buf                  the rows at (73, 132 + 6i), 0Fh on the fill or (the slot's) 0Bh
        leax    2,x
        stx     sp_p
        clr     sp_i
@row    ldd     #73
        std     u_x
        lda     sp_i
        ldb     #6
        mul
        addb    #132
        stb     u_y
        lda     #$0F
        sta     u_col
        lda     #FILL
        ldx     sp_buf
        ldb     1,x
        cmpb    sp_i
        bne     @bg
        lda     #$0B
@bg     sta     u_bg
        ldx     sp_p
        lbsr    utext
        ldx     sp_p                    past the row's 0
@sk     tst     ,x+
        bne     @sk
        stx     sp_p
        inc     sp_i
        lda     sp_i
        cmpa    #7
        blo     @row
        lda     #SHADE                  gDrawLine(47h, 7Ah, 47h, 0AEh, the shadow)
        sta     u_col
        ldx     #71
        lda     #122
        ldb     #174
        lbra    vline
sp_lab  FCC     "1ST"
        FCB     0
        FCC     "2ND"
        FCB     0
        FCC     "3RD"
        FCB     0
        FCC     "4TH"
        FCB     0
        FCC     "5TH"
        FCB     0

* sclose: RedrawPartyPanel's restore (gRestoreRect(8, 7Ah, 0Eh, 37h): columns 64 to 175, lines 122 to 176) as the
* play screen has it, from START.IMG on the card (its second file: a header sector, then screen A's first page): its
* sectors 39 to 56 (lines 121 to 177) into CBUF one at a time, their bytes in the area into a screen's pages 2 and 3
* (mapped at $8000), once for each screen; the compass drawn again with the next view (n1.asm cdir)
sp_sec          EQU     $1FB5           the sector (of the 18)
sp_ln           EQU     $1FB6           word: the line of the byte
sp_col          EQU     $1FB8           its column (0 to 159)
sclose  lbsr    uion
        lbsr    pshoff
        lda     #PHYS_SCRA
        bsr     @pass
        lda     #PHYS_SCRB
        bsr     @pass
        lda     #$FF
        sta     <$F8                    (n1.asm cdir: the compass on neither screen)
        sta     <$F9
        lbsr    pshon
        lbra    uioff
@pass   adda    #2
        sta     $FFA4
        inca
        sta     $FFA5
        clr     sp_sec
@sec    clr     <ide_lba                the directory: START.IMG's first sector
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        lbcs    @x
        ldd     CBUF+32+14              its sector 39 + the one asked for
        addd    #39
        addb    sp_sec
        adca    #0
        std     <ide_lba+1
        lda     CBUF+32+13
        adca    #0
        sta     <ide_lba
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        lbcs    @x
        lda     sp_sec                  its first byte's line and column: (38 + sector) * 512 = line * 160 + col
        adda    #38
        clrb
        lsla                            D = (38 + sector) * 512
        std     sp_ln
        ldx     #0                      line = D / 160, col = D % 160 (by subtraction: at most 177)
@dv     ldd     sp_ln
        subd    #160
        blo     @dd
        std     sp_ln
        leax    1,x
        bra     @dv
@dd     ldb     sp_ln+1
        stb     sp_col
        stx     sp_ln
        ldu     #CBUF
@by     ldd     sp_ln                   in the area: lines 122 to 176, columns 32 to 87
        cmpd    #122
        blo     @nb
        cmpd    #176
        bhi     @nb
        lda     sp_col
        cmpa    #32
        blo     @nb
        cmpa    #88
        bhs     @nb
        lda     sp_ln+1                 to $8000 + line * 160 - 16384 + col (line below 256)
        ldb     #160
        mul
        addd    #$8000-16384
        addb    sp_col
        adca    #0
        tfr     d,x
        lda     ,u
        sta     ,x
@nb     leau    1,u
        inc     sp_col
        lda     sp_col
        cmpa    #160
        blo     @nc
        clr     sp_col
        ldd     sp_ln
        addd    #1
        std     sp_ln
@nc     cmpu    #CBUF+512
        blo     @by
        inc     sp_sec
        lda     sp_sec
        cmpa    #18
        lblo    @sec
@x      rts
