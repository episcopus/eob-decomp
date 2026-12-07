* rcom.asm: the common bank's assembly (step N5a, docs/PLAN.md 4.5): farcall, how a call reaches another switched
* bank, and the stubs of the kernel's services (rules.h). tools/nrules.py writes the rest of the bank's head and
* the far stubs (build/n1/rules/rtab.asm). CMOC's convention throughout: the arguments on the stack as words, the
* first on top, popped by the caller; the answer in D; X, Y and D changed, U kept.

        INCLUDE snd.inc                 (step N8a) the sound's direct page
        INCLUDE rules.inc
        INCLUDE kern.inc                the kernel's addresses (tools/nrules.py kinc, from build/n1/n1.map)
        INCLUDE level.inc               the level's tables (tools/nbake.py: L_PALTOP)

        SECTION com_code
        EXPORT  farcall,_k_msg,_k_pointer,_k_items,_k_end,_k_view_now,_r_boot,_r_calib,_k_spell_panel,_k_spell_unpanel,MUL168
        EXPORT  _k_camp,_k_blocks,_k_panel,_k_mread,_k_fx,_k_clrview,_k_mask,_k_pointer_off,_k_pointer_on,_k_rsec,_k_wsec,_k_pcopy,_r_copy

* farcall: X = an entry of a switched bank's head, B = that bank (its physical block). On the stack, the caller's
* return, then its arguments. The caller's bank and return go to farcall's own stack (R_BSTK), so the callee
* finds its arguments where CMOC puts them, after farcall's return; back from it, the caller's bank is mapped
* again and D, the answer, is kept
farcall ldy     R_BSP
        lda     R_CUR
        sta     ,y
        stb     R_CUR
        stb     $FFA3
        puls    d
        std     1,y
        leay    3,y
        sty     R_BSP
        jsr     ,x
        ldy     R_BSP
        leay    -3,y
        sty     R_BSP
        ldx     1,y
        pshs    a
        lda     ,y
        sta     R_CUR
        sta     $FFA3
        puls    a
        jmp     ,x

* k_msg(s): the message (0-ended, at most 63 bytes) copied to the kernel's RAM (K_MBUF), then printed by umsg
* (src/kern/ui.asm: the message window on both screens) through kserv, which maps the rules' banks back after
_k_msg  ldx     2,s
        ldy     #K_MBUF
@c      lda     ,x+
        sta     ,y+
        beq     @e
        cmpy    #K_MBUF+63
        blo     @c
