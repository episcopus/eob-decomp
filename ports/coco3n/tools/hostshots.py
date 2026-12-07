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
  hostshots.py inventory [OUT_DIR]  the inventory opened, stepped through the members and closed, on the fixture save
                              and on edited copies with every state it shows (inv-RUN-NN.png, inventory.json;
                              step N4d, nui.py inventory)
  hostshots.py info [OUT_DIR]  the character information from the inventory's corner, each member's, back and closed,
                              on the fixture and on edited copies (info-RUN-NN.png, info.json; step N4e, nui.py info)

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


# the inventory (step N4d): a face opens it, the two arrows step through the members, the portrait closes it
# (list 2b's nodes 31, 32 and 30, tools/nui.py inventory_nodes)
FACE0, NEXT, PREV, CLOSE = (195, 30), (307, 42), (284, 42), (190, 15)
INV_CLICKS = [FACE0] + [NEXT] * 6 + [PREV, CLOSE]
CHAR, ITEM = 243, 14
ITEMS = 0x5F2


def inventory_save(base: bytes, bars: int) -> bytes:
    """the fixture save with every state the inventory shows: members 4 and 5 made from member 3, the status
    lines (1 dead, 2 unconscious, 3 poisoned and slowed, 4 poisoned, 5 paralysed), the food bar's three
    colours, member 0 with an item in each of the 27 places (a quiver of 12, two rings), member 2 a quiver of
    2; with `bars`, gBarGraphsOn (the HP bar instead of the text). New items are copies of item 356 in free
    records (key -1), each its own icon"""
    s = bytearray(base)
    for w in (4, 5):
        s[CHAR * w:CHAR * (w + 1)] = s[CHAR * 3:CHAR * 4]
        s[CHAR * w] = w                               # a record's first byte is its index
        s[CHAR * w + 2:CHAR * w + 13] = (b"FOURTH", b"FIFTH")[w - 4].ljust(11, b"\0")
    hp = {1: -10, 2: 0}
    food = {0: 10, 1: 25, 2: 33, 3: 0, 4: 19, 5: 100}
    for w in range(6):
        o = CHAR * w
        if w in hp:
            s[o + 0x1B] = hp[w] & 0xFF
        s[o + 0x23] = food[w]
    s[CHAR * 3 + 1] |= 2
    s[CHAR * 3 + 0xE3] |= 0x80
    s[CHAR * 4 + 1] |= 2
    s[CHAR * 5 + 1] |= 4
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    tmpl = s[ITEMS + ITEM * 356:ITEMS + ITEM * 357]
    icons = iter(range(1, 0x59))

    def new(icon):
        i = free.pop(0)
        r = bytearray(tmpl)
        r[2] &= 0x7F
        r[3] = icon
        struct.pack_into("<hhh", r, 6, 0, i, i)       # a list of one: its own links
        s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
        return i

    def chain(ids):
        for k, i in enumerate(ids):
            struct.pack_into("<hh", s, ITEMS + ITEM * i + 8, ids[k - 1], ids[(k + 1) % len(ids)])
        return ids[0]

    for slot in range(27):
        if slot == 16:
            item = chain([new(next(icons)) for _ in range(12)])
        else:
            item = new(next(icons))
        struct.pack_into("<h", s, 0x77 + 2 * slot, item)
    struct.pack_into("<h", s, CHAR * 2 + 0x77 + 32, chain([new(0x30), new(0x31)]))
    s[0x80EC] = bars
    return bytes(s)


def inventory(out: Path) -> int:
    """the inventory opened from the first face, each member's in turn, the previous one, closed: on the
    fixture save, on inventory_save's states, and on them with the bar graphs (inv-NAME-NN.png, inventory.json)"""
    from port import playtest
    from port.replay import game_dir
    out.mkdir(parents=True, exist_ok=True)
    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    runs = {"fixture": base, "states": inventory_save(base, 0), "bars": inventory_save(base, 1)}
    exe = REPO / "build" / "port" / "eob-port-headless"
    for name, save in runs.items():
        sp = out / ("inv-%s.SAV" % name)
        sp.write_bytes(save)
        gd = game_dir(out / ("inv-%s-game" % name), sp)
        script = "save inv\nwait 40000\nkey ENTER\nwait 6000\nshot start\n" + "".join(
            "click %d %d\nwait 1500\nshot %02d\n" % (x, y, i) for i, (x, y) in enumerate(INV_CLICKS))
        res = playtest.play("hostshots-inv-" + name, playtest.parse(script), exe, {"inv": gd}, {})
        if res.problems or len(res.shots) != len(INV_CLICKS) + 1:
            print("hostshots: inventory %s: %s" % (name, "; ".join(res.problems) or "%d shots" % len(res.shots)))
            return 1
        for i, s in enumerate(res.shots):
            (out / ("inv-%s-%02d.png" % (name, i))).write_bytes(s.read_bytes())
        print("hostshots: inventory %s: %d shots" % (name, len(res.shots)))
    (out / "inventory.json").write_text(json.dumps({"runs": list(runs), "clicks": INV_CLICKS}) + "\n")
    return 0


