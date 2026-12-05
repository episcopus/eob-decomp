/* cptr.c: the pointer on the start's screens (step N7d4, bank 15, docs/PLAN.md 4.7 N7d): the PC's mouse on the title
   and in character creation, which the CoCo has on the right joystick port as the game does (src/kern/ptr.asm). The
   kernel's loop does not run yet, so the start reads the stick itself, as ptr.asm's stick and adc do (each axis by the
   6-bit DAC and the comparator, a reading taken when the same value comes twice in a row; x 5 * jx, y 25 * jy / 8),
   and draws the pointer on page 0 (the start's screen on view, S_SCR) with what it covers kept, as ShowPointer
   (1BBE:00ED) puts gItemIcons[0] over everything, hot spot (0, 0), clipped by the screen. Its colours are 0Ch to 0Fh,
   each the slot the start's colour map gives it (TV->cmap: TITLE.DAT's, then CHARGEN.DAT's), cut once for each parity
   of x into a screen byte's bits kept and set when the colours are shown (c_pcut, from title.c t_palette).

   It is shown where the start waits for input (title.c t_key, every look), and taken off before what draws on page 0
   (t_key's caller, after a key or a press: the PC's LockHidePointer; a draw while it waits, only where it covers it:
   HidePointerZone). A button newly down is a press, 41h (button 1, the mouse's left) or 42h (button 2, its right), as
   WaitKeyEvent gives them (1AAD:0B0E), at the pointer's place (gClickX, gClickY) */
#include "rules.h"
#include "start.h"

extern const u8 g_tptr[];                       /* gchargen.c: 16 lines of 16 pixels, the VGA colour, 0 none */

#ifndef RULES_HOST
#define MMU5 (*(u8 *)0xFFA5)
#define MMU6 (*(u8 *)0xFFA6)

/* line y of page 0 at $A000 (slots 5 and 6) */
static u8 *p_line(u8 y)
{
    u16 off;
    u8 pg;

    off = (u16)y * 160;
    pg = (u8)(S_SCR + (off >> 13));
    MMU5 = pg;
    MMU6 = (u8)(pg + 1);
    return (u8 *)(0xA000 + (off & 0x1FFF));
}

/* the selected axis, 0 to 63, by successive approximation on the DAC ($FF20 bits 7 to 2, the comparator in $FF00 bit
   7; the RS-232 output bit kept at its idle level; four NOPs for the comparator to settle, as ptr.asm adc) */
static u8 p_adc(void)
{
    u8 v;

    asm {
        clr     ,-s
        ldb     #$80
cpa_t   tfr     b,a
        ora     ,s
        ora     #$02
        sta     $FF20
        nop
        nop
        nop
        nop
        tst     $FF00
        bpl     cpa_lo
        anda    #$FC
        sta     ,s
cpa_lo  lsrb
        cmpb    #$02
        bhs     cpa_t
        puls    a
        lsra
        lsra
        sta     v
    }
    return v;
}

/* the right port's axes (the sound's mux off while the DAC is busy; step N8b: the mixer leaves the DAC alone, and
   after, the mux back to the DAC and the sound on) */
static void p_stick(void)
{
    u8 v;

    S_BUSY = 1;
    *(u8 *)0xFF23 &= 0xF7;
    *(u8 *)0xFF03 &= 0xF7;                      /* SEL2 = 0: the right port */
    *(u8 *)0xFF01 &= 0xF7;                      /* SEL1 = 0: X */
    v = p_adc();
    if (v == TV->rx || (u8)(v - TV->jx + 1) > 2) {  /* (as src/kern/ptr.asm pfilt: the last reading again, or 2 or */
        TV->jx = v;                                 /* more from the value taken) */
    }
    TV->rx = v;
    *(u8 *)0xFF01 |= 0x08;                      /* SEL1 = 1: Y */
    v = p_adc();
    if (v == TV->ry || (u8)(v - TV->jy + 1) > 2) {
        TV->jy = v;
    }
    TV->ry = v;
    *(u8 *)0xFF01 &= 0xF7;
    if (S_LIVE) {
        *(u8 *)0xFF20 = *(u8 *)0x0037;          /* (step N8) the mixer's last sample back, not the stick's last trial */
    }
    *(u8 *)0xFF23 |= 0x08;
    S_BUSY = 0;
}