@e      clr     ,y                      (and the byte after its end: a colour code whose colour is 0, script.c's
        ldx     #K_MBUF                 ShowTextOp, takes the end for it)
        ldy     #umsg
        jmp     kserv

* k_pointer(icon): the pointer the item icon `icon` (0 the arrow), through kserv: src/kern/n1.asm kptr, X the icon
_k_pointer ldx  2,s
        ldy     #kptr
        jmp     kserv

* k_items(lists): the view's item lists (src/rules/floor.c r_post) into the window, through kserv: src/kern/n1.asm
* kitems, X the lists
_k_items ldx    2,s
        ldd     #mitems
        std     K_FXJ
        ldy     #kfxj
        jmp     kserv

* k_end (step N5c, CheckPartyWiped): the end of the game, k_items' service with no lists (menu.asm mend): a key,
* then the program again from the saved game. It does not come back
_k_end  ldx     #0
        ldd     #mitems
        std     K_FXJ
        ldy     #kfxj
        jmp     kserv

* k_view_now (step N5d, DrawViewFrame from the rules: a monster's swing, its ranged attack): the view drawn and
* shown (src/kern/n1.asm draw), through kserv
_k_view_now ldy #draw
        jmp     kserv

* mulc1: D = C1 (CAL1) * B; mulx: D = X * B (X under 4096)
mulc1   ldx     <CAL1
mulx    pshs    b,x
        lda     2,s                     the low byte
        mul
        pshs    d
        lda     3,s                     the high byte
        ldb     2,s
        mul
        tfr     b,a
        clrb
        addd    ,s++
        leas    3,s
        rts

* cnt8: X = the timer's expiries at a count of B through 8 frames of the vertical border (it reloads itself)
cnt8    stb     $FF95
@w      lda     $FF92                   a border
        bita    #$08
        beq     @w
        clr     $FF94                   (the count from here)
        ldx     #0
        ldb     #8
@l      lda     $FF93
        bita    #$20
        beq     @v
        leax    1,x
@v      lda     $FF92
        bita    #$08
        beq     @l
        decb
        bne     @l
        clr     $FF95
        clr     $FF94
        rts

* r_calib (step N8b): calib, from the kernel's boot before the start (its music needs the timer's measure)
_r_calib
        lbra    calib

* calib (step N8a): the sound's direct page and the DAC from nothing, and the GIME's timer measured for its timeline
* (src/kern/snd.asm): the expiries through 8 frames of the vertical border at counts of 1 and 6, polled with the
* interrupts masked: C1 (1 + k) and C6 (6 + k) are both 8 frames of lines for the right k (the lines the timer
* counts beyond its count: 0 to 3, the nearest pair), F their mean / 8; then the counts the lists use (sndp.asm)
calib   ldx     #0                      the direct page below ide.asm's
@z      clr     ,x+
        cmpx    #$78
        blo     @z
        clr     K_MOFF                  (step N9b) the mouse on (gMouseDisabled)
        lda     #$7C                    the GIME's interrupts on (the CPU's masked), polled
        sta     $FF90
        clr     $FF91                   the timer counts lines
        lda     #$08
        sta     $FF92
        lda     #$20
        sta     $FF93
        lda     $FF92
        lda     $FF93
        ldb     #6
        lbsr    cnt8
        stx     <CAL6
        ldb     #1
        lbsr    cnt8
        stx     <CAL1
        clr     $FF92
        clr     $FF93
        lda     $FF92
        lda     $FF93
        ldd     #$7FFF
        std     <s_lp                   (the best difference so far: a scratch word)
        clrb
@k      stb     <s_n                    (the k tried)
        incb
        lbsr    mulc1                   C1 * (1 + k)
        std     <s_ph
        ldb     <s_n
        addb    #6
        ldx     <CAL6
        lbsr    mulx                    C6 * (6 + k)
        subd    <s_ph
        bpl     @a
        coma
        comb
        addd    #1
@a      cmpd    <s_lp
        bhs     @nk
        std     <s_lp
        lda     <s_n
        sta     <s_k
@nk     ldb     <s_n
        incb
        cmpb    #4
        blo     @k
        ldb     <s_k
        incb
        lbsr    mulc1
        std     <s_ph
        ldb     <s_k
        addb    #6
        ldx     <CAL6
        lbsr    mulx
        addd    <s_ph                   16 frames of lines
        addd    #8
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb                            F
        pshs    d
        subd    #258                    the wrap: F - 258 lines
        subb    <s_k
        stb     <s_wrap
        puls    d
        lslb                            F in 12.4
        rola
        lslb
        rola
        lslb
        rola
        lslb
        rola
        std     <s_f16
        lda     #3
        suba    <s_k
        sta     <s_c3
        lda     #78
        suba    <s_k
        sta     <s_c78
        lda     #180
        suba    <s_k
        sta     <s_c180
        ldd     #$FFFF                  nothing asked for, nothing sounding, the first border starts the timeline
        std     <S_REQ
        clr     <s_n
        clr     <s_ph
        clr     <s_ph+1
        clr     <s_mark
        lda     #$82
        sta     $FF20
        lda     $FF01                   the DAC to the sound's output (the mux 0), the sound on
        anda    #$F7
        sta     $FF01
        lda     $FF03
        anda    #$F7
        sta     $FF03
        lda     $FF23
        ora     #$08
        sta     $FF23
        rts

* r_boot (step N5e): the last of the kernel's boot, moved out of its resident program (src/kern/n1.asm start) to make
* it room: graphics, 200 lines of 160 bytes, 16 colours, the border black; the palettes' copies (n1.asm palt, palb:
* K_PALT, K_PALB) from the level's and the level's 16 colours set; JMPs to the kernel's FIRQ and IRQ in the constant
* page ($FEF4, $FEF7); the timer stopped; GIME mode, MMU on, the constant page, the GIME's IRQ (the vertical border)
* and FIRQ (the timer, counting lines); nothing pending; IRQ and FIRQ on
_r_boot pshs    u
        lda     #$80
        sta     $FF98
        lda     #$3E
        sta     $FF99
        clr     $FF9A
        clr     $FF9C
        clr     $FF9F
        ldx     #L_PALTOP
        ldu     #K_PALT
@c      lda     ,x+
        sta     ,u+
        cmpu    #K_PALB+16
        bne     @c
        ldx     #K_PALT
        ldu     #$FFB0
@p      lda     ,x+
        sta     ,u+
        cmpu    #$FFC0
        bne     @p
        lda     #$7E
        sta     $FEF4
        sta     $FEF7
        ldx     #firq
        stx     $FEF5
        ldx     #irq
        stx     $FEF8
        clr     $FF94
        clr     $FF95
        lda     #$7C
        sta     $FF90
        lda     #$08
        sta     $FF92
        lda     #$20
        sta     $FF93
        clr     $1EFD                   (K_SMODE: no spell panel up; RAM above $0100 is not cleared at the boot)
        ldx     #F_ANY                  (step N5h) nothing in flight posted, and the low code where the slot pass
