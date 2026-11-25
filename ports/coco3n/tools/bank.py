#!/usr/bin/env python3
"""bank.py: the interface's code into its data page (step N4b; scripts/n1.sh build).

  bank.py GAME.BIN START.IMG

lwlink links the program at $E000 and the interface's banked code (src/kern/text.asm, section uitext) at
$3800, where the interface's data page (PHYS_UI) sits while the interface draws (src/kern/ui.asm uion).
boot1 would load every segment of GAME.BIN where the CPU's map puts it at boot, so this takes the segments
between $2000 and $3FFF out of GAME.BIN and writes them into START.IMG's block PHYS_UI (tools/nbake.py
image: a header sector, the count and each block's physical number, then 16 sectors a block). The data
page's tables end below $3800 (tools/nui.py ui_bake checks it); the bytes there must be zero before.
"""
from __future__ import annotations

import sys
from pathlib import Path

PHYS_UI, LO, HI, PAGE = 0x2A, 0x2000, 0x4000, 8192
CODE_AT = 0x3800


def segments(b: bytes):
    """a DECB binary's segments [(address, bytes)] and its entry"""
    out, i = [], 0
    while b[i] == 0:
        n, a = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        out.append((a, b[i + 5:i + 5 + n]))
        i += 5 + n
    if b[i] != 0xFF:
        raise SystemExit("bank: GAME.BIN is not a DECB binary")
    return out, int.from_bytes(b[i + 3:i + 5], "big")


def main(argv) -> int:
    game, start = Path(argv[1]), Path(argv[2])
    segs, entry = segments(game.read_bytes())
    keep = [(a, d) for a, d in segs if not LO <= a < HI]
    bank = [(a, d) for a, d in segs if LO <= a < HI]
    img = bytearray(start.read_bytes())
    phys = list(img[1:1 + img[0]])
    if PHYS_UI not in phys:
        raise SystemExit("bank: START.IMG has no block %02X" % PHYS_UI)
    base = 512 + phys.index(PHYS_UI) * PAGE
    used = 0
    for a, d in bank:
        if a < CODE_AT or a + len(d) > HI:
            raise SystemExit("bank: a segment at $%04X (%d bytes) outside $%04X to $3FFF" % (a, len(d), CODE_AT))
        o = base + a - LO
        if any(img[o:o + len(d)]):
            raise SystemExit("bank: the data page is not empty at $%04X" % a)
        img[o:o + len(d)] = d
        used += len(d)
    out = b"".join(bytes([0]) + len(d).to_bytes(2, "big") + a.to_bytes(2, "big") + d for a, d in keep)
    out += bytes([0xFF, 0, 0]) + entry.to_bytes(2, "big")
    game.write_bytes(out)
    start.write_bytes(bytes(img))
    print("bank: %d bytes of banked code at $%04X in block %02X (%d free)" % (used, CODE_AT, PHYS_UI, HI - CODE_AT - used))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
