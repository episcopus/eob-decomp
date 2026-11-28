/* floor.c: the items on the floor (step N5b6, bank 3). The current level's cells keep their items in the circular
   lists of the item records (InsertListItem, RemoveListItem: inv.c); a cell's list starts at its head, which the PC
   keeps in its maze (gMazeItems) and the rules here (r_heads). RebuildItemList (ovl3:0951) makes the lists when a
   level is entered; ClickFloorItem (0ACD:0644) takes an item from the floor or puts the carried one there. The view
   draws a cell's items as DrawSlotItems (ovl4:0AD0) walks its list: the kernel's draw reads lists the rules write
   in its window (I_LISTS, I_CELLS: r_post), each item's place, its jitter and its picture's sizes (I_PICS). */
#include "rules.h"

s16 r_heads[1024];
static u8 buf[POST_SIZE];

/* the lists of the current level's cells for the kernel's draw (src/kern/n1.asm kitems copies them into the window
   and loads the pictures the level's pack does not hold): for each cell with items, its number, the count, then each
   item in DrawSlotItems' order (from the head's previous item, by nextLink) as its cell position, its jitter
   (gItemJitter by the item's number: x twice it), and its picture's entry in I_PICS (gIconPictureIndex of its icon);
   the cell 0FFFFh ends them. A level with more items than I_LISTS holds draws the first only (the PC has no limit;
   no level of the game comes near it) */
void r_post(void)
{
    u16 cell, at, room, n;
    s16 head, item;
    u8 first, *count;
    struct ItemRecord *rec;

    at = 0;
    room = I_LISTS_SIZE;
    for (cell = 0; cell < 1024; cell++) {
        head = r_heads[cell];
        if (head == 0 || room < 6 || at + 8 > POST_SIZE) {
            continue;
        }
        buf[at] = (u8)(cell >> 8);
        buf[at + 1] = (u8)cell;
        count = &buf[at + 2];
        *count = 0;
        at += 3;
        room -= 1;
        item = G->items[head].prevLink;
        head = item;
        first = 1;
        while ((item != head || first) && room >= 5 && at + 8 <= POST_SIZE) {
            rec = &G->items[item];
            n = I_PICS + (u16)(u8)g_icon_pic[(u8)rec->icon] * 20;
            buf[at] = (u8)rec->cellPos;
            buf[at + 1] = (u8)(g_jitter[item & 7] * 2);
            buf[at + 2] = (u8)g_jitter[(item >> 1) & 7];
            buf[at + 3] = (u8)(n >> 8);
            buf[at + 4] = (u8)n;
            at += 5;
            room -= 5;
            (*count)++;
            first = 0;
            item = rec->nextLink;
        }
    }
    buf[at] = 0xFF;
    buf[at + 1] = 0xFF;
    k_items(buf);
}

/* the map screen entered on level `n` (the stairs, the kernel's N and P keys, a saved game read): gCurLevel, the
   cells' lists made again from the item records (RebuildItemList: each item of the level on a cell, in item order),
   and the view's lists */
void r_level(u8 n)
{
    u16 k;
    struct ItemRecord *rec;

    G->hdr.curLevel = n;
    *K_CLK |= 2;                                /* the load's time not the game's (LoadLevel stops the clock) */
    r_party_cell = (s16)*K_CELL;
    r_mlevel(n, r_mons_saved);                  /* its monsters (step N5d) */
    r_mons_saved = 0;
    r_script_level();                           /* its timer and triggers (step N6) */
    for (k = 0; k < 1024; k++) {
        r_heads[k] = 0;
    }
    for (k = 0; k < 500; k++) {
        rec = &G->items[k];
        if (rec->level == (s8)n && rec->key > 0) {
            r_insert_list(&r_heads[rec->key & 1023], rec->key, (s16)k, rec->cellPos);
        }
    }
    r_post();
    *K_VIEWDIRTY = 0;                           /* (the kernel draws the level's first view after this) */
}

/* ClickFloorItem (0ACD:0644): a press on the floor (list 1b's four floor nodes: 0 and 1 the party's cell, 2 and 3
   the cell ahead, when its side facing the party lets the hand through: gWallTypeFlags bits 0, 1 or 3). The place in
   the cell by the facing (slotKind). With nothing carried, the place's first item taken (RemoveListItem) and
   carried; else the carried item put there, first in the cell's list (InsertListItem). The cell's script runs
   either way (RunCellScript with 8 or 4, step N6); the view drawn again (gViewDirty) */
static const s8 step_offset[4] = {-32, 1, 32, -1};
static const s8 slot_kind[4][4] = {
    {0, 1, 2, 3},
    {1, 3, 0, 2},
    {3, 2, 1, 0},
    {2, 0, 3, 1},
};

void r_click_floor(u8 slot)
{
    u16 cell;
    u8 dir;
    s16 removed, held;

    dir = *K_DIR & 3;
    cell = *K_CELL;
    if (slot >= 2) {
        cell = (u16)(cell + step_offset[dir]) & 1023;
        if (!(K_FLAGS[K_MAZE[cell * 4 + ((dir + 2) & 3)]] & 0x0B)) {
            return;
        }
    }
    slot = (u8)slot_kind[dir][slot & 3];
    held = r_get_item();
    if (held == 0) {
        removed = r_remove_list(&r_heads[cell], (s8)slot, -1);
        if (removed) {
            r_script((s16)cell, 8);             /* (step N6) the cell's script: an item taken */
            r_set_mouse_item(removed);
            *K_VIEWDIRTY = 1;
            r_post();
        }
    } else {
        r_insert_list(&r_heads[cell], (s16)cell, held, (s8)slot);
        r_script((s16)cell, 4);                 /* (step N6) an item put down */
        r_set_mouse_item(0);
        *K_VIEWDIRTY = 1;
        r_post();
    }
}

/* (step N6) an icon's floor picture (gIconPictures) for another bank's rules (src/rules/script.c's MoveCarriedItem) */
s8 r_icon_pic(u8 icon)
{
    return g_icon_pic[icon];
}
