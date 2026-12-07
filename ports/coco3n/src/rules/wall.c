/* wall.c: the walls' handlers (step N6d, bank 10): src/E122E.C DispatchWallHandler (122E:0896) and the handlers its table
   names, as gWallHandlerIndex selects them: 1 DoorButtonAction (04CA), 2 WallScriptAction (05DF), 3 WallTypeUpAction
   (0620), 4 WallTypeDownAction (0678), 5 ForceDoorAction (0325), 6 UnpryableDoorAction (0847), 10 WallNicheAction
   (06D0); and what calls it: ClickWallAhead (0933, a press on the view: list 1b's first node), ActivateWallAhead
   (0ACD:08E7, the CoCo's SPACE), a thing in flight a wall stops (StepDDEffect 1414:003E: flight.c). The trigger is
   gWallTrigger (r_wtrig): 40h a press, then tested against rectangles at the press (gClickX, gClickY); FFh the key; 10h
   an item, 1 a spell. The level's handler table and rectangles are baked after its INF (tools/nrules.py walltab), read
   through the scripts' reader (r_ib, bank 9). On the CoCo the press and the pointer are both the pointer at the press
   (K_PX, K_PY); the host build's are level D's records'. Sounds are N8's (the clock runs meanwhile: r_now) */
#include "rules.h"

#define MAZE(c, s) (K_MAZE[(u16)(c) * 4 + (s)])
#define WT 7500                                 /* (tools/nrules.py WALLTAB_AT) */

u8 r_wtrig;                                     /* gWallTrigger (ds:EFD2) */
s16 r_wclick_x, r_wclick_y;                     /* gClickX, gClickY (ds:8140, 8142): the last press */
s16 r_wmouse_x, r_wmouse_y;                     /* gDrawnX, gDrawnY (ds:815C, 815E): where the pointer was last drawn
                                                   (IsMouseInRect 1A72:02A6) */

static u8 in_rect(s16 x, s16 y, s16 x0, s16 y0, s16 x1, s16 y1)
{
    return (u8)(x >= x0 && x <= x1 && y >= y0 && y <= y1);
}

/* the view's rectangle (ForceDoorAction's ClickInRect, UnpryableDoorAction's IsMouseInRect) */
static u8 in_view(s16 x, s16 y)
{
    return in_rect(x, y, 0x28, 0x10, 0x88, 0x58);
}

/* IsWallDecorClicked (122E:0055) and DoorButtonAction's test: any trigger but the press hits; a press, when it is in
   one of the wall type's rectangles */
static u8 clicked(u8 k)
{
    u16 p;
    u8 t, n;

    if (r_wtrig != 0x40) {
        return 1;
    }
    for (p = WT + 256; (t = r_ib(p)) != 0 || r_ib(p + 1) != 0; p += 2 + 4 * (u16)n) {
        n = r_ib(p + 1);
        if (t != k) {
            continue;
        }
        for (p += 2; n != 0; n--, p += 4) {
            if (in_rect(r_wclick_x, r_wclick_y, r_ib(p), r_ib(p + 1), r_ib(p + 2), r_ib(p + 3))) {
                return 1;
            }
        }
        return 0;
    }
    return 0;
}

/* UnpryableDoorAction: the pointer over the view and the wall a closed door that does not open (flags 20h) */
static u8 unpry(s16 id, u8 slot)
{
    if (in_view(r_wmouse_x, r_wmouse_y) && (K_FLAGS[MAZE(id, slot)] & 0x20)) {
        k_msg("No one is able to pry this door open.\r");
        return 1;
    }
    return 0;
}

/* ForceDoorAction: the strongest living member (QUIRK 122E:0325: the percent cancels, a tie to the later) tries,
   1d20 against gForceDoorRoll by its strength (a strength past its 20 reads the table after it, as the PC's); on a
   pass both sides of the door become broken (8 from 1Eh, else 12h) and it opens */
static u8 force(s16 id, u8 slot)
{
    s8 who;
    u8 i;
    struct CharRec *c;

    if (!in_view(r_wclick_x, r_wclick_y) && r_wtrig == 0x40) {
        return 0;
    }
    who = -1;
    for (i = 0, c = G->chars; i < 6; i++, c++) {
        if ((c->status & 1) == 0 || c->hp <= 0) {
            continue;
        }
        if (who < 0 || G->chars[who].strength <= c->strength) {
            who = (s8)i;
        }
    }
    if (who < 0) {
        return 1;                               /* ("Nobody is able to force the door.": formatted, not shown) */
    }
    if (r_roll(1, 0x14, 0) <= g_force_roll[(u8)G->chars[who].strength]) {
        k_msg("The party forces the door.\r");
        i = MAZE(id, slot) == 0x1E ? 8 : 0x12;
        MAZE(id, slot) = i;
        MAZE(id, slot ^ 2) = i;
        r_open_door(id);
    } else {
        k_msg("The party tries to force the door and fails.\r");
    }
    return 1;
}

/* WallNicheAction: the items in the wall (the cell's place 8) taken or put, the cell's script run for it (8, 4); (step
   N9b) with the mouse off and the cursor on the quiver, the first item of the niche into it when it is an arrow (type
   10h), else back, last */
