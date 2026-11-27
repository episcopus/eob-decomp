/* spellui.c: the spell panel (step N5f, bank 2): OpenSpellPanel (0EF3:21E0), what DrawSpellPanel (0EF3:2295) shows
   (posted to the kernel, which draws it: src/kern/menu.asm spanel), SelectSpellLevel (0EF3:25BD), HandleSpellList
   (0EF3:2929) and RedrawPartyPanel (0EF3:2541). The panel's nodes and the target's prompt's are the kernel's
   (K_SMODE: 1 the panel's fourteen, list 1a's, before list 1b's; 5 list 5, the portraits and ABORT) */
#include "rules.h"

u8 r_sp_open;                                   /* gFlag: the panel up */

static const u8 s_abort[] = "ABORT SPELL";

/* the panel member's book (gSpellBookSlots): the mage's or the cleric's 30 slots */
static s8 *book(void)
{
    struct CharRec *rec;

    rec = &G->chars[(u8)r_panel_member];
    return r_cleric_mode ? rec->clericSpells : rec->mageSpells;
}

/* DrawSpellPanel's content: the level, the slot, then the seven rows (gNameTable's names, the spent nothing,
   ABORT SPELL), each 0-ended */
static void post(void)
{
    u8 buf[2 + 7 * 20];
    u8 i, at, n;
    s8 v;
    const u8 *s;

    buf[0] = (u8)r_sp_level;
    buf[1] = (u8)r_sp_slot;
    at = 2;
    for (i = 0; i < 7; i++) {
        s = 0;
        if (i < 6) {
            v = book()[r_sp_level * 6 + i];
            if (v >= 0) {
                s = r_spell_label((u8)(r_cleric_mode ? 26 + v : v));
            }
        } else {
            s = s_abort;
        }
        for (n = 0; s != 0 && s[n] != 0 && n < 18; n++) {
            buf[at++] = s[n];
        }
        buf[at++] = 0;
    }
    k_spell_panel(buf);
}

/* the first ready slot of the level (6: none) */
static void first_ready(void)
{
    r_sp_slot = 0;
    while (r_sp_slot < 6) {
        if (book()[r_sp_level * 6 + r_sp_slot] > 0) {
            break;
        }
        r_sp_slot++;
    }
}

/* OpenSpellPanel: a spell book (mage) or a holy symbol (cleric) used */
void r_open_spell_panel(u8 who, u8 flag)
{
    r_sp_level = 0;
    r_panel_member = (s8)who;
    r_cleric_mode = (s8)(flag == 1);
    first_ready();
    r_sp_open = 1;
    *K_SMODE = 1;
    post();
}

/* SelectSpellLevel: a level's tab */
void r_spell_level(u8 n)
{
    r_sp_level = (s8)n;
    first_ready();
    post();
}

/* HandleSpellList: key 6 steps the highlight through the ready slots (back with the left button: gLeftButtonMode
   bits 0 and 7; QUIRK 0EF3:2969, `found` uninitialised when none is ready: here none found returns); 0 to 5 a slot,
   7 ABORT: a ready slot's spell cast (its number, plus 25 for a cleric's) */
void r_spell_list(u8 key, u8 button)
{
    u8 i, found;
    s8 step, value;

    if (key == 6) {
        found = 0;
        for (i = 0; i < 6; i++) {
            if (book()[r_sp_level * 6 + i] > 0) {
                found = 1;
                break;
            }
        }
        if (found == 0) {
            return;
        }
        step = (button & 1) ? -1 : 1;
        do {
            r_sp_slot += step;
            if (r_sp_slot < 0) {
                r_sp_slot = 6;
            } else if (r_sp_slot > 6) {
                r_sp_slot = 0;
            }
            if (book()[r_sp_level * 6 + r_sp_slot] > 0) {
                break;
            }
        } while (r_sp_slot != 6);
        post();
        return;
    }
    if ((key < 6 && book()[r_sp_level * 6 + key] > 0) || key == 7) {
        if (key < 6) {
            r_sp_slot = (s8)key;
        }
        if (r_sp_slot < 6) {
            post();
            value = book()[r_sp_level * 6 + r_sp_slot];
            r_cast_spell((s16)(value + (r_cleric_mode == 1 ? 0x19 : 0)), 0);
        } else {
            r_spell_close();
        }
    }
}

/* RedrawPartyPanel: the panel gone, the area under it as it was (the kernel's), the nodes of the panel mode */
void r_spell_close(void)
{
    r_sp_open = 0;
    *K_SMODE = 0;
    k_spell_unpanel();
}
