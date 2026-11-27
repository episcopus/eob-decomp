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
        EXPORT  mitems,mlsave,mlrd
        IMPORT  ide_read,start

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


        ENDSECTION
