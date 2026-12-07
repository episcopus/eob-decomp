#!/usr/bin/env python3
"""palset.py (from ports/coco3, unchanged): a palette set, what the CoCo needs to show one of the game's palettes (step C6e2).

  palset.py make OUT.pal --dump DUMP [--view X0,Y0,X1,Y1] [--back X0,Y0,X1,Y1] [--margin M]
                         [--c OUT.c] [--png OUT.png]
  palset.py convert PAL PAGE OUT        the GIME's 32,000 bytes for a 64,000-byte page (the model)
  palset.py library OUT.BIN [--png DIR] the game's six palettes, each with its set: PALSETS.BIN for the card

A palette set (2,336 bytes):

  0     16 GIME palette register values (tools/gime.py: two bits a gun)
  16    256: the panels, each index of the VGA's palette as its nearest of the 16 (0 to 15)
  272   4 x 256, the background: each index's colour at each place of a 2x2 cell, (y & 1) * 2 + (x & 1):
        its nearest at all four, or its dithered pattern when no colour is near it (below)
  1296  4 x 256, the 3D view: every index's dithered pattern
  2320  the 3D view's rectangle and the background's, x0 y0 x1 y1 each, words big-endian (x0 even, x1
        odd: whole bytes); the view wins where they meet

`make` takes the DAC and the screen of a checkpoint's dump (tools/port/replay.py: the arena to
B0000h, then the DAC's 768 bytes and the video mode) and chooses the 16 as the palette study does
(tools/palette_study.py: the 64 GIME colours, greedy then swaps), the screen's pixels weighing each
colour: in the 3D view a 2x2 pattern of two colours (the study's mixes, its grain penalty and its Bayer
order); in the background the nearest colour, or the pattern when it beats the nearest colour by more
than --margin (CIE76 units); elsewhere (the panels, the portraits, the text) the nearest colour. These
are the decisions of the study for the panels and the 3D view, and of 2026-11-17 for the background, the
slate marble behind the compass, which has no near colour (docs/PALETTE-STUDY.md). The view is
(0, 0) to (175, 119), the background (0, 104) to (319, 199), unless --view or --back names another
(none: 2,0,1,0).

`library` makes a set for each palette the game loads (step C6e3): EOBPAL.COL, which the title, the
menus and the character generation show, and the five levels' .PAL files, from the game's own PAKs
(eob/) and the checkpoints' pages (build/port/replay: the screens each is used with). PALSETS.BIN is
what the engine reads from the card to find the set of the DAC the game sets (src/engine/display.c,
display_dac): "PSET", the version (1), the count, 16 bytes in all, then for each palette its DAC (768
bytes, six bits a component: the key) and its set (2,336 bytes). The title and the character generation
are pictures all over: the set has no view and the background is the whole screen (a colour is dithered
where its pattern beats the nearest by the margin); the levels' sets are the dungeon's, from the
camp and dungeon checkpoints' pages seen through each palette's own colours (the walls of other
levels use the same indices, other colours).

`convert` is the reference: a page through a set as the engine's converter must give it, two pixels a
byte, the left one in the high nibble. --png writes the checkpoint's screen as the VGA shows it beside
the set's GIME picture.
"""
from __future__ import annotations

import argparse
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import palette_study as ps  # noqa: E402
from gime import GAMUT, gime_rgb, vga_rgb  # noqa: E402

VIEW = (0, 0, 175, 119)
BACK = (0, 104, 319, 199)    # the marble below the view and under the portraits
MARGIN = 4.0      # how much better than the nearest colour a pattern must be to be used in the background


def read_dump(path):
    raw = Path(path).read_bytes()
    mem, dac, mode = raw[:0xB0000], raw[0xB0000:0xB0000 + 768], raw[0xB0000 + 768]
    if mode != 0x13:
        raise SystemExit("palset: the dump's video mode is %02Xh, not 13h" % mode)
    cols = [(vga_rgb(dac[3 * i]), vga_rgb(dac[3 * i + 1]), vga_rgb(dac[3 * i + 2])) for i in range(256)]
    return mem[0xA0000:0xA0000 + 64000], cols


class Back(ps.Hist):
    """the background's pixels: each colour by its nearest of the palette, or by its best pattern when
    that is better by more than the margin"""

    def __init__(self, counts, margin):
        super().__init__(counts, True)
        self.margin = margin

    def cost(self, pal):
        sp = sorted(pal)
        ids = [ps.PAIR_ID[(sp[i], sp[j])] for i in range(len(sp)) for j in range(i, len(sp))]
        return sum(w * min(min(drow[g] for g in pal), min(prow[i] for i in ids) + self.margin)
                   for w, drow, prow in zip(self.w, self.d, self.p))


