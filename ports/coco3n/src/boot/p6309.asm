* p6309.asm: a Hitachi 6309's versions of the kernel's busiest copies (after the host's first play; the trace of a walk's
* redraws, tools/nprof.py --trace, put blit at a quarter of the CPU's time). Assembled with --6309 at the kernel's own
* addresses (k6309.inc: tools/n6309.py from build/n1/n1.map and rules.map), so that its DECB records are the patches:
* boot1 (src/boot/boot1.asm p63) writes each over the 6809's code it replaces, on a 6309 only, before it enters the
* game. Each ends where the routine it replaces ends (FIT: an error if longer; NOPs to fill if shorter), so nothing
* else moves and the 6809's game is the same bytes. The 6309's instructions used: LDQ and STQ (four bytes, D and W),
* TFM (a block of W bytes at three cycles a byte; interrupts are taken between bytes and it carries on, the byte
* read when one came read again: never from a device's register while interrupts can come, see ide_read below).
* The places (h63 labels) are marked in the kernel's sources; the rules' r_copy is in the common bank (block $1F at $8000).
        INCLUDE k6309.inc
        IFNDEF  D_DATA
D_DATA          EQU     $FF50           (ide.asm's data register: IDE_ADDR as shipped)
        ENDC

FIT     MACRO
        IFGT    *-\1
        ERROR   "a 6309 patch runs past \1"
        ENDC
        IFLT    *-\1
        FILL    $12,\1-*
        ENDC
        ENDM

* blit (n1.asm): the map's 330 blocks to the hidden screen; a block's four-byte lines by LDQ and STQ, its address in Y
* (ovl, next, loads Y again)
        ORG     blit
        lbsr    bmap
        ldx     #MAP
        ldu     #SWIN
        lda     #15
        sta     <rowc
@row    lda     #22
        sta     <colc
@col    ldd     ,x++                    A the physical block, B the slot
        cmpa    <curpg
        beq     @same
        sta     BWINREG
        sta     <curpg
@same   lda     #32
        mul
        adda    #BWIN/256
        tfr     d,y
        ldq     ,y
        stq     ,u
        ldq     4,y
        stq     160,u
        ldq     8,y
        stq     320,u
        ldq     12,y
        stq     480,u
        ldq     16,y
        stq     640,u
        ldq     20,y
        stq     800,u
        ldq     24,y
        stq     960,u
        ldq     28,y
        stq     1120,u
        leau    4,u
        dec     <colc
        bne     @col
        leau    1280-88,u               the next row of blocks
        dec     <rowc
        bne     @row
        rts
        FIT     ovl

* build (n1.asm): the background's 660 bytes into the map
        ORG     h63bg
        ldu     #MAP
        ldw     #660
        tfm     x+,u+
        bra     h63bge
        FIT     h63bge

* compass (n1.asm): a line of the compass's piece
        ORG     h63cmp
@row    pshs    u
        clre
        ldf     <colc
        tfm     x+,u+
        puls    u
        leau    160,u
        dec     <rowc
        bne     @row
        FIT     h63cmpe

* ufill (ui.asm): the whole bytes of a line in the colour's byte (u_t)
        ORG     h63uf
        lda     u_s1
        ldb     #$11
        mul
        stb     u_t
        ldw     u_g
        lsrw
        beq     h63ufe
        ldx     #u_t
        tfm     x,u+
        bra     h63ufe
        FIT     h63ufe

* ucopyp (ui.asm): a line of the party's blocks, 72 bytes, from the screen drawn to the other
        ORG     h63uc
        ldw     #72
        tfm     x+,u+
        bra     h63uce
        FIT     h63uce

* scroll (text.asm): a line of the message window, 136 bytes, six lines up
        ORG     h63sc
@ln     ldw     #136
        tfm     x+,u+
        leax    160-136,x
        leau    160-136,u
        dec     t_k
        bne     @ln
        FIT     h63sce

* ide_read (ide.asm): no patch. A TFM from the card's data register lost a byte at each interrupt taken during it
* (after the host's 6309 play in XRoar: the intro's pictures skewed, Pray for Spells stopped on the card's red border):
* the 6309 reads the source byte, takes the interrupt before it stores it, and reads it again after the RTI, which
* from memory changes nothing and from the IDE's data register takes the next byte. MAME's 6309 does not; XRoar's
* does, as the chip is reported to. The kernel reads with the sound's FIRQ on, so its byte loop stays (native mode
* still speeds it); boot1's own copy (IDE_6309) runs with the interrupts masked and keeps its TFM.

* r_copy (rcom.asm, the rules' common bank): n bytes from src to dst (CMOC: dst at 2,s, src at 4,s, n at 6,s; U and
* Y kept)
        ORG     _r_copy
        pshs    u
        ldx     4,s
        ldu     6,s
        ldw     8,s
        beq     @x
        tfm     u+,x+
@x      puls    u,pc
        FIT     _k_rsec
