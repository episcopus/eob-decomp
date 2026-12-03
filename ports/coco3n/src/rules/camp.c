/* camp.c: the camp's screens (step N5g, bank 2), src/EOV1.C: what the camp menu's Rest Party, Memorize Spells, Pray
   for Spells and Exit do (RunCampMenu ovl1:1ACD, whose loop and other buttons are the kernel's: src/kern/menu.asm
   mcamp, which calls r_camp), SelectPartyMember (ovl1:0416), AskYesNo (ovl1:243A), ShowMessageBox (ovl1:13F7) and,
   from the resident code, DrawRowList (0D1C:0454), SortSpellSlots (0EF3:000E), FindCarriedSlot (0D1C:00F1) and
   IsWearingRing (0D1C:0163) (the last four in the common bank: campc.c; SelectPartyMember in bank 8: select.c). They
   draw through the kernel (kern.c c_build and the others; the PC's page 2 is the hidden screen, page 0 the one on
   view) and read the input through r_key and r_readkey: on the CoCo the pointer and its presses, once a frame (the
   PC's loops spin without a wait: each of their passes with no key is the same pass again, so one a frame does what
   they do); in the host build the PC's recorded calls (level D). The messages are gCampStrings' (gcamp.c). The keys:
   keys.c and the kernel's menu.asm; with the mouse off (gMouseDisabled, step N9b) no hover */
#include "rules.h"

#define SHOWN 0
#define HIDDEN 2
#define CS(k) ((s8 *)r_cs + (k))

static const u8 *msg(u8 n)
{
    return g_camp_msg + g_camp_at[n];
}

/* a gCampStrings message drawn with its shadow (DrawShadowText), for the other banks (rest.c's title) */
void r_msg_text(u8 page, u8 colour, s16 x, u8 y, u8 message)
{
    c_text(page, 1, colour, 0, x, y, msg(message));
}

/* ShowMessageBox (ovl1:13F7): the message in a framed box (text window 11: x 8 to 167, lines 20 to 75) drawn on the
   hidden screen and copied to the one on view, then up to 120 frames or a press. (The PC first clears the window on
   page 0, which the copy covers) */
void r_box(u8 message)
{
    u8 i;

    c_frame(HIDDEN, 8, 20, 160, 56, 0, 0);
    c_text(HIDDEN, 1, 0x0F, 0, 13, 25, msg(message));
    c_copy(0, 1, 20, 20, 56);
    for (i = 0; i < 0x78; i++) {
        if (r_readkey()) {
            break;
        }
        r_wait1();
    }
}

/* BuildMenuButtons for menus 3 to 6 with the header the PC gives gMenus[menu].message (menu 3's colour 0Fh, 4's 9,
   5's 0Fh, 6's 9) */
static void build(u8 menu, u8 message)
{
    c_build(menu, (menu == 4 || menu == 6) ? 9 : 0x0F, msg(message));
}

void r_build(u8 menu, u8 message)
{
    build(menu, message);
}

/* IsPointInRect on button k's node (both edges in) */
static u8 over(u8 k)
{
    return (u8)(g_bx[k] <= r_cx && r_cx <= g_bx[k] + g_bw[k] && (s16)g_by[k] <= r_cy
                && r_cy <= (s16)g_by[k] + g_bh[k]);
}

/* AskYesNo (ovl1:243A): menu 5 (Yes, button 32; No, 33) in window 11, the message on the screen on view; the button
   under the pointer lit; a press on one flashes the one lit and answers. QUIRK ovl1:2558: a press on the other button
   than the one lit flashes the lit one (the press's pass does not look under the pointer) */
u8 r_ask(u8 message)
{
    s8 lit, hot;
    u8 looping, result, k;
    s16 key;

    build(5, 0);
    c_text(SHOWN, 1, 0x0F, 0, 16, 24, msg(message));
    lit = -1;
    hot = 0;
    result = 0;
    looping = 1;
    while (looping) {
        if (hot != lit) {
            if (lit != -1) {
                c_node((u8)(32 + lit), 1, SHOWN);
            }
            c_node((u8)(32 + hot), 3, SHOWN);
            lit = hot;
        }
        key = r_key(5);
        if (key == 0x5C || key == 0x66) {
            hot ^= 1;
        } else if (key == 0x2B || key == 0x3D || key == 0x61) {
            result = (u8)(lit == 0);
            looping = 0;
        } else if (key == (s16)0x8021) {
            result = 1;
            looping = 0;
        } else if (key == (s16)0x8022) {
            result = 0;
            looping = 0;
        } else if (!r_mouse_off) {
            for (k = 15; k < 17; k++) {
                if ((g_bf[k] & 2) && over(k)) {
                    hot = (s8)(k - 15);
                    break;
                }
            }
        }
        if (looping == 0) {
            c_node((u8)(32 + lit), 7, SHOWN);
            k_wait(5);
            c_node((u8)(32 + lit), 3, SHOWN);
            hot = lit;
        }
    }
    return result;
}

