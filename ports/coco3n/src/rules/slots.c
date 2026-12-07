/* slots.c: the camp's spell screen (step N5g, bank 5), src/EOV1.C: SpellSlotScreen (ovl1:097A), Memorize Spells (a
   mage, from its spell book) and Pray for Spells (a cleric or a paladin), with BuildSpellSlots (ovl1:00DD),
   SpendSpellSlot (ovl1:025D) and DrawSpellRow (ovl1:0881). The globals are the PC's in its order (r_cs, rules.h), the
   tables eov1's as one (gslots.c g_stab, read past each table's end as the PC reads them). Drawn through the kernel
   (kern.c), the input through r_key (camp.c) */
#include "rules.h"

u8 r_cs[CS_SIZE];

#define SHOWN 0
#define HIDDEN 2
#define CS(k) ((s8 *)r_cs + (k))
#define LEVELS CS(CS_LEVELS)
#define LISTS CS(CS_LISTS)
#define TAKEN CS(CS_TAKEN)
#define PAIRS CS(CS_PAIRS)
#define COPIES CS(CS_PAIRS - 2)                 /* gSpellCopies[spell * 2]: spell's total */
#define T_MAGE_LV 0x00                          /* the tables in g_stab: gMageSpellLevels (ds:62AF) */
#define T_CLERIC_LV 0x1A                        /* gClericSpellLevels (ds:62C9) */
#define T_CLERIC 0x4F                           /* gClericSpellsPerLevel (ds:62FE) */
#define T_WISDOM 0x81                           /* gClericWisdomBonus (ds:6330) */
#define T_PALADIN 0xA9                          /* gPaladinSpellsPerLevel (ds:6358) */
#define T_MAGE 0xE5                             /* gMageSpellsPerLevel (ds:6394) */

void r_build(u8 menu, u8 message);

/* BuildSpellSlots: the five levels' lists of the spells `mask` offers (bit i, spell i + 1; a cleric's only at a level
   it is allowed any of), and the copies the member holds (its 30 slots: a positive one is ready, a negative one spent) */
static void build_slots(u8 who, const s8 *counts, s32 mask, u8 cleric)
{
    struct CharRec *rec;
    const s8 *lv;
    s8 *slots;
    s8 entry, slot;
    u8 i, n;
    u16 at;

    rec = &G->chars[who];
    r_zero(r_cs + CS_LISTS, 0x2D);
    r_zero(r_cs + CS_TAKEN, 0x0A);
    r_zero(r_cs + CS_PAIRS, 0x40);
    r_zero(r_cs + CS_LEVELS, 0x20);
    lv = g_stab + (cleric ? T_CLERIC_LV : T_MAGE_LV);
    for (n = 0; lv[n] != 0; n++) {
        LEVELS[n] = lv[n];                      /* strcpy */
    }
    slots = cleric ? rec->clericSpells : rec->mageSpells;
    for (i = 0; i < 30; i++) {
        entry = slots[i];
        if (entry != 0) {
            if (entry > 0) {
                at = (u16)(CS_PAIRS - 1 + (u16)entry * 2);  /* gSpellCopiesReady[entry * 2] */
                if (at < CS_SIZE) {
                    r_cs[at]++;
                }
            } else {
                entry = (s8)-entry;
            }
            entry--;
            at = (u16)(CS_PAIRS + (u16)(u8)entry * 2);
            if (at < CS_SIZE) {
                r_cs[at]++;
            }
            if ((u8)entry < 0x20) {
                r_cs[CS_TAKEN - 1 + (u8)LEVELS[(u8)entry]]++;     /* gSpellsTakenByLevel[level] */
            }
        }
    }
    for (i = 0; i < 0x20; i++) {
        if (mask & ((s32)1 << i)) {
            slot = (s8)(LEVELS[i] - 1);
            if (slot >= 0 && (!cleric || counts[(u8)slot])) {
                at = (u16)(CS_LISTS + (u8)slot * 9);
                r_cs[at]++;
                r_cs[at + r_cs[at]] = (u8)(i + 1);
            }
        }
    }
}

/* SpendSpellSlot: the member's 30 slots written again from the counters: each ready copy as the spell (its level's
   first free slot of six), each other copy as the spell negated, to be gained by resting (gNeedsRest). QUIRK
   ovl1:0401: a copy with no free slot at its level is dropped, its counters spent all the same */
static void spend_slots(u8 who, u8 cleric)
{
    struct CharRec *rec;
    s8 *slots, *pair, slot;
    s8 i;
    u8 k;

    rec = &G->chars[who];
    slots = cleric ? rec->clericSpells : rec->mageSpells;
    r_zero((u8 *)slots, 30);
    for (i = 0; i < 0x20; i++) {
        pair = PAIRS + (u8)i * 2;
        if (pair[0] < pair[1]) {
            pair[1] = pair[0];
        }
        if (pair[1] != 0) {
            pair[1]--;
            pair[0]--;
            slot = (s8)(LEVELS[(u8)i] - 1);
            for (k = 0; k < 6; k++) {
                if (slots[slot * 6 + k] == 0) {
                    slots[slot * 6 + k] = (s8)(i + 1);
                    break;
                }
            }
            i--;
        } else if (pair[0] != 0) {
            pair[0]--;
            slot = (s8)(LEVELS[(u8)i] - 1);
            r_cs[CS_REST] = 1;                  /* gNeedsRest */
            r_cs[CS_REST + 1] = 0;
            for (k = 0; k < 6; k++) {
                if (slots[slot * 6 + k] == 0) {
                    slots[slot * 6 + k] = (s8)-(i + 1);
                    break;
                }
            }
            i--;
        }
    }
}

