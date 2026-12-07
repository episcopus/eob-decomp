#!/usr/bin/env python3
"""nsave.py: the native save (decision D3; step N5b), the game state of src/rules/state.h as the CoCo keeps it.

The PC's EOBDATA.SAV is six blocks (src/EOV3.C LoadGame, gBlockSizes): the characters, the header, the items,
LEVELS.TMP's image, the three options, the spell items' types. The native state is the same blocks less
LEVELS.TMP, in that order (0x21AD bytes, state.h struct GameState), with every field of two or four bytes in the
6809's order (big-endian); the item types' records (the spell items') stay bytes, as the rules read them. The
CoCo reads SAVE.DAT at boot into the state's pages (src/kern/n1.asm lsave). (Step N5d) After the state, at its
offset 0x21B0 (ST_MONS, src/rules/rules.inc), the 30 monster records of the save's level as LEVELS.TMP's slot of that
level holds them (840 bytes, struct Monster, its words big-endian) when gSavedLevels has the level, else zeros: the
rules take them at the map screen's entry (src/rules/monst.c r_mlevel), as the PC's LoadLevelState does.

  nsave.py import PC.SAV OUT.DAT [--carry ITEM]
                                     the PC's save as the native state (big-endian); with --carry, the header's
                                     carried item (gMouseItem) set to ITEM, so the game starts with it on the pointer
                                     (make n1-play CARRY=, for trying the carried item before the hands take items)
  nsave.py host PC.SAV OUT           the same state in the PC's order (the host build's and level D's)
  nsave.py levels PC.SAV OUT [--host] (step N6c) LEVELS.TMP as the card holds it: twelve slots of ten sectors, each
                                     saved level's walls (4,096 bytes, unpacked from the PC's LCW) then its 840 bytes
                                     of monsters (big-endian; --host: the PC's order, for the host build)
  nsave.py check PC.SAV              the import and its reverse give the PC's blocks back, and the export of
                                     the import (the card's two files) gives the PC's save back
  nsave.py export SAVE.DAT SAVELV.DAT OUT.SAV
                                     (step N7e) the CoCo's saved game (the card's SAVE.DAT and SAVELV.DAT, as Save
                                     Game writes them: src/rules/save.c) as the PC's EOBDATA.SAV: the state's blocks in
                                     the PC's order, and LEVELS.TMP's image with each saved level's walls packed as
                                     PackLevelState (ovl3:0FD1) packs them, by CompressLcw (19FC:0008, `compress_lcw`
                                     below), then its monsters; the rest of each slot zeros (the PC's holds what the
                                     buffer held before: the stream's end, 80h, stops its reader)
  nsave.py lcw SAV_OR_TMP...         (step N7e) every packed level slot in these files (EOBDATA.SAV or LEVELS.TMP,
                                     written by the PC's code) unpacked and packed again by `compress_lcw`: the same
                                     bytes up to the stream's end
  nsave.py new OUT.DAT [--host]      (step N7d3) a new game's state, as the PC has it when RunCharacterPanel (ovl0:28F9)
                                     begins: no members (character creation makes them), the header zero but for
                                     ResetMapScreen's (0ACD:1033) level 1, cell 1EAh, facing north; the items as
                                     LoadItems (ovl2:005E) reads ITEM.DAT (a count, then the records; every other
                                     record's key -1); the options gTunesOn and gSoundOn as EOB.EXE's data has them
                                     (ds:80E8, 80E6) and gBarGraphsOn 1 (StartupAlloc, 07A9:000A); the spell items'
                                     types (ds:AD20: gItemTypes' 33h to 38h, ds:A9F0) as LoadItemTypes (ovl2:0110)
                                     reads ITEMTYPE.DAT; no level saved, so no monsters after it (--host: the PC's
                                     order). The PC's state at GiveStartingEquipment is the same but for the header's
                                     three words, which its ResetMapScreen sets as the game starts (level D checks
                                     it: tools/nlevd.py check)
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

CHAR, NCHAR, ITEM, NITEM = 243, 6, 14, 500
# the PC save's blocks (gBlockSizes, ds:6A8C) and where they are in the file
PC_BLOCKS = (("chars", 0, 0x5B2), ("hdr", 0x5B2, 0x40), ("items", 0x5F2, 0x1B58), ("levels", 0x214A, 0x5FA0),
             ("options", 0x80EA, 3), ("spells", 0x80ED, 0x60))
SIZE = 0x21AD
MONS_AT, MON, NMON = 0x21B0, 28, 30
MON_FIELDS = ((0x02, 2, 1), (0x0C, 2, 5))           # cell; maxHp, hp, targetCell, the two drops
# the multi-byte fields: (offset in a record, width, count) (state.h)
CHAR_FIELDS = ((0x27, 4, 3), (0x33, 4, 1), (0x73, 4, 1), (0x77, 2, 27), (0xAD, 4, 10), (0xE3, 4, 1))
HDR_FIELDS = ((0x00, 2, 6), (0x0C, 4, 12), (0x3C, 4, 1))
ITEM_FIELDS = ((0x06, 2, 3),)


def state(pc: bytes) -> bytearray:
    """the PC's blocks, less LEVELS.TMP, in the PC's order"""
    if len(pc) != 0x814D:
        raise SystemExit("nsave: %d bytes, not a saved game (33101)" % len(pc))
    return bytearray(b"".join(pc[o:o + n] for name, o, n in PC_BLOCKS if name != "levels"))


def swap(s: bytearray) -> bytearray:
    """every field of two or four bytes reversed (its own inverse)"""
    out = bytearray(s)

    def rec(base, fields):
        for off, w, n in fields:
            for k in range(n):
                a = base + off + w * k
                out[a:a + w] = s[a:a + w][::-1]

    for c in range(NCHAR):
        rec(CHAR * c, CHAR_FIELDS)
    rec(CHAR * NCHAR, HDR_FIELDS)
    for i in range(NITEM):
        rec(CHAR * NCHAR + 0x40 + ITEM * i, ITEM_FIELDS)
    return out


def monsters(pc: bytes) -> bytes:
    """the save's level's 30 monsters from LEVELS.TMP's image (2040 bytes a slot: 1200 of packed walls, then the
    840 of the records), big-endian; zeros when gSavedLevels lacks the level"""
    hdr = pc[0x5B2:0x5B2 + 0x40]
    level, saved = struct.unpack_from("<h", hdr, 0)[0], struct.unpack_from("<H", hdr, 8)[0]
    if not 1 <= level <= 12 or not saved & (1 << (level - 1)):
        return bytes(MON * NMON)
    at = 0x214A + (level - 1) * 0x7F8 + 1200
    out = bytearray(pc[at:at + MON * NMON])
    for i in range(NMON):
        for off, w, n in MON_FIELDS:
            for k in range(n):
                a = MON * i + off + w * k
                out[a:a + w] = out[a:a + w][::-1]
    return bytes(out)


SLOT = 10 * 512                 # (step N6c) a level's state on the card: the maze, then the monsters
LSTATE, PACKED = 0x7F8, 0x4B0   # a level's state in the PC's LEVELS.TMP: the packed walls (at most 4B0h), monsters


def compress_lcw(src: bytes) -> bytes:
    """(step N7e) CompressLcw (19FC:0008, src/E19FC.ASM; port/asm/E19FC.c), the PC's LCW encoder, step for step: the
    first byte an open literal run (81h), then at each place the longest earlier match (the latest of equal length,
    `jb`), a run of 41h equal bytes or more a fill (FEh), lengths 3 to 0Ah within FFFh back the short form, up to 40h
    the C0h form, longer FFh; shorter than 3 a literal (runs of up to 3Fh); 80h at the end. Its QUIRK (19FC:007E,
    00D7): a match or run that reaches the source's end is one byte short. Proven on every packed slot the PC's code
    wrote in level D's runs (`nsave.py lcw`): the same bytes"""
    n = len(src)

    def at(i):
        return src[i] if 0 <= i < n else None
        return src[i] if 0 <= i < n else None
    out = bytearray()
    bp = n
    lit_open, lit_hdr = 1, 0
    out += bytes([0x81, src[0]])
    si = 1
    while True:                                  # mainloop
        di, best_len, best_pos = 0, 1, 0
        while True:                              # search
            al = src[si]
            if at(si + 0x40) == al:
                bx = di
                d = si
                cx = bp - d
                while cx:
                    cx -= 1
                    e = src[d] == al
                    d += 1
                    if not e:
                        break
                d -= 1
                cx = d - si
                if cx >= 0x41:
                    lit_open = 0
                    si = d
                    out += bytes([0xFE]) + struct.pack("<HB", cx, al)
                    di = bx
                    continue
                di = bx
            found = False
            while True:                          # nextcand
                cx = si - di
                if cx == 0:
                    break
                hit = False
                while cx:
                    cx -= 1
                    e = src[di] == al
                    di += 1
                    if e:
                        hit = True
                        break
                if not hit:
                    break
                if at(best_len + si - 1) != at(best_len + di - 2):
                    continue
                found = True
                break
            if not found:
                break
            dx, bx = si, di
            d = di - 1
            s = si
            cx = bp - si
            while cx:
                cx -= 1
                e = src[s] == src[d]
                s += 1
                d += 1
                if not e:
                    break
            ax = d - bx
            di = bx
            if ax >= best_len:
                best_len, best_pos = ax, bx - 1
        # notfound
        cx = best_len
        if cx <= 2:
            if not lit_open or out[lit_hdr] == 0xBF:
                lit_hdr = len(out)
                out.append(0x80)
            out[lit_hdr] += 1
            out.append(src[si])
            si += 1
            lit_open = 1
        else:
            if cx <= 0x0A and si - best_pos <= 0xFFF:
                ax = si - best_pos
                out += bytes([((cx - 3) << 4) + (ax >> 8), ax & 0xFF])
            elif cx > 0x40:
                out += bytes([0xFF]) + struct.pack("<HH", best_len, best_pos)
            else:
                out += bytes([(cx - 3) | 0xC0]) + struct.pack("<H", best_pos)
            si += best_len
            lit_open = 0
        if si >= bp:
            break
    out.append(0x80)
    return bytes(out)


