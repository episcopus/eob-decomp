#!/usr/bin/env python3
"""palette_study.py (from ports/coco3, unchanged): how well the CoCo 3 can show Eye of the Beholder's VGA screens.

The GIME shows 16 colours at 320x200, each chosen from 64 (two bits per gun). The VGA game shows up
to 256 from 262,144. This tool takes the game's own screens (the oracle's goldens and the portable
build's playtest frames, both 320x200 RGB renders of mode 13h) and finds, for a group of screens:

  * the best 16 of the 64 for the whole screen (one palette, what a plain port does);
  * the best 16 for each horizontal band of lines, when the palette registers are rewritten in
    the middle of the frame at the band boundaries (the split the port wants: the 3D view above,
    the compass and the buttons below), and how many registers change at each boundary;
  * the same with at most R registers changed at a boundary (what a short interrupt can write).

The choice is a facility location on the 64 candidates, by greedy addition then swaps, minimising
the pixel-weighted CIE76 distance from each screen colour to its nearest chosen colour. Previews
(nearest colour, and ordered dither between the two nearest) go to --out.

  palette_study.py report [--out DIR]       every group, the table for docs/PALETTE-STUDY.md
  palette_study.py split GROUP              the error of every split line for one group
"""
from __future__ import annotations

import argparse, glob, json, os, sys
from collections import Counter

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gime import GAMUT, GAMUT_LAB, de, lab  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PLAY = os.path.join(ROOT, "build", "port", "playtest")
GOLD = os.path.join(ROOT, "tests", "sessions", "golden")

# Groups of screens, by game mode. Paths are globs under the repository root.
GROUPS = {
    "dungeon": ["tests/sessions/golden/load-walk/*.png", "build/port/playtest/walk/*.png",
                "build/port/playtest/fight/*.png", "build/port/playtest/door-lever/0[1-9]-*.png",
                "build/port/playtest/door-lever/1*.png", "build/port/playtest/spells/*.png",
                "build/port/playtest/silent-walk/*.png"],
    "inventory": ["build/port/playtest/inventory/0[12]-*.png"],
    "camp": ["build/port/playtest/camp-menus/*.png", "tests/sessions/golden/camp/*.png"],
    "title": ["tests/sessions/golden/boot-title/*.png"],
    "chargen": ["tests/sessions/golden/new-party/*.png", "tests/sessions/golden/new-character/*.png",
                "tests/sessions/golden/mouse-party/*.png"],
    "intro": ["build/port/playtest/intro/*.png", "build/port/playtest/intro-pace/*.png"],
}

BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
BAYER2 = [[0, 2], [3, 1]]
NOISE = 0.2      # the weight of a dither pattern's own contrast (its visible grain), per unit of distance
MIXES = (0.25, 0.5, 0.75)


def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(v):
    v = v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
    return max(0, min(255, round(v * 255)))


GLIN = [tuple(_lin(c) for c in g) for g in GAMUT]
# the 2x2 patterns: pair (a, b), a <= b, and the share t of b, as a colour seen from a distance
PAIRS = [(a, b) for a in range(64) for b in range(a, 64)]
PAIR_ID = {p: i for i, p in enumerate(PAIRS)}
_MIXLAB = {}
for _a, _b in PAIRS:
    if _a != _b:
        for _t in MIXES:
            _m = tuple(_srgb(GLIN[_a][k] * (1 - _t) + GLIN[_b][k] * _t) for k in range(3))
            _MIXLAB[(_a, _b, _t)] = lab(_m)


def files(group: str) -> list[str]:
    out = []
    for pat in GROUPS[group]:
        out += sorted(glob.glob(os.path.join(ROOT, pat)))
    return [f for f in out if Image.open(f).size == (320, 200)]


def load(path: str) -> list[list[tuple[int, int, int]]]:
    im = Image.open(path).convert("RGB")
    px = list(im.getdata())
    return [px[y * 320:(y + 1) * 320] for y in range(200)]


_LAB: dict = {}


def labc(c):
    v = _LAB.get(c)
    if v is None:
        v = _LAB[c] = lab(c)
    return v


def pattern_cost(c):
    """For colour c: (cost, t) of every pattern pair, the cost being the distance of the mix seen
    from afar plus NOISE times the pattern's contrast, weighted by how much of it is mixed."""
    lc = labc(c)
    out = []
    for a, b in PAIRS:
        best = (de(lc, GAMUT_LAB[a]), 0.0)
        if a != b:
            db = de(lc, GAMUT_LAB[b])
            if db < best[0]:
                best = (db, 1.0)
            dab = de(GAMUT_LAB[a], GAMUT_LAB[b])
            for t in MIXES:
                v = de(lc, _MIXLAB[(a, b, t)]) + NOISE * dab * 4 * t * (1 - t)
                if v < best[0]:
                    best = (v, t)
        out.append(best)
    return out


