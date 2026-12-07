/* party.c: the party's members (step N5a, the first of N5b's rules; bank 1). MemberIs (0D1C:0670, src/E0D1C.C) and
   HealCharacter (0DE8:0ADB, src/E0DE8.C), on the game state (state.h). */
#include "rules.h"

/* a member outside the party. The game asks MemberIs of -1 (no member chosen) and of 6 (RunRecordAttack's and
   DamageTargetCell's MemberIs(6, 1), whitepaper section 7), and the decomp reads the bytes where that record would
   be: for -1 its status is the low byte of gScriptStack's word 37 (ds:F48E) and its hit points that of word 50
   (ds:F4A8); for 6 its status is the high byte of gLevelTimerSteps (ds:FB33), its hit points gWallPlaneTableB[0]
   (ds:FB4D). r_stray gives the byte (field +01 or +1B) of the variable the rules keep for it. The host build's is
   level D's (the port's bytes); here none of them is kept before N6 (the scripts' stack, the level's timer), so
   every one reads 0, as the stack's deep words and the timer below 256 steps do in the game */
#ifndef RULES_HOST
u8 r_stray(s8 who, u8 field)
{
    (void)who;
    (void)field;
    return 0;
}
#endif

/* MemberIs: 1 when every condition the mask asks for holds: 1 alive, 2 above -10 hit points, 4 above 0, 8 not
   paralysed, 16 not poisoned */
u8 r_member_is(s8 who, u8 mask)
{
    u8 status, result;
    s8 hp;

    result = 1;
    if (who >= 0 && who < 6) {
        status = G->chars[who].status;
        hp = G->chars[who].hp;
    } else {
        status = r_stray(who, 0x01);
        hp = (s8)r_stray(who, 0x1B);
    }
    if (mask & 1) {
        result &= status & 1;
    }
    if (mask & 2) {
        result &= hp > -10;
    }
    if (mask & 4) {
        result &= hp > 0;
    }
    if (mask & 8) {
        result &= (status & 4) == 0;
    }
    if (mask & 16) {
        result &= (status & 2) == 0;
    }
    return result;
}

/* HealCharacter: `amount` hit points to a living member above -10, no more than the maximum; the hit points and
   the block drawn again (DrawMemberHp, RedrawMember: the kernel's, k_member) */
void r_heal(u8 who, s16 amount)
{
    struct CharRec *rec;

    if (!r_member_is((s8)who, 3)) {
        return;
    }
    rec = &G->chars[who];
    if (rec->hp + amount > rec->maxHp) {
        rec->hp = rec->maxHp;
    } else {
        rec->hp = (s8)(rec->hp + amount);
    }
    k_member(who);
}

/* ---- the carried item (step N5b2) */

u8 r_textwin;

/* GetCurrentItem (0D1C:02DC) and SetCurrentItem (0D1C:0304): the item on the pointer, gMouseItem (the header's
   mouseItem). With the mouse off (gMouseDisabled, step N9b) they are the place under the keyboard's cursor instead,
   gInventoryMember's gCursorSlot, drawn again when set (RedrawMember, or DrawItemRow on the inventory) */
s16 r_get_item(void)
{
    if (r_mouse_off) {
        return G->chars[*K_SEL].items[*K_ICUR];
    }
    return G->hdr.mouseItem;
}

void r_set_item(s16 n)
{
    if (r_mouse_off) {
        G->chars[*K_SEL].items[*K_ICUR] = n;
        r_redraw(*K_SEL);
    } else {
        G->hdr.mouseItem = n;
    }
}

static const char s_taken[] = " taken.\r";

/* SetMouseItem (07A9:010C): `item` on the pointer, its name and " taken." printed when the text window is the
   message window, the pointer its icon (hot spot (8, 8)), or the arrow when nothing is carried (k_pointer). Not
   here: an item whose flags have bit 7 while the party's spell flags have bit 0 (Detect Magic) is shown in its
   remapped colours (gItemRemapTable, TranslateImage) on the PC: N5f, with the spells */
void r_set_mouse_item(s16 item)
{
    char buf[64];
    s8 icon;

    r_set_item(item);
    icon = 0;
    if (item != 0) {
        if (r_textwin == 7) {
            r_item_name(item, g_item_types[(u8)G->items[item].type][14] & 0x7F, buf);
            k_msg(buf);
            k_msg(s_taken);
        }
        icon = G->items[item].icon;
    }
    if (!r_mouse_off) {                         /* (with the mouse off the pointer's shape stays) */
        k_pointer(icon > 0 ? (u8)icon : 0);
    }
}
