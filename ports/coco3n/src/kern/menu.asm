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
* sounds and the bar graphs (the blocks drawn again, n1.asm mpanel); since step N9b the mouse (p_moff: the pointer
* off or on, the blocks drawn again for the hand cursor, and with it off no hover); since step N7a Load Game, Save Game, Drop Character and Quit Game are the rules'
* (src/rules/camp.c, save.c), and since N7b Scribe Scrolls (scribe.c). On the way
* out the option field goes back on both screens; n1.asm's camp then draws the view (DrawViewFrame). Since step
* N5g Rest Party, Memorize Spells, Pray for Spells and the Camp menu's Exit are the rules' (src/rules/camp.c
* r_camp, called through n1.asm mrules), and so is the camp's start (each member's last damage cleared); the rules
* draw their screens through mserv, below.
*
* This code lives in the camp's page (PHYS_MENU) at $5340 (step N7b; $5400 before N7a), above its data (M_ symbols,
* tools/nui.py menu_bake), mapped at $4000 by n1.asm's camp; it calls the primitives of ui.asm (which leave $4000
* alone) and the pointer's routines, in the interface's data page at $3800.

        INCLUDE level.inc
        INCLUDE ui.inc
        INCLUDE inv.inc
        INCLUDE menu.inc
        INCLUDE rt.inc                  ide_lba (sclose reads the card)
        INCLUDE rules.inc

        SECTION menucode
        EXPORT  mcamp,spanel,sclose,mserv
        IMPORT  ptick,pshoff,pshon,uion,uband,solid,upanel,fillr,mpanel,ide_read,start,utext,vline,uioff
        IMPORT  mrules,ushape,hline
        IMPORT  loadlvl,uilevel,ide_write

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
p_lat           EQU     $1ED3           the presses the irq keeps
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
u_solid         EQU     $104E           ushape: 1 through the solid tables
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
        lda     #$FE                    (step N5g) the start's: the members' last damage and actions cleared
        lbsr    mr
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
@np     ldd     $1FA9                   (step N5b7) a key (inv.asm pkey: K_KEY), RunCampMenu's: a button to flash
        beq     @pr                     and act on, or a move of the one to light
        clr     $1FA9
        clr     $1FAA
        clr     c_prs
        pshs    b
        ldd     p_x                     (the pointer's place at the key: the hover waits for it to move, as the
        std     m_kx                    PC's loop passes on a mouse's event only)
        lda     p_y
        sta     m_ky
        lda     #1
        sta     m_kp
        puls    b
        lbsr    mkey
        cmpa    #$FF
        beq     @end
        sta     m_i
        lbsr    flash
        lbsr    act
        bra     @end
@pr     ldb     c_prs
        clr     c_prs
        cmpb    #1                      a left press (the nodes take only those, flags 1100h) on a button
        bne     @hv
        clr     m_kp
        clr     m_hov
        lbsr    hit
        cmpa    #$FF
        beq     @hv
        sta     m_i
        lbsr    flash
        lbsr    act
        bra     @end
@hv     tst     m_kp                    else the selectable button under the pointer, the one to light (not
        beq     @hm                     since a key, until the pointer moves)
        ldd     p_x
        cmpd    m_kx
        bne     @hk
        lda     p_y
        cmpa    m_ky
        beq     @end
@hk     clr     m_kp
@hm     lda     p_moff                  (step N9b: none with the mouse off)
        bne     @end
        inca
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

