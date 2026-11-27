/* enter.c: the map screen entered (r_enter) and the harness's check of the party (r_ptest): moved out of party.c
   (bank 1, full) in step N5f, to bank 3; they run once, or for the harness */
#include "rules.h"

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
