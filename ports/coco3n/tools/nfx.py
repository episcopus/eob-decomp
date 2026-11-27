#!/usr/bin/env python3
"""nfx.py: the effects' proofs (step N5h, docs/PLAN.md 4.5): what the PC draws for the things in flight, the bursts,
the flashes and the flames, against the models the native drawing follows (tools/nslots.py flight_draws, ...).

  nfx.py shots      play the scenes on the host port (the decomp's own build, `make port`), a shot every 50 ms
                    after each throw or cast, each with the game's whole memory (port/live.c TC_PLAY_DUMP), into
                    build/nfx/<scene>/
  nfx.py flights    each shot whose view is drawn from the state it shows (gViewDirty 0) and has a thing in flight in
                    view: the pixels the model of DrawSlotProjectiles draws, against the shot's (Level A)

The scenes are level D's (tools/nlevd.py): "fly-throw" is "melee" (a dagger thrown, an arrow shot, a rock slung);
"fly-spells-N" are its spell scenes with the missile spells' scrolls in member 3's hands (Magic Missile, Melf's Acid
Arrow, Fireball, Flame Arrow, Lightning Bolt, Ice Storm); "fly-far-N" the same with no monster on the level, and
"fly-side-*" a missile or a rock seen from either side. Nothing is committed: the saves and shots stay in build/.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools"))
OUT = ROOT / "build" / "nfx"
EXE = REPO / "build" / "port" / "eob-port-headless"
SHOT, DAC = 64000, 768
STEP, SPAN = 50, 2500                  # a shot every 50 ms for 2.5 s after each throw or cast
# the decomp's globals (re/globals.toml)
G_CELL, G_DIR, G_LEVEL, G_DIRTY, G_FLIGHTS, G_ITEMS = 0xFBCA, 0xFBCC, 0xFBC8, 0xDF4C, 0xDD2C, 0x8DD0
MISSILES = ((4, 10), (13, 14), (18, 21))   # Magic Missile, Melf's Acid Arrow; Fireball, Flame Arrow; Lightning Bolt, Ice Storm


def scenes():
    """(name, save, the clicks after the start)"""
    import nlevd

    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    shots = lambda tag: "".join("wait %d\nshot %s-%04d\n" % (STEP, tag, t) for t in range(STEP, SPAN + 1, STEP))  # noqa: E731
    rc = lambda who, hand: "rclick %d %d\n" % nlevd.HANDS[who][hand]      # noqa: E731
    turn = lambda tag, keys: "wait 100\n" + "".join("key %s\n" % k for k in keys) + shots(tag)  # noqa: E731
    out = [("fly-throw", nlevd.melee_save(base),
            rc(2, 1) + shots("dagger") + rc(0, 0) + shots("arrow") + rc(2, 0) + shots("rock"))]
    for k, (a, b) in enumerate(MISSILES):
        hands = [(3, 0, 70, a, a), (3, 1, 70, b, b)]
        out.append(("fly-spells-%d" % k, nlevd.spells_save(base, hands),
                    rc(3, 0) + shots("s%02d" % a) + rc(3, 1) + shots("s%02d" % b)))
    # with no monster on the level, so that each flies on: the missiles seen from behind
    for k, (a, b) in enumerate(MISSILES):
        hands = [(3, 0, 70, a, a), (3, 1, 70, b, b)]
        out.append(("fly-far-%d" % k, empty(nlevd.spells_save(base, hands)), "wait 3000\n" + rc(3, 0) + shots("s%02d" % a)))
    # and from either side: the party at cell 869 facing east (a corridor with openings north and south), the missile
    # or the rock launched, then at once a step aside (KP4 north, KP6 south) and a turn back toward its path (KP9,
    # KP7; the script's waits rewound, as a flight outruns keys 400 ms apart): it flies to the party's left or right
    # (an item's floor picture then, flipped when it flies to the right)
    for side, keys in (("l", ["KP4", "KP9"]), ("r", ["KP6", "KP7"])):
        for tag, hands, who in (("s04", [(3, 0, 70, 4, 4)], (3, 0)), ("s13", [(3, 0, 70, 13, 13)], (3, 0)),
                                ("rock", [], (2, 0))):
            save = bytearray(empty(nlevd.spells_save(base, hands)))
            struct.pack_into("<hhh", save, 0x5B2, 1, 869, 1)
            out.append(("fly-side-%s-%s" % (side, tag), bytes(save),
                        "wait 3000\n" + rc(*who) + "wait -200\nkey %s\nwait -250\nkey %s\nwait -350\n" % tuple(keys)
                        + shots(tag)))
    return out


def empty(save: bytes) -> bytes:
    """a save with no monster on level 1 (its level state's 30 records, whitepaper 5.11.1)"""
    s = bytearray(save)
    s[0x214A + 0x4B0:0x214A + 0x4B0 + 28 * 30] = bytes(28 * 30)
    return bytes(s)


def cmd_shots() -> int:
    import os
    from port import playtest, replay
    import concurrent.futures as cf

    if not EXE.exists():
        raise SystemExit("nfx: no %s (make port)" % EXE)
    saves = OUT / "saves"
    saves.mkdir(parents=True, exist_ok=True)
    start = "wait 40000\nkey ENTER\nwait 6000\n"
    jobs, dirs = [], {}
    for name, save, clicks in scenes():
        sp = saves / (name + ".SAV")
        sp.write_bytes(save)
        dirs[name] = replay.game_dir(OUT / ("game-" + name), sp)
        jobs.append((name, playtest.parse("save %s\n" % name + start + clicks)))
    os.environ["TC_PLAY_DUMP"] = "1"
    keep = {}

    def one(name, runs):
        r = runs[0]
        where = OUT / name
        where.mkdir(parents=True, exist_ok=True)
        err, rc, made = playtest.run_program(EXE, dirs[r.save], where, r, where, "", {})
        return name, rc, made

    with cf.ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        for name, rc, made in pool.map(lambda j: one(*j), jobs):
            n = sum(1 for p, _ in made if p.exists())
            keep[name] = n
            print("nfx: %-14s %d shots%s" % (name, n, "" if rc == 0 else " (the run ended %s)" % rc), flush=True)
    return 0 if all(keep.values()) else 1


class Dump:
    """a shot and the memory beside it: the screen (VGA indices), the DAC, DGROUP found by its constant strings"""

    def __init__(self, path: Path):
        import nslots
        raw = path.read_bytes()
        self.screen, self.mem = raw[:SHOT], raw[SHOT + DAC:]
        dg = nslots.dg()
        key = dg.index(b"Magic Missile")
        at = self.mem.find(dg[key - 64:key + 64])
        if at < 0:
            raise SystemExit("nfx: %s: no DGROUP in the memory" % path)
        self.ds = at - (key - 64)

    def u8(self, off):
        return self.mem[self.ds + off]

    def s16(self, off):
        return struct.unpack_from("<h", self.mem, self.ds + off)[0]

    def bytes(self, off, n):
        return self.mem[self.ds + off:self.ds + off + n]


class LiveItems:
    """the pictures (nslots.Items') and each item's icon as the shot's gItems has it"""

    def __init__(self, items, d: Dump):
        self.pictures = items.pictures
        self.recs = {i: (d.u8(G_ITEMS + 14 * i + 3), 0) for i in range(500)}


def cmd_flights() -> int:
    import nbake as nb
    import nslots

    cache, views, total, bad, shots = {}, {}, 0, 0, 0
    for sdir in sorted(OUT.glob("fly-*")):
        for f in sorted(sdir.glob("*.bin")):
            d = Dump(f)
            if d.u8(G_DIRTY):
                continue
            level, cell, dr = d.s16(G_LEVEL), d.s16(G_CELL), d.s16(G_DIR)
            if level not in cache:
                lv = nb.Level(level)
                cache[level] = (lv, nslots.Items(lv))
            lv, items = cache[level]
            flights = [nslots.Flight(d.bytes(G_FLIGHTS + 18 * i, 18)) for i in range(10)]
            if not any(fl.active for fl in flights):
                continue
            li = LiveItems(items, d)
            t = nslots.tables()
            cells = nslots.view_cells(cell, dr)
            pix = {}
            for slot in t.draw_order:
                left, right = nslots.span(lv, cells, (dr + 2) & 3, slot)
                if right < left:
                    continue
                for p, k, x, y, fl in nslots.flight_draws(lv, flights, li, cells, dr, slot):
                    out = []
                    nslots.draw_shape([0] * (176 * 120), li.pictures[p][k], x & -2, y, (0, 22), fl, out=out)
                    for xx, yy, v in out:
                        pix[(xx, yy)] = v
            shots += 1
            diff = sum(1 for (x, y), v in pix.items() if d.screen[y * 320 + x] != v)
            total += len(pix)
            whole = ""
            if sdir.name.startswith(("fly-far", "fly-side")):    # no monster on the level: the whole view too
                if level not in views:
                    views[level] = (nslots.Decor(lv), nslots.Doors(lv))
                dec, doors = views[level]
                fake = bytearray(0x05F2 + 7000)
                fake[0x05F2:] = d.bytes(G_ITEMS, 7000)
                fl_items = nslots.Items(lv, bytes(fake))
                v = nb.model_view(lv, nb.model_map(lv, cell, dr))
                nslots.model_slots(lv, dec, cell, dr, v, doors=doors, items=fl_items, flights=flights)
                wd = sum(1 for y in range(120) for x in range(176) if d.screen[y * 320 + x] != v[y * 176 + x])
                whole = ", the whole view %s" % ("the shot's" if wd == 0 else "%d pixels differ" % wd)
                diff += wd
            bad += diff != 0
            print("nfx: %-24s cell %4d facing %d: %4d pixels of things in flight, %s%s" % (
                sdir.name + "/" + f.stem, cell, dr, len(pix),
                "the shot's" if diff == 0 or whole else "%d differ" % diff, whole))
    print("nfx: %d shots with things in flight in view, %d of their pixels; %d shots differ from the model"
          % (shots, total, bad))
    return 1 if bad or not shots else 0


def cmd_spec() -> int:
    """lua/n1.lua's N1_FLIGHTS (the CoCo's check, src/rules/fly.c r_ftest): sets of ten things in flight, 8 bytes each
    (active, the view slot of its cell, its quarter, its heading from the party's facing, the item (big-endian), a
    spell's THROWN row, its flags), then the facing (east: the corridor at cell 490), as hex; a set of zeros last. Items from the fixture's records, by picture: the
    four with THROWN rows (3, 15, 18, 20), one of ITEML1's and one of ITEMS1's without; spells every THROWN row, some
    centred (flags bit 6). The slots and quarters cover the view's places where DrawSlotProjectiles draws"""
    import random
    import nslots

    t = nslots.tables()
    save = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    by_kind = {}
    for i in range(1, 500):
        r = save[0x05F2 + 14 * i:0x05F2 + 14 * (i + 1)]
        if struct.unpack_from("<h", r, 6)[0] in (-1, -2):
            continue
        by_kind.setdefault(t.pic_index[r[3]], i)
    kinds = [k for k in (3, 15, 18, 20) if k in by_kind]
    kinds += [next(k for k in sorted(by_kind) if 0 <= k < 14 and t.thrown_shape[k] == -1)]
    kinds += [next(k for k in sorted(by_kind) if 15 < k < 45 and t.thrown_shape[k] == -1)]
    import nbake as nb

    lv = nb.Level(1)
    cells = nslots.view_cells(490, 1)             # (the check's place: level 1, cell 490, facing east, the corridor)
    slots = [s for s in range(18) if any(t.fly_frame[s * 4 + b] >= 0 for b in range(4))
             and nslots.span(lv, cells, 3, s)[1] >= nslots.span(lv, cells, 3, s)[0]]
    rnd = random.Random(0x5E)
    sets = []
    for k in range(6):
        recs = b""
        for i in range(10):
            slot, m06, rel = rnd.choice(slots), rnd.randrange(4), rnd.randrange(4)
            if (k + i) % 2 == 0:
                item = by_kind[kinds[(k * 10 + i) // 2 % len(kinds)]]
                recs += bytes([1, slot, m06, rel]) + struct.pack(">h", item) + bytes([0, 0])
            else:
                row = (k * 5 + i // 2) % 12
                recs += bytes([2, slot, m06, rel, 0, 0, row, 0x40 if (k + i) % 3 == 0 else 0])
        sets.append((recs + b"\x01").hex())
    sets.append((bytes(80) + b"\x02").hex())               # (and the party faces south again, as the check had it)
    print(";".join(sets))
    return 0


def cmd_bspec() -> int:
    """lua/n1.lua's N1_BURSTS (src/rules/fly.c r_btest): bursts on level 1 at cell 490 (where the check is then), the
    party facing east (the corridor), 9 bytes each: a random state, the view slot (one of each row the slot's span
    shows: rows 0 to 3, the farthest to the party's own cell), the missile's mode (gModeRampIndex: each of the three
    colour tables), the pass the harness stops it after, its THROWN row, the facing"""
    import nbake as nb
    import nslots

    lv, t = nb.Level(1), nslots.tables()
    cells = nslots.view_cells(490, 1)
    seen = [s for s in range(18) if s != 15 and nslots.span(lv, cells, 3, s)[1] >= nslots.span(lv, cells, 3, s)[0]]
    out = []
    for k, (row, mode, n) in enumerate(((0, 1, 6), (1, 4, 12), (2, 0, 9), (3, 1, 4), (3, 4, 20), (2, 4, 30))):
        slot = next(s for s in seen if t.slot_row[s] == row)
        out.append((struct.pack(">I", 0x1234567 * (k + 3) & 0xFFFFFFFF) + bytes([slot, mode, n, 6 + k, 1])).hex())
    for k, n in enumerate((3, 30, 60)):                 # Cone of Cold's (slot 0FFh): held, then spreading, then fading
        out.append((struct.pack(">I", 0x7654321 * (k + 5) & 0xFFFFFFFF) + bytes([0xFF, 0, n, 0, 1])).hex())
    print(";".join(out))
    return 0


def burst_screen(b, g: bytearray, cell: int, d: int, slot: int, mode: int, upto: int, row: int, rows: bytes):
    """(step N5h) the screen on view (g: 160 bytes a line, 200 lines, the GIME's) after pass `upto` of AnimateEffect's
    burst as the CoCo draws it (src/rules/burst.c): the mask the hidden screen gets (the view cleared, the slots from the
    row's first place in the draw order, the missile among them: src/rules/rcom.asm k_mask; its other pixels the
    screen's), then the particles from their rows as logged before the first pass (the draw list's low RAM:
    OLIST's 1,500 bytes, then MAP's 900), passes 1 to upto"""
    import nslots

    t = nslots.tables()
    depth = nslots.sbytes(0x55EF, 38)
    ramp = nslots.sbytes(0x55E6, 9)[mode]
    a = (4, 17, 27)[ramp]
    table = depth[a:]
    fxc = b.fxc
    save_fl = getattr(b, "flights", ())
    fl = bytearray(18)
    struct.pack_into(">h", fl, 4, nslots.view_cells(cell, d)[slot])
    fl[0], fl[7], fl[9], fl[10] = 2, d, mode, b.burst_row
    b.flights = [nslots.Flight(bytes(fl), big=True)]
    m = bytearray(g)
    mv = b.native_gime(cell, d, start=depth[row], blank=True)
    for y in range(120):
        m[y * 160:y * 160 + 88] = mv[y * 88:(y + 1) * 88]
    b.flights = save_fl
    raw = rows[:1500] + rows[1500:2400]
    R = [list(struct.unpack_from(">150h", raw, 300 * k)) for k in range(7)]
    r0, r1, r2, r3, r4, r5, r6 = R
    scale = (3, 2, 1, 0)[row]
    bound = (119, 103, 79, 63)[scale]
    if scale:
        scale -= 1
    count = 0x23 if row < 3 else 0x32
    ox, oy = t.posx[slot * 5 + 4] + 0x58, 0x30

    def get(scr, x, y):
        if not (0 <= x < 320 and 0 <= y < 200):
            return 0
        v = scr[y * 160 + (x >> 1)]
        return (v >> 4) if x % 2 == 0 else v & 15

    def put(x, y, c):
        if not (0 <= x < 320 and 0 <= y < 200):
            return
        i = y * 160 + (x >> 1)
        g[i] = (g[i] & 0x0F) | (c << 4) if x % 2 == 0 else (g[i] & 0xF0) | c

    inside = lambda x, y: 0 <= x <= 176 and 0 <= y <= 119      # noqa: E731
    state, n = 2, 0
    while state != 0 and n < upto:
        if state != 2:
            for i in range(count - 1, -1, -1):
                x, y = (r0[i] >> 6 >> scale) + ox, min((r1[i] >> 6 >> scale) + oy, bound)
                if inside(x, y):
                    put(x, y, r4[i])
        state = 0
        for i in range(count):
            r2[i] += -1 if r2[i] > 0 else 1
            r0[i] += r2[i]
            r3[i] += 5
            r1[i] += r3[i]
            r6[i] += r5[i]
            x, y = (r0[i] >> 6 >> scale) + ox, (r1[i] >> 6 >> scale) + oy
            if y >= bound or y < 0:
                r3[i] = -(r3[i] >> 1)
            if x >= 0x114 or x < -100:
                r2[i] = -(r2[i] >> 1)
            y = min(y, bound)
            mask = get(m, x, y)
            r4[i] = get(g, x, y)
            c = table[(r6[i] & 0xFFFF) >> 8]
            if c != 0:
                state = 1
                if mask == 0 and inside(x, y):
                    put(x, y, fxc[c & 15])
            else:
                r5[i] = 0
        n += 1
    return g


def cone_screen(b, g: bytearray, cell: int, d: int, upto: int, rows: bytes):
    """(step N5h) the screen on view after pass `upto` of Cone of Cold's particles as the CoCo draws them (src/kern/fx.asm
    fpart, op 9): the mask the slots from the eighth place of the draw order (CastConeOfCold's DrawViewSlots(7)), the
    particles from their rows as logged before the first pass"""
    import nslots

    table = nslots.swords(0x5737, 8)
    fxc = b.fxc
    save_fl = getattr(b, "flights", ())
    b.flights = ()
    m = bytearray(g)
    mv = b.native_gime(cell, d, start=7, blank=True)
    for y in range(120):
        m[y * 160:y * 160 + 88] = mv[y * 88:(y + 1) * 88]
    b.flights = save_fl
    R = [list(struct.unpack_from(">150h", rows, 300 * k)) for k in range(8)]
    r0, r1, r2, r3, r4, r5, r6, r7 = R

    def get(scr, x, y):
        if not (0 <= x < 320 and 0 <= y < 153):
            return 0
        v = scr[y * 160 + (x >> 1)]
        return (v >> 4) if x % 2 == 0 else v & 15

    def put(x, y, c):
        if not (0 <= x < 320 and 0 <= y < 153):
            return
        i = y * 160 + (x >> 1)
        g[i] = (g[i] & 0x0F) | (c << 4) if x % 2 == 0 else (g[i] & 0xF0) | c

    step, total = 10, 8
    state, n = 2, 0
    while state != 0 and n < upto:
        if state != 2:
            for i in range(149, -1, -1):
                put((r0[i] >> 6) + 0x58, (r1[i] >> 6) + 0x30, r4[i])
        state = 0
        for i in range(150):
            if r7[i] != 0:
                r7[i] -= 1
            else:
                r2[i] += (-step if r2[i] > 0 else -total) if r0[i] > 0 else (step if r2[i] < 0 else total)
                r3[i] += (-step if r3[i] > 0 else -total) if r1[i] > 0 else (step if r3[i] < 0 else total)
                r0[i] += r2[i]
                r1[i] += r3[i]
                r6[i] += r5[i]
            x, y = (r0[i] >> 6) + 0x58, (r1[i] >> 6) + 0x30
            handle = 0 if n < 25 else get(m, x, y)
            r4[i] = get(g, x, y)
            c = table[(r6[i] & 0xFFFF) >> 8]
            if c != 0:
                state = 1
                if handle == 0 and r7[i] == 0:
                    put(x, y, fxc[c & 15])
            else:
                r5[i] = 0
        n += 1
    return g


def cmd_xspec() -> int:
    """lua/n1.lua's N1_FLASHES (src/rules/flash.c r_xtest): what (0 FlashPartyMembers, 1 FlashViewDamage, 2 Burning
    Hands' flames), the member (0FFh the party), the pass the harness stops it after"""
    print(";".join(bytes(v).hex() for v in ((0, 0xFF, 3), (0, 1, 6), (1, 0, 4), (1, 0, 9), (2, 0, 1))))
    return 0


def flash_screen(b, g: bytearray, what: int, who: int, upto: int, mask: int, imode: int):
    """(step N5h) the screen on view as src/rules/flash.c leaves it after pass `upto`: each pass puts back what it covers
    (the screens hold the same), so the screen is the one before with that pass's drawing: FlashPartyMembers' frames
    (DrawFlashFrame) over the members flashed (mask), FlashViewDamage's over the view, or Burning Hands' six flames
    (the cache's picture 50, as the kernel's sprite draw puts it); a frame's pixels through the interface's dither, as
    ushape draws them (npal.picture_slot)"""
    import nbake as nb
    import npal
    import nslots
    import wwfmt

    lv, dg = b.lv, nslots.dg()
    page, _ = wwfmt.unpack(nslots.find("DECORATE.CPS", lv))
    frames = [nslots.Shape(page, x, 0, 2, 0x10) for x in (0x1D, 0x1F, 0x21)]

    def draw(f, x, y):
        sh = frames[f]
        for r in range(sh.h):
            for c in range(sh.w):
                v = sh.px[r * sh.w + c]
                xx, yy = x + c, y + r
                if v is None or not (0 <= xx < 320 and 0 <= yy < 200):
                    continue
                n = npal.picture_slot(lv.cols, b.top, b.bottom, b.view, xx, yy, v)
                i = yy * 160 + (xx >> 1)
                g[i] = (g[i] & 0x0F) | (n << 4) if xx % 2 == 0 else (g[i] & 0xF0) | n

    p = upto - 1
    if what == 0:
        first, last = (0, 5) if who == 0xFF else (who, who)
        for w in range(first, last + 1):
            if not mask >> w & 1:
                continue
            bx = nslots.swords(0x5639, 6)[w] * 8 if imode == 0 else 0xB5
            by = dg[0x5645 + w] if imode == 0 else 3
            for i in range(4):
                f = (dg[0x5621 + p] & dg[0x5629 + i]) >> dg[0x562D + i]
                if f:
                    draw(f - 1, bx + dg[0x5631 + 2 * i] - 8, by + dg[0x5632 + 2 * i])
    elif what == 1:
        word = struct.unpack_from("<I", dg, 0x564B + 4 * p)[0]
        for i in range(16):
            f = (word >> dg[0x56B7 + i]) & 3
            if f:
                draw(f - 1, dg[0x56C7 + i], dg[0x56D7 + i])
    else:
        shapes, xs = nslots.sbytes(0x571B, 6), nslots.swords(0x5721, 6)
        for i in range(6):
            k = shapes[i]
            nb.blit_sprite(g, b.item_sprite(nslots.FLAMES, abs(k) - 1), xs[i], dg[0x572D + i], (0, 40, 0, 152), k < 0,
                           width=160, lines=200)
    return g


def main(argv) -> int:
    cmd = argv[1] if len(argv) > 1 else "flights"
    return {"shots": cmd_shots, "flights": cmd_flights, "spec": cmd_spec, "bspec": cmd_bspec,
            "xspec": cmd_xspec}[cmd]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
