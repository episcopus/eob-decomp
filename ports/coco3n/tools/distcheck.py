#!/usr/bin/env python3
"""distcheck.py DIST (scripts/dist.sh): what is given out holds no saved game, no harness and no ROM.

The private saved game (eob/EOBDATA.SAV, the build's fixture) is looked for in every file: as the PC's file, as the
CoCo's SAVE.DAT and as its LEVELS.TMP, in runs of 48 bytes that are not one byte repeated and are nowhere in the new
game's state (tools/nsave.py new) nor the PC's game files. Then each card image's directory: SAVE.DAT, TESTS.BIN not
there, LEVELS.TMP and SAVELV.DAT all zeros; the 35-track disk's two files (tools/sdcimg.py check); no CoCo ROM.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import card  # noqa: E402
import nsave  # noqa: E402
import sdcimg  # noqa: E402

REPO = HERE.parents[2]
RUN = 48


def runs(b: bytes):
    for i in range(0, len(b) - RUN + 1, RUN):
        r = b[i:i + RUN]
        if len(set(r)) > 8:
            yield i, r


def main(argv) -> int:
    d = Path(argv[1])
    if not (REPO / "eob" / "EOBDATA.SAV").is_file():          # (a clone with no saved game: none to leak)
        print("distcheck: no saved game in eob/, so none to look for")
        pc = bytes(0x10000)
    else:
        pc = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    native = bytes(nsave.swap(nsave.state(pc)))
    mons = nsave.monsters(pc)
    cmdout = HERE.parent / "build" / "dist-work"
    cmdout.mkdir(parents=True, exist_ok=True)
    nsave.main(["nsave.py", "levels", str(REPO / "eob" / "EOBDATA.SAV"), str(cmdout / "LEVELS.TMP")])
    nsave.main(["nsave.py", "new", str(cmdout / "NEW.DAT")])
    lev, new = (cmdout / "LEVELS.TMP").read_bytes(), (cmdout / "NEW.DAT").read_bytes()
    game = b"".join(f.read_bytes() for f in sorted((REPO / "eob").iterdir())
                    if f.is_file() and f.name.upper() not in ("EOBDATA.SAV", "LEVELS.TMP"))
    own = new + game
    files = [f for f in sorted(d.rglob("*")) if f.is_file()]
    # the characters and the header: names, scores, places; wherever they fall in a file. The items' block is left out
    # where a run of it is the new game's (the items nobody has moved)
    marks = [("the saved game", n, i, r) for n, b in (("PC", pc), ("native", native), ("monsters", mons))
             for i, r in runs(b) if r not in own]
    names = [pc[243 * k + 2:243 * k + 13].split(b"\0")[0] for k in range(6)]
    faults = []
    for f in files:
        b = f.read_bytes()
        for what, n, i, r in marks:
            if r in b:
                faults.append("%s holds %s (%s +%d)" % (f.name, what, n, i))
                break
        for n in names:
            if len(n) >= 4 and n in b:
                faults.append("%s holds the name of a party member of the saved game" % f.name)
                break
        if f.name.lower().endswith((".rom", ".zip", ".sav")):
            faults.append("%s is in the folders" % f.name)
        c = b[sdcimg.DISK:] if f.suffix == ".DSK" else b if f.suffix == ".IMG" else None
        if c is None:
            continue
        if f.suffix == ".DSK":
            sdcimg.check(b)
        for e in card.entries(c):
            body = c[e["start"] * 512:(e["start"] + e["cap"]) * 512]
            if e["name"] in ("SAVE.DAT", "TESTS.BIN") and (e["there"] or any(body)):
                faults.append("%s: %s is there" % (f.name, e["name"]))
            if e["name"] in ("LEVELS.TMP", "SAVELV.DAT") and any(body):
                faults.append("%s: %s is not blank" % (f.name, e["name"]))
    for x in faults:
        print("distcheck: " + x, file=sys.stderr)
    print("distcheck: %d files, %d marks of the saved game looked for, %d faults" % (len(files), len(marks), len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
