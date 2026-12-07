/* title.c: the start's title and its drawing (steps N7d1, N7d2; bank 14, docs/PLAN.md 4.7 N7d): the PC's LoadItemData
   (ovl2:09CC) after its tables, LoadIntroScreen (ovl2:078D) and LoadGamePanel (ovl2:0846), and what the start draws
   with (start.h): the pages, the 8 by 8 font (gtitle.c), the keys, gFillRect, DrawRect, CopyRegion, DrawShape,
   DrawShadowText, DrawOptionList (14EF:0154), UpdateOptionList (14EF:0274), BlinkText (14EF:0078). It runs from
   TITLE.BIN, read into the level's pool by the common bank's r_title (startc.c) before the first level. The title's
   screen and colours are TITLE.DAT's (tools/nstart.py: the INTRO picture as LoadIntroScreen leaves it, window 6
   cleared); the menu runs with the keys (the matrix read here: the kernel's loop does not run yet) and (step N7d4) the
   pointer (cptr.c), the selected row in colour B (gHoverSelectsOption). LOAD GAME IN PROGRESS: the saved game the boot read (src/kern/fx.asm
   mlsave), or "Unable to load your saved game!" when the card has none (SAVE.DAT not there, tools/card.py); START A
   NEW PARTY: character creation (chargen.c, bank 15); EXIT TO DOS: Disk BASIC (save.c r_quit) */
#include "rules.h"
#include "start.h"

extern const u8 g_tstr[];
extern const u16 g_tstr_at[];
extern const u8 g_font8[];
extern const char g_credit[];                   /* (after 1.2.0) the port's line (tools/nstart.py credit) */
void t_gtab(void);
void t_glyphs(u8 *q, const char *s, u8 n, const u8 *frow, u8 gw, u8 odd, u8 pat, u8 bpat, u8 setm, u8 backm);
extern const u8 g_font6[];
extern const u8 g_tkeys[];
extern const u8 g_tpanels[];

u8 c_party(void);

#ifndef RULES_HOST
#define MMU2 (*(u8 *)0xFFA2)
#define MMU5 (*(u8 *)0xFFA5)
#define MMU6 (*(u8 *)0xFFA6)
#define PIA0A (*(u8 *)0xFF00)
#define PIA0B (*(u8 *)0xFF02)
#define R6_LEFT 10                              /* gRegions[6]: x 80, y 168, 21 columns, 24 lines, colours 0Fh, 0Ch */
#define R6_TOP 168
#define R6_WIDTH 21
#define R6_HEIGHT 24
#define R6_A1 15
#define R6_A2 12

static const u8 t_keep[4] = {0xFF, 0xF0, 0x0F, 0x00};     /* a byte's bits kept where a glyph sets none, its right
                                                              pixel, its left, both */

/* a string of g_tstr */
static const char *tstr(u8 k)
{
    return (const char *)(g_tstr + g_tstr_at[k]);
}

/* line y of the page drawn on (TV->dpage) at $A000 (slots 5 and 6), its address */
u8 *t_line(u8 y)
{
    u16 off;
    u8 pg;

    off = ((u16)y << 7) + ((u16)y << 5);        /* (y * 160 without CMOC's MUL16) */
    pg = (u8)((TV->dpage ? S_P2 : S_SCR) + (off >> 13));
    MMU5 = pg;
    MMU6 = (u8)(pg + 1);
    return (u8 *)(0xA000 + (off & 0x1FFF));
}

/* the game state at $A000 again */
void t_state(void)
{
    MMU5 = S_STATE;
    MMU6 = (u8)(S_STATE + 1);
}

/* a frame: the next vertical sync (PIA 0's CB1 flag: no interrupt runs yet); the PC's clock on by its share (18.2
   ticks a second: 91 three-hundredths a frame), or while the harness stops it, by its budget */
void t_frame(void)
{
    asm {
        lda     $FF02
tfr_w   lda     $FF03
        bpl     tfr_w
        lda     $FF02
    }
    if (TV->freeze) {
        if (TV->budget != 0) {
            TV->budget--;
            TV->ticks++;
        }
        return;
    }
    TV->acc += 91;
    while (TV->acc >= 300) {
        TV->acc -= 300;
        TV->ticks++;
    }
}

void t_frames(u8 n)
{
    while (n != 0) {
        t_frame();
        n--;
    }
}

