* fx.asm: the kernel's code for the effects and the card (step N5h, docs/PLAN.md 4.5): in the interface's last
* shape page (PHYS_FX, $2F), linked at $4900 to $4FFF (tools/nui.py keeps the page's shapes off it, tools/bank.py
* puts it there), mapped at $4000 by n1.asm's stubs (kitems, lsave, kmrd, kfx). The card's readers came here from
* the camp's page (menu.asm) to make room: the floor's item lists and the pictures' cache (mitems, mload), the end of
* the game (mend), the saved game and the rules' banks read after the boot (mlsave, mbank), the levels' monster
* records (mlrd). The shapes it draws itself (the flash frames, FX_FLASH) are in the same page, so ushape's map of
* their page at $4000 leaves this code where it is.

        INCLUDE level.inc
        INCLUDE ui.inc
        INCLUDE rt.inc                  ide_lba
        INCLUDE rules.inc               ST_BASE, R_BSS (mlsave)

        SECTION fxcode
        EXPORT  mitems,mlsave,mlrd,fxserv
        IMPORT  ide_read,start,uion,pshoff,pshon,ushape,spr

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
        lslb                            (512 each: the cache's bytes after them; step N5h: B * 512, not B * 2,
        tfr     b,a                     which put a second picture over the first)
        clrb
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
        tfr     b,a
        clrb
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
* mlrd (step N5g): the rules' k_mread (n1.asm kmrd, through kserv): X = their buffer, its first byte the level: the
* level's sector of LEVMON.BIN (the card's eighth file: a sector a level, its 30 monster records and speed pairs)
* into CBUF, 436 bytes of it into the buffer
ml_d    FDB     0
ml_n    FCB     0
mlrd    stx     ml_d
        lda     ,x
        sta     ml_n
        clr     <ide_lba
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        bcs     @x
        ldb     ml_n
        decb
        clra
        addd    CBUF+224+14
        std     <ide_lba+1
        lda     CBUF+224+13
        adca    #0
        sta     <ide_lba
        ldx     #CBUF
        ldb     #1
        lbsr    ide_read
        bcs     @x
        ldx     #CBUF
        ldu     ml_d
        ldy     #436
@c      lda     ,x+
        sta     ,u+
        leay    -1,y
        bne     @c
@x      rts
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


* ---- the effects (step N5h)

fx_op           EQU     $0156           the op and its argument, copied from the rules' block (low RAM after F_LIST)
fx_arg          EQU     $0157

* fxserv: X = the rules' block (src/rules/rcom.asm k_fx, through kserv, which maps the rules' pages back after):
* its first byte the op. 1: picture `arg` (I_PICS) in memory: read from the level's pack into the cache when its
* entries name no block (mload), unless it does not fit (src/rules/fly.c, the things in flight); 2 and 3: the pointer
* off the screen on view and on it again (LockHidePointer, LockShowPointer: src/rules/burst.c)
fxserv  ldd     ,x
        sta     fx_op
        stb     fx_arg
        cmpa    #2                      2, 3: the pointer off the screen on view, and on it again (ptr.asm, in the
        bne     @n3                     interface's page at $2000, which then goes back to the level's)
        jsr     uion
        jsr     pshoff
        bra     @ui
@n3     cmpa    #3
        bne     @n1
        jsr     uion
        jsr     pshon
@ui     lda     #PHYS_LEVEL
        sta     $FFA1
        rts
@n1     cmpa    #8                      8, 9: a burst, the cone (fpart)
        lbhs    fpart
        cmpa    #4                      4, 6: a rectangle copied between the screens (frect)
        lbeq    frect
        cmpa    #6
        lbeq    frect
        cmpa    #5                      5: a flash frame (fframe); 7: a flame (fflame)
        lbeq    fframe
        cmpa    #7
        lbeq    fflame
        cmpa    #1
        bne     @x
        lda     #PHYS_WIN               the window's first two pages, I_PICS in them
        sta     $FFA3
        inca
        sta     $FFA4
        lda     fx_arg
        ldb     #20
        mul
        addd    #I_PICS
        tfr     d,u
        tst     ,u
        bne     @x
        lbsr    mpic
