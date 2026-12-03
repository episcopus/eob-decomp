/* cursor.c: the keyboard mode's hand cursor (step N9b, bank 8), src/E0ACD.C: MoveKeyCursor (0ACD:0A34) with
   MoveHandCursor (091C) and SetActionRow (09EF); and PushListItem (0BD2:0458), which the mode's pick uses (mapkey.c) */
#include "rules.h"

static const u8 neighbours[108] = {             /* gSlotNeighbours (ds:36D0): the place up, right, down, left of each */
    18, 1, 25, 11, 21, 23, 21, 0, 14, 3, 4, 3, 15, 2, 5, 2,
    2, 5, 6, 19, 3, 16, 7, 4, 4, 7, 8, 20, 5, 17, 9, 6,
    6, 9, 10, 22, 7, 18, 11, 8, 8, 11, 12, 23, 9, 0, 13, 10,
    10, 13, 14, 24, 11, 25, 15, 12, 12, 15, 2, 15, 13, 14, 3, 14,
    25, 19, 17, 5, 16, 20, 18, 7, 17, 22, 0, 9, 24, 4, 20, 16,
    19, 6, 22, 17, 1, 24, 1, 26, 20, 8, 23, 18, 22, 10, 24, 1,
    23, 12, 19, 21, 0, 26, 16, 13, 0, 21, 16, 25};

#ifndef RULES_HOST
/* the inventory's cursor drawn at its new place: the two places alone (src/kern/inv.asm idraw), unless the whole right
   part is to be drawn anyway */
static void cur_row(u8 old)
{
    if (!*K_IREQ && !(*K_UIMASK & 0x80)) {
        *K_IOLD = old;
    }
    *K_IREQ = 1;
}
#else
#define cur_row(old)
#endif

/* MoveKeyCursor: `dir` 0 up, 1 right, 2 down, 3 left. On the party screen (MoveHandCursor) up and down step between a
   member's hands, then to the member above or below (two on, the empty places stepped over), left and right to the
   member beside (QUIRK 0ACD:091C: the place it leaves is the one tested, so an empty one may be selected). On the
   inventory (SetActionRow) the place's neighbour */
void r_cursor(u8 dir)
{
    u8 old;
    s8 who;

    old = *K_SEL;
    who = (s8)old;
    if (*K_IMODE == 1) {
        old = *K_ICUR;
        *K_ICUR = neighbours[old * 4 + dir];
        cur_row(old);
        return;
    }
    if (dir & 1) {
        if (r_member_is(who, 1)) {
            who ^= 1;
        }
    } else if ((dir == 0) == (*K_ICUR != 0)) {
        *K_ICUR = (u8)(dir != 0);
    } else {
        do {
            who += dir == 0 ? -2 : 2;
            if (who < 0) {
                who += 6;
            } else if (who > 5) {
                who -= 6;
            }
        } while (!r_member_is(who, 1));
        *K_ICUR = (u8)(dir == 0);
    }
    *K_SEL = (u8)who;
    k_member(old);
    if ((u8)who != old) {
        k_member((u8)who);
    }
}

/* PushListItem (0BD2:0458): an item last in a cell's list; and the cell's script for it */
void r_push_item(s16 cell, s16 item, s8 at)
{
    r_insert_list(&r_heads[cell], cell, item, at);
    if (G->items[item].nextLink != item) {
        r_heads[cell] = G->items[item].nextLink;
    }
    r_script(cell, 4);
}
