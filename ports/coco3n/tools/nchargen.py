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

    def gtext(self, pn, s, x, y, c, back=0, f=None):
        """t_text's: glyph pixels in colour c's slot (none for 0), the unset ones in back's (unless 0); CR back to x
        and a line down"""
        f = f or self.font8
        g, slot, bslot, left = self.gpage(pn), base()[1][c], base()[1][back], x
        for ch in s:
            if ch == 0:
                break
            if ch == 0x0D:
                x, y = left, y + f.h
                continue
            for r, row in enumerate(f.rows(ch & 0x7F)):
                for i in range(f.w):
                    if row[0] & (0x80 >> i):
                        if c:
                            g[(y + r) * 320 + x + i] = slot
                    elif back:
                        g[(y + r) * 320 + x + i] = bslot
            x += f.w

    def face(self, pn, k, x, y):
        nui.shape(self.page(pn), self.faces[k], x, y)
        self.gshape(pn, FACE0 + k, x, y)

    def grect(self, pn, x1, y1, x2, y2, c):
        g, slot = self.gpage(pn), base()[1][c]
        for x in range(x1, x2 + 1):
            g[y1 * 320 + x] = g[y2 * 320 + x] = slot
        for y in range(y1, y2 + 1):
            g[y * 320 + x1] = g[y * 320 + x2] = slot

    def gshape(self, pn, k, x, y):
        sh, g = self.gshapes[k], self.gpage(pn)
        w = (self.box_cells + self.icons + self.faces)[k].w
        for i, v in enumerate(sh):
            if v is not None:
                g[(y + i // w) * 320 + x + i % w] = v

    def shadow(self, pn, s, x, y, c, c2=0):
        nui.draw_shadow_text(self.page(pn), s, x, y, c, c2, self.font8)
        self.gtext(pn, s, x - 1, y, 0xC, c2)
        self.gtext(pn, s, x, y + 1, 0xC)
        self.gtext(pn, s, x - 1, y + 1, 0xC)
        self.gtext(pn, s, x, y, c)

    def text(self, pn, s, x, y, c, back=0, f=None):
        nui.text(self.page(pn), f or self.font8, s, x, y, c, back)
        self.gtext(pn, s, x, y, c, back, f)

    def icon2(self, index: int):
        """DrawPanelIcon (ovl0:0128), mode 2: on page 2 at the icon's own place (m07 + 2 columns, m08 - 40h)"""
        d = ICON_DEFS[index]
        left, top, w, h = ICON_RECTS[d.m06]
        x, y = d.m07 + 2, d.m08 - 0x40
        self.copy(2, left, top, 2, x, y, w, h)
        if self.icons[index] is not None:
            nui.shape(self.p2, self.icons[index], (x << 3) + d.m04, y + d.m05)
            self.gshape(2, 10 + index, (x << 3) + d.m04, y + d.m05)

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
N_SHAPES = 71                   # the box's ten cells, the 17 icons, the 44 faces (src/rules/start.h FACE0)
FACE0 = 27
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
    out += [(sh, 0, 0) for sh in c.faces]       # (drawn at even x and y only: B0h + 20h i, 42h; E0h, 2; the boxes)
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


def portrait_screen(anim: int, step: int) -> Chargen:
    """the new-character golden's last screen: PickPortrait for box 0 (a human male fighter, lawful good) at its first
    key, its rolled values those the golden shows (the PC's dice state is not the model's), the box's animation at
    `anim`, the frame on the second face at colour step `step`"""
    class Golden(Program):
        def roll(self, who):
            r = self.m[who]
            r.levels, r.st, r.pct, r.ab, r.ac, r.hp, r.maxhp = [3, 0, 0], 16, 0, [17, 11, 10, 14, 11], 10, 12, 12
    prog = Golden(0)
    gen = prog.party()
    keys = [0x2B] * 4
    out = next(gen)
    while True:
        if out == "read":
            if not keys:
                break
            out = gen.send(keys.pop(0))
        else:
            out = gen.send(None)
    c = prog.c
    c.box_frame = -1
    c.animate(anim)
    c.rect(0, *FRAME_RECTS[11], FRAME_COLOURS[step])
    return c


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
    png = GOLDEN / "new-character" / "abilities.png"
    best = min((len(compare(portrait_screen(f, s).p0, png)), f, s) for f in range(10) for s in range(16))
    d = compare(portrait_screen(best[1], best[2]).p0, png)
    print("nchargen: new-character abilities: %d pixels differ (the box's frame %d, the face's frame at step %d)%s" % (
        best + ("" if not d else " x %d to %d, y %d to %d" % (min(q[0] for q in d), max(q[0] for q in d),
                                                              min(q[1] for q in d), max(q[1] for q in d)),)))
    bad += best[0] != 0
    # (step N7d4) the PC with a mouse (tests/sessions/mouse-party.keys): the title's START A NEW PARTY pressed at
    # (160, 177), then the first box at (40, 75): the pointer drawn where the presses were (ShowPointer)
    def with_pointer(pg, x, y):
        out = nui.Page(bytes(pg.pix), nui.KIND_PICTURE)
        nui.shape(out, pointer(), x, y)
        return out
    for name, make, n, at in (("character-generation", new_party, 16, (160, 177)),
                              ("first-box", lambda f: picker("race", f), 10, (40, 75))):
        png = GOLDEN / "mouse-party" / (name + ".png")
        best = min((len(compare(with_pointer(make(f).p0, *at), png)), f) for f in range(n))
        print("nchargen: mouse-party %s: %d pixels differ (the pointer at %d, %d; the frame or box at %d)"
              % (name, best[0], at[0], at[1], best[1]))
        bad += best[0] != 0
    return 1 if bad else 0


# ---- the CoCo's program, step by step (src/rules/chargen.c), for its screens in MAME (lua/n1.lua N1_TITLE0)

KEYS = {"ENTER": 0x2B, "SPACE": 0x3D, "UP": 0x60, "DOWN": 0x62, "LEFT": 0x5C, "RIGHT": 0x66, "BREAK": 0x6E,
        "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "P": 0x1A, "R": 0x14, "M": 0x34, "F": 0x22, "K": 0x26,
        "A": 0x1F, "B": 0x32, "C": 0x30, "D": 0x21, "E": 0x13, "SHIFTLEFT": 0x15C, "G": 0x22 + 1,
        "H": 0x24, "O": 0x19}


CLICK, CLICK2 = 0x41, 0x42                       # (step N7d4) the buttons' keys (WaitKeyEvent's)
_POINTER = None


def stick_pointer(jx: int, jy: int):
    return nui.stick_pointer(jx, jy)


def pointer():
    """(step N7d4) SetPointerShape (ovl2:0000): gItemIcons[0], ITEMICN's first cell (16 by 16, None none)"""
    global _POINTER
    if _POINTER is None:
        _POINTER = nslots.Shape(nui.picture("ITEMICN", nb.Level(1)), 0, 0, 2, 16)
    return _POINTER


def pointer_slots(g, cmap, x: int, y: int) -> bytes:
    """a page of slots (320 a line) with the pointer drawn at (x, y), each colour its slot, clipped by the screen
    (src/rules/cptr.c)"""
    out = bytearray(g)
    sh = pointer()
    for r in range(16):
        for c in range(16):
            v = sh.px[r * 16 + c]
            if v is not None and x + c < 320 and y + r < 200:
                out[(y + r) * 320 + x + c] = cmap[v]
    return bytes(out)


class Program(object):
    """chargen.c's loops as generators: each t_frame yields "frame" (the harness's ticks counted there), each key a
    wait reads yields "read" and is sent the key (0 none). Drawing goes to a Chargen's pages"""

    def __init__(self, ticks: int, seed: int = 0):
        tables()
        self.c = Chargen()
        self.dice = Dice(seed)
        self.m = [Member() for _ in range(6)]
        self.faces = [-1] * 4
        self.female = 0
        self.stmin, self.stmax = [0] * 7, [0] * 7
        self.ticks = ticks
        self.member = 0
        self.frame_step, self.frame_tick = 0, 0
        self.anim_member, self.anim_frame, self.anim_drawn, self.anim_next = 6, 0, 0, 0
        self.sel = {1: 0, 2: 0, 3: 0}
        self.unhandled = 0
        self.race, self.cls, self.align = [0] * 4, [0] * 4, [0] * 4
        self.px, self.py = stick_pointer(63, 63)         # (step N7d4) the pointer: the harness parks the stick there
        self.clk = (0, 0)                                # the last press's place

    def pin(self, x0, y0, x1, y1) -> bool:
        return x0 <= self.px <= x1 and y0 <= self.py <= y1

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
        if all(self.m[i].name for i in range(4)):
            c.shadow(2, cstr(0x613D), 0xA8, 0x3D, 0xF)
            c.copy(2, 0x15, 0x3D, 0, 0x13, 0x7D, 0x11, 0x28)
            c.icon(0x0F)
        else:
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

    def node_key(self, _, base, n):
        """chargen.c c_key: a frame, a key; SHIFT dropped from a letter's; a node's key (or with SHIFT) 8000h plus its
        number"""
        yield from self.frame()
        k = yield from self.key()
        if not k:
            return 0
        if k in (CLICK, CLICK2):                         # (step N7d4) a press in a node's box
            for i in range(n):
                x, y, w, h, _ = ROW_DEFS[base + i]
                if x * 8 <= self.clk[0] < x * 8 + w and y <= self.clk[1] < y + h:
                    return 0x8000 | (i + 1)
            return 0
        if k & 0x100 and (0x11 <= (k & 0xFF) <= 0x1A or 0x1F <= (k & 0xFF) <= 0x27 or 0x2E <= (k & 0xFF) <= 0x34):
            k &= 0xFF
        keys = [ROW_DEFS[base + i][4] for i in range(n)]
        for i, nk in enumerate(keys):
            if k == nk or k == nk + 0x100:
                return 0x8000 | (i + 1)
        return k

    def update(self, pn, names, mask):
        """t_update: the key read, the rows redrawn, a pick blinked"""
        c = self.c
        h = count_mask_bits(15 if pn == 2 else 9, mask) if pn != 1 else 12
        x0, y0, w, _, a, b = PANELS[pn]
        x, y = (REGION2[0] + x0) * 8, REGION2[1] + y0
        x1, y1 = x + w * 8 - 1, y + h * 8 - 1
        row = prev = self.sel[pn] % h
        picked = -1
        self.unhandled = 0
        k = yield from self.key()
        if self.pin(x, y, x1, y1):                       # (step N7d4) gHoverSelectsOption
            row = (self.py - y) >> 3
        if k in (CLICK, CLICK2):
            if x <= self.clk[0] <= x1 and y <= self.clk[1] <= y1:
                row = picked = (self.clk[1] - y) >> 3
            else:
                self.unhandled = k
        elif k == 0x60:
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
            if self.pin(0x108, 0xAB, 0x12F, 0xBB):     # (step N7d4) BACK, the mouse's only: the buttons alone
                k = yield from self.key()
                if k in (CLICK, CLICK2):
                    self.c.icon(5, 1)
                    yield from self.frames(5)
                    self.c.icon(5, 0)
                    return 0x6E
                continue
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
            if self.unhandled in (0x6E, 0x32) or (self.unhandled in (CLICK, CLICK2)
                                                   and 0x109 <= self.clk[0] <= 0x12F and 0xAB <= self.clk[1] <= 0xBB):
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
        r = self.m[m]
        r.race, r.cls, r.align = self.race[m], self.cls[m], self.align[m]
        self.female = self.race[m] & 1
        yield from self.rest()

    def entering(self):
        c = self.c
        c.copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80)
        c.shadow(2, cstr(0x6207), 0xA8, 0x20, 0xF)
        c.copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80)

    def view(self):
        """ViewCharacter (ovl0:0EE5), chargen.c c_view"""
        self.row_list(-1)
        result = flag = 0
        self.page(self.member, 2)
        while self.m[self.member].name and not flag:
            self.row_list(self.member + 6)
            key = yield from self.node_key(0, 0, 7)
            pos = self.member
            if key in (0x8001, 0x8002, 0x8003, 0x8004):
                pos = (key & 0xFF) - 1
            elif key == 0x8005:
                result = flag = 1
            elif key in (0x2B, 0x3D, 0x61, 0x6E, 0x8006):
                yield from self.flash(9)
                result, flag = 0, 1
            elif key == 0x8007:
                yield from self.flash(0x10)
                self.m[self.member].name = b""
                self.name_draw(self.member, 1, 0x0C)
                self.row_list(-1)
                self.c.icon(self.member)
            elif key in (0x5C, 0x66):
                pos ^= 1
            elif key in (0x60, 0x62):
                pos ^= 2
            if flag:
                self.row_list(-1)
            if not self.m[pos].name:
                flag = 1
            if pos != self.member:
                self.member = pos
                self.row_list(-1)
                if not flag:
                    self.page(self.member, 2)
        return result

    def name_draw(self, m, ln, colour):
        f6 = nui.font6()
        x, y = (2, 66, 2, 66)[m], (107, 107, 171, 171)[m]
        self.c.text(0, cstr(0x618C), x, y, 0x0C, 0x0C, f6)
        self.c.text(0, self.m[m].name, x + ((0x3C - 6 * ln) >> 1), y, colour, 0, f6)

    def party(self):
        self.prompt()
        flag = False
        while not flag:
            self.row_list(self.member + 6)
            key = yield from self.node_key(0, 0, 5)
            if key:
                if key in (0x5C, 0x66):
                    self.member ^= 1
                elif key in (0x60, 0x62):
                    self.member ^= 2
                self.row_list(-1)
            if key & 0x8000:
                key = (key & 0xF) - 1
                if key == 4:
                    flag = True
                else:
                    self.member = key
                    key = 0x2B
            if key in (0x61, 0x2B, 0x3D):
                self.row_list(-1)
                if self.m[self.member].name:
                    save = self.member
                    if (yield from self.view()):
                        flag = True
                    if not self.m[self.member].name and save != self.member:
                        yield from self.create()
                else:
                    yield from self.create()
                self.prompt()
            if flag and not all(self.m[i].name for i in range(4)):
                flag = False
        yield from self.flash(0x0F)
        self.entering()
        self.done = True
        yield "done"