@x      rts

* mpic: U = a picture's entries: read into the cache (mload); when it does not fit, unless the cache is empty, the
* cache emptied (mevict) and read again, the rules then posting the floor's lists again (F_EVICT). Carry set: not read
mpic    stu     mi_ent
        lbsr    mload
        bcc     @x
        ldd     c_ptr                   (ldd keeps the carry)
        beq     @x
        lbsr    mevict
        lbra    mload
@x      rts

* mevict: the cache emptied: each picture whose entries are the cache's gets back its offsets in its blob (each
* entry's address less its first's) and block 0; F_EVICT set
mevict  ldx     #I_PICS
@p      lda     ,x
        cmpa    #PHYS_ICACHE
        bne     @n
        ldd     1,x
        std     fp_off
        lda     #4
        sta     fp_k
        leau    ,x
@e      clr     ,u
        ldd     1,u
        subd    fp_off
        std     1,u
        leau    5,u
        dec     fp_k
        bne     @e
@n      leax    20,x
        cmpx    #I_PSRC
        blo     @p
        clr     c_ptr
        clr     c_ptr+1
        inc     F_EVICT
        rts

* ---- the spells' particles (step N5h): AnimateParticleBurst (0EF3:2A53) and AnimateConeOfCold (0EF3:2EBC), each pass
* as the PC's, from the rows the rules drew from the dice (src/rules/burst.c: the draw list's and the view's map's
* low RAM, 300 bytes a row, words); the screen on view in slots 4 to 6 meanwhile, a byte of the hidden one (the mask)
* through slot 1; the pointer off. The rules' block (fxserv's X): the op (8 the burst, 9 the cone), the particles,
* the positions' shift (6 + the depth), the floor (word), the origin (x, y: words), 16 bytes of the colour table
* (VGA colours, 0 ends a particle) and 16 of the level's colours for them (L_FXC)

FR0             EQU     $0200
FR1             EQU     $032C
FR2             EQU     $0458
FR3             EQU     $0584
FR4             EQU     $06B0
FR5             EQU     $0C00
FR6             EQU     $0D2C
FR7             EQU     $0E58

* the particles' variables: low RAM the view's map leaves (src/kern/n1.asm MAP ends at $0E93; the rows end at
* $0F83), drawn again at every view: the rules' block copied first, then the loop's
fp_blk          EQU     $0F84
fp_cnt          EQU     $0F85
fp_sh           EQU     $0F86
fp_bound        EQU     $0F87
fp_ox           EQU     $0F89
fp_oy           EQU     $0F8B
fp_tab          EQU     $0F8D
fp_fxc          EQU     $0F9D
fp_hid          EQU     $0FAD
fp_state        EQU     $0FAE
fp_x            EQU     $0FAF
fp_y            EQU     $0FB1
fp_off          EQU     $0FB3
fp_odd          EQU     $0FB5
fp_k            EQU     $0FB6
fp_i            EQU     $0FB7
fp_c            EQU     $0FB8
fp_mask         EQU     $0FB9
fp_n            EQU     $0FBA
fp_fr           EQU     $0FBB
fp_t0           EQU     $0FBC
fp_pass         EQU     $0FBE
fp_per          EQU     $0FC0

fpart   ldu     #fp_blk
        ldb     #41
@cp     lda     ,x+
        sta     ,u+
        decb
        bne     @cp
        jsr     uion                    LockHidePointer
        jsr     pshoff
        lbsr    fmap
        clr     fp_n
        lda     #1
        lbsr    fhold
        ldd     <$F6
        std     fp_t0
        ldd     #0
        std     fp_pass
        clr     fp_fr
        ldd     #12
        ldb     fp_blk
        cmpb    #8
        beq     @p
        ldd     #6
@p      std     fp_per
        lda     #2
        sta     fp_state
