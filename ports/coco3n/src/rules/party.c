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

/* the check of scripts/n1.sh (H_RUL 128, lua/n1.lua): the party from the kernel's table (each member's status,
   name and maximum hit points), each member wounded by 2d6 and given a potion of healing (UseItem's case 2,
   src/E0BD2.C: HealCharacter(who, RollDice(2, 4, 2))); the six members' hit points into out, and a message of
   the first member's (k_msg); the random state's high word returned. The host build does the same. */
static const char s_has[] = " has ";
static const char s_of[] = " of ";
static const char s_hp[] = " hit points.\r";

static u8 put(char *d, const char *s)
{
    u8 n;

    n = 0;
    while (s[n] != 0) {
        d[n] = s[n];
        n++;
    }
    return n;
}

u16 r_ptest(u16 *out)
{
    struct CharRec *rec;
    const u8 *p;
    u8 who, k;
    char msg[40];

    for (who = 0; who < 6; who++) {
        rec = &G->chars[who];
        p = K_PARTY + (u16)who * 32;
        rec->status = p[K_P_STATUS];
        for (k = 0; k < 11; k++) {
            rec->name[k] = (char)p[K_P_NAME + k];
        }
        rec->maxHp = (s8)p[K_P_MAXHP];
        rec->hp = (s8)(rec->maxHp - r_roll(2, 6, 0));
        r_heal(who, r_roll(2, 4, 2));
        out[who] = (u16)(s16)rec->hp;
    }
    rec = &G->chars[0];
    k = 0;
    while (k < 10 && rec->name[k] != 0) {
        msg[k] = rec->name[k];
        k++;
    }
    k += put(msg + k, s_has);
    k += k_num(msg + k, rec->hp);
    k += put(msg + k, s_of);
    k += k_num(msg + k, rec->maxHp);
    k += put(msg + k, s_hp);
    msg[k] = 0;
    k_msg(msg);
    *K_UIDIRTY = 2;                             /* the blocks drawn again at the next view (src/kern/n1.asm blocks) */
    return (u16)(r_seed >> 16);
}

/* ---- the carried item (step N5b2) */

u8 r_textwin;

/* GetCurrentItem (0D1C:02DC) and SetCurrentItem (0D1C:0304): the item on the pointer, gMouseItem (the header's
   mouseItem). With the mouse off (gMouseDisabled) they are the place under the keyboard's cursor instead: N5b7 */
s16 r_get_item(void)
{
    return G->hdr.mouseItem;
}

void r_set_item(s16 n)
{
    G->hdr.mouseItem = n;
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
    k_pointer(icon > 0 ? (u8)icon : 0);
}

/* EnterMapScreen (0ACD:0F72) after a saved game is read (gGameLoadState nonzero): the kernel's tables from the
   state (r_sync), the carried item shown (SetMouseItem(gMouseItem): not yet in the message window, so no message),
   then the message window chosen (SetTextWindow(7)). And (step N5c) the clock: at 1 (so the effects due at 0 run at
   the first pass, as the PC's first pass after a load runs them: the food's first point among them), the effects'
   table as the PC's data has it, the members' timers from the save's ticks left (AdvanceCharTimers) */
void r_enter(void)
{
#ifndef RULES_HOST
    u16 b;
    u8 v;

    r_zero((u8 *)R_BSS_C, R_BSS_SIZE);         /* the rules' variables (step N5e: the kernel's boot no longer) */
    for (b = 0; b < 256; b++) {                 /* and spr's nibble-swap table: SWAP+128+b, b's pixels swapped */
        v = (u8)(b ^ 0x80);
        K_SWAP[b] = (u8)(((u16)v << 4) | (v >> 4));
    }
#endif
    *K_TICKS = 1;
    *K_CLK = 2;                                 /* (the kernel's RAM there is not cleared at boot) */
    *K_STEP = 0;
    r_clock();
    r_fx_init();
    r_advance_timers();
    r_sync();
    r_set_mouse_item(G->hdr.mouseItem);
    r_mons_saved = (u8)((G->hdr.savedLevels >> (G->hdr.curLevel - 1)) & 1);   /* LoadLevelState's (step N5d) */
    r_level(*K_LEVEL);                          /* (LoadLevel: the cells' lists, step N5b6; the monsters, N5d) */
    r_textwin = 7;
    *K_VIEWDIRTY = 0;                           /* (the kernel draws the first view next; its RAM is not cleared) */
}
