#!/usr/bin/env python3
"""manual.py: the copy protection is skipped (no-manual-check.patch): the stairs of levels 1 and 6, on both builds.

  manual.py [--ref ref] [--game game] [--shots]

The saved game with the party one step before the stairs down; the step, then ENTERs and a turn. The game build must be
on the next level with the first level's flag 31 (the stairs taken) set; the reference must still be on the first
level, its panel waiting for the word. The two cannot go through func.py: here they differ on purpose.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tandybox as T  # noqa: E402

SAVE = T.ROOT / "tests/sessions/fixtures/EOBDATA.SAV"
PLACES = [(1, 753, 1), (6, 642, 3)]        # level, cell, facing: the cell before the stairs down (tools/maps/level.py)
LEVEL, LEVEL_FLAGS = 0xFBC8, 0xFBD4        # gCurLevel, gLevelFlags[13] (whitepaper 5.11.1)
KEYS = """idle
key ENTER
idle
shot before
key UP
wait 300
shot after
key ENTER
wait 30
key ENTER
wait 30
key ENTER
wait 30
shot end
quit
"""


def play(build: str, place: tuple[int, int, int], shots: bool) -> tuple[int, int]:
    out = T.builds_dir() / "manual"
    out.mkdir(parents=True, exist_ok=True)
    d = bytearray(SAVE.read_bytes())
    struct.pack_into("<3H", d, 1458, *place)
    save = out / ("L%d.SAV" % place[0])
    save.write_bytes(d)
    m = T.TandyMachine(T.get_build(build), save=save)                   # the cycle clock: the program clock has no
    # time pass in the wait of level 7's first panel (the drow patrol), where the reference stalls too
    s = T.Session(KEYS, m)
    if shots:
        s.shots = out / ("%s-%d" % (build, place[0]))
        s.shots.mkdir(exist_ok=True)
    s.attach()
    why = m.run_clocked(int(600 * T.CLOCK))
    if why != "quit":
        sys.exit("manual: %s, level %d: the run ended by %s, not by its script" % (build, place[0], why))
    ds = m.dgroup() * 16
    flags = struct.unpack("<I", bytes(m.uc.mem_read(ds + LEVEL_FLAGS + 4 * place[0], 4)))[0]
    return struct.unpack("<H", bytes(m.uc.mem_read(ds + LEVEL, 2)))[0], flags >> 31


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="ref")
    ap.add_argument("--game", default="game")
    ap.add_argument("--shots", action="store_true", help="screenshots in build/manual")
    a = ap.parse_args(argv)
    bad = 0
    for place in PLACES:
        for build, want in ((a.ref, (place[0], 0)), (a.game, (place[0] + 1, 1))):
            got = play(build, place, a.shots)
            ok = got == want
            bad += not ok
            print("level %d's stairs, %-5s level %d, flag 31 %s: %s" % (place[0], build + ":", got[0], "set" if got[1] else "clear",
                  "ok" if ok else "WRONG, expected level %d, flag %d" % want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
