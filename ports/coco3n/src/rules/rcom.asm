* rcom.asm: the common bank's assembly (step N5a, docs/PLAN.md 4.5): farcall, how a call reaches another switched
* bank, and the stubs of the kernel's services (rules.h). tools/nrules.py writes the rest of the bank's head and
* the far stubs (build/n1/rules/rtab.asm). CMOC's convention throughout: the arguments on the stack as words, the
* first on top, popped by the caller; the answer in D; X, Y and D changed, U kept.

        INCLUDE rules.inc
        INCLUDE kern.inc                the kernel's addresses (tools/nrules.py kinc, from build/n1/n1.map)
        INCLUDE level.inc               the level's tables (tools/nbake.py: L_PALTOP)

        SECTION com_code
        EXPORT  farcall,_k_msg,_k_pointer,_k_items,_k_end,_k_view_now,_r_boot,_k_spell_panel,_k_spell_unpanel,MUL168
        EXPORT  _k_camp,_k_blocks,_k_mread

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
        clr     ,y
@e      ldx     #K_MBUF
        ldy     #umsg
        jmp     kserv

* k_pointer(icon): the pointer the item icon `icon` (0 the arrow), through kserv: src/kern/n1.asm kptr, X the icon
_k_pointer ldx  2,s
        ldy     #kptr
        jmp     kserv

* k_items(lists): the view's item lists (src/rules/floor.c r_post) into the window, through kserv: src/kern/n1.asm
* kitems, X the lists
_k_items ldx    2,s
        ldy     #kitems
        jmp     kserv

* k_end (step N5c, CheckPartyWiped): the end of the game, k_items' service with no lists (menu.asm mend): a key,
* then the program again from the saved game. It does not come back
_k_end  ldx     #0
        ldy     #kitems
        jmp     kserv

* k_view_now (step N5d, DrawViewFrame from the rules: a monster's swing, its ranged attack): the view drawn and
* shown (src/kern/n1.asm draw), through kserv
_k_view_now ldy #draw
        jmp     kserv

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
        lda     $FF92
        lda     $FF93
        andcc   #$AF
        puls    u,pc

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

* k_mread(buf) (step N5g): level buf[0]'s monster records and speed pairs (436 bytes) from the card into buf
* (src/kern/menu.asm mlrd, through n1.asm kmrd)
_k_mread ldx    2,s
        ldy     #kmrd
        jmp     kserv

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
