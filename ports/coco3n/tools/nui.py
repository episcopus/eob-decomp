#!/usr/bin/env python3
"""nui.py: the model of the play screen's party blocks (step N4), the decomp's drawing transcribed as
nbake.py's model_map transcribes BuildViewBlockMap.

`EnterMapScreen` (0ACD:0F72, src/E0ACD.C) loads PLAYFLD to the screen (page 0) and INVENT to page 2,
selects the 6 by 6 font, sets gDrawPage to 0 and calls `RedrawCharacters` (0D1C:0583), which calls
`RedrawMember` (1547:0991) for members 0 to 5; then `DrawViewFrame(1)` draws the view and the compass.
RedrawMember returns for a member without status bit 0 (`MemberIs(who, 1)`, 0D1C:0670). With gPanelMode 0
(src/E1547.C, case 0) it composes the member's 64 by 50 block on page 2 at column gMemberBlockCol (1 or
10, ds:5D4B) and line gMemberBlockY (2, 54, 106, ds:5D4F), and copies it to the screen at column
gMemberScreenCol (23 or 32, ds:5D4D):

  1. the background: INVENT's pieces at column 22, line 168 (24 lines) and column 30, line 168 (26
     lines), each 8 columns wide (`CopyRegion(0x16, 0xA8, ..)`, `CopyRegion(0x1E, 0xA8, ..)`, page 2 to 2)
  2. gDrawPage = 2; the name at (x + 2, y + 2), colour 0Ch (8 when status bit 1 or 2 is set), background
     gPanelFillColour; "Swapping" in colour 8 while the member is gMovingMember (-1 after a load)
  3. DrawMemberPortrait (1547:0544): the portrait shape at (gPortraitX, gPortraitY) (ds:5D2C, 5D2E); the
     dead face at hp -10; a fill in 0Ch for effectFlags bit 2; the unconscious face over it at hp < 1
  4. DrawHandSlot (1547:07E7) for hands 0 and 1 at (gHandSlotX, gHandSlotY[(who & 6) + hand]) (ds:5D31,
     5D33): DrawFilledPanel (082C:09D5) 31 by 16 in gPanelHighlight, gPanelShadow, gPanelFillColour; the
     result label (DrawActionLabel, 1547:0642) when lastAction[hand] is set, else the item's icon
     (DrawItemIcon, 0D1C:070F) or gEmptySlotIcons[hand] at x + 8, then gHandShadeIcon over the slot when
     m1E has the hand's bit, CanUseHand (0D1C:07DB) is 0, hp <= 0 or status bit 2 is set
  5. DrawMemberHp (1547:033F): with gBarGraphsOn, "HP" and DrawRatioBar (1547:028C); without, the text
     "%3d of %-3d" (hp, maxHp) at (gHpLineX - 13, gHpLineY - 1) (ds:5D24, 5D26), colour 0Ch on the fill
  6. DrawMemberFrame (1547:0009): four lines, or the outline and hatch rectangles of the spell states
  7. lastDamage > 0: gThrownIcon3 at (x + 13, y + 30) and the number, centred on x + 34, at y + 42
  8. gDrawPage back to 0, and `CopyRegion(x >> 3, y, gMemberScreenCol, y, 8, 0x32, 2, 0)`.

The routines that draw with gDrawPage 0 add 0B0h to x; inside RedrawMember the page is 2, so none does.

The primitives are the driver's (MCGA.OVL, port/drivers/): gFillRect fills its rectangle corners
included (09F5); gDrawLine draws both ends (only level and upright lines are modelled; the interface
uses no others); gDrawText (2543) draws each character & 7Fh through DrawGlyph (241E): a glyph row is
one byte a line for widths up to 8, the most significant bit leftmost, the set bits in the text colour
and the clear ones in the background unless it is 0 (transparent), so a non-zero background paints the
whole 6 by 6 cell. DrawShape (1A29:000F, MCGA.OVL 1CAB) draws a shape's pixels and skips colour 0: a
GetSpriteCell shape (4-bit codes, the colours past the sixteenth code 0, nslots.Shape) or a
GetSpriteCellRle one (the portraits, LoadGame ovl3:15B9: one byte a pixel, 0 transparent).

The pictures: the portraits are CHARGENA's cell at column (i % 10) * 4, line (i / 10) * 32, 4 columns
by 32 lines, or OUTTAKE's at column -(i + 1) * 4, line 160 for a negative portraitIndex (LoadGame).
LoadItemSheets (ovl2:0171): gItemIcons[i] is ITEMICN's cell at column (i % 20) * 2, line (i / 20) * 16,
2 by 16 (i 1 to 88), and gEmptySlotIcons (ds:DF38) is gItemIcons[85] and [86], the same array;
gThrownIcon3 and 4 are THROWN's (16, 144, 5, 24) and (16, 168, 5, 16). LoadDecorateIcons (ovl2:0577):
gDeadPortraitIcon, gUnconsciousIcon and gHandShadeIcon are DECORATE's (0, 88, 4, 32), (4, 88, 4, 32)
and (8, 88, 4, 16). The UI colours are SetUiPalette's (ovl2:0937) for VGA. gBarGraphsOn is the save's
byte at 80ECh (LoadGame; StartupAlloc's 1 is overwritten), 0 in the fixture save.

Each pixel's `kind` says what drew it last: 0 the play screen picture (PLAYFLD), 1 a solid UI colour
(a fill, a line, text), 2 a shape (DrawShape), 3 INVENT's panel art copied into a block.

  nui.py check [SHOT.png] [--out DIR]   the model against the host port's play screen for the fixture
                                        save (default: the inventory playtest's first shot), every pixel
                                        but the 3D view's; the mouse pointer is found and counted apart
  nui.py walk [DIR]                      the message window (TextWindow, step N4b) against the host's walk
                                        (tools/hostshots.py walk; default build/hostshots), after each key
  nui.py pointer [DIR]                   the pointer (draw_pointer, step N4c) against the host's shots after clicks
                                         where no node is (tools/hostshots.py pointer), the screen's edges included
  nui.py inventory [DIR] [--out DIR]     the inventory (redraw_inventory, step N4d) against the host's shots
                                         (tools/hostshots.py inventory): opened, each member's, closed, every state
  nui.py info [DIR] [--out DIR]          the character information (draw_info, step N4e), the same way
                                         (tools/hostshots.py info)

The host port (`make port`, tools/port/playtest.py) is the decomp itself, compiled: a block the model
draws as the host does is the original's.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import nslots  # noqa: E402
import wwfmt  # noqa: E402

W, H = 320, 200
SHOT = REPO / "build/port/playtest/inventory/00-start.png"
VIEW = (0, 0, 175, 119)                    # the 3D view, modelled by nbake.py and nslots.py

# SetUiPalette (ovl2:0937), the VGA branch
PANEL_FILL, PANEL_HIGHLIGHT, PANEL_SHADOW, BAR_EMPTY = 0x84, 0x82, 0x87, 0x85
ALT_FILL, FAIL_LIGHT, FAIL_SHADOW, FAIL_FILL = 0xB4, 0x11, 0x17, 0x14
GRAPHICS_CHOICE = 3                        # VGA

# src/E1547.C's data, ds:5D1C to 5D4F
HP_BAR_COLOURS = (3, 5, 8)                 # gHpBarColours
FRAME_X, FRAME_Y = (8, 80), (2, 54, 106)   # gMemberFrameX, gMemberFrameY
HP_X, HP_Y = (23, 95), (46, 98, 150)       # gHpLineX, gHpLineY
PORTRAIT_X, PORTRAIT_Y = (8, 80), (11, 63, 115)
HAND_X, HAND_Y = (40, 112), (11, 27, 63, 79, 115, 131)
BLOCK_COL, SCREEN_COL, BLOCK_Y = (1, 10), (23, 32), (2, 54, 106)

KIND_PICTURE, KIND_SOLID, KIND_SHAPE, KIND_PANEL = 0, 1, 2, 3
# a text pixel on the guard lines (tools/npal.py GUARD) is kind ("t", colour, kind): what it covers, the
# background it is drawn on or the pixel under it, for the contrast rule (npal.convert_ui)
GUARD = (120, 124)


# ---- pages and the driver's primitives

class Page:
    """a 320 by 200 page of VGA indices and, for each pixel, the kind of what drew it last"""

    def __init__(self, pix: bytes, kind: int):
        self.pix = bytearray(pix[:W * H])
        self.kind = [kind] * (W * H)

    def put(self, x, y, c, k):
        if 0 <= x < W and 0 <= y < H:
            self.pix[y * W + x] = c
            self.kind[y * W + x] = k


def fill(pg: Page, x1, y1, x2, y2, c):
    """gFillRect (MCGA.OVL 09F5): corners included; x1 or y1 past the screen, or x2 or y2 past it, fill
    nothing; negative ones are 0; x1 > x2 or y1 > y2 fill nothing"""
    if x1 >= W or y1 >= H or x2 >= W or y2 >= H:
        return
    x1, y1, x2, y2 = max(x1, 0), max(y1, 0), max(x2, 0), max(y2, 0)
    if x1 > x2 or y1 > y2:
        return
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            pg.put(x, y, c & 0xFF, KIND_SOLID)


def line(pg: Page, x1, y1, x2, y2, c):
    """gDrawLine (MCGA.OVL, DrawClippedLine) for a level or upright line: both ends drawn"""
    if y1 == y2:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            pg.put(x, y1, c & 0xFF, KIND_SOLID)
    elif x1 == x2:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            pg.put(x1, y, c & 0xFF, KIND_SOLID)
    else:
        raise NotImplementedError("nui: a slanted line (%d, %d)-(%d, %d)" % (x1, y1, x2, y2))


def rect(pg: Page, x1, y1, x2, y2, c):
    """DrawRect (082C:04C4): four lines, top, bottom, left, right"""
    line(pg, x1, y1, x2, y1, c)
    line(pg, x1, y2, x2, y2, c)
    line(pg, x1, y1, x1, y2, c)
    line(pg, x2, y1, x2, y2, c)


def filled_panel(pg: Page, x1, y1, x2, y2, a, b, fill_colour):
    """DrawFilledPanel (082C:09D5): the inside unless fill is -1, the top and right in a, the left and
    bottom in b"""
    if fill_colour != -1:
        fill(pg, x1 + 1, y1 + 1, x2 - 1, y2 - 1, fill_colour)
    line(pg, x1 + 1, y1, x2, y1, a)
    line(pg, x2, y1, x2, y2 - 1, a)
    line(pg, x1, y1, x1, y2, b)
    line(pg, x1, y2, x2, y2, b)


class Font:
    """a .FNT as LoadFont (1A47:0005) keeps it: u16 length, u16 offsets[128] (from the file's start) of
    the glyphs, the height at 102h, the width at 103h; a glyph is height rows of (width + 7) / 8 bytes"""

    def __init__(self, raw: bytes):
        self.raw = raw
        self.h, self.w = raw[0x102], raw[0x103]
        self.offs = struct.unpack_from("<128H", raw, 2)
        self.bpr = (self.w - 1) // 8 + 1

    def rows(self, ch):
        o = self.offs[ch & 0x7F]
        return [self.raw[o + r * self.bpr:o + (r + 1) * self.bpr] for r in range(self.h)]


_FONT6 = None


def font6() -> Font:
    global _FONT6
    if _FONT6 is None:
        _FONT6 = Font((REPO / "eob" / "FONT6.FNT").read_bytes())
    return _FONT6


_FONT8 = None


def font8() -> Font:
    """gFont8x8, the camp menu's (RunCampMenu's SetFont)"""
    global _FONT8
    if _FONT8 is None:
        _FONT8 = Font((REPO / "eob" / "FONT8.FNT").read_bytes())
    return _FONT8


def glyph(pg: Page, f: Font, ch, x, y, c, back):
    """DrawGlyph (MCGA.OVL 241E): not drawn past the screen; set bits in c, clear bits in back, each
    unless 0"""
    if x >= W or x + f.w > W or y >= H or y + f.h > H or not 0 < f.w <= 24:
        return
    for r, row in enumerate(f.rows(ch)):
        for i in range(f.w):
            on = row[i >> 3] & (0x80 >> (i & 7))
            if on and c:
                k = KIND_SOLID
                if GUARD[0] <= y + r < GUARD[1]:
                    at = (y + r) * W + x + i
                    k = ("t", back, KIND_SOLID) if back else ("t", pg.pix[at], pg.kind[at])
                pg.put(x + i, y + r, c, k)
            elif not on and back:
                pg.put(x + i, y + r, back, KIND_SOLID)


def text(pg: Page, f: Font, s, x, y, c, back):
    """gDrawText (MCGA.OVL 2543): CR goes back to x and down a line; a character that would pass x 320
    does the same first; ends at the string's end or when y reaches 200"""
    if isinstance(s, str):
        s = s.encode("latin-1")
    x, y = max(x, 0), max(y, 0)
    if x >= W or y >= H:
        return
    left = x
    for ch in s:
        if ch == 0:
            break
        if ch == 0x0D:
            x, y = left, y + f.h
            continue
        if x + f.w > W:
            x, y = left, y + f.h
        if y >= H:
            break
        glyph(pg, f, ch & 0x7F, x, y, c & 0xFF, back & 0xFF)
        x += f.w


class RleShape:
    """a GetSpriteCellRle shape (MCGA.OVL 0C8D) as DrawShape draws it: one byte a pixel, 0 not drawn"""

    def __init__(self, page: bytes, col: int, y: int, cols: int, rows: int):
        self.w, self.h = cols * 8, rows
        self.px = [page[(y + r) * W + col * 8 + c] or None for r in range(rows) for c in range(cols * 8)]


def shape(pg: Page, sh, x, y):
    """DrawShape (1A29:000F) in region 0, the whole screen"""
    if sh is None:
        return
    for r in range(sh.h):
        for c in range(sh.w):
            v = sh.px[r * sh.w + c]
            if v is not None:
                pg.put(x + c, y + r, v, KIND_SHAPE)


def shape4(pg: Page, sh, x, y):
    """DrawShape (MCGA.OVL 1CAB) of a 4-bit cell (format 4: GetSpriteCell's, the item icons) at (x, y) on the
    whole screen. QUIRK, its left clip (port/drivers/mcga_shape.c, L_1F23): at an odd x below 0 a row starts with
    the low nibble of the byte holding the first pixel shown and reads one byte fewer than the pixels left, so the
    row's last two pixels are not drawn; at an even x below 0, or 0 and above, the clip is the screen's"""
    last = sh.w
    if x < 0 and x & 1:
        last = -x + 1 + 2 * (((sh.w + x) >> 1) - 1)
    for r in range(sh.h):
        for c in range(min(sh.w, last)):
            v = sh.px[r * sh.w + c]
            if v is not None:
                pg.put(x + c, y + r, v, KIND_SHAPE)


def copy_region(src: Page, scol, sy, dst: Page, dcol, dy, cols, rows):
    """CopyRegion (19F3:000E): columns of 8 pixels, lines (the front end's clips are not needed here)"""
    for r in range(rows):
        if not (0 <= sy + r < H and 0 <= dy + r < H):
            continue
        s, d = (sy + r) * W + scol * 8, (dy + r) * W + dcol * 8
        dst.pix[d:d + cols * 8] = src.pix[s:s + cols * 8]
        dst.kind[d:d + cols * 8] = src.kind[s:s + cols * 8]


def picture(name: str, lv) -> bytes:
    page, _ = wwfmt.unpack(nslots.find(name + ".CPS", lv))
    return page[:W * H]


# ---- the game's state from a save

def s8(v):
    return v - 256 if v > 127 else v


class Member:
    """the fields of struct CharRec (243 bytes, whitepaper 5.1.1) the party block reads"""

    def __init__(self, raw: bytes):
        self.raw = raw
        self.status = raw[0x01]
        self.name = raw[0x02:0x0D].split(b"\0")[0]
        self.hp, self.max_hp = s8(raw[0x1B]), s8(raw[0x1C])
        self.m1e = raw[0x1E]
        self.class_index = raw[0x20]
        self.portrait_index = s8(raw[0x22])
        self.items = list(struct.unpack_from("<27h", raw, 0x77))
        self.m_df, self.m_e0 = raw[0xDF], raw[0xE0]
        self.effect_flags = struct.unpack_from("<I", raw, 0xE3)[0]
        self.food = raw[0x23]
        # the character information's (step N4e): the six stats, the strength's percentile, armour class,
        # race, alignment, the class slots' levels and experience
        self.stats = [s8(raw[o]) for o in (0x0D, 0x11, 0x13, 0x15, 0x17, 0x19)]
        self.strength_pct = s8(raw[0x0F])
        self.ac, self.race, self.alignment = s8(raw[0x1D]), s8(raw[0x1F]), s8(raw[0x21])
        self.levels = [s8(b) for b in raw[0x24:0x27]]
        self.experience = list(struct.unpack_from("<3i", raw, 0x27))
        self.dexterity = s8(raw[0x15])
        self.last_damage = s8(raw[0xE7])
        self.last_action = [s8(b) for b in raw[0xE8:0xF3]]
        self.spells = [s8(b) for b in raw[0x37:0x73]]        # (step N5g) the mage's and the cleric's 30 slots each


