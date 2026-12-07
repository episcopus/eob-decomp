/* ptext.h: the event panels' text and pictures (step N7c4b: out of panels.c, so bank 12, panels.c, and bank 13,
   ending.c, each have them): the card's files a byte at a time (c_byte, p_byte: PANELS.DAT), the camp's page's
   drawing (c_panel: DrawFilledPanel; c_text6: the 6 by 6 font), WaitKeyEvent (pkey), a picture's lines from the card
   (draw_rows), and the text window's DrawText, DrawTextLine, ClearTextRegion, MessagePanel and PrintTableString
   (src/EOV5.C, src/E1DE7.C). The includer defines the text window (T_LEFT, T_TOP, T_WIDTH, T_HEIGHT, in pixels), the
   MORE box (M_L, M_T, M_R, M_B) and its word (MORE_STR). DrawText here handles the line end, the space and the plain
   characters only: no text the panels draw (TEXT.DAT's, the names, the code's) has the other control codes (02h, 06h,
   09h, 13h) or a byte with bit 7 set. The scroll branch of DrawTextLine is not here either: gScrollOn is 1 while
   these draw, so a full window always calls the scroll hook (MessagePanel) first, which clears it. The variables are
   panels.c's (PTEXT_VARS), ending.c's too: the rules' variables have no room for two sets, and bank 13 runs only once
   no panel is up */

#define SHOWN 0
#define HIDDEN 2
#define FILL 0x84                               /* gPanelFillColour, gPanelHighlight, gPanelShadow (tools/nui.py) */
#define HILITE 0x82
#define SHADE 0x87
#define FW 6
#define FH 6
#define K_CONFIRM 0x2B
#define K_CONFIRM2 0x3D
#define K_CONFIRM3 0x61
#define K_CONFIRM4 0x34
#define K_CLICK 0x41
#define K_CLICK2 0x42
#define K_PREV 0x5C
#define K_UP 0x60
#define K_DOWN 0x62
#define K_NEXT 0x66

#ifdef PTEXT_VARS
#define PT_VAR
#else
#define PT_VAR extern
#endif
PT_VAR u8 t_col, t_row, t_a1;                   /* gTextCol, gTextRow, gTextAttr1 while the window is the window */

#ifdef RULES_HOST
static char p_line[82], p_word[82];
#define pkey r_pkey                             /* (the PC's recorded keys: src/rules/host/main.c) */
#else
#define p_line ((char *)0x0200)                 /* (low RAM the view's draw lists use, free while a panel is up) */
#define p_word ((char *)0x0252)
#define BUF ((u8 *)0x0400)
#define NPC_PORTALS 28                          /* NPCS.BIN's header (tools/nbake.py cmd_levels): after the 14 pictures'
                                                   words, the portals' first sector, then (step N7c4b) the ending's */
#define NPC_ENDING 30
#define K_CON ((u8 *)0x1FA1)                    /* the camp's loop up (src/kern/inv.asm c_on): a press is the loop's
                                                   (ptr.asm pdisp), a key too, and kkey maps the camp's page back */
PT_VAR u32 p_lba, n_lba;                        /* PANELS.DAT's and (step N7c2) NPCS.BIN's first sectors */
PT_VAR u32 p_cur;                               /* the card's sector BUF holds (FFFFFFFFh none) */
void r_npc_row(u8 y, u8 xb, u8 n, const u8 *src);   /* (pblit.asm) */
void r_opaque_row(u8 y, u8 xb, u8 n, const u8 *src);
void r_restore_row(u8 y, u8 xb, u8 n);

/* a card file's byte at `at` from its first sector `base`, through BUF */
static u8 c_byte(u32 base, u16 at)
{
    u32 lba;

    lba = base + (at >> 9);
    if (lba != p_cur) {
        p_cur = lba;
        k_rsec(BUF, lba);
    }
    return BUF[at & 511];
}
/* a word of a card file (little-endian) */
static u16 c_word(u32 lba, u16 at)
{
    return (u16)(c_byte(lba, at) | (u16)c_byte(lba, at + 1) << 8);
}

/* WaitTicks: n of the PC's ticks, at 18.2 a second, 10/3 of the CoCo's frames (K_FRAMES, the vertical borders'),
   counted from t0 (the step's start: the CoCo's drawing takes most of them, the PC's next to none) */
static void wait_ticks(u16 t0, u8 n)
{
    u16 f;

    f = (u16)n * 10 / 3;
    while ((u16)(*K_FRAMES - t0) < f) {
    }
}

static u32 file_lba(u8 file)
{
    u8 *e;

    k_rsec(BUF, 1);
    p_cur = 1;
    e = BUF + (u16)file * 32 + 13;
    return ((u32)e[0] << 16) | ((u16)e[1] << 8) | e[2];
}
#endif

/* PANELS.DAT's byte at `at` (TEXT.DAT, then the pool) */
static u8 p_byte(u16 at)
{
#ifdef RULES_HOST
    return g_pdat[at];
#else
    return c_byte(p_lba, at);
#endif
}

