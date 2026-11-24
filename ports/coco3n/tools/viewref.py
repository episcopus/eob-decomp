#!/usr/bin/env python3
"""viewref.py: the baker's view model (nbake.py: BuildViewBlockMap and DrawTile) against the host port's
screenshots (tools/port/playtest.py; `make port-playtest NAME=walk` at the root).

  viewref.py LEVEL SHOT.png... [--near CELL] [--out DIR]

For each screenshot, the cell and facing near CELL (default 490, a new game's start) whose model view
differs from the shot's 176 by 120 view in the fewest pixels, and that count. The model draws only the
walls and the floor (step N1): a difference is a decoration, an item, a monster, a door's leaf or the
pointer, and --out writes a picture of each shot's differences to look at.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nbake as nb  # noqa: E402
import nslots  # noqa: E402
from PIL import Image  # noqa: E402


def block_tuples(img):
    return [tuple(img[(by * 8 + r) * 176 + bx * 8 + c] for r in range(8) for c in range(8))
            for by in range(15) for bx in range(22)]


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("level", type=int)
    p.add_argument("shots", nargs="+")
    p.add_argument("--near", type=int, default=490)
    p.add_argument("--all", action="store_true", help="every cell, found by whole blocks first")
    p.add_argument("--slots", action="store_true", help="the model with what DrawViewSlots draws (tools/nslots.py)")
    p.add_argument("--out")
    a = p.parse_args(argv[1:])
    lv = nb.Level(a.level)
    dec = None
    if a.slots:
        import nslots
        dec = nslots.Decor(lv)
        doors = nslots.Doors(lv)
        items = nslots.Items(lv, (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes())

    def view(cell, d):
        v = nb.model_view(lv, nb.model_map(lv, cell, d))
        return nslots.model_slots(lv, dec, cell, d, v, doors=doors, items=items) if dec else v

    if a.all:
        tiles, maps = {}, {}
        for cell in range(1024):
            for d in range(4):
                m = nb.model_map(lv, cell, d)
                maps[cell, d] = [(m[i], m[330 + i]) for i in range(330)]
                for k in maps[cell, d]:
                    if k not in tiles:
                        tiles[k] = tuple(lv.cols[i] for i in nb.tile_pixels(lv, *k))
        cand = None
    else:
        cx, cy = a.near & 31, a.near >> 5
        cand = [((cy + dy) & 31) * 32 + ((cx + dx) & 31) for dy in range(-3, 4) for dx in range(-3, 4)]
    total = 0
    for shot in a.shots:
        hp = Image.open(shot).convert("RGB").load()
        host = [hp[x, y] for y in range(120) for x in range(176)]
        if a.all:
            hb = block_tuples(host)
            score = sorted(((sum(1 for k, h in zip(mp, hb) if tiles[k] == h), key) for key, mp in maps.items()),
                           reverse=True)
            places = [key for _, key in score[:6]]
        else:
            places = [(c, d) for c in cand for d in range(4)]
        best = None
        for cell, d in places:
            v = view(cell, d)
            diff = sum(1 for h, i in zip(host, v) if h != lv.cols[i])
            if best is None or diff < best[0]:
                best = (diff, cell, d, v)
        diff, cell, d, v = best
        total += diff
        print("%-40s cell %4d (x %2d, y %2d) facing %d: %5d of 21,120 pixels differ"
              % (Path(shot).name, cell, cell & 31, cell >> 5, d, diff))
        if a.out:
            im = Image.new("RGB", (176 * 3, 120))
            im.putdata([0] * 0)
            px = im.load()
            for y in range(120):
                for x in range(176):
                    h, m = host[y * 176 + x], lv.cols[v[y * 176 + x]]
                    px[x, y] = h
                    px[176 + x, y] = m
                    px[352 + x, y] = (255, 255, 255) if h != m else (0, 0, 0)
            Path(a.out).mkdir(parents=True, exist_ok=True)
            im.save(Path(a.out) / ("diff-" + Path(shot).name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