_PC: dict = {}


class Hist:
    """Pixel counts of distinct colours, with each colour's distance to every gamut entry and, for
    the dithered study, the cost of every 2x2 pattern."""

    def __init__(self, counts: Counter, dither=False):
        self.cols = list(counts)
        self.w = [counts[c] for c in self.cols]
        self.d = [[de(labc(c), g) for g in GAMUT_LAB] for c in self.cols]
        self.total = sum(self.w)
        self.dither = dither
        if dither:
            for c in self.cols:
                if c not in _PC:
                    _PC[c] = [v for v, _ in pattern_cost(c)]
            self.p = [_PC[c] for c in self.cols]

    def cost(self, pal: list[int]) -> float:
        if not self.dither:
            return sum(w * min(row[g] for g in pal) for w, row in zip(self.w, self.d))
        sp = sorted(pal)
        ids = [PAIR_ID[(sp[i], sp[j])] for i in range(len(sp)) for j in range(i, len(sp))]
        return sum(w * min(row[i] for i in ids) for w, row in zip(self.w, self.p))


def choose(h: Hist, k: int = 16, keep_from: list[int] | None = None, max_new: int | None = None) -> list[int]:
    """The k gamut entries that minimise h.cost. With keep_from and max_new, at most max_new of them
    may be outside keep_from (the registers a split may rewrite)."""
    def ok(pal):
        return keep_from is None or max_new is None or sum(1 for g in pal if g not in keep_from) <= max_new

    pal: list[int] = []
    best = [float("inf")] * len(h.cols)
    while len(pal) < k:
        bg, bc = None, None
        for g in range(64):
            if g in pal or not ok(pal + [g]):
                continue
            c = h.cost(pal + [g]) if h.dither else sum(w * min(b, row[g]) for w, b, row in zip(h.w, best, h.d))
            if bc is None or c < bc:
                bg, bc = g, c
        if bg is None:
            break
        pal.append(bg)
        best = [min(b, row[bg]) for b, row in zip(best, h.d)]
    cur = h.cost(pal)
    improved = True
    while improved:
        improved = False
        for i in range(len(pal)):
            for g in range(64):
                if g in pal:
                    continue
                trial = pal[:i] + [g] + pal[i + 1:]
                if not ok(trial):
                    continue
                c = h.cost(trial)
                if c < cur - 1e-9:
                    pal, cur, improved = trial, c, True
    return sorted(pal)


DITHER = False


def band_hist(images, y0: int, y1: int) -> Hist:
    cnt: Counter = Counter()
    for rows in images:
        for y in range(y0, y1):
            cnt.update(rows[y])
    return Hist(cnt, DITHER)


def nearest2(c, pal):
    lc = labc(c)
    ds = sorted((de(lc, GAMUT_LAB[g]), g) for g in pal)
    return ds[0], ds[1]


def best_pattern(c, pal):
    pc = pattern_cost(c) if c not in _PCT else _PCT[c]
    _PCT[c] = pc
    sp = sorted(pal)
    best = None
    for i in range(len(sp)):
        for j in range(i, len(sp)):
            v, t = pc[PAIR_ID[(sp[i], sp[j])]]
            if best is None or v < best[0]:
                best = (v, sp[i], sp[j], t)
    return best


_PCT: dict = {}


def render(rows, bands, pals, dither=False) -> Image.Image:
    """bands: the first line of each band; pals: the gamut entries of each band. With dither, each
    colour is drawn as its best 2x2 pattern of two palette colours."""
    im = Image.new("RGB", (320, 200))
    out = []
    cache: dict = {}
    for y in range(200):
        bi = max(i for i, b in enumerate(bands) if b <= y)
        pal = pals[bi]
        for x, c in enumerate(rows[y]):
            key = (c, bi)
            if key not in cache:
                if dither:
                    _, a, b, t = best_pattern(c, pal)
                    cache[key] = (a, b, t)
                else:
                    (d0, g0), _ = nearest2(c, pal)
                    cache[key] = (g0, g0, 0.0)
            a, b, t = cache[key]
            out.append(GAMUT[b if t * 4 > BAYER2[y & 1][x & 1] else a])
    im.putdata(out)
    return im