/* the keyboard: a key newly down, as the PC's key number (gtitle.c g_tkeys: the kernel's map, src/kern/inv.asm pkey),
   SHIFT adding 100h; 0 none. The rows a joystick button holds low in every column are left out, as pkey does */
static u16 t_scan(void)
{
    u8 cols[8];
    u8 c, btn, nw, r;
    u16 k;

    PIA0B = 0xFF;
    btn = (u8)(~PIA0A & 0x7F);
    for (c = 0; c < 8; c++) {
        PIA0B = (u8)~(u8)(1 << c);
        cols[c] = (u8)(~PIA0A & 0x7F & ~btn);
    }
    PIA0B = 0xFF;
    k = 0;
    for (c = 0; c < 8 && k == 0; c++) {
        nw = (u8)(cols[c] & ~TV->old[c]);
        r = 0;
        while (nw != 0) {
            if (nw & 1) {
                k = g_tkeys[r * 8 + c];
                if (k != 0) {
                    break;
                }
            }
            nw >>= 1;
            r++;
        }
    }
    for (c = 0; c < 8; c++) {
        TV->old[c] = cols[c];
    }
    if (k >= 2 && k <= 7 && (cols[3] & 0x40)) {
        k += 0x70 - 2;                          /* ALT with 1 to 6: F1 to F6, as pkey makes them */
    }
    if (k != 0 && (cols[7] & 0x40)) {
        k |= 0x100;
    }
    return k;
}

/* a key (t_scan), else (step N7d4) a press of the mouse's buttons, 41h or 42h (cptr.c c_pointer, which shows the
   pointer where the stick is); 0 none. A key or a press takes the pointer off: what the caller draws next is not under
   it (LockHidePointer) */
u16 t_key(void)
{
    u16 k, b;

    b = c_pointer();
    k = t_scan();
    if (k == 0) {
        k = b;
    }
    if (k != 0) {
        c_phide();
    }
    return k;
}

/* FlushKeyBuffer: what is down now is not a press, a key's or a button's (the pointer not shown: what follows draws) */
void t_flush(void)
{
    t_scan();
    TV->pbtn = (u8)(~PIA0A & 0x0F);             /* (t_scan leaves every column high) */
}

/* a key or a press (WaitGameKey), "T2" for the harness while it waits (once the pointer is shown) */
u16 t_wait_key(void)
{
    u16 k;

    t_flush();
    for (;;) {
        t_frame();
        k = t_key();
        if (k != 0) {
            break;
        }
        H_TMAGIC = 0x5432;
    }
    H_TMAGIC = 0;
    H_TKEYS++;
    return k;
}

/* gFillRect (MCGA.OVL 09F5), corners included, in VGA colour c (its nearest) */
void t_fill(s16 x0, u8 y0, s16 x1, u8 y1, u8 c)
{
    u8 s, b, y;
    u8 *p;
    s16 x;

    s = TV->cmap[c];
    b = (u8)(((u16)s << 4) | s);
    for (y = y0;; y++) {
        p = t_line(y);
        x = x0;
        if (x & 1) {
            p[x >> 1] = (u8)((p[x >> 1] & 0xF0) | s);
            x++;
        }
        for (; x < x1; x += 2) {
            p[x >> 1] = b;
        }
        if (x == x1) {
            p[x >> 1] = (u8)((p[x >> 1] & 0x0F) | (u8)((u16)s << 4));
        }
        if (y == y1) {
            break;
        }
    }
    t_state();
}

/* DrawRect (082C:04C4), DrawBox (1A1F:000C) inside the screen: the top, the bottom, the left, the right */
void t_rect(s16 x1, u8 y1, s16 x2, u8 y2, u8 c)
{
    t_fill(x1, y1, x2, y1, c);
    t_fill(x1, y2, x2, y2, c);
    t_fill(x1, y1, x1, y2, c);
    t_fill(x2, y1, x2, y2, c);
}

/* gDrawText (MCGA.OVL 2543) in the font TV->font names (the 8 by 8 one, or the 6 by 6: DrawCharName's), colour c over
   what is there, a glyph's unset pixels in TV->back unless it is 0; CR back to x and a line down, the string's end or a
   0 ends it (no string here reaches x 320). A glyph's line at a time: each line mapped once for the string, its glyphs
   drawn by ttext.asm t_glyphs */