* mkey (step N5b7): D = a key (the PC's number): RunCampMenu's (ovl1:1ACD) after DispatchKeyWait: a button of the menu
* up whose key word (+06, or +08 its 100h more) is the key; else Esc (6Eh, gKeyRemapFrom) the Exit (from a menu
* other than the Camp, the Camp's menu again, after the box while the party needs rest: the rules' r_camp(6)); ENTER,
* SPACE, the keypad's 5 the one lit; the keypad's 8 and 2 (the CoCo's UP and DOWN) the one to light moved to the
* previous or the next selectable, wrapping, when one is lit; else nothing (the pointer's hover). A = the button to
* flash and act on, $FF none
mkey    stb     m_k
        lbsr    menu
        lda     ,x
        sta     m_i
        lda     1,x
        sta     m_n
@b      ldx     #M_KEYS
        ldb     m_i
        lda     b,x
        beq     @bn
        cmpa    m_k
        bne     @bn
        lda     m_i
        rts
@bn     inc     m_i
        dec     m_n
        bne     @b
        lda     m_k
        cmpa    #$6E
        bne     @c
        lda     #6
        tst     c_cur
        beq     @r
        lbsr    mr
        clr     c_next
        bra     @no
@c      cmpa    #$2B
        beq     @l
        cmpa    #$3D
        beq     @l
        cmpa    #$61
        bne     @m
@l      lda     c_lit
@r      rts
@m      ldb     #1
        cmpa    #$62
        beq     @mv
        ldb     #-1
        cmpa    #$60
        bne     @no
@mv     stb     m_t2                    the step
        lbsr    menu
        lda     c_lit
        cmpa    #$FF
        beq     @no
@s      adda    m_t2                    the next selectable, wrapping within the menu's buttons
        cmpa    ,x
        bge     @lo
        adda    1,x
@lo     pshs    a
        lda     ,x
        adda    1,x
        cmpa    ,s
        puls    a
        bgt     @hi
        suba    1,x
@hi     pshs    a,x
        ldb     #12
        mul
        addd    #M_DEFS
        tfr     d,x
        ldb     4,x
        puls    a,x
        bitb    #2
        beq     @s
        sta     c_hot
@no     lda     #$FF
        rts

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
        cmpa    #4                      (step N5g) Rest Party, Memorize Spells, Pray for Spells, (N7b) Scribe
        bhs     @nr                     Scrolls: the rules'
        lbsr    mr
        clr     c_next                  nextMenu MENU_CAMP
        tstb                            CampLoop's 1 (monsters near): out of the camp
        lbne    @out
        rts
@nr     cmpa    #7                      (step N7a) Load Game, Save Game, Drop Character, Quit Game: the rules'
        blo     @n6
        cmpa    #10
        bhi     @n6
        pshs    a
        lbsr    mr
        puls    a
        tstb                            a game loaded: out of the camp
        lbne    @out
        ldb     #1                      Load and Save: Game Options again; Drop and Quit: the Camp
        cmpa    #9
        blo     @g
        clrb
@g      stb     c_next
        rts
@n6     cmpa    #6                      the Exits: from the Camp, out; from the others, the Camp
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
        bne     @mo
        lda     P_BARS
        eora    #1
        sta     P_BARS
@bl     lbsr    mpanel
        bra     @pr
@mo     cmpa    #15                     (step N9b) the mouse, and the blocks again (the hand cursor)
        bne     @x
        lbsr    pshoff
        com     p_moff
        lbsr    pshon
        clr     p_lat
        bra     @bl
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
        beq     @ec
        clr     c_next
        rts
@ec     bsr     mr                      (step N5g) the Camp's Exit: the rules' box while the party needs rest
@out    lda     #1                      out of the camp: the option field back on both screens
        sta     H_CMP
        lbsr    pshoff
        lbsr    frest
        lbsr    pshon
        lbsr    mhid
        lbsr    frest
        clr     c_on
        rts
* mr (step N5g): r_camp(A) (src/rules/camp.c) through n1.asm mrules; B its answer
mr      tfr     a,b
        lda     #1                      busy for the harness until a screen waits for a press (mserv sinput)
        sta     H_CMP
        clra
        pshs    d
        ldx     #R_CAMP
        jsr     mrules
        leas    2,s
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
        lda     m_m                     the menu's window (M_MWIN: x, y, w, h)
        lsla
        lsla
        ldx     #M_MWIN
        leax    a,x
        stx     m_wp
        lda     #FILL
        sta     u_col
        ldb     ,x                      fillr(x, x + w - 1, y, y + h - 1)
        clra
        addb    2,x
        adca    #0
        subd    #1
        tfr     d,y
        ldb     ,x
        clra
        pshs    d
        lda     1,x
        ldb     1,x
        addb    3,x
        decb
        puls    x
        lbsr    fillr
        clr     m_f
        clr     m_s
        ldx     m_wp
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
        ldx     m_wp                    the window copied to the screen on view
        lda     ,x
        lsra
        sta     m_cc
        lda     1,x
        sta     m_cy
        lda     2,x
        lsra
        sta     m_cw
        lda     3,x
        sta     m_ch
        clr     m_dir

* mcopy: CopyRegion: bytes m_cc to m_cc + m_cw - 1 of lines m_cy to m_cy + m_ch - 1, m_dir 0 from the hidden screen
* to the one on view (the PC's page 2 to 0), 1 the other way; 8 lines at a time through M_BUF, the pointer off
mcopy   lbsr    pshoff
@ch     lda     m_ch
        beq     @x
        cmpa    #8
        bls     @n
        lda     #8
@n      sta     m_cn
        lda     m_dir
        bsr     @src
        bsr     @adr
        ldu     #M_BUF
        lda     m_cn
        sta     m_k
@rl     ldb     m_cw
        pshs    x
@rb     lda     ,x+
        sta     ,u+
        decb
        bne     @rb
        puls    x
        leax    160,x
        dec     m_k
        bne     @rl
        lda     m_dir
        eora    #1
        bsr     @src
        bsr     @adr
        ldu     #M_BUF
        lda     m_cn
        sta     m_k
@wl     ldb     m_cw
        pshs    x
@wb     lda     ,u+
        sta     ,x+
        decb
        bne     @wb
        puls    x
        leax    160,x
        dec     m_k
        bne     @wl
        lda     m_cy
        adda    m_cn
        sta     m_cy
        lda     m_ch
        suba    m_cn
        sta     m_ch
        bra     @ch
@x      lbra    pshon
@src    tsta                            0 the hidden screen, 1 the one on view, mapped
        lbeq    mhid
        lbra    mshw
@adr    lda     m_cy
        ldb     #160
        mul
        addd    #$6000
        addb    m_cc
        adca    #0
        tfr     d,x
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
        cmpa    #4                      4 the mouse (step N9b)
        bne     @b3
        tst     p_moff
        beq     @s
        bra     @off
@b3     cmpa    #3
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

* mshad: DrawShadowText(m_str, u_x, u_y, u_col, m_sbg) in the 8 by 8 font: the shadow in 0Ch at (x - 1, y) on m_sbg
* (step N5g; 0 none), (x - 1, y + 1) and (x, y + 1), then the text
mshad   lda     u_col
        pshs    a
        lda     #DARK
        sta     u_col
        ldd     u_x
        subd    #1
        std     u_x
        lda     m_sbg
        sta     m_bg
        lbsr    mtext
        clr     m_bg
        inc     u_y
        lbsr    mtext
        ldd     u_x
        addd    #1
        std     u_x
        lbsr    mtext
        dec     u_y
        puls    a
        sta     u_col

* mtext: the string m_str at (u_x, u_y) in u_col, the 8 by 8 font (M_FONT: a byte a line), set pixels only, or
* (m_bg not 0, step N5g) the others in m_bg (gDrawText, DrawGlyph's back), each line's colour by its solid table
* (ui.asm uband, solid); a CR (0Dh) back to u_x and 8 lines down (step N5g). Without a background a glyph's blank
* lines are skipped
mtext   ldx     m_str
        stx     m_p
        ldd     u_x
        std     m_cx
        lda     u_y
        sta     m_ly
@ch     ldx     m_p
        ldb     ,x+
        lbeq    @x
        stx     m_p
        cmpb    #$0D
        bne     @gl
        ldd     u_x
        std     m_cx
        lda     m_ly
        adda    #8
        sta     m_ly
        bra     @ch
@gl     andb    #$7F
        lda     #8
        mul
        addd    #M_FONT
        std     m_g
        clr     m_k
@row    ldx     m_g
        ldb     m_k
        lda     b,x
        bne     @hv
        tst     m_bg
        lbeq    @nl                     a blank line
@hv     sta     m_bits
        ldb     m_ly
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
        ldb     m_bg
        beq     @nb
        lbsr    solid
        sta     m_b1
        lsla
        lsla
        lsla
        lsla
        sta     m_bhi
@nb     ldb     m_yy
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
        lda     #8
        sta     m_pn
@px     lslb
        bcc     @off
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
        bra     @nx
@off    tst     m_bg                    a clear pixel: the background, when there is one
        beq     @nx
        tst     m_par
        bne     @lb
        lda     ,u
        anda    #$0F
        ora     m_bhi
        sta     ,u
        bra     @nx
@lb     lda     ,u
        anda    #$F0
        ora     m_b1
        sta     ,u
@nx     com     m_par
        bne     @np
        leau    1,u
@np     tst     m_bg
        bne     @cn
        tstb                            no background: the line ends at its last set pixel
        beq     @nl
@cn     dec     m_pn
        bne     @px
@nl     inc     m_k
        lda     m_k
        cmpa    #8
        lblo    @row
        ldd     m_cx
        addd    #8
        std     m_cx
        lbra    @ch
@x      rts

CBUF            EQU     $0400           a sector (n1.asm's BUF): sclose's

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
        lbsr    uion                    (the screen mapped: uion maps u_scr's pages, so without it both passes drew on
*                                       the first screen, and the view's flips showed the panel and the compass in
*                                       turn, after the host's second play)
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

* ---- the camp's screens (step N5g): the rules' drawing (src/rules/kern.c c_build and the others, through rcom.asm
* k_camp and n1.asm kcamp, which maps this page at $4000). X = the rules' block, copied into M_ARG first (the rules'
* pages are mapped until a screen is); its first byte the service: 1 BuildMenuButtons, 2 DrawListNode, 3 a string
* (DrawShadowText or gDrawText), 4 gFillRect, 5 CopyRegion, 6 DrawFramedPanel, 7 the disabled icons, 8 DrawBox, 9 the
* input, 10 the message window cleared. A page 0 is the screen on view (the pointer off it meanwhile), 2 the hidden one
m_ly    FCB     0                       mtext's line
m_bg    FCB     0                       mtext's background (0 none)
m_sbg   FCB     0                       mshad's first pass's background
m_b1    FCB     0                       the background's slot, low and high
m_bhi   FCB     0
m_pn    FCB     0                       the glyph line's pixels left
m_wp    FDB     0                       build's window
m_cc    FCB     0                       mcopy's first byte, line, bytes, lines, direction, lines this pass
m_cy    FCB     0
m_cw    FCB     0
m_ch    FCB     0
m_dir   FCB     0
m_cn    FCB     0
m_pg    FCB     0                       the page drawn on
m_lf    FDB     0                       the frame the pointer last moved at
m_kx    FDB     0                       (step N5b7) the pointer's place at a key, and 1 while it has not moved
m_ky    FCB     0
m_kp    FCB     0
m_n2    FCB     0
mblky   FCB     2,$36,$6A               gMemberBoxTop: the members' blocks' first lines, by row

mserv   ldu     #M_ARG
        ldb     #100
@c      lda     ,x+
        sta     ,u+
        decb
        bne     @c
        lda     M_ARG
        cmpa    #20
        lbhs    mlvl                    (step N6c) the level's state and its pack: the level's tables stay mapped
        lbsr    uion
        lda     M_ARG
        cmpa    #9
        lbeq    sinput
        ldb     #1
        stb     H_CMP
        cmpa    #1
        lbne     @o2
        lda     M_ARG+1                 BuildMenuButtons(menu), the header M_ARG+3
        lbra    build
@o2     cmpa    #2
        lbne     @o3
        lda     M_ARG+3                 DrawListNode(button, mode) on the page
        lbsr     spage
        lda     M_ARG+1
        ldb     M_ARG+2
        lbsr    nodes
        lbra     sdone
@o3     cmpa    #3
        lbne     @o4
        lda     M_ARG+1                 the string M_ARG+8 at (x, y) in the colour, with its shadow or plain, on the
        lbsr     spage                   background given (0 none)
        ldd     M_ARG+5
        std     u_x
        lda     M_ARG+7
        sta     u_y
        lda     M_ARG+3
        sta     u_col
        ldx     #M_ARG+8
        stx     m_str
        lda     M_ARG+4
        tst     M_ARG+2
        beq     @pl
        sta     m_sbg
        lbsr    mshad
        clr     m_sbg
        lbra     sdone
@pl     sta     m_bg
        lbsr    mtext
        clr     m_bg
        lbra     sdone
@o4     cmpa    #4
        lbne     @o5
        lda     M_ARG+1                 gFillRect(x1, y1, x2, y2, colour) on the page
        lbsr     spage
        lda     M_ARG+2
        sta     u_col
        ldx     M_ARG+3
        ldy     M_ARG+6
        lda     M_ARG+5
        ldb     M_ARG+8
        lbsr    fillr
        lbra     sdone
@o5     cmpa    #5
        lbne     @o6
        lda     M_ARG+1                 CopyRegion(col, y, cols, h): 8-pixel columns, 4 bytes each
        sta     m_dir
        lda     M_ARG+2
        lsla
        lsla
        sta     m_cc
        lda     M_ARG+3
        sta     m_cy
        lda     M_ARG+4
        lsla
        lsla
        sta     m_cw
        lda     M_ARG+5
        sta     m_ch
        lbra    mcopy
@o6     cmpa    #6
        lbne     @o7
        lda     M_ARG+1                 DrawFramedPanel(x, y, w, h, first, second) on the page
        lbsr     spage
        lda     M_ARG+2
        sta     m_f
        lda     M_ARG+3
        sta     m_s
        ldx     #M_ARG+4
        lbsr    framed
        lbra     sdone
@o7     cmpa    #7
        lbeq    sdis
        cmpa    #8
        lbeq    sbox
        cmpa    #10
        lbeq    smclr
        cmpa    #11
        beq     spnl
        cmpa    #12
        beq     stx6
        rts

* (step N7c1) the event panels' drawing (src/rules/panels.c). 11: DrawFilledPanel (x1, y1, x2, y2: words for x; the
* highlight, the shadow, the fill) on the page M_ARG+10; 12: the 6 by 6 font's string M_ARG+7 at (x, y) in the
* colour, on the background (0 none), on the page M_ARG+1
spnl    lda     M_ARG+10
        lbsr    spage
        ldd     M_ARG+7
        std     u_pa
        lda     M_ARG+9
        sta     u_pf
        clr     u_pnf
        ldx     M_ARG+1
        ldy     M_ARG+4
        lda     M_ARG+3
        ldb     M_ARG+6
        lbsr    upanel
        lbra    sdone
stx6    lda     M_ARG+1
        lbsr    spage
        ldd     M_ARG+4
        std     u_x
        lda     M_ARG+6
        sta     u_y
        ldd     M_ARG+2
        sta     u_col
        stb     u_bg
        ldx     #M_ARG+7
        lbsr    utext
        lbra    sdone

* spage: A = the page: 0 the screen on view, mapped with the pointer off it; 2 the hidden one. sdone: the pointer
* back on the one on view
spage   sta     m_pg
        tsta
        lbne    mhid
        lbsr    pshoff
        lbra    mshw
sdone   tst     m_pg
        lbeq    pshon
        rts

* sinput: a frame waited (wait 1 or 2) and the pointer moved once a frame (ptr.asm ptick, whose pdisp leaves a press
* in c_prs while the camp is up); B the press (1 the left button, 2 the right, 0 none), taken unless wait is 2. Wait 1
* is a screen's wait for a press: the camp is idle (H_CMP 0) for the harness; the others (the rest's and a message
* box's polling) are busy
sinput  lda     M_ARG+1
        cmpa    #1
        bne     @bz
        clr     H_CMP
        bra     @wt
@bz     lda     #1
        sta     H_CMP
@wt     tst     M_ARG+1
        beq     @nw
        ldd     <H_FRAMES
@w      cmpd    <H_FRAMES
        beq     @w
@nw     ldd     <H_FRAMES
        cmpd    m_lf
        beq     @p
        std     m_lf
        lbsr    ptick
@p      clra
        ldb     c_prs
        lda     M_ARG+1
        cmpa    #2
        beq     @k
        clr     c_prs
@k      clra
        rts

* sdis: SelectPartyMember's four gDisabledMemberIcon (M_DIS, 16 by 8) over member M_ARG+1's block, at
* gMemberBoxColumn * 8 + 16 k, gMemberBoxTop, on the screen on view
sdis    clra
        lbsr     spage
        clr     u_solid
        lda     M_ARG+1
        lsra
        ldx     #mblky
        lda     a,x
        sta     u_y
        ldb     M_ARG+1
        bitb    #1
        bne     @o
        ldd     #184
        lbra     @x
@o      ldd     #256
@x      std     u_x
        lda     #4
        sta     m_n2
@i      ldx     #M_DISR
        lbsr    ushape
        ldd     u_x
        addd    #16
        std     u_x
        dec     m_n2
        bne     @i
        lbra     sdone

* sbox: DrawBox(x1, y1, x2, y2, colour): top, bottom, left, right, on the screen on view
sbox    clra
        lbsr    spage
        lda     M_ARG+1
        sta     u_col
        ldx     M_ARG+2
        ldy     M_ARG+5
        lda     M_ARG+4
        lbsr    hline
        ldx     M_ARG+2
        ldy     M_ARG+5
        lda     M_ARG+7
        lbsr    hline
        ldx     M_ARG+2
        lda     M_ARG+4
        ldb     M_ARG+7
        lbsr    vline
        ldx     M_ARG+5
        lda     M_ARG+4
        ldb     M_ARG+7
        lbsr    vline
        lbra    sdone

* smclr: SetTextWindowAndClear(7): the message window (x 8 to 279, lines 179 to 196) filled in gTextAttr2 (0Ch) on
* both screens, its cursor at the start (text.asm t_col, t_row)
smclr   clra
        lbsr    spage
        lbsr     @f
        lbsr    sdone
        lda     #2
        lbsr    spage
        lbsr     @f
        clr     $1800
        clr     $1801
        rts
@f      lda     #$0C
        sta     u_col
        ldx     #8
        ldy     #279
        lda     #179
        ldb     #196
        lbra    fillr

* ---- the level change (step N6c), for the rules' LoadLevelOp and LoadLevel (src/rules/script.c), through k_camp:
* M_ARG the op, M_ARG+1 the level, M_ARG+2 the monsters' records (840 bytes, the rules' r_mons). 20: the level's state
* written to LEVELS.TMP (the card's ninth file: ten sectors a level, the maze as L_MAZE holds it, then the records),
* SaveLevelState's; 21: read back, LoadLevelState's; 22: the level's pack loaded (n1.asm loadlvl, with the interface's
* tables in its colours, its palette and the party's blocks to draw again), LoadLevel's part that is the kernel's. The
* level's first table page stays at $2000 meanwhile (L_MAZE); the rules' map is put back after (n1.asm kserv)
LV_PAL          EQU     $E4             n1.asm's newpal
LV_UID          EQU     $10F0           n1.asm's uidirty
LV_LEVEL        EQU     $91             n1.asm's level
mlvl    cmpa    #23
        lbhs    movl
        cmpa    #22
        bne     @io
        lda     M_ARG+1
        sta     LV_LEVEL
        jsr     loadlvl
        jsr     uilevel
        inc     LV_PAL
        lda     #2
        sta     LV_UID
        rts
@io     lbsr    mdir
        bcs     @x
        ldb     M_ARG+1                 LEVELS.TMP's first sector, and the level's ten after it
        decb
        lda     #10
        mul
        addd    CBUF+256+14
        std     <ide_lba+1
        lda     CBUF+256+13
        adca    #0
        sta     <ide_lba
        ldx     #L_MAZE
        lda     M_ARG
        cmpa    #20
        beq     @w
        ldb     #8                      21: the maze, then the records through CBUF
        lbsr    ide_read
        bcs     @x
        bsr     @n8
        ldx     #CBUF
        ldb     #2
        lbsr    ide_read
        bcs     @x
        ldx     #CBUF
        ldu     M_ARG+2
        ldy     #840
@r      lda     ,x+
        sta     ,u+
        leay    -1,y
        bne     @r
@x      rts
@w      ldb     #8                      20: the maze, a sector at a time
@ws     pshs    b
        lbsr    ide_write
        puls    b
        bcs     @x
        bsr     @n1
        decb
        bne     @ws
        ldu     #CBUF                   then the records through CBUF
        ldx     M_ARG+2
        ldy     #840
@c2     lda     ,x+
        sta     ,u+
        leay    -1,y
        bne     @c2
        ldx     #CBUF
        lbsr    ide_write
        bcs     @x
        bsr     @n1
        lbra    ide_write
@n8     ldd     <ide_lba+1              the sector address 8 on, or 1 on
        addd    #8
        bra     @nn
@n1     pshs    b
        ldd     <ide_lba+1
        addd    #1
        bsr     @nn
        puls    b,pc
@nn     std     <ide_lba+1
        bcc     @nx
        inc     <ide_lba
@nx     rts
* mdir: the card's directory (sector 1) into CBUF; carry set on a fault
mdir    clr     <ide_lba
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #CBUF
        ldb     #1
        lbra    ide_read

* 23 (step N6d, the first of M3's overlays): the camp's code (the rules' bank 5, RULES3E.BIN, the card's tenth file)
* read into $3E, the floor pictures' cache, at the camp's start: the pictures the cache held first given back to their
* blobs as fx.asm mevict does (the window's first page at $6000 for I_PICS), the cache emptied, and F_EVICT set, so the
* rules post the floor's lists again on the first pass after the camp, their pictures read again. 24 (step N7c0): the
* same for the harness's checks (the rules' bank 11, TESTS.BIN, the card's twelfth file: src/rules/kern.c r_test); 25
* (step N7c1) for the event panels (bank 12, PANELS.BIN, the thirteenth: src/rules/script.c CallOverlayOp); 26 (step
* N7c4b) for the ending (bank 13, the same file's second 8 KB)
LV_ICACHE       EQU     $3E
LV_EVICT        EQU     $015A
movl    pshs    a
        lda     #PHYS_WIN
        sta     $FFA3
        ldx     #I_PICS
@p      lda     ,x
        cmpa    #LV_ICACHE
        bne     @n
        ldd     1,x
        std     M_ARG+10
        ldb     #4
        leau    ,x
@e      clr     ,u
        pshs    b
        ldd     1,u
        subd    M_ARG+10
        std     1,u
        puls    b
        leau    5,u
        decb
        bne     @e
@n      leax    20,x
        cmpx    #I_PSRC
        blo     @p
        clr     $1EEE                   fx.asm's c_ptr
        clr     $1EEF
        inc     LV_EVICT
        bsr     mdir
        puls    a                       (the carry kept)
        bcs     @x
        ldx     #CBUF+288               the directory's tenth entry, for 24 its twelfth, for 25 its thirteenth
        cmpa    #23
        beq     @d
        leax    64,x
        cmpa    #24
        beq     @d
        leax    32,x
@d      ldb     13,x
        stb     <ide_lba
        ldu     14,x
        cmpa    #26
        bne     @s
        leau    16,u                    (the second 8 KB)
        cmpu    #16
        bhs     @s
        inc     <ide_lba
@s      stu     <ide_lba+1
        lda     #LV_ICACHE
        sta     $FFA3
        ldx     #$6000
        ldb     #16
        lbra    ide_read
@x      rts