def levels(pc: bytes, host: bool = False) -> bytes:
    """(step N6c) the save's LEVELS.TMP as the card's ninth file (src/kern/menu.asm mlvl): for each level gSavedLevels
    has, its slot's walls (LCW, 1,200 bytes at most, unpacked to the 4,096 of L_MAZE: UnpackLevelState) and its
    monsters; zeros for the others, which the game never reads before it writes them"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "re"))
    import wwfmt

    saved = struct.unpack_from("<H", pc, 0x5B2 + 8)[0]
    out = bytearray()
    for n in range(1, 13):
        slot = bytearray(SLOT)
        if saved & (1 << (n - 1)):
            at = 0x214A + (n - 1) * 0x7F8
            slot[0:4096] = wwfmt.lcw(pc[at:at + 1200], 4096)
            mons = bytearray(pc[at + 1200:at + 1200 + MON * NMON])
            if not host:
                for i in range(NMON):
                    for off, w, k in MON_FIELDS:
                        for j in range(k):
                            a = MON * i + off + w * j
                            mons[a:a + w] = mons[a:a + w][::-1]
            slot[4096:4096 + MON * NMON] = mons
        out += slot
    return bytes(out)


def export(save: bytes, savelv: bytes) -> bytes:
    """(step N7e) the card's SAVE.DAT and SAVELV.DAT as the PC's EOBDATA.SAV"""
    if len(save) < SIZE or len(savelv) < 12 * SLOT:
        raise SystemExit("nsave: SAVE.DAT %d bytes, SAVELV.DAT %d: not the card's saved game" % (len(save), len(savelv)))
    s = swap(bytearray(save[:SIZE]))
    saved = struct.unpack_from("<H", s, CHAR * NCHAR + 8)[0]
    image = bytearray(12 * LSTATE)
    for n in range(12):
        if saved & (1 << n):
            slot = savelv[n * SLOT:(n + 1) * SLOT]
            packed = compress_lcw(slot[:4096])
            if len(packed) > PACKED:                # (PackLevelState's "Map compression failure")
                raise SystemExit("nsave: level %d's walls pack to %d bytes, more than 4B0h" % (n + 1, len(packed)))
            mons = bytearray(slot[4096:4096 + MON * NMON])
            for i in range(NMON):
                for off, w, k in MON_FIELDS:
                    for j in range(k):
                        a = MON * i + off + w * j
                        mons[a:a + w] = mons[a:a + w][::-1]
            image[n * LSTATE:n * LSTATE + len(packed)] = packed
            image[n * LSTATE + PACKED:n * LSTATE + PACKED + MON * NMON] = mons
    out = bytearray()
    at = 0
    for name, o, size in PC_BLOCKS:
        if name == "levels":
            out += image
        else:
            out += s[at:at + size]
            at += size
    return bytes(out)


def same_save(a: bytes, b: bytes) -> list[str]:
    """(step N7e) where two PC saves differ, as the PC reads them: each block's bytes, but a level slot's walls up to
    its stream's end (what the reader takes) and its monsters; only the slots gSavedLevels has"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "re"))
    import wwfmt
    out = []
    for name, o, size in PC_BLOCKS:
        if name != "levels":
            k = [i for i in range(size) if a[o + i] != b[o + i]]
            if k:
                out.append("%s: %d bytes from +%X" % (name, len(k), k[0]))
            continue
        sa, sb = (struct.unpack_from("<H", x, 0x5B2 + 8)[0] for x in (a, b))
        for n in range(12):
            if not (sa | sb) & (1 << n):
                continue
            pa, pb = (x[o + n * LSTATE:o + n * LSTATE + PACKED] for x in (a, b))
            wa = wwfmt.lcw(pa, 4096)
            if wa != wwfmt.lcw(pb, 4096):
                out.append("level %d: the walls" % (n + 1))
            else:
                k = len(compress_lcw(wa))           # (both the PC's encoder's stream, to its end)
                if pa[:k] != pb[:k]:
                    out.append("level %d: the walls' stream" % (n + 1))
            ma, mb = (x[o + n * LSTATE + PACKED:o + n * LSTATE + PACKED + MON * NMON] for x in (a, b))
            if ma != mb:
                out.append("level %d: monsters %s" % (n + 1, ",".join(str(i) for i in range(NMON)
                                                                     if ma[MON * i:MON * (i + 1)] != mb[MON * i:MON * (i + 1)])))
    return out