void t_text(const char *s, s16 x, u8 y, u8 c)
{
    const u8 *font;
    u8 *p;
    u8 slot, pat, bpat, r, n, gw;

    font = TV->font ? g_font6 : g_font8;
    gw = TV->font ? 6 : 8;
    slot = TV->cmap[c];
    pat = (u8)(((u16)slot << 4) | slot);
    slot = TV->cmap[TV->back];
    bpat = (u8)(((u16)slot << 4) | slot);
    while (*s != 0) {
        for (n = 0; s[n] != 0 && s[n] != 0x0D; n++) {
        }
        for (r = 0; r < gw; r++) {
            p = t_line((u8)(y + r));
            t_glyphs(p + (x >> 1), s, n, font + r, gw, (u8)(x & 1), pat, bpat, (u8)(c != 0 ? 0xFF : 0),
                  (u8)(TV->back != 0 ? 0xFF : 0));
        }
        s += n;
        if (*s == 0x0D) {
            s++;
            y += gw;
        }
    }
    t_state();
}

/* DrawShadowText (082C:0898): the first shadow's unset pixels in `back` (its colour2) unless 0 */
void t_shadow(const char *s, s16 x, u8 y, u8 c)
{
    u8 back;

    back = TV->back;
    t_text(s, x - 1, y, SHADOW);
    TV->back = 0;
    t_text(s, x, (u8)(y + 1), SHADOW);
    t_text(s, x - 1, (u8)(y + 1), SHADOW);
    t_text(s, x, y, c);
    TV->back = back;
}

/* the same with g_tstr's string k */
void t_textk(u8 k, s16 x, u8 y, u8 c)
{
    t_text(tstr(k), x, y, c);
}

void t_shadowk(u8 k, s16 x, u8 y, u8 c)
{
    t_shadow(tstr(k), x, y, c);
}

/* strlen of g_tstr's string k */
u8 t_lenk(u8 k)
{
    const char *s = tstr(k);
    u8 n;

    for (n = 0; s[n] != 0; n++) {
    }
    return n;
}

/* CopyRegion (19F3:000E): `cols` columns of 8 pixels (4 bytes) and `rows` lines from page sp (0 or 2) at (scol, sy) to
   page dp at (dcol, dy), a line at a time through TV->cbuf */
void t_copy(u8 sp, u8 scol, u8 sy, u8 dp, u8 dcol, u8 dy, u8 cols, u8 rows)
{
    u8 r, save;
    u16 n, so;

    save = TV->dpage;
    n = (u16)cols * 4;
    for (r = 0; r < rows; r++) {
        so = (((u16)(sy + r) << 7) + ((u16)(sy + r) << 5)) + (u16)scol * 4;
        TV->dpage = dp;
        if ((so & 0x1FFF) + n <= 0x2000) {     /* (the source's line in one block: slot 2, copied once) */
            MMU2 = (u8)((sp ? S_P2 : S_SCR) + (so >> 13));
            r_copy(t_line((u8)(dy + r)) + (u16)dcol * 4, (u8 *)(0x4000 + (so & 0x1FFF)), n);
            continue;
        }
        TV->dpage = sp;
        r_copy(TV->cbuf, t_line((u8)(sy + r)) + (u16)scol * 4, n);
        TV->dpage = dp;
        r_copy(t_line((u8)(dy + r)) + (u16)dcol * 4, TV->cbuf, n);
    }
    MMU2 = S_TABLES;
    TV->dpage = save;
    t_state();
}

/* DrawShape (1A29:000F) of CHARGEN.DAT's shape k at (x, y) on the page drawn on: its bytes per line and lines, then
   each line's (keep, pixels) pairs, baked for x's parity (tools/nchargen.py shape_rows); its page mapped at $4000 */
void t_shape(u8 k, s16 x, u8 y)
{
    u16 off;
    u8 *s, *p;
    u8 wb, h, r, i;

    off = TV->shdir[k];
    MMU2 = (u8)(S_SHAPES + (off >> 13));
    s = (u8 *)(0x4000 + (off & 0x1FFF));
    wb = s[0];
    h = s[1];
    s += 2;
    for (r = 0; r < h; r++) {
        p = t_line((u8)(y + r)) + (x >> 1);
        for (i = 0; i < wb; i++) {
            *p = (u8)((*p & s[0]) | s[1]);
            p++;
            s += 2;
        }
    }
    MMU2 = S_TABLES;
    t_state();
}