# the character information (step N4e): opened from the inventory's corner (list 2b's node 29), stepped through
# the members (list 3b's arrows), back to the inventory by the corner, closed
CORNER = (300, 155)
INFO_CLICKS = [FACE0, CORNER] + [NEXT] * 6 + [PREV, CORNER, CLOSE]


def info_save(base: bytes, bars: int) -> bytes:
    """inventory_save's states and what the character information shows beyond them: member 1 three classes
    (FIGHTER/CLERIC/MAGE), member 4 three (FIGHTER/MAGE/THIEF) with experience of seven digits and levels of
    two, the last race and alignment, member 5 an armour class below 0, a strength of 18/99 and stats of 3
    and 25"""
    s = bytearray(inventory_save(base, bars))
    o = CHAR * 1
    s[o + 0x20] = 12
    s[o + 0x24:o + 0x27] = bytes([3, 4, 2])
    o = CHAR * 4
    s[o + 0x1F], s[o + 0x20], s[o + 0x21] = 11, 9, 8
    s[o + 0x24:o + 0x27] = bytes([9, 10, 11])
    struct.pack_into("<3I", s, o + 0x27, 1234567, 98765, 4321)
    o = CHAR * 5
    s[o + 0x1D] = (-3) & 0xFF
    s[o + 0x0D], s[o + 0x0F], s[o + 0x11], s[o + 0x19] = 18, 99, 3, 25
    s[o + 0x1F], s[o + 0x21] = 7, 6
    return bytes(s)


def info(out: Path) -> int:
    """the character information on the fixture save and on info_save's states, with and without the bar
    graphs: a shot after each of INFO_CLICKS (info-NAME-NN.png, info.json)"""
    from port import playtest
    from port.replay import game_dir
    out.mkdir(parents=True, exist_ok=True)
    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    runs = {"fixture": base, "states": info_save(base, 0), "bars": info_save(base, 1)}
    exe = REPO / "build" / "port" / "eob-port-headless"
    for name, save in runs.items():
        sp = out / ("info-%s.SAV" % name)
        sp.write_bytes(save)
        gd = game_dir(out / ("info-%s-game" % name), sp)
        script = "save info\nwait 40000\nkey ENTER\nwait 6000\nshot start\n" + "".join(
            "click %d %d\nwait 1500\nshot %02d\n" % (x, y, i) for i, (x, y) in enumerate(INFO_CLICKS))
        res = playtest.play("hostshots-info-" + name, playtest.parse(script), exe, {"info": gd}, {})
        if res.problems or len(res.shots) != len(INFO_CLICKS) + 1:
            print("hostshots: info %s: %s" % (name, "; ".join(res.problems) or "%d shots" % len(res.shots)))
            return 1
        for i, sh in enumerate(res.shots):
            (out / ("info-%s-%02d.png" % (name, i))).write_bytes(sh.read_bytes())
        print("hostshots: info %s: %d shots" % (name, len(res.shots)))
    (out / "info.json").write_text(json.dumps({"runs": list(runs), "clicks": INFO_CLICKS}) + "\n")
    return 0


# the camp menu (step N4f): its frames and buttons, the pointer lighting the button under it, Preferences and Game
# Options and back, the toggles that are the interface's (bar graphs, tunes, sounds), and the camp opened from the
# inventory. ("click", x, y) presses and lets go there; ("move", x, y) only moves the pointer
CAMP_ICON, CAMP_EXIT = (300, 185), (147, 128)
CAMP_TOUR = [("click",) + CAMP_ICON, ("move", 80, 77), ("move", 80, 10), ("click", 80, 94), ("click", 80, 60),
             ("click", 80, 26), ("click", 80, 43), ("move", 150, 100), ("click",) + CAMP_EXIT, ("click", 80, 111),
             ("move", 80, 60), ("click",) + CAMP_EXIT, ("click",) + CAMP_EXIT, ("click",) + FACE0,
             ("click",) + CAMP_ICON, ("click", 80, 94), ("click", 80, 60), ("click",) + CAMP_EXIT,
             ("click",) + CAMP_EXIT]


def tour_runs(prefix: str, tour):
    """playtest's runs for a script prefix and a tour of clicks and moves, a shot after each (NN): playtest has
    no move, so the moves are spliced in as mouse events at their times"""
    from port import playtest
    script = prefix + "".join(("click %d %d\n" % (x, y) if a == "click" else "wait 400\n") + "wait 1500\nshot %02d\n" % i
                              for i, (a, x, y) in enumerate(tour))
    runs = playtest.parse(script)
    t = sum(int(w.split()[1]) if w.startswith("wait") else 400 if w.startswith(("key", "click")) else 0
            for w in prefix.splitlines())
    for a, x, y in tour:
        if a == "move":
            runs[0].events.append("%d:M%d.%d.0" % (t, x, y))
        t += 400 + 1500
    runs[0].events.sort(key=lambda e: int(e.split(":")[0]))
    return runs