# ---- the second half (src/rules/chargen2.c)

_DG = None


def dgw(off, n):
    return list(struct.unpack_from("<%dh" % n, nslots.dg(), off))


def dgb(off, n):
    return [b - 256 if b > 127 else b for b in nslots.dg()[off:off + n]]


class Dice:
    """the rules' dice (src/rules/dice.c): Borland's rand, RollDice"""

    def __init__(self, seed: int):
        self.seed = seed

    def rand(self) -> int:
        self.seed = (self.seed * 0x015A4E35 + 1) & 0xFFFFFFFF
        return (self.seed >> 16) & 0x7FFF

    def roll(self, count, sides, bonus):
        s = 0
        if sides > 0 and count > 0:
            for _ in range(count):
                q = self.rand() * sides // 32767 + 1
                if q > sides:
                    q -= sides
                s += q
        return s + bonus


class Member:
    def __init__(self):
        self.name = b""
        self.race = self.cls = self.align = self.face = 0
        self.st, self.pct, self.ab = 0, 0, [0] * 5            # strength, its percentile, INT WIS DEX CON CHA
        self.hp = self.maxhp = self.ac = 0
        self.levels = [0, 0, 0]
        self.exp = [0, 0, 0]


def hp_rule(kind, cls, con, a, b, c, dice=None):
    """combat.c r_hp: RollHitPoints (0), MaxHitPoints (1), MinHitPoints (2)"""
    die = [dgb(0x174B, 16), dgb(0x175A, 16), dgb(0x1769, 16)]
    if kind == 0:
        total = dice.roll(a, die[0][cls], 0) + dice.roll(b, die[1][cls], 0) + dice.roll(c, die[2][cls], 0)
    elif kind == 1:
        total = a * die[0][cls] + b * die[1][cls] + c * die[2][cls]
    else:
        total = a + b + c
    bonus = dgb(0x1778, 25)[(con - 1) & 0xFF] if 0 <= con - 1 < 25 else 0
    if bonus > 2 and die[0][cls] < 10:
        bonus = 2
    total += bonus * a
    if b and die[1][cls]:
        total += bonus * b
    if c and die[2][cls]:
        total += bonus * c
    if die[2][cls]:
        total = int(total / 3)
    elif die[1][cls]:
        total = int(total / 2)
    if kind == 2 and total < 1:
        total = 1
    return total


