#!/usr/bin/env python3
"""monref.py: the monster model (tools/nslots.py, DrawSlotMonsters) against the host port's screenshots of
tools/hostshots.py's scenes (step N3, proof level A).

  monref.py [SHOTS_DIR] [--out DIR] [--fit]

Each scene's view is the model's (walls, decorations, the save's items, doors, the scene's monsters) against
the host's, pixel for pixel. The game runs three seconds before the shot: a monster next to the party swings
at it (its attack frame), and the game may turn a monster or re-roll its draw offset (1414:0CE7). --fit tries,
for each monster that differs, every facing, walk phase, attack frame and draw offset, and reports the state
that makes the view the host's, if one does.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import nslots  # noqa: E402
from PIL import Image  # noqa: E402


def view(lv, dec, doors, items, mons, cell, d):
    v = nb.model_view(lv, nb.model_map(lv, cell, d))
    return nslots.model_slots(lv, dec, cell, d, v, doors=doors, items=items, mons=mons)


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("shots", nargs="?", default=str(HERE.parent / "build" / "hostshots"))
    p.add_argument("--out")
    p.add_argument("--fit", action="store_true")
    a = p.parse_args(argv[1:])
    d0 = Path(a.shots)
    meta = json.loads((d0 / "scenes.json").read_text())
    lv = nb.Level(1)
    dec, doors = nslots.Decor(lv), nslots.Doors(lv)
    items = nslots.Items(lv, (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes())
    bad = 0
    for name, sc in meta.items():
        recs = [bytes.fromhex(h) for h in sc["monsters"]]
        mons = nslots.Monsters(lv, recs)
        hp = Image.open(d0 / (name + ".png")).convert("RGB").load()
        host = [hp[x, y] for y in range(120) for x in range(176)]

        def diff(m):
            v = view(lv, dec, doors, items, m, sc["cell"], sc["dir"])
            return sum(1 for h, i in zip(host, v) if h != lv.cols[i]), v

        n, v = diff(mons)
        print("monref: %-8s %d monsters: %5d of 21,120 pixels differ" % (name, len(recs), n))
        if n and a.fit:
            for i in range(len(recs)):
                best = (n, recs[i])
                for orient in range(4):
                    for phase in range(2):
                        for att in (0, 0xFE, 0xFF):
                            for off in range(256):
                                r = bytearray(recs[i])
                                r[5], r[6], r[10], r[0x17] = orient, phase, att, off
                                trial = recs[:i] + [bytes(r)] + recs[i + 1:]
                                m = nslots.Monsters(lv, trial)
                                m.loaded, m._sizes = mons.loaded, mons._sizes
                                k, _ = diff(m)
                                if k < best[0]:
                                    best = (k, bytes(r))
                if best[1] != recs[i]:
                    r = best[1]
                    recs[i] = r
                    print("monref:   monster %d: facing %d, phase %d, attack %02X, offset %02X: %d differ"
                          % (i, r[5], r[6], r[10], r[0x17], best[0]))
                    n = best[0]
            mons = nslots.Monsters(lv, recs)
            n, v = diff(mons)
            print("monref: %-8s fitted: %5d differ" % (name, n))
        bad += n > 200
        if a.out:
            im = Image.new("RGB", (528, 120))
            px = im.load()
            for y in range(120):
                for x in range(176):
                    h, m = host[y * 176 + x], lv.cols[v[y * 176 + x]]
                    px[x, y], px[176 + x, y] = h, m
                    px[352 + x, y] = (255, 255, 255) if h != m else (0, 0, 0)
            Path(a.out).mkdir(parents=True, exist_ok=True)
            im.save(Path(a.out) / ("diff-%s.png" % name))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
