/* start.h: the start's shared definitions (step N7d, docs/PLAN.md 4.7): the title (title.c, bank 14) and character
   creation (chargen.c, bank 15) run before the first level, from TITLE.BIN in the level's pool (startc.c r_title). Bank
   14 holds the drawing, the keys, the option lists and every constant string (gtitle.c); bank 15 names a string or a
   list of them by its index in g_tstr (a switched bank cannot read another's constants), and draws through bank 14's
   functions (far calls). The pages (physical blocks): the screen shown, page 0 (PC's page 0), at S_SCR; page 2 (the
   PC's page 2, where the panels are composed) at S_P2; the shapes (CHARGEN.DAT's) from S_SHAPES, read through slot 2
   ($4000). The variables at $2000 (TV: the level's tables' first page). (Step N7d4) The pointer is bank 15's (cptr.c),
   called far from bank 14's t_key */
#ifndef START_H
#define START_H

#define S_SCR 0x04
#define S_P2 0x08
#define S_SHAPES 0x0C
#define S_STATE 0x39                            /* PHYS_STATE */
#define S_TABLES 0x21                           /* PHYS_LEVEL + 1, slot 2's page while the start does not need it */
#define F_SAVE 3                                /* the card's files (scripts/n1.sh: tools/card.py's order) */
#define F_TDAT 17
#define F_CDAT 18
#define F_NEW 19                                /* NEW.DAT (step N7d3) */
#define H_TMAGIC (*(u16 *)0x00FE)               /* for the harness: "T1" a key awaited (a menu, a panel), "T2" the
                                                   message's key; 0 busy */
#define H_TKEYS (*(u8 *)0x00FA)                 /* the keys taken */
#define KEY_CONFIRM 0x2B                        /* the PC's key numbers (tools/nui.py KEY_MAP) */
#define KEY_CONFIRM2 0x3D
#define KEY_CONFIRM3 0x61
#define KEY_FIRST 0x5B
#define KEY_LAST 0x5D
#define KEY_LEFT 0x5C
#define KEY_UP 0x60
#define KEY_DOWN 0x62
#define KEY_RIGHT 0x66
#define KEY_FIRST2 0x65
#define KEY_LAST2 0x67
#define KEY_BREAK 0x6E
#define KEY_B 0x32
#define KEY_M 0x34
#define SHADOW 0x0C                             /* DrawShadowText's (082C:0898) */

/* g_tstr's strings (tools/nrules.py TITLE_STRS) */
#define TS_LOAD 0
#define TS_UNABLE 3
#define TS_PROMPT 4                             /* gStrSelectBoxPrompt (ds:61CB) */
#define TS_RACE 5                               /* gStrSelectRace, gStrSelectClass, gStrSelectAlignment */
#define TS_CLASS 6
#define TS_ALIGN 7
#define TS_RACES 8                              /* gRaceNames' twelve (ds:11AD) */
#define TS_CLASSES 20                           /* gClassNames' fifteen (ds:11DD) */
#define TS_ALIGNS 35                            /* gAlignmentNames' nine (ds:1240) */
#define TS_ABBREVS 44                           /* gAbilityAbbrevs' 8 to 13: STR to CHA (ds:115D) */
#define TS_ACHPLVL 50                           /* gStrAcHpLvlLabels (ds:6197) */
#define TS_NAME 51                              /* gStrNamePrompt (ds:626C) */
#define TS_BLANK 52                             /* gStrBlankName (ds:618C) */
#define TS_COMPLETE 53                          /* gStrPartyComplete (ds:613D) */
#define TS_ENTERING 54                          /* gStrEnteringGame (ds:6207) */

/* a panel of gPanels (ds:017F): x, y (from its window, in columns and lines), width, rows, the selected row, colour
   A, colour B */
struct tpanel {
    u8 x, y, w, h, sel, a, b;
};

struct tvars {
    u16 ticks;                                  /* the PC's clock (gTicks): 18.2 a second of the frames */
    u16 acc;                                    /* (the frames' share of a tick, in 300ths) */
    u8 freeze;                                  /* the harness's ($2004): the clock stopped, but for `budget` ($2005) */
    u8 budget;                                  /* ticks; the clock at $2000 (lua/n1.lua N1_TITLE0) */
    u16 px;                                     /* (step N7d4) the pointer (cptr.c), for the harness at $2006: x 5 * jx
                                                   (0 to 315) */
    u8 py;                                      /* ($2008) y 25 * jy / 8 (0 to 196) */
    u8 pshown;                                  /* ($2009) drawn on page 0, what it covers in `under` */
    u8 pal[16];                                 /* the start's sixteen colours (TITLE.DAT's, CHARGEN.DAT's) */
    u8 cmap[256];                               /* each VGA colour's slot (the nearest) */
    u8 old[8];                                  /* the keys down at the last scan, by column */
    struct tpanel pnl[8];                       /* gPanels */
    u8 col, row;                                /* the text window's cursor (gTextCol, gTextRow) */
    u8 dpage;                                   /* the page drawn on: 0 or 2 (gDrawPage) */
    u8 font;                                    /* t_text's: 0 the 8 by 8 font, 1 the 6 by 6 (gCurFont) */
    u8 back;                                    /* and the colour of a glyph's unset pixels, 0 none */
    u16 unhandled;                              /* the key UpdateOptionList did not take (gUnhandledOptionKey) */
    u16 shdir[72];                              /* CHARGEN.DAT's shapes: each one's offset from S_SHAPES's start */
    char line[48], word[48];                    /* DrawText's */
    u8 cbuf[160];                               /* a line of a copy */
    u8 sec[512];                                /* a sector */
    u8 c[128];                                  /* character creation's (chargen.c) */
    /* (step N7d4) the pointer (cptr.c): the stick, as the kernel reads it (src/kern/ptr.asm stick) */
    u8 jx, jy, rx, ry;                          /* the readings taken (0 to 63) and the last ones read */
    u8 pread;                                   /* the stick read since the start */
    u8 pbtn;                                    /* the buttons down at the last look (bit 0 button 1, bit 2 button 2) */
    u16 clkx;                                   /* the last press's place (gClickX, gClickY) */
    u8 clky;
    u8 ux, uy, uw, uh;                          /* where `under` came from: byte column, line, bytes, lines */
    u8 under[16 * 9];
    u8 pmask[2 * 16 * 9], pval[2 * 16 * 9];     /* the shape cut for each parity of x: a byte's bits kept, set */
};
#define TV ((struct tvars *)0x2000)
#define T_PIN(x0, y0, x1, y1) ((s16)TV->px >= (x0) && (s16)TV->px <= (x1) && TV->py >= (y0) && TV->py <= (y1))
#define KEY_CLICK 0x41                          /* (step N7d4) the buttons' keys (WaitKeyEvent's: 1AAD:0B0E) */
#define KEY_CLICK2 0x42

