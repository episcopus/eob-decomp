/* select.c: SelectPartyMember (ovl1:0416), the camp's member picker (step N5g, bank 5 since N5h; src/rules/camp.c has the rest
   of the camp's screens) */
#include "rules.h"

#define SHOWN 0

static void redraw(s8 who)
{
    if (who >= 0 && who < 6) {
        r_redraw((u8)who);
        k_blocks();
    }
}

/* SelectPartyMember (ovl1:0416): the member for message 17h (memorize: class bit 2, a mage), 1Ah (pray: bit 4, a
   cleric or a paladin), 31h (scribe) or 35h (drop: any member); -1 for none. The members who cannot be picked are
   marked (gDisabledMemberIcon over their names), one candidate is taken at once, else menu 3: a press on a candidate's
   block (keys 8013h to 8018h) or Exit (8012h). The frame (DrawRowList) is on the highlighted member, none while the
   mouse is on. QUIRK ovl1:07E4: after the loop RedrawMember(cur) with cur -1 (the mouse on): nothing drawn here */
s8 r_select_member(u8 message)
{
    s8 avail[6], sel, cur, slot;
    u8 mode, count, i;
    s16 key;
    struct CharRec *rec;

    mode = message == 0x1A ? 4 : 2;
    r_marked = 0;
    count = 0;
    sel = -1;
    for (i = 0; i < 6; i++) {
        rec = &G->chars[i];
        avail[i] = -1;
        if (((rec->status & 1) && rec->hp > 0 && rec->food != 0 && (mode & (u8)g_cbits[(u8)rec->classIndex]))
            || (message == 0x35 && (rec->status & 1))) {
            avail[i] = 0;
            count++;
            sel = (s8)i;
        }
    }
    if (count == 0) {
        r_box(message == 0x1A ? 0x1B : (message == 0x17 ? 0x1C : (message == 0x31 ? 0x34 : 0)));
        return -1;
    }
    for (i = 0; i < 6; i++) {
        if (avail[i] == -1 && r_member_is((s8)i, 1)) {
            c_disable(i);
            r_marked = 1;
        }
    }
    if (count == 1) {
        slot = r_class_slot(4, G->chars[(u8)sel].classIndex);
        if (slot != -1 && G->chars[(u8)sel].levels[(u8)slot] <= 8) {
            r_box(0x18);
            return -1;
        }
        return sel;
    }
    r_build(3, message);
    sel = -2;
    for (cur = 0; cur < 6; cur++) {
        if (!avail[(u8)cur]) {
            break;
        }
    }
    if (!r_mouse_off) {
        cur = -1;
    }
    while (sel == -2) {
        key = r_key(3);
        r_row_list(cur);
        if (key == 0x12 || key == 0x1F || key == 0x5C || key == 0x60) {
            r_row_list(-1);
            redraw(cur);
            do {
                cur--;
                if (cur < 0) {
                    cur = 5;
                }
            } while (avail[(u8)cur]);
        } else if (key == 0x20 || key == 0x2E || key == 0x62 || key == 0x66) {
            r_row_list(-1);
            redraw(cur);
            do {
                cur++;
                if (cur >= 6) {
                    cur = 0;
                }
            } while (avail[(u8)cur]);
        } else if (key == 0x6E || key == (s16)0x8012) {
            c_node(17, 7, SHOWN);
            k_wait(5);
            c_node(17, 1, SHOWN);
            sel = -1;
        } else if (key >= (s16)0x8013 && key <= (s16)0x8018) {
            sel = (s8)(key - (s16)0x8013);
            if (avail[(u8)sel] != 0) {
                sel = -2;
            }
        } else if (key == 0x2B || key == 0x61) {
            if (cur >= 0) {
                sel = cur;
            }
        }
    }
    r_row_list(-1);
    if (cur != 0) {
        redraw(cur);
    }
    if (sel != -1 && message != 0x35) {
        if (mode == 4) {
            slot = r_class_slot(4, G->chars[(u8)sel].classIndex);
            if (slot != -1 && G->chars[(u8)sel].levels[(u8)slot] <= 8) {
                r_box(0x18);
                sel = -1;
            }
        }
        if (mode == 2) {
            if (r_find_carried((u8)sel, 0x1D, -1) == -1) {
                r_box(0x19);
                sel = -1;
            }
        }
    }
    return sel;
}

/* DropCharacter (ovl1:0000): a member (SelectPartyMember's pick, -1 none) dropped; one of the front four has the
   reserve's record (5's, else 4's) moved into its place; the reserve's block left empty (the PC paints it 0Ch, then
   RunCampMenu reloads PLAYFLD under the blocks: the blocks drawn again here, step N7c the emptied one's picture); the
   first member selected (SelectCharacter(0)); the effects rearmed */
void r_drop(s8 who)
{
    u8 *a, *b;
    u8 slot, t;
    u16 k;

    if (who < 0 || !r_member_is(who, 1)) {
        return;
    }
    r_remove_member((u8)who);
    slot = (u8)who;
    if (who < 4) {
        slot = r_member_is(5, 1) ? 5 : 4;
        a = (u8 *)&G->chars[slot];              /* SwapBlocks (through gScratchBuf) */
        b = (u8 *)&G->chars[(u8)who];
        for (k = 0; k < sizeof(struct CharRec); k++) {
            t = a[k];
            a[k] = b[k];
            b[k] = t;
        }
    }
    k_member(slot);
    k_member((u8)who);
    if (*K_SEL != 0) {                          /* SelectCharacter(0) (0D1C:003F); BuildList1's nodes are the */
        t = *K_SEL;                             /* kernel's, the same for any party */
        *K_SEL = 0;
        k_member(t);
        k_member(0);
    }
    r_rearm();
}
