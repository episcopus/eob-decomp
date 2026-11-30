#!/usr/bin/env python3
"""nchargen.py: character creation's model (step N7d2, docs/PLAN.md section 4.7): overlay 0 of EOB.EXE (src/EOV0.C) as
it draws on the PC's pages, in VGA indices, so that the PC's golden screens check it (`nchargen.py golden`) and the
CoCo's screens are checked against it (tools/n1check.py, through tools/nstart.py's conversion).

  nchargen.py golden     the model against the new-party and new-character goldens' screens
  nchargen.py dat OUT    CHARGEN.DAT, the CoCo's: the colours, page 0 and page 2 as InitPanelScreens leaves them, the
                         shapes (the box's ten cells, the seventeen icons)
  nchargen.py show OUT.png WHICH [ANIM]   the CoCo's screen the model draws (new, race, class, alignment)

The CoCo's side (src/rules/chargen.c, title.c): the same operations on pages of palette slots, sixteen colours of
character creation's own (the interface's colours it draws their nearest, the rest chosen for the pictures and
dithered: tools/npal.py's rule). A picture is dithered where it is first put (CHARGEN on page 0, CHARGENB on page 2, a
shape where it is drawn) and copied as bytes after, so the model carries slots through the copies as the CoCo does.

CHARGEN.DAT: sector 0 the header, then page 0 (63 sectors), page 2 (63), the shapes:
  0 to 15       the sixteen colours
  16 to 271     each VGA colour's slot, the nearest
  272, 274, 276 page 0's, page 2's and the shapes' first sectors (u16, big-endian), 278 the shapes' sectors
  280           each shape's offset in the shapes (u16, big-endian), 27 of them: the box's ten cells, the icons
A shape: its bytes a line and its lines, then each line's (keep, pixels) byte pairs, for the parity of the x it is
drawn at; no shape crosses an 8 KB page.

The PC's pages (InitPanelScreens, ovl0:2547): page 0 is the one shown; page 3 the overlay screen each
LoadOverlayScreen reads (CHARGENA: the 44 faces; CHARGEN: the screen, also into page 0; CHARGENB: the ten cells of
the box's animation, row 0, and the icons); page 2 CHARGENB copied (CopyPage, the VGA modes), then the right panel's
background (page 0's columns 12h to 25h, lines 40h to BFh) saved to its top left. The panels draw on page 2 and copy
to page 0 (DrawCharPanel, ShowSelectBoxPrompt, DrawPanelIcon, AnimateMemberBox). Things that change with the clock are
the model's arguments: the box's animation frame (AnimateMemberBox's gBoxAnimFrame) and the box frame's colour step
(DrawRowList's gSelectFrameStep).
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import nui  # noqa: E402
import nslots  # noqa: E402
import wwfmt  # noqa: E402

GOLDEN = nb.REPO / "tests" / "sessions" / "golden"
EXE = nb.REPO / "eob" / "EOB.EXE"
REGION2 = (19, 64, 20, 128, 6, 12)      # gRegions[2]: left (columns), top, width, height, attr 1, attr 2
PANELS = {1: (0, 16, 16, 12, 15, 6), 2: (0, 16, 23, 0, 15, 6), 3: (0, 16, 16, 0, 15, 6)}   # gPanels[1..3] (ds:017F)
BOX_X = (0x10, 0x50, 0x10, 0x50)        # gMemberBoxX, gMemberBoxY (ds:6079, 607D): PickRace's DrawRect
BOX_Y = (0x3F, 0x3F, 0x7F, 0x7F)
CBOX_X = (16, 80, 16, 80)               # gChargenBoxX, gChargenBoxY (ds:5E54, 5E5C)
CBOX_Y = (63, 63, 127, 127)
FRAME_RECTS = ((183, 1, 247, 52), (255, 1, 319, 52), (183, 53, 247, 104), (255, 53, 319, 104), (183, 105, 247, 156),
               (255, 105, 319, 156), (16, 63, 48, 96), (80, 63, 112, 96), (16, 127, 48, 160), (80, 127, 112, 160),
               (176, 66, 208, 97), (208, 66, 240, 97), (240, 66, 272, 97), (272, 66, 304, 97))   # gSelectFrameRects
FRAME_COLOURS = (15, 0xB0, 0xB2, 0xB4, 0xB6, 0xB8, 0xBA, 0xBC, 12, 0xBC, 0xBA, 0xB8, 0xB6, 0xB4, 0xB2, 0xB0)  # ds:1CE7
RACE_MASKS = (63, 1979, 30715, 241, 2289, 177)              # gRaceClassMasks (ds:6081)
ALIGN_MASKS = (511, 7, 1, 511, 511, 510, 511, 510, 511, 510, 510, 510, 511, 7, 511)   # gClassAlignmentMasks (ds:6099)
S_PROMPT, S_RACE, S_CLASS, S_ALIGN = 0x61CB, 0x623F, 0x624C, 0x625A    # gStrSelectBoxPrompt, gStrSelectRace, ...


def image() -> bytes:
    """EOB.EXE's load image (its far data: segment * 16 + offset)"""
    d = EXE.read_bytes()
    last, pages, _, hdr = struct.unpack_from("<HHHH", d, 2)
    return d[hdr * 16:pages * 512 - (512 - last if last else 0)]


