/* title.c: the start's title (step N7d1, bank 14, docs/PLAN.md 4.7 N7d): the PC's LoadItemData (ovl2:09CC) after its
   tables, LoadIntroScreen (ovl2:078D) and LoadGamePanel (ovl2:0846). It runs from TITLE.BIN, read into the level's
   pool by the common bank's r_title (startc.c) before the first level, so it has the pool to itself: its screen in
   physical blocks 4 to 7 (S_SCR, shown by the GIME from there), its variables in the level's tables' slots ($2000,
   TV). The screen and its sixteen colours are TITLE.DAT's (tools/nstart.py: the INTRO picture as LoadIntroScreen leaves
   it, window 6 cleared); the menu is drawn here as DrawOptionList (14EF:0154) and run as UpdateOptionList (14EF:0274),
   in the 8 by 8 font (gtitle.c), with the keys (the matrix read here: the kernel's loop does not run yet), the
   selected row in colour B as with no mouse (gMouseDisabled), BlinkText (14EF:0078) on the pick. LOAD GAME IN
   PROGRESS: the saved game the boot read (src/kern/fx.asm mlsave), or "Unable to load your saved game!" when the card
   has none (SAVE.DAT not there, tools/card.py); START A NEW PARTY: character creation (step N7d2); EXIT TO DOS: Disk
   BASIC (save.c r_quit). For the harness (lua/n1.lua): "T1" at $FE while the menu waits for a key, "T2" while the
   message does, 0 otherwise; $FA counts the keys taken */
#include "rules.h"

extern const u8 g_tstr[];
extern const u8 g_tstr_at[];
extern const u8 g_font8[];
extern const u8 g_tkeys[];

#ifndef RULES_HOST
#define TS_LOAD 0                               /* g_tstr's strings (tools/nrules.py TITLE_STRS) */
#define TS_UNABLE 3
#define F_SAVE 3                                /* the card's files (scripts/n1.sh: tools/card.py's order) */
#define F_TDAT 17
#define S_SCR 0x04                              /* the start's screen: physical blocks 4 to 7 */
#define S_STATE 0x39                            /* PHYS_STATE */
#define MMU5 (*(u8 *)0xFFA5)
#define MMU6 (*(u8 *)0xFFA6)
#define PIA0A (*(u8 *)0xFF00)
#define PIA0B (*(u8 *)0xFF02)
#define H_TMAGIC (*(u16 *)0x00FE)
#define H_TKEYS (*(u8 *)0x00FA)
#define KEY_CONFIRM 0x2B                        /* the PC's key numbers (UpdateOptionList's) */
#define KEY_CONFIRM2 0x3D
#define KEY_CONFIRM3 0x61
#define KEY_FIRST 0x5B
#define KEY_LAST 0x5D
#define KEY_UP 0x60
#define KEY_DOWN 0x62
#define KEY_FIRST2 0x65
#define KEY_LAST2 0x67
#define R6_LEFT 10                              /* gRegions[6]: x 80, y 168, 21 columns, 24 lines, colours 0Fh, 0Ch */
#define R6_TOP 168
#define R6_WIDTH 21
#define R6_HEIGHT 24
#define R6_A1 15
#define R6_A2 12
#define SHADOW 0x0C                             /* DrawShadowText's (082C:0898) */

/* a panel of gPanels (ds:017F): x, y (from its window), width, rows, colour A, colour B; its selected row in TV->sel */
struct tpanel {
    u8 x, y, w, h, a, b;
};

static const struct tpanel panel6 = {0, 0, 21, 3, 15, 6};
static const u8 t_keep[4] = {0xFF, 0xF0, 0x0F, 0x00};     /* a byte's bits kept where a glyph sets none, its right
                                                              pixel, its left, both */

struct tvars {
    u8 pal[16];                                 /* TITLE.DAT's header: the sixteen colours */
    u8 ui[16];                                  /* and the interface's colours' slots */
    u8 old[8];                                  /* the keys down at the last scan, by column */
    u8 sel[8];                                  /* gPanels' selected rows */
    u8 col, row;                                /* the text window's cursor (gTextCol, gTextRow) */
    char line[48], word[48];                    /* DrawText's */
    u8 sec[512];                                /* a sector */
};
#define TV ((struct tvars *)0x2000)

/* a string of g_tstr */
static const char *tstr(u8 k)
{
    return (const char *)(g_tstr + g_tstr_at[k]);
}

/* line y of the start's screen at $A000 (slots 5 and 6), its address */
static u8 *t_line(u8 y)
{
    u16 off;
    u8 pg;

    off = (u16)y * 160;
    pg = (u8)(S_SCR + (off >> 13));
    MMU5 = pg;
    MMU6 = (u8)(pg + 1);
    return (u8 *)(0xA000 + (off & 0x1FFF));
}

