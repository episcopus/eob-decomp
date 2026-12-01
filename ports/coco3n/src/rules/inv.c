/* inv.c: the inventory's places and the eat box (steps N5b4 and N5b5, bank 2). ClickInventorySlot (0ACD:01C0) with
   UseSelectedItem (0BD2:0BA0) and CanPlaceItemInSlot (0BD2:0AF2); the item lists, InsertListItem (0BD2:01D0) and
   RemoveListItem (0BD2:02B9: the quiver here, the floor's cells in N5b6); FeedInventoryMember (0ACD:08D1) with EatFood
   (0ACD:07E0). The item types and the slot masks are bank 1's data, read through r_type_mask and r_slot_mask. */
#include "rules.h"

/* the member's name (11 bytes, to the first 0) and a message after it */
static void name_and(u8 who, const char *s)
{
    char buf[12];
    u8 n;

    for (n = 0; n < 11 && G->chars[who].name[n] != 0; n++) {
        buf[n] = G->chars[who].name[n];
    }
    buf[n] = 0;
    k_msg(buf);
    k_msg(s);
}

/* InsertListItem: `item` put first in the circular list at `head`, its key and cell position `tag`; its level the
   current one when the key is a cell (0 and above), else -1 */
void r_insert_list(s16 *head, s16 key, s16 item, s8 tag)
{
    struct ItemRecord *rec;
    struct ItemRecord *tail_rec;
    s16 old, tail;

    if (item == 0) {
        return;
    }
    rec = &G->items[item];
    rec->key = key;
    rec->cellPos = tag;
    if (key >= 0) {
        rec->level = (s8)G->hdr.curLevel;
    } else {
        rec->level = -1;
    }
    if (*head == 0) {
        *head = item;
        rec->nextLink = item;
        rec->prevLink = item;
    } else {
        old = *head;
        tail = G->items[old].prevLink;
        tail_rec = &G->items[tail];
        rec->nextLink = tail_rec->nextLink;
        rec->prevLink = tail;
        tail_rec->nextLink = item;
        G->items[old].prevLink = item;
        *head = item;
    }
}

/* RemoveListItem: from the circular list at `head`, the first item at cell position `key` (target -1) or the item
   `target`, unlinked (its links, key and level 0) and returned; 0 when none */
s16 r_remove_list(s16 *head, s8 key, s16 target)
{
    s16 start, item, link, next;
    u8 first;
    struct ItemRecord *rec;


    item = *head;
    if (item == 0) {
        return 0;
    }
    first = 1;
    start = item;
    while (item != start || first) {
        rec = &G->items[item];
        if ((target == -1 && rec->cellPos == key) || target == item) {
            link = rec->prevLink;
            next = rec->nextLink;
            G->items[link].nextLink = next;
            G->items[next].prevLink = link;
            rec->nextLink = 0;
            rec->prevLink = 0;
            rec->key = 0;
            rec->level = 0;
            if (*head == item) {
                *head = next;
            }
            if (*head == item) {
                *head = 0;
            }
            return item;
        }
        first = 0;
        item = rec->nextLink;
    }
    return 0;
}

static const char s_armour[] = " can't wear that type of armor.\r";
static const char s_there[] = "You cant put that item there.\r";

/* CanPlaceItemInSlot: whether `item` may go to place `row` of the member: the armour's place (17) only for armour
   the class may wear ("<name> can't wear that type of armor."), never over an item whose flags have 20h, and only
   where the place takes the item's kind (the type's slot mask, its whole word here, against gSlotItemMask) */
static u8 can_place(s16 item, u8 who, u8 row)
{
    u16 mask;

    if (row == 17 && item != 0) {
        if (!r_class_allowed(who, item)) {
            name_and(who, s_armour);
            return 0;
        }
    }
    if (G->items[G->chars[who].items[row]].flags & 0x20) {
        return 0;
    }
    if (item != 0) {
        mask = r_type_mask(item);
    } else {
        mask = 0xFFFF;
    }
    if (!(r_slot_mask(row) & mask)) {
        k_msg(s_there);
        return 0;
    }
    return 1;
}

/* UseSelectedItem: a press on place `slot` of the inventory's member (gInventoryMember): the place's item and the
   carried one exchanged, the armour class after; the quiver (16) takes the carried item first in its list, or with
   nothing carried gives its first item */
void r_click_slot(u8 slot)
{
    u8 who;
    s16 saved, item;
    s16 *quiver;

    who = *K_SEL;
    saved = G->chars[who].items[slot];
    item = r_get_item();
    if (!can_place(item, who, slot)) {
        return;
    }
    if (slot != 16) {
        r_set_mouse_item(saved);
        G->chars[who].items[slot] = item;
        k_inv(who);
        if (slot < 2) {                         /* a hand: the block's icons too (k_member: the kernel draws the
                                                   blocks from its party table when the inventory closes, as the
                                                   PC's RestorePortraitPanel from gChars; the old hand's icon came
                                                   back, after the host's second play) */
            k_member(who);
        }
        r_armour_class(who);
    } else {
        quiver = &G->chars[who].items[16];
        if (item == 0) {
            saved = r_remove_list(quiver, 0, -1);
            k_inv(who);
            r_set_mouse_item(saved);
        } else {
            r_insert_list(quiver, -2, item, 0);
            k_inv(who);
            r_set_mouse_item(0);
        }
    }
}

static const char s_unable[] = " isn't capable of eating food!\r";
static const char s_only[] = "You may only eat food!\r";

/* EatFood (for the inventory's member, FeedInventoryMember): the carried item eaten when it is rations (types 1Fh and
   31h): its value added to the food, at most 100, the item freed and the pointer emptied, the food bar drawn again
   (DrawMemberFood), sound 9. A member who is not alive and above 0 hit points cannot eat */
void r_eat(void)
{
    u8 who;
    s16 item;
    struct CharRec *rec;
    s8 type;

    who = *K_SEL;
    rec = &G->chars[who];
    if (!r_member_is((s8)who, 5)) {
        name_and(who, s_unable);
        return;
    }
    item = r_get_item();
    type = G->items[item].type;
    if (type == 0x1F || type == 0x31) {
        if (rec->food + G->items[item].value > 100) {
            rec->food = 100;
        } else {
            rec->food = (u8)(rec->food + G->items[item].value);
        }
        G->items[item].key = -1;
        r_set_mouse_item(0);
        k_inv(who);
        r_play(9);
    } else if (item != 0) {
        k_msg(s_only);
    }
}

/* (step N5d) CopyItemToFreeSlot (0BD2:089E): a live item (key not -1) copied to the first free record from 1 (key
   -1), its index; 0 when none is free */
s16 r_copy_item(s16 item)
{
    s16 slot;

    if (G->items[item].key == -1) {
        return 0;
    }
    for (slot = 1; slot < 500; slot++) {
        if (G->items[slot].key == -1) {
            r_copy((u8 *)&G->items[slot], (const u8 *)&G->items[item], 14);
            return slot;
        }
    }
    return 0;
}