/* what the pointer covers put back */
static void p_off(void)
{
    u8 r, k, *p, *u;

    if (!TV->pshown) {
        return;
    }
    u = TV->under;
    for (r = 0; r < TV->uh; r++) {
        p = p_line((u8)(TV->uy + r)) + TV->ux;
        for (k = 0; k < TV->uw; k++) {
            p[k] = u[k];
        }
        u += 9;
    }
    TV->pshown = 0;
}

/* the pointer drawn at (px, py), what it covers kept */
static void p_on(void)
{
    u8 r, k, w, h, *p, *u, *m, *v;

    TV->ux = (u8)(TV->px >> 1);
    TV->uy = TV->py;
    w = (u8)(160 - TV->ux);
    TV->uw = w < 9 ? w : 9;
    h = (u8)(200 - TV->py);
    TV->uh = h < 16 ? h : 16;
    k = (u8)(TV->px & 1) ? 144 : 0;
    m = TV->pmask + k;
    v = TV->pval + k;
    u = TV->under;
    for (r = 0; r < TV->uh; r++) {
        p = p_line((u8)(TV->uy + r)) + TV->ux;
        for (k = 0; k < TV->uw; k++) {
            u[k] = p[k];
            p[k] = (u8)((p[k] & m[k]) | v[k]);
        }
        u += 9;
        m += 9;
        v += 9;
    }
    TV->pshown = 1;
}

/* the shape cut for the start's colours (TV->cmap): for each parity of x, line and byte, the bits it leaves and sets
   (a byte's left pixel in its high nibble) */
void c_pcut(void)
{
    u8 par, r, c, x, b, s;
    u16 i;

    for (i = 0; i < 2 * 16 * 9; i++) {
        TV->pmask[i] = 0xFF;
        TV->pval[i] = 0;
    }
    for (par = 0; par < 2; par++) {
        for (r = 0; r < 16; r++) {
            for (c = 0; c < 16; c++) {
                b = g_tptr[r * 16 + c];
                if (b == 0) {
                    continue;
                }
                s = TV->cmap[b];
                x = (u8)(par + c);
                i = (u16)par * 144 + r * 9 + (x >> 1);
                if (x & 1) {
                    TV->pmask[i] &= 0xF0;
                    TV->pval[i] = (u8)((TV->pval[i] & 0xF0) | s);
                } else {
                    TV->pmask[i] &= 0x0F;
                    TV->pval[i] = (u8)((TV->pval[i] & 0x0F) | (s << 4));
                }
            }
        }
    }
}

/* a look at the mouse: the pointer moved to where the stick is (and drawn if it was not), the buttons read. A button
   newly down: 41h or 42h, its place in clkx, clky; else 0. The slots at $A000 left as they were */
u16 c_pointer(void)
{
    u8 m5, m6, b, nw, y;
    u16 x;

    if (r_mouse_off) {                          /* (step N9b) no mouse: the pointer off (t_key's key took it off), */
        TV->px = 0;                             /* where no list's row or node is */
        TV->py = 0;
        return 0;
    }
    m5 = (u8)(MMU5 & 0x3F);
    m6 = (u8)(MMU6 & 0x3F);
    if (!TV->pread) {                           /* (a first reading, then one taken: pinit's steady stick) */
        p_stick();
        TV->pread = 1;
    }
    p_stick();
    x = (u16)TV->jx * 5;
    y = (u8)(((u16)TV->jy * 25) >> 3);
    if (!TV->pshown || x != TV->px || y != TV->py) {
        p_off();
        TV->px = x;
        TV->py = y;
        p_on();
    }
    MMU5 = m5;
    MMU6 = m6;
    *(u8 *)0xFF02 = 0xFF;                       /* the buttons: every column high, the right port's button 1 PA0 (the
                                                   left), its button 2 PA2 or the left port's PA1 and PA3 (the right) */
    b = (u8)(~*(u8 *)0xFF00 & 0x0F);
    nw = (u8)(b & ~TV->pbtn);
    TV->pbtn = b;
    if (nw == 0) {
        return 0;
    }
    TV->clkx = x;
    TV->clky = y;
    return (nw & 1) ? KEY_CLICK : KEY_CLICK2;
}