/* DrawSpellRow: row `row` (y 50 + 9 row) "%-18s %1d", the spell's name (gMageSpellNames or gClericSpellNames, the
   names' 0 to 25 and 26 to 50) and its copies; plain (gDrawText) or with its shadow on the fill; 6 lit, else 0Fh. A
   row with no spell is blanked when not plain */
static void draw_row(u8 page, u8 spell, s8 row, u8 cleric, u8 plain, u8 lit)
{
    char buf[40];
    u8 n, y, colour;

    if (row < 0) {
        return;
    }
    y = (u8)(row * 9 + 0x32);
    colour = lit ? 6 : 0x0F;
    if (spell != 0) {
        r_spell_copy((u8)(cleric ? 26 + spell : spell), buf);
        for (n = 0; buf[n] != 0; n++) {
        }
        while (n < 18) {
            buf[n++] = ' ';
        }
        buf[n++] = ' ';
        k_num(buf + n, COPIES[(u8)spell * 2]);
        c_text(page, (u8)!plain, colour, plain ? 0 : CAMP_FILL, 8, y, (const u8 *)buf);
    } else if (!plain) {
        c_fill(page, CAMP_FILL, 6, y, 0xA8, (u8)(y + 8));
    }
}

/* the list's spell at row r of tab t (r -1: the list's count, as the PC reads it) */
#define AT(t, r) ((u8)LISTS[(u8)(t) * 9 + (r) + 1])

/* SpellSlotScreen: the member's allowance at each level (a cleric's by its level and wisdom, a paladin's, a mage's,
   levels 4 and 5 doubled with a ring of wizardry), the lists built, then menu 4 (Spells Available: Clear 24, Exit 25,
   the tabs 26 to 30, the list 31): the tab, the row lit (under the pointer), "%d of %d Remaining."; a press on the
   list takes a copy of the lit row's spell while the level has room, Clear gives the level's back, Exit leaves; then
   the slots written (SpendSpellSlot) */