static u8 niche(s16 id, u8 k)
{
    s16 item;

    if (!clicked(k)) {
        return 0;
    }
    if (r_mouse_off && *K_ICUR == 16) {
        item = r_remove_list(&r_heads[id], 8, -1);
        if (G->items[item].type == 0x10) {
            r_insert_list(&G->chars[*K_SEL].items[16], -2, item, 0);
            k_inv(*K_SEL);
        } else {
            k_msg("You can't put that item there.\r");
            r_insert_list(&r_heads[id], id, item, 8);
            if (item != 0 && G->items[item].nextLink != item) {
                r_heads[id] = G->items[item].nextLink;
            }
        }
        r_post();
        return 1;
    }
    item = r_get_item();
    if (item == 0) {
        item = r_remove_list(&r_heads[id], 8, -1);
        if (item != 0) {
            r_script(id, 8);
            r_set_mouse_item(item);
            *K_VIEWDIRTY = 1;
            r_post();                           /* (the kernel's lists the floor and the niches are drawn from, as
                                                   floor.c r_click_floor posts: the taken scrolls stayed drawn,
                                                   after the host's second play) */
        }
    } else if (r_icon_pic((u8)G->items[item].icon) > 0x0E) {
        r_insert_list(&r_heads[id], id, item, 8);
        r_script(id, 4);
        r_set_mouse_item(0);
        *K_VIEWDIRTY = 1;
        r_post();
    } else {
        k_msg("The item is too large to fit.\r");
    }
    return 1;
}

/* DispatchWallHandler: the wall of `cell` facing `slot`'s mover (slot ^ 2), when its type has a handler and the
   trigger is one the cell's triggers listen for (their masks' bits 3 to 7, with 20h, 40h, 80h); then the trigger
   cleared and the view to draw again. Its answer is the handler's, 0 when none ran */
u8 r_wall(s16 cell, u8 slot)
{
    u8 k, h, r;

    slot ^= 2;
    k = MAZE(cell, slot);
    h = r_ib(WT + k);
    if (h == 0 || (r_wtrig & (u8)(((r_cell_mask(cell) & 0xF8) >> 3) | 0xE0)) == 0 || (s8)h < 1) {
        return 0;
    }
    r = 0;
    if (h == 1) {
        if (clicked(k)) {
            r_toggle_door(cell, (s8)slot);
            r_play(6);
            r = 1;
        } else {
            r = unpry(cell, slot);
        }
    } else if (h >= 2 && h <= 4) {
        if (clicked(k)) {
            if (h != 2) {
                MAZE(cell, slot) += h == 3 ? 1 : 0xFF;
                *K_VIEWDIRTY = 1;
            }
            r_script(cell, r_wtrig);
            r = 1;
        }
    } else if (h == 5) {
        r = force(cell, slot);
    } else if (h == 6) {
        r = unpry(cell, slot);
    } else if (h == 10) {
        r = niche(cell, k);
    }
    r_wtrig = 0;
    *K_VIEWDIRTY = 1;
    return r;
}

/* ClickWallAhead (122E:0933): a press on the view (list 1b's first node, kind 18: src/kern/ptr.asm): the wall ahead's
   handler; when it answers 0, the press goes on to the nodes after it that hold the point, as DispatchNodeEvent
   walks them: the floor's four (ClickFloorItem, which ends it), then ThrowMouseItem's two */
static const u8 floor_box[4][4] = {{0, 102, 88, 18}, {89, 102, 88, 18}, {0, 72, 88, 29}, {89, 72, 88, 29}};
static const u8 throw_box[2][4] = {{0, 8, 88, 48}, {88, 8, 88, 48}};

/* ThrowMouseItem (0ACD:0494): the item on the pointer thrown by gInventoryMember from the party's cell, from the
   quarter gViewToCellPos[slot + gPartyDir * 4], heading the party's way (AddDDEffect); thrown, the pointer empty and
   the view drawn again (after the host's second play: the press on the view's upper half did nothing) */
static void throw_item(u8 slot)
{
    s16 item;
    u8 dir;

    item = r_get_item();
    if (item == 0) {
        return;
    }
    dir = (u8)(*K_DIR & 3);
    if (r_add_flight((s8)*K_SEL, item, r_party_cell, g_w_view_to_cell[slot + dir * 4], (s8)dir,
                     G->items[item].type)) {
        r_set_mouse_item(0);
        *K_VIEWDIRTY = 1;
    }
}

void r_click_view(u8 button)
{
    u8 i;

    (void)button;
#ifndef RULES_HOST
    r_wclick_x = r_wmouse_x = (s16)*K_PX;
    r_wclick_y = r_wmouse_y = (s16)*K_PY;
#endif
    r_wtrig = 0x40;
    if (r_wall(r_step_cell(r_party_cell, (u8)(*K_DIR & 3)), (u8)(*K_DIR & 3)) != 0) {
        return;
    }
    for (i = 0; i < 4; i++) {
        if (r_wclick_x >= floor_box[i][0] && r_wclick_x < floor_box[i][0] + floor_box[i][2]
            && r_wclick_y >= floor_box[i][1] && r_wclick_y < floor_box[i][1] + floor_box[i][3]) {
            r_click_floor(i);
            return;
        }
    }
    for (i = 0; i < 2; i++) {
        if (r_wclick_x >= throw_box[i][0] && r_wclick_x < throw_box[i][0] + throw_box[i][2]
            && r_wclick_y >= throw_box[i][1] && r_wclick_y < throw_box[i][1] + throw_box[i][3]) {
            throw_item(i);
            return;
        }
    }
}

/* ActivateWallAhead (0ACD:08E7): the wall ahead's handler with the trigger FFh (no rectangle tested), then gInventoryMember's
   armour class. The PC's key for it (34h) works with the mouse off; the CoCo's SPACE is it always */
void r_activate_wall(void)
{
#ifndef RULES_HOST
    r_wclick_x = r_wmouse_x = (s16)*K_PX;
    r_wclick_y = r_wmouse_y = (s16)*K_PY;
#endif
    r_wtrig = 0xFF;
    r_wall(r_step_cell(r_party_cell, (u8)(*K_DIR & 3)), (u8)(*K_DIR & 3));
    r_armour_class((u8)*K_SEL);
}
