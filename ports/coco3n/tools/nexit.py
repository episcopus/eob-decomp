#!/usr/bin/env python3
"""nexit.py: N7's exit test (step N7e, docs/PLAN.md 4.7): a saved game made by the PC loads on the CoCo and plays the
same, and the CoCo's saved game goes back to the PC's format and loads in the PC's game. The PC is the original
EOB.EXE in the oracle (tools/oracle, playbook 25), not the port.

  nexit.py pc IN.SAV DIR [--keys "K ..."]
        the original loads IN.SAV (LOAD GAME IN PROGRESS), presses the keys (the CoCo's names: UP DOWN LEFT RIGHT,
        F1 and F2 the turns, which the PC has on 7 and 9 of the keypad), then Camp, Game Options, Save Game, Yes:
        DIR/EOBDATA.SAV is the save it wrote, DIR/loaded.png the screen after the load, DIR/walk-NN.png after each
        key, DIR/saved.png at the end. For the 300 ticks after the load's key the PC's memory is read at each tick
        (its data segment, DGROUP 312Eh): DIR/pc.json "held" is the first tick at which it holds IN.SAV's state, every
        byte of the characters (but the pictures' far pointers, +33h, which the PC sets as it reads them), the header,
        the items, the options, the spell items' types and the level's walls (gMaze's four bytes a cell) and monsters
  nexit.py start IN.SAV LEVEL OUT.SAV
        IN.SAV's party at LEVEL's start (`start_save`): the first PC run's input for a leg on another level
  nexit.py check DIR
        the test, from the files scripts/n1.sh check leaves in DIR (build/n1/exit): for each leg (DIR/one: the
        fixture on level 1; DIR/four: the fixture's party at level 4's start, which the PC loads, walks and saves):
          a/EOBDATA.SAV  the PC's save P: the leg's input loaded, the first walk (W1), saved
          b/EOBDATA.SAV  the PC's save after P loaded, the second walk (W2), saved: what the PC does with P
          C2.SAV         the CoCo's save after P loaded from its title, W2 (lua/n1.lua N1_EXIT), saved, exported
                         from the card (tools/nsave.py export)
          c/EOBDATA.SAV  the PC's save after C2 loaded and saved at once
        and DIR/M.SAV, DIR/m/: the main session's save (scripts/n1.sh check's card read back), exported; the PC's
        after it loaded M.SAV and saved at once
        The PC's memory holds each save it loads, every byte (`pc`'s "held"); C2 is b but for the level's monsters,
        which move with each machine's clock; c is C2 but for what the first pass after a load does (`first_pass`)
        and the monsters (the level the party is on packed again by the PC's own encoder, the same stream); c's
        screen after the load is b's after the walk (the same place, party and view, read by the PC from the CoCo's
        save); m is M as c is C2.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import nsave  # noqa: E402

PC_KEYS = {"F1": "HOME", "F2": "PGUP"}          # the PC's turns: 7 and 9 of the keypad (KP7, KP9)
# the PC's camp (the Camp button, then Game Options, Save Game, Yes: tests/playtest/save-reload.play's places)
CAMP = ((300, 185), (60, 112), (60, 44), (30, 63))
DGROUP, WATCH = 0x312E, 300
# the state's places in DGROUP (src/EOV3.C SaveGame's): gChars, the header, gItems, gTunesOn, gSoundOn, gBarGraphsOn,
# the spell items' types; gMonsters (ds:8A82), gMaze (ds:B894, nine bytes a cell)
AT = {"chars": 0xF580, "hdr": 0xFBC8, "items": 0x8DD0, "spells": 0xAD20}
OPTIONS = (0x80E8, 0x80E6, 0xF43C)
MONS_AT, MAZE_AT = 0x8A82, 0xB894
FOOD = 0x23                                     # a character's food (+23h), which the clock takes


def held(m, sav: bytes) -> bool:
    """the PC's memory holds the saved game's state (`pc`'s "held")"""
    sys.path.insert(0, str(ROOT / "tools" / "re"))
    import wwfmt
    blocks = {name: (o, n) for name, o, n in nsave.PC_BLOCKS}
    for name, a in AT.items():
        o, n = blocks[name]
        got, want = bytearray(m.read(DGROUP, a, n)), bytearray(sav[o:o + n])
        if name == "chars":
            for c in range(nsave.NCHAR):
                got[nsave.CHAR * c + 0x33:nsave.CHAR * c + 0x37] = want[nsave.CHAR * c + 0x33:nsave.CHAR * c + 0x37]
        if got != want:
            return False
    o = blocks["options"][0]
    if bytes(m.read(DGROUP, a, 1)[0] for a in OPTIONS) != sav[o:o + 3]:
        return False
    level = struct.unpack_from("<h", sav, 0x5B2)[0]
    slot = 0x214A + (level - 1) * nsave.LSTATE
    maze = m.read(DGROUP, MAZE_AT, 9 * 1024)
    if bytes(maze[i * 9 + j] for i in range(1024) for j in range(4)) != wwfmt.lcw(sav[slot:slot + nsave.PACKED], 4096):
        return False
    return bytes(m.read(DGROUP, MONS_AT, nsave.MON * nsave.NMON)) == sav[slot + nsave.PACKED:slot + nsave.PACKED +
                                                                           nsave.MON * nsave.NMON]


def pc_run(save: Path, out: Path, keys: list[str]) -> dict:
    sys.path.insert(0, str(ROOT / "tools"))
    from oracle.run import build_machine, use_save, shot
    from oracle.input import Script

    out.mkdir(parents=True, exist_ok=True)
    for p in out.glob("*.png"):
        p.unlink()
    lines = ["wait 600", "key ENTER"] + ["wait 1\ndigest w%d" % i for i in range(WATCH)] + ["wait 200", "shot loaded"]
    for i, k in enumerate(keys):
        lines += ["key %s" % PC_KEYS.get(k, k), "wait 40", "shot walk-%02d" % (i + 1)]
    for i, (x, y) in enumerate(CAMP):
        lines += ["click %d %d" % (x, y), "wait %d" % (150 if i == len(CAMP) - 1 else 60)]
    lines += ["shot saved", "quit"]
    m = build_machine(mouse=True)
    use_save(m, save)
    sc = Script("\n".join(lines) + "\n")
    sav = save.read_bytes()
    first = []

    def checkpoint(mach, kind, name):
        if kind == "shot":
            shot(mach, out / (name + ".png"))
        elif not first and held(mach, sav):
            first.append(int(name[1:]) + 1)
    sc.on_checkpoint = checkpoint
    m.keys = sc
    stop = m.run(400_000_000)
    f = m.vfs.layer.get(m.vfs.mount + "\\EOBDATA.SAV")
    if f is None or not sc.done():
        raise SystemExit("nexit: the PC's run did not save (%s)" % stop)
    (out / "EOBDATA.SAV").write_bytes(bytes(f))
    info = {"save": str(save), "keys": keys, "stop": stop, "instructions": m.insns, "held": first[0] if first else None}
    (out / "pc.json").write_text(json.dumps(info, indent=1))
    return info


def place(sav: bytes) -> tuple:
    return struct.unpack_from("<hhh", sav, 0x5B2)


def moving(sav: bytes, like: bytes) -> bytes:
    """sav with the monsters of the level the party is on taken from `like`: they move with each machine's clock from
    its first pass (the PC's in ticks of 18.2 a second, the CoCo's in its frames), so two machines' saves differ there"""
    out = bytearray(sav)
    at = 0x214A + (place(sav)[0] - 1) * nsave.LSTATE + nsave.PACKED
    out[at:at + nsave.MON * nsave.NMON] = like[at:at + nsave.MON * nsave.NMON]
    return bytes(out)


def moved(a: bytes, b: bytes) -> int:
    at = 0x214A + (place(a)[0] - 1) * nsave.LSTATE + nsave.PACKED
    return sum(a[at + nsave.MON * i:at + nsave.MON * (i + 1)] != b[at + nsave.MON * i:at + nsave.MON * (i + 1)]
               for i in range(nsave.NMON))


def first_pass(before: bytes, after: bytes) -> tuple[bytes, list[str]]:
    """`after`, a save made at once after `before` was loaded, with what the first pass after a load does (the PC's
    EnterMapScreen; the CoCo's r_enter, the clock at 1) put back from `before`, and what that was: each member's food's
    point (+23h, one less), the timers due at the load (a countdown at 1: AgeCharTimers' "due"), which the pass runs
    and ends (the timers +ADh, their kinds +D5h, the hands' busy bits +1Eh), and the pictures' far pointers (+33h, the
    PC's memory's, set as it reads them); anything else is left to differ"""
    out, what = bytearray(after), []
    for c in range(nsave.NCHAR):
        r = nsave.CHAR * c
        out[r + 0x33:r + 0x37] = before[r + 0x33:r + 0x37]
        if not before[r + 1]:
            continue
        if after[r + FOOD] == before[r + FOOD] - 1:
            out[r + FOOD] = before[r + FOOD]
            what.append("member %d's food %d" % (c, after[r + FOOD]))
        due = [k for k in range(10) if struct.unpack_from("<I", before, r + 0xAD + 4 * k)[0] == 1]
        if due:
            out[r + 0xAD:r + 0xDF] = before[r + 0xAD:r + 0xDF]
            out[r + 0x1E] = before[r + 0x1E]
            what.append("member %d's timer%s %s due" % (c, "s" if len(due) > 1 else "", ",".join(map(str, due))))
    return bytes(out), what


def view(png: Path) -> list:
    from PIL import Image
    im = Image.open(png).convert("RGB")
    return [im.getpixel((x, y)) for y in range(200) for x in range(320) if not (y >= 176 and x < 288)]


def check(d: Path) -> int:
    """every leg (a directory with C2.SAV), then the main session's save"""
    rc = 0
    for leg in sorted(x.parent for x in d.glob("*/C2.SAV")):
        print("nexit: %s" % leg.name)
        rc |= check_leg(leg)
    if (d / "M.SAV").exists():
        rc |= check_main(d)
    return rc


def check_leg(d: Path) -> int:
    rc = 0

    def verdict(ok: bool, what: str, diff=()):
        nonlocal rc
        print("nexit: %s %s%s" % ("ok:" if ok else "FAILS:", what, "" if ok or not diff else ": " + "; ".join(diff)))
        if not ok:
            rc = 1

    def run(sub):
        return json.loads((d / sub / "pc.json").read_text())

    p, b, c2, c = ((d / f).read_bytes() for f in ("a/EOBDATA.SAV", "b/EOBDATA.SAV", "C2.SAV", "c/EOBDATA.SAV"))
    print("nexit: P, the PC's save after W1: level %d cell %d facing %d; after W2 the PC was at %d %d %d, the CoCo at "
          "%d %d %d" % (place(p) + place(b) + place(c2)))
    verdict(place(p) != place(b), "W2 moved the PC's party")
    held_b = run("b")["held"]
    verdict(held_b is not None, "the PC's memory held P's state %s ticks after the load's key" % held_b)
    diff = nsave.same_save(b, moving(c2, b))
    verdict(not diff, "the CoCo, P loaded from its title and W2 walked, saved what the PC saved, every byte but the "
            "level's monsters (each machine's clock moves them: the PC moved %d, the CoCo %d)" % (moved(p, b),
                                                                                                  moved(p, c2)), diff)
    held_c = run("c")["held"]
    verdict(held_c is not None, "the PC loaded the CoCo's save: its memory held that state %s ticks after the load's "
            "key" % held_c)
    back, what = first_pass(c2, moving(c, c2))
    diff = nsave.same_save(c2, back)
    verdict(not diff, "and saved it again, every byte the same but the first pass's (%s) and the monsters' (%d moved)"
            % ("; ".join(what) or "none", moved(c2, c)), diff)
    k = len(sorted((d / "b").glob("walk-*.png")))
    va, vb = view(d / "b" / ("walk-%02d.png" % k)), view(d / "c" / "loaded.png")
    n = sum(x != y for x, y in zip(va, vb))
    verdict(n == 0, "the PC's screen after loading the CoCo's save is its own after W2 (the message window apart): "
            "%d pixels differ" % n)
    if (d / "M.SAV").exists():
        mm, m2 = (d / "M.SAV").read_bytes(), (d / "m" / "EOBDATA.SAV").read_bytes()
        saved = struct.unpack_from("<H", mm, 0x5B2 + 8)[0]
        held_m = run("m")["held"]
        verdict(held_m is not None, "the main session's save (level %d, levels %s saved): the PC's memory held it %s "
                "ticks after the load's key" % (place(mm)[0], ",".join(str(i + 1) for i in range(12) if saved >> i & 1),
                                                held_m))
        back, what = first_pass(mm, moving(m2, mm))
        diff = nsave.same_save(mm, back)
        verdict(not diff, "and the PC saved it again, every byte the same but the first pass's (%s) and the monsters' "
                "(%d moved)" % ("; ".join(what) or "none", moved(mm, m2)), diff)
    return rc


def check_main(d: Path) -> int:
    rc = 0

    def verdict(ok: bool, what: str, diff=()):
        nonlocal rc
        print("nexit: %s %s%s" % ("ok:" if ok else "FAILS:", what, "" if ok or not diff else ": " + "; ".join(diff)))
        if not ok:
            rc = 1

    def run(sub):
        return json.loads((d / sub / "pc.json").read_text())

    mm, m2 = (d / "M.SAV").read_bytes(), (d / "m" / "EOBDATA.SAV").read_bytes()
    saved = struct.unpack_from("<H", mm, 0x5B2 + 8)[0]
    held_m = run("m")["held"]
    print("nexit: the main session's save")
    verdict(held_m is not None, "the main session's save (level %d, levels %s saved): the PC's memory held it %s ticks "
            "after the load's key" % (place(mm)[0], ",".join(str(i + 1) for i in range(12) if saved >> i & 1), held_m))
    back, what = first_pass(mm, moving(m2, mm))
    diff = nsave.same_save(mm, back)
    verdict(not diff, "and the PC saved it again, every byte the same but the first pass's (%s) and the monsters' (%d "
            "moved)" % ("; ".join(what) or "none", moved(mm, m2)), diff)
    return rc


def start_save(sav: bytes, level: int) -> bytes:
    """(`start`) the save's party at `level`'s start (the level's L_INFO cell and facing, as the stairs' scripts would
    leave it there), the level not yet visited: the input of a PC run that makes a save on that level"""
    import nbake as nb
    cell, d = nb.start_cell(nb.Level(level))
    out = bytearray(sav)
    struct.pack_into("<hhh", out, 0x5B2, level, cell, d)
    saved = struct.unpack_from("<H", out, 0x5B2 + 8)[0] & ~(1 << (level - 1))
    struct.pack_into("<H", out, 0x5B2 + 8, saved)
    return bytes(out)


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    a = sub.add_parser("pc")
    a.add_argument("save")
    a.add_argument("out")
    a.add_argument("--keys", default="")
    a = sub.add_parser("check")
    a.add_argument("dir")
    a = sub.add_parser("start")
    a.add_argument("save")
    a.add_argument("level", type=int)
    a.add_argument("out")
    a = ap.parse_args(argv[1:])
    if a.what == "start":
        Path(a.out).write_bytes(start_save(Path(a.save).read_bytes(), a.level))
        return 0
    if a.what == "pc":
        info = pc_run(Path(a.save).resolve(), Path(a.out), a.keys.split())
        print("nexit: the PC loaded %s, %d keys, saved (%d instructions)" % (Path(a.save).name, len(info["keys"]),
                                                                            info["instructions"]))
        return 0
    return check(Path(a.dir))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