@loop   lda     fp_state
        lbeq    @done
        cmpa    #2
        beq     @move
        ldb     fp_cnt                  the particles put back, the last first
        stb     fp_i
        lda     #2
        mul
        tfr     d,x
@er     leax    -2,x
        lbsr    fxy
        lda     fp_blk
        cmpa    #8
        bne     @ec
        lbsr    fclamp
        lbsr    finside
        bcs     @en
@ec     lda     FR4+1,x
        lbsr    fpset
@en     dec     fp_i
        bne     @er
@move   clr     fp_state
        ldb     fp_cnt
        stb     fp_i
        ldx     #0
@m      lda     fp_blk
        cmpa    #8
        lbne    @cone
        ldd     FR2,x                   the burst's step: row2 toward 0, row0 by it, row3 down by 5, row1 by it
        ble     @i2
        subd    #1
        bra     @s2
@i2     addd    #1
@s2     std     FR2,x
        addd    FR0,x
        std     FR0,x
        ldd     FR3,x
        addd    #5
        std     FR3,x
        addd    FR1,x
        std     FR1,x
        ldd     FR6,x
        addd    FR5,x
        std     FR6,x
        lbsr    fxy
        ldd     fp_y                    bounced off the floor and the ceiling, the sides
        bmi     @by
        cmpd    fp_bound
        blt     @nby
@by     ldd     FR3,x
        lbsr    fhalfneg
        std     FR3,x
@nby    ldd     fp_x
        cmpd    #$114
        bge     @bx
        cmpd    #-100
        bge     @nbx
@bx     ldd     FR2,x
        lbsr    fhalfneg
        std     FR2,x
@nbx    lbsr    fclamp
        lbsr    fmask
        sta     fp_mask
        bra     @look
@cone   ldd     FR7,x                   the cone's: held, or each speed slowed toward its edge
        beq     @go
        subd    #1
        std     FR7,x
        bra     @cxy
@go     ldd     FR0,x
        ldu     #FR2
        lbsr    fcone
        ldd     FR1,x
        ldu     #FR3
        lbsr    fcone
        ldd     FR0,x
        addd    FR2,x
        std     FR0,x
        ldd     FR1,x
        addd    FR3,x
        std     FR1,x
        ldd     FR6,x
        addd    FR5,x
        std     FR6,x
@cxy    lbsr    fxy
        clr     fp_mask                 the mask read once 25 passes have gone (divisor / 4), and not drawn
        lda     fp_fr                   while held
        cmpa    #25
        blo     @hd
        lbsr    fmask
        sta     fp_mask
@hd     ldd     FR7,x
        beq     @look
        inc     fp_mask
@look   lbsr    fpget
        sta     FR4+1,x
        clr     FR4,x
        ldb     FR6,x                   the colour: the table at row6's high byte
        ldu     #fp_tab
        lda     b,u
        beq     @off
        sta     fp_c
        lda     #1
        sta     fp_state
        tst     fp_mask
        bne     @nx
        lda     fp_blk
        cmpa    #8
        bne     @dr
        lbsr    finside
        bcs     @nx
@dr     lda     fp_c
        anda    #15
        ldu     #fp_fxc
        lda     a,u
        lbsr    fpset
        bra     @nx
@off    clr     FR5,x
        clr     FR5+1,x
@nx     leax    2,x
        dec     fp_i
        lbne    @m
        lda     #2
        lbsr    fhold
        inc     fp_fr
        ldd     fp_pass                 the pass's time: due fp_per sevenths of a frame after the last
        addd    fp_per
        std     fp_pass
@w      ldd     <$F6
        subd    fp_t0
        pshs    d
        lslb
        rola
        lslb
        rola
        lslb
        rola
        subd    ,s++
        cmpd    fp_pass
        blo     @w
        lbra    @loop
@done   jsr     uion                    LockShowPointer
        jsr     pshon
        lda     #PHYS_LEVEL
        sta     $FFA1
        rts

* fmap: the screen on view in slots 4 to 6, the hidden one's first block in fp_hid
fmap    lda     <$8D
        ldb     #PHYS_SCRA
        tsta
        beq     @a
        ldb     #PHYS_SCRB
