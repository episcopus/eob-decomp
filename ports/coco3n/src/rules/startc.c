/* startc.c: the start's entry (step N7d1, the common bank, docs/PLAN.md 4.7 N7d). The kernel's boot (src/kern/n1.asm
   start) calls r_title after the saved game is read (lsave) and before the first level is loaded, so the level's pool
   of pages is free: TITLE.BIN (the card's seventeenth file, the start's banks a page each, bank 14's first) is read
   into it from PHYS_RB14 on, then the title runs (title.c t_title, bank 14). Its answer: 0 the saved game the boot
   read is played */
#include "rules.h"

#define F_TITLE 16                              /* the card's files (scripts/n1.sh: tools/card.py's order) */
#define N_TBANKS 3                              /* TITLE.BIN's banks: 14, 15, 16 */
#define TBANK 0x00                              /* PHYS_RB14 (src/rules/rules.inc) */

u8 t_title(void);

u8 r_title(void)
{
#ifdef RULES_HOST
    return 0;
#else
    u8 *e;
    u32 at;
    u8 b, k;

    if (k_rsec((u8 *)0x0400, 1 + F_TITLE / 16) != 0) {     /* (the directory's second sector: entries 16 to 31) */
        return 0;
    }
    e = (u8 *)0x0400 + (F_TITLE % 16) * 32;
    if (!(e[22] & 1)) {
        return 0;
    }
    at = ((u32)e[13] << 16) | ((u16)e[14] << 8) | e[15];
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
