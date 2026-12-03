/* mapkey.c: the keyboard mode (step N9b, bank 10): HandleMapKey (0ACD:0D9D, src/E0ACD.C), the keys the map screen
   takes with the mouse off (gMouseDisabled, r_mouse_off: the camp's Preferences), when no node took the key
   (PollMapInput 0ACD:0E6C): M the wall ahead (ActivateWallAhead), U the item under the hand cursor used
   (UseItemSlot), D it put on the floor and T thrown (MoveListItem 0ACD:0A61), G one taken from the floor
   (PickListItem 0ACD:0BA6), W, S, Z and A the cursor up, right, down and left (cursor.c). The cursor is
   gInventoryMember's place gCursorSlot (K_ICUR): a hand on the party screen, any place on the inventory; nothing of
   it on the character information */
#include "rules.h"

u8 r_pick_pos;                                  /* gPickViewPos (ds:EFB2): the next quarter PickListItem looks at; */
s16 r_pick_first;                               /* gPickFirstItem (ds:F3BA) */

static const s8 front_pos[8] = {0, 1, 1, 3, 3, 2, 2, 0};       /* gFrontPosByDir (ds:373C) */

/* MoveListItem (0ACD:0A61): the item under the cursor (one of the quiver's, place 16) put on the floor of the party's
   cell at the member's side of its front (`thrown` 0; the cell's script run), or thrown ahead from there (1:
   AddDDEffect); done, the place emptied; refused (ten things in flight already), one of the quiver's put back. An
   item whose flags have 20h, or none, does nothing more */
static void move_item(u8 thrown)
{
    struct CharRec *rec;
    s16 item;
    u8 who, dir, ok;
    s8 at;

    who = *K_SEL;
    rec = &G->chars[who];
    if (*K_ICUR != 16) {
        item = r_get_item();
        if (G->items[item].flags & 0x20) {
            return;
        }
    } else {
        item = r_remove_list(&rec->items[16], 0, -1);
    }
    if (item == 0) {
        return;
    }
    dir = (u8)(*K_DIR & 3);
    at = front_pos[dir * 2 + (who & 1)];
    ok = 1;
    if (!thrown) {
        r_insert_list(&r_heads[r_party_cell], r_party_cell, item, at);
        r_script(r_party_cell, 4);
    } else {
        ok = r_add_flight((s8)who, item, r_party_cell, at, (s8)dir, G->items[item].type);
    }
    if (ok) {
        if (*K_ICUR != 16) {
            r_set_mouse_item(0);
        } else {
            r_redraw(who);
        }
        *K_VIEWDIRTY = 1;
        r_pick_pos = 0xFF;
        r_post();
    } else if (*K_ICUR == 16) {
        r_insert_list(&rec->items[16], -2, item, 0);
    }
    r_armour_class(who);
}

/* PickListItem (0ACD:0BA6): the next item of the floor's four quarters in view (the party's cell's two, then the cell
   ahead's), round them once at most: under the cursor when its place takes it, what was there put back in its stead;
   else left where it was, last in its list */
static void pick_item(void)
{
    s16 cell, ahead, item, cur;
    u8 found, count, who, dir;
    s8 at;

    who = *K_SEL;
    dir = (u8)(*K_DIR & 3);
    cell = r_party_cell;
    ahead = r_step_cell(cell, dir);
    if (r_heads[cell] != 0 || r_heads[ahead] != 0) {
        count = 0;
        found = 0;
        do {
            if (r_pick_pos == 0xFF) {
                r_pick_first = -1;
            }
            if (r_pick_first == -1) {
                r_pick_pos = (u8)((r_pick_pos + 1) & 3);
                count++;
            }
            cell = r_pick_pos >= 2 ? ahead : r_party_cell;       /* gViewPosAhead */
            at = g_w_view_to_cell[dir * 4 + r_pick_pos];
            item = r_remove_list(&r_heads[cell], at, -1);
            if (item != 0 && item != r_pick_first) {
                found = 1;
                if (r_pick_first == -1) {
                    r_pick_first = item;
                }
                cur = *K_ICUR != 16 ? r_get_item() : 0;
                if (!r_can_place(item, who, *K_ICUR)) {
                    r_push_item(cell, item, at);
                } else if (*K_ICUR != 16) {
                    if (cur != 0) {
                        r_push_item(cell, cur, at);
                    }
                    r_set_mouse_item(item);
                } else {
                    r_insert_list(&G->chars[who].items[16], -2, item, 0);
                    r_redraw(who);
                }
                *K_VIEWDIRTY = 1;
            } else {
                if (item != 0) {
                    r_insert_list(&r_heads[cell], cell, item, at);
                    r_script(cell, 4);
                }
                r_pick_first = -1;
            }
            r_post();
        } while (!found && count < 5);
    }
    r_armour_class(who);
}

void r_map_key(u8 key)
{
    if (key == 0x34) {
        r_activate_wall();
        return;
    }
    if (*K_IMODE == 2) {
        return;
    }
    if (key == 0x17) {
        r_use_slot(*K_SEL, *K_ICUR);
    } else if (key == 0x21 || key == 0x15) {
        move_item((u8)(key == 0x15));
    } else if (key == 0x23) {
        pick_item();
    } else if (key == 0x12) {
        r_cursor(0);
    } else if (key == 0x20) {
        r_cursor(1);
    } else if (key == 0x2E) {
        r_cursor(2);
    } else if (key == 0x1F) {
        r_cursor(3);
    }
}