/* CountMaskBits (14EF:0107) */
u8 t_count_mask(u8 n, u16 mask)
{
    u8 i, c;

    c = 0;
    for (i = 0; i < n; i++) {
        if (mask & (1 << i)) {
            c++;
        }
    }
    return c;
}

/* FindMaskBit (14EF:0000): the i-th selectable entry */
static u8 t_mask_bit(u8 i, u16 mask)
{
    u8 e;

    for (e = 0; e < 16; e++) {
        if (mask & (1 << e)) {
            if (i == 0) {
                return e;
            }
            i--;
        }
    }
    return 16;
}

/* DrawOptionList (14EF:0154) for panel pn of the window at (left columns, top), its entries g_tstr's from `base`, those
   of `mask` selectable: each row with its shadow in colour A, the selected one again in colour B (gMouseDisabled);
   then FlushKeyBuffer */
void t_options(u8 pn, u8 left, u8 top, u8 base, u16 mask)
{
    struct tpanel *pp = &TV->pnl[pn];
    s16 x;
    u8 y, i, e;

    x = (s16)(left + pp->x) * 8;
    y = (u8)(top + pp->y);
    for (i = 0; i < pp->h; i++) {
        e = t_mask_bit(i, mask);
        t_shadowk((u8)(base + e), x, (u8)(y + 8 * i), pp->a);
        if (i == pp->sel) {
            t_textk((u8)(base + e), x, (u8)(y + 8 * i), pp->b);
        }
    }
    t_flush();
}

/* BlinkText (14EF:0078): three times colour B, two frames, colour A, two frames */
static void t_blink(u8 k, s16 x, u8 y, u8 a, u8 b)
{
    u8 i;

    for (i = 0; i < 3; i++) {
        t_textk(k, x, y, b);
        t_frames(2);
        t_textk(k, x, y, a);
        t_frames(2);
    }
}

/* UpdateOptionList (14EF:0274): the key moves the selected row (wrapping) or picks it; (step N7d4) the pointer over
   the list selects the row under it (gHoverSelectsOption, ds:5D1A, is 1), a press in the list picks the row pressed,
   a press elsewhere is left (TV->unhandled). The list's box: its columns, its rows of 8 lines (no spacing between them:
   DrawOptionList's 0). The rows that changed drawn again, a pick blinked. The picked entry, -1 none. For the harness:
   "T1" once a look found nothing to do (the pointer shown), the count of keys and presses taken */
s8 t_update(u8 pn, u8 left, u8 top, u8 base, u16 mask)
{
    struct tpanel *pp = &TV->pnl[pn];
    s8 row, prev, picked, last;
    u16 key;
    s16 x, x1;
    u8 y, y1;

    last = (s8)(pp->h - 1);
    row = prev = (s8)(pp->sel % pp->h);
    picked = -1;
    x = (s16)(left + pp->x) * 8;
    y = (u8)(top + pp->y);
    x1 = (s16)(x + pp->w * 8 - 1);
    y1 = (u8)(y + pp->h * 8 - 1);
    TV->unhandled = 0;
    key = t_key() & 0x8FF;
    if (key != 0) {
        H_TMAGIC = 0;
        H_TKEYS++;
    }
    if (T_PIN(x, y, x1, y1)) {
        row = (s8)((TV->py - y) >> 3);
    }
    switch (key) {
    case KEY_UP:
        row--;
        if (row < 0) {
            row = last;
        }
        break;
    case KEY_DOWN:
        row++;
        if (row > last) {
            row = 0;
        }
        break;
    case KEY_FIRST:
    case KEY_FIRST2:
        row = 0;
        break;
    case KEY_LAST:
    case KEY_LAST2:
        row = last;
        break;
    case KEY_CLICK:
    case KEY_CLICK2:
        if (TV->clkx >= (u16)x && TV->clkx <= (u16)x1 && TV->clky >= y && TV->clky <= y1) {
            row = (s8)((TV->clky - y) >> 3);
            picked = row;
            break;
        }
        TV->unhandled = key;
        break;
    case KEY_CONFIRM:
    case KEY_CONFIRM2:
    case KEY_CONFIRM3:
        picked = row;
        break;
    default:
        TV->unhandled = key;
        break;
    }
    if (row != prev) {
        c_phide();
        t_textk((u8)(base + t_mask_bit((u8)prev, mask)), x, (u8)(y + 8 * prev), pp->a);
        t_textk((u8)(base + t_mask_bit((u8)row, mask)), x, (u8)(y + 8 * row), pp->b);
    }
    if (picked != -1) {
        picked = (s8)t_mask_bit((u8)picked, mask);
        t_blink((u8)(base + picked), x, (u8)(y + 8 * row), pp->a, pp->b);
    }
    pp->sel = (u8)row;
    if (key == 0 && row == prev) {
        H_TMAGIC = 0x5431;
    }
    return picked;
}