def s8(v):
    v &= 0xFF
    return v - 256 if v > 127 else v


def strength_text(score, pct) -> bytes:
    if pct > 0:
        return b"%d/%02d" % (score, 0 if pct == 100 else pct)
    return b"%d" % score


class Program2:
    """chargen2.c's half, mixed into Program"""

    def page(self, who, mode):
        """DrawCharPanel (ovl0:065B)"""
        c, r = self.c, self.m[who]
        c.copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80)
        if mode != 4:
            c.face(2, r.face, 0xE0, 2)
        for s, y in ((r.name, 0x23), (nui.RACE_NAMES[r.race], 0x2D), (nui.CLASS_NAMES[r.cls], 0x36)):
            c.shadow(2, s, 0xA0 + (0x14 - len(s)) * 4, y, 0xF)
        for i in range(8, 0x0E):
            c.shadow(2, nui.STAT_NAMES_ALL[i], 0xA3, i * 8, 0xF)
        c.shadow(2, cstr(0x6197), 0xF8, 0x40, 0xF)
        c.shadow(2, strength_text(r.st, r.pct) + b"".join(b"\r%d" % v for v in r.ab), 0xC0, 0x40, 0xF)
        c.shadow(2, b"%d\r%d" % (r.ac, r.maxhp), 0x118, 0x40, 0xF)
        lv = b"%d" % r.levels[0]
        if r.levels[1] > 0 or r.levels[2] > 0:
            lv += b"/%d" % r.levels[1]
        if r.levels[2] > 0:
            lv += b"/%d" % r.levels[2]
        c.shadow(2, lv, 0x118, 0x50, 0xF)
        for i in {1: (4, 7, 8, 6), 2: (0x10, 9), 3: (0x0A, 0x0B, 9)}.get(mode, ()):
            c.icon2(i)
        c.copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80)

    def flash(self, i):
        self.c.icon(i, 1)
        yield from self.frames(5)
        self.c.icon(i, 0)

    def score(self):
        rolls = [self.dice.roll(1, 6, 0) for _ in range(4)]
        return s8(sum(rolls) - min(rolls + [10]))

    def roll(self, who):
        r = self.m[who]
        lv = nslots.dg()[0x5EF9 + r.cls * 4:0x5EF9 + r.cls * 4 + 4]
        r.levels = list(lv[:3])
        r.exp = [5000 // lv[3]] * 3
        rm = self.m[self.member]
        race, cls = rm.race >> 1, rm.cls
        cmin, rmin, rmax = dgw(0x5FC5 + 12 * cls, 6), dgw(0x5F35 + 12 * race, 6), dgw(0x5F7D + 12 * race, 6)
        self.stmin = [max(a, b) for a, b in zip(cmin, rmin)] + [0]
        self.stmax = list(rmax) + [0]
        if dgb(0x116E, 15)[cls]:
            self.stmax[0] = 0x12
        bonus = dgw(0x5EB1 + 12 * (r.race >> 1), 6)
        sc = []
        for i in range(6):
            v = self.score() + bonus[i]
            v = max(v, self.stmin[i])
            if i == 0 and v == 0x12:
                v |= self.dice.roll(1, 100, 0) << 8
            v = min(v, self.stmax[i])
            sc.append(v)
        r.st, r.pct = s8(sc[0]), s8(sc[0] >> 8)
        r.ab = [s8(v) for v in sc[1:]]
        r.ac = s8(dgw(0x349E, 32)[sc[3] & 31] + 10)
        r.hp = r.maxhp = s8(hp_rule(0, r.cls, r.ab[3], *r.levels, dice=self.dice))

    def free(self, start, female, delta):
        slot = 0x2B if start < 0 else start
        slot %= 0x2C
        while True:
            found = any(self.m[i].name and self.faces[i] == slot for i in range(4))
            if female and slot < 0x1A:
                found = True
            if not female and slot > 0x1C:
                found = True
            if not found:
                return slot
            slot += delta
            if slot < 0:
                slot = 0x2B
            slot %= 0x2C

    def portrait(self):
        m = self.member
        slot = 0x1A if self.female else 0
        self.page(m, 4)
        self.c.icon(0x0C)
        self.c.icon(0x0D)
        self.row_list(-1)
        slot = self.free(slot, self.female, 1)
        cur, pos = -1, 1
        while cur == -1:
            prev = slot
            taken = []
            for i in range(4):
                taken.append(slot)
                self.c.face(0, slot, i * 0x20 + 0xB0, 0x42)
                slot = self.free(slot + 1, self.female, 1)
            slot = prev
            key = 0
            while key == 0:
                self.animate()
                key = yield from self.node_key(0, 0x15, 6)
                if key in (0x8003, 0x8004, 0x8005, 0x8006):
                    pos, key = key - 0x8003, 3
                elif key in (0x2B, 0x61):
                    key = 3
                elif key in (0x5C, 0x8001):
                    yield from self.flash(0x0C)
                    key = 1
                elif key in (0x66, 0x8002):
                    yield from self.flash(0x0D)
                    key = 2
                else:
                    key = key & 0xFF if key & 0x8000 else 0
            if key == 1:                                 # (step N7d4) with the mouse on: the faces turn, no frame
                slot = self.free(slot - 1, self.female, -1)
            elif key == 2:
                slot = self.free(slot + 1, self.female, 1)
            elif key == 3:
                cur = pos
        self.row_list(-1)
        self.animate()
        self.faces[m] = self.m[m].face = taken[cur]
        self.page(m, 1)

    def edit(self, index):
        """EditStatField (ovl0:135D)"""
        c, r = self.c, self.m[self.member]
        d = ROW_DEFS[0x1F + index]
        nx, ny, nh = d[0] << 3, d[1], d[3]
        get = lambda: r.st if index == 0 else r.hp if index == 6 else r.ab[index - 1]   # noqa: E731

        def put(v):
            if index == 0:
                r.st = v
            elif index == 6:
                r.hp = v
            else:
                r.ab[index - 1] = v

        def show():
            s = strength_text(r.st, r.pct) if index == 0 else b"%d" % get()
            c.copy(2, ((nx + 0x20) >> 3) - 0x12, ny - 0x40, 0, (nx + 0x20) >> 3, ny, 5, nh)
            c.shadow(0, s, nx + 0x20, ny, 6)
        self.page(self.member, 3)
        show()
        flag, count, move = False, (r.pct if index == 0 else 0), index
        if index == 6:
            self.stmax[6] = hp_rule(1, r.cls, r.ab[3], *r.levels)
            self.stmin[6] = hp_rule(2, r.cls, r.ab[3], *r.levels)
        while not flag:
            amount = get()
            self.animate()
            key = yield from self.node_key(0, 0x1F, 10)
            if key == 0x60:
                move, flag = int(__import__("math").fmod(move - 1, 7)), True
            elif key == 0x62:
                move, flag = (move + 1) % 7, True
            elif key in (0x0D, 0x66, 0x6A, 0x8008):
                yield from self.flash(0x0A)
                amount += 1
            elif key in (0x0C, 0x5C, 0x69, 0x8009):
                yield from self.flash(0x0B)
                amount -= 1
            elif key in (0x61, 0x6E, 0x800A):
                yield from self.flash(9)
                flag, key = True, -1
            elif key & 0x8000:
                k = (key & 0xFF) - 1
                if k != index:
                    move, flag = k, True
            if amount != get():
                if index == 0:
                    while amount > 0x12:
                        amount -= 1
                        count += 1
                    while count > 0 and amount < 0x12:
                        amount += 1
                        count -= 1
                    amount = max(amount, self.stmin[0])
                    amount = min(amount, self.stmax[0] & 0xFF)
                    put(s8(amount))
                    if amount < 0x12 or self.stmax[0] < 0x13:
                        count = 0
                    count = min(count, 0x64)
                    r.pct = s8(count)
                else:
                    amount = max(amount, self.stmin[index])
                    amount = min(amount, self.stmax[index])
                    put(s8(amount))
                if index == 6:
                    r.maxhp = s8(amount)
                show()
                if index == 4:
                    old = r.hp
                    self.stmax[6] = hp_rule(1, r.cls, r.ab[3], *r.levels)
                    self.stmin[6] = hp_rule(2, r.cls, r.ab[3], *r.levels)
                    r.hp = r.maxhp = max(r.hp, self.stmin[6])
                    r.hp = r.maxhp = min(r.hp, self.stmax[6])
                    if r.hp != old:
                        c.copy(2, 0x0F, 0x48, 0, 0x21, 0x88, 5, 8)
                        c.shadow(0, b"%d" % r.hp, 0x108, 0x88, 0xF)
                if index == 3:
                    old = r.ac
                    r.ac = s8(dgw(0x349E, 32)[amount & 31] + 10)
                    if r.ac != old:
                        c.copy(2, 0x0F, 0x40, 0, 0x21, 0x80, 5, 8)
                        c.shadow(0, b"%d" % r.ac, 0x108, 0x80, 0xF)
                flag = False
            elif flag and key == -1:
                move = -2
        return move

    def modify(self):
        i = 0
        self.page(self.member, 3)
        while 0 <= i <= 6:
            i = yield from self.edit(i)
            self.page(self.member, 3)
            if i == -2:
                break
            if i < 0:
                i = 6
            i %= 7
        self.page(self.member, 1)

    def review(self):
        yield from self.portrait()
        self.page(self.member, 1)
        while True:
            self.animate()
            key = yield from self.node_key(0, 0x1B, 4)
            if key == 0x8001:
                yield from self.flash(4)
                self.animate()
                self.roll(self.member)
                self.page(self.member, 1)
            elif key == 0x8002:
                yield from self.flash(7)
                yield from self.modify()
                self.page(self.member, 1)
            elif key == 0x8003:
                yield from self.flash(8)
                yield from self.portrait()
                self.page(self.member, 1)
            elif key in (0x61, 0x8004):
                yield from self.flash(6)
                self.row_list(self.member + 6)
                self.row_list(-1)
                return

    def edit_text(self, text: bytearray, x, y, maxlen, colour, attr, cattr):
        """EditTextField (082C:000B) on the CoCo's keys (chargen2.c c_edit_text)"""
        c = self.c
        ln = min(len(text), maxlen)
        del text[maxlen:]
        cur = ln - 1 if ln >= maxlen else ln

        def draw():
            c.shadow(0, bytes(text), x * 8, y, colour, attr)
            c.shadow(0, bytes([text[cur] if cur < len(text) else 0x20]), (x + cur) * 8, y, colour, cattr)
        c.copy(0, x - 1, y, 2, 0, 0xBF, maxlen + 2, 9)
        draw()
        on, last = True, self.ticks
        while True:
            key = 0
            while key == 0:
                key = yield from self.node_key(0, 0, 0)
                if key == 0 and last + 2 <= self.ticks:
                    last = self.ticks
                    if on:
                        c.shadow(0, bytes([text[cur] if cur < len(text) else 0x20]), (x + cur) * 8, y, colour, cattr)
                        on = False
                    else:
                        on = True
            a = 0xB5 if key == 0x15C else ASCII.get(key & 0x7F, 0)
            if 0x20 <= a < 0x7E:
                if not (cur == 0 and a == 0x20):
                    ch = a - 0x20 if 0x61 <= a <= 0x7A else a
                    if cur < len(text):
                        text.insert(cur, ch)
                        del text[maxlen:]
                        cur += 1
                    else:
                        if cur == maxlen:
                            cur -= 1
                            del text[cur:]
                        text[cur:] = bytes([ch])
                        cur += 1
                    cur = min(cur, maxlen - 1)
            elif a == 0x08:
                if cur < len(text):
                    if cur > 0:
                        del text[cur - 1]
                        cur -= 1
                elif text:
                    del text[-1]
                    cur -= 1
            elif a == 0xB5:
                cur = max(cur - 1, 0)
            elif a == 0xB3:
                if cur < len(text) and cur < maxlen - 1:
                    cur += 1
            c.copy(2, 0, 0xBF, 0, x - 1, y, maxlen + 2, 9)
            draw()
            if a in (0x0D, 0x1B):
                return -1 if a == 0x1B else len(text)

    def rest(self):
        m = self.member
        self.roll(m)
        yield from self.review()
        r = self.m[m]
        r.name = b""
        while not r.name:
            self.row_list(-1)
            self.c.face(0, r.face, CBOX_X[m], CBOX_Y[m] + 1)
            self.page(m, 0)
            self.c.shadow(0, cstr(0x626C), 0x95, 0x64, 9)
            text = bytearray(r.name)
            ln = yield from self.edit_text(text, 0x18, 0x64, 0x0A, 0x0F, 0, 8)
            r.name = bytes(text)
            self.name_draw(m, ln, 2)


for _k, _v in list(Program2.__dict__.items()):
    if callable(_v):
        setattr(Program, _k, _v)

ASCII = {}


def _ascii():
    chars = "@ABCDEFGHIJKLMNOPQRSTUVWXYZ\0\0\0\0 0123456789:;,-./"
    for i, ch in enumerate(chars):
        k = nui.KEY_MAP[i] & 0x7F
        if k and ch not in "\0@":
            ASCII[k] = ord(ch)
    ASCII.update({0x2B: 0x0D, 0x6E: 0x1B, 0x5C: 0x08, 0x66: 0xB3})


_ascii()
nui.STAT_NAMES_ALL = nui._names(0x115D, 14)


def run(actions: list) -> dict:
    """the program driven by the harness's actions ("T ticks" first, "B n" ticks given while it waits, "K name" a key,
    "S name" a shot; (step N7d4) "J jx jy" the stick moved, "C b" a press of button b): each shot's page 0 (slots), the
    pointer over it where the stick puts it (the program waits with it shown)"""
    seed = next((int(a[1], 16) for a in actions if a[0] == "R"), 0)
    prog = Program(int(actions[0][1]), seed)
    actions = actions[:1] + [a for a in actions[1:] if a[0] not in ("R", "D")]
    gen = prog.party()
    shots, budget, settle = {}, 0, False
    queue = list(actions[1:])
    out = next(gen)
    while True:
        if out == "done":
            shots["program"] = prog
            return shots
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
            while queue and queue[0][0] in ("S", "B", "G") and budget == 0:
                a = queue.pop(0)
                if a[0] == "S":
                    shots[a[1]] = pointer_slots(prog.c.g0, base()[1], prog.px, prog.py)
                elif a[0] == "G":
                    continue
                else:
                    budget = int(a[1])
            if budget == 0:
                if not queue:
                    return shots
                a = queue.pop(0)
                if a[0] == "J":                          # (step N7d4) the stick moved: a look finds the pointer there
                    prog.px, prog.py = stick_pointer(int(a[1]), int(a[2]))
                elif a[0] == "C":                        # a press of button 1 (2) where the pointer is
                    prog.clk = (prog.px, prog.py)
                    k = CLICK if a[1] == "1" else CLICK2
                else:
                    k = KEYS[a[1]]
        out = gen.send(k)


def new_game(prog) -> bytes:
    """(step N7d3) the state the CoCo plays the new party from, in the PC's order (tools/nsave.py's blocks): a new game's
    (nsave.py new) with character creation's four members, then GiveStartingEquipment, GiveStartingSpellBooks and
    SetBaseStats (src/rules/chargen.c) as the model has them"""
    import nsave
    s = nsave.new_state()
    for i, r in enumerate(prog.m[:4]):
        o = 243 * i
        s[o + 2:o + 13] = r.name.ljust(11, b"\0")
        ab = [r.st, r.st, r.pct, r.pct] + [v for a in r.ab for v in (a, a)]
        s[o + 0x0D:o + 0x1B] = bytes(v & 0xFF for v in ab)
        s[o + 0x1B], s[o + 0x1C], s[o + 0x1D] = r.hp & 0xFF, r.maxhp & 0xFF, r.ac & 0xFF
        s[o + 0x1F], s[o + 0x20], s[o + 0x21], s[o + 0x22] = r.race, r.cls, r.align, r.face
        s[o + 0x24:o + 0x27] = bytes(r.levels)
        struct.pack_into("<3I", s, o + 0x27, *r.exp)
    items = 243 * 6 + 0x40

    def copy_item(n):
        """CopyItemToFreeSlot (0BD2:089E, src/rules/inv.c r_copy_item)"""
        if struct.unpack_from("<h", s, items + 14 * n + 6)[0] == -1:
            return 0
        for k in range(1, 500):
            if struct.unpack_from("<h", s, items + 14 * k + 6)[0] == -1:
                s[items + 14 * k:items + 14 * k + 14] = s[items + 14 * n:items + 14 * n + 14]
                return k
        return 0

    def slots(i):
        return list(struct.unpack_from("<27h", s, 243 * i + 0x77))

    def put(i, sl, v):
        struct.pack_into("<h", s, 243 * i + 0x77 + 2 * sl, v)
    dg = nslots.dg()
    start_items = struct.unpack_from("<24h", dg, 0x60D1)
    class_start = dgb(0x6101, 60)
    put(0, 2, copy_item(0x23))
    for i in range(4):
        o = 243 * i
        s[o + 1], s[o + 0x23], s[o] = 1, 0x64, i
        put(i, 3, copy_item(0x0A))
        for j in range(4):
            idx = class_start[s[o + 0x20] * 4 + j]
            item, slot = start_items[(idx + 1) * 2], start_items[(idx + 1) * 2 + 1]
            if item == -1:
                continue
            it = slots(i)
            if slot < 0:
                slot = 0
                if it[slot]:
                    slot = 1
                if it[slot]:
                    slot = 2
            if slot != 2 and it[slot]:
                continue
            if item == 5 and (s[o + 0x1F] >> 1) == 3:
                item = 0x24
            item = copy_item(item)
            if slot != 2:
                put(i, slot, item)
            else:
                slot = 2
                while slots(i)[slot]:
                    slot += 1
                put(i, slot, item)
        g = nui.Game(nb.Level(1), save_bytes(s))
        nui.armour_class(g, i)
        s[o + 0x1D] = g.members[i].ac & 0xFF
    bits = dgb(0x1231, 15)
    for i in range(4):
        o = 243 * i
        if bits[s[o + 0x20]] & 2:
            struct.pack_into("<i", s, o + 0x73, 0x26C)
        for k in range(7):
            s[o + 0x0E + 2 * k] = s[o + 0x0D + 2 * k]
        s[o + 0x1C] = s[o + 0x1B]
    return bytes(s)


def save_bytes(s: bytes) -> bytes:
    """the state as EOBDATA.SAV (no level saved: LEVELS.TMP's image zero)"""
    return bytes(s[:0x214A]) + bytes(0x5FA0) + bytes(s[0x214A:])


def game_screen(s: bytes, cell: int, d: int, ptr) -> bytes:
    """the new game's first screen as tools/n1check.py models a play screen: level 1's view from the party's cell and
    facing (its floor the new game's items), the party's blocks, the message window empty, the pointer"""
    import n1check
    import npal
    play = nb.playfield_page()
    b = nb.Baked(1, play)
    sv = save_bytes(s)
    b.floor = nslots.Floor(b.lv, sv)
    b.flights = ()
    game = nui.Game(b.lv, sv)
    nui.decay_food(game)
    page, kind = nui.party_page(b.lv, sv, facing=d, game=game)
    g = bytearray(npal.convert_ui(page, kind, b.lv.cols, b.top, b.bottom, b.view))
    msg = nui.Page(play, nui.KIND_PICTURE)
    mg = npal.convert_ui(msg.pix, msg.kind, b.lv.cols, b.top, b.bottom, b.view, lines=n1check.MSG_LINES)
    for y in n1check.MSG_LINES:
        g[y * 160:y * 160 + n1check.MSG_BYTES] = mg[y * 160:y * 160 + n1check.MSG_BYTES]
    v = b.native_gime(cell, d)
    for y in range(120):
        g[y * 160:y * 160 + 88] = v[y * 88:(y + 1) * 88]
    n1check.pointer_over(g, b, *ptr)
    return bytes(g), b


def cmd_check(d: str) -> int:
    """the CoCo's shots of character creation (lua/n1.lua N1_TITLE0: DIR/actions.txt) against the program's model"""
    from PIL import Image
    from gime import GAMUT
    d = Path(d)
    acts = [ln.split() for ln in (d / "actions.txt").read_text().splitlines() if ln.strip()]
    shots = run(acts)
    prog = shots.pop("program", None)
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
    if (d / "state.hex").exists():                  # (step N7d3) PLAY: the new game's state, then its first screen
        import nsave
        if prog is None:
            print("nchargen: the model's character creation did not reach PLAY")
            return 1
        want = new_game(prog)
        got = bytes(nsave.swap(bytearray(bytes.fromhex((d / "state.hex").read_text().strip()))))
        diff = [k for k in range(len(want)) if want[k] != got[k]]
        print("nchargen: the new game's state (%d bytes): %s" % (len(want), "the model's" if not diff else
              "%d bytes differ, the first at %04x (%02x, the model's %02x)" % (len(diff), diff[0], got[diff[0]],
                                                                             want[diff[0]])))
        bad += bool(diff)
        gl = next((a for a in acts if a[0] == "G"), None)
        if gl is None:
            print("nchargen: no shot of the new game")
            return 1
        name, cell, dd, lvl = gl[1], int(gl[2]), int(gl[3]), int(gl[4])
        px_at = tuple(int(v) for v in gl[5][2:].split(","))
        if (cell, dd, lvl) != (0x1EA, 0, 1):
            print("nchargen: the new game is on level %d at %d facing %d, not ResetMapScreen's" % (lvl, cell, dd))
            bad += 1
        g, b = game_screen(got, cell, dd, px_at)
        import npal
        px = Image.open(d / name).convert("RGB").load()
        diff = [(x, y) for y in range(200) for x in range(320)
                if px[2 * x, 22 + y] != GAMUT[npal.band(y, b.top, b.bottom)[(g[y * 160 + x // 2] >> 4) if x % 2 == 0
                                                                            else (g[y * 160 + x // 2] & 15)]]]
        bad += bool(diff)
        print("nchargen: %-16s the new game's first screen: %s" % (name, "the same" if not diff else
              "%d pixels differ (x %d to %d, y %d to %d)" % (len(diff), min(q[0] for q in diff), max(q[0] for q in diff),
                                                             min(q[1] for q in diff), max(q[1] for q in diff))))
    return 1 if bad or not shots else 0


def cmd_show(out: str, which: str, anim: int) -> int:
    import npal
    c = new_party(None) if which == "new" else picker(which, anim)
    pal = base()[0]
    npal.gime_png(pack(c.g0), pal, pal, out, 2)
    return 0


def ptr_spec() -> str:
    """(step N7d4) lua/n1.lua's N1_PTR, "name=jx,jy ...": the stick's readings that put the pointer nearest the centre
    of each place the sessions press or hover: the title's rows (trow0 to trow2: window 6, gPanels[6]), the row nodes'
    boxes (row0 to row40: 206B:0000), the pickers' rows (race0 to race11, cls0 to cls5, aln0 to aln8: window 2,
    gPanels[1] to [3], 8 lines a row) and the BACK icon (back: PickClass's box, 108h to 12Fh, ABh to BBh)"""
    import nstart
    tables()

    def reach(x0, y0, x1, y1):
        best = None
        for jx in range(64):
            for jy in range(64):
                x, y = stick_pointer(jx, jy)
                if x0 <= x <= x1 and y0 <= y <= y1:
                    d = (2 * x - x0 - x1) ** 2 + (2 * y - y0 - y1) ** 2
                    if best is None or d < best[0]:
                        best = (d, jx, jy)
        return best[1:]
    out = []
    left, top = nstart.REGION6[0], nstart.REGION6[1]
    for k in range(3):
        x0, y0 = (left + nstart.PANEL6[0]) * 8, top + nstart.PANEL6[1] + 8 * k
        out.append("trow%d=%d,%d" % ((k,) + reach(x0, y0, x0 + nstart.PANEL6[2] * 8 - 1, y0 + 7)))
    for i, (x, y, w, h, _) in enumerate(ROW_DEFS):
        out.append("row%d=%d,%d" % ((i,) + reach(x * 8, y, x * 8 + w - 1, y + h - 1)))
    for name, pn, n in (("race", 1, 12), ("cls", 2, 6), ("aln", 3, 9)):
        x0, y0, w = (REGION2[0] + PANELS[pn][0]) * 8, REGION2[1] + PANELS[pn][1], PANELS[pn][2]
        for k in range(n):
            out.append("%s%d=%d,%d" % ((name, k) + reach(x0, y0 + 8 * k, x0 + w * 8 - 1, y0 + 8 * k + 7)))
    out.append("back=%d,%d" % reach(0x109, 0xAB, 0x12F, 0xBB))
    return " ".join(out)


def main(argv) -> int:
    if argv[1:] == ["golden"]:
        return cmd_golden()
    if argv[1:] == ["ptr"]:
        print(ptr_spec())
        return 0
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