/* character creation's variables (TV->c) */
struct cvars {
    s8 member;                                  /* gChargenMember */
    s8 frame_index;                             /* DrawRowList's gSelectFrameIndex, gSelectFrameStep, gSelectFrameTick */
    u8 frame_step;
    u16 frame_tick;
    s8 anim_member;                             /* AnimateMemberBox's gBoxAnimMember, gBoxAnimFrame, */
    s8 anim_frame;                              /* gBoxAnimDrawnFrame, gBoxAnimNextTick */
    s8 anim_drawn;
    u16 anim_next;
    u16 ticks0;                                 /* the clock as the panel opened (for the harness) */
    u8 race[4], cls[4], align[4];
    s8 faces[4];                                /* gMemberPortraits (ds:5EAC) */
    u8 female;                                  /* gNewMemberFemale */
    s16 stmin[7], stmax[7];                     /* gStatMin, gStatMax (ds:DD04, DC98), whose seventh words are the
                                                   hit points' limits (gHpMinOrHitFlag ds:DD10, gHpMaxOrAttackTarget
                                                   ds:DCA4) */
    u8 bframe;                                  /* (step N9c) the icon the keyboard's frame is on (chargen2.c c_bframe:
                                                   0 none, which no button is), and */
    u8 bpos;                                    /* the button it is on in c_nav's screens (0 a box, 1 or 2) */
};
#define CV ((struct cvars *)TV->c)
#define FACE0 27                                /* CHARGEN.DAT's shapes: the box's ten cells, the 17 icons, the faces */

/* chargen.c (bank 15) */
void c_icon(u8 index, u8 row);
void c_icon2(u8 index);
void c_flash(u8 index);
void c_row_list(s8 index);
void c_animate(void);
u16 c_key(u8 base, u8 n);

/* chargen2.c (bank 16) */
void c_bframe(u8 icon, u8 row);
u16 c_nav(u8 view, u16 key);

/* (step N8b) character creation's sound (src/kern/sndm.asm, cptr.c): its requests and flags in the direct page */
#define F_SNDM 20                               /* SNDM.BIN */
#define S_RQ (*(u8 *)0x0030)                    /* A1h the music, A2h the click, A3h silence */
#define S_MFLAG (*(u8 *)0x0031)                 /* the music ended (WaitKeyOrPause's script flag) */
#define S_BUSY (*(u8 *)0x0032)                  /* the stick has the DAC */
#define S_LIVE (*(u8 *)0x0033)                  /* the mixer installed */
void c_snd_on(void);
void c_snd_off(void);
void c_snd(u8 req);

/* cptr.c (bank 15, step N7d4) */
u16 c_pointer(void);
void c_phide(void);
void c_pzone(s16 x0, u8 y0, s16 x1, u8 y1);
void c_pcut(void);

/* chargen2.c (bank 16) */
void c_rest(void);
void c_panel_page(u8 who, u8 mode);
void c_name(u8 who, s8 len, u8 colour);

/* title.c (bank 14) */
u8 *t_line(u8 y);
void t_state(void);
void t_frame(void);
void t_frames(u8 n);
u16 t_key(void);
void t_flush(void);
u16 t_wait_key(void);
void t_fill(s16 x0, u8 y0, s16 x1, u8 y1, u8 c);
void t_rect(s16 x1, u8 y1, s16 x2, u8 y2, u8 c);
void t_text(const char *s, s16 x, u8 y, u8 c);
void t_shadow(const char *s, s16 x, u8 y, u8 c);
void t_textk(u8 k, s16 x, u8 y, u8 c);
void t_shadowk(u8 k, s16 x, u8 y, u8 c);
u8 t_lenk(u8 k);
void t_copy(u8 sp, u8 scol, u8 sy, u8 dp, u8 dcol, u8 dy, u8 cols, u8 rows);
void t_shape(u8 k, s16 x, u8 y);
u8 t_count_mask(u8 n, u16 mask);
void t_options(u8 pn, u8 left, u8 top, u8 base, u16 mask);
s8 t_update(u8 pn, u8 left, u8 top, u8 base, u16 mask);
u32 t_file(u8 f);
u8 t_read(u32 at, u8 page, u8 n);
void t_palette(u8 on);

#endif
