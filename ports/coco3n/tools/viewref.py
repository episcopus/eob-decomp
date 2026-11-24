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
from PIL import Image  # noqa: E402


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("level", type=int)
    p.add_argument("shots", nargs="+")
    p.add_argument("--near", type=int, default=490)
    p.add_argument("--out")
    a = p.parse_args(argv[1:])
    lv = nb.Level(a.level)
    cx, cy = a.near & 31, a.near >> 5
    cand = [((cy + dy) & 31) * 32 + ((cx + dx) & 31) for dy in range(-3, 4) for dx in range(-3, 4)]
    for shot in a.shots:
        hp = Image.open(shot).convert("RGB").load()
        host = [hp[x, y] for y in range(120) for x in range(176)]
        best = None
        for cell in cand:
            for d in range(4):
                v = nb.model_view(lv, nb.model_map(lv, cell, d))
                diff = sum(1 for h, i in zip(host, v) if h != lv.cols[i])
                if best is None or diff < best[0]:
                    best = (diff, cell, d, v)
        diff, cell, d, v = best
        print("%-40s cell %4d (x %2d, y %2d) facing %d: %5d of 21,120 pixels differ"
              % (Path(shot).name, cell, cell & 31, cell >> 5, d, diff))
        if a.out:
            im = Image.new("L", (176, 120))
            im.putdata([255 if h != lv.cols[i] else 0 for h, i in zip(host, v)])
            Path(a.out).mkdir(parents=True, exist_ok=True)
            im.save(Path(a.out) / ("diff-" + Path(shot).name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
