/* panels.c: the event panels (step N7c1, bank 12, docs/PLAN.md 4.7): overlay 5's CharOverlay (ovl5:1A82) for modes 0
   to 7, from the scripts' CallOverlayOp (E6h, src/rules/script.c), with its eight panels and their helpers
   (src/EOV5.C). Bank 12 is the card's thirteenth file, PANELS.BIN, read into $3E (the floor pictures' cache, as the
   camp's bank 5) by script.c before it calls r_panel; TEXT.DAT's story texts and gCharPool's nine records are the card's
   fourteenth, PANELS.DAT (tools/nrules.py panels_dat), read a byte at a time through the kernel's sector buffer (BUF,
   free while a panel is up: no view is drawn meanwhile). The panels draw through the camp's page (src/kern/menu.asm
   mserv: DrawFilledPanel, op 11; the 6 by 6 font's text, op 12; the fills), on the screen on view; the host build
   draws nothing and reads the PC's recorded input (src/rules/host/main.c, level D's O records).

   Since step N7c2 the NPC's picture over the view (DrawCharPortrait, portrait below). Not yet: a new member's face (AddPartyMember's cut from
   OUTTAKE: N7c3); an inventory open as the panel opens stays open (the PC closes it, RestorePortraitPanel). DrawText
   here handles the line end, the space and the plain characters only: no text the panels draw (TEXT.DAT's, the
   names, the code's) has the other control codes (02h, 06h, 09h, 13h) or a byte with bit 7 set. The scroll branch of
   DrawTextLine is not here either: gScrollOn is 1 throughout the panels, so a full window always calls the scroll hook
   (MessagePanel) first, which clears it */
#include "rules.h"

#define SHOWN 0
#define HIDDEN 2
#define FILL 0x84                               /* gPanelFillColour, gPanelHighlight, gPanelShadow (tools/nui.py) */
#define HILITE 0x82
#define SHADE 0x87
#define T_LEFT 8                                /* text window 9 (gRegions[9], ds:00FF): x 8, 38 columns, y 125, 63 */
#define T_TOP 125                               /* lines; the 6 by 6 font */
#define T_WIDTH 304
#define T_HEIGHT 63
#define FW 6
#define FH 6
#define POOL_AT ((u16)32 * 512)                 /* PANELS.DAT: the pool after TEXT.DAT's 32 sectors */
#define PS_CANCEL 26                            /* g_pstr's strings after the menus' 26 (nrules.py gpanel checks) */
#define PS_MORE 27
#define PS_SIX 28
#define PS_JOINS 29
#define PS_LUCK 30
#define PS_WHICH 31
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

u8 r_w9col, r_w9row, r_w9a1;                    /* gRegions[9]'s cursor and text colour, kept between panels as
                                                   SetTextWindow keeps them (set at the boot: 3, 0, 0Fh) */
s16 r_pcx, r_pcy, r_pclx, r_pcly;               /* gCursorX, gCursorY, gClickX, gClickY at the last key */
static u8 t_col, t_row, t_a1;                   /* gTextCol, gTextRow, gTextAttr1 while window 9 is the window */
static s8 r_res_pool;                           /* gResurrectedPoolChar (ds:EFC6) */
static u8 r_dcount;                             /* gDeathListCount (ds:DDE0); gDeathList (ds:F4E6) r_dlist, at most
                                                   20 here (QUIRK ovl5:0BBE: the PC's list has no limit, its picker's
                                                   names 20) */

#ifdef RULES_HOST
static char p_line[82], p_word[82];
static char p_names[220];
static s16 r_dlist[20];
#else
#define p_line ((char *)0x0200)                 /* (low RAM the view's draw lists use, free while a panel is up) */
#define p_word ((char *)0x0252)
#define p_names ((char *)0x02A4)
#define r_dlist ((s16 *)0x0380)                 /* (step N7c3: out of the rules' variables, which N7c3 needed) */
#define BUF ((u8 *)0x0400)
#define K_CON ((u8 *)0x1FA1)                    /* the camp's loop up (src/kern/inv.asm c_on): a press is the loop's
                                                   (ptr.asm pdisp), a key too, and kkey maps the camp's page back */
