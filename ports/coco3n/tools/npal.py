#!/usr/bin/env python3
"""npal.py: the native port's colours (docs/PLAN.md section 4.1, the host's decisions of 2026-11-24).

The screen has two bands of lines, each with its own 16 palette registers: the GIME's registers are
rewritten in the middle of the frame, on the lines just under the 3D view (SPLIT), by a timer
interrupt (src/kern/n1.asm, `firq`), and set back at the vertical border (`irq`).

  slots 0 to 5    SHARED: the same six colours in both bands and on every level. They are what the
                  right-hand panel's frames and the marble map to above the split (the first five), the
                  inventory's panel (the sixth, light grey: a colour every level's view chooses anyway,
                  so sharing it costs the view nothing; the host, 2026-11-25: the interface may give way to
                  the view, but must not change colour at the split), and the only colours of the guard
                  lines (GUARD), where the registers change: a line drawn while they are being written
                  shows the same colours whichever value a register has.
  slots 6 to 15   above the split: the level's own ten, chosen for that level's view (its walls, floor
                  and ceiling, its decorations, doors and monsters); below the split: the interface's own
                  ten, one set for the whole game (the interface's colours are the same in every level's
                  .PAL).

The view is dithered (2x2 Bayer patterns of two of the band's 16, the palette study's mixes). The
interface is never dithered: the play screen's panels and the interface's panel art (INVENT) take the
nearest of the shared colours above the split and in the guard lines, of the bottom band's sixteen below
(so a panel is one colour across the split); the text, fills and bars the program draws take, above the
split, the level's colour nearest the one they have below (solid_slot), so that they keep their meaning
(a red bar, a poisoned name) where the level has such a colour.

  npal.py show N OUT.png        level N's play screen in its two bands, beside the VGA original
  npal.py study N               the error of the view and the interface under this scheme, against one
                                palette of 16 for the whole screen (N1's)
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "coco3" / "tools"))
import palette_study as ps  # noqa: E402
from gime import GAMUT, gime_rgb  # noqa: E402

SPLIT = 120                 # the first line of the bottom band: the line under the 3D view
GUARD = (120, 124)          # lines 120 to 123: the shared colours only (the registers change in them)
VIEW = (0, 0, 175, 119)     # the 3D view, x0 y0 x1 y1
NSHARED = 6
NPANEL = 5                  # the shared slots of the play screen's panels and the marble; the sixth is INVENT's
MARBLE = (184, 185, 186, 187, 188)   # the slate marble behind the panels (PLAYFLD.CPS: the panel under the portraits)


def in_view(x, y):
    return x <= VIEW[2] and y <= VIEW[3]


def nearest(c, pal):
    return ps.nearest2(c, pal)[0][1] if len(pal) > 1 else pal[0]


def shared_colours(play: bytes, cols, invent: bytes | None = None) -> list[int]:
    """the shared slots: the gamut entries the panels above the bottom band map to (nearest of all 64,
    the marble left out; most used first), then those that best show the marble, dithered, over the
    whole screen (NPANEL in all); then the colour the inventory's panel (INVENT, x 176 to 319, lines 0
    to 167) shows most that is not among them"""
    cnt, marble = Counter(), Counter()
    for y in range(200):
        for x in range(320):
            v = play[y * 320 + x]
            if in_view(x, y):
                continue
            if v in MARBLE:
                marble[cols[v]] += 1
            elif y < GUARD[1]:
                cnt[nearest(cols[v], list(range(64)))] += 1
    out = [g for g, _ in cnt.most_common()]
    if len(out) > NPANEL:
        raise SystemExit("npal: the panels above the split need %d colours, more than %d: %s"
                         % (len(out), NPANEL, out))
    out += choose(ps.Hist(marble, True), out, NPANEL - len(out))
    if invent is None:
        raise SystemExit("npal: the shared colours need INVENT's panel")
    inv = Counter(nearest(cols[invent[y * 320 + x]], list(range(64))) for y in range(168) for x in range(176, 320))
    return out + [next(g for g, _ in inv.most_common() if g not in out)]


def choose(h, fixed: list[int], k: int) -> list[int]:
    """the k gamut entries, not in fixed, that with fixed minimise h.cost (the study's greedy additions,
    then swaps until nothing improves)"""
    pal: list[int] = []
    while len(pal) < k:
        bg = min((g for g in range(64) if g not in fixed and g not in pal), key=lambda g: h.cost(fixed + pal + [g]))
        pal.append(bg)
    cur = h.cost(fixed + pal)
    improved = True
    while improved:
        improved = False
        for i in range(k):
            for g in range(64):
                if g in fixed or g in pal:
                    continue
                trial = pal[:i] + [g] + pal[i + 1:]
                c = h.cost(fixed + trial)
                if c < cur - 1e-9:
                    pal, cur, improved = trial, c, True
    return sorted(pal)


class Hists:
    def __init__(self, *hs):
        self.hs = hs

    def cost(self, pal):
        return sum(h.cost(pal) for h in self.hs)


def bottom_palette(play: bytes, cols, shared: list[int]) -> list[int]:
    """the bottom band's 16: the shared four, then the twelve that bring the interface below the guard
    lines nearest to the VGA's colours"""
    cnt = Counter(cols[play[y * 320 + x]] for y in range(GUARD[1], 200) for x in range(320))
    return shared + choose(ps.Hist(cnt, False), shared, 16 - NSHARED)


