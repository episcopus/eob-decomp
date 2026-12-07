/* chargen.c: character creation (step N7d2, bank 15, docs/PLAN.md 4.7 N7d): overlay 0 of EOB.EXE (src/EOV0.C) on the
   CoCo, from START A NEW PARTY (title.c). RunCharacterPanel (ovl0:28F9) with InitPanelScreens (ovl0:2547: here
   CHARGEN.DAT's two pages and shapes, tools/nchargen.py), ShowSelectBoxPrompt (ovl0:1071), DrawPartyStatus
   (ovl0:0504), DrawPanelIcon (ovl0:0128), DrawRowList (0D1C:0454), AnimateMemberBox (ovl0:1224), CreateCharacter
   (ovl0:23EC) with PickRace (ovl0:1F66), PickClass (ovl0:207A), PickAlignment (ovl0:2238). The node lists
   (BuildRowNodeList, ovl0:042F) are their keys and (step N7d4) their boxes: a key that is a node's, or a press of
   either button in its box, gives 8000h plus its number, as DispatchNodeEvent does (their template draws nothing; the
   flags 1100h take both buttons). The pointer is cptr.c's. Drawn through bank 14 (title.c), whose strings
   these name by number (start.h TS_). The member's stats, portrait and name are bank 16's (chargen2.c). For the
   harness: "T1" at $FE while a key is awaited (title.c t_update, and here) */
#include "rules.h"
#include "start.h"

extern const u8 g_crows[];                      /* gchargen.c */
extern const u8 g_crect[];
extern const u16 g_race_masks[];
extern const u16 g_align_masks[];
extern const u8 g_icons[];
extern const u16 g_frame_rects[];
extern const u8 g_frame_colours[];
extern const s16 g_start_items[];
extern const s8 g_class_start[];
extern const s8 g_start_bits[];

u8 c_party(void);

/* GiveStartingEquipment (ovl0:26C6): the first member a copy of item 23h in slot 2; each of the four alive, its food
   100, its index, a ration (item 0Ah) in slot 3, then its class's four entries of gStartItems (an item of -1 none; a
   slot below 0 the first free hand or slot 2; an occupied hand skipped; item 5 a halfling's 24h; slot 2 the first
   free from 2 on), its armour class again. QUIRK ds:6101: a class's entry -1 reads the four bytes before gStartItems
   (an item 1FFh for slot 0, always taken by then) */
void r_give_start(void)
{
    struct CharRec *rec;
    s16 item, slot;
    s8 idx;
    u8 i, j;

    item = r_copy_item(0x23);
    G->chars[0].items[2] = item;
    for (i = 0; i < 4; i++) {
        rec = &G->chars[i];
        rec->status = 1;
        rec->food = 0x64;
        rec->index = (s8)i;
        item = r_copy_item(0x0A);
        rec->items[3] = item;
        for (j = 0; j < 4; j++) {
            idx = g_class_start[(u8)rec->classIndex * 4 + j];
            item = g_start_items[(s16)(idx + 1) * 2];
            slot = g_start_items[(s16)(idx + 1) * 2 + 1];
            if (item == -1) {
                continue;
            }
            if (slot < 0) {
                slot = 0;
                if (rec->items[slot] != 0) {
                    slot = 1;
                }
                if (rec->items[slot] != 0) {
                    slot = 2;
                }
            }
            if (slot != 2 && rec->items[slot] != 0) {
                continue;
            }
            if (item == 5 && (rec->race >> 1) == 3) {
                item = 0x24;
            }
            item = r_copy_item(item);
            if (slot != 2) {
                rec->items[slot] = item;
            } else {
                slot = 2;
                while (rec->items[slot] != 0) {
                    slot++;
                }
                rec->items[slot] = item;
            }
        }
        r_armour_class(i);
    }
}

/* GiveStartingSpellBooks (ovl0:280D): a mage's (gClassBaseBits bit 1) book of the first spells, 26Ch */
void r_give_books(void)
{
    u8 i;

    for (i = 0; i < 4; i++) {
        if (g_start_bits[(u8)G->chars[i].classIndex] & 2) {
            G->chars[i].spellBook = 0x26C;
        }
    }
}