/* the game state at $A000 again */
static void t_state(void)
{
    MMU5 = S_STATE;
    MMU6 = (u8)(S_STATE + 1);
}

/* a frame: the next vertical sync (PIA 0's CB1 flag: no interrupt runs yet) */
static void t_frame(void)
{
    asm {
        lda     $FF02
tfr_w   lda     $FF03
        bpl     tfr_w
        lda     $FF02
    }
}

static void t_frames(u8 n)
{
    while (n != 0) {
        t_frame();
        n--;
    }
}

/* a key newly down, as the PC's key number (gtitle.c g_tkeys: the kernel's map, src/kern/inv.asm pkey), SHIFT adding
   100h; 0 none. The rows a joystick button holds low in every column are left out, as pkey does */
static u16 t_key(void)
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
    if (k != 0 && (cols[7] & 0x40)) {
        k |= 0x100;
    }
    return k;
}

/* FlushKeyBuffer: what is down now is not a press */
static void t_flush(void)
{
    t_key();
}

/* a key (WaitGameKey), "T2" for the harness while it waits */
static u16 t_wait_key(void)
{
    u16 k;

    t_flush();
    H_TMAGIC = 0x5432;
    do {
        t_frame();
        k = t_key();
    } while (k == 0);
    H_TMAGIC = 0;
    H_TKEYS++;
    return k;
}

