/* sync.c: what the kernel shows, from the game state (step N5b, bank 1). The kernel draws the party blocks, the
   inventory and the character information from tables of its own (src/kern/ui.asm PARTY, src/kern/inv.inc INV and
   INFO), so that a redraw never maps the rules; the rules fill them from the state (state.h) when it changes, as the
   decomp's RedrawMember (1547:0991) reads gChars when it draws. Until N5b the baker filled them from the PC's save
   (tools/nui.py member_record, inventory_record, info_record: the same fields, which these follow byte for byte). */
#include "rules.h"

#define NO_ITEM 0xFF

/* a 32-bit value to the kernel's table, big-endian (the 6809's order, which the host build writes too) */
static void put32(u8 *p, u32 v)
{
    p[0] = (u8)(v >> 24);
    p[1] = (u8)(v >> 16);
    p[2] = (u8)(v >> 8);
    p[3] = (u8)v;
}

static u8 icon(s16 item)
{
    if (item == 0) {
        return NO_ITEM;
    }
    return (u8)G->items[item].icon;
}

/* a member's record in the party table (P_ fields): status, the name (10 letters at most, 0-ended), hit points,
   m1E, the last damage and actions, the hands' icons, CanUseHand for each hand, effectFlags' low word, mDF, mE0, the
   portrait's entry (step N7c3: its place's storage, its face read in by faces.c); all 0 for a slot
   with no character. The member's block asked for (uimask: src/kern/n1.asm hand draws it after the rules' call) */
void k_member(u8 who)
{
    struct CharRec *rec;
    u8 *p;
    u8 k;

    rec = &G->chars[who];
    p = K_PARTY + (u16)who * 32;
    for (k = 0; k < 32; k++) {
        p[k] = 0;
    }
    if (rec->status & 1) {
        p[K_P_STATUS] = rec->status;
        for (k = 0; k < 10 && rec->name[k] != 0; k++) {
            p[K_P_NAME + k] = (u8)rec->name[k];
        }
        p[K_P_HP] = (u8)rec->hp;
        p[K_P_MAXHP] = (u8)rec->maxHp;
        p[K_P_M1E] = (u8)rec->m1E;
        p[K_P_DMG] = (u8)rec->lastDamage;
        p[K_P_ACT] = (u8)rec->lastAction[0];
        p[K_P_ACT + 1] = (u8)rec->lastAction[1];
        p[K_P_ICON] = icon(rec->items[0]);
        p[K_P_ICON + 1] = icon(rec->items[1]);
        p[K_P_CANUSE] = r_can_use_hand(who, 0) != 0;
        p[K_P_CANUSE + 1] = r_can_use_hand(who, 1) != 0;
        p[K_P_EFF] = (u8)((u32)rec->effectFlags >> 8);
        p[K_P_EFF + 1] = (u8)rec->effectFlags;
        p[K_P_MDF] = (u8)rec->mDF;
        p[K_P_ME0] = (u8)rec->mE0;
        p[K_P_PORT] = who;                      /* (step N7c3) its place's storage: its face read in if another's */
    }
    r_member_art(who);                          /* (and an emptied place's play screen: faces.c) */
    *K_UIMASK |= (u8)(1 << who);
}

/* a member's inventory (I_ fields): the 27 places' icons, the food, the quiver's count (ScanListItem of the quiver,
   place 16, every item: 0BD2:0385 as RedrawMember case 1 calls it). For the inventory's member (gInventoryMember),
   the right part asked for (uimask bit 7: drawn again while the inventory or the information is up, as RedrawMember
   draws it then only for that member) */
void k_inv(u8 who)
{
    struct CharRec *rec;
    u8 *p;
    u8 k;

    rec = &G->chars[who];
    p = K_INV + (u16)who * 32;
    for (k = 0; k < 32; k++) {
        p[k] = 0;
    }
    if (rec->status & 1) {
        for (k = 0; k < 27; k++) {
            p[k] = icon(rec->items[k]);
        }
        p[K_I_FOOD] = rec->food;
        p[K_I_QUIV] = (u8)r_scan_list(rec->items[16], -1, -1, 1);
    }
    if (who == *K_SEL) {
        *K_IOLD = 0xFF;                         /* (the whole right part, not the cursor alone: r_cur_row) */
        *K_UIMASK |= 0x80;
    }
}

/* RedrawMember (1547:0991): what the member's block, inventory and information show, from the state; the block
   asked for, and the right part for the inventory's member (k_member, k_inv) */
void r_redraw(u8 who)
{
    k_member(who);
    k_inv(who);
    k_info(who);
}

/* a member's character information (INFO): the six stats, the strength's percentile, the armour class, the race,
   the class, the alignment, the three levels, the three experiences (big-endian) */
void k_info(u8 who)
{
    struct CharRec *rec;
    u8 *p;
    u8 k;

    rec = &G->chars[who];
    p = K_INFO + (u16)who * 26;
    for (k = 0; k < 26; k++) {
        p[k] = 0;
    }
    if (rec->status & 1) {
        p[0] = (u8)rec->strength;
        p[1] = (u8)rec->intelligence;
        p[2] = (u8)rec->wisdom;
        p[3] = (u8)rec->dexterity;
        p[4] = (u8)rec->constitution;
        p[5] = (u8)rec->charisma;
        p[6] = (u8)rec->strengthPct;
        p[7] = (u8)rec->armorClass;
        p[8] = (u8)rec->race;
        p[9] = (u8)rec->classIndex;
        p[10] = (u8)rec->alignment;
        for (k = 0; k < 3; k++) {
            p[11 + k] = (u8)rec->levels[k];
            put32(p + 14 + 4 * k, rec->experience[k]);
        }
    }
}

/* the kernel's tables from the state, all of them (at boot, after the save is read; src/kern/n1.asm): each
   member's three records, the blocks drawn again as at a level change (uidirty 2), then the party's flags: the spell flags' low byte, the bar graphs (option 2), the member
   being moved (gMovingMember, none: InitGameTables sets 0FFh), the tunes (bit 0) and the sounds (bit 1) */
void r_sync(void)
{
    u8 who;
    u8 *p;

    for (who = 0; who < 6; who++) {
        k_member(who);
        k_inv(who);
        k_info(who);
    }
    *K_UIDIRTY = 2;
    p = K_PARTY + 192;
    p[0] = (u8)G->hdr.spellFlags;
    p[1] = G->options[2];
    p[2] = 0xFF;
    p[3] = (G->options[0] != 0 ? 1 : 0) | (G->options[1] != 0 ? 2 : 0);
}