/* SetBaseStats (ovl0:284A): the abilities and hit points as rolled are the base ones */
void r_base_stats(void)
{
    struct CharRec *rec;
    u8 i;

    for (i = 0; i < 4; i++) {
        rec = &G->chars[i];
        rec->baseStrength = rec->strength;
        rec->baseStrengthPct = rec->strengthPct;
        rec->m12 = rec->intelligence;
        rec->m14 = rec->wisdom;
        rec->m16 = rec->dexterity;
        rec->m18 = rec->constitution;
        rec->m1A = rec->charisma;
        rec->maxHp = rec->hp;
    }
}

#ifndef RULES_HOST
#define R2_LEFT 19                              /* gRegions[2]: x 152, y 64 */
#define R2_TOP 64

/* the box's x and y (gChargenBoxX, gChargenBoxY: ds:5E54, 5E5C), PickRace's rectangle's (gMemberBoxX, gMemberBoxY) */
static const u8 cbox_x[4] = {16, 80, 16, 80};
static const u8 cbox_y[4] = {63, 63, 127, 127};

/* DrawPanelIcon (ovl0:0128), mode 0: the rectangle row's background on page 2 at (14h columns, 0), the icon over it,
   then to page 0 at its place. g_icons: each icon's m04, m05, m06, m07, m08 and the rectangles' left, top, width,
   height (gPanelIconDefs 2084:0000, gPanelIconRects 2080:0000) */
void c_icon(u8 index, u8 row)
{
    const u8 *d = g_icons + index * 5;
    const u8 *r = g_icons + 17 * 5 + (d[2] + row) * 4;

    t_copy(2, r[0], r[1], 2, 0x14, 0, r[2], r[3]);
    TV->dpage = 2;
    t_shape((u8)(10 + index), (0x14 << 3) + d[0], d[1]);
    TV->dpage = 0;
    t_copy(2, 0x14, 0, 0, d[3], d[4], r[2], r[3]);
}

/* DrawPanelIcon (ovl0:0128), mode 2: on page 2 only, at the icon's own place there (its m07 + 2 columns, m08 - 40h) */
void c_icon2(u8 index)
{
    const u8 *d = g_icons + index * 5;
    const u8 *r = g_icons + 17 * 5 + d[2] * 4;
    u8 x, y;

    x = (u8)(d[3] + 2);
    y = (u8)(d[4] - 0x40);
    t_copy(2, r[0], r[1], 2, x, y, r[2], r[3]);
    TV->dpage = 2;
    t_shape((u8)(10 + index), ((s16)x << 3) + d[0], (u8)(y + d[1]));
    TV->dpage = 0;
}

/* FlashPanelIcon (ovl0:037A): the icon's selected row, 5 frames, its own */
void c_flash(u8 index)
{
    c_icon(index, 1);
    c_snd(2);                                   /* (step N8b) PlaySound(4Ch) */
    t_frames(5);
    c_icon(index, 0);
}

/* ShowSelectBoxPrompt (ovl0:1071), then DrawPartyStatus (ovl0:0504): with four members named, gStrPartyComplete on
   page 2 and its box to page 0, the PLAY icon; else icon 0Eh */
static void c_prompt(void)
{
    u8 i, n;

    t_copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80);
    TV->dpage = 2;
    t_shadowk(TS_PROMPT, 0xA8, 0x10, 0xF);
    TV->dpage = 0;
    t_copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80);
    n = 0;
    for (i = 0; i < 4; i++) {
        if (G->chars[i].name[0]) {
            n++;
        }
    }
    if (n == 4) {
        TV->dpage = 2;
        t_shadowk(TS_COMPLETE, 0xA8, 0x3D, 0xF);
        TV->dpage = 0;
        t_copy(2, 0x15, 0x3D, 0, 0x13, 0x7D, 0x11, 0x28);
        c_icon(0x0F, 0);
    } else {
        c_icon(0x0E, 0);
    }
}

/* DrawRowList (0D1C:0454): the frame around rectangle `index` (-1 none) in the next colour each tick after the
   first, the one it leaves drawn over in 0Ch */