class All:
    """the cost of a palette: the panels', the background's and the view's (choose() keeps no running
    best for a cost of this kind: cols and d are empty)"""

    def __init__(self, *hs):
        self.hs = hs
        self.dither = True
        self.cols, self.d = [], []

    def cost(self, pal):
        return sum(h.cost(pal) for h in self.hs)


def inside(r, x, y):
    return r[0] <= x <= r[2] and r[1] <= y <= r[3]


def choose16(pages, cols, view, back, margin):
    """the 16 for a palette's pages (one page, or a list of them: their pixels pooled)"""
    if isinstance(pages, (bytes, bytearray)):
        pages = [pages]
    panels, bg, inview = Counter(), Counter(), Counter()
    for page in pages:
        for y in range(200):
            for x in range(320):
                c = cols[page[y * 320 + x]]
                (inview if inside(view, x, y) else bg if inside(back, x, y) else panels)[c] += 1
    return ps.choose(All(ps.Hist(panels, False), Back(bg, margin), ps.Hist(inview, True)), 16)


def tables(cols, pal, margin):
    """the panels' table, the background's, the view's, and the colours the background dithers"""
    slot = {g: i for i, g in enumerate(pal)}
    near, back, view, dithered = [0] * 256, [[0] * 256 for _ in range(4)], [[0] * 256 for _ in range(4)], set()
    for i, c in enumerate(cols):
        (dn, g0), _ = ps.nearest2(c, pal)
        v, a, b, t = ps.best_pattern(c, pal)
        dith = v + margin < dn
        if dith:
            dithered.add(i)
        near[i] = slot[g0]
        for pos in range(4):
            y, x = pos >> 1, pos & 1
            view[pos][i] = slot[b if t * 4 > ps.BAYER2[y][x] else a]
            back[pos][i] = view[pos][i] if dith else slot[g0]
    return near, back, view, dithered


def pack(pal, near, back, view, vrect, brect):
    return (bytes(pal) + bytes(near) + b"".join(bytes(t) for t in back) + b"".join(bytes(t) for t in view)
            + struct.pack(">8h", *vrect, *brect))


def unpack(b):
    pal, near = list(b[0:16]), list(b[16:272])
    back = [list(b[272 + 256 * k:272 + 256 * (k + 1)]) for k in range(4)]
    view = [list(b[1296 + 256 * k:1296 + 256 * (k + 1)]) for k in range(4)]
    r = struct.unpack(">8h", b[2320:2336])
    return pal, near, back, view, r[:4], r[4:]


def convert(pset: bytes, page: bytes) -> bytes:
    _, near, back, view, vr, br = unpack(pset)
    out = bytearray(32000)
    for y in range(200):
        for x in range(0, 320, 2):
            px = []
            for xx in (x, x + 1):
                v, pos = page[y * 320 + xx], (y & 1) * 2 + (xx & 1)
                px.append(view[pos][v] if inside(vr, xx, y) else back[pos][v] if inside(br, xx, y) else near[v])
            out[y * 160 + x // 2] = (px[0] << 4) | px[1]
    return bytes(out)


def picture(pset: bytes, gime: bytes, page: bytes, cols, path):
    from PIL import Image
    pal = unpack(pset)[0]
    im = Image.new("RGB", (640 + 8, 200), (40, 40, 40))
    vga = Image.new("RGB", (320, 200))
    vga.putdata([cols[v] for v in page[:64000]])
    co = Image.new("RGB", (320, 200))
    px = []
    for y in range(200):
        for k in range(160):
            b = gime[y * 160 + k]
            px += [gime_rgb(pal[b >> 4]), gime_rgb(pal[b & 15])]
    co.putdata(px)
    im.paste(vga, (0, 0))
    im.paste(co, (328, 0))
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path)


# ---- the library: a set for each palette the game loads (step C6e3) ---------------------------------

REPO = Path(__file__).resolve().parents[3]
NOVIEW = (2, 0, 1, 0)          # no view: x0 > x1
WHOLE = (0, 0, 319, 199)
# the screens each palette is shown with: checkpoints of the oracle's goldens (make c5b-host)
START_PAGES = ["boot-title/title", "boot-title/menu-load", "boot-title/menu-new-party", "new-party/character-generation",
               "mouse-party/first-box", "new-character/race", "new-character/class", "new-character/alignment",
               "new-character/abilities"]
LEVEL_PAGES = ["camp/camp", "camp/dungeon"]
LEVELS = ["BRICK.PAL", "BLUE.PAL", "GREEN.PAL", "XANATHA.PAL", "DROW.PAL"]
LIB_MAGIC = b"PSET"
LIB_VERSION = 1


def dac_cols(dac):
    return [(vga_rgb(dac[3 * i]), vga_rgb(dac[3 * i + 1]), vga_rgb(dac[3 * i + 2])) for i in range(256)]