def far(seg: int, off: int, n: int) -> bytes:
    return image()[seg * 16 + off:seg * 16 + off + n]


def cstr(off: int) -> bytes:
    dg = nslots.dg()
    return dg[off:dg.index(b"\0", off)]


class IconDef:
    """gPanelIconDefs (2084:0000): the cell (x and w in columns, y, h), its offset in the rectangle (m04, m05), its
    rectangle row (m06) and its place on the screen (m07 in columns, m08)"""

    def __init__(self, b: bytes):
        self.x, self.y, self.w, self.h, self.m04, self.m05, self.m06, self.m07, self.m08 = b


ICON_DEFS = None
ICON_RECTS = None
ROW_DEFS = None


def tables():
    global ICON_DEFS, ICON_RECTS, ROW_DEFS
    if ICON_DEFS is None:
        ICON_DEFS = [IconDef(far(0x2084, 9 * i, 9)) for i in range(17)]
        ICON_RECTS = [tuple(far(0x2080, 4 * i, 4)) for i in range(40)]      # left (columns), top, width, height
        ROW_DEFS = [tuple(far(0x206B, 8 * i, 5)) for i in range(41)]        # x (columns), y, width, height, key


def cps(name: str) -> bytes:
    for k in range(1, 7):
        try:
            return wwfmt.unpack(wwfmt.find("EOBDATA%d.PAK:%s.CPS" % (k, name), nb.EOB))[0][:64000]
        except (Exception, SystemExit):
            continue
    raise SystemExit("nchargen: %s.CPS is in no PAK" % name)


def find_mask_bit(i: int, mask: int) -> int:
    """FindMaskBit (14EF:0000): the i-th selectable entry (mask -1: every one)"""
    if mask == -1:
        return i
    n = -1
    for e in range(32):
        if mask & (1 << e):
            n += 1
            if n == i:
                return e
    return 32


def count_mask_bits(n: int, mask: int) -> int:
    return n if mask == -1 else sum(1 for i in range(n) if mask & (1 << i))


