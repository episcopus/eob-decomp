#!/usr/bin/env python3
"""n1check.py: MAME's snapshots of step N1 against the baker's screens (scripts/n1.sh check).

  n1check.py SHOTS_DIR

SHOTS_DIR/shots.txt (lua/n1.lua) names each snapshot with the party's cell and facing as the program
had them. The expected screen is the baker's: the play screen through the level's palette set, and
the view from the native map of that cell and facing (tools/nbake.py, whose `check` proves that map
draws the model's view, and whose model tools/viewref.py proves against the host port). A snapshot is
640 by 239, the 320 by 200 picture from line 22 with each pixel doubled (ports/coco3/tools/viewcheck.py).
Every pixel of every snapshot must be the expected one. The party's moves are checked as well: each
cell and facing must be what the decomp's rule gives for the key from the one before (a POKE shot
is a cell and facing the harness set, to see the view at places the walk does not reach).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nbake as nb  # noqa: E402
import npal  # noqa: E402
from gime import GAMUT  # noqa: E402
from PIL import Image  # noqa: E402

TOP = 22


def door_key(lv, cell, d):
    """SPACE (src/kern/n1.asm door): the door ahead steps to open, or to closed if open; the party's side of
    the doorway the same"""
    import nslots
    dc, side = nslots.view_cells(cell, d)[13], (d + 2) & 3
    k = lv.side(dc, side)
    if 3 <= k <= 22:
        base = nslots.tables().step_base[k]
        t = base if k == base + 4 else base + 4
        lv.maze[dc * 4 + side] = t
        lv.maze[cell * 4 + d] = t


def expect_move(lv, cell, d, key):
    """the party after a key (src/kern/n1.asm's act, which is the PC's MoveForward and the others over StepIfOpen):
    the level, the cell, the facing"""
    if key == "SPACE":
        door_key(lv, cell, d)
        return lv.n, cell, d
    if key in ("N", "P"):
        n = lv.n % 12 + 1 if key == "N" else (lv.n + 10) % 12 + 1
        c, dd = nb.start_cell(nb.Level(n))
        return n, c, dd
    return (lv.n,) + _move(lv, cell, d, key)


def _move(lv, cell, d, key):
    if key == "F1":
        return cell, (d + 3) & 3
    if key == "F2":
        return cell, (d + 1) & 3
    h = (d + {"UP": 0, "DOWN": 2, "LEFT": 3, "RIGHT": 1}[key]) & 3
    t = (cell + nb.DIR_CELL_OFFSET[h]) & 0x3FF
    if lv.flags[lv.side(t, (h + 2) & 3)] & 1:
        return t, d
    return cell, d


def main(argv) -> int:
    shots = Path(argv[1])
    play = nb.playfield_page()
    levels = {}
    bad = moves = 0
    rows = [ln.split() for ln in (shots / "shots.txt").read_text().splitlines() if ln.strip()]
    if not rows:
        print("n1check: no snapshots")
        return 1
    prev = None
    mazes = {}
    monsters = {}
    screens = {}
    for row in rows:
        name, cell, d, n = row[:4]
        cell, d, n = int(cell), int(d), int(n)
        if n not in levels:
            levels[n] = nb.Baked(n, play)
            mazes[n] = bytes(levels[n].lv.maze)
            monsters[n] = list(levels[n].decor.mons.recs)
        b = levels[n]
        if prev is not None and prev[0] != n:
            b.lv.maze[:] = mazes[n]           # a level's pack read again: its maze and monsters as the file has them
            b.decor.mons.recs = list(monsters[n])
        for e in row[4:]:
            if e.startswith("M="):            # a MONS shot: the harness set the level's monsters
                b.decor.mons.recs = from_engine(bytes.fromhex(e[2:]))
                continue
            dc, ds, k = (int(v) for v in e.split(":"))   # a DOOR shot: the harness set a wall type in the maze
            b.lv.maze[dc * 4 + ds] = k
        lv, top, bottom = b.lv, b.top, b.bottom
        if prev is not None and not name.endswith(("POKE.png", "DOOR.png", "MONS.png")):
            key = name.split("-", 1)[1][:-4]
            want = expect_move(levels[prev[0]].lv, prev[1], prev[2], key)
            if want != (n, cell, d):
                moves += 1
                print("n1check: %s: the party is on level %d at %d facing %d, the rule says %d, %d, %d"
                      % (name, n, cell, d, *want))
        prev = (n, cell, d)
        if (n, d) not in screens:            # the play screen with the compass of the facing (DrawCompass)
            screens[n, d] = npal.convert_play(nb.with_compass(play, d), lv.cols, b.top, b.bottom, b.view)
        g = bytearray(screens[n, d])
        v = b.native_gime(cell, d)
        for y in range(120):
            g[y * 160:y * 160 + 88] = v[y * 88:(y + 1) * 88]
        px = Image.open(shots / name).convert("RGB").load()
        diff = 0
        for y in range(200):
            for x in range(320):
                b = g[y * 160 + x // 2]
                want = GAMUT[npal.band(y, top, bottom)[(b >> 4) if x % 2 == 0 else (b & 15)]]
                if px[2 * x, TOP + y] != want:
                    diff += 1
        bad += diff != 0
        print("n1check: %-14s level %2d cell %4d (x %2d, y %2d) facing %d: %s" % (
            name, n, cell, cell & 31, cell >> 5, d, "the same" if diff == 0 else "%d pixels differ" % diff))
    print("n1check: %d snapshots, %d differ from the baker's screen, %d moves off the rule" % (len(rows), bad, moves))
    return 1 if bad or moves else 0


def door_spec(n):
    """a place on level n with a door straight ahead (view slot 13's front side), and its family's five
    states, for lua/n1.lua's N1_DOORS: level:cell:dir:door cell:door side:k1,k2,..."""
    import nslots
    lv = nb.Level(n)
    t = nslots.tables()
    for cell in nb.sample_cells(lv, 400):
        for d in range(4):
            dc = nslots.view_cells(cell, d)[13]
            side = (d + 2) & 3
            k = lv.side(dc, side)
            if k < len(lv.flags) and lv.flags[k] & 8 and 3 <= k <= 22:
                base = t.step_base[k]
                return "%d:%d:%d:%d:%d:%s" % (n, cell, d, dc, side, ",".join(str(base + i) for i in (1, 2, 3, 4, 0)))
    return None


def engine_mons(recs) -> bytes:
    """struct Monster records in L_MONS's form (tools/nbake.py level_image): 10 bytes each"""
    return b"".join(bytes([r[0], r[7]]) + r[2:4][::-1] + bytes([r[4], r[5], r[6], r[10], r[0x17], 0]) for r in recs)


def from_engine(b: bytes):
    out = []
    for i in range(30):
        e = b[10 * i:10 * i + 10]
        r = bytearray(28)
        r[0], r[7], r[2], r[3], r[4], r[5], r[6], r[10], r[0x17] = e[0], e[1], e[3], e[2], e[4], e[5], e[6], e[7], e[8]
        out.append(bytes(r))
    return out


def mon_specs():
    """tools/hostshots.py's scenes for lua/n1.lua's N1_MONS: cell:dir:L_MONS's 300 bytes in hex"""
    import hostshots
    base = (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes()
    out = []
    for name, sc in hostshots.SCENES.items():
        _, recs = hostshots.make_save(base, sc)
        out.append("%d:%d:%s" % (sc[0], sc[1], engine_mons(recs).hex()))
    return " ".join(out)


def pokes(lv, k=40):
    """`k` (cell, facing) pairs spread over the level's floor, for lua/n1.lua's N1_POKES"""
    cells = nb.sample_cells(lv, k)
    return " ".join("%d:%d" % (c, i % 4) for i, c in enumerate(cells))


if __name__ == "__main__":
    if sys.argv[1:2] == ["pokes"]:
        print(pokes(nb.Level(1), int(sys.argv[2])))
        sys.exit(0)
    if sys.argv[1:2] == ["mons"]:
        print(mon_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["doors"]:
        print(" ".join(x for x in (door_spec(int(n)) for n in sys.argv[2:]) if x))
        sys.exit(0)
    sys.exit(main(sys.argv))
