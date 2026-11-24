#!/usr/bin/env python3
"""hostshots.py: reference screenshots of monsters from the host port, the decomp's own build (step N3).

The host port's playtests (tools/port/playtest.py) start from the fixture save and show no monster close.
This makes edited copies of that save: the party at a chosen cell and facing, and level 1's monster records
replaced by a scene (kind, cell, place in the cell, facing, walk phase; never alerted, mode 9, so that they do
not move or change phase before the shot), loads each in the headless host port as a player would, and takes
a screenshot. tools/monref.py compares the model with them.

  hostshots.py [OUT_DIR]      (default build/hostshots; needs build/port/eob-port-headless, `make port`)

The save's layout is whitepaper 5.11.1: the header at 05B2h (the level, the party's cell, its facing), the
level states from 214Ah, 2,040 bytes each, the monsters at +4B0h, 30 records of 28 bytes (struct Monster).
The saves are written under the output directory only; nothing is committed.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools"))

KOBOLD, LEECH = (0, 0), (1, 1)          # (typeIndex, altShapes) as the fixture save has them on level 1
# a scene: the party's cell and facing, and its monsters: (kind, cell, place, facing, phase[, attack frame]).
# They are never alerted (mode 9) and the shot is 0.6 s after the load, so that they are as placed
SCENES = {
    "kobolds": (490, 1, [(KOBOLD, 491, 4, 3, 0), (KOBOLD, 492, 0, 3, 0), (KOBOLD, 492, 3, 2, 0),
                         (KOBOLD, 493, 1, 1, 0), (KOBOLD, 493, 2, 0, 0)]),
    "leeches": (490, 1, [(LEECH, 491, 4, 3, 1), (LEECH, 492, 4, 1, 1), (LEECH, 493, 4, 0, 1)]),
    "phase1": (490, 1, [(KOBOLD, 491, 1, 0, 1), (KOBOLD, 492, 2, 2, 1), (KOBOLD, 493, 4, 3, 1)]),
    # attack frames (the record's +0Ah: FEh, then FFh), drawn only in the nearest row
    "attack": (490, 1, [(KOBOLD, 491, 0, 3, 0, 0xFE), (KOBOLD, 491, 1, 3, 0, 0xFF), (KOBOLD, 492, 4, 3, 0, 0xFE)]),
}
HEADER, LEVELS, STATE, MON = 0x05B2, 0x214A, 2040, 0x4B0


def make_save(base: bytes, scene) -> tuple[bytes, list[bytes]]:
    cell, d, mons = scene
    s = bytearray(base)
    struct.pack_into("<hhh", s, HEADER, 1, cell, d)
    recs = []
    for i in range(30):
        r = bytearray(28)
        if i < len(mons):
            (t, alt), c, pos, orient, phase, *att = mons[i]
            r[0] = t
            r[10] = att[0] if att else 0
            struct.pack_into("<h", r, 2, c)
            r[4], r[5], r[6], r[7], r[8] = pos, orient, phase, alt, 9
            struct.pack_into("<hh", r, 12, 10, 10)
        recs.append(bytes(r))
    o = LEVELS + MON
    s[o:o + 840] = b"".join(recs)
    return bytes(s), recs


def main(argv) -> int:
    from port import playtest
    from port.replay import game_dir
    out = Path(argv[1]) if len(argv) > 1 else HERE.parent / "build" / "hostshots"
    out.mkdir(parents=True, exist_ok=True)
    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    exe = REPO / "build" / "port" / "eob-port-headless"
    meta = {}
    for name, scene in SCENES.items():
        save, recs = make_save(base, scene)
        sp = out / (name + ".SAV")
        sp.write_bytes(save)
        gd = game_dir(out / (name + "-game"), sp)
        runs = playtest.parse("save %s\nwait 40000\nkey ENTER\nwait 600\nshot view\n" % name)
        res = playtest.play("hostshots-" + name, runs, exe, {name: gd}, {})
        if res.problems or not res.shots:
            print("hostshots: %s: %s" % (name, "; ".join(res.problems) or "no shot"))
            return 1
        shot = out / (name + ".png")
        shot.write_bytes(res.shots[0].read_bytes())
        meta[name] = {"cell": scene[0], "dir": scene[1], "monsters": [r.hex() for r in recs if r[2:4] != b"\0\0"]}
        print("hostshots: %s -> %s" % (name, shot))
    (out / "scenes.json").write_text(json.dumps(meta, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