void c_row_list(s8 index)
{
    const u16 *r;

    if (CV->frame_index != index) {
        if (CV->frame_index != -1) {
            r = g_frame_rects + CV->frame_index * 4;
            t_rect((s16)r[0], (u8)r[1], (s16)r[2], (u8)r[3], 0xC);
        }
        CV->frame_step = 0;
        CV->frame_index = index;
        CV->frame_tick = TV->ticks;
    } else if (CV->frame_index != -1 && TV->ticks > CV->frame_tick) {
        if (g_frame_colours[CV->frame_step] == 0) {
            CV->frame_step = 0;
        }
        r = g_frame_rects + CV->frame_index * 4;
        c_pzone((s16)r[0], (u8)r[1], (s16)r[2], (u8)r[3]);
        t_rect((s16)r[0], (u8)r[1], (s16)r[2], (u8)r[3], g_frame_colours[CV->frame_step]);
        CV->frame_step++;
        CV->frame_tick = (u16)(TV->ticks + 1);
    }
}

/* AnimateMemberBox (ovl0:1224) */
void c_animate(void)
{
    u8 m;

    m = (u8)CV->member;
    if (CV->anim_member != CV->member) {
        CV->anim_next = 0;
        CV->anim_member = CV->member;
    }
    if (CV->anim_next < TV->ticks) {
        CV->anim_frame++;
        if (CV->anim_frame > 9) {
            CV->anim_frame = 0;
        }
        CV->anim_next = (u16)(TV->ticks + 2);
    }
    if (CV->anim_drawn == CV->anim_frame) {
        return;
    }
    t_copy(2, (u8)(m * 4), 0x80, 2, 0x24, 0x80, 4, 0x20);
    TV->dpage = 2;
    t_shape((u8)CV->anim_frame, 0x120, 0x80);
    TV->dpage = 0;
    c_pzone(cbox_x[m], (u8)(cbox_y[m] + 1), cbox_x[m] + 0x1F, (u8)(cbox_y[m] + 0x20));
    t_copy(2, 0x24, 0x80, 0, (u8)(cbox_x[m] >> 3), (u8)(cbox_y[m] + 1), 4, 0x20);
    CV->anim_drawn = CV->anim_frame;
}

/* WaitKeyOrPause (ovl0:00F7) on the node list from row definition `base`, `n` rows: a key (DispatchKeyWait: SHIFT
   dropped from a letter's), a node's key giving 8000h plus its number (index + 1); (step N7d4) a press in a node's box
   (x to x + w - 1, y to y + h - 1) the same, a press elsewhere 0; 0 none. A frame first. "T1" for the harness once a
   look found nothing (the pointer shown) */
u16 c_key(u8 base, u8 n)
{
    u16 key, x;
    u8 code, i;
    const u8 *r;

    if (S_MFLAG == 1) {                         /* (step N8b) WaitKeyOrPause: the music ended, again */
        S_MFLAG = 0;
        c_snd(1);
    }
    t_frame();
    key = t_key();
    if (key == 0) {
        H_TMAGIC = 0x5431;
        return 0;
    }
    H_TMAGIC = 0;
    H_TKEYS++;
    if (key == KEY_CLICK || key == KEY_CLICK2) {
        for (i = 0; i < n; i++) {
            r = g_crect + (u8)(base + i) * 4;
            x = (u16)r[0] * 8;
            if (TV->clkx >= x && TV->clkx < x + r[2] && TV->clky >= r[1] && TV->clky < (u16)r[1] + r[3]) {
                return (u16)(0x8000 | (i + 1));
            }
        }
        return 0;
    }
    if (key & 0x100) {
        code = (u8)key;
        if ((code >= 0x11 && code <= 0x1A) || (code >= 0x1F && code <= 0x27) || (code >= 0x2E && code <= 0x34)) {
            key &= 0xFF;
        }
    }
    for (i = 0; i < n; i++) {
        if (key == g_crows[base + i] || key == (u16)(g_crows[base + i] + 0x100)) {
            return (u16)(0x8000 | (i + 1));
        }
    }
    return key;
}