def top_palette(pages, cols, shared: list[int], extra: Counter | None = None) -> list[int]:
    """the level's 16 above the split: the shared five, then the eleven that best show the view's pixels
    in `pages` (VGA pages of the level's views) and the colours of `extra` (what the level draws over its
    walls: decorations now, monsters and items as they come), dithered"""
    cnt = Counter(cols[p[y * 320 + x]] for p in pages for y in range(VIEW[3] + 1) for x in range(VIEW[2] + 1))
    if extra:
        cnt.update(extra)
    return shared + choose(ps.Hist(cnt, True), shared, 16 - NSHARED)


def view_tables(cols, top: list[int]):
    """four tables of 256 (one per place in a 2x2 cell, (y & 1) * 2 + (x & 1)): each VGA index's slot in
    the top band, dithered (palset.tables' rule)"""
    slot = {g: i for i, g in enumerate(top)}
    out = [[0] * 256 for _ in range(4)]
    for i, c in enumerate(cols):
        _, a, b, t = ps.best_pattern(c, top)
        for pos in range(4):
            y, x = pos >> 1, pos & 1
            out[pos][i] = slot[b if t * 4 > ps.BAYER2[y][x] else a]
    return out


def dither_slot(c, pal, x, y, _cache={}):
    """colour c at (x, y) as the 2x2 pattern of two of pal: its slot in pal"""
    key = (tuple(pal), c)
    r = _cache.get(key)
    if r is None:
        r = _cache[key] = ps.best_pattern(c, pal)[1:]
    a, b, t = r
    return pal.index(b if t * 4 > ps.BAYER2[y & 1][x & 1] else a)


def panel_slot(cols, top, bottom, x, y, idx, _cache={}):
    """an interface pixel's slot: the marble's, dithered with the shared slots (the same everywhere, so
    that it is one texture across the split); every other pixel the nearest of the colours its place may
    use, never dithered"""
    if idx in MARBLE:
        return dither_slot(cols[idx], top[:NSHARED], x, y)
    if y < GUARD[1]:
        allowed = top[:NSHARED]
        base = 0
    else:
        allowed = bottom
        base = 0
    key = (tuple(allowed), cols[idx])
    s = _cache.get(key)
    if s is None:
        s = _cache[key] = base + allowed.index(nearest(cols[idx], allowed))
    return s