/* the camp's page's drawing (src/kern/menu.asm mserv) */
static void c_panel(s16 x1, u8 y1, s16 x2, u8 y2, u8 hi, u8 sh, u8 fill)
{
#ifndef RULES_HOST
    u8 b[11];

    b[0] = 11;
    b[1] = (u8)((u16)x1 >> 8);
    b[2] = (u8)x1;
    b[3] = y1;
    b[4] = (u8)((u16)x2 >> 8);
    b[5] = (u8)x2;
    b[6] = y2;
    b[7] = hi;
    b[8] = sh;
    b[9] = fill;
    b[10] = SHOWN;
    k_camp(b);
#else
    (void)x1; (void)y1; (void)x2; (void)y2; (void)hi; (void)sh; (void)fill;
#endif
}

static void c_text6(s16 x, u8 y, u8 colour, u8 back, const char *s)
{
#ifndef RULES_HOST
    u8 b[100];
    u8 k;

    b[0] = 12;
    b[1] = SHOWN;
    b[2] = colour;
    b[3] = back;
    b[4] = (u8)((u16)x >> 8);
    b[5] = (u8)x;
    b[6] = y;
    for (k = 0; s[k] != 0 && k < 90; k++) {
        b[7 + k] = (u8)s[k];
    }
    b[7 + k] = 0;
    k_camp(b);
#else
    (void)x; (void)y; (void)colour; (void)back; (void)s;
#endif
}

#ifndef RULES_HOST
/* WaitKeyEvent (1AAD:05D3) & 8FFh: the next key or press, the pointer (gCursorX, gCursorY) and the press's place
   (gClickX, gClickY) as it came; the CoCo's: a frame at a time, a left press 41h, a right one 42h, a key the
   kernel read; the host build's: the PC's, recorded (main.c) */
static s16 pkey(void)
{
    u8 p;
    u16 key;

    for (;;) {
        p = c_input(1);
        r_pcx = (s16)*K_PX;
        r_pcy = (s16)*K_PY;
        key = *K_KEY;
        if (key != 0) {
            *K_KEY = 0;
            return (s16)(key & 0x8FF);
        }
        if (p != 0) {
            r_pclx = r_pcx;
            r_pcly = r_pcy;
            return p == 1 ? K_CLICK : K_CLICK2;
        }
    }
}

/* a picture's lines from the card (its first sector `lba`, its offset there `at`): (line, first byte, count, then
   (mask, pixels) pairs, or with the count's 80h the pixels alone), FFh the end; read a sector at a time into BUF and
   each line drawn from there (step N7c4: a byte at a time through c_byte was too slow for the portals' frames; a
   line across two sectors put together in p_line); (step N7c4b) a line with 80h, n bytes of the hidden screen's line
   put back (r_restore_row) before what is drawn over it; the caller puts the pointer off meanwhile */
PT_VAR const u8 *s_p;
PT_VAR u16 s_left;
PT_VAR u32 s_lba;

static u8 s_byte(void)
{
    if (s_left == 0) {
        k_rsec(BUF, s_lba++);
        s_p = BUF;
        s_left = 512;
    }
    s_left--;
    return *s_p++;
}

static void draw_rows(u32 lba, u16 at)
{
    const u8 *src;
    u16 k, size;
    u8 y, xb, n, op;

    s_lba = lba + (at >> 9);
    k_rsec(BUF, s_lba++);
    p_cur = 0xFFFFFFFFUL;                       /* (BUF no longer c_byte's sector) */
    s_p = BUF + (at & 511);
    s_left = 512 - (at & 511);
    for (;;) {
        y = s_byte();
        if (y == 0xFF) {
            break;
        }
        xb = s_byte();
        n = s_byte();
        if (y & 0x80) {
            r_restore_row(y & 0x7F, xb, n);
            continue;
        }
        op = n & 0x80;
        n &= 0x7F;
        size = op ? (u16)n : (u16)n * 2;
        if (s_left >= size) {
            src = s_p;
            s_p += size;
            s_left -= size;
        } else {
            for (k = 0; k < size; k++) {
                p_line[k] = (char)s_byte();
            }
            src = (const u8 *)p_line;
        }
        if (op) {
            r_opaque_row(y, xb, n, src);
        } else {
            r_npc_row(y, xb, n, src);
        }
    }
}
#endif

/* IsPointInsideRect (082C:0613): both edges in */
static u8 inside(s16 x, s16 y, s16 l, s16 t, s16 r, s16 b)
{
    return (u8)(l <= x && x <= r && t <= y && y <= b);
}

static u8 slen(const char *s)
{
    u8 n;

    for (n = 0; s[n] != 0; n++) {
    }
    return n;
}

static void scat(char *d, const char *s)
{
    d += slen(d);
    while ((*d++ = *s++) != 0) {
    }
}

/* ClearTextRegion (1DE7:0344) for window 9: the window filled (one pixel short on the right and the foot), the
   cursor at the start */
