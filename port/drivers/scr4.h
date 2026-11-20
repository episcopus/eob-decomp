/* scr4.h: the screen page in the GIME's format (ports/coco3, step C7a1; docs/PHASE-C7a1.md).

   With TC_SCREEN4 page 0 (A000:0000) is not mode 13h's 64,000 bytes of colour indices but the CoCo's
   screen: 200 lines of 160 bytes, two pixels a byte, the left one the high nibble. The driver's routines
   still work on offsets y * 320 + x as MCGA.OVL does; the stores to page 0 (x86_stosb and its kin in
   asm/x86.h, the ST8 macros) go through scr4_st, which writes the nibble that the palette set's tables
   give for the colour index at that place (tools/palset.py: the panels' nearest, the background's
   nearest or its 2x2 pattern, the 3D view's pattern, by the rectangle the pixel is in). A load from page
   0 gives back the index of the palette entry nearest the register's colour (lossy; the saved
   rectangles and the copies within the screen move nibbles instead, scr4_save and friends).

   TC_SCREEN4_VERIFY (a host check, never the CoCo's): the 8-bit page stays as it was, written as before,
   and the nibble screen is kept beside it, in host memory. After every driver call scr4_verify compares
   them pixel by pixel through the tables, the pixels the game drew since the last palette change. */
#ifndef PORT_SCR4_H
#define PORT_SCR4_H

#include "tcport.h"

#ifdef TC_SCREEN4

#define SCR4_SEG 0xA000u
#define SCR4_PIXELS 64000u              /* 320 by 200 */
#define SCR4_BYTES 32000u
/* the nibble screen's 32,000 bytes start at A000:12E0, not at A000:0000: the arena holds a linear address L at
   T = L + 0D20h, so this is the start of an 8 KB block (arena block 51h), and the CoCo's screen is four whole
   blocks (ports/coco3/data/arena-map.json); from 5 it would be five. The driver's offsets stay y * 320 + x. */
#define SCR4_BASE 0x12E0u

/* a store or load of the page: segment and offset in page 0 */
static inline int scr4_hit(u16 seg, u16 off) { return seg == SCR4_SEG && off < SCR4_PIXELS; }

void scr4_st(u16 off, u8 v);            /* colour index v at offset y * 320 + x, as a nibble */
u8 scr4_ld(u16 off);                    /* the index of the palette entry nearest the nibble's register */

/* runs, for the string instructions (asm/x86.h): n pixels from offset off (off + n within the page), the colour indices
   alternating v0, v1 (v1 = v0 for a rep stosb; a rep stosw of AX gives AL, AH), or taken from the arena at seg:soff on
   (a rep movs; the source is not the screen). The same as n stores of scr4_st; on the CoCo a run goes by blocks (display.c) */
void scr4_stos(u16 off, u16 n, u8 v0, u8 v1);
void scr4_movs(u16 off, u16 n, u16 seg, u16 soff);

/* a palette set (2,336 bytes, tools/palset.py) and the DAC's colours for the inverse of the registers */
void scr4_use_set(const u8 *set, const u8 *dac);
/* the set of the palette the DAC holds, from PALSETS.BIN (the card's file on the CoCo, $TC_PALSETS on the
   host); the nibbles on the screen are mapped to the new set's nearest registers when the set changes */
void scr4_palette(const u8 *dac);

/* the nibble screen's bytes (160 a line): in the arena at A000:0000, or the host's own in the check */
u8 scr4_get(u16 i);
void scr4_put(u16 i, u8 b);

/* saved rectangles: cols 8-pixel columns of rows lines from (col, y) into the buffer at seg:off as
   nibbles, rows of cols * 4 bytes; and back. Returns the bytes. */
u16 scr4_save(u16 col, u16 y, u16 cols, u16 rows, u16 seg, u16 off);
void scr4_restore(u16 col, u16 y, u16 cols, u16 rows, u16 seg, u16 off);
/* the same buffer restored to another page: nibbles turned into indices at stride 320 */
void scr4_restore_to_page(u16 col, u16 y, u16 cols, u16 rows, u16 bseg, u16 boff, u16 pseg);
/* cols * 4 bytes a row of rows lines from (sx, sy) to (dx, dy) on the screen, a row at a time, forward */
void scr4_copy(u16 sx, u16 sy, u16 dx, u16 dy, u16 cols, u16 rows);
/* the screen to a page of indices (the nibbles turned into the nearest indices) */
void scr4_copy_to_page(u16 sx, u16 sy, u16 dx, u16 dy, u16 cols, u16 rows, u16 pseg);

#ifdef TC_SCREEN4_VERIFY
extern u8 scr4_suspend;                 /* set: the nibble side of a store is left to a native routine */
void scr4_verify(const char *where);
void scr4_note_buffer(u16 seg, u16 off, const u8 *nib, u16 n);
const u8 *scr4_find_buffer(u16 seg, u16 off);
#endif

#endif /* TC_SCREEN4 */
#endif