/* ClearTextRegion (1DE7:0344) in window 6, and its cursor home */
static void t_clear6(void)
{
    t_fill(R6_LEFT * 8, R6_TOP, (R6_LEFT + R6_WIDTH) * 8 - 1, R6_TOP + R6_HEIGHT - 1, R6_A2);
    TV->col = 0;
    TV->row = 0;
}

static u8 t_len(const char *s)
{
    u8 n;

    for (n = 0; s[n] != 0; n++) {
    }
    return n;
}

static void t_cat(char *d, const char *s)
{
    while (*d != 0) {
        d++;
    }
    while ((*d++ = *s++) != 0) {
    }
}

/* DrawTextLine (1DE7:03B2) in window 6 (its scroll hook never needed here: two lines at most) */
static void t_tline(char *text, u8 newline)
{
    t_text(text, (s16)(R6_LEFT * 8 + 8 * TV->col), (u8)(R6_TOP + 8 * TV->row), R6_A1);
    if (newline) {
        TV->col = 0;
        TV->row++;
    } else {
        TV->col = (u8)(TV->col + t_len(text));
        if (R6_WIDTH * 8 - 8 < 8 * (s16)TV->col) {
            TV->col = 0;
            TV->row++;
        }
    }
    text[0] = 0;
}

/* DrawText (1DE7:060A) in window 6: a word at a time into the line, flushed as the window's width runs out (ptext.h
   draw_text's rule, the 8 by 8 font's widths) */
static void t_draw_text(const char *s)
{
    u8 len, col;
    char ch;
    char *line = TV->line, *word = TV->word;
    s16 wid = R6_WIDTH * 8;

    len = 0;
    line[0] = 0;
    col = TV->col;
    for (;;) {
        ch = *s++;
        if (ch == 0) {
            break;
        }
        if (ch == 0x0D) {
            word[len] = 0;
            if ((s16)(len + col) * 8 <= wid) {
                t_cat(line, word);
                t_tline(line, 1);
            } else {
                t_tline(line, 1);
                t_tline(word, 1);
            }
            col = len = 0;
        } else if (ch == ' ') {
            if ((s16)(len + col) * 8 <= wid) {
                if ((s16)(len + col + 1) * 8 <= wid && len + col != 0) {
                    word[len++] = ' ';
                }
                word[len] = 0;
                t_cat(line, word);
            } else {
                if ((s16)(len + 1) * 8 <= wid && len != 0) {
                    word[len++] = ' ';
                }
                word[len] = 0;
                t_tline(line, 1);
                col = 0;
                line[0] = 0;
                t_cat(line, word);
            }
            col = (u8)(col + len);
            len = 0;
        } else if ((s16)len * 8 >= wid) {
            if (line[0]) {
                t_tline(line, 1);
            }
            word[len] = 0;
            t_cat(line, word);
            t_tline(line, 1);
            col = len = 0;
            word[len++] = ch;
        } else {
            word[len++] = ch;
        }
    }
    if (len != 0 || line[0] != 0) {
        word[len] = 0;
        if (wid - 8 >= (s16)(len + col) * 8) {
            t_cat(line, word);
            t_tline(line, 0);
        } else {
            t_tline(line, 1);
            t_tline(word, 0);
        }
    }
}

/* the directory's entry of file f into TV->sec: its first sector, 0 when the card fails or the file is not there */
u32 t_file(u8 f)
{
    u8 *e;

    if (k_rsec(TV->sec, 1 + f / 16) != 0) {
        return 0;
    }
    e = TV->sec + (f % 16) * 32;
    if (!(e[22] & 1)) {
        return 0;
    }
    return ((u32)e[13] << 16) | ((u16)e[14] << 8) | e[15];
}

