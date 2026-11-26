#!/usr/bin/env python3
"""nsave.py: the native save (decision D3; step N5b), the game state of src/rules/state.h as the CoCo keeps it.

The PC's EOBDATA.SAV is six blocks (src/EOV3.C LoadGame, gBlockSizes): the characters, the header, the items,
LEVELS.TMP's image, the three options, the spell items' types. The native state is the same blocks less
LEVELS.TMP, in that order (0x21AD bytes, state.h struct GameState), with every field of two or four bytes in the
6809's order (big-endian); the item types' records (the spell items') stay bytes, as the rules read them. The
CoCo reads SAVE.DAT at boot into the state's pages (src/kern/n1.asm lsave).

  nsave.py import PC.SAV OUT.DAT [--carry ITEM]
                                     the PC's save as the native state (big-endian); with --carry, the header's
                                     carried item (gMouseItem) set to ITEM, so the game starts with it on the pointer
                                     (make n1-play CARRY=, for trying the carried item before the hands take items)
  nsave.py host PC.SAV OUT           the same state in the PC's order (the host build's and level D's)
  nsave.py check PC.SAV              the import and its reverse give the PC's blocks back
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


def main(argv) -> int:
    what = argv[1] if len(argv) > 1 else ""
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
        Path(argv[3]).write_bytes(bytes(swap(s) if what == "import" else s))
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
