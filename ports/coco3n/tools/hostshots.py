#!/usr/bin/env python3
"""hostshots.py: reference screenshots of monsters from the host port, the decomp's own build (step N3).

The host port's playtests (tools/port/playtest.py) start from the fixture save and show no monster close.
This makes edited copies of that save: the party at a chosen cell and facing, and level 1's monster records
replaced by a scene (kind, cell, place in the cell, facing, walk phase; never alerted, mode 9, so that they do
not move or change phase before the shot), loads each in the headless host port as a player would, and takes
a screenshot. tools/monref.py compares the model with them.

  hostshots.py [OUT_DIR]      (default build/hostshots; needs build/port/eob-port-headless, `make port`)
  hostshots.py walk [OUT_DIR] the fixture save and lua/n1.lua's walk as clicks on the arrow buttons, a shot after
                              each (walk-NN.png, walk.json): the message window's reference (step N4b, nui.py walk)
  hostshots.py pointer [OUT_DIR]  the fixture save and clicks where no node of the map screen is, a shot after each
                              (pointer-NN.png, pointer.json): the pointer's reference, at the screen's edges too
                              (step N4c, nui.py pointer)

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


# the walk of lua/n1.lua's default keys up to its first level change, as the play screen's arrow buttons
# (tests/playtest/walk.play: turn left, forward, turn right above; step left, back, step right below)
WALK = ("UP UP F2 UP UP UP F1 F1 UP UP DOWN LEFT RIGHT F2 F2 UP UP UP F1 UP UP UP UP F2 UP UP").split()
BUTTON = {"F1": (11, 134), "UP": (35, 134), "F2": (57, 134), "LEFT": (11, 152), "DOWN": (35, 152), "RIGHT": (57, 152)}


def walk(out: Path) -> int:
    """the fixture save, the walk's buttons clicked, a shot after each (walk-NN.png): the message window's
    reference for tools/nui.py's TextWindow (step N4b)"""
    from port import playtest
    from port.replay import game_dir
    out.mkdir(parents=True, exist_ok=True)
    gd = game_dir(out / "walk-game", REPO / "eob" / "EOBDATA.SAV")
    script = "save walk\nwait 40000\nkey ENTER\nwait 6000\nshot start\n" + "".join(
        "click %d %d\nwait 1200\nshot %02d-%s\n" % (*BUTTON[k], i + 1, k) for i, k in enumerate(WALK))
    res = playtest.play("hostshots-walk", playtest.parse(script), REPO / "build" / "port" / "eob-port-headless",
                        {"walk": gd}, {})
    if res.problems or len(res.shots) != len(WALK) + 1:
        print("hostshots: walk: %s" % ("; ".join(res.problems) or "%d shots" % len(res.shots)))
        return 1
    for i, s in enumerate(res.shots):
        (out / ("walk-%02d.png" % i)).write_bytes(s.read_bytes())
    (out / "walk.json").write_text(json.dumps({"keys": WALK}) + "\n")
    print("hostshots: walk: %d shots in %s" % (len(res.shots), out))
    return 0


# points where no node of list 1b is (tools/nui.py map_nodes): the pointer at the corner, across the view's
# edge, against the screen's right and bottom edges and both
POINTS = [(0, 0), (160, 60), (177, 100), (319, 120), (310, 170), (100, 192), (315, 199)]


def pointer(out: Path) -> int:
    """the fixture save, a click at each of POINTS (nothing happens), a shot after each (pointer-NN.png): the
    pointer's reference for tools/nui.py draw_pointer (step N4c)"""
    from port import playtest
    from port.replay import game_dir
    out.mkdir(parents=True, exist_ok=True)
    gd = game_dir(out / "pointer-game", REPO / "eob" / "EOBDATA.SAV")
    script = "save ptr\nwait 40000\nkey ENTER\nwait 6000\n" + "".join(
        "click %d %d\nwait 600\nshot %02d\n" % (x, y, i) for i, (x, y) in enumerate(POINTS))
    res = playtest.play("hostshots-pointer", playtest.parse(script), REPO / "build" / "port" / "eob-port-headless",
                        {"ptr": gd}, {})
    if res.problems or len(res.shots) != len(POINTS):
        print("hostshots: pointer: %s" % ("; ".join(res.problems) or "%d shots" % len(res.shots)))
        return 1
    for i, s in enumerate(res.shots):
        (out / ("pointer-%02d.png" % i)).write_bytes(s.read_bytes())
    (out / "pointer.json").write_text(json.dumps({"points": POINTS}) + "\n")
    print("hostshots: pointer: %d shots in %s" % (len(res.shots), out))
    return 0


def main(argv) -> int:
    from port import playtest
    from port.replay import game_dir
    if argv[1:2] == ["pointer"]:
        return pointer(Path(argv[2]) if len(argv) > 2 else HERE.parent / "build" / "hostshots")
    if argv[1:2] == ["walk"]:
        return walk(Path(argv[2]) if len(argv) > 2 else HERE.parent / "build" / "hostshots")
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