class Game:
    """what a save holds for the party blocks (whitepaper 5.11.1): the six records, the header at 05B2h
    (the level, the party's cell and facing, the item on the pointer, the saved levels, gPartySpellFlags
    at 05BCh), the items at 05F2h (14 bytes each: flags +2, icon +3, type +4), the options at 80EAh"""

    def __init__(self, lv, save: bytes):
        self.members = [Member(save[243 * i:243 * (i + 1)]) for i in range(6)]
        self.level, self.cell, self.facing = struct.unpack_from("<3H", save, 0x5B2)
        for i, m in enumerate(self.members):
            m.face = i                     # (step N9b) its picture, which goes with it when the members change places
        self.spell_flags = save[0x5BC]
        self.items = [save[0x5F2 + 14 * i:0x5F2 + 14 * (i + 1)] for i in range(500)]
        self.tunes_on, self.sound_on, self.bar_graphs_on = save[0x80EA:0x80ED]
        it = nslots.find("ITEMTYPE.DAT", lv)
        n = struct.unpack_from("<H", it, 0)[0]
        self.types = [it[2 + 16 * i:2 + 16 * (i + 1)] for i in range(n)]
        self.moving_member = -1            # gMovingMember: InitGameTables (ovl2:0496) sets 0FFh
        self.mouse_disabled = 0            # gMouseDisabled: the host shots are taken with a mouse
        self.inventory_member, self.cursor_slot = 0, 0   # EnterMapScreen sets gInventoryMember 0
        self.panel_mode = 0
        self.mouse_item = struct.unpack_from("<h", save, 0x5B2 + 6)[0]   # gMouseItem (the header's word 3)
        self.msgs = []                     # what the rules printed in the message window, not drawn yet (N5b3)
        self.dirty = False                 # a member's items changed by the rules (N5b3)
        self.camp = None                   # the camp menu while it is up (step N4f): a Camp
        self.tails = []                    # the members whose frame's sides RestorePortraitPanel left 2 lines longer
        # when the state comes from the program's party table (from_table): each hand's icon and CanUseHand,
        # each member's portrait slot, as the table holds them
        self.hand_icons = self.canuse = self.port = None
        # and, for the inventory (step N4d), each member's 27 places' icons, the quiver's count, the food
        self.inv_icons = self.inv_counts = self.inv_food = None

    def from_table(self, t: bytes):
        """the state the program's party table holds (src/kern/ui.asm P_ fields, written by member_record and
        changed by the harness), over the save's"""
        self.hand_icons, self.canuse, self.port = [], [], []
        for w, m in enumerate(self.members):
            r = t[MEMBER * w:MEMBER * (w + 1)]
            m.status, m.name = r[0], r[1:12].split(b"\0")[0]
            m.hp, m.max_hp, m.m1e, m.last_damage = s8(r[12]), s8(r[13]), r[14], s8(r[15])
            m.last_action = [s8(r[16]), s8(r[17])] + m.last_action[2:]
            self.hand_icons.append((r[18], r[19]))
            self.canuse.append((r[20], r[21]))
            m.effect_flags = struct.unpack_from(">H", r, 22)[0]
            m.m_df, m.m_e0 = r[24], r[25]
            self.port.append(r[26])
        self.spell_flags, self.bar_graphs_on, self.moving_member = t[192], t[193], s8(t[194])
        self.tunes_on, self.sound_on = t[195] & 1, t[195] >> 1 & 1     # the Preferences' (step N4f)
        return self

    def inv_from_table(self, t: bytes):
        """the inventories the program's table holds (src/kern/inv.inc INV, written by inventory_record)"""
        self.inv_icons = [t[INV_REC * w:INV_REC * w + 27] for w in range(6)]
        self.inv_food = [t[INV_REC * w + 27] for w in range(6)]
        self.inv_counts = [t[INV_REC * w + 28] for w in range(6)]
        return self

    def info_from_table(self, t: bytes):
        """the character information the program's table holds (src/kern/inv.inc INFO, info_record)"""
        for w, m in enumerate(self.members):
            r = t[INFO_REC * w:INFO_REC * (w + 1)]
            m.stats = [s8(v) for v in r[0:6]]
            m.strength_pct, m.ac, m.race, m.class_index, m.alignment = (s8(v) for v in r[6:11])
            m.levels = [s8(v) for v in r[11:14]]
            m.experience = list(struct.unpack_from(">3i", r, 14))
        return self

    def type_of(self, item: int) -> bytes:
        """gItemTypes[gItems[item].type] (gItems[0] for no item, as the code reads it)"""
        return self.types[self.items[item][4]]


CLASS_BASE_BITS = nslots.sbytes(0x1231, 15)    # gClassBaseBits (src/D07C8.C)


def item_class_allowed(g: Game, who: int, item: int) -> int:
    """ItemClassAllowed (0BD2:11FD): 1 for no item, else the type's class bits (m05) & the class's"""
    if item == 0:
        return 1
    return s8(g.type_of(item)[5] & CLASS_BASE_BITS[g.members[who].class_index] & 0xFF)


def can_use_hand(g: Game, who: int, flag: int) -> int:
    """CanUseHand (0D1C:07DB). gItemTypesClasses (ds:A9F5) is gItemTypes (ds:A9F0) + 5: its m01 is a
    type's byte 6, its m09 the word at byte 14"""
    m = g.members[who]
    slot0 = m.items[0]
    result0 = item_class_allowed(g, who, slot0)
    t0 = g.type_of(slot0)
    if flag == 0:
        return int(slot0 == 0 or result0 != 0)
    slot1 = m.items[1]
    result1 = item_class_allowed(g, who, slot1)
    t1 = g.type_of(slot1)
    if slot0 != 0 and s8(t0[6]) == 2:
        return 0
    if slot1 == 0:
        return 1
    if 0 < (t1[14] & 0x7F) < 4:
        return result1 if s8(t1[6]) == 0 else 0
    return result1


_NAMES = None


def item_names():
    """the names DrawItemName reads: ITEM.DAT's (gItemNames, 1F28:0000, 35 bytes each), the mage and cleric spells'
    (gMageSpellNames ds:1278 and gClericSpellNames ds:12E0, far pointers into DGROUP) and the bytes from ds:37B4,
    the ring, potion and wand names SkipStrings walks (and what follows them)"""
    global _NAMES
    if _NAMES is None:
        class L1:
            n = 1
        it = nslots.find("ITEM.DAT", L1)
        n = struct.unpack_from("<H", it, 0)[0]
        o = 2 + 14 * n
        m = struct.unpack_from("<H", it, o)[0]
        names = [it[o + 2 + 35 * k:o + 2 + 35 * (k + 1)].split(b"\0")[0] for k in range(m)]
        dg = nslots.dg()
        ptrs = struct.unpack_from("<102H", dg, 0x1278)
        spells = [dg[off:dg.index(b"\0", off)] for off in ptrs[0::2]]
        _NAMES = (names, spells, dg)
    return _NAMES


def item_name(g: Game, item: int) -> bytes:
    """DrawItemName (0BD2:05B5): the name of an item, as src/E0BD2.C writes it"""
    names, spells, dg = item_names()
    rec = g.items[item]
    first, second = names[s8(rec[0])], names[s8(rec[1])]
    cls = g.types[rec[4]][14] & 0x7F
    m0b = s8(rec[13])

    def skip(off, count):
        for _ in range(count):
            off = dg.index(b"\0", off) + 1
        return dg[off:dg.index(b"\0", off)]

    if rec[2] & 0x40 and not second:
        if cls < 4:
            if m0b:
                return (b"Cursed %s %d" % (first, m0b)) if m0b < 0 else (b"%s +%d" % (first, m0b))
            return first
        kind = {9: (b"Mage Scroll", lambda: spells[m0b]), 10: (b"Cleric Scroll", lambda: spells[26 + m0b]),
                16: (b"Ring", lambda: skip(0x37B4, m0b)), 14: (b"Potion", lambda: skip(0x37E1, m0b)),
                18: (b"Wand", lambda: skip(0x3837, m0b))}.get(cls)
        if kind:
            return b"%s of %s" % (kind[0], kind[1]())
        return first
    if rec[2] & 0x40:
        return second
    return first


# ---- the hands (step N5b3): the rules as src/rules/items.c has them, for the MAME check's clicks

HAND_SPLIT = nslots.swords(0x36B0, 6)           # gHandSplitY
SLOT_MASK = nslots.swords(0x1C8D, 35)           # gSlotItemMask
DEX_AC = nslots.swords(0x349E, 32)              # gDexArmourAdjust and what follows
CLASS_SLOTS = nslots.sbytes(0x35D4, 60)         # gClassSlotBaseClass
ARMOUR_SLOTS = nslots.sbytes(0x553E, 5)         # gArmourSlots


def set_mouse_item(g: Game, item: int):
    """SetMouseItem (07A9:010C) in the message window: the item carried, its name and " taken." printed"""
    g.mouse_item = item
    if item:
        g.msgs.append(item_name(g, item) + b" taken.\r")


def armour_class(g: Game, who: int):
    """ComputeArmourClass (0DE8:0D5E)"""
    m = g.members[who]
    c8 = lambda v: (v + 128) % 256 - 128          # noqa: E731  (a char's store)
    base = DEX_AC[m.dexterity & 31]
    ac = c8(base + 10)
    for i in range(4):
        item = m.items[ARMOUR_SLOTS[i]]
        if not item or (i == 2 and not can_use_hand(g, who, 1)):
            continue
        t = g.types[g.items[item][4]]
        if t[14] & 0x7F or not t[5] & CLASS_BASE_BITS[m.class_index] & 0xFF:
            continue
        if 1 <= i <= 2 and g.items[item][4] != 0x1B:
            continue
        ac = c8(c8(ac + s8(t[4])) - s8(g.items[item][13]))
    if s8(g.items[m.items[17]][13]) == 0:
        b25 = b26 = 0
        if m.items[25] and not g.types[g.items[m.items[25]][4]][14] & 0x7F:
            b25 = s8(g.items[m.items[25]][13])
        if m.items[26] and not g.types[g.items[m.items[26]][4]][14] & 0x7F:
            b26 = s8(g.items[m.items[26]][13])
        ac = c8(ac - max(b25, b26))
    m.ac = ac
    if s8(m.m_df) > 0:
        if m.ac > base + 6:
            m.ac = c8(base + 6)
        else:
            m.m_df = 0
    if m.effect_flags & 2 and m.ac > 4:
        m.ac = 4
    if m.effect_flags & 0x100:
        raise NotImplementedError("nui: effect flag 100h's armour class (GetClassSlot24Value)")


def swap_item(g: Game, who: int, row: int):
    """SwapSelectedItem (0BD2:0C8E)"""
    m = g.members[who]
    item = m.items[row]
    if g.items[item][2] & 0x20:
        return
    held = g.mouse_item
    mask = g.types[g.items[held][4]][0] if held else 0xFF
    if SLOT_MASK[row] & mask:
        set_mouse_item(g, item)
        m.items[row] = held
        g.dirty = True
    armour_class(g, who)


def click_hand(g: Game, slot: int, y: int, button: int):
    """ClickHandSlot (0ACD:0415): the left button takes or swaps the hand's item; the right uses it (the MAME
    check presses the left only)"""
    if not member_is(g, slot, 1):
        return
    hand = 1 if HAND_SPLIT[slot] <= y else 0
    if button != 1:
        raise NotImplementedError("nui: UseItemSlot's model (the right button on a hand)")
    swap_item(g, slot, hand)


def can_place(g: Game, item: int, who: int, row: int) -> bool:
    """CanPlaceItemInSlot (0BD2:0AF2)"""
    m = g.members[who]
    if row == 17 and item and not item_class_allowed(g, who, item):
        g.msgs.append(m.name[:11] + b" can't wear that type of armor.\r")
        return False
    if g.items[m.items[row]][2] & 0x20:
        return False
    mask = struct.unpack_from("<H", g.types[g.items[item][4]], 0)[0] if item else 0xFFFF
    if not SLOT_MASK[row] & 0xFFFF & mask:
        g.msgs.append(b"You cant put that item there.\r")
        return False
    return True


def click_slot(g: Game, slot: int):
    """ClickInventorySlot (0ACD:01C0): UseSelectedItem (0BD2:0BA0) for gInventoryMember (the quiver only empty
    with nothing carried here, as the MAME check's fixture has it)"""
    who = g.inventory_member
    m = g.members[who]
    saved, item = m.items[slot], g.mouse_item
    if not can_place(g, item, who, slot):
        return
    if slot != 16:
        set_mouse_item(g, saved)
        m.items[slot] = item
        g.dirty = True
        armour_class(g, who)
    elif item or saved:
        raise NotImplementedError("nui: the quiver's list (InsertListItem, RemoveListItem) in the model")


def eat(g: Game):
    """EatFood (0ACD:07E0) for gInventoryMember"""
    who = g.inventory_member
    m = g.members[who]
    if not member_is(g, who, 5):
        g.msgs.append(m.name[:11] + b" isn't capable of eating food!\r")
        return
    item = g.mouse_item
    if g.items[item][4] in (0x1F, 0x31):
        m.food = min(100, m.food + s8(g.items[item][13]))
        g.mouse_item = 0
        g.dirty = True
    elif item:
        g.msgs.append(b"You may only eat food!\r")


STEP_OFFSET = (-32, 1, 32, -1)                   # ClickFloorItem's stepOffset
SLOT_KIND = ((0, 1, 2, 3), (1, 3, 0, 2), (3, 2, 1, 0), (2, 0, 3, 1))   # and its slotKind


def click_floor(g: Game, slot: int):
    """ClickFloorItem (0ACD:0644) on the floor the caller gives the game (g.floor, an nslots.Floor; g.lv, g.cell,
    g.dir: where the party is): nothing without one"""
    fl = getattr(g, "floor", None)
    if fl is None:
        return
    cell, d, lv = g.cell, g.dir, g.lv
    if slot >= 2:
        cell = (cell + STEP_OFFSET[d]) & 1023
        if not lv.flags[lv.side(cell, (d + 2) & 3)] & 0x0B:
            return
    kind = SLOT_KIND[d][slot]
    if not g.mouse_item:
        item = fl.remove(cell, kind)
        if item:
            set_mouse_item(g, item)
    else:
        fl.insert(cell, g.mouse_item, kind)
        g.mouse_item = 0


def member_is(g: Game, who: int, mask: int) -> int:
    """MemberIs (0D1C:0670)"""
    m = g.members[who]
    ok = 1
    if mask & 1:
        ok &= m.status & 1
    if mask & 2:
        ok &= m.hp > -10
    if mask & 4:
        ok &= m.hp > 0
    if mask & 8:
        ok &= (m.status & 4) == 0
    if mask & 16:
        ok &= (m.status & 2) == 0
    return ok


# ---- the pictures