/* gFillRect (MCGA.OVL 09F5), corners included, in interface colour c */
static void t_fill(s16 x0, u8 y0, s16 x1, u8 y1, u8 c)
{
    u8 s, b, y;
    u8 *p;
    s16 x;

    s = TV->ui[c & 15];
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

/* gDrawText (MCGA.OVL 2543) in the 8 by 8 font, colour c over what is there: CR back to x and a line down, the string's
   end or a 0 ends it (no string here reaches x 320). A glyph's line at a time: each line mapped once for the string */
static void t_text(const char *s, s16 x, u8 y, u8 c)
{
    const char *t;
    u8 *p, *q;
    u8 slot, pat, r, k, v, n;
    u16 w;
    s16 cx;

    slot = TV->ui[c & 15];
    pat = (u8)(((u16)slot << 4) | slot);
    while (*s != 0) {
        for (n = 0; s[n] != 0 && s[n] != 0x0D; n++) {
        }
        for (r = 0; r < 8; r++) {
            p = t_line((u8)(y + r));
            cx = x;
            for (t = s; t < s + n; t++) {
                w = (u16)g_font8[(u16)((u8)*t & 0x7F) * 8 + r] << ((cx & 1) ? 7 : 8);
                q = p + (cx >> 1);
                for (k = 0; k < 5; k++) {
                    v = (u8)((w >> 14) & 3);
                    if (v != 0) {
                        *q = (u8)((*q & t_keep[v]) | (pat & (u8)~t_keep[v]));
                    }
                    w <<= 2;
                    q++;
                }
                cx += 8;
            }
        }
        s += n;
        if (*s == 0x0D) {
            s++;
            y += 8;
        }
    }
    t_state();
}

/* DrawShadowText (082C:0898) */
static void t_shadow(const char *s, s16 x, u8 y, u8 c)
{
    t_text(s, x - 1, y, SHADOW);
    t_text(s, x, (u8)(y + 1), SHADOW);
    t_text(s, x - 1, (u8)(y + 1), SHADOW);
    t_text(s, x, y, c);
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

/* DrawOptionList (14EF:0154) for a panel of window 6, every entry selectable: each row with its shadow in colour A,
   the selected one again in colour B (gMouseDisabled); then FlushKeyBuffer */
static void t_draw_options(const struct tpanel *pp, u8 pn, const char **names)
{
    s16 x;
    u8 y, i;

    x = (R6_LEFT + pp->x) * 8;
    y = (u8)(R6_TOP + pp->y);
    for (i = 0; i < pp->h; i++) {
        t_shadow(names[i], x, (u8)(y + 8 * i), pp->a);
        if (i == TV->sel[pn]) {
            t_text(names[i], x, (u8)(y + 8 * i), pp->b);
        }
    }
    t_flush();
}

/* BlinkText (14EF:0078): three times colour B, two frames, colour A, two frames */
static void t_blink(const char *s, s16 x, u8 y, u8 a, u8 b)
{
    u8 i;

    for (i = 0; i < 3; i++) {
        t_text(s, x, y, b);
        t_frames(2);
        t_text(s, x, y, a);
        t_frames(2);
    }
}

/* UpdateOptionList (14EF:0274), keys only: the key moves the selected row (wrapping) or picks it; the rows that
   changed drawn again, a pick blinked. The picked entry, -1 none */
static s8 t_update_options(const struct tpanel *pp, u8 pn, const char **names)
{
    s8 row, prev, picked, last;
    u16 key;
    s16 x;
    u8 y;

    last = (s8)(pp->h - 1);
    row = prev = (s8)(TV->sel[pn] % pp->h);
    picked = -1;
    x = (R6_LEFT + pp->x) * 8;
    y = (u8)(R6_TOP + pp->y);
    key = t_key() & 0x8FF;
    if (key != 0) {
        H_TMAGIC = 0;
        H_TKEYS++;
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
    case KEY_CONFIRM:
    case KEY_CONFIRM2:
    case KEY_CONFIRM3:
        picked = row;
        break;
    default:
        break;
    }
    if (row != prev) {
        t_text(names[(u8)prev], x, (u8)(y + 8 * prev), pp->a);
        t_text(names[(u8)row], x, (u8)(y + 8 * row), pp->b);
    }
    if (picked != -1) {
        t_blink(names[(u8)picked], x, (u8)(y + 8 * row), pp->a, pp->b);
    }
    TV->sel[pn] = (u8)row;
    return picked;
}

/* the directory's entry of file f into TV->sec: its first sector, 0 when the card fails or the file is not there */
static u32 t_file(u8 f)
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

/* the palette: TITLE.DAT's, or black */
static void t_palette(u8 on)
{
    u8 i;

    for (i = 0; i < 16; i++) {
        ((u8 *)0xFFB0)[i] = on ? TV->pal[i] : 0;
    }
}

/* the screen: black, the graphics mode the game's (r_boot's: 320 by 200, 16 colours), shown from S_SCR; TITLE.DAT's
   header and screen read; its colours. 0 when the card has no TITLE.DAT */
static u8 t_screen(void)
{
    u32 at;
    u16 off;
    u8 k;

    at = t_file(F_TDAT);
    if (at == 0 || k_rsec(TV->sec, at) != 0) {
        return 0;
    }
    for (k = 0; k < 16; k++) {
        TV->pal[k] = TV->sec[k];
        TV->ui[k] = TV->sec[16 + k];
    }
    at += ((u16)TV->sec[32] << 8) | TV->sec[33];
    t_palette(0);
    *(u8 *)0xFF98 = 0x80;
    *(u8 *)0xFF99 = 0x3E;
    *(u8 *)0xFF9A = 0;
    *(u8 *)0xFF9C = 0;
    *(u8 *)0xFF9F = 0;
    *(u8 *)0xFF9D = (u8)(S_SCR * 4);
    *(u8 *)0xFF9E = 0;
    for (k = 0; k < 63; k++) {
        off = (u16)k * 512;
        MMU5 = (u8)(S_SCR + (off >> 13));
        if (k_rsec((u8 *)(0xA000 + (off & 0x1FFF)), at + k) != 0) {
            t_state();
            return 0;
        }
    }
    t_state();
    t_palette(1);
    return 1;
}
#endif

/* LoadGamePanel (ovl2:0846) over the screen LoadIntroScreen drew: 0, the saved game the boot read (the PC's LoadGame
   with gGameLoadState FFh: here src/kern/fx.asm mlsave and src/rules/enter.c r_enter's copy of the levels) */
u8 t_title(void)
{
#ifndef RULES_HOST
    const char *names[3];
    s8 sel;
    u8 i;

    r_zero((u8 *)TV, sizeof(struct tvars));     /* (the level's tables' page: what the last program left) */
    if (!t_screen()) {
        return 0;
    }
    for (i = 0; i < 3; i++) {
        names[i] = tstr((u8)(TS_LOAD + i));
    }
    for (;;) {
        t_clear6();
        t_draw_options(&panel6, 6, names);
        do {
            H_TMAGIC = 0x5431;
            t_frame();
            sel = t_update_options(&panel6, 6, names);
        } while (sel == -1);
        H_TMAGIC = 0;
        if (sel == 0) {
            if (t_file(F_SAVE) != 0) {
                break;
            }
            t_clear6();
            t_draw_text(tstr(TS_UNABLE));
            t_wait_key();
            t_clear6();
        } else if (sel == 2) {
            t_palette(0);
            r_quit();
        }
        /* START A NEW PARTY: character creation, step N7d2 */
    }
    t_palette(0);
    for (i = 0; i < 8; i++) {
        TV->old[i] = 0;
    }
#endif
    return 0;
}
