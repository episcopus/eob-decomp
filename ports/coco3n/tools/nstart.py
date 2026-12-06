#!/usr/bin/env python3
"""nstart.py: the start's screens on the CoCo (step N7d, docs/PLAN.md section 4.7): TITLE.DAT, which src/rules/title.c
reads, and the models tools/n1check.py compares the CoCo's screens with.

  nstart.py dat OUT              TITLE.DAT
  nstart.py show OUT.png [SEL]   the title's model with the menu, row SEL (0) selected

The PC's start (LoadItemData, ovl2:09CC) draws the INTRO picture (EOBDATA3.PAK's INTRO.CPS, in EOBPAL.COL's colours:
the boot-title golden's screen is that picture through that palette, pixel for pixel) and LoadIntroScreen's (ovl2:078D)
changes on page 2: lines 9Fh to C7h filled with the colour of the pixel at (0, 0), the menu's two panels
(DrawFilledPanel (4Dh, A5h) to (F9h, C1h) in 0Dh, 0Eh, filled 0Ch; (4Ch, A4h) to (FAh, C2h) not filled); then
LoadGamePanel (ovl2:0846) clears text window 6 (gRegions[6]: x 80, y 168, 21 columns, 24 lines; its fill 0Ch) and
draws the option list (DrawOptionList, 14EF:0154) there in the 8 by 8 font. TITLE.DAT holds the screen as that leaves
it before the list, in sixteen colours of its own (the CoCo shows the start alone, so the whole palette is its own):
the colours the menu draws in (the interface's 6, 0Ch to 0Fh: their nearest, never dithered), then those that best
show the picture, dithered (tools/npal.py's rule). The menu's text is drawn on the CoCo.

TITLE.DAT: sector 0 the header, then the screen (200 lines of 160 bytes, from sector 1):
  0 to 15     the sixteen colours (the GIME's palette registers)
  16 to 271   each VGA colour's slot, the nearest of the sixteen (what the program draws: text, fills, lines)
  272         the screen's first sector (u16, big-endian)
"""
from __future__ import annotations

import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import npal  # noqa: E402
import nui  # noqa: E402
import wwfmt  # noqa: E402
import palette_study as ps  # noqa: E402

UI = (6, 12, 13, 14, 15)                # the menu's colours (gPanels[6]: 0Fh, 6; the fill and the shadow 0Ch; frames)
REGION6 = (10, 168, 21, 24, 15, 12)     # gRegions[6]: left (columns), top, width (columns), height, attr 1, attr 2
PANEL6 = (0, 0, 21, 3, 0, 15, 6)        # gPanels[6]: x, y, width, height, sel, colour A, colour B
OPTIONS = (b"LOAD GAME IN PROGRESS\r", b"START A NEW PARTY\r", b"EXIT TO DOS\r")   # gOptionNames (ds:65DE)
UNABLE = b"Unable to load your saved game!"
SHADOW = 0x0C                           # DrawShadowText's (082C:0898)
CREDIT_C = 0x0F                         # (after the host's play of 1.2.0) the port's line: the menu's colour A, its shadow


def credit() -> bytes:
    """the port's line on the title (a DEVIATION, as the poolrad port's credits): the version (VERSION) and who ported
    it, centred on lines 0 to 7, the only band of eight free across the screen (the picture from line 8, the menu's
    frame to line 194): src/rules/title.c draws it with tools/nrules.py's g_credit"""
    v = (HERE.parent / "VERSION").read_text().strip()
    return b"Version %s - CoCo port by episcopus" % v.encode()
SCREEN_SECTOR = 1


def cols():
    pal = wwfmt.find("EOBDATA2.PAK:EOBPAL.COL", nb.EOB)
    return [tuple(nb.vga_rgb(v & 0x3F) for v in pal[3 * i:3 * i + 3]) for i in range(256)]


def intro_page() -> nui.Page:
    """the screen as LoadIntroScreen and LoadGamePanel's ClearTextRegion leave it (VGA indices)"""
    pix, _ = wwfmt.unpack(wwfmt.find("EOBDATA3.PAK:INTRO.CPS", nb.EOB))
    pg = nui.Page(pix, nui.KIND_PICTURE)
    nui.fill(pg, 0, 0x9F, 0x13F, 0xC7, pg.pix[0])
    nui.filled_panel(pg, 0x4D, 0xA5, 0xF9, 0xC1, 0x0D, 0x0E, 0x0C)
    nui.filled_panel(pg, 0x4C, 0xA4, 0xFA, 0xC2, 0x0D, 0x0E, -1)
    clear_region6(pg)
    return pg


def clear_region6(pg: nui.Page):
    """ClearTextRegion (1DE7:0344) in window 6"""
    left, top, w, h, _, fill = REGION6
    nui.fill(pg, left * 8, top, (left + w) * 8 - 1, top + h - 1, fill)