/* the pickers' heads: the panel's background to page 0, the caption, the BACK icon (PickClass, PickAlignment) */
static void c_head(u8 caption, u8 back)
{
    t_copy(2, 0, 0, 0, 0x12, 0x40, 0x14, 0x80);
    t_shadowk(caption, 0x93, 0x43, 9);
    if (back) {
        c_icon(5, 0);
    }
}

/* PickRace (ovl0:1F66) */
static u8 c_race(void)
{
    u8 m = (u8)CV->member;
    s8 choice;

    t_rect(cbox_x[m], cbox_y[m], cbox_x[m] + 0x20, (u8)(cbox_y[m] + 0x21), 0xC);
    c_head(TS_RACE, 0);
    t_flush();
    TV->pnl[1].sel = 0;
    t_options(1, R2_LEFT, R2_TOP, TS_RACES, 0xFFFF);
    for (;;) {
        t_frame();
        choice = t_update(1, R2_LEFT, R2_TOP, TS_RACES, 0xFFFF);
        if (choice != -1) {
            break;
        }
        c_animate();
    }
    H_TMAGIC = 0;
    return (u8)choice;
}

/* PickClass (ovl0:207A): (step N7d4) its BACK the mouse's only: while the pointer is over the icon (108h to 12Fh, ABh
   to BBh) a look reads the buttons alone (ReadKey; a key stays down for the list after), and a press there goes back
   (6Eh, the icon flashed) */
static u8 c_class(u8 race)
{
    u16 mask;
    u8 i;
    s8 sel;

    mask = 0xFFFF;
    for (i = 0; i < 4; i++) {
        if (G->chars[i].name[0] && G->chars[i].alignment >= 6) {
            mask = 0xFFFB;
        }
    }
    mask &= g_race_masks[race >> 1];
    TV->pnl[2].h = t_count_mask(15, mask);
    TV->pnl[2].sel = 0;
    t_flush();
    c_animate();
    c_head(TS_CLASS, 1);
    t_options(2, R2_LEFT, R2_TOP, TS_CLASSES, mask);
    sel = -1;
    do {
        c_animate();
        t_frame();
        if (T_PIN(0x108, 0xAB, 0x12F, 0xBB)) {
            if (c_pointer() != 0) {
                H_TMAGIC = 0;
                H_TKEYS++;
                c_phide();
                c_flash(5);
                sel = 0x6E;
                break;
            }
            H_TMAGIC = 0x5431;
            continue;
        }
        sel = t_update(2, R2_LEFT, R2_TOP, TS_CLASSES, mask);
    } while (sel == -1);
    H_TMAGIC = 0;
    return (u8)sel;
}

/* PickAlignment (ovl0:2238): BREAK or B (the keys UpdateOptionList leaves), or (step N7d4) a press on the BACK icon
   (109h to 12Fh, ABh to BBh), go back, 6Eh */
static u8 c_align(u8 cls)
{
    u16 mask;
    u8 i;
    s8 sel;

    mask = 0xFFFF;
    for (i = 0; i < 4; i++) {
        if (G->chars[i].name[0] && G->chars[i].classIndex == 2) {
            mask = 0xFE3F;
        }
    }
    mask &= g_align_masks[cls];
    TV->pnl[3].h = t_count_mask(9, mask);
    TV->pnl[3].sel = 0;
    c_animate();
    c_head(TS_ALIGN, 1);
    t_options(3, R2_LEFT, R2_TOP, TS_ALIGNS, mask);
    t_flush();
    for (;;) {
        t_frame();
        sel = t_update(3, R2_LEFT, R2_TOP, TS_ALIGNS, mask);
        if (sel != -1) {
            break;
        }
        c_animate();
        if (TV->unhandled == KEY_BREAK || TV->unhandled == KEY_B
            || ((TV->unhandled == KEY_CLICK || TV->unhandled == KEY_CLICK2) && TV->clkx >= 0x109 && TV->clkx <= 0x12F
                && TV->clky >= 0xAB && TV->clky <= 0xBB)) {
            c_flash(5);
            sel = 0x6E;
            break;
        }
    }
    H_TMAGIC = 0;
    return (u8)sel;
}

