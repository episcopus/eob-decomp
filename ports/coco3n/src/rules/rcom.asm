* rcom.asm: the common bank's assembly (step N5a, docs/PLAN.md 4.5): farcall, how a call reaches another switched
* bank, and the stubs of the kernel's services (rules.h). tools/nrules.py writes the rest of the bank's head and
* the far stubs (build/n1/rules/rtab.asm). CMOC's convention throughout: the arguments on the stack as words, the
* first on top, popped by the caller; the answer in D; X, Y and D changed, U kept.

        INCLUDE rules.inc
        INCLUDE kern.inc                the kernel's addresses (tools/nrules.py kinc, from build/n1/n1.map)

        SECTION com_code
        EXPORT  farcall,_k_msg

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

        ENDSECTION