/* n sectors from `at` into the physical blocks from `page` on, each through slot 5; 1 read */
u8 t_read(u32 at, u8 page, u8 n)
{
    u16 off;
    u8 k;

    for (k = 0; k < n; k++) {
        off = (u16)(k & 15) * 512;
        MMU5 = (u8)(page + (k >> 4));
        if (k_rsec((u8 *)(0xA000 + off), at + k) != 0) {
            t_state();
            return 0;
        }
    }
    t_state();
    return 1;
}

/* the palette: the start's, or black */
void t_palette(u8 on)
{
    u8 i;

    for (i = 0; i < 16; i++) {
        ((u8 *)0xFFB0)[i] = on ? TV->pal[i] : 0;
    }
    if (on) {
        c_pcut();                               /* (step N7d4) the pointer in these colours */
    } else {
        TV->pshown = 0;                         /* (a new screen comes: what the pointer covered goes with the old) */
    }
}

/* the screen: black, the graphics mode the game's (r_boot's: 320 by 200, 16 colours), shown from S_SCR; TITLE.DAT's
   header and screen read; its colours. 0 when the card has no TITLE.DAT */
static u8 t_screen(void)
{
    u32 at;
    u8 k;

    at = t_file(F_TDAT);
    if (at == 0 || k_rsec(TV->sec, at) != 0) {
        return 0;
    }
    for (k = 0; k < 16; k++) {
        TV->pal[k] = TV->sec[k];
    }
    r_copy(TV->cmap, TV->sec + 16, 256);
    at += ((u16)TV->sec[272] << 8) | TV->sec[273];
    t_palette(0);
    *(u8 *)0xFF98 = 0x80;
    *(u8 *)0xFF99 = 0x3E;
    *(u8 *)0xFF9A = 0;
    *(u8 *)0xFF9C = 0;
    *(u8 *)0xFF9F = 0;
    *(u8 *)0xFF9D = (u8)(S_SCR * 4);
    *(u8 *)0xFF9E = 0;
    if (!t_read(at, S_SCR, 63)) {
        return 0;
    }
    t_palette(1);
    return 1;
}
#endif

/* LoadGamePanel (ovl2:0846) over the screen LoadIntroScreen drew: 0, the saved game the boot read (the PC's LoadGame
   with gGameLoadState FFh: here src/kern/fx.asm mlsave and src/rules/enter.c r_enter's copy of the levels) */
u8 t_title(void)
{
#ifndef RULES_HOST
    s8 sel;
    u8 i;

    r_zero((u8 *)TV, sizeof(struct tvars));     /* (the level's tables' page: what the last program left) */
    t_gtab();                                   /* (the text's tables, past the variables: ttext.asm) */
    r_copy((u8 *)TV->pnl, g_tpanels, sizeof(TV->pnl));
    for (;;) {
        if (!t_screen()) {
            return 0;
        }
        for (i = 0; g_credit[i] != 0; i++) {    /* (after the host's play of 1.2.0) the version and the port's author, a
                                                   DEVIATION as the poolrad port's credits: centred in the menu's
                                                   style on lines 0 to 7, the only band of eight free across the
                                                   screen (tools/nstart.py credit) */
        }
        t_shadow(g_credit, (s16)(160 - 4 * (s16)i), 0, 15);
        for (;;) {
            t_clear6();
            t_options(6, R6_LEFT, R6_TOP, TS_LOAD, 0xFFFF);
            do {
                t_frame();
                sel = t_update(6, R6_LEFT, R6_TOP, TS_LOAD, 0xFFFF);
                if (TV->unhandled == KEY_M) {   /* (step N9b) the mouse off, or on again: the CoCo's own, the PC's is
                                                   asked for by its command line (src/E07C8.C) */
                    r_mouse_off = !r_mouse_off;
                    TV->unhandled = 0;
                }
            } while (sel == -1);
            H_TMAGIC = 0;
            if (sel != 0) {
                break;
            }
            if (t_file(F_SAVE) != 0) {
                t_palette(0);
                return 0;
            }
            t_clear6();
            t_draw_text(tstr(TS_UNABLE));
            t_wait_key();
            t_clear6();
        }
        if (sel == 2) {
            t_palette(0);
            r_quit();
        }
        if (c_party()) {                        /* START A NEW PARTY: RunCharacterPanel, then the new game (N7d3) */
            t_palette(0);
            return 1;
        }
        for (i = 0; i < 8; i++) {
            TV->old[i] = 0;
        }
    }
#else
    return 0;
#endif
}
