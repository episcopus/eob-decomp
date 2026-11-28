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

/* FlashPartyMembers (0EF3:0665): the member's block (or, for -1, the party's) flashed, eight frames of two ticks
   (step N5h: src/rules/flash.c). The PC's clock runs meanwhile (a potion of giant strength starts its 30
   seconds 16 ticks after the click): the rules call r_clock after it, so the time it takes is counted. The host
   build's takes the time the PC's took (src/rules/host/main.c) */
#ifndef RULES_HOST
void k_flash(s8 who)
{
    r_flash(who);                               /* (step N5h) src/rules/flash.c */
}

/* (step N5f) what the spells draw and the interface they change: N5f's later steps */
void k_spell_draw(u8 what)
{
    if (what == 1) {
        r_flames();                             /* (step N5h) src/rules/flash.c */
    } else if (what == 2) {
        r_flash_view();
    }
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
    if (*F_ANY || r_flying()) {
        r_fpost();                              /* (step N5h) the things in flight, for this view */
    }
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
    u16 key;

    r_clock();
    if ((s16)*K_CELL != r_party_cell) {
#ifndef RULES_HOST
        if (*H_PLACE) {                         /* (the harness set the place: no step, no script) */
            *H_PLACE = 0;
            r_party_cell = (s16)*K_CELL;
            G->hdr.partyCell = r_party_cell;
        } else
#endif
        r_kernel_move((s16)*K_CELL);            /* the rest of MoveParty: the alerts (step N5d), the scripts (N6) */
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
    } else if (kind == 18) {
        r_click_view(button);                   /* (step N6d) ClickWallAhead, a press on the view */
    } else if (kind == 19) {
        r_activate_wall();                      /* SPACE: ActivateWallAhead */
    }
#ifndef RULES_HOST
    key = *K_KEY;                               /* (step N5b7) a key the kernel read: through the nodes */
    if (key != 0) {
        *K_KEY = 0;
        r_keypress(key);
    }
#else
    (void)key;
#endif
    if (r_due < *K_TICKS) {
        r_effects();
    }
    r_level_timer();                            /* RunEffects' last (TickLevelScriptTimer, step N6): every pass */
    r_turn_undead();                            /* TurnUndead, on every pass (step N5f) */
#ifndef RULES_HOST
    if (*F_ANY || r_flying()) {
        r_fpost();                              /* (step N5h) the things in flight posted for the next view */
    }
#endif
}

/* (step N5h) a thing flies */
u8 r_flying(void)
{
    u8 i;

    for (i = 0; i < 10; i++) {
        if (r_flights[i].active != 0) {
            return 1;
        }
    }
    return 0;
}

u16 r_test(u8 code, u16 *buf)
{
#ifndef RULES_HOST
    struct ItemRecord *rec;
    u8 i;
#endif
#ifndef RULES_HOST
    if (code == 132) {
        return r_ftest((u8 *)buf);              /* (step N5h) the things in flight drawn (src/rules/fly.c) */
    }
    if (code == 133) {
        return r_btest((u8 *)buf);              /* a burst (src/rules/fly.c, burst.c) */
    }
    if (code == 134) {
        return r_xtest((u8 *)buf);              /* a flash, the flames (src/rules/flash.c) */
    }
    if (code == 136) {
        return r_gtest(buf);                    /* (step N7a) a save's state (src/rules/save.c) */
    }
    if (code == 137) {                          /* (step N7b) member buf[0]'s place buf[1]: its item a scroll (22h) of */
        rec = &G->items[G->chars[(u8)buf[0]].items[(u8)buf[1]]];   /* spell buf[2] (lua/n1.lua N1_SCRIBE) */
        rec->type = 0x22;
        rec->value = (s8)buf[2];
        k_inv((u8)buf[0]);
        return 0;
    }
    if (code == 138) {                          /* the six spell books, then member 0's two hands */
        for (i = 0; i < 6; i++) {
            buf[2 * i] = (u16)((u32)G->chars[i].spellBook >> 16);
            buf[2 * i + 1] = (u16)G->chars[i].spellBook;
        }
        buf[12] = (u16)G->chars[0].items[0];
        buf[13] = (u16)G->chars[0].items[1];
        return 0;
    }
#endif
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
    if (code == 135) {
        return r_stest(buf);                    /* (step N6) the scripts (src/rules/script.c) */
    }
    if (code & 0x80) {
        return r_ptest(buf);
    }
    return r_selftest(buf, code);
}

