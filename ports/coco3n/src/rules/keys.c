/* keys.c: the keys through the nodes (step N5b7, bank 10): src/E16A5.C DispatchNodeEvent's key path (16A5:00BD) and
   the callbacks as a key reaches them (src/E0ACD.C OpenInventory 0ACD:0034, SelectPrevMember 008C, SelectNextMember
   00EB: gMatchedNodeKey). The kernel leaves a key newly down, as the PC's key number (src/kern/inv.asm pkey: K_KEY);
   r_press hands it here. It is offered to the nodes of the list the screen has, as src/kern/ptr.asm walks them for a
   press: list 5 alone (the target's prompt, K_SMODE 5), or list 4 (a member being moved, 4); the spell panel's then
   the screen's (K_SMODE 1); list 3a (list 3b's first 19 in the CoCo's order) while the character information is up
   with the panel; else 1b, 2b or 3b. A node whose key word +06 is the key takes it as the left button's press, +08 as
   the right's, and its callback runs; a nonzero answer ends the walk. The kernel's callbacks are done here on its
   state (gInventoryMember, gPanelMode and the redraw it asks for, the camp asked for), the rules' own as r_press does
   them. The nodes reached are logged for the harness as pdisp logs a press's (p_n, p_log). The tables: gkeys.c, in
   the common bank (tools/nrules.py gkeys) */
#include "rules.h"

#ifndef RULES_HOST
#define K_CREQ ((u8 *)0x1FA0)
#define P_N ((u8 *)0x1B0A)
#define P_LOG ((u8 *)0x1B0B)

/* the screen's right part drawn again (RedrawRowArea: n1.asm panel) */
static u8 redraw(void)
{
    *K_IREQ = 1;
    return 1;
}

/* a node's callback as a key reaches it (kind and argument as tools/nui.py node_table has them); its answer */
static u8 act(u8 kind, u8 arg, u8 button)
{
    u8 old;

    if (kind == 1) {                            /* SelectClickedMember: the member, if there is one */
        if (r_member_is((s8)arg, 1)) {
            old = *K_SEL;                       /* (SelectCharacter: the hand cursor, with the mouse off) */
            *K_SEL = arg;
            if (r_mouse_off && old != arg) {
                k_member(old);
                k_member(arg);
            }
            return 0;
        }
        return 1;
    }
    if (kind == 4) {                            /* OpenInventory: gInventoryMember's (a key's: no slot, no test) */
        *K_IMODE = 1;
        return redraw();
    }
    if (kind == 6) {                            /* SelectPrevMember: F1 member 0, F2 member 1 (QUIRK 0ACD:008C: */
        *K_SEL = (u8)(button - 1);              /* not tested: an empty place may be selected) */
        return redraw();
    }
    if (kind == 5) {                            /* SelectNextMember: F3 to F6, members 2 to 5, if there */
        old = *K_SEL;
        *K_SEL = (u8)((arg == 2 ? 2 : 0) + button + 1);
        if (!r_member_is((s8)*K_SEL, 1)) {
            *K_SEL = old;
            return 1;
        }
        return redraw();
    }
    if (kind == 7 || kind == 9) {               /* RestorePortraitPanel; RunCampMenu (the inventory closed first) */
        if (kind == 9) {
            *K_CREQ = 1;
            if (*K_IMODE == 0) {
                return 1;
            }
        }
        *K_IMODE = 0;
        *K_ICUR = 0;
        return redraw();
    }
    if (kind == 8) {                            /* ToggleCharacterInfo */
        *K_IMODE = (u8)(3 - *K_IMODE);
        return redraw();
    }
    if (kind == 14) {
        r_spell_level(arg);
    } else if (kind == 15) {
        r_spell_list(arg, button);
    } else if (kind == 16) {
        r_spell_close();
    } else if (kind == 17) {
        *K_SMODE = r_sp_open;
        r_cast_on_target((s8)arg);
    } else if (kind == 20) {
        r_swap(arg);                            /* (step N9b) PickOrSwapMember, CancelMemberSwap */
    }
    return 1;                                   /* (3: the others, later steps': the walk ends) */
}

/* the key offered to one list's keyed nodes up to index `lim`; 1 when a callback ended the walk */
static u8 walk(const u8 *t, u16 key, u8 lim, u8 logged)
{
    for (; t[0] != 0xFF && t[0] <= lim; t += 5) {
        if (t[1] != (u8)key || (t[2] & 1) != (u8)(key >> 8)) {
            continue;
        }
        if (logged && *P_N < 8) {
            P_LOG[(*P_N)++] = t[0];
        }
        if (act(t[3], t[4], (t[2] & 0x80) ? 2 : 1)) {
            return 1;
        }
    }
    return 0;
}

void r_keypress(u16 key)
{
    u8 mode;

    *P_N = 0;
    mode = *K_IMODE;
    if (*K_SMODE >= 4) {
        if (walk(*K_SMODE == 4 ? g_k4 : g_k5, key, 0xFF, 0)) {
            return;
        }
    } else {
        if (*K_SMODE == 1 && mode != 2 && walk(g_ksp, key, 0xFF, 0)) {
            return;
        }
        if (walk(mode == 0 ? g_k1b : (mode == 1 ? g_k2b : g_k3b), key, (*K_SMODE == 1 && mode == 2) ? 18 : 0xFF, 1)) {
            return;
        }
    }
    if (r_mouse_off && key < 0x100) {           /* (step N9b) HandleMapKey, the key no node took */
        r_map_key((u8)key);
    }
}
#endif