static void clear_text(void)
{
    c_fill(SHOWN, FILL, T_LEFT, T_TOP, T_LEFT + T_WIDTH - 1, T_TOP + T_HEIGHT - 1);
    t_col = 0;
    t_row = 0;
}

static void message_panel(void);

/* DrawTextLine (1DE7:03B2), the text window: a full window calls the scroll hook (MessagePanel) first; then the line at the
   cursor, and the cursor on: to the next row, or along it (to the next when it no longer fits) */
static void text_line(char *text, u8 newline)
{
    if (FH * t_row > T_HEIGHT - FH) {
        message_panel();
    }
    c_text6(T_LEFT + FW * t_col, (u8)(T_TOP + FH * t_row), t_a1, FILL, text);
    if (newline) {
        t_col = 0;
        t_row++;
    } else {
        t_col = (u8)(t_col + slen(text));
        if (T_WIDTH - FW < FW * t_col) {
            t_col = 0;
            t_row++;
        }
    }
    text[0] = 0;
}

/* DrawText (1DE7:060A), the text window: the text from `s` (RAM) or, when `s` is 0, PANELS.DAT's from `at`; a word at a
   time into the line, flushed through text_line as the window's width runs out, at a line end and at the end */
static void draw_text(const char *s, u16 at)
{
    u8 len, col;
    char ch;
    char *line = p_line, *word = p_word;

#ifdef RULES_HOST
    k_msg(s != 0 ? s : (const char *)g_pdat + at);   /* (level D: what DrawText was given, as the probe has it) */
#endif
    len = 0;
    line[0] = 0;
    col = t_col;
    for (;;) {
        ch = s != 0 ? *s++ : (char)p_byte(at++);
        if (ch == 0) {
            break;
        }
        if (ch == 0x0D) {
            word[len] = 0;
            if ((u16)(len + col) * FW <= T_WIDTH) {
                scat(line, word);
                text_line(line, 1);
            } else {
                text_line(line, 1);
                text_line(word, 1);
            }
            col = len = 0;
        } else if (ch == ' ') {
            if ((u16)(len + col) * FW <= T_WIDTH) {
                if ((u16)(len + col + 1) * FW <= T_WIDTH && len + col != 0) {
                    word[len++] = ' ';
                }
                word[len] = 0;
                scat(line, word);
            } else {
                if ((u16)(len + 1) * FW <= T_WIDTH && len != 0) {
                    word[len++] = ' ';
                }
                word[len] = 0;
                text_line(line, 1);
                col = 0;
                line[0] = 0;
                scat(line, word);
            }
            col = (u8)(col + len);
            len = 0;
        } else if ((u16)len * FW >= T_WIDTH) {
            if (line[0]) {
                text_line(line, 1);
            }
            word[len] = 0;
            scat(line, word);
            text_line(line, 1);
            col = len = 0;
            word[len++] = ch;
        } else {
            word[len++] = ch;
        }
    }
    if (len != 0 || line[0] != 0) {
        word[len] = 0;
        if (T_WIDTH - FW >= (s16)((u16)(len + col) * FW)) {
            scat(line, word);
            text_line(line, 0);
        } else {
            text_line(line, 1);
            text_line(word, 0);
        }
    }
}

/* MessagePanel (ovl5:025F): the "MORE" box (M_L, M_T to M_R, M_B: gTextPanelInView 0, the panels', (11Dh, BDh) to
   (13Bh, C5h); 1, WinnerPanel's, (8Bh, A2h) to (A9h, AAh)), a key or a press on it (KEY_CONFIRM, the fourth, the
   second; a press inside the box); then the box filled and the window cleared */
static void message_panel(void)
{
    s16 key;
    u8 done;

    c_panel(M_L, M_T, M_R, M_B, HILITE, SHADE, FILL);
    c_text6(M_L + 4, M_T + 2, 0x0F, 0, MORE_STR);
#ifndef RULES_HOST
    K_FLUSH();                                  /* FlushKeyBuffer */
#endif
    done = 1;
    do {
        key = pkey() & 0x8FF;
        switch (key) {
        case K_CLICK:
        case K_CLICK2:
            if (!inside(r_pclx, r_pcly, M_L, M_T, M_R, M_B)) {
                break;
            }
            /* fall through */
        case K_CONFIRM:
        case K_CONFIRM4:
        case K_CONFIRM2:
            done = 0;
            break;
        }
    } while (done);
    c_fill(SHOWN, FILL, M_L, M_T, M_R, M_B);
    clear_text();
}

/* PrintTableString (ovl5:03A9): TEXT.DAT's string `index` (1-based: the word at index - 1 its offset), then, when
   `flag`, the message panel */
static void print_text(u8 index, u8 flag)
{
    u16 k;

    k = (u16)(index - 1) * 2;
    draw_text(0, (u16)(p_byte(k) | (u16)p_byte(k + 1) << 8));
    if (flag) {
        message_panel();
    }
}
