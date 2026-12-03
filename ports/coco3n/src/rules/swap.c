/* swap.c: the party's members changing places (step N9b, bank 2), src/E0ACD.C: PickOrSwapMember (0ACD:0264) and
   CancelMemberSwap (0393). The member being moved, gMovingMember, is the kernel's (K_PARTY[194], 0FFh none:
   src/kern/ui.asm umember draws "Swapping" for its name); while there is one the nodes are list 4's (K_SMODE 4: the
   six names, and the rest of the party's side, or Esc, to cancel). Its blink: clock.c blink */
#include "rules.h"

#define MOVING (K_PARTY[194])

/* PickOrSwapMember: the spell panel closed; a member picked up (none being moved), list 4's nodes and the blink on;
   or the one being moved and this one exchanged, the whole records, this place's selected (SelectCharacter), list 1's
   nodes, the blink off and the members' effects rearmed. CancelMemberSwap (slot 0FFh): as it was */
void r_swap(u8 slot)
{
    u8 old, t;
    u8 *a, *b;
    u16 k;

    old = MOVING;
    if (slot != 0xFF) {
        if (!r_member_is((s8)slot, 1)) {
            return;
        }
        if (r_sp_open) {
            r_spell_close();
        }
        if (old == 0xFF) {
            MOVING = slot;
            *K_SMODE = 4;
            k_member(slot);
            r_arm(0, 1);
            return;
        }
        a = (u8 *)&G->chars[old];
        b = (u8 *)&G->chars[slot];
        for (k = 0; k < sizeof(struct CharRec); k++) {
            t = a[k];
            a[k] = b[k];
            b[k] = t;
        }
    }
    r_arm(0, 0);
    MOVING = 0xFF;
    *K_SMODE = 0;
    r_redraw(old);
    if (slot != 0xFF) {
        t = *K_SEL;
        *K_SEL = slot;
        r_redraw(t);
        r_redraw(slot);
        r_rearm();
    }
}
