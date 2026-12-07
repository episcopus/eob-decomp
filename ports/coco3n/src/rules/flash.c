/* flash.c: the flashes and Burning Hands' flames (step N5h, bank 8): src/E0EF3.C FlashPartyMembers (0EF3:0665, with
   DrawFlashFrame 05BD), FlashViewDamage (06E7) and CastBurningHands' drawing (0F99). The kernel draws (src/kern/fx.asm:
   op 4 a rectangle of the hidden screen copied onto the one on view, which is how a member's block or a part of the view
   is put back here, the two screens holding the same; op 5 a flash frame, gFlashFrames, through the interface's
   dither, ushape; op 6 the view on view copied to the hidden screen; op 7 a picture of the cache, the flames); the
   rules pace the passes (two ticks each: WaitTicks(2)), the pointer off meanwhile. The host build draws nothing (its
   k_flash and k_spell_draw: src/rules/host/main.c) */
#include "rules.h"

#ifndef RULES_HOST
static u8 fb[8], f_n;
static u16 f_t0, f_due;

static void op(u8 o, u8 a, u8 b, u8 c, u8 d)
{
    fb[0] = o;
    fb[1] = a;
    fb[2] = b;
    fb[3] = c;
    fb[4] = d;
    k_fx(fb);
}

/* a frame (0 to 2) at (x, y) */
static void frame(u8 f, s16 x, u8 y)
{
    op(5, f, (u8)((u16)x >> 8), (u8)x, y);
}

/* the passes' clock: two ticks a pass (6.6 of the CoCo's frames: 46 sevenths), from the first */
static void pace(void)
{
    if (*F_SNAP != 0 && ++f_n == *F_SNAP) {     /* (the harness's pause after that pass: lua/n1.lua N1_FLASHES) */
        *F_PAUSE = 2;
        while (*F_PAUSE != 0) {
        }
    }
    f_due += 46;
    while ((u16)(*K_FRAMES - f_t0) * 7 < f_due) {
    }
}

static void start(void)
{
    f_n = 0;
    k_pointer_off();
    f_t0 = *K_FRAMES;
    f_due = 0;
}

/* the member's flash's place: its block (gFlashBaseX * 8, gFlashBaseY), or the inventory's portrait (B5h, 3) while
   the inventory or the character information is up (gPanelMode) */
static s16 fx_x(u8 who)
{
    return *K_IMODE == 0 ? (s16)g_fl_bx[who] * 8 : 0xB5;
}

static u8 fx_y(u8 who)
{
    return *K_IMODE == 0 ? g_fl_by[who] : 3;
}

/* the area DrawFlashFrame's four frames cover, put back from the hidden screen (RedrawMember: the same pixels) */
static void back(u8 who)
{
    op(4, (u8)(fx_x(who) >> 1), (u8)(fx_y(who) + 6), 19, 34);
}

/* FlashPartyMembers: `who`'s block (or every member's, -1) flashed, eight passes: each living member's shown on the
   plain screen, or the one whose inventory is up, put back and its pass's frames drawn on it; then put back */
void r_flash(s8 who)
{
    u8 first, last, pass, w, i, f;

    if (who == -1) {
        first = 0;
        last = 5;
    } else {
        first = last = (u8)who;
    }
    start();
    for (pass = 0; pass < 8; pass++) {
        for (w = first; w <= last; w++) {
            if ((G->chars[w].status & 1) && (*K_IMODE == 0 || w == *K_SEL)) {
                back(w);
                for (i = 0; i < 4; i++) {
                    f = (u8)((g_fl_pass[pass] & g_fl_fmask[i]) >> g_fl_shift[i]);
                    if (f-- == 0) {
                        continue;
                    }
                    frame(f, fx_x(w) + g_fl_delta[i * 2] - 8, (u8)(fx_y(w) + g_fl_delta[i * 2 + 1]));
                }
            }
        }
        pace();
    }
    for (w = first; w <= last; w++) {
        back(w);
    }
    k_pointer_on();
}

/* FlashViewDamage: the view copied to the hidden screen, then eleven passes over its sixteen places (gFlashX2,
   gFlashY2): each put back, then each frame the pass's long gives (two bits a place); then all put back */
void r_flash_view(void)
{
    u8 pass, i, f, s;

    start();
    op(6, 0, 0, 88, 120);
    for (pass = 0; pass < 11; pass++) {
        for (i = 0; i < 16; i++) {
            op(4, (u8)(g_fl2_x[i] >> 1), g_fl2_y[i], 8, 16);
        }
        for (i = 0; i < 16; i++) {
            s = g_fl2_shift[i];
            f = (u8)((g_fl2_pass[pass * 4 + 3 - (s >> 3)] >> (s & 7)) & 3);
            if (f-- == 0) {
                continue;
            }
            frame(f, g_fl2_x[i], g_fl2_y[i]);
        }
        pace();
    }
    for (i = 0; i < 16; i++) {
        op(4, (u8)(g_fl2_x[i] >> 1), g_fl2_y[i], 8, 16);
    }
    k_pointer_on();
    *K_CLK |= 2;                                /* (the PC's clock stopped meanwhile: gTimerEnableFlags bit 1) */
}

/* CastBurningHands' flames: six (gBurningHandsShapes: THROWN's three flames, a negative one mirrored) at their places
   on the view, the cache's picture 50 (nslots.FLAMES); then two ticks. The next view draws over them */
void r_flames(void)
{
    u8 i;
    s8 k;

    start();
    for (i = 0; i < 6; i++) {
        k = g_bh_shape[i];
        op(7, (u8)((k < 0 ? -k : k) - 1), k < 0 ? 0x80 : 0, g_bh_y[i], g_bh_x[i]);
    }
    pace();
    k_pointer_on();
    if (*F_EVICT) {                             /* (the flames' picture emptied the cache: the floor's read again) */
        *F_EVICT = 0;
        r_post();
    }
}

/* the harness's check (lua/n1.lua N1_FLASHES, H_RUL 134): buf[0] what (0 FlashPartyMembers of buf[1], 0FFh the party;
   1 FlashViewDamage; 2 Burning Hands' flames), buf[2] the pass to pause after (F_SNAP); buf[0] then the members
   flashed (bit n: member n, alive, and shown), buf[1] the panel's mode */
u16 r_xtest(u8 *buf)
{
    u8 w, m;

    m = 0;
    for (w = 0; w < 6; w++) {
        if ((G->chars[w].status & 1) && (*K_IMODE == 0 || w == *K_SEL)) {
            m |= (u8)(1 << w);
        }
    }
    *F_SNAP = buf[2];
    if (buf[0] == 0) {
        r_flash((s8)buf[1]);
    } else if (buf[0] == 1) {
        r_flash_view();
    } else {
        r_flames();
        *K_VIEWDIRTY = 1;
    }
    *F_SNAP = 0;
    buf[0] = m;
    buf[1] = *K_IMODE;
    return 0;
}
#endif
