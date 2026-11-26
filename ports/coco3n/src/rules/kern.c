/* kern.c: the kernel's services the rules call that are plain C (step N5a; the common bank). The kernel keeps its
   own copy of what the party blocks show (src/kern/ui.asm PARTY, filled at boot from the save, uiinit); the rules'
   state is the game's (state.h), so a change the blocks show is copied there, and the kernel's loop draws the
   blocks again as at a level change (uidirty 2: src/kern/n1.asm blocks). */
#include "rules.h"

/* DrawMemberHp and RedrawMember (1547:0991) as the rules ask for them: the member's status and hit points to the
   kernel's table, the blocks redrawn at the next frame */
void k_member(u8 who)
{
    struct CharRec *rec;
    u8 *p;

    rec = &G->chars[who];
    p = K_PARTY + (u16)who * 32;
    p[K_P_STATUS] = rec->status;
    p[K_P_HP] = (u8)rec->hp;
    p[K_P_MAXHP] = (u8)rec->maxHp;
    *K_UIDIRTY = 2;
}

/* v (-999 to 999) in decimal at d, 0-ended; the number of digits and sign written */
u8 k_num(char *d, s16 v)
{
    char t[4];
    u8 n, k;
    u16 u;

    n = 0;
    if (v < 0) {
        d[n++] = '-';
        v = -v;
    }
    u = (u16)v;
    k = 0;
    do {
        t[k++] = (char)('0' + (u8)(u % 10));
        u /= 10;
    } while (u != 0 && k < 4);
    while (k != 0) {
        d[n++] = t[--k];
    }
    d[n] = 0;
    return n;
}