@lz     clr     ,x+                     calls it
        cmpx    #LOWC
        blo     @lz
        leau    lowc,pcr
@lc     lda     ,u+
        sta     ,x+
        cmpx    #LOWC+lowe-lowc
        blo     @lc
        lda     $FF92                   (nothing pending, read just before the interrupts go on: a border latched
        lda     $FF93                   while the copies above ran, about 17 lines, served late, started the sound's
        andcc   #$AF                    first timeline late, so the next border found no mark and started it again:
        puls    u,pc                    a 6309's boot met it, snd.txt SYNCS 2)

* the low code (step N5h), copied to LOWC by r_boot: position-independent, the kernel's addresses absolute (kern.inc).
* LOWC+0, build's tail (src/kern/n1.asm): while a thing flies and the party turned or moved since the rules' last post
* (src/rules/fly.c r_fpost), the post again (through rcall: the kernel's draw, not a rules' k_view, which posts first);
* then the slot pass. LOWC+3, the slot pass's after the slot's door: its monsters (n1.asm monst), then
* DrawSlotProjectiles' sprites (F_LIST) posted for the slot, if any of the slot is seen, as sprite commands clipped to
* the view (region 5), their picture's entry in the window (mapped meanwhile); a picture not in memory (the cache
* full) is not drawn
lowc    bra     lhook
        fcb     $12
        bra     ldraw
        fcb     $12
        bra     lmask
        fcb     $12
* LOWC+6, the bursts' mask (through kserv, X the place in the draw order: src/rules/burst.c): the slot pass from
* there (n1.asm slotsb, the things in flight posted with it), onto the hidden screen (bmap), which the rules cleared
lmask   tfr     x,d
        jsr     slotsb
        jsr     bmap
        lda     #$FF
        sta     <$89
        jmp     ovl
lhook   tst     F_ANY
        beq     @go
        ldd     <$80                    the party's cell, its facing (n1.asm cell, dir)
        cmpd    F_CELL
        bne     @post
        lda     <$82
        cmpa    F_DIR
        beq     @go
@post   ldx     #R_FPOST
        jsr     rcall
        lda     #$FF                    (the block window holds nothing known: n1.asm curpg)
        sta     <$89
@go     jmp     slots
ldraw   jsr     monst
        ldb     F_N
        beq     @r
        pshs    b                       (the entries left, on the stack: the draw uses D)
        ldx     #F_LIST
@l      lda     ,x
        cmpa    <$9F                    n1.asm oslot
        bne     @n
        tst     <$ED                    sdone: the slot's span
        bne     @sp
        pshs    x
        ldb     <$9F
        jsr     span
        inc     <$ED
        puls    x
@sp     lda     <$EF                    sright, sleft: nothing of the slot seen
        cmpa    <$EE
        blt     @x
        ldu     <$96                    optr
        cmpu    #$0800-12               (OLIST_END)
        bhs     @x
        ldy     1,x
        lda     ,y                      the picture's block, 0 none
        beq     @n
        sta     2,u
        ldd     1,y
        ora     3,x
        std     ,u
        ldd     4,x
        std     3,u
        ldd     6,x
        std     5,u
        ldd     #22                     the view's columns 0 to 21, its lines 0 to 119
        std     7,u
        ldd     #120
        std     9,u
        leau    11,u
        stu     <$96
@n      leax    8,x
        dec     ,s
        bne     @l
@x      leas    1,s
@r      rts
lowe
        IFGT    lowe-lowc-($0200-LOWC)
        ERROR   the low code runs past $01FF
        ENDC

* k_clrview: the hidden screen's view (x 0 to 175, lines 0 to 119) cleared, its blocks in slots 1 and 2 meanwhile
_k_clrview pshs u
        lda     <$8D
        ldb     #PHYS_SCRB
        tsta
        beq     @b
        ldb     #PHYS_SCRA
@b      stb     $FFA1
        incb
        stb     $FFA2
        pshs    b
        ldx     #$2000
        lda     #102
        bsr     @clr
        puls    b
        stb     $FFA1
        incb
        stb     $FFA2
        ldx     #$2000+102*160-8192
        lda     #18
        bsr     @clr
        ldd     #PHYS_LEVEL*256+PHYS_LEVEL+1
        sta     $FFA1
        stb     $FFA2
        puls    u,pc
@clr    ldu     #0
@ln     ldb     #44
@w      stu     ,x++
        decb
        bne     @w
        leax    160-88,x
        deca
        bne     @ln
        rts