/* (step N5g) the camp's drawing, packed for the kernel (src/kern/menu.asm mserv: the block copied into the camp's page
   before it maps a screen, so a string may be in the caller's bank); the host build's k_camp draws nothing */
static u8 cb[100];

static u8 put_str(u8 at, const u8 *s)
{
    while (*s != 0 && at < 98) {
        cb[at++] = *s++;
    }
    cb[at] = 0;
    return at;
}

void c_build(u8 menu, u8 colour, const u8 *head)
{
    cb[0] = 1;
    cb[1] = menu;
    cb[2] = colour;
    put_str(3, head);
    k_camp(cb);
}

void c_node(u8 button, u8 mode, u8 page)
{
    cb[0] = 2;
    cb[1] = button;
    cb[2] = mode;
    cb[3] = page;
    k_camp(cb);
}

void c_text(u8 page, u8 shadow, u8 colour, u8 back, s16 x, u8 y, const u8 *s)
{
    cb[0] = 3;
    cb[1] = page;
    cb[2] = shadow;
    cb[3] = colour;
    cb[4] = back;
    cb[5] = (u8)((u16)x >> 8);
    cb[6] = (u8)x;
    cb[7] = y;
    put_str(8, s);
    k_camp(cb);
}

void c_fill(u8 page, u8 colour, s16 x1, u8 y1, s16 x2, u8 y2)
{
    cb[0] = 4;
    cb[1] = page;
    cb[2] = colour;
    cb[3] = (u8)((u16)x1 >> 8);
    cb[4] = (u8)x1;
    cb[5] = y1;
    cb[6] = (u8)((u16)x2 >> 8);
    cb[7] = (u8)x2;
    cb[8] = y2;
    k_camp(cb);
}

/* CopyRegion: dir 0 the hidden screen to the one on view (the PC's page 2 to 0), 1 the other way; in 8-pixel columns */
void c_copy(u8 dir, u8 col, u8 y, u8 cols, u8 h)
{
    cb[0] = 5;
    cb[1] = dir;
    cb[2] = col;
    cb[3] = y;
    cb[4] = cols;
    cb[5] = h;
    k_camp(cb);
}

void c_frame(u8 page, u8 x, u8 y, u8 w, u8 h, u8 first, u8 second)
{
    cb[0] = 6;
    cb[1] = page;
    cb[2] = first;
    cb[3] = second;
    cb[4] = x;
    cb[5] = y;
    cb[6] = w;
    cb[7] = h;
    k_camp(cb);
}

/* SelectPartyMember's four gDisabledMemberIcon over the member's block, on the screen on view */
void c_disable(u8 who)
{
    cb[0] = 7;
    cb[1] = who;
    k_camp(cb);
}

/* DrawBox: the rectangle's four sides, on the screen on view */
void c_box(u8 colour, s16 x1, s16 y1, s16 x2, s16 y2)
{
    cb[0] = 8;
    cb[1] = colour;
    cb[2] = (u8)((u16)x1 >> 8);
    cb[3] = (u8)x1;
    cb[4] = (u8)y1;
    cb[5] = (u8)((u16)x2 >> 8);
    cb[6] = (u8)x2;
    cb[7] = (u8)y2;
    k_camp(cb);
}

/* the pointer moved (once a frame: wait 1 waits for the next frame; 2 the same, the press left for the next call) and
   the press since the last call (1 the left button, 2 the right, 0 none) */
u8 c_input(u8 wait)
{
    cb[0] = 9;
    cb[1] = wait;
    return k_camp(cb);
}

/* SetTextWindowAndClear(7): the message window cleared on both screens, its cursor at the start */
void c_msgclear(void)
{
    cb[0] = 10;
    k_camp(cb);
}
