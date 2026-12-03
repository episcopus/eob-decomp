#!/usr/bin/env python3
"""sdcimg.py (release 1.0): the game's one file for a CoCo SDC, which starts it by itself.

  sdcimg.py autoexec OUT.BAS           the autostart, an ASCII BASIC program (scripts/n1.sh puts it on BOOT.DSK)
  sdcimg.py pack BOOT.DSK CARD.IMG OUT.DSK
                                       the disk (35 tracks, 630 sectors of 256 bytes: BOOT.BIN and AUTOEXEC.BAS), then
                                       the card image (tools/card.py, "EOBK"), which the game's own driver reads
                                       (src/kern/sdc.asm: the card's sector n is the file's sectors 2n + 630 and the
                                       next). Above 2,880 sectors the SDC takes it for a hard disk image; Disk BASIC
                                       sees its first 630 sectors
  sdcimg.py check OUT.DSK              the file is one: its directory, its two files, the card image's directory

The autostart, after the poolrad port's (its release 1.3.0): the SDC's Disk BASIC runs AUTOEXEC.BAS from the file
mounted as drive 0 at the start. The program's text is at $2601 while LOADM loads, so no record of BOOT.BIN may land
there (pack refuses one). Quit Game starts BASIC again, which runs AUTOEXEC.BAS again: src/rules/save.c (SDC_QUIT)
leaves "EO" at $0E10, a graphics page that BASIC's cold start does not clear, and line 10 stops there.
"""
from __future__ import annotations

import sys
from pathlib import Path

DISK = 630 * 256
AUTOEXEC = (b'10 IF PEEK(3600)=69 AND PEEK(3601)=79 THEN POKE 3600,0:END\r'
            b'20 LOADM"BOOT.BIN:0":EXEC\r')
TEXT = (0x0600, 0x2800)          # Disk BASIC's buffers, the graphics pages, the program's text


def records(b: bytes):
    i = 0
    while b[i] == 0:
        n, a = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        yield a, b[i + 5:i + 5 + n]
        i += 5 + n


def files(disk: bytes) -> dict[str, bytes]:
    """an RS-DOS disk's files, by the directory (track 17 sectors 3 on) and the allocation table (sector 2)"""
    sec = lambda t, s: disk[(t * 18 + s - 1) * 256:(t * 18 + s) * 256]
    fat, out = sec(17, 2), {}
    for k in range(72):
        e = sec(17, 3 + k // 8)[k % 8 * 32:k % 8 * 32 + 32]
        if e[0] in (0, 0xFF):
            continue
        g, body = e[13], bytearray()
        while True:
            t = g // 2 + (g // 2 >= 17)
            n = 9 if fat[g] < 0xC0 else fat[g] & 0x1F
            for s in range(n):
                body += sec(t, 1 + s + 9 * (g % 2))
            if fat[g] >= 0xC0:
                break
            g = fat[g]
        body = body[:len(body) - 256 + int.from_bytes(e[14:16], "big")]
        out["%s.%s" % (e[:8].decode().rstrip(), e[8:11].decode().rstrip())] = (bytes(body), e[11], e[12])
    return out


def check(img: bytes) -> str:
    if len(img) <= DISK or len(img) % 256 or len(img) // 256 <= 2880:
        raise SystemExit("sdcimg: %d bytes is not a disk and a card image" % len(img))
    fs = files(img[:DISK])
    if set(fs) != {"BOOT.BIN", "AUTOEXEC.BAS"}:
        raise SystemExit("sdcimg: the disk holds %s" % ", ".join(sorted(fs)))
    if fs["AUTOEXEC.BAS"] != (AUTOEXEC, 0, 0xFF):
        raise SystemExit("sdcimg: AUTOEXEC.BAS is not the ASCII BASIC program")
    body, ftype, _ = fs["BOOT.BIN"]
    if ftype != 2:
        raise SystemExit("sdcimg: BOOT.BIN is not a machine language file")
    for a, d in records(body):
        if a < TEXT[1] and a + len(d) > TEXT[0]:
            raise SystemExit("sdcimg: a record of BOOT.BIN at $%04X lands on BASIC's memory" % a)
    card = img[DISK:]
    if card[:4] != b"EOBK" or card[512:520] != b"GAME.BIN":
        raise SystemExit("sdcimg: no card image after the disk")
    return "%d bytes, %d sectors: the disk (BOOT.BIN %d bytes, AUTOEXEC.BAS), the card image from sector 630" % (
        len(img), len(img) // 256, len(body))


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "autoexec":
        Path(argv[2]).write_bytes(AUTOEXEC)
        return 0
    if len(argv) == 5 and argv[1] == "pack":
        disk = Path(argv[2]).read_bytes()
        if len(disk) != DISK:
            raise SystemExit("sdcimg: %s is %d bytes, not a 35-track disk" % (argv[2], len(disk)))
        img = disk + Path(argv[3]).read_bytes()
        s = check(img)
        Path(argv[4]).write_bytes(img)
        print("sdcimg: %s, %s" % (argv[4], s))
        return 0
    if len(argv) == 3 and argv[1] == "check":
        print("sdcimg: %s, %s" % (argv[2], check(Path(argv[2]).read_bytes())))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
