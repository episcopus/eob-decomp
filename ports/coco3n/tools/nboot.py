#!/usr/bin/env python3
"""nboot.py: the start's first screen (scripts/n1.sh build), as poolrad's port's tools/stripbin.py.

  nboot.py splash BOOT1.BIN BOOT.BIN

Disk BASIC's LOADM stores a DECB binary record by record, and its screen is BASIC's own text screen at $0400
(32 by 16 cells, the VDG's characters). A record put first in BOOT.BIN writes a title over that screen, so the
player sees the game's name from LOADM's first sectors, not the command typed. src/boot/boot1.asm then draws
the GIME's loading screen (src/kern/splash.inc). On a CoCo 1 or 2 the title shows too, then boot1's message.
"""
from __future__ import annotations

import sys
from pathlib import Path

SCREEN, COLS, ROWS = 0x0400, 32, 16
# the title's rows: (row, text), centred; the VDG's codes $00 to $3F are light characters on a dark cell
LINES = ((5, "EYE OF THE BEHOLDER"), (7, "COLOR COMPUTER 3"), (11, "LOADING..."))


def vdg(ch: str) -> int:
    c = ord(ch)
    if not 0x20 <= c <= 0x5F:
        raise SystemExit("nboot.py: %r has no VDG character" % ch)
    return c - 0x40 if c >= 0x40 else c


def screen() -> bytes:
    cells = bytearray([0x20] * (COLS * ROWS))    # a dark cell (the VDG's space, not inverted)
    for row, text in LINES:
        col = (COLS - len(text)) // 2
        for i, ch in enumerate(text):
            cells[row * COLS + col + i] = vdg(ch)
    return bytes(cells)


def splash(src: str, out: str) -> int:
    b = Path(src).read_bytes()
    if b[0] != 0:
        raise SystemExit("nboot.py: %s is not a DECB binary" % src)
    s = screen()
    rec = bytes([0]) + len(s).to_bytes(2, "big") + SCREEN.to_bytes(2, "big") + s
    Path(out).write_bytes(rec + b)
    print("nboot: %s, the title's record first (%d bytes)" % (out, len(rec) + len(b)))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[1] == "splash":
        return splash(argv[2], argv[3])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
