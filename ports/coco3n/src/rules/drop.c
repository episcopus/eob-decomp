/* drop.c: the party's members dropped (RemovePartyMember 0D1C:035A; step N7a, bank 4 since N9b, docs/PLAN.md 4.7) and
   an item put on the floor for them. The camp's Drop Character: select.c (bank 5) */
#include "rules.h"

/* an item on the floor of the party's cell, at a quarter of the two in front (RollDice(1, 2, -1)): the dropped
   member's, and (step N9b) LoadGame's carried item with the mouse off (camp.c) */
static const u8 fronts[8] = {0, 1, 1, 3, 3, 2, 2, 0};          /* gViewToCellPos' two in front, each heading's */

void r_put_floor(s16 item)
{
    r_insert_list(&r_heads[*K_CELL], (s16)*K_CELL, item, (s8)fronts[(*K_DIR & 3) * 2 + r_roll(1, 2, -1)]);
}

/* RemovePartyMember (0D1C:035A): the member's status cleared, its items on the floor of the party's cell (each at a
   quarter of the two in front, RollDice(1, 2, -1)), the quiver's emptied the same way; the inventory's member the
   first if it was this one; the effects rearmed */
void r_remove_member(u8 who)
{
    struct CharRec *rec;
    s16 item;
    u8 i;

    rec = &G->chars[who];
    rec->status = 0;
    for (i = 0; i < 27; i++) {
        if (i == 16) {
            continue;
        }
        item = rec->items[i];
        if (item != 0) {
            r_put_floor(item);
        }
    }
    while (rec->items[16] != 0) {
        r_put_floor(r_remove_list(&rec->items[16], 0, -1));
    }
    if (*K_SEL == who) {
        *K_SEL = 0;
    }
    r_rearm();
}
