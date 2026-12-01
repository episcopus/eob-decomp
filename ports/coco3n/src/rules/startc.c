/* startc.c: the start's entry (step N7d1, the common bank, docs/PLAN.md 4.7 N7d). The kernel's boot (src/kern/n1.asm
   start) calls r_title after the saved game is read (lsave) and before the first level is loaded, so the level's pool
   of pages is free: (step N8c) first the intro (INTRO.DAT, src/kern/intro.asm); then TITLE.BIN (the card's seventeenth file, the start's banks a page each, bank 14's first) is read
   into it from PHYS_RB14 on, then the title runs (title.c t_title, bank 14). Its answer: 0 the saved game the boot
   read is played */
#include "rules.h"

#define F_TITLE 16                              /* the card's files (scripts/n1.sh: tools/card.py's order) */
#define F_INTRO 21                              /* (step N8c) INTRO.DAT */
#define INTRO_BLK 0x18                          /* its player's block (tools/nintro.py CODE_BLK), called at $2000 */
#define N_TBANKS 3                              /* TITLE.BIN's banks: 14, 15, 16 */
#define TBANK 0x00                              /* PHYS_RB14 (src/rules/rules.inc) */

u8 t_title(void);

#ifndef RULES_HOST
/* the card's file f (16 to 31): its first sector, 0 when it is not there */
static u32 s_file(u8 f)
{
    u8 *e;

    if (k_rsec((u8 *)0x0400, 1 + f / 16) != 0) {          /* (the directory's second sector: entries 16 to 31) */
        return 0;
    }
    e = (u8 *)0x0400 + (f % 16) * 32;
    if (!(e[22] & 1)) {
        return 0;
    }
    return ((u32)e[13] << 16) | ((u16)e[14] << 8) | e[15];
}

/* (step N8c) the intro (src/kern/intro.asm): INTRO.DAT's sectors 1 to 16, its player, into INTRO_BLK, called at $2000
   with the file's first sector at $2004 (the player checks its own reads and keeps the MMU's other slots); slot 1 back
   as the kernel's boot set it, PHYS_LEVEL */
static void s_intro(void)
{
    u32 at;
    u8 k;

    at = s_file(F_INTRO);
    if (at == 0) {
        return;
    }
    *(u8 *)0xFFA5 = INTRO_BLK;
    for (k = 0; k < 16; k++) {
        k_rsec((u8 *)(0xA000 + (u16)k * 512), at + 1 + k);
    }
    *(u8 *)0xFFA5 = 0x39;
    *(u8 *)0xFFA1 = INTRO_BLK;
    *(u32 *)0x2004 = at;
    asm {
        jsr     $2000
    }
    *(u8 *)0xFFA1 = 0x20;
}
#endif

u8 r_title(void)
{
#ifdef RULES_HOST
    return 0;
#else
    u32 at;
    u8 b, k;

    s_intro();
    at = s_file(F_TITLE);
    if (at == 0) {
        return 0;
    }
    for (b = 0; b < N_TBANKS; b++) {
        *(u8 *)0xFFA5 = (u8)(TBANK + b);           /* the bank's page at $A000 for its sixteen sectors */
        for (k = 0; k < 16; k++) {
            if (k_rsec((u8 *)(0xA000 + (u16)k * 512), at + (u32)b * 16 + k) != 0) {
                *(u8 *)0xFFA5 = 0x39;
                return 0;
            }
        }
    }
    *(u8 *)0xFFA5 = 0x39;                          /* (PHYS_STATE) */
    return t_title();
#endif
}
