/* campc.c: the camp's screens' helpers in the common bank (step N5g), which every bank calls: the input the screens
   read (r_key, r_readkey, r_wait1: the CoCo's; the host build's are the PC's recorded calls), FindCarriedSlot
   (0D1C:00F1), IsWearingRing (0D1C:0163), SortSpellSlots (0EF3:000E), DrawRowList (0D1C:0454); and their tables
   (gcampc.c). The screens themselves: camp.c */
#include "rules.h"

u8 r_marked;                                    /* gMembersMarkedDisabled (ds:FD98) */
u8 r_mouse_off;                                 /* gMouseDisabled (ds:814A) */
s16 r_cx, r_cy;                                 /* gCursorX, gCursorY */

#ifndef RULES_HOST
/* DispatchKeyWait(list) on menu 3, 4 or 5's list: a frame, the pointer moved; a left press on one of the menu's nodes
   (DispatchNodeEvent's box: x to x + w - 1) is 8000h and the node's key, its button's index plus one; (step N5b7) so
   is a key that a node of the menu has as its key word, and any other key is itself. Buttons 17 to
   23 are menu 3's, 24 to 31 menu 4's, 32 and 33 menu 5's, (step N7b) 34 and 35 menu 6's (g_bx's 0 to 18) */
s16 r_key(u8 menu)
{
    u8 p, k, first, last;
    u16 key;

    p = c_input(1);
    r_cx = (s16)*K_PX;
    r_cy = (s16)*K_PY;
    first = menu == 3 ? 0 : (menu == 4 ? 7 : (menu == 5 ? 15 : 17));
    last = menu == 3 ? 7 : (menu == 4 ? 15 : (menu == 5 ? 17 : 19));
    key = *K_KEY;                               /* (step N5b7) a key (src/kern/inv.asm pkey): a node whose key word */
    if (key != 0) {                             /* (+06, or +08 its 100h more) is it, else the key itself */
        *K_KEY = 0;
        for (k = first; k < last; k++) {
            if (g_bk[k] == (u8)key) {
                return (s16)(0x8000u | (u16)(k + 18));
            }
        }
        return (s16)key;
    }
    if (p != 1) {
        return 0;
    }
    for (k = first; k < last; k++) {
        if (g_bx[k] <= r_cx && r_cx < g_bx[k] + g_bw[k] && (s16)g_by[k] <= r_cy && r_cy < (s16)g_by[k] + g_bh[k]) {
            return (s16)(0x8000u | (u16)(k + 18));
        }
    }
    return 0;
}

/* ReadKey: a press waits (taken); the pointer moved once a frame meanwhile */
u8 r_readkey(void)
{
    if (c_input(0) != 0) {
        return 1;
    }
    if (*K_KEY != 0) {                          /* (step N5b7) or a key */
        *K_KEY = 0;
        return 1;
    }
    return 0;
}

/* WaitFrames(1): a frame, the pointer moved, a press kept for the next ReadKey */
void r_wait1(void)
{
    c_input(2);
}
#endif

/* FindCarriedSlot (0D1C:00F1): the first of the 27 places holding an item of `type` and `value` (-1 any), or -1 */
s8 r_find_carried(u8 who, s8 type, s8 value)
{
    u8 i;
    s16 item;

    for (i = 0; i < 27; i++) {
        item = G->chars[who].items[i];
        if (item != 0) {
            if (G->items[item].type == type || type == -1) {
                if (G->items[item].value == value || value == -1) {
                    return (s8)i;
                }
            }
        }
    }
    return -1;
}

/* IsWearingRing (0D1C:0163): a ring (type 2Fh) of `value` in place 25 or 26 */
u8 r_wearing(u8 who, s8 value)
{
    u8 i;
    s16 item;

    for (i = 25; i <= 26; i++) {
        item = G->chars[who].items[i];
        if (item == 0) {
            continue;
        }
        if (G->items[item].type == 0x2F && G->items[item].value == value) {
            return 1;
        }
    }
    return 0;
}

/* SortSpellSlots (0EF3:000E): the ten rows of six from the mage's slots (the cleric's are the last five) each bubble
   sorted: the ready spells first, then the spent (a negative), then the empty */
static s16 weight(s8 v)
{
    if (v == 0) {
        return 0x50;
    }
    if (v < 0) {
        return (s16)(-v + 0x28);
    }
    return v;
}

void r_sort_spells(u8 who)
{
    s8 *row, t;
    u8 i, j, swapped;

    row = G->chars[who].mageSpells;
    for (i = 0; i < 10; i++) {
        do {
            swapped = 0;
            for (j = 0; j < 5; j++) {
                if (weight(row[j]) > weight(row[j + 1])) {
                    t = row[j];
                    row[j] = row[j + 1];
                    row[j + 1] = t;
                    swapped = 1;
                }
            }
        } while (swapped);
        row += 6;
    }
}

/* DrawRowList (0D1C:0454): the frame round member `index`'s block (gSelectFrameRects), its colours stepping each tick
   (gSelectFrameColours, to the first 0); another index rubs the old frame out in 0Ch first. gSelectFrameIndex is kept
   plus one (bss starts 0: none); gTicks from the frames (kern.c r_clock's rate) */
static s8 f_index;
static u8 f_step;
static u16 f_tick;

static u16 ticks(void)
{
    return (u16)(((u32)*K_FRAMES * 19913u) >> 16);
}

static void box(u8 colour)
{
    const s16 *r;

    r = g_frame + (u8)(f_index - 1) * 4;
    c_box(colour, r[0], r[1], r[2], r[3]);
}

void r_row_list(s8 index)
{
    if (f_index != index + 1) {
        if (f_index != 0) {
            box(0x0C);
        }
        f_step = 0;
        f_index = (s8)(index + 1);
        f_tick = ticks();
    } else if (f_index != 0) {
        if ((s16)(ticks() - f_tick) > 0) {
            if (g_frame_col[f_step] == 0) {
                f_step = 0;
            }
            box((u8)g_frame_col[f_step]);
            f_step++;
            f_tick = (u16)(ticks() + 1);
        }
    }
}