class Pictures:
    """the shapes the blocks draw, cut as the game cuts them"""

    def __init__(self, lv, g: Game):
        icn = picture("ITEMICN", lv)
        self.items = [None] + [nslots.Shape(icn, (i % 20) * 2, (i // 20) * 16, 2, 16) for i in range(1, 0x59)]
        self.pointer = nslots.Shape(icn, 0, 0, 2, 16)            # SetPointerShape (ovl2:0000): gItemIcons[0]
        self.empty = (self.items[0x55], self.items[0x56])       # gEmptySlotIcons, ds:DF38 = gItemIcons + 55h * 4
        thrown = picture("THROWN", lv)
        self.thrown3 = nslots.Shape(thrown, 0x10, 0x90, 5, 0x18)
        self.thrown4 = nslots.Shape(thrown, 0x10, 0xA8, 5, 0x10)
        dec = picture("DECORATE", lv)
        self.dead = nslots.Shape(dec, 0, 0x58, 4, 0x20)
        self.unconscious = nslots.Shape(dec, 4, 0x58, 4, 0x20)
        self.hand_shade = nslots.Shape(dec, 8, 0x58, 4, 0x10)
        self.compass = nb.compass_shapes()
        self.portraits = [None] * 6
        sheet = picture("CHARGENA", lv)
        for i, m in enumerate(g.members):         # (step N7c3: every member's, alive or not, as the CoCo reads a
            if m.portrait_index >= 0:              # face into a place whenever its member is: the harness's)
                p = m.portrait_index
                self.portraits[i] = RleShape(sheet, (p % 10) * 4, (p // 10) * 32, 4, 0x20)
        if any(m.portrait_index < 0 for m in g.members):
            sheet = picture("OUTTAKE", lv)
            for i, m in enumerate(g.members):
                if m.portrait_index < 0:
                    self.portraits[i] = RleShape(sheet, -(m.portrait_index + 1) * 4, 0xA0, 4, 0x20)


# ---- RedrawMember, gPanelMode 0

def draw_member_frame(pg: Page, g: Game, who: int):
    """DrawMemberFrame (1547:0009), gDrawPage 2"""
    m = g.members[who]
    colour = 3 if GRAPHICS_CHOICE == 0 else 6
    x, y = FRAME_X[who & 1], FRAME_Y[who >> 1]
    outline = bool(m.effect_flags & 0x302) or m.m_df or m.m_e0
    hatch = bool(m.effect_flags & 0x4C8) or bool(g.spell_flags & 0x30)
    if not outline and not hatch:
        line(pg, x, y, x + 0x3E, y, PANEL_HIGHLIGHT)
        line(pg, x, y + 0x31, x + 0x3E, y + 0x31, PANEL_SHADOW)
        line(pg, x, y, x, y + 0x33, 0xC)
        line(pg, x + 0x3F, y, x + 0x3F, y + 0x33, 0xC)
    elif outline and not hatch:
        rect(pg, x, y, x + 0x3F, y + 0x31, colour)
    elif hatch and not outline:
        rect(pg, x, y, x + 0x3F, y + 0x31, 5)
    else:
        for i in range(0, 0x40, 0x10):
            xx = x + i
            if outline:
                line(pg, xx, y, xx + 7, y, colour)
                line(pg, xx + 8, y + 0x31, xx + 0xF, y + 0x31, colour)
            if hatch:
                line(pg, xx + 8, y, xx + 0xF, y, 5)
                line(pg, xx, y + 0x31, xx + 7, y + 0x31, 5)
        for i in range(1, 0x30, 0xC):
            yy = y + i - 1
            if hatch:
                line(pg, x, yy + 1, x, yy + 6, 5)
                line(pg, x + 0x3F, yy + 7, x + 0x3F, yy + 0xC, 5)
            if outline:
                line(pg, x, yy + 7, x, yy + 0xC, colour)
                line(pg, x + 0x3F, yy + 1, x + 0x3F, yy + 6, colour)


def draw_ratio_bar(pg: Page, x, y, value, mx, width, height, filled, empty):
    """DrawRatioBar (1547:028C); C's division truncates toward 0"""
    if mx < 1:
        return
    amount = min(max(value, 0), mx)
    part = int(width * amount / mx)
    if part <= 0 and amount > 0:
        part = 1
    height -= 1
    filled_panel(pg, x - 1, y - 1, x + width + 1, y + height + 1, PANEL_SHADOW, PANEL_HIGHLIGHT, -1)
    if part > 0:
        fill(pg, x, y, x + part, y + height, filled)
    if part < width:
        fill(pg, x + part, y, x + width, y + height, empty)


def draw_member_hp(pg: Page, g: Game, who: int):
    """DrawMemberHp (1547:033F), gDrawPage 2: in the block (gPanelMode 0), or at (FAh, 10h) for the member on
    the inventory or the character information (1 or 2), 51 by 5, with no "HP" label"""
    if not member_is(g, who, 1):
        return
    m = g.members[who]
    if g.panel_mode and g.inventory_member != who:
        return
    if g.panel_mode == 0:
        x, y, width, height = HP_X[who & 1], HP_Y[who >> 1], 0x26, 3
    else:
        x, y, width, height = 0xFA, 0x10, 0x33, 5
    if g.bar_graphs_on:
        value, mx = m.hp + 10, m.max_hp + 10
        state = 0
        if int(mx / 3) > value:
            state = 1
        if value <= 10:
            state = 2
        if g.panel_mode == 0:
            text(pg, font6(), "HP", x - 0xD, y - 1, 0xC, PANEL_FILL)
        draw_ratio_bar(pg, x, y, value, mx, width, height, HP_BAR_COLOURS[state], BAR_EMPTY)
    else:
        if g.panel_mode == 0:
            x, y = x - 0xD, y - 1
        text(pg, font6(), "%3d of %-3d" % (m.hp, m.max_hp), x, y, 0xC, PANEL_FILL)


def draw_member_portrait(pg: Page, g: Game, pics: Pictures, who: int):
    """DrawMemberPortrait (1547:0544), gDrawPage 2: in the block, or at (B5h, 3) for the member on the
    inventory (where the invisible one's fill is not drawn)"""
    m = g.members[who]
    if not member_is(g, who, 1):
        return
    if g.panel_mode == 0:
        x, y = PORTRAIT_X[who & 1], PORTRAIT_Y[who >> 1]
    else:
        if g.inventory_member != who:
            return
        x, y = 0xB5, 3
    if m.hp == -10:
        shape(pg, pics.dead, x, y)
        return
    if m.effect_flags & 4 and g.panel_mode == 0:
        fill(pg, x, y, x + 0x1F, y + 0x1F, 0xC)
        return
    shape(pg, pics.portraits[m.face], x, y)
    if m.hp < 1:
        shape(pg, pics.unconscious, x, y)


def draw_action_label(pg: Page, pics: Pictures, x, y, result):
    """DrawActionLabel (1547:0642)"""
    colour = 2 if GRAPHICS_CHOICE == 0 else 0xF
    if result > -3:
        shape(pg, pics.thrown4, x - 1, y)
    else:
        filled_panel(pg, x, y, x + 0x1E, y + 0xF, FAIL_LIGHT, FAIL_SHADOW, FAIL_FILL)
    suffix = ""
    if result == -1:
        y += 1
        name = "MISS"
    elif result == -2:
        name = "HACK"
    elif result == -3:
        name, suffix = "CAN'T", "REACH"
    elif result == -4:
        name, suffix = "NO", "AMMO"
    else:
        name = "%d" % result
    indent = 0x10 - len(name) * 6 // 2
    if not suffix:
        text(pg, font6(), name, x + indent, y + 5, colour, 0)
    else:
        text(pg, font6(), name, x + indent, y + 2, colour, 0)
        text(pg, font6(), suffix, x + 0x10 - len(suffix) * 6 // 2, y + 9, colour, 0)


def hand_shaded(g: Game, who: int, hand: int) -> bool:
    """DrawHandSlot's test for gHandShadeIcon (only when no result label is shown)"""
    m = g.members[who]
    can = g.canuse[who][hand] if g.canuse else can_use_hand(g, who, hand)
    return bool((m.m1e & (1 << hand)) or can == 0 or m.hp <= 0 or (m.status & 4))


def draw_hand_slot(pg: Page, g: Game, pics: Pictures, who: int, hand: int):
    """DrawHandSlot (1547:07E7), gDrawPage 2"""
    m = g.members[who]
    x, y = HAND_X[who & 1], HAND_Y[(who & 6) + hand]
    item = m.items[hand]
    filled_panel(pg, x, y, x + 0x1E, y + 0xF, PANEL_HIGHLIGHT, PANEL_SHADOW, PANEL_FILL)
    if g.mouse_disabled and who == g.inventory_member and hand == g.cursor_slot:
        rect(pg, x, y, x + 0x1E, y + 0xF, 0xF)
    if m.last_action[hand] != 0:
        draw_action_label(pg, pics, x, y, m.last_action[hand])
        return
    if g.hand_icons:
        icon = g.hand_icons[who][hand]
        shape(pg, pics.empty[hand] if icon == NO_ITEM else pics.items[s8(icon)], x + 8, y)
    elif item:
        rec = g.items[item]
        if (g.spell_flags & 1) and (rec[2] & 0x80):
            raise NotImplementedError("nui: DrawItemIcon's remapped icon (gPartySpellFlags bit 0)")
        shape(pg, pics.items[s8(rec[3])], x + 8, y)     # DrawItemIcon (0D1C:070F)
    else:
        shape(pg, pics.empty[hand], x + 8, y)
    if hand_shaded(g, who, hand):
        shape(pg, pics.hand_shade, x, y)


def redraw_member(screen: Page, page2: Page, g: Game, pics: Pictures, who: int):
    """RedrawMember (1547:0991), gPanelMode 0, entered with gDrawPage 0"""
    if not member_is(g, who, 1):
        return
    m = g.members[who]
    colour = 8 if m.status & 6 else 0xC
    col, y = BLOCK_COL[who & 1], BLOCK_Y[who >> 1]
    copy_region(page2, 0x16, 0xA8, page2, col, y, 8, 0x18)
    copy_region(page2, 0x1E, 0xA8, page2, col, y + 0x18, 8, 0x1A)
    x = col << 3
    if g.moving_member == who:
        text(page2, font6(), "Swapping", x + 2, y + 2, 8, PANEL_FILL)
    else:
        text(page2, font6(), m.name, x + 2, y + 2, colour, PANEL_FILL)
    draw_member_portrait(page2, g, pics, who)
    draw_hand_slot(page2, g, pics, who, 0)
    draw_hand_slot(page2, g, pics, who, 1)
    draw_member_hp(page2, g, who)
    draw_member_frame(page2, g, who)
    if m.last_damage > 0:
        s = "%d" % m.last_damage
        shape(page2, pics.thrown3, x + 0xD, y + 0x1E)
        text(page2, font6(), s, x + 0x22 - len(s) * 3, y + 0x2A, 0xC if GRAPHICS_CHOICE == 0 else 0xF, 0)
    copy_region(page2, col, y, screen, SCREEN_COL[who & 1], y, 8, 0x32)


# ---- RedrawMember, gPanelMode 1: the inventory (step N4d)

_DG = nslots.dg()
INV_X = struct.unpack_from("<27h", _DG, 0x17CE)            # gInvSlotX (src/D07C8.C)
INV_Y = tuple(_DG[0x1804:0x1804 + 27])                     # gInvSlotY
INV_KIND = tuple(_DG[0x3875:0x3875 + 27])                  # gInvSlotKind: 1 the quiver's count, 2 a ring (offset -4)
INV_BOX = tuple(_DG[0x3890:0x3890 + 3])                    # gInvSlotBoxSize by kind
FOOD_BAR_COLOURS = tuple(_DG[0x5D29:0x5D29 + 3])           # gFoodBarColours
QUIVER = 16
# the status line (RedrawMember case 1): its label and x, at y 9Eh
STATUS_DEAD, STATUS_UNCONSCIOUS, STATUS_SLOW, STATUS_POISONED, STATUS_PARALYZED = (
    ("DEAD", 0xF7), ("UNCONSCIOUS", 0xE2), ("POISON (SLOW)", 0xDC), ("POISONED", 0xEB), ("PARALYZED", 0xE8))


def draw_shadow_text(pg: Page, s, x, y, colour, colour2, f: Font | None = None):
    """DrawShadowText (082C:0898): the shadow in 0Ch at (x - 1, y) on colour2, (x, y + 1) and (x - 1, y + 1),
    then the text in colour, in the font set (the 6 by 6 one unless `f`)"""
    f = f or font6()
    text(pg, f, s, x - 1, y, 0xC, colour2)
    text(pg, f, s, x, y + 1, 0xC, 0)
    text(pg, f, s, x - 1, y + 1, 0xC, 0)
    text(pg, f, s, x, y, colour, 0)


def quiver_count(g: Game, who: int) -> int:
    """ScanListItem(&items[16], -1, -1, 1) (0BD2:0385): the items in the quiver's circular list"""
    if g.inv_counts:
        return g.inv_counts[who]
    head = g.members[who].items[QUIVER]
    n, cur, first = 0, head, True
    while head and (cur != head or first):
        n, first = n + 1, False
        cur = struct.unpack_from("<h", g.items[cur], 10)[0]
    return n


def item_icon(g: Game, who: int, slot: int):
    """the icon DrawItemIcon (0D1C:070F) draws for the member's item in a place, None for no item; from the
    program's table when the state comes from it"""
    if g.inv_icons:
        v = g.inv_icons[who][slot]
        return None if v == NO_ITEM else s8(v)
    item = g.members[who].items[slot]
    if not item:
        return None
    rec = g.items[item]
    if (g.spell_flags & 1) and (rec[2] & 0x80):
        raise NotImplementedError("nui: DrawItemIcon's remapped icon (gPartySpellFlags bit 0)")
    return s8(rec[3])


def draw_item_row(pg: Page, g: Game, pics: Pictures, row: int, frame: int):
    """DrawItemRow (0BD2:0917) for gInventoryMember, gDrawPage 2: with `frame`, the place's panel (not filled
    for the quiver, which shows its count on a fill in 0Ch, at x E9h under ten, E3h from ten) and the cursor's
    frame without a mouse; then the item's icon, but in the quiver, 4 pixels up and left for a ring"""
    who = g.inventory_member
    x, y = INV_X[row], INV_Y[row]
    if frame:
        kind = INV_KIND[row]
        size = INV_BOX[kind]
        filled_panel(pg, x - 1, y - 1, x + size, y + size, PANEL_HIGHLIGHT, PANEL_SHADOW,
                     PANEL_FILL if kind != 1 else -1)
        if kind == 1:
            fill(pg, 0xE3, 0x41, 0xEE, 0x45, 0xC)
            n = quiver_count(g, who)
            text(pg, font6(), "%d" % n, 0xE9 if n < 10 else 0xE3, 0x41, 0xF, 0)
        if g.mouse_disabled and g.cursor_slot == row:
            rect(pg, x - 1, y - 1, x + size, y + size, 0xF)
    icon = item_icon(g, who, row)
    if icon is not None and INV_KIND[row] != 1:
        if INV_KIND[row] != 2:
            shape(pg, pics.items[icon], x, y)
        else:
            shape(pg, pics.items[icon], x - 4, y - 4)


def draw_member_food(pg: Page, g: Game, who: int):
    """DrawMemberFood (1547:04A0), gPanelMode 1 or 2: the food bar at (FAh, 19h) against 100"""
    m = g.members[who]
    if g.panel_mode == 0 or not member_is(g, who, 1) or not m.status & 1 or g.inventory_member != who:
        return
    food = g.inv_food[who] if g.inv_food else m.food
    state = 0
    if food < 0x21:
        state = 1
    if food < 0x14:
        state = 2
    draw_ratio_bar(pg, 0xFA, 0x19, food, 0x64, 0x33, 5, FOOD_BAR_COLOURS[state], BAR_EMPTY)


def status_line(m: Member):
    """the inventory's status line (RedrawMember case 1): (label, x), or None"""
    if m.hp == -10:
        return STATUS_DEAD
    if -9 <= m.hp <= 0:
        return STATUS_UNCONSCIOUS
    if m.status & 2 and m.effect_flags & 0x80:
        return STATUS_SLOW
    if m.status & 2:
        return STATUS_POISONED
    if m.status & 4:
        return STATUS_PARALYZED
    return None


# the character information (RedrawMember case 2, step N4e): the three boxes' corners (gInfoBoxLeft and so on,
# ds:5D39 to 5D4A) and the names (far pointers into the data image: stats ds:1195, races ds:11AD, classes ds:11DD,
# the class slots' ds:1219, alignments ds:1240), gClassSlotBaseClass (ds:35D4, four a class)
INFO_BOXES = list(zip(struct.unpack_from("<3H", _DG, 0x5D39), _DG[0x5D3F:0x5D42],
                      struct.unpack_from("<3H", _DG, 0x5D42), _DG[0x5D48:0x5D4B]))


def _names(table: int, n: int) -> list:
    return [_DG[o:_DG.index(0, o)] for o, _ in struct.iter_unpack("<HH", _DG[table:table + 4 * n])]


STAT_NAMES, RACE_NAMES, CLASS_NAMES = _names(0x1195, 6), _names(0x11AD, 12), _names(0x11DD, 15)
BASE_CLASS_NAMES, ALIGN_NAMES = _names(0x1219, 6), _names(0x1240, 9)
CLASS_SLOTS = [s8(b) for b in _DG[0x35D4:0x35D4 + 15 * 4]]


def strength_text(score: int, pct: int) -> str:
    """FormatStrengthPercent (0A72:0468): "%d/%02d" with a percentile (100 written 0), else "%d" alone"""
    if pct > 0:
        return "%d/%02d" % (score, 0 if pct == 100 else pct)
    return "%d" % score


def draw_info(pg: Page, g: Game, m: Member):
    """RedrawMember case 2's body: the three boxes in gAltPanelFill, "CHARACTER INFO", the class, alignment
    and race, the stats' names and values, the armour class, and each class slot's name, experience (centred
    on F7h: NumberWidthLong is 3 pixels a digit) and level (on 11Eh)"""
    f = font6()
    for x1, y1, x2, y2 in INFO_BOXES:
        fill(pg, x1, y1, x2, y2, ALT_FILL)
    draw_shadow_text(pg, "CHARACTER INFO", 0xB7, 0x2A, 0xF, ALT_FILL)
    text(pg, f, CLASS_NAMES[m.class_index], 0xB7, 0x37, 0xC, ALT_FILL)
    text(pg, f, ALIGN_NAMES[m.alignment], 0xB7, 0x3E, 0xC, ALT_FILL)
    text(pg, f, RACE_NAMES[m.race], 0xB7, 0x45, 0xC, ALT_FILL)
    for n in range(6):
        text(pg, f, STAT_NAMES[n], 0xB7, n * 7 + 0x52, 0xC, ALT_FILL)
    text(pg, f, "ARMOR CLASS", 0xB7, 0x7C, 0xC, ALT_FILL)
    text(pg, f, "EXP", 0xEF, 0x8A, 0xC, ALT_FILL)
    text(pg, f, "LVL", 0x116, 0x8A, 0xC, ALT_FILL)
    text(pg, f, strength_text(m.stats[0], m.strength_pct), 0x113, 0x52, 0xF, ALT_FILL)
    for n in range(1, 6):
        text(pg, f, "%d" % m.stats[n], 0x113, 0x52 + 7 * n, 0xF, ALT_FILL)
    text(pg, f, "%d" % m.ac, 0x113, 0x7C, 0xF, ALT_FILL)
    for n in range(3):
        slot = CLASS_SLOTS[m.class_index * 4 + n]
        if slot == -1:
            continue
        y = n * 7 + 0x91
        text(pg, f, BASE_CLASS_NAMES[slot], 0xB7, y, 0xC, ALT_FILL)
        e, lv = "%d" % m.experience[n], "%d" % m.levels[n]
        text(pg, f, e, 0xF7 - 3 * len(e), y, 0xF, ALT_FILL)
        text(pg, f, lv, 0x11E - 3 * len(lv), y, 0xF, ALT_FILL)


def redraw_inventory(screen: Page, page2: Page, g: Game, pics: Pictures):
    """RedrawMember (1547:0991) cases 1 and 2 for gInventoryMember: INVENT's panel (page 2, columns 22 to 39,
    lines 0 to 167) drawn on and copied to the screen: the inventory, or the character information"""
    who = g.inventory_member
    if not member_is(g, who, 1):
        return
    m = g.members[who]
    attr = 6 if m.status & 6 else 0xF
    draw_member_portrait(page2, g, pics, who)
    draw_shadow_text(page2, m.name, 0xDB, 6, attr, PANEL_FILL)
    draw_member_hp(page2, g, who)
    draw_member_food(page2, g, who)
    if g.panel_mode == 2:
        draw_info(page2, g, m)
        copy_region(page2, 0x16, 0, screen, 0x16, 0, 0x12, 0xA8)
        return
    st = status_line(m)
    if st:
        draw_shadow_text(page2, st[0], st[1], 0x9E, 6, ALT_FILL)
    for n in range(27):
        draw_item_row(page2, g, pics, n, 0)
    draw_item_row(page2, g, pics, QUIVER, 1)
    draw_item_row(page2, g, pics, g.cursor_slot, 1)
    copy_region(page2, 0x16, 0, screen, 0x16, 0, 0x12, 0xA8)


def tailed(g: Game) -> list:
    """RestorePortraitPanel (0ACD:01E3) composes the six blocks on page 2 over the screen's area saved when the
    inventory opened, then copies page 2's whole area (144 by 168) to the screen, where RedrawMember copies a
    block's 50 lines: so a plain frame's sides, which DrawMemberFrame draws to y + 33h, leave their last two
    lines (y + 50 and 51) on the screen, and later blocks (50 lines) do not take them off; the outline and the
    hatch stay inside the block. The members whose tails a close leaves"""
    out = []
    for who, m in enumerate(g.members):
        if not member_is(g, who, 1):
            continue
        if (m.effect_flags & 0x302) or m.m_df or m.m_e0 or (m.effect_flags & 0x4C8) or (g.spell_flags & 0x30):
            continue
        out.append(who)
    return out


def frame_tails(screen: Page, who: int):
    """a member's frame's two lines below the block, left by a close (tailed)"""
    x, y = SCREEN_COL[who & 1] * 8, FRAME_Y[who >> 1]
    for yy in (y + 0x32, y + 0x33):
        screen.put(x, yy, 0xC, KIND_SOLID)
        screen.put(x + 0x3F, yy, 0xC, KIND_SOLID)


def decay_food(g: Game):
    """DecayMemberState (1414:0C82), effect 14 of the timer table (every 1,080 ticks): the food of each member
    with status bit 0, food and hit points above -10 goes down by one (IsWearingRing returns 0 or 1, so its
    test, `< 0`, never skips one)"""
    for m in g.members:
        if m.food and m.status & 1 and m.hp > -10:
            m.food -= 1


def draw_compass(pg: Page, pics: Pictures, d: int):
    """DrawCompass (ovl4:1EDE), from DrawViewFrame: the three icons of facing d. Their pixels keep the play
    screen's kind: the CoCo's compass is baked with the play screen's colour rule (nbake.compass_bin)"""
    for i in range(3):
        shape(pg, pics.compass[i][d], nb.COMPASS_X[i], nb.COMPASS_Y[i])
        sh = pics.compass[i][d]
        for y in range(nb.COMPASS_Y[i], nb.COMPASS_Y[i] + nb.COMPASS_HS[i]):
            for x in range(nb.COMPASS_X[i], nb.COMPASS_X[i] + 24):
                if pg.kind[y * W + x] == KIND_SHAPE:
                    pg.kind[y * W + x] = KIND_PICTURE


def party_page(lv, save_bytes: bytes, facing: int | None = None, game: Game | None = None):
    """the play screen after EnterMapScreen for the save's party (or `game`, a Game whose fields were
    changed): (page, kind), 320 by 200 each; the compass for `facing` (the save's when None); the 3D view
    is left as PLAYFLD has it. With g.panel_mode 1 the inventory of g.inventory_member over the blocks, as
    OpenInventory (0ACD:0034) draws it after the blocks were drawn"""
    g = game or Game(lv, save_bytes)
    pics = Pictures(lv, Game(lv, save_bytes))
    if g.port:
        pics.portraits = [pics.portraits[g.port[w]] for w in range(6)]
    screen = Page(nb.playfield_page(), KIND_PICTURE)
    page2 = Page(picture("INVENT", lv), KIND_PANEL)
    mode, g.panel_mode = g.panel_mode, 0
    for who in range(6):
        redraw_member(screen, page2, g, pics, who)
    for who in g.tails:
        frame_tails(screen, who)
    g.panel_mode = mode
    if mode in (1, 2):
        redraw_inventory(screen, Page(picture("INVENT", lv), KIND_PANEL), g, pics)
    draw_compass(screen, pics, g.facing if facing is None else facing)
    if g.camp is not None:                  # the camp menu over the view and the option field (step N4f)
        x, y, w, h = CAMP_WINDOW
        for yy in range(y, y + h):
            a = yy * W + x
            screen.pix[a:a + w] = g.camp.page.pix[a:a + w]
            screen.kind[a:a + w] = g.camp.page.kind[a:a + w]
    return bytes(screen.pix), screen.kind


# ---- the message window (step N4b): the text console, src/E1DE7.C

# gRegions[7] (ds:009F + 7 * 16, EOB.EXE file offset 23BEFh): left 1 (8-pixel columns), top 179, width 34,
# height 18, textAttr1 0Fh, textAttr2 0Ch, cursor (0, 0). EnterMapScreen (0ACD:0F72) ends with
# SetTextWindow(7), and the game never clears it: PLAYFLD has colour 0Ch inside it (4,896 of 4,896 pixels)
MSG_REGION = (1, 179, 34, 18, 0x0F, 0x0C)
WALK_BLOCKED = b"You can't go that way.\r"      # MoveBlocked (0ACD:0008)
WALK_STEP = b"\r"                               # MoveParty (122E:0001): every step, ds:5AB5


class TextWindow:
    """a text window's live state (SetTextWindow's globals) and the console's two routines, DrawText
    (1DE7:060A) and DrawTextLine (1DE7:03B2), transcribed, on a Page; the font is the 6 by 6 one
    (EnterMapScreen's SetFont(gFont6x6)). gScrollOn is 0 outside overlay 5, so the scroll hook never runs"""

    def __init__(self, pg: Page, region=MSG_REGION, font: Font | None = None):
        self.pg = pg
        self.left, self.top, self.width, self.height, self.attr1, self.attr2 = region
        self.col = self.row = 0
        self.f = font or font6()

    def line(self, s: bytes, newline: int):
        """DrawTextLine: the text at the cursor, or on the bottom line after a scroll of one line (a copy of
        the window one font height up and a fill of its last line); the scroll draws at the window's left"""
        fw, fh = self.f.w, self.f.h
        y, x = fh * self.row, fw * self.col
        if self.height - fh < y:
            bottom = (self.height // fh - 1) * fh
            copy_region(self.pg, self.left, self.top + fh, self.pg, self.left, self.top, self.width, bottom)
            fill(self.pg, self.left * 8, self.top + bottom, (self.left + self.width) * 8 - 1,
                 self.top + bottom + fh - 1, self.attr2)
            text(self.pg, self.f, s, self.left * 8, self.top + bottom, self.attr1, self.attr2)
            if not newline:
                self.row = bottom // fh
        else:
            text(self.pg, self.f, s, self.left * 8 + x, y + self.top, self.attr1, self.attr2)
        if newline:
            self.col, self.row = 0, self.row + 1
        else:
            self.col += len(s)
            if self.width * 8 - fw < fw * self.col:
                self.col, self.row = 0, self.row + 1

    def clear(self):
        """ClearTextRegion (1DE7:0344): the window filled in its second attribute, the cursor at the start"""
        fill(self.pg, self.left * 8, self.top, (self.left + self.width) * 8 - 1, self.top + self.height - 1,
             self.attr2)
        self.col = self.row = 0

    def draw(self, s: bytes):
        """DrawText: word wrap, the control codes 0Dh (end of line), 02h and 06h (the next byte the fill or
        the text colour), 09h (the next a column), 13h (the next a column to pad to), and bit 7 (the last
        byte)"""
        fw, wpx = self.f.w, self.width * 8
        line, word = b"", bytearray()
        col, pos, stop = self.col, 0, False

        def commit(newline):
            """a control code's flush: the line and the word, or the line and then the word on the next"""
            nonlocal line
            if (len(word) + col) * fw <= wpx:
                self.line(line + bytes(word), newline)
            else:
                self.line(line, 1)
                self.line(bytes(word), newline)
            line = b""
            word.clear()

        while pos < len(s) and not stop:
            ch = s[pos]
            pos += 1
            if ch == 0:
                break
            if ch & 0x80:
                ch &= 0x7F
                stop = True
            if ch == 0x0D:
                commit(1)
                col = 0
            elif ch in (0x02, 0x06):
                commit(0)
                col = self.col
                v = s[pos] if pos < len(s) else 0
                pos += 1
                if ch == 0x02:
                    self.attr2 = v
                else:
                    self.attr1 = v
            elif ch == 0x09:
                commit(0)
                col = self.col = s[pos]
                pos += 1
                if (col + 1) * fw >= wpx:
                    col = self.col = 0
            elif ch == 0x13:
                n = s[pos]
                pos += 1
                if self.col < n:
                    while self.col < n:     # the original's loop: n counts down while gTextCol stays
                        word.append(0x20)
                        n -= 1
                    line += bytes(word)
                    col += len(word)
                    word.clear()
            elif ch == 0x20:
                if (len(word) + col) * fw <= wpx:
                    if (len(word) + col + 1) * fw <= wpx and len(word) + col != 0:
                        word.append(0x20)
                    line += bytes(word)
                else:
                    if (len(word) + 1) * fw <= wpx and len(word) != 0:
                        word.append(0x20)
                    self.line(line, 1)
                    col = 0
                    line = bytes(word)
                col += len(word)
                word.clear()
            else:
                if len(word) * fw >= wpx:   # a word as wide as the window: the line, then the word, alone
                    if line:
                        self.line(line, 1)
                    self.line(bytes(word), 1)
                    line = b""
                    col = 0
                    word.clear()
                word.append(ch)
        if word or line:
            if wpx - fw >= (len(word) + col) * fw:
                self.line(line + bytes(word), 0)
            else:
                self.line(line, 1)
                self.line(bytes(word), 0)


def walk_messages(lv, cell: int, d: int, keys):
    """the messages a walk prints (MoveForward and the other movement keys, 0ACD:04F8 to 05FF, over
    StepIfOpen without the monsters, as src/kern/n1.asm's step): for each key, the party after it and
    the string DrawText was given (b"" for a turn); `keys` UP DOWN LEFT RIGHT (the steps) F1 F2 (the turns)"""
    out = []
    for k in keys:
        if k in ("F1", "F2"):
            d = (d + (3 if k == "F1" else 1)) & 3
            out.append((cell, d, b""))
            continue
        h = (d + {"UP": 0, "DOWN": 2, "LEFT": 3, "RIGHT": 1}[k]) & 3
        t = (cell + nb.DIR_CELL_OFFSET[h]) & 0x3FF
        if lv.flags[lv.side(t, (h + 2) & 3)] & 1:
            cell = t
            out.append((cell, d, WALK_STEP))
        else:
            out.append((cell, d, WALK_BLOCKED))
    return out


# ---- the pointer and the map screen's nodes (step N4c)

# The callbacks of list 1b's nodes (gTable1b, ds:506A, src/E0CF7.C), by their code address
CALLBACKS = {(0x122E, 0x0933): "view", (0x0ACD, 0x078C): "select", (0x2102, 0x0020): "camp",
             (0x0ACD, 0x0644): "floor", (0x0ACD, 0x0034): "inventory", (0x0ACD, 0x0415): "hand",
             (0x0ACD, 0x0264): "swap", (0x0ACD, 0x0494): "throw",
             (0x0ACD, 0x04F8): "UP", (0x0ACD, 0x0529): "DOWN", (0x0ACD, 0x05BA): "LEFT",
             (0x0ACD, 0x05FF): "RIGHT", (0x0ACD, 0x056C): "F1", (0x0ACD, 0x0593): "F2",
             # and list 2b's (step N4d)
             (0x0ACD, 0x01C0): "slot", (0x0ACD, 0x08D1): "eat", (0x0ACD, 0x018E): "info",
             (0x0ACD, 0x01E3): "close", (0x0ACD, 0x00EB): "next", (0x0ACD, 0x008C): "prev",
             # and list 3b's (step N4e): the spell menu's, whose callbacks cast (N5)
             (0x0EF3, 0x25BD): "level", (0x0EF3, 0x2929): "list", (0x0EF3, 0x2541): "unpanel",
             # and list 5's (step N5f): the target's prompt
             (0x0EF3, 0x08CF): "target",
             # and list 4's (step N9b): a member being moved
             (0x0ACD, 0x0393): "unswap"}
MOVE_BITS = {"UP": 0x01, "DOWN": 0x02, "LEFT": 0x04, "RIGHT": 0x08, "F1": 0x10, "F2": 0x20}   # src/kern/n1.asm's keys
NODE_INACTIVE, NODE_LEFT_PRESS, NODE_RIGHT_PRESS = 0x0008, 0x0100, 0x1000   # src/EOB.H (NODE_FLAG_OFF_5E1C, 5E1E)


class Node:
    """a 60-byte node record (struct Node, src/EOB.H) as the data image has it: the sort key, which the
    callbacks return (struct Action's result, +4), the flags, the box in screen pixels (region 0 for
    every node of list 1b), the callback, the party slot (+38h, struct Action's slot)"""

    def __init__(self, r: bytes):
        self.key, self.key06, self.key08 = struct.unpack_from("<3H", r, 4)
        self.flags = struct.unpack_from("<H", r, 0x0E)[0]
        self.region, self.x, self.y, self.w, self.h = struct.unpack_from("<hhhHH", r, 0x1C)
        off, seg = struct.unpack_from("<HH", r, 0x30)
        self.callback = CALLBACKS[(seg - 0x1000, off)]     # the data image is loaded at segment 1000h
        self.slot = struct.unpack_from("<h", r, 0x38)[0]

    def hit(self, x, y) -> bool:
        """DispatchNodeEvent's box test (src/E16A5.C: x <= hit < x + width, the same for y)"""
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h


def map_nodes(table=0x506A, count=38):
    """list 1b, the map screen's 38 nodes in gTable1b's order (BuildList1 with gFlag clear)"""
    dg = nslots.dg()
    out = []
    for i in range(count):
        off = struct.unpack_from("<H", dg, table + 4 * i)[0]
        n = Node(dg[off:off + 60])
        if n.region != 0:
            raise SystemExit("nui: node %d is in region %d" % (i, n.region))
        out.append(n)
    return out


def inventory_nodes():
    """list 2b, the inventory's 47 nodes in gTable2b's order (BuildList2 with gFlag clear, ds:51D2): the view,
    the 27 places, the eat box, the character information's corner, the portrait, the members' two arrows, a
    node off the screen (320, 200), the camp, the floor, the six arrows, the throw"""
    return map_nodes(0x51D2, 47)


def info_nodes():
    """list 3b, the character information's 32 nodes in gTable3b's order (BuildList3 with gFlag clear,
    ds:53C6): the view, the spell menu's twelve (its level tabs and rows, over the compass: they draw the
    spell menu and cast, the rules' step N5), the eat box, the corner, the portrait, the members' arrows, the
    node off the screen, the camp, the floor, the six arrows, the throw"""
    return map_nodes(0x53C6, 32)


def info_nodes_coco():
    """(step N5h+, lists 2a and 3a) list 3b as the CoCo keeps it (I_NODES3): its spell menu's twelve nodes and the eat
    box (1 to 13) last, so that list 3a (BuildList3 with gFlag set, ds:528E: the spell panel up while the character
    information is) is its first 19, which src/kern/ptr.asm walks then. No box of those 13 meets another node's, so the
    order changes where no press goes (nui.py checks both)"""
    n = info_nodes()
    out = [n[0]] + n[14:] + n[1:14]
    box = lambda m: (m.x, m.x + m.w, m.y, m.y + m.h)      # noqa: E731
    meets = lambda a, b: a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]   # noqa: E731
    if any(meets(box(a), box(b)) for a in n[1:14] for b in [n[0]] + n[14:]):
        raise SystemExit("nui: a node of list 3b's spell menu meets another")
    if [vars(m) for m in out[:19]] != [vars(m) for m in map_nodes(0x528E, 19)]:
        raise SystemExit("nui: list 3a is not list 3b's first node and its last eighteen")
    return out


def check_lists():
    """(lists 1a and 2a) src/kern/ptr.asm walks the spell panel's fourteen nodes (I_NSP) before list 1b's or 2b's:
    the PC's lists 1a and 2a (ds:5102, ds:52DA) are 1b's or 2b's first node, the panel's (2a without its two key
    nodes, 11 and 12, which have no size: no press reaches them), then the rest; the same for every press as long
    as no node of the panel meets one of the screen's"""
    sp = spell_nodes()
    box = lambda m: (m.x, m.x + m.w, m.y, m.y + m.h)      # noqa: E731
    meets = lambda a, b: a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]   # noqa: E731
    for name, table, count, screen, panel in (("1a", 0x5102, 52, map_nodes(), sp), ("2a", 0x52DA, 59, inventory_nodes(),
                                                                                    sp[:11] + [sp[13]])):
        if [vars(m) for m in map_nodes(table, count)] != [vars(m) for m in [screen[0]] + panel + screen[1:]]:
            raise SystemExit("nui: list %s is not its screen's first node, the panel's and the rest" % name)
        if any(meets(box(a), box(b)) for a in sp for b in screen):
            raise SystemExit("nui: a node of the spell panel meets one of list %s's screen" % name)
    if any(m.w or m.h for m in sp[11:13]):
        raise SystemExit("nui: the spell panel's key nodes have a size")


def spell_nodes():
    """(step N5f) list 1a's nodes that list 1b lacks: the spell panel's five tabs, six rows, two keys' and ABORT
    (gTable1a, ds:5102: its first is 1b's, these the next fourteen)"""
    return map_nodes(0x5102, 52)[1:15]


def target_nodes():
    """(step N5f) list 5 (gTable5, ds:5462): the six portraits and ABORT, CastSpellOnTarget's"""
    return map_nodes(0x5462, 7)


def swap_nodes():
    """(step N9b) list 4 (gTable4, ds:5446): the six name strips (a right press, the keys 170h to 175h) and
    CancelMemberSwap's, the party's side of the screen (6Eh), while a member is being moved"""
    return map_nodes(0x5446, 7)


def screen_nodes(g: Game):
    """the list the screen has: 1b on the map screen, 2b while the inventory is up, 3b the character information (in
    the CoCo's order: info_nodes_coco); with the spell panel up (g.spell_panel 1), 3a (3b's first 19); with 1b or
    2b src/kern/ptr.asm walks the panel's fourteen first (lists 1a and 2a: their two key nodes no press reaches, and
    no node of the panel meets one of the screen's), a press on one the rules' (N5f), so a click the model takes
    reaches none of them (n1check.py checks); (step N9b) list 4 while a member is being moved, whose nodes the CoCo
    does not log"""
    if g.moving_member != -1:
        return swap_nodes()
    nodes = {1: inventory_nodes, 2: info_nodes_coco}.get(g.panel_mode, map_nodes)()
    if getattr(g, "spell_panel", 0) == 1 and g.panel_mode == 2:     # (list 3a: the spell panel up, gFlag)
        return nodes[:19]
    return nodes


def swap_members(g: Game, n: Node):
    """(step N9b) PickOrSwapMember (0ACD:0264), CancelMemberSwap (0393): a member picked up, or it and this one changed
    over (the whole records), this place's selected; or put back. RearmCharEffects is the clock's (not modelled)"""
    if n.callback == "unswap":
        g.moving_member = -1
    elif member_is(g, n.slot, 1):
        old = g.moving_member
        if old == -1:
            g.moving_member = n.slot
        else:
            g.members[old], g.members[n.slot] = g.members[n.slot], g.members[old]
            g.moving_member, g.inventory_member = -1, n.slot


def wall_ahead_handler(lv, cell: int, d: int) -> int:
    """gWallHandlerIndex of the wall ClickWallAhead (122E:0933) hands DispatchWallHandler: the cell ahead's
    side that faces the party"""
    t = (cell + nb.DIR_CELL_OFFSET[d]) & 0x3FF
    return lv.handler[lv.side(t, (d + 2) & 3)]


def dispatch_click(nodes, g: Game, x: int, y: int, button: int, handler: int = 0):
    """a press of the left (1) or right (2) button at (x, y) through DispatchNodeEvent (16A5:00BD) on list
    1b or 2b (screen_nodes): each node in order whose flags allow the press and whose box holds the point runs its callback; a
    nonzero result ends the walk. Returns (the nodes called, the move or turn a callback made, None for
    none). The callbacks' results: ClickWallAhead is DispatchWallHandler's, 0 when the wall ahead has no
    handler (`handler`, its gWallHandlerIndex; the handlers are step N6's, so a click with one is
    refused here); SelectClickedMember 0 when MemberIs(slot, 1) accepts the slot (it then sets
    gInventoryMember) and 1 when not; ClickHandSlot and ClickFloorItem 1; the others their record's key
    (nonzero for every node of list 1b). The flags of list 1b are 1100h and 1000h only: a press, never
    a hold, a release or a hover. List 2b's (step N4d): OpenInventory, from list 1b's faces, opens the
    inventory (gPanelMode 1) of a slot that holds a character; the members' arrows step gInventoryMember to
    the next or the previous character, wrapping; the portrait closes it (RestorePortraitPanel); the places
    (ClickInventorySlot) and the eat box return their key and are N5's; the corner toggles the character
    information (gPanelMode 2, list 3b), whose spell menu nodes are refused here (they cast, N5)"""
    bit = NODE_LEFT_PRESS if button == 1 else NODE_RIGHT_PRESS
    calls, move = [], None
    moving = g.moving_member != -1          # (list 4: not logged)
    for i, n in enumerate(nodes):
        if n.flags & NODE_INACTIVE or not n.flags & bit or not n.hit(x, y):
            continue
        if not moving:
            calls.append(i)
        cb = n.callback
        if cb == "view":
            if handler:
                raise SystemExit("nui: a click on the view before a wall with handler %d (the walls' check's)" % handler)
            # (step N6d) the CoCo's kernel ends the walk here (kind 18); its rules go on as DispatchNodeEvent would,
            # ClickWallAhead's answer being 0: to the floor's nodes that hold the point (src/rules/wall.c r_click_view)
            for m in nodes:
                if m.callback == "floor" and not m.flags & NODE_INACTIVE and m.flags & bit and m.hit(x, y):
                    click_floor(g, m.slot)
                    break
            break
        elif cb == "select":
            r = 0 if member_is(g, n.slot, 1) else 1
            if not r:
                g.inventory_member = n.slot
        elif cb == "hand":
            r = 1
            click_hand(g, n.slot, y, button)
        elif cb == "floor":
            r = 1
            click_floor(g, n.slot)
        elif cb == "inventory":
            r = n.key                       # OpenInventory (0ACD:0034), gMatchedNodeKey 0 for a click
            if member_is(g, n.slot, 1):
                g.panel_mode, g.inventory_member = 1, n.slot
        elif cb in ("next", "prev"):
            old, r, step = g.inventory_member, n.key, 1 if cb == "next" else -1
            while True:                     # SelectNextMember (00EB) and SelectPrevMember (008C)
                g.inventory_member = (g.inventory_member + step) % 6
                if member_is(g, g.inventory_member, 1):
                    break
            if not member_is(g, g.inventory_member, 1):
                g.inventory_member, r = old, 1
        elif cb == "info":
            r = n.key                       # ToggleCharacterInfo (0ACD:018E): the inventory and the information
            g.panel_mode = 2 if g.panel_mode == 1 else 1
        elif cb in ("level", "list", "unpanel", "target"):
            raise NotImplementedError("nui: a click on the spell menu's node %d (it casts: step N5)" % i)
        elif cb == "close":
            r = n.key                       # RestorePortraitPanel (0ACD:01E3)
            g.panel_mode, g.cursor_slot = 0, 0
            g.tails = tailed(g)
        elif cb == "camp":
            r = 1                           # RunCampMenu (ovl1:1ACD), a callback30: 1, the walk stops
            camp_open(g)
        elif cb == "slot":
            r = n.key                       # ClickInventorySlot (0ACD:01C0), step N5b4
            click_slot(g, n.slot)
        elif cb == "eat":
            r = n.key                       # FeedInventoryMember (0ACD:08D1), step N5b5
            eat(g)
        elif cb in ("swap", "unswap"):
            r = n.key                       # (step N9b)
            swap_members(g, n)
        else:
            r = n.key
            if cb in MOVE_BITS:
                move = cb
        if r:
            break
    return calls, move


def key_code(key: int, shift: bool = False, alt: bool = False, camp: bool = False, panel: bool = False) -> int:
    """(step N5b7) the PC's key number src/kern/inv.asm pkey makes of a CoCo key (its matrix row * 8 + column): KEY_MAP
    (the kernel's own only in the camp's loop, SPACE also with the spell panel up), ALT with 1 to 6 F1 to F6 (70h to
    75h), SHIFT 100h; 0 none"""
    k = KEY_MAP[key]
    if k & KERNEL_KEY and not (camp or (key == SPACE_KEY and panel)):
        return 0
    k &= 0x7F
    if k == 0:
        return 0
    if alt and 2 <= k <= 7:
        k += 0x70 - 2
    return k | (0x100 if shift else 0)


def dispatch_key(nodes, g: Game, key: int, lim: int = 255):
    """(step N5b7) DispatchNodeEvent's key path (16A5:00BD) on a list, its nodes up to index `lim` (list 3a: 18): each
    node in order whose key word +06 (the left button's) or +08 (the right's) is the key runs its callback as a key
    reaches it (gMatchedNodeKey 1 or 2: OpenInventory leaves gInventoryMember, SelectPrevMember and SelectNextMember
    choose the member the key names, the second not when there is none); a nonzero answer ends the walk. Returns the
    nodes called. src/rules/keys.c is the CoCo's"""
    calls = []
    moving = g.moving_member != -1
    for i, n in enumerate(nodes):
        if i > lim:
            break
        if n.flags & NODE_INACTIVE:
            continue
        if n.key06 == key:
            button = 1
        elif n.key08 == key:
            button = 2
        else:
            continue
        if not moving:
            calls.append(i)
        cb = n.callback
        if cb == "select":
            r = 0 if member_is(g, n.slot, 1) else 1
            if not r:
                g.inventory_member = n.slot
        elif cb == "inventory":
            g.panel_mode, r = 1, n.key
        elif cb == "prev":
            g.inventory_member, r = button - 1, n.key
        elif cb == "next":
            old = g.inventory_member
            g.inventory_member, r = (2 if n.slot == 2 else 0) + button + 1, n.key
            if not member_is(g, g.inventory_member, 1):
                g.inventory_member, r = old, 1
        elif cb == "close":
            g.panel_mode, g.cursor_slot, r = 0, 0, n.key
            g.tails = tailed(g)
        elif cb == "info":
            g.panel_mode, r = (2 if g.panel_mode == 1 else 1), n.key
        elif cb == "camp":
            r = 1
            camp_open(g)
        elif cb in ("level", "list", "unpanel", "target"):
            raise NotImplementedError("nui: a key on the spell menu's node %d (it casts: step N5)" % i)
        elif cb in ("swap", "unswap"):
            r = n.key
            swap_members(g, n)
        else:
            r = n.key
        if r:
            return calls
    if g.mouse_disabled and key < 0x100:
        map_key(g, key)
    return calls


# ---- the keyboard mode (step N9b): HandleMapKey (0ACD:0D9D) with the mouse off, src/rules/mapkey.c and cursor.c

SLOT_NEIGHBOURS = tuple(_DG[0x36D0:0x36D0 + 108])          # gSlotNeighbours: the place up, right, down, left of each
FRONT_POS = tuple(_DG[0x373C:0x373C + 8])                  # gFrontPosByDir


def move_cursor(g: Game, d: int):
    """MoveKeyCursor (0ACD:0A34): MoveHandCursor (091C) on the party screen, SetActionRow (09EF) on the inventory"""
    who = g.inventory_member
    if g.panel_mode == 1:
        g.cursor_slot = SLOT_NEIGHBOURS[4 * g.cursor_slot + d]
    elif d & 1:
        if member_is(g, who, 1):            # (QUIRK: the place left is the one tested)
            g.inventory_member = who ^ 1
    elif (d == 0) == (g.cursor_slot != 0):
        g.cursor_slot = int(d != 0)
    else:
        while True:
            who = (who + (-2 if d == 0 else 2)) % 6
            if member_is(g, who, 1):
                break
        g.inventory_member, g.cursor_slot = who, int(d == 0)


def put_down(g: Game):
    """MoveListItem (0ACD:0A61) with thrown 0: the item under the cursor to the floor at the member's side of the front
    of the cell (g.floor, g.cell, g.dir), its place emptied"""
    m = g.members[g.inventory_member]
    if g.cursor_slot == QUIVER:
        raise NotImplementedError("nui: the quiver's list in the model")
    item = m.items[g.cursor_slot]
    if item and not g.items[item][2] & 0x20:
        g.floor.insert(g.cell, item, FRONT_POS[2 * g.dir + (g.inventory_member & 1)])
        m.items[g.cursor_slot] = 0
        g.dirty, g.pick_pos = True, 0xFF
    armour_class(g, g.inventory_member)


def pick_up(g: Game):
    """PickListItem (0ACD:0BA6) from a fresh start, the place under the cursor empty: the first item of the floor's
    quarters in view"""
    if getattr(g, "pick_pos", 0) != 0xFF or g.cursor_slot == QUIVER or g.members[g.inventory_member].items[g.cursor_slot]:
        raise NotImplementedError("nui: PickListItem but from a fresh start with an empty place")
    for pos in range(4):
        cell = g.cell if pos < 2 else (g.cell + STEP_OFFSET[g.dir]) & 1023
        item = g.floor.remove(cell, SLOT_KIND[g.dir][pos])
        if item:
            g.pick_pos = pos
            if not can_place(g, item, g.inventory_member, g.cursor_slot):
                raise NotImplementedError("nui: PickListItem's item refused")
            g.msgs.append(item_name(g, item) + b" taken.\r")
            g.members[g.inventory_member].items[g.cursor_slot] = item
            g.dirty = True
            break
    armour_class(g, g.inventory_member)


def map_key(g: Game, key: int):
    """HandleMapKey's keys the MAME check presses: W, S, Z, A the cursor, D an item put down, G one picked up (the
    others, M, U and T: Level D's, tools/nlevd.py)"""
    if g.panel_mode == 2 and key != 0x34:
        return
    if key in (0x12, 0x20, 0x2E, 0x1F):
        move_cursor(g, (0x12, 0x20, 0x2E, 0x1F).index(key))
    elif key == 0x21:
        put_down(g)
    elif key == 0x23:
        pick_up(g)
    elif key in (0x34, 0x17, 0x15):
        raise NotImplementedError("nui: HandleMapKey's key %02Xh" % key)


# ---- the camp menu (step N4f): RunCampMenu (ovl1:1ACD) and the button lists it builds, src/EOV1.C

MENU_CAMP, MENU_OPTIONS, MENU_PREFS = 0, 1, 2
CAMP_HEADERS = {MENU_CAMP: 0x38, MENU_OPTIONS: 0x0D, MENU_PREFS: 0x39}   # MSG_CAMP, MSG_GAME_OPTIONS, MSG_PREFERENCES
CAMP_WINDOW = (0, 0, 176, 144)     # gRegions[10] (whitepaper 5.10.5): the view and the option field under it
MSG_BOX = (8, 20, 160, 56)         # gRegions[11]: the message boxes (ShowMessageBox) and AskYesNo
BUTTON_COLOUR, BUTTON_LIT = 0xF, 6  # DrawListNode: 0Fh (VGA), 6 the highlight
CAMP_EXITS = {6: MENU_CAMP, 11: MENU_OPTIONS, 16: MENU_PREFS}    # BTN_EXIT, BTN_OPTIONS_EXIT, BTN_PREFERENCES_EXIT
_CAMP = None


class ButtonDef:
    """a 9-byte button definition (struct ButtonDef, 208E:0000): the label, the box (x and width in 8-pixel
    columns), the key word, the flags (bit 0 a frame, bit 1 selectable, bit 2 the label centred)"""

    def __init__(self, r: bytes):
        self.message, x, self.y, w, self.h, self.key, self.flags = struct.unpack("<b4BHH", r)
        self.x, self.w = x << 3, w << 3

    def hit(self, x, y) -> bool:
        """DispatchNodeEvent's box test, as for every node"""
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    def over(self, x, y) -> bool:
        """RunCampMenu's hover test, IsPointInRect (14EF:00E1) on x .. x + width: both edges in"""
        return self.x <= x <= self.x + self.w and self.y <= y <= self.y + self.h


def camp_tables():
    """gMenus (ds:628C, 7 records of 5 bytes: message, window, first, count, colour), gButtonDefs (208E:0000)
    and gCampStrings (2003:0000, NUL-ended messages, SkipStrings' index), from EOB.EXE's load image"""
    global _CAMP
    if _CAMP is None:
        exe = (REPO / "eob" / "EOB.EXE").read_bytes()
        base = struct.unpack_from("<H", exe, 8)[0] * 16
        dg = nslots.dg()
        menus = [struct.unpack_from("<5b", dg, 0x628C + 5 * i) for i in range(7)]
        n = max(m[2] + m[3] for m in menus)
        defs = [ButtonDef(exe[base + 0x208E0 + 9 * i:base + 0x208E0 + 9 * (i + 1)]) for i in range(n)]
        strings = exe[base + 0x20030:base + 0x20030 + 4096].split(b"\0")
        _CAMP = menus, defs, strings
    return _CAMP


def bool_string(on) -> bytes:
    """BoolString (ovl1:10DE): message 15h "ON" or 16h "OFF" """
    return camp_tables()[2][0x15 if on else 0x16]


def camp_label(g: Game, msg: int) -> bytes:
    """a gCampStrings message; 11h to 14h as RunCampMenu rewrites them for the Preferences ("%-3s")"""
    if msg == 0x11:
        return b"Tunes are %-3s" % bool_string(g.tunes_on)
    if msg == 0x12:
        return b"Sounds are %-3s" % bool_string(g.sound_on)
    if msg == 0x13:
        return b"Bar Graphs are %-3s" % bool_string(g.bar_graphs_on)
    if msg == 0x14:
        return b"Mouse is %-3s" % bool_string(not g.mouse_disabled)
    return camp_tables()[2][msg]


class Camp:
    """RunCampMenu's state: the menu shown (curMenu) and the one asked for (nextMenu, -1 none), the button lit
    and the one to light (lit, hot: gButtonDefs indices, None for none), and what it has drawn over the
    window (a page: the camp's drawing persists, as a button let go keeps its shadow)"""

    def __init__(self):
        self.cur, self.next, self.lit, self.hot = -1, MENU_CAMP, None, None
        self.page = Page(bytes(W * H), KIND_SOLID)


def framed_panel(pg: Page, x, y, w, h, first, second):
    """DrawFramedPanel (0D1C:0C21): the outer bevel (flat in the fill when `first`), the inner one inside it,
    filled unless `second`"""
    x1, y1, x2, y2 = x, y, x + w - 1, y + h - 1
    c1, c2 = (PANEL_FILL, PANEL_FILL) if first else (PANEL_HIGHLIGHT, PANEL_SHADOW)
    filled_panel(pg, x1, y1, x2, y2, c1, c2, -1)
    filled_panel(pg, x1 + 1, y1 + 1, x2 - 1, y2 - 1, PANEL_HIGHLIGHT, PANEL_SHADOW, -1 if second else PANEL_FILL)


def draw_list_node(pg: Page, g: Game, i, first, highlight, second):
    """DrawListNode (ovl1:1551) for button definition i (None: nothing): the frame when the definition asks,
    then the label, centred or at (4, 3), plain when `first` or `second`, else with its shadow"""
    if i is None:
        return
    d = camp_tables()[1][i]
    if d.flags & 1:
        framed_panel(pg, d.x, d.y, d.w, d.h, first, second)
    if d.message != 0:
        t = camp_label(g, d.message)
        if d.flags & 4:
            x, y = int((d.w - len(t) * 8) / 2) + 1, int((d.h - 7) / 2)
        else:
            x, y = 4, 3
        c = BUTTON_LIT if highlight else BUTTON_COLOUR
        if second or first:
            text(pg, font8(), t, d.x + x, d.y + y, c, 0)
        else:
            draw_shadow_text(pg, t, d.x + x, d.y + y, c, 0, font8())


def menu_buttons(m: int):
    menus = camp_tables()[0]
    return range(menus[m][2], menus[m][2] + menus[m][3])


def build_menu(g: Game, m: int):
    """BuildMenuButtons (ovl1:1153) for menu m: window 10 cleared in the panels' fill and framed, the header
    (RunCampMenu's) with its shadow at (5, 5) in the menu's colour, each button drawn as let go"""
    pg = g.camp.page
    x, y, w, h = CAMP_WINDOW
    fill(pg, x, y, x + w - 1, y + h - 1, PANEL_FILL)
    framed_panel(pg, x, y, w, h, 0, 0)
    draw_shadow_text(pg, camp_label(g, CAMP_HEADERS[m]), 5, 5, camp_tables()[0][m][4], 0, font8())
    for i in menu_buttons(m):
        draw_list_node(pg, g, i, 0, 0, 0)


def camp_open(g: Game):
    """RunCampMenu's start: the inventory closed first (RestorePortraitPanel), each member's last damage and actions
    cleared (step N5g, src/rules/camp.c r_camp), then the Camp menu"""
    if g.panel_mode:
        g.panel_mode, g.cursor_slot = 0, 0
        g.tails = tailed(g)
    for m in g.members:
        if m.status & 1:
            m.last_damage = 0
            m.last_action[0] = m.last_action[1] = 0
    g.camp = Camp()


def camp_rest(g: Game):
    """(step N5g) Rest Party (CampLoop, src/rules/rest.c) when there is nothing to rest for: no member below its hit
    points, no spell to regain, no member poisoned: the message window cleared (SetTextWindowAndClear(7)), the hours
    panel, then "All characters are fully rested." for two seconds (or a press); the Camp menu built again. The
    monsters' update (AreMonstersNear) is the rules' (the check reads their records); a party with anything to rest
    for is not modelled"""
    for m in g.members:
        if m.status & 1 and (m.hp < m.max_hp or m.status & 2 or any(v < 0 for v in m.spells)):
            raise SystemExit("nui: Rest Party with something to rest for is not modelled")
    g.msgs.append(None)


def camp_pass(g: Game, x: int, y: int, press: bool = False, key: int = 0):
    """one pass of RunCampMenu's loop with the pointer at (x, y) and, when `press`, the left button just
    pressed: the menu asked for built (the first button to light when the menu is another); a press on a
    button flashes it and acts; else the selectable button under the pointer is the one to light; then it is
    lit (the one lit before let go, plainly). The buttons that act here: the menus' Exits, Preferences, Game
    Options, and the Preferences' tunes, sounds and bar graphs; (step N5g) Rest Party when there is nothing to rest for
    (camp_rest). Memorize and Pray (the rules' screens, src/rules/slots.c) are not modelled; (step N9b) the mouse
    (gMouseDisabled); the others (scrolls, load, save, drop, quit: step N7) are flashed and do nothing"""
    c = g.camp
    if c.next != -1:
        build_menu(g, c.next)
        if c.next != c.cur:
            c.hot, c.lit = menu_buttons(c.next)[0], None
        c.cur, c.next = c.next, -1
    hit = None
    defs = camp_tables()[1]
    if press:
        g.key_at = None
        hit = next((i for i in menu_buttons(c.cur) if defs[i].hit(x, y)), None)
    elif key:                                   # (step N5b7) a key, src/kern/menu.asm mkey
        g.key_at = (x, y)
        hit = next((i for i in menu_buttons(c.cur) if defs[i].key and key in (defs[i].key, defs[i].key + 0x100)),
                   None)
        k = key & 0xFF
        if hit is None and k == 0x6E:           # Esc: the Exit (gKeyRemapFrom)
            if c.cur == MENU_CAMP:
                hit = 6
            else:
                c.next = MENU_CAMP
        elif hit is None and k in (0x2B, 0x3D, 0x61):
            hit = c.lit
        elif hit is None and k in (0x60, 0x62) and c.lit is not None:
            bs = menu_buttons(c.cur)
            i = bs.index(c.lit)
            while True:
                i = (i + (1 if k == 0x62 else -1)) % len(bs)
                if defs[bs[i]].flags & 2:
                    break
            c.hot = bs[i]
    if hit is not None:
        draw_list_node(c.page, g, c.lit, 0, 0, 1)
        draw_list_node(c.page, g, hit, 1, 1, 1)
        draw_list_node(c.page, g, hit, 0, 1, 1)
        c.lit, c.hot = None, hit
        if hit in CAMP_EXITS:
            if c.cur == MENU_CAMP:
                g.camp = None
                return
            c.next = MENU_CAMP
        elif hit == 0:
            camp_rest(g)
            c.next = MENU_CAMP
        elif hit == 4:
            c.next = MENU_PREFS
        elif hit == 5:
            c.next = MENU_OPTIONS
        elif hit == 12:
            g.tunes_on = int(not g.tunes_on)
            c.next = MENU_PREFS
        elif hit == 13:
            g.sound_on = int(not g.sound_on)
            c.next = MENU_PREFS
        elif hit == 14:
            g.bar_graphs_on = int(not g.bar_graphs_on)
            c.next = MENU_PREFS
        elif hit == 15:
            g.mouse_disabled = int(not g.mouse_disabled)    # (step N9b)
            c.next = MENU_PREFS
    elif not key and getattr(g, "key_at", None) != (x, y):
        g.key_at = None                         # (the hover waits for the pointer to move after a key, m_kp: the
                                                # camp left and opened again too)
        for i in menu_buttons(c.cur):
            d = defs[i]
            if not g.mouse_disabled and d.flags & 2 and d.over(x, y):
                c.hot = i
                break
    if c.lit != c.hot and c.next == -1:
        draw_list_node(c.page, g, c.lit, 0, 0, 1)
        draw_list_node(c.page, g, c.hot, 0, 1, 1)
        c.lit = c.hot


def camp_step(g: Game, action: str, x: int, y: int, button: int = 1):
    """a step of a tour (tools/hostshots.py CAMP_TOUR): "move" the pointer to (x, y); "click" there with `button`,
    a move, a press and a let go (on the map screen the press goes to the screen's nodes, and the camp's loop runs
    once after it opens; in the camp only a left press is one, its buttons taking no other). Returns the nodes a
    press on the screen called"""
    calls = []
    if g.camp is None:
        if action == "click":
            calls, _ = dispatch_click(screen_nodes(g), g, x, y, button)
            if g.camp is not None:
                camp_pass(g, x, y)
        return calls
    camp_pass(g, x, y)
    if action == "click":
        camp_pass(g, x, y, button == 1)
        if g.camp is not None:
            camp_pass(g, x, y)
    return calls


def draw_pointer(pg: Page, pics, x: int, y: int, icon: int = 0):
    """ShowPointer (1BBE:00ED): the pointer's shape at the mouse position, over everything; clipped by the screen.
    SetMouseItem (07A9:010C) chooses it: with nothing carried gItemIcons[0], hot spot (0, 0); with an item, its
    icon gItemIcons[icon], hot spot (8, 8) (an icon of 0 or below keeps (0, 0))"""
    if icon > 0:
        shape4(pg, pics.items[icon], x - 8, y - 8)
    else:
        shape(pg, pics.pointer, x, y)


def node_table(nodes) -> bytes:
    """the CoCo's copy of list 1b (src/kern/ptr.asm pdisp): for each node, big-endian, its box (x, x + w,
    y, y + h), the presses it takes (bit 0 left, bit 1 right), its callback's kind (0 the view, 1 a
    member's select, 2 a move or a turn, 3 the others: done in later steps, they end the walk) and its
    argument (the slot, or the move's key bits); and from step N4d 4 the inventory opened (OpenInventory, the
    slot), 5 and 6 the next and the previous member's, 7 closed (RestorePortraitPanel); from step N4e 8 the
    character information toggled (ToggleCharacterInfo); from step N4f 9 the camp menu (RunCampMenu); from step N5b3
    10 a hand (ClickHandSlot, the slot: the rules take it); from N5b4 11 a place of the inventory (ClickInventorySlot)
    and 12 the eat box (FeedInventoryMember); from N5b6 13 the floor (ClickFloorItem, the slot); from N5f the spell
    panel's 14 a level (SelectSpellLevel), 15 a row (HandleSpellList), 16 RedrawPartyPanel, 17 the target
    (CastSpellOnTarget, the slot, 0FFh ABORT); from N6d the view is 18 (ClickWallAhead: the rules take it, the walk
    ended here, src/rules/wall.c r_click_view going on to the floor's nodes); from N9b 20 a member's name
    (PickOrSwapMember, the slot, or 0FFh CancelMemberSwap)"""
    out = b""
    for n in nodes:
        mask = 0 if n.flags & NODE_INACTIVE else (1 if n.flags & NODE_LEFT_PRESS else 0) | (2 if n.flags & NODE_RIGHT_PRESS else 0)
        kind, arg = {"view": (18, 0), "select": (1, n.slot), "inventory": (4, n.slot), "next": (5, 0), "prev": (6, 0),
                     "close": (7, 0), "info": (8, 0), "camp": (9, 0), "hand": (10, n.slot), "slot": (11, n.slot), "eat": (12, 0),
                     "floor": (13, n.slot), "level": (14, n.slot), "list": (15, n.slot), "unpanel": (16, 0),
                     "target": (17, n.slot & 0xFF), "swap": (20, n.slot), "unswap": (20, 0xFF)}.get(n.callback, (3, 0))
        if n.callback in MOVE_BITS:
            kind, arg = 2, MOVE_BITS[n.callback]
        out += struct.pack(">HHBBBBB", n.x, n.x + n.w, n.y, n.y + n.h, mask, kind, arg)
    return out


# (step N5b7) the CoCo's keys, by the matrix's row * 8 + column, as the PC's key numbers (the AT keyboard's; 0 none);
# with 80h the kernel's own outside the camp's loop (N, P, the arrows, F1, F2; SPACE but with the spell panel up), which
# it stands for while the camp's loop runs: N, P, the keypad's 8, 2, 4, 6 (its moves), F1, F2: src/kern/inv.asm pkey
KERNEL_KEY = 0x80
KEY_MAP = (0, 31, 50, 48, 33, 19, 34, 35,                       # @ A B C D E F G
           36, 24, 37, 38, 39, 52, 51 | 0x80, 25,               # H I J K L M N O
           26 | 0x80, 17, 20, 32, 21, 23, 49, 18,               # P Q R S T U V W
           47, 22, 46, 96 | 0x80, 98 | 0x80, 92 | 0x80, 102 | 0x80, 61 | 0x80,   # X Y Z UP DOWN LEFT RIGHT SPACE
           11, 2, 3, 4, 5, 6, 7, 8,                             # 0 to 7
           9, 10, 41, 40, 53, 12, 54, 55,                       # 8 9 : ; , - . /
           43, 0, 110, 0, 0, 112 | 0x80, 113 | 0x80, 0)         # ENTER CLEAR BREAK (ALT CTRL) F1 F2 (SHIFT)
SPACE_KEY = 3 * 8 + 7


def key_table(nodes) -> bytes:
    """(step N5b7) a list's keys as src/kern/inv.asm pkey walks them: for each node with a key word (DispatchNodeEvent
    compares the PC's key with +06, then +08), in the list's order, its index, the key's low byte, and a byte: bit 0
    the key's 100h (shifted), bit 7 the word +08 (the right button's); 0FFh ends"""
    out = b""
    for i, n in enumerate(nodes):
        for k, right in ((n.key06, 0), (n.key08, 0x80)):
            if k:
                out += bytes([i, k & 0xFF, (k >> 8) | right])
    return out + b"\xff"


def stick_pointer(jx: int, jy: int):
    """the CoCo's pointer from the right joystick port's two readings, 0 to 63 (src/kern/ptr.asm ptick):
    x 5 * jx (0 to 315), y 25 * jy / 8 (0 to 196)"""
    return 5 * jx, (25 * jy) >> 3


# ---- the CoCo's interface data (step N4a): what START.IMG loads into PHYS_UI and the five blocks after it

PHYS_UI = 0x2A
UI_BASE = 0x2000             # the data page, in the CPU's slot 1 while the interface draws (src/kern/ui.asm)
SHAPE_BASE = 0x4000          # a shape's page, in slot 2
CODE_AT = 0x3800             # the data page's last 2 KB: the interface's banked code (src/kern/text.asm, tools/bank.py)
MEMBER = 32                  # a member's record in the program's party table (src/kern/ui.asm P_ fields)
NO_ITEM = 0xFF
PHYS_UIC = 0x29              # the inventory's page (step N4d): its code at $4000 (src/kern/inv.asm), its data from INV_DATA
INV_DATA = 0x48C0            # (the window's eighth block, which no level uses: tools/nbake.py WIN_MAX is 5)
FX_PAGE = 4                  # (step N5h) the last shape page (PHYS_UI + 5, $2F) holds the effects' code (src/kern/fx.asm)
FX_CODE, FX_END = 0x4900, 0x5000   # at $4900 to $4FFF, which no shape takes (tools/bank.py puts the code there)
INV_REC = 32                 # a member's inventory in the program's table (src/kern/inv.asm I_ fields)
PANEL_LINES = 168            # the inventory's area: x 176 to 319, lines 0 to 167 (RedrawMember case 1's CopyRegion)


def encode_panel(rows) -> bytes:
    """the inventory's area as src/kern/inv.asm idec draws it: for each line of 72 screen bytes, operations that
    never cross the line: 00h + n - 1 and n bytes (n bytes as they are), 40h + n - 1 and a byte (n times),
    80h + n - 1 (n bytes as on the line above, the same columns), n 1 to 64"""
    out = bytearray()
    for y, row in enumerate(rows):
        up = rows[y - 1] if y else None
        i, lit = 0, bytearray()

        def flush():
            nonlocal lit
            while lit:
                n = min(len(lit), 64)
                out.extend(bytes([n - 1]) + lit[:n])
                lit = lit[n:]
        while i < len(row):
            v = 0
            if up is not None:
                while i + v < len(row) and row[i + v] == up[i + v] and v < 64:
                    v += 1
            r = 0
            while i + r < len(row) and row[i + r] == row[i] and r < 64:
                r += 1
            if v >= 2 and v >= r:
                flush()
                out.append(0x80 | (v - 1))
                i += v
            elif r >= 3:
                flush()
                out += bytes([0x40 | (r - 1), row[i]])
                i += r
            else:
                lit.append(row[i])
                i += 1
        flush()
    return bytes(out)


def decode_panel(b: bytes) -> list:
    """encode_panel's lines back (the baker checks the round trip)"""
    rows, i = [], 0
    while len(rows) < PANEL_LINES:
        row = bytearray()
        while len(row) < 72:
            op = b[i]
            i += 1
            n = (op & 0x3F) + 1
            if op & 0x80:
                n = (op & 0x7F) + 1
                row += rows[-1][len(row):len(row) + n]
            elif op & 0x40:
                row += bytes([b[i]]) * n
                i += 1
            else:
                row += b[i:i + n]
                i += n
        rows.append(bytes(row))
    return rows


INFO_REC = 26               # a member's character information in the program's table (src/kern/inv.inc INFO)


def info_record(g: Game, who: int) -> bytes:
    """what the character information shows of a member, in the program's table (src/kern/inv.inc INFO): the
    six stats, the strength's percentile, the armour class, the race, the class, the alignment, the class
    slots' three levels, their experience (big-endian longs) (the rules' state until N5 keeps it)"""
    m = g.members[who]
    if not m.status & 1:
        return bytes(INFO_REC)
    r = bytes(v & 0xFF for v in m.stats + [m.strength_pct, m.ac, m.race, m.class_index, m.alignment] + m.levels)
    return r + struct.pack(">3i", *m.experience)


def name_table(names: list, base: int) -> bytes:
    """a table of names for src/kern/inv.asm: their addresses (big-endian, from `base`), then the 0-ended names"""
    out, at = b"", base + 2 * len(names)
    for nm in names:
        out += struct.pack(">H", at)
        at += len(nm) + 1
    return out + b"".join(nm + b"\0" for nm in names)


def inventory_record(g: Game, who: int) -> bytes:
    """a member's inventory in the program's table (src/kern/inv.asm): the 27 places' icons (NO_ITEM: none),
    the food, the quiver's count (the rules' state until N5 keeps it)"""
    m = g.members[who]
    if not m.status & 1:
        return bytes(INV_REC)
    icons = [item_icon(g, who, k) for k in range(27)]
    r = bytes(NO_ITEM if v is None else v & 0xFF for v in icons) + bytes([m.food, quiver_count(g, who)])
    return r.ljust(INV_REC, b"\0")


def shape_bytes(sh) -> bytes:
    """a shape as ushape draws it: width, height, then a byte a pixel (its VGA colour; 0 not drawn)"""
    return bytes([sh.w, sh.h]) + bytes(0 if v is None else v for v in sh.px)


def member_record(g: Game, who: int) -> bytes:
    """the fields RedrawMember reads, in the program's party table (src/kern/ui.asm, P_ offsets): status,
    name (11), hp, maxHp, m1E, lastDamage, lastAction 0 and 1, the hands' icons (NO_ITEM: empty), CanUseHand
    for each hand (the rules' answer: kept with the state until N5 computes it), effectFlags' low word,
    mDF, mE0, the portrait's slot: (step N7c3) the member's place's (U_PORTS: the face read into the place's storage
    from the card when it is another's, src/rules/faces.c)"""
    m = g.members[who]
    if not m.status & 1:
        return bytes(MEMBER)
    port = who                                  # (step N7c3) each place's own storage, its member's face read into it
    icons = []
    for hand in (0, 1):
        item = m.items[hand]
        icons.append(g.items[item][3] if item else NO_ITEM)
    r = bytes([m.status]) + m.name[:10].ljust(11, b"\0")
    r += bytes([m.hp & 0xFF, m.max_hp & 0xFF, m.m1e, m.last_damage & 0xFF, m.last_action[0] & 0xFF,
                m.last_action[1] & 0xFF, icons[0], icons[1], int(bool(can_use_hand(g, who, 0))),
                int(bool(can_use_hand(g, who, 1)))])
    r += struct.pack(">H", m.effect_flags & 0xFFFF) + bytes([m.m_df, m.m_e0, port])
    return r.ljust(MEMBER, b"\0")


def ui_bake(lv, save: bytes, top, bottom, view, play: bytes, screen: bytes):
    """the interface's seven pages, [(physical block, bytes)], and their symbols: the data page (the guard
    lines' and the interface's dither and solid tables, the 6 by 6 font, the compass, the shapes' directory,
    the party's first state), three pages of item icons, the small shapes and the blocks' background, the
    party's portraits; and the inventory's page (step N4d): INVENT's panel and the play screen's own pixels
    in the same area (`screen`, the baked screen, what closing the inventory puts back), list 2b, the places,
    the party's inventories. Its code (src/kern/inv.asm) is put below INV_DATA by tools/bank.py"""
    import npal
    g = Game(lv, save)
    pics = Pictures(lv, g)
    cols = lv.cols
    sym = {"PHYS_UI": PHYS_UI}
    data = bytearray(8192)
    at = 0

    def put(name, b, align=1):
        nonlocal at
        at = (at + align - 1) // align * align
        sym[name] = UI_BASE + at
        data[at:at + len(b)] = b
        at += len(b)

    def dither(pal):
        return b"".join(bytes(npal.dither_slot(cols[v], pal, p & 1, p >> 1) for v in range(256)) for p in range(4))

    put("U_DGRD", dither(top[:npal.NSHARED]), 256)
    put("U_DBOT", dither(bottom), 256)
    # the guard lines' solid table: the slot, and in the high nibble the contrast rule's (npal.guard_alt)
    put("U_SGRD", bytes(npal.solid_slot(cols, top, bottom, npal.GUARD[0], v) | npal.guard_alt(cols, top, v) << 4
                        for v in range(256)), 256)
    put("U_SBOT", bytes(npal.solid_slot(cols, top, bottom, npal.GUARD[1], v) for v in range(256)), 256)
    f = font6()
    put("U_FONT6", b"".join(bytes(r[0] for r in f.rows(c)) for c in range(128)))
    put("U_CDATA", nb.compass_bin(play, cols, top, bottom, view))
    # the shapes: pages of shapes, none across a page; a directory entry is (physical block, address). Page 5
    # is the inventory's (step N4d): its code below INV_DATA, then its data, then the icons the others leave
    pages = [bytearray() for _ in range(5)] + [bytearray(INV_DATA - SHAPE_BASE)]
    phys = [PHYS_UI + 1 + k for k in range(5)] + [PHYS_UIC]

    def place(sh, *ks):
        b = shape_bytes(sh)
        for k in ks:
            if k == FX_PAGE and len(pages[k]) < FX_CODE - SHAPE_BASE < len(pages[k]) + len(b):
                pages[k] += bytes(FX_END - SHAPE_BASE - len(pages[k]))   # (step N5h) the effects' code's place
            if k == FX_PAGE and FX_CODE - SHAPE_BASE <= len(pages[k]) < FX_END - SHAPE_BASE:
                pages[k] += bytes(FX_END - SHAPE_BASE - len(pages[k]))
            if len(pages[k]) + len(b) <= 8192:
                addr = SHAPE_BASE + len(pages[k])
                pages[k] += b
                return struct.pack(">BH", phys[k], addr)
        raise SystemExit("nui: the shapes do not fit their pages")

    def raw(k, name, b, base=SHAPE_BASE):
        sym[name] = base + len(pages[k])
        pages[k] += b

    # the inventory's data: INVENT's panel by the solid rule, list 2b, the places, the party's inventories;
    # and the play screen's own pixels of the area (the baked screen's: what closing it puts back), in the
    # third icons' page, which src/kern/inv.asm irest maps at $2000 while it reads them (I_PFPG)
    art = picture("INVENT", lv)
    rows = []
    for y in range(PANEL_LINES):
        sl = [npal.solid_slot(cols, top, bottom, y, v, "shared") for v in art[y * W + 176:y * W + W]]
        rows.append(bytes((sl[2 * k] << 4) | sl[2 * k + 1] for k in range(72)))
    prow = [screen[y * 160 + 88:y * 160 + 160] for y in range(PANEL_LINES)]
    enc = {}
    for name, rr in (("I_BG", rows), ("I_PF", prow)):
        enc[name] = encode_panel(rr)
        if decode_panel(enc[name]) != rr:
            raise SystemExit("nui: %s does not decode to itself" % name)
    raw(5, "I_BG", enc["I_BG"])
    raw(5, "I_NODES", node_table(inventory_nodes()))
    sym["NNODES2"] = 47
    raw(5, "I_SLOTS", b"".join(bytes([INV_X[r] - 176, INV_Y[r], INV_KIND[r]]) for r in range(27)))
    # the character information's (step N4e): list 3b, the class slots, the names (the party's inventories and
    # information are the rules' since N5b: src/rules/sync.c, against inventory_record and info_record by
    # tools/nrules.py sync)
    raw(5, "I_NODES3", node_table(info_nodes_coco()))
    # (step N5f) the spell panel's fourteen (list 1a's after its first: before list 1b's) and list 5, the target's
    check_lists()
    raw(5, "I_NSP", node_table(spell_nodes()))
    raw(5, "I_N5", node_table(target_nodes()))
    raw(5, "I_N4", node_table(swap_nodes()))
    sym["NNODES3"] = 32
    raw(5, "I_CSLOT", bytes(v & 0xFF for v in CLASS_SLOTS))
    for name, names in (("I_NSTAT", STAT_NAMES), ("I_NRACE", RACE_NAMES), ("I_NCLASS", CLASS_NAMES),
                        ("I_NBASE", BASE_CLASS_NAMES), ("I_NALIGN", ALIGN_NAMES)):
        raw(5, name, name_table(names, SHAPE_BASE + len(pages[5])))
    raw(5, "I_KMAP", bytes(KEY_MAP))      # (step N5b7) src/kern/inv.asm pkey's
    sym["I_SIZE"] = len(pages[5]) - (INV_DATA - SHAPE_BASE)
    raw(2, "I_PF", enc["I_PF"], UI_BASE)
    sym["PHYS_UIC"], sym["I_PFPG"] = PHYS_UIC, phys[2]
    sym["PHYS_FX"] = phys[FX_PAGE]
    put("U_ICONS", b"".join(place(sh, 0, 1, 2, 5, 4) if sh else b"\0\0\0" for sh in pics.items))
    small = [pics.dead, pics.unconscious, pics.hand_shade, pics.thrown3, pics.thrown4]
    put("U_SMALL", b"".join(place(sh, 3) for sh in small))
    # the blocks' background: INVENT's two pieces (RedrawMember's CopyRegion from page 2) as the GIME shows
    # them by the solid rule, for the top two rows (every line above the guard) and for the third (106 to 155)
    inv = picture("INVENT", lv)
    bgs = b""
    for y0 in (BLOCK_Y[0], BLOCK_Y[2]):
        for r in range(50):
            sr, scol = (r, 0x16) if r < 0x18 else (r - 0x18, 0x1E)
            row = inv[(0xA8 + sr) * W + scol * 8:][:64]
            sl = [npal.solid_slot(cols, top, bottom, y0 + r, v, "shared") for v in row]
            bgs += bytes((sl[2 * k] << 4) | sl[2 * k + 1] for k in range(32))
    addr = SHAPE_BASE + len(pages[3])
    pages[3] += bgs
    sym["U_BGPAGE"], sym["U_BG0"], sym["U_BG1"] = PHYS_UI + 4, addr, addr + 1600
    # (step N7c3) a portrait's storage for each of the first four places, blank; the fifth's and sixth's are in the
    # rules' banks (src/rules/faces.c), whose entries the rules write at the boot. The rules read the faces into them
    # from the card at the boot and as members change (PARTY.BIN, tools/nbake.py party_bin)
    blank = RleShape(bytes(W * 32), 0, 0, 4, 0x20)
    ports = [place(blank, 4) for _ in range(4)]
    if len({e[0] for e in ports}) != 1:
        raise SystemExit("nui: the four portraits' storages are not in one page")
    sym["U_FACEBK"] = ports[0][0]
    for k, e in enumerate(ports):             # (around the effects' code in that page: not one after the other)
        sym["U_FACE%d" % k] = struct.unpack(">H", e[1:])[0]
    put("U_PORTS", b"".join(ports) + b"\0\0\0" * 2)
    # (step N5h) the three flash frames (gFlashFrames: DECORATE's (29, 0), (31, 0), (33, 0), 16 by 16), in the effects'
    # page, which draws them (src/kern/fx.asm, ushape: FlashPartyMembers, FlashViewDamage)
    put("U_FLASH", b"".join(place(nslots.Shape(picture("DECORATE", lv), x, 0, 2, 0x10), FX_PAGE)
                            for x in (0x1D, 0x1F, 0x21)))
    # the party's table is the rules' since N5b (src/rules/sync.c r_sync; tools/nrules.py sync checks it against
    # member_record and prefs_byte)
    put("U_PTR", place(pics.pointer, 0, 1, 2, 3))   # the pointer's shape (step N4c)
    # src/kern/ptr.asm draws it through one slot per colour and band: its colours must be 0Ch to 0Fh, and each
    # one slot at every place below the split (above it, tools/nbake.py checks each level's table)
    if {v for v in pics.pointer.px if v is not None} - {0x0C, 0x0D, 0x0E, 0x0F}:
        raise SystemExit("nui: the pointer has colours other than 0Ch to 0Fh")
    for pal in (top[:npal.NSHARED], bottom):
        for v in range(0x0C, 0x10):
            if len({npal.dither_slot(cols[v], pal, p & 1, p >> 1) for p in range(4)}) != 1:
                raise SystemExit("nui: the pointer's colour %02Xh dithers below the split" % v)
    put("U_NODES", node_table(map_nodes()))
    sym["NNODES"] = 38
    sym["U_SIZE"] = at
    if at > CODE_AT - UI_BASE:
        raise SystemExit("nui: the interface's data page is %d bytes; its code starts at $%04X" % (at, CODE_AT))
    out = [(PHYS_UI, bytes(data))] + [(phys[k], bytes(pg).ljust(8192, b"\0")) for k, pg in enumerate(pages)]
    mp, ms = menu_bake(g, lv)
    sym.update(ms)
    return out + [(PHYS_MENU, mp)], sym


PHYS_MENU = 0x28             # the camp menu's page (step N4f): its data from $4000, its code at MENU_CODE
MENU_BASE, MENU_CODE = 0x4000, 0x5340   # (src/kern/menu.asm, put there by tools/bank.py; n1.asm's camp maps it)
PREF_OF = {0x11: 1, 0x12: 2, 0x13: 3, 0x14: 4}   # a Preferences label's setting: tunes, sounds, bar graphs, mouse


def prefs_byte(g: Game) -> int:
    """the party table's last byte (src/kern/menu.inc P_PREFS): bit 0 the tunes on, bit 1 the sounds"""
    return (1 if g.tunes_on else 0) | (2 if g.sound_on else 0)


def menu_bake(g: Game, lv=None):
    """the camp menu's page (step N4f), from MENU_BASE: the 8 by 8 font (128 glyphs of 8 lines, a byte a line),
    menus 0 to 6 (first button, count, the header's colour and its string: for menus 3 to 6 (steps N5g, N7b) the one the
    rules pass, in M_ARG), their 36 buttons (box, flags, the Preferences setting the label shows, the label's place,
    the label: for a setting, its ON and OFF forms), the strings, each menu's window (M_MWIN: x, y, w, h; menu 5's is
    text window 11, the others' 10); then two buffers, the option field's (24 lines of 88 bytes, under the camp's
    window) and a copy's (8 lines of 88); (step N5g) the rules' block (M_ARG, 100 bytes: src/kern/menu.asm mserv) and
    gDisabledMemberIcon (DECORATE's (72, 88), 16 by 8: M_DIS, its directory entry M_DISR). The code follows at
    MENU_CODE"""
    menus, defs, _ = camp_tables()
    f = font8()
    if (f.w, f.h) != (8, 8):
        raise SystemExit("nui: FONT8.FNT is %d by %d" % (f.w, f.h))
    data = bytearray(MENU_CODE - MENU_BASE)
    sym = {"PHYS_MENU": PHYS_MENU}
    at = 0
    strs = {}

    def put(name, b):
        nonlocal at
        sym[name] = MENU_BASE + at
        data[at:at + len(b)] = b
        at += len(b)

    put("M_FONT", b"".join(r[0:1] for c in range(128) for r in f.rows(c)))
    nbtn = menus[6][2] + menus[6][3]     # (step N7b) through menu 6, Scribe Scrolls' (its Exit and its list)
    strings = bytearray()
    sbase = at + 5 * 7 + 13 * nbtn          # (M_MENUS, M_DEFS, M_KEYS: the strings after them)

    def sref(t: bytes) -> int:
        if t not in strs:
            strs[t] = MENU_BASE + sbase + len(strings)
            strings.extend(t + b"\0")
        return strs[t]

    arg = MENU_CODE - MENU_BASE - 100 - (16 * 8 + 2) - 3  # M_ARG, then M_DIS and M_DISR, below the code
    rec = b""
    for m in range(7):
        head = sref(camp_label(g, CAMP_HEADERS[m])) if m < 3 else MENU_BASE + arg + 3
        rec += bytes([menus[m][2], menus[m][3], menus[m][4]]) + struct.pack(">H", head)
    put("M_MENUS", rec)
    rec = b""
    for i in range(nbtn):
        d = defs[i]
        pref = PREF_OF.get(d.message, 0)
        on, off = 0, 0
        lx = ly = 0
        if d.message:
            if pref:
                saved = g.tunes_on, g.sound_on, g.bar_graphs_on, g.mouse_disabled
                g.tunes_on = g.sound_on = g.bar_graphs_on = 1
                g.mouse_disabled = 0
                t_on = camp_label(g, d.message)
                g.tunes_on = g.sound_on = g.bar_graphs_on = 0
                g.mouse_disabled = 1
                t_off = camp_label(g, d.message)
                g.tunes_on, g.sound_on, g.bar_graphs_on, g.mouse_disabled = saved
                on, off = sref(t_on), sref(t_off)
                t = t_on
            else:
                t = camp_label(g, d.message)
                on = off = sref(t)
            if d.flags & 4:
                lx, ly = int((d.w - len(t) * 8) / 2) + 1, int((d.h - 7) / 2)
            else:
                lx, ly = 4, 3
        if d.x + d.w > 256:                     # (step N5g) menu 3's blocks of the right column: no frame, no label,
            if d.flags & 1 or d.message:        # so nothing of them is drawn (the rules test their boxes)
                raise SystemExit("nui: button %d is drawn past x 255" % i)
            rec += bytes(8) + struct.pack(">HH", 0, 0)
            continue
        rec += bytes([d.x, d.y, d.w, d.h, d.flags & 0xFF, pref, d.x + lx, d.y + ly]) + struct.pack(">HH", on, off)
    put("M_DEFS", rec)
    put("M_KEYS", bytes(d.key & 0xFF for d in defs[:nbtn]))     # (step N5b7) each button's key word's low byte
    if MENU_BASE + at != strs[next(iter(strs))]:
        raise SystemExit("nui: the camp menu's strings are not where their references point")
    put("M_STR", bytes(strings))
    put("M_WIN", bytes(CAMP_WINDOW))
    put("M_MWIN", b"".join(bytes(CAMP_WINDOW if menus[m][1] == 10 else MSG_BOX) for m in range(7)))
    sym["M_SAVE"] = MENU_BASE + at
    at += 24 * 88
    sym["M_BUF"] = MENU_BASE + at
    at += 8 * 88
    sym["M_SIZE"] = at
    if at > arg:
        raise SystemExit("nui: the camp menu's data is %d bytes; its code starts at $%04X" % (at, MENU_CODE))
    dis = nslots.Shape(picture("DECORATE", lv), 9, 0x58, 2, 8)
    at = arg
    put("M_ARG", bytes(100))
    put("M_DIS", shape_bytes(dis))
    put("M_DISR", struct.pack(">BH", PHYS_MENU, sym["M_DIS"]))
    return bytes(data).ljust(8192, b"\0"), sym


# ---- the proof

def blocks():
    """the six party blocks on the screen: (who, x0, y0, x1, y1)"""
    return [(w, SCREEN_COL[w & 1] * 8, BLOCK_Y[w >> 1], SCREEN_COL[w & 1] * 8 + 63, BLOCK_Y[w >> 1] + 49)
            for w in range(6)]


def find_pointer(shot, cols, pointer):
    """where the default pointer (gItemIcons[0], hot spot 0, 0; ShowPointer draws it unclipped by the
    game's regions) is in the shot: the place where all its opaque pixels are the shot's, or none.
    Returns ((x, y), the screen offsets it covers)"""
    opaque = [(c, r, cols[pointer.px[r * pointer.w + c]]) for r in range(pointer.h) for c in range(pointer.w)
              if pointer.px[r * pointer.w + c] is not None]
    c0, r0, v0 = opaque[0]
    for i in range(W * H):
        if shot[i] != v0:
            continue
        px, py = i % W - c0, i // W - r0
        if all(0 <= px + c < W and 0 <= py + r < H and shot[(py + r) * W + px + c] == v
               for c, r, v in opaque):
            return (px, py), {(py + r) * W + px + c for c, r, _ in opaque}
    return None, set()


def cmd_check(a) -> int:
    from PIL import Image
    lv = nb.Level(1)
    save = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    page, kind = party_page(lv, save)
    im = Image.open(a.shot).convert("RGB")
    if im.size != (W, H):
        raise SystemExit("nui: %s is %dx%d, not 320x200" % (a.shot, *im.size))
    shot = [im.getpixel((x, y)) for y in range(H) for x in range(W)]
    model = [lv.cols[v] for v in page]
    g = Game(lv, save)
    pics = Pictures(lv, g)
    where, ptr = find_pointer(shot, lv.cols, pics.pointer)
    in_view = lambda i: VIEW[0] <= i % W <= VIEW[2] and VIEW[1] <= i // W <= VIEW[3]   # noqa: E731
    diff = [i for i in range(W * H) if shot[i] != model[i] and not in_view(i)]
    print("nui check: %s against the model of level %d, cell %d, facing %d (gBarGraphsOn %d)"
          % (Path(a.shot).name, g.level, g.cell, g.facing, g.bar_graphs_on))
    if where:
        print("  the pointer at (%d, %d): %d pixels drawn (%d of them outside the view)"
              % (where[0], where[1], len(ptr), sum(1 for i in ptr if not in_view(i))))
    else:
        print("  no pointer found")
    owner = {}
    for w, x0, y0, x1, y1 in blocks():
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                owner[y * W + x] = w
    counts = {w: 0 for w in range(6)}
    counts["else"] = 0
    total = 0
    for i in diff:
        if i in ptr:
            continue
        counts[owner.get(i, "else")] += 1
        total += 1
    for w, x0, y0, x1, y1 in blocks():
        st = "member %d" % w if g.members[w].status & 1 else "empty   "
        print("  block %d (%s, x %3d to %3d, y %3d to %3d): %5d of 3,200 pixels differ" % (w, st, x0, x1, y0, y1, counts[w]))
    print("  elsewhere (outside the 3D view):               %5d pixels differ" % counts["else"])
    for w in range(6):
        if g.members[w].status & 1:
            print("  member %d: hands shaded %s, CanUseHand %d %d"
                  % (w, [hand_shaded(g, w, h) for h in (0, 1)], can_use_hand(g, w, 0), can_use_hand(g, w, 1)))
    if a.out:
        out = Image.new("RGB", (W * 3, H))
        px = out.load()
        for i in range(W * H):
            x, y = i % W, i // W
            px[x, y] = shot[i]
            px[W + x, y] = model[i]
            if i in ptr:
                c = (255, 0, 0)
            elif in_view(i):
                c = (40, 40, 40)
            elif shot[i] != model[i]:
                c = (255, 255, 255)
            else:
                c = (0, 0, 0)
            px[2 * W + x, y] = c
        Path(a.out).mkdir(parents=True, exist_ok=True)
        dest = Path(a.out) / ("nui-" + Path(a.shot).name)
        out.resize((W * 6, H * 2), Image.NEAREST).save(dest)
        print("  wrote %s (the shot, the model, the differences: white, the pointer red)" % dest)
    return 0 if total == 0 else 1


MSG_AREA = (0, 170, 288, 200)               # the message window and its frame: x0, y0, x1, y1 (exclusive)


def cmd_walk(a) -> int:
    """the model's message window against the host's walk (tools/hostshots.py walk): after each key, every
    pixel of MSG_AREA"""
    import json
    from PIL import Image
    lv = nb.Level(1)
    g = Game(lv, (REPO / "eob" / "EOBDATA.SAV").read_bytes())
    d = Path(a.dir)
    keys = json.loads((d / "walk.json").read_text())["keys"]
    import hostshots
    pics = Pictures(lv, g)
    pg = Page(nb.playfield_page(), KIND_PICTURE)
    tw = TextWindow(pg)
    steps = [(g.cell, g.facing, b"")] + walk_messages(lv, g.cell, g.facing, keys)
    bad = 0
    x0, y0, x1, y1 = MSG_AREA
    for i, (cell, facing, msg) in enumerate(steps):
        tw.draw(msg)
        im = Image.open(d / ("walk-%02d.png" % i)).convert("RGB").load()
        diff = sum(1 for y in range(y0, y1) for x in range(x0, x1) if im[x, y] != lv.cols[pg.pix[y * W + x]])
        if i:                                 # the pointer, left on the button clicked (step N4c)
            bx, by = hostshots.BUTTON[keys[i - 1]]
            diff += sum(1 for r in range(16) for c in range(16) if pics.pointer.px[r * 16 + c] is not None
                        and im[bx + c, by + r] != lv.cols[pics.pointer.px[r * 16 + c]])
        bad += diff != 0
        print("nui walk: %02d %-5s cell %4d facing %d %-26r cursor (%d, %d): %s" % (
            i, (["start"] + keys)[i], cell, facing, msg, tw.col, tw.row, "the same" if not diff else "%d pixels differ" % diff))
    print("nui walk: %d shots, %d differ" % (len(steps), bad))
    return 1 if bad else 0


def cmd_pointer(a) -> int:
    """the model's pointer (draw_pointer over the fixture's play screen) against the host's shots after clicks
    where no node is (tools/hostshots.py pointer): every pixel outside the 3D view, and the pointer's own
    pixels inside it"""
    import json
    from PIL import Image
    lv = nb.Level(1)
    save = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    g = Game(lv, save)
    pics = Pictures(lv, g)
    base, _ = party_page(lv, save)
    d = Path(a.dir)
    nodes = map_nodes()
    bad = 0
    for i, (x, y) in enumerate(json.loads((d / "pointer.json").read_text())["points"]):
        if any(n.hit(x, y) for n in nodes):
            raise SystemExit("nui pointer: (%d, %d) is in a node" % (x, y))
        pg = Page(base, KIND_PICTURE)
        draw_pointer(pg, pics, x, y)
        mine = {(y + r) * W + x + c for r in range(16) for c in range(16)
                if pics.pointer.px[r * 16 + c] is not None and x + c < W and y + r < H}
        im = Image.open(d / ("pointer-%02d.png" % i)).convert("RGB").load()
        in_view = lambda j: VIEW[0] <= j % W <= VIEW[2] and VIEW[1] <= j // W <= VIEW[3]   # noqa: E731
        diff = sum(1 for j in range(W * H) if (j in mine or not in_view(j)) and im[j % W, j // W] != lv.cols[pg.pix[j]])
        bad += diff != 0
        print("nui pointer: %02d at (%3d, %3d): %3d of its pixels on screen; %s" % (
            i, x, y, len(mine), "the same" if not diff else "%d pixels differ" % diff))
    print("nui pointer: %d shots, %d differ" % (i + 1, bad))
    return 1 if bad else 0


def cmd_carry(a) -> int:
    """the model's pointer carrying an item (draw_pointer with its icon, over the fixture's play screen) against
    the host's shots of tools/hostshots.py carry: every pixel outside the 3D view, and the icon's own inside it"""
    import json
    from PIL import Image
    sys.path.insert(0, str(HERE))
    import hostshots
    lv = nb.Level(1)
    d = Path(a.dir)
    meta = json.loads((d / "carry.json").read_text())
    bad = n = 0
    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    for icon in meta["icons"]:
        save = hostshots.carry_save(base, icon)
        g = Game(lv, save)
        pics = Pictures(lv, g)
        page, _ = party_page(lv, save)
        sh = pics.items[icon]
        for i, (x, y) in enumerate(meta["points"], 1):
            pg = Page(page, KIND_PICTURE)
            draw_pointer(pg, pics, x, y, icon)
            mine = {j for j in range(W * H) if pg.kind[j] == KIND_SHAPE}
            im = Image.open(d / ("carry-%02x-%02d.png" % (icon, i))).convert("RGB").load()
            in_view = lambda j: VIEW[0] <= j % W <= VIEW[2] and VIEW[1] <= j // W <= VIEW[3]   # noqa: E731
            diff = sum(1 for j in range(W * H)
                       if (j in mine or not in_view(j)) and im[j % W, j // W] != lv.cols[pg.pix[j]])
            bad += diff != 0
            n += 1
            print("nui carry: icon %02x at (%3d, %3d): %3d of its pixels on screen; %s" % (
                icon, x, y, len(mine), "the same" if not diff else "%d pixels differ" % diff))
    print("nui carry: %d shots, %d differ" % (n, bad))
    return 1 if bad else 0


def cmd_inventory(a) -> int:
    """the model's inventory against the host's shots (tools/hostshots.py inventory): for each run, each click
    through dispatch_click on the screen's list, then the play screen (party_page: the blocks, or the
    inventory over them) and the pointer at the click, every pixel outside the 3D view; with --out, the shot,
    the model and the differences of each shot that differs"""
    import json
    from PIL import Image
    lv = nb.Level(1)
    d = Path(a.dir)
    meta = json.loads((d / ("%s.json" % a.what)).read_text())
    in_view = lambda j: VIEW[0] <= j % W <= VIEW[2] and VIEW[1] <= j // W <= VIEW[3]   # noqa: E731
    bad = n = 0
    for run in meta["runs"]:
        save = (d / ("%s-%s.SAV" % (a.prefix, run))).read_bytes()
        g = Game(lv, save)
        decay_food(g)                       # the host's timer of effect 14 runs once before the first click's shot
        pics = Pictures(lv, g)
        for i, (x, y) in enumerate(meta["clicks"]):
            calls, _ = dispatch_click(screen_nodes(g), g, x, y, 1)
            page, _ = party_page(lv, save, game=g)
            pg = Page(page, KIND_PICTURE)
            draw_pointer(pg, pics, x, y)
            im = Image.open(d / ("%s-%s-%02d.png" % (a.prefix, run, i + 1))).convert("RGB")
            px = im.load()
            diff = [j for j in range(W * H) if not in_view(j) and px[j % W, j // W] != lv.cols[pg.pix[j]]]
            n += 1
            bad += bool(diff)
            st = ("the blocks", "inventory of %d", "info of %d")[g.panel_mode]
            st = st % g.inventory_member if g.panel_mode else st
            print("nui %s: %-7s %02d click (%3d, %3d), nodes %-14s %-15s %s" % (
                a.what, run, i + 1, x, y, ",".join(map(str, calls)), st, "the same" if not diff else "%d pixels differ" % len(diff)))
            if diff and a.out:
                out = Image.new("RGB", (W * 3, H))
                o = out.load()
                for j in range(W * H):
                    xx, yy = j % W, j // W
                    o[xx, yy] = px[xx, yy]
                    o[W + xx, yy] = lv.cols[pg.pix[j]]
                o2 = set(diff)
                for j in range(W * H):
                    o[2 * W + j % W, j // W] = (255, 255, 255) if j in o2 else (0, 0, 0)
                Path(a.out).mkdir(parents=True, exist_ok=True)
                out.resize((W * 6, H * 2), Image.NEAREST).save(Path(a.out) / ("nui-%s-%s-%02d.png" % (a.prefix, run, i + 1)))
    print("nui %s: %d shots, %d differ" % (a.what, n, bad))
    return 1 if bad else 0


def cmd_camp(a) -> int:
    """the model's camp menu against the host's shots (tools/hostshots.py camp): each step of the tour through
    camp_step, then the play screen (party_page, the camp's window over the view while it is up) and the
    pointer, every pixel (outside the 3D view while the camp is closed); with --out, the shot, the model and
    the differences of each shot that differs"""
    import json
    from PIL import Image
    lv = nb.Level(1)
    d = Path(a.dir)
    tour = json.loads((d / "camp.json").read_text())["tour"]
    save = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    g = Game(lv, save)
    decay_food(g)
    pics = Pictures(lv, g)
    in_view = lambda j: VIEW[0] <= j % W <= VIEW[2] and VIEW[1] <= j // W <= VIEW[3]   # noqa: E731
    bad = 0
    for i, (act, x, y) in enumerate(tour):
        calls = camp_step(g, act, x, y)
        page, _ = party_page(lv, save, game=g)
        pg = Page(page, KIND_PICTURE)
        draw_pointer(pg, pics, x, y)
        im = Image.open(d / ("camp-%02d.png" % (i + 1))).convert("RGB")
        px = im.load()
        diff = [j for j in range(W * H) if (g.camp is not None or not in_view(j)) and px[j % W, j // W] != lv.cols[pg.pix[j]]]
        bad += bool(diff)
        st = "closed" if g.camp is None else "menu %d, lit %s" % (g.camp.cur, g.camp.lit)
        print("nui camp: %02d %-5s (%3d, %3d) nodes %-8s %-18s %s" % (i + 1, act, x, y, ",".join(map(str, calls)), st,
                                                                  "the same" if not diff else "%d pixels differ" % len(diff)))
        if diff and a.out:
            out = Image.new("RGB", (W * 3, H))
            o = out.load()
            ds = set(diff)
            for j in range(W * H):
                xx, yy = j % W, j // W
                o[xx, yy] = px[xx, yy]
                o[W + xx, yy] = lv.cols[pg.pix[j]]
                o[2 * W + xx, yy] = (255, 255, 255) if j in ds else (0, 0, 0)
            Path(a.out).mkdir(parents=True, exist_ok=True)
            out.resize((W * 6, H * 2), Image.NEAREST).save(Path(a.out) / ("nui-camp-%02d.png" % (i + 1)))
    print("nui camp: %d shots, %d differ" % (len(tour), bad))
    return 1 if bad else 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("shot", nargs="?", default=str(SHOT))
    c.add_argument("--out")
    c = sub.add_parser("walk")
    c.add_argument("dir", nargs="?", default=str(HERE.parent / "build" / "hostshots"))
    c = sub.add_parser("pointer")
    c.add_argument("dir", nargs="?", default=str(HERE.parent / "build" / "hostshots"))
    c = sub.add_parser("carry")
    c.add_argument("dir", nargs="?", default=str(HERE.parent / "build" / "hostshots"))
    for name, prefix in (("inventory", "inv"), ("info", "info")):
        c = sub.add_parser(name)
        c.add_argument("dir", nargs="?", default=str(HERE.parent / "build" / "hostshots"))
        c.add_argument("--out")
        c.set_defaults(what=name, prefix=prefix)
    c = sub.add_parser("camp")
    c.add_argument("dir", nargs="?", default=str(HERE.parent / "build" / "hostshots"))
    c.add_argument("--out")
    a = p.parse_args(argv[1:])
    return {"walk": cmd_walk, "camp": cmd_camp, "pointer": cmd_pointer, "carry": cmd_carry, "inventory": cmd_inventory, "info": cmd_inventory}.get(a.cmd, cmd_check)(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