class Chargen:
    """the panel's pages as InitPanelScreens leaves them, and overlay 0's drawing"""

    def __init__(self):
        tables()
        self.font8 = nui.font8()
        a, c, b = cps("CHARGENA"), cps("CHARGEN"), cps("CHARGENB")
        self.faces = [nui.RleShape(a, (i % 10) * 4, (i // 10) * 0x20, 4, 0x20) for i in range(0x2C)]
        self.box_cells = [nui.RleShape(b, i * 4, 0, 4, 0x20) for i in range(10)]
        self.icons = [nui.RleShape(b, d.x, d.y, d.w, d.h) if d.w else None for d in ICON_DEFS]
        self.p0 = nui.Page(c, nui.KIND_PICTURE)
        self.p2 = nui.Page(b, nui.KIND_PICTURE)
        self.g0, self.g2 = dither(c), dither(b)
        self.gshapes = [shape_slots(sh, x, y) if sh is not None else None for sh, x, y in shape_places(self)]
        self.copy(0, 0x12, 0x40, 2, 0, 0, 0x14, 0x80)
        self.initial = (bytearray(self.g0), bytearray(self.g2))
        self.member = 0
        self.frame_index = -1                               # DrawRowList's gSelectFrameIndex
        self.box_frame = -1                                 # AnimateMemberBox's gBoxAnimDrawnFrame

    def page(self, n: int) -> nui.Page:
        return self.p0 if n == 0 else self.p2

    def gpage(self, n: int) -> bytearray:
        return self.g0 if n == 0 else self.g2

    def copy(self, sp, scol, sy, dp, dcol, dy, cols, rows):
        """CopyRegion (19F3:000E) from page sp to page dp"""
        nui.copy_region(self.page(sp), scol, sy, self.page(dp), dcol, dy, cols, rows)
        s, d = self.gpage(sp), self.gpage(dp)
        for r in range(rows):
            a, b = (sy + r) * 320 + scol * 8, (dy + r) * 320 + dcol * 8
            d[b:b + cols * 8] = s[a:a + cols * 8]

    def gtext(self, pn, s, x, y, c):
        """t_text's: glyph pixels in colour c's slot; CR back to x and a line down"""
        g, slot, left = self.gpage(pn), base()[1][c], x
        for ch in s:
            if ch == 0:
                break
            if ch == 0x0D:
                x, y = left, y + 8
                continue
            for r, row in enumerate(self.font8.rows(ch & 0x7F)):
                for i in range(8):
                    if row[0] & (0x80 >> i):
                        g[(y + r) * 320 + x + i] = slot
            x += 8

    def grect(self, pn, x1, y1, x2, y2, c):
        g, slot = self.gpage(pn), base()[1][c]
        for x in range(x1, x2 + 1):
            g[y1 * 320 + x] = g[y2 * 320 + x] = slot
        for y in range(y1, y2 + 1):
            g[y * 320 + x1] = g[y * 320 + x2] = slot

    def gshape(self, pn, k, x, y):
        sh, g = self.gshapes[k], self.gpage(pn)
        w = (self.box_cells + self.icons)[k].w
        for i, v in enumerate(sh):
            if v is not None:
                g[(y + i // w) * 320 + x + i % w] = v

    def shadow(self, pn, s, x, y, c):
        nui.draw_shadow_text(self.page(pn), s, x, y, c, 0, self.font8)
        self.gtext(pn, s, x - 1, y, 0xC)
        self.gtext(pn, s, x, y + 1, 0xC)
        self.gtext(pn, s, x - 1, y + 1, 0xC)
        self.gtext(pn, s, x, y, c)

    def text(self, pn, s, x, y, c):
        nui.text(self.page(pn), self.font8, s, x, y, c, 0)
        self.gtext(pn, s, x, y, c)

    def icon(self, index: int, row: int = 0):
        """DrawPanelIcon (ovl0:0128), mode 0: the rectangle row's background on page 2 at (14h columns, 0), the icon's
        cell over it, then to page 0 at the icon's place"""
        d = ICON_DEFS[index]
        left, top, w, h = ICON_RECTS[d.m06 + row]
        self.copy(2, left, top, 2, 0x14, 0, w, h)
        if self.icons[index] is not None:
            nui.shape(self.p2, self.icons[index], (0x14 << 3) + d.m04, d.m05)
            self.gshape(2, 10 + index, (0x14 << 3) + d.m04, d.m05)
        self.copy(2, 0x14, 0, 0, d.m07, d.m08, w, h)

    def prompt(self):
        """ShowSelectBoxPrompt (ovl0:1071) and DrawPartyStatus (ovl0:0504) with no member named"""
        self.copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80)
        self.shadow(2, cstr(S_PROMPT), 0xA8, 0x10, 0xF)
        self.copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80)
        self.icon(0x0E)

    def row_frame(self, index: int, step: int | None):
        """DrawRowList (0D1C:0454): the frame of rectangle `index` (-1 none) in the colour of `step` (None: a change,
        the old one drawn over in 0Ch)"""
        if self.frame_index != index and self.frame_index != -1:
            self.rect(0, *FRAME_RECTS[self.frame_index], 0xC)
        self.frame_index = index
        if index != -1 and step is not None:
            self.rect(0, *FRAME_RECTS[index], FRAME_COLOURS[step])

    def rect(self, pn, x1, y1, x2, y2, c):
        nui.rect(self.page(pn), x1, y1, x2, y2, c)
        self.grect(pn, x1, y1, x2, y2, c)

    def animate(self, frame: int):
        """AnimateMemberBox (ovl0:1224) drawing `frame` of the member's box"""
        if frame == self.box_frame:
            return
        m = self.member
        self.copy(2, m * 4, 0x80, 2, 0x24, 0x80, 4, 0x20)
        nui.shape(self.p2, self.box_cells[frame], 0x120, 0x80)
        self.gshape(2, frame, 0x120, 0x80)
        self.copy(2, 0x24, 0x80, 0, CBOX_X[m] >> 3, CBOX_Y[m] + 1, 4, 0x20)
        self.box_frame = frame

    def options(self, pn: int, names, mask: int, sel: int):
        """DrawOptionList (14EF:0154) in window 2, row `sel` in colour B (gMouseDisabled)"""
        x0, y0, _, h, a, b = PANELS[pn]
        if pn != 1:
            h = count_mask_bits(15 if pn == 2 else 9, mask)
        x, y = (REGION2[0] + x0) * 8, REGION2[1] + y0
        for i in range(h):
            e = find_mask_bit(i, mask)
            self.shadow(0, names[e], x, y + 8 * i, a)
            if i == sel:
                self.text(0, names[e], x, y + 8 * i, b)

    def pick_head(self, s: int, back: bool):
        """the pickers' heads: the panel's background to page 0, the caption, the BACK icon (PickClass, PickAlignment)"""
        self.copy(2, 0, 0, 0, 0x12, 0x40, 0x14, 0x80)
        self.shadow(0, cstr(s), 0x93, 0x43, 9)
        if back:
            self.icon(5)


# ---- the CoCo's side

UI_DRAWN = (6, 9, 12, 15) + FRAME_COLOURS     # what the program draws in: the lists, the captions, the shadow, frames
N_SHAPES = 27
_BASE = None


def base():
    """(the sixteen colours, each VGA colour's slot, the colours)"""
    global _BASE
    if _BASE is None:
        import npal
        import palette_study as ps
        from collections import Counter
        cl = nb_cols()
        fixed = sorted(set(npal.nearest(cl[i], list(range(64))) for i in UI_DRAWN))
        cnt = Counter()
        for name in ("CHARGEN", "CHARGENB", "CHARGENA"):
            cnt.update(cl[v] for v in cps(name))
        pal = fixed + npal.choose(ps.Hist(cnt, True), fixed, 16 - len(fixed))
        cmap = [pal.index(npal.nearest(cl[i], pal)) for i in range(256)]
        _BASE = (pal, cmap, cl)
    return _BASE


def dither(pix: bytes) -> bytearray:
    """a picture's 64,000 VGA pixels as slots, each dithered where it is"""
    import npal
    pal, _, cl = base()
    return bytearray(npal.dither_slot(cl[v], pal, i % 320, i // 320) for i, v in enumerate(pix[:64000]))


def shape_slots(sh, x, y) -> list:
    """a shape's pixels as slots, dithered where it is drawn (None: not drawn)"""
    import npal
    pal, _, cl = base()
    return [None if v is None else npal.dither_slot(cl[v], pal, x + i % sh.w, y + i // sh.w)
            for i, v in enumerate(sh.px)]


def shape_rows(sh, x, y) -> bytes:
    """the CoCo's form of a shape drawn at (x, y) (src/rules/title.c t_shape): bytes a line, lines, the pairs"""
    s = shape_slots(sh, x, y)
    b0 = x >> 1
    wb = ((x + sh.w - 1) >> 1) - b0 + 1
    out = bytearray([wb, sh.h])
    for r in range(sh.h):
        keep, pix = [0xFF] * wb, [0] * wb
        for c in range(sh.w):
            v = s[r * sh.w + c]
            if v is None:
                continue
            i, hi = ((x + c) >> 1) - b0, (x + c) % 2 == 0
            keep[i] &= 0x0F if hi else 0xF0
            pix[i] |= v << 4 if hi else v
        for i in range(wb):
            out += bytes([keep[i], pix[i]])
    return bytes(out)


def shape_places(c) -> list:
    """each shape's cell and where it is drawn: the box's cells on page 2 at (120h, 80h), the icons at (A0h + m04,
    m05)"""
    out = [(sh, 0x120, 0x80) for sh in c.box_cells]
    for d, sh in zip(ICON_DEFS, c.icons):
        out.append((sh, (0x14 << 3) + d.m04, d.m05))
    return out


def cmd_dat(out: str) -> int:
    pal, cmap, _ = base()
    c = Chargen()
    blob = bytearray()
    offs = []
    for sh, x, y in shape_places(c):
        rows = shape_rows(sh, x, y) if sh is not None else bytes([0, 0])
        if (len(blob) >> 13) != ((len(blob) + len(rows) - 1) >> 13):
            blob += bytes(0x2000 - (len(blob) & 0x1FFF))
        offs.append(len(blob))
        blob += rows
    head = bytearray(512)
    head[0:16] = bytes(pal)
    head[16:272] = bytes(cmap)
    nsh = (len(blob) + 511) // 512
    struct.pack_into(">HHHH", head, 272, 1, 64, 127, nsh)
    for k, o in enumerate(offs):
        struct.pack_into(">H", head, 280 + 2 * k, o)
    g0, g2 = c.initial
    Path(out).write_bytes(bytes(head) + pack(g0).ljust(63 * 512, b"\0") + pack(g2).ljust(63 * 512, b"\0")
                          + bytes(blob).ljust(nsh * 512, b"\0"))
    print("nchargen: %s, %d bytes of shapes; the sixteen colours %s" % (out, len(blob), " ".join("%02X" % g for g in pal)))
    return 0


def pack(slots) -> bytes:
    return bytes((slots[2 * i] << 4) | slots[2 * i + 1] for i in range(32000))


def new_party(frame_step: int | None) -> Chargen:
    """RunCharacterPanel (ovl0:28F9) to its first key wait: the prompt, the first box's frame"""
    c = Chargen()
    c.prompt()
    c.row_frame(6, None)
    if frame_step is not None:
        c.row_frame(6, frame_step)
    return c


def picker(which: str, anim: int, race: int = 0, cls: int = 0) -> Chargen:
    """CreateCharacter (ovl0:23EC) for box 0 from the keys, at `which` ("race", "class", "alignment") waiting, the
    box's animation at `anim`"""
    c = new_party(None)
    c.row_frame(-1, None)                                   # (ENTER: DrawRowList(-1))
    c.animate_off = None
    c.rect(0, BOX_X[0], BOX_Y[0], BOX_X[0] + 0x20, BOX_Y[0] + 0x21, 0xC)        # PickRace
    c.pick_head(S_RACE, False)
    c.options(1, nui.RACE_NAMES, -1, 0 if which == "race" else race)
    if which == "race":
        c.animate(anim)
        return c
    c.pick_head(S_CLASS, True)
    mask = RACE_MASKS[race >> 1]
    c.options(2, nui.CLASS_NAMES, mask, 0 if which == "class" else None)
    if which == "class":
        c.animate(anim)
        return c
    c.pick_head(S_ALIGN, True)
    c.options(3, nui.ALIGN_NAMES, ALIGN_MASKS[cls], 0)
    c.animate(anim)
    return c


def compare(pg: nui.Page, png: Path) -> list:
    from PIL import Image
    cl = nb_cols()
    px = Image.open(png).convert("RGB").load()
    return [(x, y) for y in range(200) for x in range(320)
            if max(abs(a - b) for a, b in zip(cl[pg.pix[y * 320 + x]], px[x, y])) > 4]


_COLS = None


def nb_cols():
    global _COLS
    if _COLS is None:
        pal = wwfmt.find("EOBDATA2.PAK:EOBPAL.COL", nb.EOB)
        _COLS = [tuple(nb.vga_rgb(v & 0x3F) for v in pal[3 * i:3 * i + 3]) for i in range(256)]
    return _COLS


def cmd_golden() -> int:
    bad = 0
    best = min(((len(compare(new_party(s).p0, GOLDEN / "new-party" / "final.png")), s) for s in range(16)))
    print("nchargen: new-party final: %d pixels differ (the frame at step %d)" % best)
    bad += best[0] != 0
    for which in ("race", "class", "alignment"):
        best = min((len(compare(picker(which, f).p0, GOLDEN / "new-character" / (which + ".png"))), f)
                   for f in range(10))
        d = compare(picker(which, best[1]).p0, GOLDEN / "new-character" / (which + ".png"))
        print("nchargen: new-character %s: %d pixels differ (the box's frame %d)%s" % (
            which, best[0], best[1], "" if not d else " x %d to %d, y %d to %d" % (
                min(p[0] for p in d), max(p[0] for p in d), min(p[1] for p in d), max(p[1] for p in d))))
        bad += best[0] != 0
    return 1 if bad else 0


# ---- the CoCo's program, step by step (src/rules/chargen.c), for its screens in MAME (lua/n1.lua N1_TITLE0)

KEYS = {"ENTER": 0x2B, "SPACE": 0x3D, "UP": 0x60, "DOWN": 0x62, "LEFT": 0x5C, "RIGHT": 0x66, "BREAK": 0x6E,
        "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "P": 0x1A}


class Program:
    """chargen.c's loops as generators: each t_frame yields "frame" (the harness's ticks counted there), each key a
    wait reads yields "read" and is sent the key (0 none). Drawing goes to a Chargen's pages"""

    def __init__(self, ticks: int):
        tables()
        self.c = Chargen()
        self.ticks = ticks
        self.member = 0
        self.frame_step, self.frame_tick = 0, 0
        self.anim_member, self.anim_frame, self.anim_drawn, self.anim_next = 6, 0, 0, 0
        self.sel = {1: 0, 2: 0, 3: 0}
        self.unhandled = 0
        self.race, self.cls, self.align = [0] * 4, [0] * 4, [0] * 4

    def frame(self):
        yield "frame"

    def key(self):
        k = yield "read"
        return k

    def frames(self, n):
        for _ in range(n):
            yield from self.frame()

    def prompt(self):
        c = self.c
        c.copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80)
        c.shadow(2, cstr(S_PROMPT), 0xA8, 0x10, 0xF)
        c.copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80)
        c.icon(0x0E)

    def row_list(self, index):
        c = self.c
        if c.frame_index != index:
            if c.frame_index != -1:
                c.rect(0, *FRAME_RECTS[c.frame_index], 0xC)
            self.frame_step = 0
            c.frame_index = index
            self.frame_tick = self.ticks
        elif c.frame_index != -1 and self.ticks > self.frame_tick:
            if self.frame_step >= len(FRAME_COLOURS):
                self.frame_step = 0
            c.rect(0, *FRAME_RECTS[c.frame_index], FRAME_COLOURS[self.frame_step])
            self.frame_step += 1
            self.frame_tick = self.ticks + 1

    def animate(self):
        c = self.c
        m = self.member
        if self.anim_member != m:
            self.anim_next = 0
            self.anim_member = m
        if self.anim_next < self.ticks:
            self.anim_frame = 0 if self.anim_frame >= 9 else self.anim_frame + 1
            self.anim_next = self.ticks + 2
        if self.anim_drawn == self.anim_frame:
            return
        c.copy(2, m * 4, 0x80, 2, 0x24, 0x80, 4, 0x20)
        nui.shape(c.p2, c.box_cells[self.anim_frame], 0x120, 0x80)
        c.gshape(2, self.anim_frame, 0x120, 0x80)
        c.copy(2, 0x24, 0x80, 0, CBOX_X[m] >> 3, CBOX_Y[m] + 1, 4, 0x20)
        self.anim_drawn = self.anim_frame

    def node_key(self, n):
        yield from self.frame()
        k = yield from self.key()
        if k and k in [ROW_DEFS[i][4] for i in range(n)]:
            return 0x8000 | ([ROW_DEFS[i][4] for i in range(n)].index(k) + 1)
        return k

    def update(self, pn, names, mask):
        """t_update: the key read, the rows redrawn, a pick blinked"""
        c = self.c
        h = count_mask_bits(15 if pn == 2 else 9, mask) if pn != 1 else 12
        x0, y0, _, _, a, b = PANELS[pn]
        x, y = (REGION2[0] + x0) * 8, REGION2[1] + y0
        row = prev = self.sel[pn] % h
        picked = -1
        self.unhandled = 0
        k = yield from self.key()
        if k == 0x60:
            row = h - 1 if row == 0 else row - 1
        elif k == 0x62:
            row = 0 if row == h - 1 else row + 1
        elif k in (0x2B, 0x3D, 0x61):
            picked = row
        else:
            self.unhandled = k
        if row != prev:
            c.text(0, names[find_mask_bit(prev, mask)], x, y + 8 * prev, a)
            c.text(0, names[find_mask_bit(row, mask)], x, y + 8 * row, b)
        if picked != -1:
            picked = find_mask_bit(picked, mask)
            for _ in range(3):
                c.text(0, names[picked], x, y + 8 * row, b)
                yield from self.frames(2)
                c.text(0, names[picked], x, y + 8 * row, a)
                yield from self.frames(2)
        self.sel[pn] = row
        return picked

    def head(self, s, back):
        self.c.pick_head(s, back)

    def pick_race(self):
        m = self.member
        self.c.rect(0, BOX_X[m], BOX_Y[m], BOX_X[m] + 0x20, BOX_Y[m] + 0x21, 0xC)
        self.head(S_RACE, False)
        self.sel[1] = 0
        self.c.options(1, nui.RACE_NAMES, -1, 0)
        while True:
            yield from self.frame()
            ch = yield from self.update(1, nui.RACE_NAMES, -1)
            if ch != -1:
                return ch
            self.animate()

    def pick_class(self, race):
        mask = RACE_MASKS[race >> 1]
        self.sel[2] = 0
        self.animate()
        self.head(S_CLASS, True)
        self.c.options(2, nui.CLASS_NAMES, mask, 0)
        while True:
            self.animate()
            yield from self.frame()
            sel = yield from self.update(2, nui.CLASS_NAMES, mask)
            if sel != -1:
                return sel

    def pick_align(self, cls):
        mask = ALIGN_MASKS[cls]
        self.sel[3] = 0
        self.animate()
        self.head(S_ALIGN, True)
        self.c.options(3, nui.ALIGN_NAMES, mask, 0)
        while True:
            yield from self.frame()
            sel = yield from self.update(3, nui.ALIGN_NAMES, mask)
            if sel != -1:
                return sel
            self.animate()
            if self.unhandled in (0x6E, 0x32):
                self.c.icon(5, 1)
                yield from self.frames(5)
                self.c.icon(5, 0)
                return 0x6E

    def create(self):
        m = self.member
        step = 0
        while step != 3:
            v = False
            if step == 0:
                self.race[m] = yield from self.pick_race()
            elif step == 1:
                self.cls[m] = yield from self.pick_class(self.race[m])
                v = self.cls[m] == 0x6E
            else:
                self.align[m] = yield from self.pick_align(self.cls[m])
                v = self.align[m] == 0x6E
            step += 1
            if v:
                step -= 2

    def party(self):
        self.prompt()
        while True:
            self.row_list(self.member + 6)
            key = yield from self.node_key(5)
            if key:
                if key in (0x5C, 0x66):
                    self.member ^= 1
                elif key in (0x60, 0x62):
                    self.member ^= 2
                self.row_list(-1)
            if key & 0x8000:
                key = (key & 0xF) - 1
                if key == 4:
                    continue
                self.member = key
                key = 0x2B
            if key in (0x61, 0x2B, 0x3D):
                self.row_list(-1)
                yield from self.create()
                self.prompt()


def run(actions: list) -> dict:
    """the program driven by the harness's actions ("T ticks" first, "B n" ticks given while it waits, "K name" a key,
    "S name" a shot): each shot's page 0 (slots)"""
    prog = Program(int(actions[0][1]))
    gen = prog.party()
    shots, budget, settle = {}, 0, False
    queue = list(actions[1:])
    out = next(gen)
    while True:
        if out == "frame":
            if budget:
                budget -= 1
                prog.ticks += 1
                settle = budget == 0            # (the pass the last tick began finishes before the harness looks)
            out = gen.send(None)
            continue
        k = 0                                   # a key wait
        if settle:
            settle = False
        elif budget == 0:
            while queue and queue[0][0] in ("S", "B") and budget == 0:
                a = queue.pop(0)
                if a[0] == "S":
                    shots[a[1]] = bytes(prog.c.g0)
                else:
                    budget = int(a[1])
            if budget == 0:
                if not queue:
                    return shots
                k = KEYS[queue.pop(0)[1]]
        out = gen.send(k)


def cmd_check(d: str) -> int:
    """the CoCo's shots of character creation (lua/n1.lua N1_TITLE0: DIR/actions.txt) against the program's model"""
    from PIL import Image
    from gime import GAMUT
    d = Path(d)
    acts = [ln.split() for ln in (d / "actions.txt").read_text().splitlines() if ln.strip()]
    shots = run(acts)
    pal = base()[0]
    bad = 0
    for name, g in shots.items():
        px = Image.open(d / name).convert("RGB").load()
        diff = [(x, y) for y in range(200) for x in range(320) if px[2 * x, 22 + y] != GAMUT[pal[g[y * 320 + x]]]]
        bad += bool(diff)
        print("nchargen: %-16s %s" % (name, "the same" if not diff else "%d pixels differ (x %d to %d, y %d to %d)" % (
            len(diff), min(p[0] for p in diff), max(p[0] for p in diff), min(p[1] for p in diff),
            max(p[1] for p in diff))))
    print("nchargen: %d screens of character creation, %d differ from the model" % (len(shots), bad))
    return 1 if bad or not shots else 0


def cmd_show(out: str, which: str, anim: int) -> int:
    import npal
    c = new_party(None) if which == "new" else picker(which, anim)
    pal = base()[0]
    npal.gime_png(pack(c.g0), pal, pal, out, 2)
    return 0


def main(argv) -> int:
    if argv[1:] == ["golden"]:
        return cmd_golden()
    if len(argv) == 3 and argv[1] == "check":
        return cmd_check(argv[2])
    if len(argv) == 3 and argv[1] == "dat":
        return cmd_dat(argv[2])
    if len(argv) in (4, 5) and argv[1] == "show":
        return cmd_show(argv[2], argv[3], int(argv[4]) if len(argv) == 5 else 0)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