static u32 p_lba, n_lba;                        /* PANELS.DAT's and (step N7c2) NPCS.BIN's first sectors */
static u32 p_cur;                               /* the card's sector BUF holds (FFFFFFFFh none) */
void r_npc_row(u8 y, u8 xb, u8 n, const u8 *src);   /* (pblit.asm) */
void r_opaque_row(u8 y, u8 xb, u8 n, const u8 *src);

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
#endif

#ifndef RULES_HOST
/* the card file's first sector, from the card's directory (sector 1: 32 bytes a file, the low three bytes at +13) */
static u32 file_lba(u8 file)
{
    u8 *e;

    k_rsec(BUF, 1);
    p_cur = 1;
    e = BUF + (u16)file * 32 + 13;
    return ((u32)e[0] << 16) | ((u16)e[1] << 8) | e[2];
}
#endif

static const u8 *pstr(u8 k)
{
    return g_pstr + g_pstr_at[k];
}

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

/* WaitKeyEvent (1AAD:05D3) & 8FFh: the next key or press, the pointer (gCursorX, gCursorY) and the press's place
   (gClickX, gClickY) as it came; the CoCo's: a frame at a time, a left press 41h, a right one 42h, a key the
   kernel read; the host build's: the PC's, recorded (main.c) */
#ifndef RULES_HOST
s16 r_pkey(void)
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
#endif

/* (step N7c2) DrawCharPortrait (ovl5:00A1): the view as the panel found it (CopyRegion from page 6: here the hidden
   screen, where r_panel saved it), then the mode's picture (NPCS.BIN, tools/nbake.py npc_pictures: OUTTAKE's cells in
   the level's dither), mode 2's with the pool's character picked (gResurrectedPoolChar 0 to 5); a line at a time
   (pblit.asm), the pointer off meanwhile */
#ifndef RULES_HOST
/* a picture's lines from the card (its first sector `lba`, its offset there `at`): (line, first byte, count, then
   (mask, pixels) pairs, or with the count's 80h the pixels alone), FFh the end; read a sector at a time into BUF and
   each line drawn from there (step N7c4: a byte at a time through c_byte was too slow for the portals' frames; a
   line across two sectors put together in p_line); the caller puts the pointer off meanwhile */
static const u8 *s_p;
static u16 s_left;
static u32 s_lba;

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

static void portrait(u8 mode)
{
#ifndef RULES_HOST
    c_copy(0, 0, 0, 22, 120);
    if (mode == 2 && r_res_pool >= 0 && r_res_pool < 6) {
        mode = (u8)(8 + r_res_pool);
    }
    k_pointer_off();
    draw_rows(n_lba, (u16)(c_byte(n_lba, 2 * mode) | (u16)c_byte(n_lba, 2 * mode + 1) << 8));
    k_pointer_on();
#else
    (void)mode;
#endif
}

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

/* DrawTextLine (1DE7:03B2), window 9: a full window calls the scroll hook (MessagePanel) first; then the line at the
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

/* DrawText (1DE7:060A), window 9: the text from `s` (RAM) or, when `s` is 0, PANELS.DAT's from `at`; a word at a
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

/* MessagePanel (ovl5:025F, gTextPanelInView 0): the "MORE" box at (11Dh, BDh) to (13Bh, C5h), a key or a press on
   it (KEY_CONFIRM, the fourth, the second; a press inside the box); then the box filled and the window cleared */
