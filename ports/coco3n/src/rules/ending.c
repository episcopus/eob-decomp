/* ending.c: the ending (step N7c4b, bank 13, docs/PLAN.md 4.7): overlay 5's EndingAnimation (ovl5:17C8, CallOverlayOp
   9, from level 12's scripts: src/rules/script.c) and WinnerPanel (ovl5:160A: after the animation, and from KillMonster
   when the last monster, type 21, dies: src/rules/monst.c), each followed by ShutdownGame (save.c r_quit: the CoCo
   started again, as Quit Game does). Bank 13 is PANELS.BIN's second 8 KB, read into $3E (the floor pictures' cache, as
   bank 12 is) by k_camp op 26 (src/kern/menu.asm movl) before the call; nothing returns to what that evicted. The
   pictures are on the card after the portals' (NPCS.BIN, tools/nbake.py ending_block, in level 12's dither); the text
   is TEXT.DAT's string 33h (PANELS.DAT) and gending.c's; the text window, the MORE box and the input are
   src/rules/ptext.h's, with window 12's numbers. Not yet: the sounds (N8). The host build has neither (level D's
   sessions end before the end) */
#include "rules.h"

#define T_LEFT 8                                /* text window 12 (gRegions[12], ds:015F): x 8, 20 columns, y 4, */
#define T_TOP 4                                 /* 160 lines, colour 0Fh; the 6 by 6 font */
#define T_WIDTH 160
#define T_HEIGHT 160
#define M_L 0x8B                                /* MessagePanel's box, gTextPanelInView 1 */
#define M_T 0xA2
#define M_R 0xA9
#define M_B 0xAA
#define ES_MORE 0                               /* g_estr's strings (tools/nrules.py ENDING_STRS) */
#define ES_TITLE 1
#define ES_SEP 2
#define ES_PASS 3
#define ES_PASS_END 4
#define MORE_STR estr(ES_MORE)
#define N_PICS 29                               /* ending_block's: six frames, four sprites, nineteen steps */

static const char *estr(u8 k)
{
    return (const char *)(g_estr + g_estr_at[k]);
}

#include "ptext.h"

/* WinnerPanel (ovl5:160A): the panel over the view and the party's left half ((0, 0) to (AFh, AEh)), window 12 as the
   window (its fill the panel's), TEXT.DAT's string 33h and the MORE box; when the twelve Beholder Bonuses are all
   found (gGameFlags & 1FFEh), the title, the first four members' names (the living ones'), and the password: the sum
   over the six members' names (the living ones') of each character squared, its low word in four hex digits (QUIRK
   ovl5:160A: "%04x" given the long sum, Turbo C's printf reads its first word), 10 ticks, a key */
void r_winner(void)
{
#ifndef RULES_HOST
    char pw[24];
    const char *nm;
    u16 sum;
    u8 i, j, d;

    *K_CON = 1;
    r_play(0x14);                               /* (step N8a: the speaker's silence) */
    p_lba = file_lba(13);
    p_cur = 0xFFFFFFFFUL;
    c_panel(0, 0, 0xAF, 0xAE, HILITE, SHADE, FILL);
    t_col = 0;
    t_row = 0;
    t_a1 = 0x0F;
    print_text(0x33, 1);
    if ((G->hdr.gameFlags & 0x1FFE) == 0x1FFE) {
        draw_text(estr(ES_TITLE), 0);
        for (i = 0; i < 4; i++) {
            draw_text(estr(ES_SEP), 0);
            if (G->chars[i].status & 1) {
                draw_text(G->chars[i].name, 0);
            }
        }
        sum = 0;
        for (i = 0; i < 6; i++) {
            if (G->chars[i].status & 1) {
                nm = G->chars[i].name;
                for (j = 0; nm[j] != 0; j++) {
                    sum += (u16)((s16)nm[j] * (s16)nm[j]);
                }
            }
        }
        pw[0] = 0;
        scat(pw, estr(ES_PASS));
        j = slen(pw);
        for (i = 0; i < 4; i++) {
            d = (u8)((sum >> (12 - 4 * i)) & 15);
            pw[j++] = (char)(d < 10 ? '0' + d : 'a' + d - 10);
        }
        pw[j] = 0;
        scat(pw, estr(ES_PASS_END));
        draw_text(pw, 0);
        wait_ticks(*K_FRAMES, 0x0A);
        *K_KEY = 0;                             /* FlushKeyBuffer */
        pkey();
    }
    *K_CON = 0;
#endif
}