/* RunCampMenu's buttons that are the rules': 0FEh its start (each member's last damage and actions cleared and its
   block drawn again: here only the blocks that change, the others' pixels being the same); 0 Rest Party (CampLoop: 1,
   monsters near, leaves the camp; else gNeedsRest cleared); 1 Memorize Spells and 2 Pray for Spells (SpellSlotScreen
   on SelectPartyMember's pick); 6 Exit ("Your party needs to rest to gain spells." while gNeedsRest); (step N7b) 3
   Scribe Scrolls (scribe.c); (step N7a) 7 Load Game, 8 Save Game, 9 Drop Character, 10 Quit Game (savef.c, select.c,
   save.c). After any, while members were marked or the party is to be drawn again, every block drawn again and every
   member's slots sorted. The answer: 1 the camp left (a rest cut short, a game loaded) */
static const u8 ovl[1] = {23};
static const u8 sovl[1] = {26};                 /* (step N9b) the saved game's files: bank 13, savef.c */

/* LoadGame (ovl3:15B9): its files (savef.c), then the level loaded (LoadLevel: its pack, its slot), the kernel's
   tables and options (r_sync), the carried item (SetMouseItem; with the mouse off it goes to the floor of the party's
   cell, a quarter of the two in front: EOV3's gMouseDisabled branch), the view to draw. 1 loaded (the camp left), else
   0, the camp's overlay read back */
u8 r_load_game(void)
{
    s16 item;

    k_camp(sovl);
    if (!r_load_file()) {
        k_camp(ovl);
        return 0;
    }
    *K_CELL = (u16)G->hdr.partyCell;
    *K_DIR = (u8)G->hdr.partyDir;
    k_lstate(22, (u8)G->hdr.curLevel);
    r_level((u8)G->hdr.curLevel);
    r_sync();
    item = G->hdr.mouseItem;
    if (!r_mouse_off) {
        r_set_mouse_item(item);
    } else if (item != 0) {
        r_put_floor(item);
        r_post();
    }
    *K_VIEWDIRTY = 1;
    return 1;
}

u8 r_save_game(void)
{
    u8 ok;

    k_camp(sovl);
    ok = r_save_file();
    k_camp(ovl);
    return ok;
}

u8 r_camp(u8 button)
{
    u8 i, k, leave, again;
    struct CharRec *rec;

    leave = 0;
    again = 0;
    if (button == 0xFE) {
        k_camp(ovl);                            /* (step N6d, M3) SpellSlotScreen, CampLoop and SelectPartyMember (bank
                                                   5) read from the card into the floor pictures' cache */
        r_marked = 0;
        for (i = 0; i < 6; i++) {
            rec = &G->chars[i];
            if (r_member_is((s8)i, 1) && (rec->lastDamage | rec->lastAction[0] | rec->lastAction[1])) {
                rec->lastDamage = 0;
                rec->lastAction[0] = 0;
                rec->lastAction[1] = 0;
                r_redraw(i);
            }
        }
        k_blocks();
        return 0;
    }
    if (button == 0) {
        if (r_rest()) {
            leave = 1;
        } else {
            r_cs[CS_REST] = 0;
            r_cs[CS_REST + 1] = 0;
        }
        again = 1;
    } else if (button == 1) {
        r_spell_screen(r_select_member(0x17), 0);
    } else if (button == 2) {
        r_spell_screen(r_select_member(0x1A), 1);
    } else if (button == 3) {                   /* (step N7b) Scribe Scrolls (scribe.c) */
        r_scribe();
    } else if (button == 6) {
        if (r_cs[CS_REST] | r_cs[CS_REST + 1]) {
            r_box(0x2C);
        }
    } else if (button == 7) {                   /* (step N7a) Load Game: "Are you sure you want to load a game?"; */
        if (r_ask(0x37)) {                      /* loaded, the camp left; else "Unable to load your saved game!" */
            if (r_load_game()) {
                return 1;
            }
            r_box(0x10);
        }
    } else if (button == 8) {                   /* Save Game: "Are you sure you want to save the game?"; "Game */
        if (r_ask(0x36)) {                      /* saved." or "Unable to save the game!" */
            r_box(r_save_game() ? 0x0E : 0x0F);
        }
    } else if (button == 9) {                   /* Drop Character: at least five members, else "You cannot have */
        for (k = 0, i = 0; k < 6; k++) {        /* less than four characters."; the pick "Select the character */
            if (r_member_is((s8)k, 1)) {        /* you wish to drop." */
                i++;
            }
        }
        again = 0;
        if (i < 5) {
            r_box(0x2D);
        } else {
            r_drop(r_select_member(0x35));
            for (i = 0; i < 6; i++) {           /* RedrawCharacters, on PLAYFLD again */
                r_redraw(i);
            }
        }
    } else if (button == 10) {                  /* Quit Game: "Are you sure you want to quit?" */
        if (r_ask(0x2E)) {
            r_quit();
        }
    }
    if (r_marked || again) {
        for (i = 0; i < 6; i++) {
            r_redraw(i);
            r_sort_spells(i);
        }
        r_marked = 0;
    }
    k_blocks();                                 /* the blocks asked for, drawn once */
    return leave;
}