void r_spell_screen(s8 who, u8 pray)
{
    s8 allowance[5], slot, level_row, wisdom, tab, sel_row, want_tab, want_row;
    s32 mask;
    u8 cleric, i, looping, redraw_line, redraw_rows, n;
    s16 key;
    struct CharRec *rec;
    char buf[32];

    if (who == -1) {
        return;
    }
    rec = &G->chars[(u8)who];
    for (i = 0; i < 5; i++) {
        allowance[i] = 0;
    }
    mask = 0;
    wisdom = (s8)(rec->wisdom - 12);
    if (wisdom < 0) {
        wisdom = 0;
    }
    if (pray) {
        slot = r_class_slot(2, rec->classIndex);
        if (slot != -1) {
            level_row = (s8)(rec->levels[(u8)slot] - 1);
            for (i = 0; i < 5; i++) {
                allowance[i] = g_stab[T_CLERIC + level_row * 5 + i];
                if (allowance[i] != 0) {
                    allowance[i] += g_stab[T_WISDOM + wisdom * 5 + i];
                }
            }
            mask = 0x7BFFFFL;
        } else {
            slot = r_class_slot(4, rec->classIndex);
            if (slot != -1) {
                level_row = rec->levels[(u8)slot];
                if (level_row < 0) {
                    level_row = 0;
                }
                for (i = 0; i < 5; i++) {
                    allowance[i] = g_stab[T_PALADIN + level_row * 5 + i];
                }
                mask = 0x800FF2L;
            }
        }
        cleric = 1;
    } else {
        slot = r_class_slot(1, rec->classIndex);
        if (slot != -1) {
            level_row = (s8)(rec->levels[(u8)slot] - 1);
            for (i = 0; i < 5; i++) {
                allowance[i] = g_stab[T_MAGE + level_row * 5 + i];
            }
            mask = rec->spellBook;
        }
        if (r_wearing((u8)who, 1)) {
            allowance[3] = (s8)(allowance[3] << 1);
            allowance[4] = (s8)(allowance[4] << 1);
        }
        cleric = 0;
    }
    build_slots((u8)who, allowance, mask, cleric);
    redraw_line = 1;
    redraw_rows = 0;
    tab = sel_row = -1;
    want_tab = want_row = 0;
    r_build(4, 0x25);
    looping = 1;
    while (looping) {
        r_row_list(who);
        if (want_tab < 0) {
            want_tab = 4;
        }
        if (want_tab > 4) {
            want_tab = 0;
        }
        if (tab != want_tab) {
            if (tab >= 0) {
                c_node((u8)(tab + 26), 1, SHOWN);
            }
            c_node((u8)(want_tab + 26), 3, SHOWN);
            want_row = 0;
            sel_row = -1;
            tab = want_tab;
            redraw_line = 1;
            redraw_rows = 1;
        }
        if (redraw_rows) {
            redraw_rows = 0;
            for (i = 1; i < 9; i++) {
                draw_row(HIDDEN, AT(tab, i - 1), (s8)(i - 1), cleric, 0, 0);
            }
            c_copy(0, 0, 0x32, 0x16, 0x48);
            sel_row = -1;
        }
        if (redraw_line) {
            redraw_line = 0;
            n = k_num(buf, (s16)(allowance[(u8)tab] - TAKEN[(u8)tab]));
            buf[n++] = ' ';
            buf[n++] = 'o';
            buf[n++] = 'f';
            buf[n++] = ' ';
            n += k_num(buf + n, allowance[(u8)tab]);
            r_copy((u8 *)buf + n, (const u8 *)" Remaining.  ", 14);
            c_text(SHOWN, 1, 9, CAMP_FILL, 8, 0x26, (const u8 *)buf);
        }
        if (want_row < 0) {
            want_row = (s8)(LISTS[(u8)tab * 9] - 1);
        }
        if (LISTS[(u8)tab * 9] <= want_row) {
            want_row = 0;
        }
        if (want_row != sel_row) {
            draw_row(SHOWN, AT(tab, sel_row), sel_row, cleric, 1, 0);
            draw_row(SHOWN, AT(tab, want_row), want_row, cleric, 1, 1);
            sel_row = want_row;
        }
        key = r_key(4);
        if (key == 0x6E) {
            key = (s16)0x801A;
        } else if (key == 0x66) {
            key = (s16)(0x801B + (tab + 1) % 5);
        } else if (key == 0x5C) {
            key = tab == 0 ? (s16)0x801F : (s16)(0x801A + tab);
        } else if (!r_mouse_off) {
            if (8 <= r_cx && r_cx <= 0xA8 && 0x32 <= r_cy && r_cy <= 0x7A) {
                want_row = (s8)((r_cy - 0x32) / 9);
                if (LISTS[(u8)tab * 9] - 1 < want_row) {
                    want_row = (s8)(LISTS[(u8)tab * 9] - 1);
                }
            }
        }
        if (key & 0x8000) {
            c_node((u8)((key & 0x7FFF) - 1), 7, SHOWN);
            k_wait(5);
            c_node((u8)((key & 0x7FFF) - 1), 1, SHOWN);
        }
        if (key >= (s16)0x801B && key <= (s16)0x801F) {
            want_tab = (s8)(key - (s16)0x801B);
            if (want_tab == tab) {
                c_node((u8)((key & 0x7FFF) - 1), 3, SHOWN);
            }
        } else if (key == (s16)0x8019) {
            if (TAKEN[(u8)tab] != 0) {
                for (i = 1; i <= (u8)LISTS[(u8)tab * 9]; i++) {
                    TAKEN[(u8)tab] -= COPIES[AT(tab, i - 1) * 2];
                    COPIES[AT(tab, i - 1) * 2] = 0;
                }
                redraw_line = 1;
                redraw_rows = 1;
            }
        } else if (key == (s16)0x801A) {
            for (i = 0; i < 6; i++) {
                r_redraw(i);                    /* RedrawCharacters (drawn by r_camp's k_blocks, once) */
            }
            looping = 0;
        } else if (key == 0x62) {
            want_row = (s8)(sel_row + 1);
        } else if (key == 0x5B) {
            want_row = 0;
        } else if (key == 0x60) {
            want_row = (s8)(sel_row - 1);
        } else if (key == 0x5D) {
            want_row = (s8)(LISTS[(u8)tab * 9] - 1);
        } else if (key == 0x0D || key == 0x2B || key == 0x3D || key == 0x61 || key == 0x6A || key == (s16)0x8020) {
            if (allowance[(u8)tab] - TAKEN[(u8)tab] > 0 && sel_row > -1) {
                COPIES[AT(tab, sel_row) * 2]++;
                TAKEN[(u8)tab]++;
                draw_row(SHOWN, AT(want_tab, sel_row), sel_row, cleric, 0, 1);
                redraw_line = 1;
            }
        } else if (key == 0x0C || key == 0x42 || key == 0x69) {
            if (allowance[(u8)tab] != 0 && COPIES[AT(tab, sel_row) * 2] != 0) {
                COPIES[AT(tab, sel_row) * 2]--;
                TAKEN[(u8)tab]--;
                draw_row(SHOWN, AT(want_tab, sel_row), sel_row, cleric, 0, 1);
                redraw_line = 1;
            }
        }
    }
    r_row_list(-1);
    r_redraw((u8)who);                          /* (the blocks the PC draws here and at Exit are drawn once, by
                                                   r_camp's k_blocks after it: the same pixels in the end) */
    spend_slots((u8)who, cleric);
}