def evaluate(images, bands, pals) -> tuple[float, float, float]:
    """Mean distance per pixel to its nearest colour, the share of pixels further than 10 from it,
    and the mean cost of each pixel's best 2x2 pattern (the dithered reading)."""
    tot = far = n = dt = 0
    cache: dict = {}
    for rows in images:
        for y in range(200):
            bi = max(i for i, b in enumerate(bands) if b <= y)
            for c in rows[y]:
                k = (c, bi)
                if k not in cache:
                    lc = labc(c)
                    cache[k] = (min(de(lc, GAMUT_LAB[g]) for g in pals[bi]),
                                best_pattern(c, pals[bi])[0] if len(pals[bi]) <= 16 else 0.0)
                d, p = cache[k]
                tot += d
                dt += p
                far += d > 10
                n += 1
    return tot / n, 100.0 * far / n, dt / n


def changed(a: list[int], b: list[int]) -> int:
    return sum(1 for g in b if g not in a)


def study(group: str, out: str | None, splits=((120,), (120, 168)), limit=8) -> dict:
    fs = files(group)
    imgs = [load(f) for f in fs]
    res = {"group": group, "screens": len(fs), "rows": []}

    def row(name, bands, pals):
        m, f, d = evaluate(imgs, bands, pals)
        ch = [changed(pals[i - 1], pals[i]) for i in range(1, len(pals))]
        res["rows"].append({"name": name, "bands": list(bands), "palettes": pals, "mean_de": round(m, 2),
                            "far_pct": round(f, 2), "dither_cost": round(d, 2), "changed": ch})

    full = band_hist(imgs, 0, 200)
    allg = list(range(64))
    if not DITHER:
        row("64 colours (the gamut, no limit)", [0], [allg])
    p1 = choose(full)
    row("one palette of 16", [0], [p1])
    for sp in splits:
        bands = [0, *sp]
        edges = [*bands, 200]
        pals = [choose(band_hist(imgs, edges[i], edges[i + 1])) for i in range(len(bands))]
        row(f"{len(bands)} bands at {', '.join(map(str, sp))}", bands, pals)
        # the same, with at most `limit` registers rewritten at each boundary
        lim = [pals[0]]
        for i in range(1, len(bands)):
            lim.append(choose(band_hist(imgs, edges[i], edges[i + 1]), keep_from=lim[-1], max_new=limit))
        row(f"{len(bands)} bands at {', '.join(map(str, sp))}, at most {limit} changed", bands, lim)
    if out:
        os.makedirs(out, exist_ok=True)
        pick = fs[0]
        for f in fs:
            if os.path.basename(f) in ("dungeon.png", "02-page.png", "00-rest.png", "title.png"):
                pick = f
        rows = imgs[fs.index(pick)]
        Image.open(pick).convert("RGB").save(os.path.join(out, f"{group}-vga.png"))
        for i, r in enumerate(res["rows"]):
            for dither in (False, True):
                im = render(rows, r["bands"], r["palettes"], dither)
                im.save(os.path.join(out, f"{group}-{i}{'d' if dither else ''}.png"))
        res["preview"] = os.path.relpath(pick, ROOT)
    return res


def split_scan(group: str, step=4):
    fs = files(group)
    imgs = [load(f) for f in fs]
    for y in range(40, 196, step):
        pals = [choose(band_hist(imgs, 0, y)), choose(band_hist(imgs, y, 200))]
        m, f = evaluate(imgs, [0, y], pals)
        print(f"{y:4d}  {m:6.2f}  {f:6.2f}  changed {changed(pals[0], pals[1])}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--out", default=os.path.join(ROOT, "build", "coco3", "palette"))
    r.add_argument("--group", action="append")
    r.add_argument("--dither", action="store_true", help="choose the palettes for 2x2 patterns")
    s = sub.add_parser("split")
    s.add_argument("group")
    a = ap.parse_args(argv)
    if a.cmd == "split":
        split_scan(a.group)
        return 0
    global DITHER
    DITHER = a.dither
    if DITHER:
        a.out += "-dither"
    os.makedirs(a.out, exist_ok=True)
    allres = []
    for g in a.group or GROUPS:
        res = study(g, a.out)
        allres.append(res)
        print(f"\n## {g} ({res['screens']} screens)\n")
        print("| Palette | Nearest: mean distance | Nearest: pixels further than 10 | Dithered: mean cost | Registers changed at each split |")
        print("|---|---:|---:|---:|---|")
        for row in res["rows"]:
            print(f"| {row['name']} | {row['mean_de']} | {row['far_pct']} % | {row['dither_cost']} | {', '.join(map(str, row['changed'])) or '-'} |")
        sys.stdout.flush()
    with open(os.path.join(a.out, "study.json"), "w") as fh:
        json.dump(allres, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