/* the pointer taken off (LockHidePointer) */
void c_phide(void)
{
    u8 m5, m6;

    if (!TV->pshown) {
        return;
    }
    m5 = (u8)(MMU5 & 0x3F);
    m6 = (u8)(MMU6 & 0x3F);
    p_off();
    MMU5 = m5;
    MMU6 = m6;
}

/* HidePointerZone: off when it covers any of x0 to x1, y0 to y1 */
void c_pzone(s16 x0, u8 y0, s16 x1, u8 y1)
{
    if (TV->pshown && (s16)TV->px <= x1 && (s16)TV->px + 15 >= x0 && TV->py <= y1 && TV->py + 15 >= y0) {
        c_phide();
    }
}

/* (step N8b) character creation's sound (src/kern/sndm.asm): SNDM.BIN, the card's twenty-first file, read into physical
   blocks $14 and $15 (the levels' pool's, which the start leaves alone), its code (the image's last 512 bytes) to low
   RAM $0200 and started; stopped; a request (1 the music, 2 the click) */
void c_snd_on(void)
{
    u32 at;
    u8 m5;
    u16 k;
    u8 *s;

    at = t_file(F_SNDM);
#ifdef FM_SOUND
    /* (the AdLib's music: src/kern/sndf.asm, tools/nfm.py) FMM.BIN in SNDM.BIN's place: blocks $14 to $18, then $03 */
    if (at == 0 || !t_read(at, 0x14, 80) || !t_read(at + 80, 0x03, 16)) {
        return;
    }
    m5 = (u8)(MMU5 & 0x3F);
    MMU5 = 0x14;
#else
    if (at == 0 || !t_read(at, 0x14, 32)) {
        return;
    }
    m5 = (u8)(MMU5 & 0x3F);
    MMU5 = 0x15;
#endif
    s = (u8 *)0xBE00;
    for (k = 0; k < 512; k++) {
        ((u8 *)0x0200)[k] = s[k];
    }
    MMU5 = m5;
    for (k = 0; k < 0x38; k++) {                /* the mixer's state from nothing (src/kern/sndm.asm) */
        ((u8 *)0)[k] = 0;
    }
    *(u8 *)0xFEF4 = 0x7E;                       /* the FIRQ's jump in the constant page: sndm.asm's entry */
    *(u16 *)0xFEF5 = 0x0203;
#ifdef FM_SOUND
    *(u8 *)0x0012 = 53;                         /* (tk: the first tick's samples, sndf.asm's TICK_N) */
    *(u8 *)0xFF95 = (u8)(4 - *(u8 *)0x0067);    /* the timer every 4 lines (the count 4 - s_k, calib's) */
#else
    *(u8 *)0x0006 = 71;                         /* (tk: the first tick's samples) */
    *(u8 *)0xFF95 = (u8)(3 - *(u8 *)0x0067);    /* the timer every 3 lines (the count 3 - s_k, calib's) */
#endif
    *(u8 *)0xFF94 = 0;
    *(u8 *)0xFF90 = 0x7C;                       /* (MMU, IRQ and FIRQ on, the constant page: r_boot's; it cannot be read) */
    *(u8 *)0xFF93 = 0x20;                       /* the timer's FIRQ */
    k = *(u8 *)0xFF93;
    *(u8 *)0xFF01 &= 0xF7;                      /* the DAC to the sound's output, the sound on */
    *(u8 *)0xFF03 &= 0xF7;
    *(u8 *)0xFF23 |= 0x08;
    S_LIVE = 1;
    asm {
        andcc   #$BF
    }
}

void c_snd_off(void)
{
    if (S_LIVE) {
        asm {
            jsr     $0200
        }
        S_LIVE = 0;
    }
}

void c_snd(u8 req)
{
    if (S_LIVE) {
        S_RQ = (u8)(0xA0 + req);                /* (A1h, A2h: a value the start's stray writes do not make) */
    }
}
#endif