# the carried item (step N5b2): a saved game whose header carries an item (gMouseItem, the header's word 3): after
# the load EnterMapScreen has SetMouseItem(gMouseItem) make its icon the pointer, hot spot (8, 8). The pointer moved
# (never pressed: a press would drop or throw it) to the corners, the edges, across the split and the guard lines
CARRY_ICONS = (0x27, 0x05, 0x31, 0x4C)          # a potion, a sword, a quiver's arrow, a ring: their colours vary
CARRY_POINTS = [(0, 0), (3, 5), (160, 60), (177, 100), (200, 114), (101, 117), (60, 121), (250, 124), (319, 120),
                (310, 190), (315, 199), (7, 199), (319, 0)]


def carry_save(base: bytes, icon: int) -> bytes:
    """the fixture save with a new item (a copy of item 356, icon `icon`) carried on the pointer"""
    s = bytearray(base)
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    i = free[0]
    r = bytearray(s[ITEMS + ITEM * 356:ITEMS + ITEM * 357])
    r[2] &= 0x7F
    r[3] = icon
    struct.pack_into("<hhh", r, 6, 0, 0, 0)
    s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
    struct.pack_into("<h", s, 0x5B2 + 6, i)
    return bytes(s)


def carry(out: Path) -> int:
    """for each of CARRY_ICONS, the fixture save with an item of that icon carried, the pointer moved to each of
    CARRY_POINTS, a shot after each (carry-II-NN.png, carry.json)"""
    from port import playtest
    from port.replay import game_dir
    out.mkdir(parents=True, exist_ok=True)
    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    exe = REPO / "build" / "port" / "eob-port-headless"
    for icon in CARRY_ICONS:
        sp = out / ("carry-%02x.SAV" % icon)
        sp.write_bytes(carry_save(base, icon))
        gd = game_dir(out / ("carry-%02x-game" % icon), sp)
        runs = tour_runs("save carry\nwait 40000\nkey ENTER\nwait 6000\nshot start\n",
                         [("move", x, y) for x, y in CARRY_POINTS])
        res = playtest.play("hostshots-carry-%02x" % icon, runs, exe, {"carry": gd}, {})
        if res.problems or len(res.shots) != len(CARRY_POINTS) + 1:
            print("hostshots: carry %02x: %s" % (icon, "; ".join(res.problems) or "%d shots" % len(res.shots)))
            return 1
        for i, sh in enumerate(res.shots):
            (out / ("carry-%02x-%02d.png" % (icon, i))).write_bytes(sh.read_bytes())
        print("hostshots: carry %02x: %d shots" % (icon, len(res.shots)))
    (out / "carry.json").write_text(json.dumps({"icons": list(CARRY_ICONS), "points": CARRY_POINTS}) + "\n")
    return 0


def camp(out: Path) -> int:
    """the camp menu on the fixture save: a shot after each step of CAMP_TOUR (camp-NN.png, camp.json)"""
    from port import playtest
    from port.replay import game_dir
    out.mkdir(parents=True, exist_ok=True)
    gd = game_dir(out / "camp-game", REPO / "eob" / "EOBDATA.SAV")
    runs = tour_runs("save camp\nwait 40000\nkey ENTER\nwait 6000\nshot start\n", CAMP_TOUR)
    res = playtest.play("hostshots-camp", runs, REPO / "build" / "port" / "eob-port-headless", {"camp": gd}, {})
    if res.problems or len(res.shots) != len(CAMP_TOUR) + 1:
        print("hostshots: camp: %s" % ("; ".join(res.problems) or "%d shots" % len(res.shots)))
        return 1
    for i, sh in enumerate(res.shots):
        (out / ("camp-%02d.png" % i)).write_bytes(sh.read_bytes())
    (out / "camp.json").write_text(json.dumps({"tour": CAMP_TOUR}) + "\n")
    print("hostshots: camp: %d shots in %s" % (len(res.shots), out))
    return 0


def main(argv) -> int:
    from port import playtest
    from port.replay import game_dir
    if argv[1:2] == ["carry"]:
        return carry(Path(argv[2]) if len(argv) > 2 else HERE.parent / "build" / "hostshots")
    if argv[1:2] == ["camp"]:
        return camp(Path(argv[2]) if len(argv) > 2 else HERE.parent / "build" / "hostshots")
    if argv[1:2] == ["info"]:
        return info(Path(argv[2]) if len(argv) > 2 else HERE.parent / "build" / "hostshots")
    if argv[1:2] == ["inventory"]:
        return inventory(Path(argv[2]) if len(argv) > 2 else HERE.parent / "build" / "hostshots")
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