@a      stb     $FFA4
        incb
        stb     $FFA5
        incb
        stb     $FFA6
        eorb    #(PHYS_SCRA+2)^(PHYS_SCRB+2)
        subb    #2
        stb     fp_hid
        rts

* ---- the flashes and the flames (step N5h, src/rules/flash.c)

u_x             EQU     $1030           (ui.asm's: ushape's place and screen, its dither)
u_y             EQU     $1032
u_scr           EQU     $103D
u_solid         EQU     $104E
fr_xb           EQU     $0FC2           (low RAM after the particles': the view's map's spare)
fr_y            EQU     $0FC3
fr_w            EQU     $0FC4
fr_h            EQU     $0FC5
fr_k            EQU     $0FC6
fr_m            EQU     $0FC7
fr_cmd          EQU     $0FC8           11 bytes

* frect: X = (op, the first byte column, the first line, the bytes, the lines): op 4 the hidden screen's bytes onto
* the one on view, op 6 the other way
frect   ldd     1,x
        sta     fr_xb
        stb     fr_y
        ldd     3,x
        sta     fr_w
        stb     fr_h
        bsr     fmap
@ln     lda     fr_y
        ldb     #160
        mul
        addb    fr_xb
        adca    #0
        std     fp_off
        ldb     fr_w
        stb     fp_k
@b      lda     fp_off
        lsra
        lsra
        lsra
        lsra
        lsra
        adda    fp_hid
        sta     $FFA1
        ldd     fp_off
        anda    #$1F
        adda    #$20
        tfr     d,y
        ldd     fp_off
        adda    #$80
        tfr     d,u
        lda     fx_op
        cmpa    #4
        bne     @s
        lda     ,y
        sta     ,u
        bra     @n
@s      lda     ,u
        sta     ,y
@n      ldd     fp_off
        addd    #1
        std     fp_off
        dec     fp_k
        bne     @b
        inc     fr_y
        dec     fr_h
        bne     @ln
        lda     #PHYS_LEVEL
        sta     $FFA1
        rts

* fframe: X = (5, the frame, x (word), y): gFlashFrames' frame at (x, y) on the screen on view, through ushape
fframe  lda     1,x
        ldb     #3
        mul
        addd    #U_FLASH
        std     fp_off
        ldd     2,x
        std     u_x
        lda     4,x
        sta     u_y
        lda     <$8D
        ldb     #PHYS_SCRA
        tsta
        beq     @a
        ldb     #PHYS_SCRB
@a      stb     u_scr
        jsr     uion
        clr     u_solid
        ldx     fp_off
        jsr     ushape
        lda     #PHYS_LEVEL
        sta     $FFA1
        rts

* fflame: X = (7, the flame 0 to 2, 80h mirrored, y, x): the cache's picture 50 (THROWN's flames) at (x, y) on the
* screen on view, unclipped (region 0), read into the cache first if it is not
fflame  ldd     1,x
        sta     fr_k
        stb     fr_m
        ldd     3,x
        sta     fr_y
        stb     fr_xb
        lda     #PHYS_WIN
        sta     $FFA3
        inca
        sta     $FFA4
        ldu     #I_PICS+50*20
        tst     ,u
        bne     @in
        lbsr    mpic
        bcs     @x
@in     lda     fr_k
        ldb     #5
        mul
        addd    #I_PICS+50*20
        tfr     d,u
        ldd     1,u
        ora     fr_m
        std     fr_cmd
        lda     ,u
        sta     fr_cmd+2
        clra
        ldb     fr_xb
        std     fr_cmd+3
        ldb     fr_y
        std     fr_cmd+5
        ldd     #40
        std     fr_cmd+7
        ldd     #152
        std     fr_cmd+9
        lbsr    fmap
        lda     #$FF
        sta     <$89
        ldy     #fr_cmd
        jsr     spr
@x      rts