def game_palettes():
    """name -> the 768 bytes, six bits a component, from the pinned PAKs"""
    sys.path.insert(0, str(REPO / "tools" / "re"))
    import pak
    out = {}
    for f in sorted((REPO / "eob").glob("*.PAK")):
        for e in pak.read_pak(f.read_bytes())["entries"]:
            n = e["name"].upper()
            if n in LEVELS or n == "EOBPAL.COL":
                d = bytes(b & 63 for b in e["data"])
                if out.setdefault(n, d) != d:
                    raise SystemExit("palset: %s differs between the PAKs" % n)
    return out


def checkpoint_page(cp):
    path = REPO / "build" / "port" / "replay" / cp.split("/")[0] / "dumps" / (cp.split("/")[1] + ".bin")
    if not path.exists():
        raise SystemExit("palset: no dump %s (make c5b-host)" % path)
    return read_dump(path)[0]


def build_set(dac, pages, view, back, margin=MARGIN):
    cols = dac_cols(dac)
    pal = choose16(pages, cols, view, back, margin)
    near, bt, vt, _ = tables(cols, pal, margin)
    return pack(pal, near, bt, vt, view, back)


def build_library(png_dir=None, dacs_out=None):
    pals = game_palettes()
    miss = [n for n in ["EOBPAL.COL"] + LEVELS if n not in pals]
    if miss:
        raise SystemExit("palset: no %s in the PAKs" % ", ".join(miss))
    start_pages = [checkpoint_page(c) for c in START_PAGES]
    level_pages = [checkpoint_page(c) for c in LEVEL_PAGES]
    entries = []
    for name in ["EOBPAL.COL"] + LEVELS:
        pages, view, back = (start_pages, NOVIEW, WHOLE) if name == "EOBPAL.COL" else (level_pages, VIEW, BACK)
        b = build_set(pals[name], pages, view, back)
        entries.append((name, pals[name], b))
        if png_dir:
            cols = dac_cols(pals[name])
            Path(png_dir).mkdir(parents=True, exist_ok=True)
            for i, page in enumerate(pages):
                picture(b, convert(b, page), page, cols, str(Path(png_dir) / ("%s-%d.png" % (name[:-4], i))))
        print("palset: %-11s %d pages, %d colours %s" % (name, len(pages), 16, " ".join("%02X" % g for g in unpack(b)[0])))
    if dacs_out:
        Path(dacs_out).write_bytes(b"".join(d for _, d, _ in entries))
    head = LIB_MAGIC + bytes([LIB_VERSION, len(entries)]) + bytes(10)
    return head + b"".join(d + b for _, d, b in entries)


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("out")
    m.add_argument("--dump", required=True)
    m.add_argument("--view", default="%d,%d,%d,%d" % VIEW)
    m.add_argument("--back", default="%d,%d,%d,%d" % BACK)
    m.add_argument("--c")
    m.add_argument("--png")
    m.add_argument("--margin", type=float, default=MARGIN)
    l = sub.add_parser("library")
    l.add_argument("out")
    l.add_argument("--png")
    l.add_argument("--dacs", help="also the six DACs, as the game's PAKs have them, in the library's order (the bench's)")
    c = sub.add_parser("convert")
    c.add_argument("pal")
    c.add_argument("page")
    c.add_argument("out")
    a = p.parse_args(argv[1:])
    if a.cmd == "convert":
        Path(a.out).write_bytes(convert(Path(a.pal).read_bytes(), Path(a.page).read_bytes()))
        return 0
    if a.cmd == "library":
        lib = build_library(a.png, a.dacs)
        Path(a.out).write_bytes(lib)
        print("palset: %d palettes, %d bytes in %s" % (lib[5], len(lib), a.out))
        return 0
    view = tuple(int(v) for v in a.view.split(","))
    back = tuple(int(v) for v in a.back.split(","))
    for r in (view, back):
        if r[0] & 1 or not r[2] & 1:
            raise SystemExit("palset: a rectangle's x0 must be even and x1 odd")
    page, cols = read_dump(a.dump)
    pal = choose16(page, cols, view, back, a.margin)
    near, bt, vt, dithered = tables(cols, pal, a.margin)
    used = set(page)
    b = pack(pal, near, bt, vt, view, back)
    Path(a.out).write_bytes(b)
    if a.c:
        Path(a.c).write_text("/* a palette set: tools/palset.py from %s */\n#include \"tcport.h\"\n"
                             "const u8 palset[%d] = {\n%s};\n" % (
                                 Path(a.dump).name, len(b),
                                 ",\n".join(", ".join("0x%02X" % v for v in b[i:i + 16]) for i in range(0, len(b), 16))))
    if a.png:
        picture(b, convert(b, page), page, cols, a.png)
    print("palset: %d colours %s, the view %s, the background %s (%d of the screen's %d colours dithered "
          "there), %d bytes" % (len(pal), " ".join("%02X" % g for g in pal), view, back, len(dithered & used),
                                len(used), len(b)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