static void message_panel(void)
{
    s16 key;
    u8 done;

    c_panel(0x11D, 0xBD, 0x13B, 0xC5, HILITE, SHADE, FILL);
    c_text6(0x121, 0xBF, 0x0F, 0, (const char *)pstr(PS_MORE));
#ifndef RULES_HOST
    *K_KEY = 0;                                 /* FlushKeyBuffer */
#endif
    done = 1;
    do {
        key = r_pkey() & 0x8FF;
        switch (key) {
        case K_CLICK:
        case K_CLICK2:
            if (!inside(r_pclx, r_pcly, 0x11D, 0xBD, 0x13B, 0xC5)) {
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
    c_fill(SHOWN, FILL, 0x11D, 0xBD, 0x13B, 0xC5);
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

/* ClearPanel (ovl5:021C): the text window cleared, then the panel's inside filled */
static void clear_panel(void)
{
    clear_text();
    c_fill(SHOWN, FILL, 1, 0x7A, 0x13E, 0xC7);
}

/* SelectMenu (ovl5:0455): `count` rows from place `first` (gMenuRowX, gMenuRowYOffset) under the text, each a
   DrawMenuRow (ovl5:03EF: a panel 5Eh by 8, the name centred at three pixels a character, colour 9 lit, else 0Fh),
   drawn again when the lit row moved; the pointer over a row lights it as a key comes; a press on a row picks it, a
   confirm key the lit one; 5Ch and 66h step it in the first three, 60h and 62h by three (QUIRK ovl5:0455: 62h falls
   into 60h's case); the panel cleared after */
static s8 select_menu(u8 first, u8 count, const char **names)
{
    s16 ybase, key, x, y;
    s8 sel, drawn, i;
    u8 j, row;

    ybase = T_TOP + (t_row + 1) * FH + 4;
    drawn = sel = -1;
    i = 0;
    do {
        if (drawn != i) {
            for (j = 0; j < count; j++) {
                row = (u8)(first + j);
                x = g_prow_x[row];
                y = ybase + g_prow_y[row];
                c_panel(x, (u8)y, x + 0x5E, (u8)(y + 8), HILITE, SHADE, FILL);
                c_text6(x + 0x30 - slen(names[j]) * 3, (u8)(y + 2), i == (s8)j ? 9 : 0x0F, 0, names[j]);
            }
            drawn = i;
        }
        key = r_pkey() & 0x8FF;
        for (j = 0; j < count; j++) {
            row = (u8)(first + j);
            if (inside(r_pcx, r_pcy, g_prow_x[row], g_prow_y[row] + ybase, g_prow_x[row] + 0x5E,
                       g_prow_y[row] + ybase + 8)) {
                i = (s8)j;
                break;
            }
        }
        switch (key) {
        case K_CLICK:
        case K_CLICK2:
            for (j = 0; j < count; j++) {
                row = (u8)(first + j);
                if (inside(r_pclx, r_pcly, g_prow_x[row], g_prow_y[row] + ybase, g_prow_x[row] + 0x5E,
                           g_prow_y[row] + ybase + 8)) {
                    sel = (s8)j;
                    break;
                }
            }
            break;
        case K_PREV:
            i--;
            if (i < 0) {
                i = (s8)(count - 1 > 2 ? 2 : count - 1);
            }
            break;
        case K_NEXT:
            i++;
            if (i > 2 || (s8)(count - 1) < i) {
                i = 0;
            }
            break;
        case K_DOWN:
            if (i + 3 < (s8)count) {
                i += 3;
            } else if (i - 3 > 0) {
                i -= 3;
            }
            /* fall through */
        case K_UP:
            if (i - 3 > 0) {
                i -= 3;
            } else if (i + 3 < (s8)count) {
                i += 3;
            }
            break;
        case K_CONFIRM:
        case K_CONFIRM2:
        case K_CONFIRM3:
            sel = i;
            break;
        }
    } while (sel == -1);
    clear_panel();
    return sel;
}

/* a menu of gpanel.c's: its `count` names from g_pmenu[m] */
static s8 menu(u8 first, u8 count, u8 m)
{
    const char *names[3];
    u8 k;

    for (k = 0; k < count; k++) {
        names[k] = (const char *)pstr((u8)(g_pmenu[m] + k));
    }
    return select_menu(first, count, names);
}

#define M_YESNO 0
#define M_TENDTALK 1
#define M_TENDLEAVE 2
#define M_PROPOSAL 3
#define M_HELPHIM 4
#define M_HEAL 5
#define M_HEALRES 6
#define M_ATTACK 7
#define M_KILLHER 8
#define M_SURRENDER 9
#define M_FREEHIM 10

/* RemoveCarriedItems (0D1C:01CA): each live member's items of `type` and `value` (FindCarriedSlot) freed and taken
   from their places (the hand drawn again: here the member's block, after; QUIRK 0D1C:01CA, not member 5's); and with
   the mouse on, for each, the carried item freed too when its type is `type` (whatever its value); 1 when any was */
static u8 remove_carried(s8 type, s8 value)
{
    s8 slot;
    u8 who, found;
    s16 item;

    found = 0;
    for (who = 0; who < 6; who++) {
        if (!r_member_is((s8)who, 1)) {
            continue;
        }
        while ((slot = r_find_carried(who, type, value)) != -1) {
            item = G->chars[who].items[(u8)slot];
            G->items[item].key = -1;
            G->chars[who].items[(u8)slot] = 0;
            found = 1;
            if (*K_IMODE == 0 && slot < 2 && who < 5) {
                k_member(who);
            }
            if (!r_mouse_off) {
                item = G->hdr.mouseItem;
                if (G->items[item].type == type) {
                    G->items[item].key = -1;
                    r_set_mouse_item(0);
                }
            }
        }
    }
    return found;
}

/* ChooseChar (ovl5:067B): with six members, the one to drop (RemovePartyMember), or CANCEL (0); else 1 */
static u8 choose_char(void)
{
    const char *names[7];
    u8 count, i;
    s8 sel;

    count = 0;
    for (i = 0; i < 6; i++) {
        count = (u8)(count + (G->chars[i].status & 1));
        names[i] = G->chars[i].name;
    }
    names[6] = (const char *)pstr(PS_CANCEL);
    if (count > 5) {
        clear_panel();
        draw_text((const char *)pstr(PS_SIX), 0);
        sel = select_menu(2, 7, names);
        if (sel == 6) {
            return 0;
        }
        r_disk_now();                           /* (the clock as it starts: the panel's drawing and waiting moved
                                                   it; level D's G records) */
        r_remove_member((u8)sel);
    }
    return 1;
}

/* AddPartyMember (ovl5:070E): the pool's record `which` into the first place whose member is not alive (0 when all
   are), its picture's pointer kept; the armour class; its items (places 0 to 24) copied into free records. (Its face,
   cut from OUTTAKE's row A0h: N7c3) */
static void add_member(u8 which)
{
    struct CharRec *rec;
    u8 *d, keep[4];
    u8 slot, i;
    u16 k, at;

    slot = 0;
    for (i = 0; i < 6; i++) {
        if ((G->chars[i].status & 1) == 0) {
            slot = i;
            break;
        }
    }
    rec = &G->chars[slot];
    for (i = 0; i < 4; i++) {
        keep[i] = rec->portrait[i];
    }
    d = (u8 *)rec;
    at = POOL_AT + (u16)which * sizeof(struct CharRec);
    for (k = 0; k < sizeof(struct CharRec); k++) {
        d[k] = p_byte(at + k);
    }
    for (i = 0; i < 4; i++) {
        rec->portrait[i] = keep[i];
    }
    r_armour_class(slot);
    for (i = 0; i < 0x19; i++) {
        if (rec->items[i]) {
            rec->items[i] = r_copy_item(rec->items[i]);
        }
    }
}

/* the pool record's name (the record's +02) into `d` (11 bytes) */
static const char *pool_name(u8 which, char *d)
{
    u8 k;
    u16 at;

    at = POOL_AT + (u16)which * sizeof(struct CharRec) + 2;
    for (k = 0; k < 10; k++) {
        d[k] = (char)p_byte(at + k);
    }
    d[10] = 0;
    return d;
}

/* AddCharPanel (ovl5:0828): message `which`, yes or no; yes: message `yes`, or (-1) "<name> joins the party." and
   the message panel; the pool member's bones (type 21h, value who + 1) taken from the party; then, with a place
   (ChooseChar), the member added; no: message `no` */
static void add_char_panel(u8 who, u8 which, s8 yes, u8 no)
{
    char buf[40];                               /* (gFileNameBuf: the name, then " joins the party.\r") */

    clear_panel();
    print_text(which, 0);
    switch (menu(0, 2, M_YESNO)) {
    case 0:
        if (yes != -1) {
            print_text((u8)yes, 1);
        } else {
            pool_name(who, buf);
            scat(buf, (const char *)pstr(PS_JOINS));
            draw_text(buf, 0);
            message_panel();
        }
        remove_carried(0x21, (s8)(who + 1));
        if (choose_char()) {
            add_member(who);
        }
        break;
    case 1:
        print_text(no, 1);
        break;
    }
}

/* QueueItem (ovl5:08D2): a copy of `item` on the party's cell, at a quarter of the two ahead */
static void queue_item(s16 item)
{
    s8 at;

    item = r_copy_item(item);
    at = g_pvtc[(*K_DIR & 3) * 4 + r_roll(1, 2, -1)];
    r_insert_list(&r_heads[*K_CELL], (s16)*K_CELL, item, at);
}

/* TemplePanel (ovl5:0924, mode 0): message 8; with gGameFlags 2000h "Tend his wounds"/"Leave", else with "Talk";
   tending: the add panel (Taghor, 6), 4000h; talking: message 1, 2000h, again */
static void temple(void)
{
    s8 sel;

    for (;;) {
        clear_panel();
        print_text(8, 0);
        if (G->hdr.gameFlags & 0x2000UL) {
            sel = menu(0, 2, M_TENDLEAVE);
            if (sel == 1) {
                sel = 2;
            }
        } else {
            sel = menu(2, 3, M_TENDTALK);
        }
        if (sel == 0) {
            add_char_panel(6, 0x0C, 0x17, 2);
            G->hdr.gameFlags |= 0x4000UL;
        } else if (sel == 1) {
            print_text(1, 1);
            G->hdr.gameFlags |= 0x2000UL;
            continue;
        }
        break;
    }
}

/* GiveItemPanel (ovl5:09C5): the first time (8000h) message 3 and "Hear proposal" (message 4) or "Leave" (no second
   menu); later message 0Dh; then "Help him": six potions (55: 37h) and the medallion (3Eh) on the floor, 10000h,
   message 6, the add panel (Dohrum, 7); "Leave": message 5 */
static void give_item(void)
{
    u8 second, i;
    s8 sel;

    second = 1;
    if (!(G->hdr.gameFlags & 0x8000UL)) {
        G->hdr.gameFlags |= 0x8000UL;
        print_text(3, 0);
        sel = menu(0, 2, M_PROPOSAL);
        if (sel == 0) {
            print_text(4, 0);
        } else if (sel == 1) {
            second = 0;
        }
    } else {
        print_text(0x0D, 0);
    }
    sel = second ? menu(0, 2, M_HELPHIM) : 1;
    if (sel == 0) {
        for (i = 0; i < 6; i++) {
            queue_item(0x37);
        }
        queue_item(0x3E);
        G->hdr.gameFlags |= 0x10000UL;
        print_text(6, 1);
        add_char_panel(7, 7, 0x1D, 0x1E);
    } else {
        print_text(5, 1);
    }
}

/* ItemPanelDispatch (ovl5:0B58, mode 1): the give panel until 10000h; CheckChar0F7 (ovl5:0AB1: a member whose
   portraitIndex is F7h, messages 19h and 1Ah, 80000h) until 80000h; CheckRemove6 (ovl5:0B16: the party's items of type
   6 taken, message 1Ch, item 20h on the floor, 100000h) until 100000h; none: the farewell */
static void item_panels(void)
{
    u8 done, i;

    done = 0;
    if (!(G->hdr.gameFlags & 0x10000UL)) {
        give_item();
        done = 1;
    }
    if (!(G->hdr.gameFlags & 0x80000UL)) {
        for (i = 0; i < 6; i++) {
            if ((G->chars[i].status & 1) && (u8)G->chars[i].portraitIndex == 0xF7) {
                break;
            }
        }
        if (i != 6) {
            print_text(0x19, 1);
            print_text(0x1A, 1);
            G->hdr.gameFlags |= 0x80000UL;
            done = 1;
        }
    }
    if (!(G->hdr.gameFlags & 0x100000UL)) {
        if (remove_carried(6, -1)) {
            print_text(0x1C, 1);
            queue_item(0x20);
            G->hdr.gameFlags |= 0x100000UL;
            done = 1;
        }
    }
    if (!done) {
        draw_text((const char *)pstr(PS_LUCK), 0);
        message_panel();
    }
}

/* BuildDeathList (ovl5:0BBE): the live members at -10 hit points, then every bones item the live members carry (its
   type's class 8) as minus its value */
static u8 death_list(void)
{
    struct CharRec *rec;
    u8 i, j, t;
    s16 item;

    r_dcount = 0;
    for (i = 0; i < 6; i++) {
        rec = &G->chars[i];
        if ((rec->status & 1) && rec->hp == -10 && r_dcount < 20) {
            r_dlist[r_dcount++] = i;
        }
    }
    for (i = 0; i < 6; i++) {
        rec = &G->chars[i];
        if (rec->status & 1) {
            for (j = 0; j < 0x19; j++) {
                item = rec->items[j];
                if (!item) {
                    continue;
                }
                t = (u8)G->items[item].type;
                if (t < g_pntypes && (g_pbones[t >> 3] & (1 << (t & 7))) && r_dcount < 20) {
                    r_dlist[r_dcount++] = -G->items[item].value;
                }
            }
        }
    }
    return r_dcount;
}

/* HealLoop (ovl5:0C9D): 1d3+2 cures over the members MemberIs(3) accepts, in turn: each one's poison and paralysis
   cleared, its effect flag 80h, its Slow Poison's timer (-22h); one cure of 1d8+9 (to the maximum) while it is below
   its maximum */
static void heal_loop(void)
{
    struct CharRec *rec;
    u8 i;
    s16 cures, heal;

    i = 0;
    cures = r_roll(1, 3, 2);
    while (cures && i < 6) {
        if (r_member_is((s8)i, 3)) {
            rec = &G->chars[i];
            rec->status &= 0xF9;
            rec->effectFlags &= ~0x80L;
            r_disk_now();
            r_clear_slot(i, -0x22);
            if (rec->hp < rec->maxHp) {
                cures--;
                heal = r_roll(1, 8, 9);
                if (rec->hp + heal > rec->maxHp) {
                    rec->hp = rec->maxHp;
                } else {
                    rec->hp = (s8)(rec->hp + heal);
                }
            } else {
                i++;
            }
        } else {
            i++;
        }
    }
}

/* ResurrectPicker (ovl5:0DBB): "Which should be resurrected?" over the death list's names; a member healed to its
   maximum; a pool member's bones taken, gResurrectedPoolChar, (its picture: N7c2) the add panel with no yes message */
static void resurrect_picker(void)
{
    const char *names[20];
    u8 i;
    s8 sel;
    s16 n;

    clear_panel();
    draw_text((const char *)pstr(PS_WHICH), 0);
    for (i = 0; i < r_dcount; i++) {
        if (r_dlist[i] < 0) {
            names[i] = pool_name((u8)(-r_dlist[i] - 1), p_names + 11 * i);
        } else {
            names[i] = G->chars[r_dlist[i]].name;
        }
    }
    sel = select_menu(2, r_dcount, names);
    n = r_dlist[(u8)sel];
    if (n < 0) {
        n = -n - 1;
        remove_carried(0x21, (s8)(n + 1));
        r_res_pool = (s8)n;
        portrait(2);
        add_char_panel((u8)n, (u8)(n * 2 + 0x20), -1, (u8)(n * 2 + 0x21));
    } else {
        G->chars[n].hp = G->chars[n].maxHp;
    }
}

/* ResurrectPanel (ovl5:0EB9, mode 2): before 10000h message 18h; after 20000h message 0Bh; else message 9 and "Heal
   Party", "Resurrect Dead" (with a death list) or "Leave"; healing or the picker sets 20000h */
static void resurrect(void)
{
    s8 sel;

    if (G->hdr.gameFlags & 0x10000UL) {
        if (G->hdr.gameFlags & 0x20000UL) {
            print_text(0x0B, 1);
        } else {
            print_text(9, 0);
            if (death_list()) {
                sel = menu(2, 3, M_HEALRES);
            } else {
                sel = menu(0, 2, M_HEAL);
                if (sel == 1) {
                    sel = 2;
                }
            }
            if (sel == 0) {
                heal_loop();
                G->hdr.gameFlags |= 0x20000UL;
            } else if (sel == 1) {
                resurrect_picker();
                G->hdr.gameFlags |= 0x20000UL;
            }
        }
    } else {
        print_text(0x18, 1);
    }
}

/* AttackPanel (ovl5:0F77, mode 3): message 12h, "Attack" (8000000h and 400000h, the monsters waiting in mode 8 to 5)
   or "Bribe" (the party's items of type 31h taken: message 14h and 400000h, else 13h) */
static void attack(void)
{
    u8 i;

    print_text(0x12, 0);
    switch (menu(0, 2, M_ATTACK)) {
    case 0:
        G->hdr.gameFlags |= 0x8000000UL;
        G->hdr.gameFlags |= 0x400000UL;
        for (i = 0; i < 0x1E; i++) {
            if (K_MONS[i].mode == 8) {
                K_MONS[i].mode = 5;
            }
        }
        break;
    case 1:
        if (remove_carried(0x31, -1)) {
            print_text(0x14, 1);
            G->hdr.gameFlags |= 0x400000UL;
        } else {
            print_text(0x13, 1);
        }
        break;
    }
}

/* KillHerPanel (ovl5:102C, mode 4): message 0Eh; "Kill her" 200000h, "Hear her out" message 0Fh; 800000h */
static void kill_her(void)
{
    s8 sel;

    print_text(0x0E, 0);
    sel = menu(2, 3, M_KILLHER);
    if (sel == 0) {
        G->hdr.gameFlags |= 0x200000UL;
    } else if (sel == 1) {
        print_text(0x0F, 1);
    }
    G->hdr.gameFlags |= 0x800000UL;
}

/* SurrenderPanel (ovl5:10A6, mode 5): message 10h; "Surrender": message 11h, each member's two hands' items not of
   types 33h to 38h on the party's cell (a quarter of the two ahead); 2000000h */
static void surrender(void)
{
    u8 i, j;
    s16 item;

    print_text(0x10, 0);
    if (menu(0, 2, M_SURRENDER) == 0) {
        print_text(0x11, 1);
        for (i = 0; i < 6; i++) {
            for (j = 0; j < 2; j++) {
                item = G->chars[i].items[j];
                if (item != 0 && (G->items[item].type < 0x33 || G->items[item].type > 0x38)) {
                    G->chars[i].items[j] = 0;
                    r_insert_list(&r_heads[*K_CELL], (s16)*K_CELL, item,
                                  g_pvtc[(*K_DIR & 3) * 4 + r_roll(1, 2, -1)]);
                }
            }
        }
    }
    G->hdr.gameFlags |= 0x2000000UL;
}

/* FreeHimPanel (ovl5:119E, mode 7): message 16h; "Free Him" the add panel (Keirgar, 8), "Kill Him" message 1Fh, each
   4000000h; "Leave" nothing */
static void free_him(void)
{
    print_text(0x16, 0);
    switch (menu(2, 3, M_FREEHIM)) {
    case 0:
        add_char_panel(8, 0x1B, 0x2C, 0x2D);
        break;
    case 1:
        print_text(0x1F, 1);
        break;
    default:
        return;
    }
    G->hdr.gameFlags |= 0x4000000UL;
}

/* CharOverlay (ovl5:1A82) for modes 0 to 7: the spell panel put away (RedrawPartyPanel); the panel across the
   screen's foot ((0, 79h) to (13Fh, C8h)), window 9 as the window (its cursor and colour kept from the last panel,
   its fill the panel's); the mode's panel (QUIRK ovl5:1A82: modes 5 and 6 by the jump table, 5 SurrenderPanel and 6
   QuitPanel, message 15h and 1000000h); then window 9's cursor kept, the screen's foot as it was (the hidden screen's:
   the panel draws on the one on view) with the message window emptied (PLAYFLD again), every member's block drawn
   again (RedrawCharacters), the view drawn again (DrawViewFrame) */
void r_panel(u8 mode)
{
    u8 i;

    r_res_pool = -1;
    if (r_sp_open) {
        r_spell_close();
    }
#ifndef RULES_HOST
    *K_CON = 1;
    p_lba = file_lba(13);
    n_lba = file_lba(14);
    p_cur = 0xFFFFFFFFUL;
    c_copy(1, 0, 0, 22, 120);                   /* (the view saved, CopyRegion to page 6: the hidden screen's) */
#endif
    portrait(mode);
    c_panel(0, 0x79, 0x13F, 199, HILITE, SHADE, FILL);  /* (its foot, line C8h, is past the screen: the PC's driver
                                                   clips it, the CoCo's would draw it over the program at $E000) */
    c_fill(SHOWN, FILL, 1, 199, 0x13E, 199);
    t_col = r_w9col;
    t_row = r_w9row;
    t_a1 = r_w9a1;
    switch (mode) {
    case 0:
        temple();
        break;
    case 1:
        item_panels();
        break;
    case 2:
        resurrect();
        break;
    case 3:
        attack();
        break;
    case 4:
        kill_her();
        break;
    case 6:
        print_text(0x15, 1);
        G->hdr.gameFlags |= 0x1000000UL;
        break;
    case 5:
        surrender();
        break;
    case 7:
        free_him();
        break;
    }
    r_w9col = t_col;
    r_w9row = t_row;
    r_w9a1 = t_a1;
#ifndef RULES_HOST
    *K_CON = 0;
    c_copy(0, 0, 0x79, 20, 0x4F);               /* (the foot, lines 79h to C7h, from the hidden screen, in two
                                                   halves: menu.asm mcopy takes 8 lines at a time through M_BUF,
                                                   713 bytes, so a copy is at most 22 columns wide; step N7c3: a
                                                   40-column copy here wrote over the camp's code) */
    c_copy(0, 20, 0x79, 20, 0x4F);
    c_fill(SHOWN, 0x0C, 8, 179, 279, 196);      /* the message window as PLAYFLD has it, on both screens */
    c_fill(HIDDEN, 0x0C, 8, 179, 279, 196);
#endif
    for (i = 0; i < 6; i++) {
        r_redraw(i);
    }
#ifndef RULES_HOST
    r_post();                                   /* (step N7c3) the floor's lists, which QueueItem and SurrenderPanel
                                                   changed, for that view (r_tovl 2: posted after the panel's bank) */
    *K_VIEWDIRTY = 1;                           /* (DrawViewFrame draws it at once, gViewDirty 0 after: here the
                                                   kernel's next pass does) */
#else
    *K_VIEWDIRTY = 0;
#endif
}

#ifndef RULES_HOST
/* a word of a card file (little-endian) */
static u16 c_word(u32 lba, u16 at)
{
    return (u16)(c_byte(lba, at) | (u16)c_byte(lba, at + 1) << 8);
}

/* picture k of the level's portal (tools/nbake.py portal_block: its first sector, a word at 2k of the block's) */
static u32 p_base;

static void portal_pic(u8 k)
{
    draw_rows(p_base + c_word(p_base, (u16)k * 2), 0);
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
#endif

/* (step N7c4) TileAnimation (ovl5:1204, CallOverlayOp 8): the portal's first state (block 0, the two strips 0, the
   frame's first picture) over the view (here at once: the PC dissolves it in, ShuffleGrid ovl5:1E1B, whose random
   draws script.c makes), 1Eh ticks, then gPortalAnimScript's pairs (ds:7C32, on the card after the portals' table, to
   a negative byte): the blocks and strips of the first, the frame of the second (0 the first state's), 2 ticks each. The pictures
   in the level's dither from the card (NPCS.BIN after the NPCs': the level's block, tools/nbake.py portal_block). Not
   yet: the sounds (N8) */
void r_portal(void)
{
#ifndef RULES_HOST
    u32 first;
    u16 sc, lvl, t0;
    s8 i, li;
    u8 f, lf;

    n_lba = file_lba(14);
    p_cur = 0xFFFFFFFFUL;
    first = n_lba + c_word(n_lba, 28);
    lvl = c_word(first, (u16)G->hdr.curLevel * 2);
    if (lvl == 0) {
        return;
    }
    p_base = first + lvl;
    k_pointer_off();
    portal_pic(0);
    portal_pic(5);
    portal_pic(10);
    portal_pic(15);
    wait_ticks(*K_FRAMES, 0x1E);
    li = 0;
    lf = 15;
    for (sc = 64; (i = (s8)c_byte(first, sc)) >= 0; sc += 2) {
        t0 = *K_FRAMES;
        if (i != li) {                          /* (a picture as the last step drew it is not drawn again) */
            portal_pic((u8)i);
            portal_pic((u8)(5 + i));
            portal_pic((u8)(10 + i));
            li = i;
        }
        f = (u8)(15 + (s8)c_byte(first, sc + 1));
        if (f != lf) {
            portal_pic(f);
            lf = f;
        }
        wait_ticks(t0, 2);
    }
    k_pointer_on();
    *K_VIEWDIRTY = 1;
#endif
}