def convert_play(play: bytes, cols, top, bottom, vtab) -> bytes:
    """the play screen in the GIME's form (two pixels a byte, the left in the high nibble): the view
    through the level's dither tables, the interface by panel_slot"""
    out = bytearray(32000)
    for y in range(200):
        for x in range(0, 320, 2):
            px = []
            for xx in (x, x + 1):
                v = play[y * 320 + xx]
                px.append(vtab[(y & 1) * 2 + (xx & 1)][v] if in_view(xx, y) else panel_slot(cols, top, bottom, xx, y, v))
            out[y * 160 + x // 2] = (px[0] << 4) | px[1]
    return bytes(out)


def solid_slot(cols, top, bottom, y, idx, rule="band", _cache={}):
    """a solid interface colour (step N4, docs/PLAN.md 4.4) at line y: never dithered. Below the guard lines
    the nearest of the bottom band's sixteen; on the guard lines the nearest of the shared six. Above the
    split, rule "band" (the text, fills, lines and bars the program draws): the level's colour nearest the
    one the bottom band gives it, so the same where the level has it (every shared colour) and the nearest
    the level has otherwise; rule "shared" (the interface's panel art, INVENT's, as the play screen's
    panels): the nearest of the shared six, so a panel is one colour across the split"""
    if y >= GUARD[1]:
        allowed, c = bottom, cols[idx]
    elif rule == "band" and y < SPLIT:
        allowed, c = top, GAMUT[nearest(cols[idx], bottom)]
    else:
        allowed, c = top[:NSHARED], cols[idx]
    key = (tuple(allowed), c)
    r = _cache.get(key)
    if r is None:
        r = _cache[key] = allowed.index(nearest(c, allowed))
    return r


def guard_alt(cols, top, idx, _cache={}):
    """the contrast rule (the host, 2026-11-25): text on a guard line whose shared colour is its background's
    (a slot the text and what it covers both fall to) takes the next nearest shared colour instead"""
    key = (tuple(top[:NSHARED]), cols[idx])
    r = _cache.get(key)
    if r is None:
        own = solid_slot(cols, top, top, GUARD[0], idx)
        rest = [c for i, c in enumerate(top[:NSHARED]) if i != own]
        r = _cache[key] = top[:NSHARED].index(nearest(cols[idx], rest))
    return r


def picture_slot(cols, top, bottom, vtab, x, y, idx):
    """a picture the program draws (a portrait, an item icon; step N4) at (x, y): dithered at its place on
    screen through the colours of its line: the level's sixteen above the split (the view's tables), the
    shared five on the guard lines, the interface's sixteen below"""
    if y < SPLIT:
        return vtab[(y & 1) * 2 + (x & 1)][idx]
    if y < GUARD[1]:
        return dither_slot(cols[idx], top[:NSHARED], x, y)
    return dither_slot(cols[idx], bottom, x, y)


def convert_ui(page: bytes, kind, cols, top, bottom, vtab, lines=range(200)) -> bytes:
    """a screen the program has drawn on, in the GIME's form: each pixel by what drew it (kind: 0 the play
    screen's picture, convert_play's rule; 1 a solid interface colour, solid_slot's "band"; 2 a picture,
    picture_slot; 3 the interface's panel art, solid_slot's "shared"; ("t", colour, kind) text on a guard
    line, "band" unless that is the slot of what it covers, then guard_alt); the view's pixels through the
    view's tables. Only `lines` are converted (the others 0)"""
    def slot(v, k, xx, y):
        if k == 1:
            return solid_slot(cols, top, bottom, y, v, "band")
        if k == 3:
            return solid_slot(cols, top, bottom, y, v, "shared")
        if k == 2:
            return picture_slot(cols, top, bottom, vtab, xx, y, v)
        if isinstance(k, tuple):        # text on a guard line (tools/nui.py glyph): the contrast rule
            s = solid_slot(cols, top, bottom, y, v, "band")
            return guard_alt(cols, top, v) if slot(k[1], k[2], xx, y) == s else s
        if in_view(xx, y):
            return vtab[(y & 1) * 2 + (xx & 1)][v]
        return panel_slot(cols, top, bottom, xx, y, v)

    out = bytearray(32000)
    for y in lines:
        for x in range(0, 320, 2):
            a, b = (slot(page[y * 320 + xx], kind[y * 320 + xx], xx, y) for xx in (x, x + 1))
            out[y * 160 + x // 2] = (a << 4) | b
    return bytes(out)


def band(y: int, top, bottom):
    """the 16 gamut entries the GIME shows line y with"""
    return top if y < SPLIT else bottom


def gime_png(gime: bytes, top, bottom, path, scale=1):
    from PIL import Image
    im = Image.new("RGB", (320, 200))
    px = im.load()
    for y in range(200):
        pal = band(y, top, bottom)
        for x in range(320):
            v = gime[y * 160 + x // 2]
            px[x, y] = gime_rgb(pal[(v >> 4) if x % 2 == 0 else (v & 15)])
    if scale != 1:
        im = im.resize((320 * scale, 200 * scale), Image.NEAREST)
    im.save(path)


def check_guard(gime: bytes) -> int:
    """the guard lines' pixels that use a slot other than the shared four (must be none)"""
    return sum(1 for y in range(*GUARD) for b in gime[y * 160:(y + 1) * 160]
               if (b >> 4) >= NSHARED or (b & 15) >= NSHARED)


def error(page: bytes, gime: bytes, cols, top, bottom, rect):
    """the mean CIE76 distance, over rect, of each pixel's 2x2 neighbourhood average (what the eye sees of a
    dither from afar) to the VGA's"""
    from gime import de, lab
    x0, y0, x1, y1 = rect
    tot = n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            vr = [0.0, 0.0, 0.0]
            gr = [0.0, 0.0, 0.0]
            for dy in (0, 1):
                for dx in (0, 1):
                    xx, yy = x + dx, y + dy
                    c = cols[page[yy * 320 + xx]]
                    b = gime[yy * 160 + xx // 2]
                    g = GAMUT[band(yy, top, bottom)[(b >> 4) if xx % 2 == 0 else (b & 15)]]
                    for k in range(3):
                        vr[k] += ps._lin(c[k]) / 4
                        gr[k] += ps._lin(g[k]) / 4
            tot += de(lab(tuple(ps._srgb(v) for v in vr)), lab(tuple(ps._srgb(v) for v in gr)))
            n += 1
    return tot / n


def main(argv) -> int:
    import nbake as nb
    if len(argv) < 3 or argv[1] not in ("show", "study"):
        print(__doc__)
        return 2
    lv = nb.Level(int(argv[2]))
    play = nb.playfield_page()
    bands = nb.choose_bands(lv, play)
    top, bottom, vtab = bands
    page = nb.compose(play, nb.model_view(lv, nb.model_map(lv, 490 if lv.n == 1 else nb.sample_cells(lv, 1)[0], 0)))
    gime = convert_play(page, lv.cols, top, bottom, vtab)
    if argv[1] == "show":
        from PIL import Image
        gime_png(gime, top, bottom, argv[3] + ".tmp.png")
        a = Image.new("RGB", (640, 200))
        v = Image.new("RGB", (320, 200))
        vp = v.load()
        for y in range(200):
            for x in range(320):
                vp[x, y] = lv.cols[page[y * 320 + x]]
        a.paste(v, (0, 0))
        a.paste(Image.open(argv[3] + ".tmp.png"), (320, 0))
        Path(argv[3] + ".tmp.png").unlink()
        a.resize((1280, 400), Image.NEAREST).save(argv[3])
        print("npal: top", [GAMUT[g] for g in top])
        print("npal: bottom", [GAMUT[g] for g in bottom])
        print("npal: guard pixels off the shared slots:", check_guard(gime))
        return 0
    old_pal, old_view, old_pset = nb.choose_palette(lv, play)
    import palset
    old = palset.convert(old_pset, page)
    regions = {"view": (0, 0, 176, 120), "panel beside the view": (176, 0, 320, 120), "below the view": (0, 120, 320, 200)}
    for name, r in regions.items():
        e_new = error(page, gime, lv.cols, top, bottom, r)
        e_old = error(page, old, lv.cols, old_pal, old_pal, r)
        print("npal study: level %d, %-22s one palette %.2f, two bands %.2f" % (lv.n, name, e_old, e_new))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    sys.exit(main(sys.argv))