/* (step N9d) UseItemPanel (ovl5:1CDD), UseItemSlot's class 11 (items.c: the Commission and Letter of Marque, the four
   scrolls of text): the inventory put away at once, the blocks drawn (RestorePortraitPanel: k_panel), and the spell panel (RedrawPartyPanel); the panel as
   WinnerPanel's, window 12, TEXT.DAT's string `msg` and the MORE box (PrintTableString(msg, 1)); then the screen as
   it was: what the panel covered below the view from the hidden screen (the PC loads PLAYFLD again), the message window
   emptied (the same), every member's block drawn again (RedrawCharacters), the view (DrawViewFrame). The host build
   puts the panels away alone */
void r_read_item(u8 msg)
{
    u8 i;

    if (*K_IMODE != 0) {
        *K_IMODE = 0;
        *K_ICUR = 0;
#ifndef RULES_HOST
        k_panel();
#endif
    }
    if (r_sp_open) {
        r_spell_close();
    }
#ifndef RULES_HOST
    *K_CON = 1;
    p_lba = file_lba(13);
    p_cur = 0xFFFFFFFFUL;
    c_panel(0, 0, 0xAF, 0xAE, HILITE, SHADE, FILL);
    t_col = 0;
    t_row = 0;
    t_a1 = 0x0F;
    print_text(msg, 1);
    *K_CON = 0;
    c_copy(0, 0, 0x78, 22, 0xAF - 0x78);        /* (lines 78h to AEh, the view's last and the panel's below it) */
    c_fill(SHOWN, 0x0C, 8, 179, 279, 196);      /* (as r_panel: the message window as PLAYFLD has it) */
    c_fill(HIDDEN, 0x0C, 8, 179, 279, 196);
#else
    (void)msg;
#endif
    for (i = 0; i < 6; i++) {
        r_redraw(i);
    }
#ifndef RULES_HOST
    *K_VIEWDIRTY = 1;
#endif
}

/* EndingAnimation (ovl5:17C8, CallOverlayOp 9): the pointer off; XDEATH1's six frames then XDEATH2's four over them, 4
   ticks each; the view as they left it saved (gSaveRectFromPage: here to the hidden screen); XDEATH3's frame sliding
   down over it, from line 8, nineteen steps of 2 ticks (the PC draws each on page 2 and copies the view to the screen;
   here each line is put back from the hidden screen and drawn over at once, ending_block's); 3Ch ticks; the pointer
   on; WinnerPanel; ShutdownGame */
void r_ending(void)
{
#ifndef RULES_HOST
    u16 at[N_PICS];
    u32 base;
    u16 t0;
    u8 i;

    n_lba = file_lba(14);
    p_cur = 0xFFFFFFFFUL;
    base = n_lba + c_word(n_lba, NPC_ENDING);
    for (i = 0; i < N_PICS; i++) {
        at[i] = c_word(base, (u16)i * 2);
    }
    k_pointer_off();
    r_play_def(0);                              /* (step N8a: CharOverlay's DrawViewFrame before the animation) */
    for (i = 0; i < 10; i++) {
        t0 = *K_FRAMES;
        if (i == 2) {                           /* (step N8a) its sounds as the PC plays them */
            r_play(0x48);
        }
        if (i == 4 || i == 6) {
            r_play(0x36);
        }
        r_play(0x22);
        if (i >= 6) {
            r_play(0x2A);
        }
        draw_rows(base + at[i], 0);
        wait_ticks(t0, 4);
    }
    c_copy(1, 0, 0, 22, 120);
    k_pointer_off();                            /* (menu.asm mcopy puts it on again) */
    for (i = 10; i < N_PICS; i++) {
        t0 = *K_FRAMES;
        r_play(0x77);
        draw_rows(base + at[i], 0);
        wait_ticks(t0, 2);
    }
    r_play(5);
    wait_ticks(*K_FRAMES, 0x3C);
    k_pointer_on();
    r_winner();
    r_quit();
#endif
}