/* CreateCharacter (ovl0:23EC): the race, the class, the alignment, a step back from either of the last two when it
   answers 6Eh; then the stats, the portrait and the name (chargen2.c c_rest, bank 16) */
static void c_create(void)
{
    u8 m = (u8)CV->member;
    u8 step, v;

    step = 0;
    do {
        v = 0;
        switch (step) {
        case 0:
            CV->race[m] = c_race();
            break;
        case 1:
            CV->cls[m] = c_class(CV->race[m]);
            v = (u8)(CV->cls[m] == 0x6E);
            break;
        case 2:
            CV->align[m] = c_align(CV->cls[m]);
            v = (u8)(CV->align[m] == 0x6E);
            break;
        }
        step++;
        if (v) {
            step -= 2;
        }
    } while (step != 3);
    G->chars[m].race = (s8)CV->race[m];
    G->chars[m].classIndex = (s8)CV->cls[m];
    G->chars[m].alignment = (s8)CV->align[m];
    CV->female = (u8)(CV->race[m] & 1);         /* (PickRace's gNewMemberFemale) */
    c_rest();
}

/* ViewCharacter (ovl0:0EE5): a made member's page (mode 2); F1 to F4 another member, the arrows the next one, P
   (PLAY: 1), the confirm keys, BREAK or O (OK) back, D (DELETE) the member's name cleared; an empty member chosen
   ends it (CreateCharacter follows). (Step N9c) With the mouse off, a white frame on DELETE or OK (chargen2.c c_nav) */
static u8 c_view(void)
{
    u16 key;
    u8 result, flag;
    s8 pos;

    t_flush();
    c_row_list(-1);
    result = 0;
    flag = 0;
    c_panel_page((u8)CV->member, 2);
    while (G->chars[(u8)CV->member].name[0] != 0 && !flag) {
        c_row_list((s8)(CV->member + 6));
        key = c_nav(1, c_key(0, 7));
        pos = CV->member;
        switch (key) {
        case 0x8001:
        case 0x8002:
        case 0x8003:
        case 0x8004:
            pos = (s8)((key & 0xFF) - 1);
            break;
        case 0x8005:
            result = 1;
            flag = 1;
            break;
        case KEY_CONFIRM:
        case KEY_CONFIRM2:
        case KEY_CONFIRM3:
        case KEY_BREAK:
        case 0x8006:
            c_flash(9);
            result = 0;
            flag = 1;
            break;
        case 0x8007:
            c_flash(0x10);
            G->chars[(u8)CV->member].name[0] = 0;
            c_name((u8)CV->member, 1, 0x0C);
            c_row_list(-1);                     /* DrawPanelRow(member + 32h): the box's own picture */
            c_icon((u8)CV->member, 0);
            break;
        case KEY_LEFT:
        case KEY_RIGHT:
            pos ^= 1;
            break;
        case KEY_UP:
        case KEY_DOWN:
            pos ^= 2;
            break;
        }
        if (flag) {
            c_row_list(-1);
        }
        if (G->chars[(u8)pos].name[0] == 0) {
            flag = 1;
        }
        if (pos != CV->member) {
            CV->member = pos;
            c_row_list(-1);
            if (!flag) {
                c_panel_page((u8)CV->member, 2);
            }
        }
    }
    return result;
}

/* ShowEnteringGame (ovl0:10F6) */
static void c_entering(void)
{
    t_copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80);
    TV->dpage = 2;
    t_shadowk(TS_ENTERING, 0xA8, 0x20, 0xF);
    TV->dpage = 0;
    t_copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80);
}

/* the new game's state (NEW.DAT, the card's twentieth file: tools/nsave.py new) over the boot's saved game: its 19
   sectors from ST_BASE ($A000), the state's two blocks through slot 5 */
static u8 c_new_state(void)
{
    u32 at;

    at = t_file(F_NEW);
    return (u8)(at != 0 && t_read(at, S_STATE, 19));
}