* k_mask(start): the slots from place `start` of the draw order onto the hidden screen (the low code's LOWC+6)
_k_mask ldx     2,s
        ldy     #LOWC+6
        jmp     kserv

* k_pcopy(block, off, src, n) (step N7c3): n bytes from src to physical block `block` at offset off (of its 8 KB; on
* into the next block past it), the block and the next mapped at $A000 and $C000 for the copy, where the game state
* is, then the state again (the interrupts touch only the direct page and the GIME); src must not be in the state's
* pages. The faces into their storages, the play screen under an emptied block (src/rules/faces.c)
_k_pcopy pshs   u,y
        lda     7,s                     the block
        sta     $FFA5
        inca
        sta     $FFA6
        ldd     8,s
        anda    #$1F
        addd    #$A000
        tfr     d,x
        ldu     10,s
        ldy     12,s
        beq     @x
@l      lda     ,u+
        sta     ,x+
        leay    -1,y
        bne     @l
@x      ldd     #PHYS_STATE*256+PHYS_STATE+1
        sta     $FFA5
        stb     $FFA6
        puls    u,y,pc

* k_pointer_off, k_pointer_on: the pointer off the screen on view, and on it again (fx.asm's ops 2 and 3)
_k_pointer_off ldx #fxoff
        bra     kfx
_k_pointer_on ldx #fxon
        bra     kfx
fxoff   fcb     2
fxon    fcb     3

* k_fx(blk) (step N5h): the effects' kernel page (src/kern/fx.asm fxserv, through n1.asm kfx): blk[0] the op, its
* arguments after
_k_fx   ldx     2,s
kfx     ldd     #fxserv
        std     K_FXJ
        ldy     #kfxj
        jmp     kserv

* k_spell_panel(buf), k_spell_unpanel (step N5f): the spell panel drawn from the rules' rows (src/rules/spellui.c post),
* or the area under it put back: src/kern/n1.asm kspan, kspoff (the camp's page, menu.asm spanel, sclose), through kserv
_k_spell_panel ldx 2,s
        ldy     #kspan
        jmp     kserv
_k_spell_unpanel ldy #kspoff
        jmp     kserv

* k_camp(blk), k_blocks (step N5g): the camp's drawing from the rules' block (src/rules/kern.c c_build and the others:
* src/kern/n1.asm kcamp, the camp's page's mserv), its answer in B; the members' blocks k_member asked for drawn on
* both screens now (n1.asm kblk), through kserv
_k_camp ldx     2,s
        ldy     #kcamp
        jmp     kserv
_k_blocks ldy   #kblk
        jmp     kserv

* k_panel (step N9d): the screen's right part drawn again now, the party blocks when the inventory is put away
* (n1.asm panel, which the kernel's loop runs for i_req), through kserv
_k_panel ldy    #panel
        jmp     kserv

* k_mread(buf) (step N5g): level buf[0]'s monster records and speed pairs (436 bytes) from the card into buf
* (src/kern/menu.asm mlrd, through n1.asm kmrd)
_k_mread ldx    2,s
        ldd     #mlrd
        std     K_FXJ
        ldy     #kfxj
        jmp     kserv

* k_rsec(buf, lba), k_wsec(buf, lba) (step N7a): one sector from or to the card, the kernel's card_read and card_write
* (src/kern/ide.asm), whose arguments are these; 0, or the card's status
* r_copy(d, s, n): n bytes from s to d, two a turn (src/kern.c's on the host; character creation's copies took a sixth of
* its time in CMOC's loop of one)
_r_copy pshs    u,y
        ldx     6,s
        ldu     8,s
        ldd     10,s
        lsra
        rorb
        tfr     d,y
        bcc     @e
        lda     ,u+
        sta     ,x+
@e      leay    ,y
        beq     @x
@l      ldd     ,u++
        std     ,x++
        leay    -1,y
        bne     @l
@x      puls    u,y,pc

_k_rsec jmp     _card_read
_k_wsec jmp     _card_write

* MUL168: D = X times B, the low 16 bits (X and U kept). CMOC 0.1.100's arrayIndexMul calls it for an array whose
* element is under 256 bytes indexed by a 16-bit value, and its void target's runtime (libcmoc-crt-void) does not
* define it (only MUL168_TO24 and MUL168_TO32): this is ours. The product's low word: low(X) * B, plus
* (high(X) * B)'s low byte in the high byte
MUL168  pshs    b,x
        lda     2,s                     low(X)
        mul
        pshs    d
        lda     3,s                     high(X)
        ldb     2,s                     B
        mul
        addb    ,s
        stb     ,s
        puls    d
        leas    3,s
        rts

        ENDSECTION
