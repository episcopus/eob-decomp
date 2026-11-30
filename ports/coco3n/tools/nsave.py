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
  nsave.py check PC.SAV              the import and its reverse give the PC's blocks back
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
        print("nsave: %s: %d bytes of state, %d of them in other places on the CoCo; the reverse is the PC's"
              % (argv[2], len(s), changed))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