* fcone: D = the position, U = its speed's row (X the particle): toward the edge it came from, slower away from it
fcone   pshs    d
        tfr     x,d
        leau    d,u                     U = the row's word for the particle
        puls    d
        cmpd    #0
        ble     @neg
        ldd     ,u                      above 0: the speed less step if it is above 0, less sum if not
        ble     @ps
        subd    #10
        bra     @st
@ps     subd    #8
        bra     @st
@neg    ldd     ,u                      else more step if it is below 0, more sum if not
        bge     @ns
        addd    #10
        bra     @st
@ns     addd    #8
@st     std     ,u
        rts

* fxy: X = the particle (2i): fp_x, fp_y its place (its rows 0 and 1 shifted right fp_sh, plus the origin)
fxy     ldd     FR0,x
        bsr     fasr
        addd    fp_ox
        std     fp_x
        ldd     FR1,x
        bsr     fasr
        addd    fp_oy
        std     fp_y
        rts
fasr    pshs    b
        ldb     fp_sh
        stb     fp_k
        puls    b
@s      asra
        rorb
        dec     fp_k
        bne     @s
        rts

* fhalfneg: D = -(D >> 1)
fhalfneg asra
        rorb
        coma
        comb
        addd    #1
        rts

* fclamp: fp_y no lower than the floor
fclamp  ldd     fp_y
        cmpd    fp_bound
        ble     @x
        ldd     fp_bound
        std     fp_y
@x      rts

* finside: IsPointInsideRect on region 5 (x 0 to 176, y 0 to 119, both edges in): carry clear inside
finside ldd     fp_x
        cmpd    #176
        bhi     @no
        ldd     fp_y
        cmpd    #119
        bhi     @no
        andcc   #$FE
        rts
@no     orcc    #1
        rts

* faddr: U = fp_x, fp_y's byte on the screen on view (slots 4 to 6), fp_off its offset, fp_odd the low nibble's;
* carry set off the screen (or below line 152, which the slots do not reach)
faddr   ldd     fp_y
        cmpd    #153
        bhs     @no
        ldd     fp_x
        cmpd    #320
        bhs     @no
        lda     fp_y+1
        ldb     #160
        mul
        std     fp_off
        ldd     fp_x
        lsra
        rorb
        addd    fp_off
        std     fp_off
        lda     fp_x+1
        anda    #1
        sta     fp_odd
        ldd     fp_off
        adda    #$80
        tfr     d,u
        andcc   #$FE
        rts
@no     orcc    #1
        rts

* fpget: A = the pixel on view (0 off the screen); fmask: the hidden screen's, its block in slot 1
fpget   bsr     faddr
        bcs     @z
        lda     ,u
        bra     fnib
@z      clra
        rts
fmask   bsr     faddr
        bcs     @y
        lda     fp_off
        lsra
        lsra
        lsra
        lsra
        lsra
        adda    fp_hid
        sta     $FFA1
        ldd     fp_off
        anda    #$1F
        adda    #$20
        tfr     d,u
        lda     ,u
        bra     fnib
@y      clra
        rts
fnib    tst     fp_odd
        bne     @lo
        lsra
        lsra
        lsra
        lsra
        rts
@lo     anda    #$0F
        rts

* fpset: A = a colour, at fp_x, fp_y on view (nothing off the screen)
fpset   sta     fp_c
        bsr     faddr
        bcs     @x
        ldb     fp_c
        andb    #$0F
        lda     ,u
        tst     fp_odd
        bne     @lo
        lslb
        lslb
        lslb
        lslb
        anda    #$0F
        bra     @w
@lo     anda    #$F0
@w      pshs    b
        ora     ,s+
        sta     ,u
@x      rts

* fhold: the harness's pauses (F_SNAP, lua/n1.lua N1_BURSTS): A = 1 before the first pass, 2 after pass F_SNAP
fhold   tst     F_SNAP
        beq     @x
        cmpa    #1
        beq     @p
        inc     fp_n
        ldb     fp_n
        cmpb    F_SNAP
        bne     @x
@p      sta     F_PAUSE
@w      tst     F_PAUSE
        bne     @w
@x      rts

        ENDSECTION