def palette(pg: nui.Page, cl) -> list[int]:
    fixed = sorted(set(npal.nearest(cl[i], list(range(64))) for i in UI))
    cnt = Counter(cl[v] for v in pg.pix)
    return fixed + npal.choose(ps.Hist(cnt, True), fixed, 16 - len(fixed))


def ui_slots(pal, cl, n: int = 16) -> list[int]:
    return [pal.index(npal.nearest(cl[i], pal)) for i in range(n)]


def gime(pg: nui.Page, pal, cl) -> bytes:
    """the page in the sixteen: the interface's colours (0 to 15) their nearest, every other dithered"""
    ui = ui_slots(pal, cl)
    out = bytearray(32000)
    for y in range(200):
        for x in range(320):
            v = pg.pix[y * 320 + x]
            s = ui[v] if v < 16 else npal.dither_slot(cl[v], pal, x, y)
            out[y * 160 + x // 2] |= s << (4 if x % 2 == 0 else 0)
    return bytes(out)


_BASE = None


def base():
    """(the page, its palette, the colours) once"""
    global _BASE
    if _BASE is None:
        cl = cols()
        pg = intro_page()
        _BASE = (pg, palette(pg, cl), cl)
    return _BASE


def shadow_text(pg: nui.Page, s: bytes, x: int, y: int, c: int):
    """DrawShadowText (082C:0898)"""
    f = nui.font8()
    nui.text(pg, f, s, x - 1, y, SHADOW, 0)
    nui.text(pg, f, s, x, y + 1, SHADOW, 0)
    nui.text(pg, f, s, x - 1, y + 1, SHADOW, 0)
    nui.text(pg, f, s, x, y, c, 0)


def menu_page(sel: int, unable: bool = False) -> nui.Page:
    """the title with LoadGamePanel's list (DrawOptionList, then UpdateOptionList's redraws: row `sel` in colour B, the
    others in A: gHoverSelectsOption), or the message of a load that failed"""
    pg0, _, _ = base()
    pg = nui.Page(bytes(pg0.pix), nui.KIND_PICTURE)
    left, top = REGION6[0], REGION6[1]
    f = nui.font8()
    shadow_text(pg, credit(), 160 - 4 * len(credit()), 0, CREDIT_C)
    if unable:
        nui.text(pg, f, b"Unable to load your ", left * 8, top, REGION6[4], 0)
        nui.text(pg, f, b"saved game!", left * 8, top + 8, REGION6[4], 0)
        return pg
    x, y = (left + PANEL6[0]) * 8, top + PANEL6[1]
    for i, s in enumerate(OPTIONS):
        shadow_text(pg, s, x, y + 8 * i, PANEL6[5])
        if i == sel:
            nui.text(pg, f, s, x, y + 8 * i, PANEL6[6], 0)
    return pg


def menu_gime(sel: int, unable: bool = False, ptr=None) -> tuple[bytes, list[int]]:
    """(step N7d4) with `ptr` (x, y): the pointer over it (src/rules/cptr.c), each colour the slot TITLE.DAT's map gives"""
    _, pal, cl = base()
    g = bytearray(gime(menu_page(sel, unable), pal, cl))
    if ptr is not None:
        import nchargen
        cmap = ui_slots(pal, cl, 256)
        sh = nchargen.pointer()
        x, y = ptr
        for r in range(16):
            for c in range(16):
                v = sh.px[r * 16 + c]
                if v is not None and x + c < 320 and y + r < 200:
                    a = (y + r) * 160 + (x + c) // 2
                    g[a] = (g[a] & 0x0F) | (cmap[v] << 4) if (x + c) % 2 == 0 else (g[a] & 0xF0) | cmap[v]
    return bytes(g), pal


def cmd_dat(out: str) -> int:
    pg, pal, cl = base()
    head = bytearray(512)
    head[0:16] = bytes(pal)
    head[16:272] = bytes(ui_slots(pal, cl, 256))
    struct.pack_into(">H", head, 272, SCREEN_SECTOR)
    scr = gime(pg, pal, cl)
    Path(out).write_bytes(bytes(head) + scr.ljust(63 * 512, b"\0"))
    print("nstart: %s, the title's sixteen colours %s" % (out, " ".join("%02X" % g for g in pal)))
    return 0


def cmd_show(out: str, sel: int) -> int:
    g, pal = menu_gime(sel)
    npal.gime_png(g, pal, pal, out, 2)
    return 0


def main(argv) -> int:
    if len(argv) == 3 and argv[1] == "dat":
        return cmd_dat(argv[2])
    if len(argv) in (3, 4) and argv[1] == "show":
        return cmd_show(argv[2], int(argv[3]) if len(argv) == 4 else 0)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