def new_state() -> bytearray:
    """(step N7d3) a new game's blocks in the PC's order (as state() gives a save's)"""
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    import nbake as nb
    import nslots
    import wwfmt
    s = bytearray(SIZE)
    hdr = CHAR * NCHAR
    struct.pack_into("<hhh", s, hdr, 1, 0x1EA, 0)
    items = hdr + 0x40
    for i in range(NITEM):
        struct.pack_into("<h", s, items + ITEM * i + 6, -1)
    def find(name):
        for k in range(1, 7):
            try:
                return wwfmt.find("EOBDATA%d.PAK:%s" % (k, name), nb.EOB)
            except (Exception, SystemExit):
                continue
        raise SystemExit("nsave: %s is in no PAK" % name)
    raw = find("ITEM.DAT")
    n = struct.unpack_from("<H", raw, 0)[0]
    if n > NITEM:
        raise SystemExit("nsave: ITEM.DAT has %d items" % n)
    s[items:items + ITEM * n] = raw[2:2 + ITEM * n]
    dg = nslots.dg()
    opts = items + ITEM * NITEM
    s[opts:opts + 3] = bytes([dg[0x80E8], dg[0x80E6], 1])
    types = find("ITEMTYPE.DAT")
    if struct.unpack_from("<H", types, 0)[0] < 0x39:
        raise SystemExit("nsave: ITEMTYPE.DAT has no spell items' types")
    s[opts + 3:opts + 3 + 0x60] = types[2 + 16 * 0x33:2 + 16 * 0x39]
    return s


