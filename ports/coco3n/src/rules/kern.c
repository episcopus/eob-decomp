/* kern.c: the kernel's services the rules call that are plain C (step N5a; the common bank). What the kernel
   shows of the state is filled by src/rules/sync.c (bank 1). */
#include "rules.h"

/* v (-999 to 999) in decimal at d, 0-ended; the number of digits and sign written */
u8 k_num(char *d, s16 v)
{
    char t[4];
    u8 n, k;
    u16 u;

    n = 0;
    if (v < 0) {
        d[n++] = '-';
        v = -v;
    }
    u = (u16)v;
    k = 0;
    do {
        t[k++] = (char)('0' + (u8)(u % 10));
        u /= 10;
    } while (u != 0 && k < 4);
    while (k != 0) {
        d[n++] = t[--k];
    }
    d[n] = 0;
    return n;
}

/* (step N5c) the game clock from the frames: K_FRAMES counts the vertical borders (59.92 a second: 228 colour
   clocks a line, 262 lines), the PC's tick is 18.2065 a second (the PIT's 1,193,182 Hz over 65,536), so each frame
   adds 19,913/65,536 of a tick (0.30385; a tick every 3.29 frames, 18.207 a second). Not counted: the frames while
   the clock is stopped (K_CLK bit 0, the harness's), and once (bit 1) the frames since the last pass, which a camp
   menu or a level's load took. The harness's ticks (K_STEP) added */
static u16 c_last, c_acc;

void r_clock(void)
{
    u16 f, d, n;

    f = *K_FRAMES;
    d = f - c_last;
    c_last = f;
    if (*K_CLK & 3) {
        *K_CLK &= 1;
        d = 0;
    }
    while (d != 0) {
        n = c_acc + 19913;
        if (n < c_acc) {
            (*K_TICKS)++;
        }
        c_acc = n;
        d--;
    }
    if (*K_STEP != 0) {
        *K_TICKS += *K_STEP;
        *K_STEP = 0;
    }
}

/* FlashPartyMembers (0EF3:0665): the member's block (or, for -1, the party's) flashed, eight frames of two ticks:
   not drawn before N5e, so nothing here yet. The PC's clock runs meanwhile (a potion of giant strength starts its 30
   seconds 16 ticks after the click): the rules call r_clock after it, so the time it takes is counted. The host
   build's takes the time the PC's took (src/rules/host/main.c) */
#ifndef RULES_HOST
void k_flash(s8 who)
{
    (void)who;
}

/* (step N5f) what the spells draw and the interface they change: N5f's later steps */
void k_burst(u8 mode)
{
    (void)mode;
}

void k_spell_draw(u8 what)
{
    (void)what;
}

void k_spell_ui(u8 what)
{
    if (what == 1) {
        r_spell_close();                        /* RedrawPartyPanel */
    } else if (what == 5) {
        *K_SMODE = 5;                           /* BuildList5: the portraits and ABORT */
    } else {
        *K_SMODE = r_sp_open;                   /* BuildList1 to 3 */
    }
}

/* (step N5e) the clock brought up to now inside a rule that drew (a blow's flash and the member's block): the PC's
   runs meanwhile, so a hand's rest starts from the end of the blow */
void r_now(void)
{
    r_clock();
}
#endif

/* (step N5d) bytes copied and cleared */
void r_copy(u8 *d, const u8 *s, u16 n)
{
    while (n != 0) {
        *d++ = *s++;
        n--;
    }
}

void r_zero(u8 *d, u16 n)
{
    while (n != 0) {
        *d++ = 0;
        n--;
    }
}

/* (step N5d) the view drawn from the rules: DrawViewFrame shows its frame once gFrameWaitTicks, set before it, has
   run out; here the wait counts frames since the last view these drew (k_view_now, src/kern/n1.asm draw through
   kserv: rcom.asm) */
#ifndef RULES_HOST
static u16 v_last;

void k_wait(u8 frames)
{
    while ((u16)(*K_FRAMES - v_last) < frames) {
    }
}

void k_view(u8 frames)
{
    k_wait(frames);
    k_view_now();
    *K_VIEWDIRTY = 0;                           /* (DrawViewFrame clears gViewDirty) */
    v_last = *K_FRAMES;
}
#endif

/* the kernel's two dispatching entries (src/kern/n1.asm), so its resident program stays small. r_press: once a pass
   of n1.asm's loop: the clock, and the effects once one is due (step N5c); and a press it hands the rules (ptr.asm
   pdisp's kinds: 10 a hand, ClickHandSlot; 11 a place of the inventory, ClickInventorySlot; 12 the eat box,
   FeedInventoryMember; 13 the floor, ClickFloorItem; 0 none). The PC runs the effects after the press (RunMapLoop:
   the input, then RunEffects). r_test: the harness's checks (lua/n1.lua, H_RUL): 129 SetMouseItem of the buffer's
   first word; else the random state from its first two words, then 1 to 127 rolls of r_selftest's dice, (128)
   r_ptest's party or (130) r_ttest's clock into the buffer; the random state's high word returned */
void r_press(u8 kind, u8 slot, u8 y, u8 button)
{
    r_clock();
    if ((s16)*K_CELL != r_party_cell) {
        r_party_moved(r_party_cell);           /* MoveParty's alerts, step N5d */
    }
    if (kind == 10) {
        r_click_hand(slot, y, button);
    } else if (kind == 11) {
        r_click_slot(slot);
    } else if (kind == 12) {
        r_eat();
    } else if (kind == 13) {
        r_click_floor(slot);
    } else if (kind == 14) {
        r_spell_level(slot);                    /* (step N5f) the spell panel's: a level's tab */
    } else if (kind == 15) {
        r_spell_list(slot, button);             /* a row, ABORT, the keys' 6 and 7 */
    } else if (kind == 16) {
        r_spell_close();                        /* RedrawPartyPanel */
    } else if (kind == 17) {
        *K_SMODE = r_sp_open;                   /* the target's prompt: a portrait, or ABORT (0FFh) */
        r_cast_on_target((s8)slot);
    }
    if (r_due < *K_TICKS) {
        r_effects();
    }
    r_turn_undead();                            /* TurnUndead, on every pass (step N5f) */
}

u16 r_test(u8 code, u16 *buf)
{
    if (code == 129) {
        r_set_mouse_item((s16)buf[0]);
        return 0;
    }
    r_srand(buf[0], buf[1]);
    if (code == 130) {
        return r_ttest(buf);
    }
    if (code == 131) {
        return r_mtest(buf);
    }
    if (code & 0x80) {
        return r_ptest(buf);
    }
    return r_selftest(buf, code);
}
