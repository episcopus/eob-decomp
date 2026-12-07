/* enter.c: the map screen entered (r_enter): moved out of party.c (bank 1, full) in step N5f, to bank 3; it runs once.
   The harness's check of the party (r_ptest) is in tests.c since step N7c0 */
#include "rules.h"

/* EnterMapScreen (0ACD:0F72) after a saved game is read (gGameLoadState nonzero): the kernel's tables from the
   state (r_sync), the carried item shown (SetMouseItem(gMouseItem): not yet in the message window, so no message),
   then the message window chosen (SetTextWindow(7)). And (step N5c) the clock: at 1 (so the effects due at 0 run at
   the first pass, as the PC's first pass after a load runs them: the food's first point among them), the effects'
   table as the PC's data has it, the members' timers from the save's ticks left (AdvanceCharTimers) */
#ifndef RULES_HOST
static const u8 sovl[1] = {26};
#endif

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
    k_camp(sovl);                               /* (step N9b: savef.c is in bank 13, read into $3E) */
    r_levels_from_save();                       /* (step N7a) the saved levels back in LEVELS.TMP (savef.c) */
    r_w9col = 3;                                /* (step N7c1) text window 9 as the PC's data has it (gRegions[9]) */
    r_party_boot();                             /* (step N7c3) the faces' storages (faces.c) */
    r_w9a1 = 0x0F;
#endif
    *K_TICKS = 1;
    r_amb_tick = 1 + (u32)(r_roll(1, 10, 3) * 0x12);   /* (step N8a) RunMapLoop's first: gNextRandomSoundTick */
    *K_CLK = 2;                                 /* (the kernel's RAM there is not cleared at boot) */
    *K_STEP = 0;
    r_clock();
    r_fx_init();
    r_advance_timers();
    r_sync();
    if (!r_mouse_off) {
        r_set_mouse_item(G->hdr.mouseItem);
    }
    r_level(*K_LEVEL);                          /* (LoadLevel: the cells' lists, step N5b6; the monsters, N5d) */
    r_textwin = 7;
    *K_VIEWDIRTY = 0;                           /* (the kernel draws the first view next; its RAM is not cleared) */
}