/* CHARGEN.DAT: its colours, page 0, page 2 and the shapes; the screen shown is page 0 */
static u8 c_load(void)
{
    u32 at;
    u8 k;

    at = t_file(F_CDAT);
    if (at == 0 || k_rsec(TV->sec, at) != 0) {
        return 0;
    }
    for (k = 0; k < 16; k++) {
        TV->pal[k] = TV->sec[k];
    }
    r_copy(TV->cmap, TV->sec + 16, 256);
    for (k = 0; k < 71; k++) {                  /* (the box's cells, the icons, the faces: tools/nchargen.py) */
        TV->shdir[k] = ((u16)TV->sec[280 + 2 * k] << 8) | TV->sec[281 + 2 * k];
    }
    t_palette(0);
    if (!t_read(at + (((u16)TV->sec[272] << 8) | TV->sec[273]), S_SCR, 63)
        || !t_read(at + (((u16)TV->sec[274] << 8) | TV->sec[275]), S_P2, 63)
        || !t_read(at + (((u16)TV->sec[276] << 8) | TV->sec[277]), S_SHAPES, TV->sec[279])) {
        return 0;
    }
    t_palette(1);
    return 1;
}
#endif

/* RunCharacterPanel (ovl0:28F9): the boxes: the arrows move between them (gChargenMember's bits), ENTER or a box's
   key (F1 to F4) opens CreateCharacter for an empty one, ViewCharacter for a made one; P (PLAY) with the four made.
   Then the PLAY icon flashed, "Entering game.", the members' starting equipment, spell books and base abilities: 1,
   the new game. 0 when the card has no CHARGEN.DAT or NEW.DAT */
u8 c_party(void)
{
#ifndef RULES_HOST
    u16 key;
    u8 i, flag, save;

    r_zero((u8 *)TV->c, sizeof(TV->c));
    CV->frame_index = -1;
    CV->anim_member = 6;
    for (i = 0; i < 4; i++) {
        CV->faces[i] = -1;                      /* gMemberPortraits (ds:5EAC) */
    }
    if (!c_new_state() || !c_load()) {
        return 0;
    }
    CV->ticks0 = TV->ticks;
    c_prompt();
    c_snd_on();                                 /* (step N8b) PlaySound(14h): the music */
    c_snd(1);
    flag = 0;
    do {
        c_row_list(CV->bpos ? -1 : (s8)(CV->member + 6));
        key = c_nav(0, c_key(0, 5));            /* (step N9c) with the mouse off, a white frame on PLAY */
        if (key != 0) {
            switch (key) {
            case KEY_LEFT:
            case KEY_RIGHT:
                CV->member ^= 1;
                break;
            case KEY_UP:
            case KEY_DOWN:
                CV->member ^= 2;
                break;
            }
            c_row_list(-1);
        }
        if (key & 0x8000) {
            key = (u16)((key & 0xF) - 1);
            if (key == 4) {
                flag = 1;
            } else {
                CV->member = (s8)key;
                key = KEY_CONFIRM;
            }
        }
        if (key == KEY_CONFIRM3 || key == KEY_CONFIRM || key == KEY_CONFIRM2) {
            c_row_list(-1);
            if (G->chars[(u8)CV->member].name[0]) {
                save = (u8)CV->member;
                if (c_view()) {
                    flag = 1;
                }
                if (G->chars[(u8)CV->member].name[0] == 0 && save != (u8)CV->member) {
                    c_create();
                }
            } else {
                c_create();
            }
            c_prompt();
        }
        if (flag) {
            for (i = 0; i < 4; i++) {
                if (G->chars[i].name[0] == 0) {
                    flag = 0;
                }
            }
        }
    } while (flag == 0);
    c_flash(0x0F);
    c_snd_off();
    c_entering();
    r_give_start();
    r_give_books();
    r_base_stats();
    if (TV->freeze) {                           /* (the harness's: the new game's state read while it waits, "T3") */
        H_TMAGIC = 0x5433;
        while (TV->freeze) {
            t_frame();
        }
    }
    H_TMAGIC = 0;
    return 1;
#else
    return 0;
#endif
}