def main(argv) -> int:
    what = argv[1] if len(argv) > 1 else ""
    if what == "new" and len(argv) in (3, 4):
        s = new_state()
        if len(argv) == 4 and argv[3] == "--host":
            Path(argv[2]).write_bytes(bytes(s))
        else:
            Path(argv[2]).write_bytes(bytes(swap(s)) + bytes(MONS_AT - SIZE) + bytes(MON * NMON))
        return 0
    if what == "levels" and len(argv) in (4, 5):
        Path(argv[3]).write_bytes(levels(Path(argv[2]).read_bytes(), len(argv) == 5 and argv[4] == "--host"))
        return 0
    carry = None
    if len(argv) == 6 and argv[4] == "--carry":
        carry = int(argv[5])
        argv = argv[:4]
    if what in ("import", "host") and len(argv) == 4:
        s = state(Path(argv[2]).read_bytes())
        if carry is not None:
            if not 0 <= carry < NITEM:
                raise SystemExit("nsave: --carry %d is not an item (0 to 499)" % carry)
            struct.pack_into("<h", s, CHAR * NCHAR + 6, carry)       # the header's mouseItem, the PC's order
        if what == "import":
            pc = Path(argv[2]).read_bytes()
            Path(argv[3]).write_bytes(bytes(swap(s)) + bytes(MONS_AT - SIZE) + monsters(pc))
        else:
            Path(argv[3]).write_bytes(bytes(s))
        return 0
    if what == "check" and len(argv) == 3:
        pc = Path(argv[2]).read_bytes()
        s = state(pc)
        native = swap(s)
        if len(s) != SIZE or swap(native) != s:
            print("nsave: the import does not reverse")
            return 1
        changed = sum(a != b for a, b in zip(s, native))
        back = export(bytes(native), levels(pc))
        diff = same_save(pc, back)
        if diff:
            print("nsave: the export of the import differs: " + "; ".join(diff))
            return 1
        print("nsave: %s: %d bytes of state, %d of them in other places on the CoCo; the reverse is the PC's, and the "
              "export of the card's files the PC's save" % (argv[2], len(s), changed))
        return 0
    if what == "export" and len(argv) == 5:
        Path(argv[4]).write_bytes(export(Path(argv[2]).read_bytes(), Path(argv[3]).read_bytes()))
        return 0
    if what == "lcw" and len(argv) >= 3:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "re"))
        import wwfmt
        seen, bad, lvls = set(), 0, set()
        for f in argv[2:]:
            d = Path(f).read_bytes()
            base, n = (0x214A, 12) if len(d) == 0x814D else (0, len(d) // LSTATE)
            for k in range(n):
                slot = d[base + k * LSTATE:base + k * LSTATE + PACKED]
                if not any(slot) or slot in seen:
                    continue
                seen.add(slot)
                try:
                    walls = wwfmt.lcw(slot, 4096)
                except (IndexError, struct.error):
                    continue
                if len(walls) != 4096:
                    continue
                lvls.add(k + 1)
                enc = compress_lcw(walls)
                if slot[:len(enc)] != enc:
                    bad += 1
                    print("nsave: %s level %d: the encoder's stream differs" % (f, k + 1))
        print("nsave: %d packed slots (levels %s), %d the encoder's" % (len(seen), ",".join(map(str, sorted(lvls))),
                                                                         len(seen) - bad))
        return 1 if bad or not seen else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
