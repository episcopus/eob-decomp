#!/usr/bin/env python3
"""bank.py: the interface's code into its pages (steps N4b, N4d; scripts/n1.sh build).

  bank.py GAME.BIN START.IMG [PP:AAAA=RULES-PP.BIN ...]

lwlink links the program at $E000, the interface's banked code (src/kern/text.asm and ptr.asm, section
uitext) at $3800, where the interface's data page (PHYS_UI) sits while the interface draws (src/kern/ui.asm
uion), and the inventory's (src/kern/inv.asm, section uicode) at $4000, where n1.asm's bank maps its page
(PHYS_UIC). boot1 would load every segment of GAME.BIN where the CPU's map puts it at boot, so this takes the
segments between $2000 and $5FFF out of GAME.BIN and writes them into START.IMG's blocks (tools/nbake.py
image: a header sector, the count and each block's physical number, then 16 sectors a block). The data
page's tables end below $3800 and the inventory's data starts at $4900 (tools/nui.py INV_DATA); the bytes
under the code must be zero before. Each PP:AAAA=FILE (step N5a) is one of the rules' banks, physical block PP
mapped at AAAA while the rules run (src/rules/rules.inc), its binary split by tools/nrules.py map from the rules'
one link: every segment of it goes to that block, none elsewhere.
"""
from __future__ import annotations

import sys
from pathlib import Path

PAGE = 8192
# the banks: (physical block, the CPU address of the block's start, where its code may start, where it must end)
# (two banks share the CPU's $4000: the inventory's page and, from step N4f, the camp menu's, PHYS_MENU, whose code
# is linked at $5340 above its data (step N7b; $5400 before N7a), src/kern/menu.asm; a segment goes to the bank whose
# code range holds it; from step N5h the effects' page, PHYS_FX, the last of the interface's shapes, its code at $4900 to $4FFF: src/kern/fx.asm)
BANKS = ((0x2A, 0x2000, 0x3800, 0x4000), (0x29, 0x4000, 0x4000, 0x4900), (0x28, 0x4000, 0x5340, 0x6000),
         (0x2F, 0x4000, 0x4900, 0x5000))


PROGRAM, CONSTANT = 0xE000, 0xFE00     # the program (src/kern/n1.link) and the constant page above it
VECTORS = 0xFEEE                       # the vectors' jumps (src/rules/rcom.asm r_boot: $FEF4, $FEF7)


def segments(b: bytes):
    """a DECB binary's segments [(address, bytes)] and its entry"""
    out, i = [], 0
    while b[i] == 0:
        n, a = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        out.append((a, b[i + 5:i + 5 + n]))
        i += 5 + n
    if b[i] != 0xFF:
        raise SystemExit("bank: not a DECB binary")
    return out, int.from_bytes(b[i + 3:i + 5], "big")


def main(argv) -> int:
    game, start = Path(argv[1]), Path(argv[2])
    segs, entry = segments(game.read_bytes())
    img = bytearray(start.read_bytes())
    phys = list(img[1:1 + img[0]])
    keep = []
    rules, rbanks = [], []
    for arg in argv[3:]:                    # PP:AAAA=FILE, a rules bank
        k, f = arg.split("=", 1)
        blk, lo = (int(v, 16) for v in k.split(":"))
        rbanks.append((blk, lo, lo, lo + PAGE))
        rules += [(a, d, rbanks[-1]) for a, d in segments(Path(f).read_bytes())[0]]
    used = {b[0]: 0 for b in BANKS + tuple(rbanks)}
    for a, d, rbank in [(a, d, None) for a, d in segs] + rules:
        if not d:
            continue
        bank = [rbank] if rbank else [b for b in BANKS if b[2] <= a < b[3]]
        if not bank:
            if 0x2000 <= a < 0x6000:
                raise SystemExit("bank: a segment at $%04X is in no bank's code range" % a)
            if a >= CONSTANT:               # (step N8a) the constant page's code: src/kern/snd.asm, below the vectors
                if a + len(d) > VECTORS:
                    raise SystemExit("bank: the constant page's code runs to $%04X, into the vectors' jumps at $%04X"
                                     % (a + len(d) - 1, VECTORS))
                print("bank: the constant page's code at $%04X to $%04X (%d bytes free below $%04X)"
                      % (a, a + len(d) - 1, VECTORS - a - len(d), VECTORS))
                keep.append((a, d))
                continue
            if a >= PROGRAM and a + len(d) > CONSTANT:
                raise SystemExit("bank: the program at $%04X runs to $%04X, past $%04X (the constant page: the "
                                 "vectors' jumps, src/kern/n1.asm)" % (a, a + len(d) - 1, CONSTANT))
            keep.append((a, d))
            continue
        blk, lo, code, hi = bank[0]
        if a < code or a + len(d) > hi:
            raise SystemExit("bank: a segment at $%04X (%d bytes) outside $%04X to $%04X" % (a, len(d), code, hi - 1))
        if blk not in phys:
            raise SystemExit("bank: START.IMG has no block %02X" % blk)
        o = 512 + phys.index(blk) * PAGE + a - lo
        if any(img[o:o + len(d)]):
            raise SystemExit("bank: block %02X is not empty at $%04X" % (blk, a))
        img[o:o + len(d)] = d
        used[blk] += len(d)
    end = max((a + len(d) for a, d in keep if PROGRAM <= a < CONSTANT), default=PROGRAM)
    print("bank: the program at $%04X to $%04X (%d bytes free below $%04X)" % (PROGRAM, end - 1, CONSTANT - end, CONSTANT))
    out = b"".join(bytes([0]) + len(d).to_bytes(2, "big") + a.to_bytes(2, "big") + d for a, d in keep)
    out += bytes([0xFF, 0, 0]) + entry.to_bytes(2, "big")
    game.write_bytes(out)
    start.write_bytes(bytes(img))
    for blk, lo, code, hi in BANKS + tuple(rbanks):
        print("bank: %d bytes of banked code at $%04X in block %02X (%d free)" % (used[blk], code, blk, hi - code - used[blk]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
