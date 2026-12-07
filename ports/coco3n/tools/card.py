#!/usr/bin/env python3
"""card.py (from ports/coco3, step C6c, unchanged): the CoCo's card image, version 2.

  card.py image OUT.IMG [--from BANKS.IMG] [--file NAME=PATH[:KB]]... [--spare N:KB] [--chs OUT]
  card.py list IMG
  card.py extract IMG DIR

Sector 0 is the header of version 1 (tools/banks.py image: "EOBK", the version, the number of banks,
the stride of 32 sectors, from byte 16 each bank's sectors) with the version 2. Sector 1 is the
directory: 16 entries of 32 bytes, each a name (12 bytes, upper case, NUL-padded), the file's first
sector from the image's (u32), its length in bytes (u32), its room in sectors (u16), flags (bit 0:
the file is there); the card's own numbers are big-endian, the 6809's order; the files' bytes are the
PC's. Since the native port's step N7d1, sector 2 holds entries 16 to 31 the same way (an entry n is
in sector 1 + n / 16). Bank n is at sector 32n as in version 1; the files follow the last bank (or
sector 3), each with room for KB kilobytes or its own length. A file given as NAME=:KB (no path) has
its room and its name but is not there (flags 0): the CoCo's saved game before the first save. --spare gives N entries with no name and KB of room each,
for the files the game creates (src/engine/files.c takes one). The image is padded to cylinders of
63 sectors; --chs writes the geometry chdman is given.

`extract` writes each file that is there, as it is on the card, so a run's files can be compared with
the host's.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

SECTOR = 512
STRIDE = 32
NDIR = 32                   # (step N7d1) two sectors of 16
NDSEC = 2
DIRENT = 32


def entries(img: bytes) -> list[dict]:
    if img[0:4] != b"EOBK" or img[4] != 2:
        raise SystemExit("card.py: not an image of version 2")
    out = []
    for i in range(NDIR):
        e = img[SECTOR + i * DIRENT:SECTOR + (i + 1) * DIRENT]   # (the two sectors follow each other)
        name = e[0:12].rstrip(b"\0").decode("ascii")
        start, length, cap = struct.unpack(">IIH", e[12:22])
        out.append({"name": name, "start": start, "len": length, "cap": cap, "there": bool(e[22] & 1)})
    return out


def cmd_image(a) -> int:
    hdr = bytearray(SECTOR)
    hdr[0:4] = b"EOBK"
    hdr[4], hdr[6] = 2, STRIDE
    body = bytearray((1 + NDSEC) * SECTOR)
    first = 1 + NDSEC
    if a.from_:
        old = Path(a.from_).read_bytes()
        if old[0:4] != b"EOBK" or old[4] not in (1, 2):
            raise SystemExit("card.py: %s is not an image of banks" % a.from_)
        nb = old[5]
        hdr[5] = nb
        hdr[16:16 + nb] = old[16:16 + nb]
        first = STRIDE * (nb + 1)
        body = bytearray(old[:first * SECTOR].ljust(first * SECTOR, b"\0"))
    files = []
    for spec in a.file:
        name, _, rest = spec.partition("=")
        path, _, kb = rest.partition(":")
        data = Path(path).read_bytes() if path else None
        files.append((name.upper(), data, int(kb) if kb else 0))
    if a.spare:
        n, _, kb = a.spare.partition(":")
        files += [("", b"", int(kb))] * int(n)
    if len(files) > NDIR:
        raise SystemExit("card.py: %d files, the directory holds %d" % (len(files), NDIR))
    d = bytearray(NDSEC * SECTOR)
    at = first
    for i, (name, data, kb) in enumerate(files):
        if len(name) > 12:
            raise SystemExit("card.py: the name %s is longer than 12" % name)
        there = 1 if name and data is not None else 0
        data = data or b""
        cap = max((len(data) + SECTOR - 1) // SECTOR, kb * 1024 // SECTOR)
        if cap > 0xFFFF:
            raise SystemExit("card.py: %s needs %d sectors" % (name, cap))
        d[i * DIRENT:i * DIRENT + 12] = name.encode("ascii").ljust(12, b"\0")
        struct.pack_into(">IIHB", d, i * DIRENT + 12, at, len(data), cap, there)
        body = body.ljust((at + cap) * SECTOR, b"\0")
        body[at * SECTOR:at * SECTOR + len(data)] = data
        at += cap
    body[0:SECTOR] = hdr
    body[SECTOR:(1 + NDSEC) * SECTOR] = d
    cyl = (len(body) // SECTOR + 62) // 63
    body += bytes(cyl * 63 * SECTOR - len(body))
    Path(a.out).write_bytes(body)
    print("card.py: %d files from sector %d, %d sectors (%d cylinders of 63) in %s"
          % (sum(1 for f in files if f[0]), first, len(body) // SECTOR, cyl, a.out))
    if a.chs:
        Path(a.chs).write_text("%d,1,63\n" % cyl)
    return 0


def cmd_list(a) -> int:
    for i, e in enumerate(entries(Path(a.img).read_bytes())):
        if e["name"] or e["cap"]:
            print("%2d %-12s %s sector %6d, %8d bytes, room %6d sectors"
                  % (i, e["name"] or "(free)", "  " if e["there"] else "--", e["start"], e["len"], e["cap"]))
    return 0


def cmd_extract(a) -> int:
    img = Path(a.img).read_bytes()
    out = Path(a.dir)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for e in entries(img):
        if e["there"]:
            (out / e["name"]).write_bytes(img[e["start"] * SECTOR:e["start"] * SECTOR + e["len"]])
            n += 1
    print("card.py: %d files to %s" % (n, out))
    return 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("image")
    s.add_argument("out")
    s.add_argument("--from", dest="from_")
    s.add_argument("--file", action="append", default=[])
    s.add_argument("--spare")
    s.add_argument("--chs")
    s = sub.add_parser("list")
    s.add_argument("img")
    s = sub.add_parser("extract")
    s.add_argument("img")
    s.add_argument("dir")
    a = p.parse_args(argv[1:])
    return {"image": cmd_image, "list": cmd_list, "extract": cmd_extract}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
