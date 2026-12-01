#!/usr/bin/env python3
"""n6309.py: the 6309's patches (src/boot/p6309.asm; scripts/n1.sh build).

  n6309.py inc N1.MAP RULES.MAP OUT.INC     the kernel's symbols (and the rules' common bank's, rcom.o) as EQUs
  n6309.py list P6309.BIN                   the patches: each record's place, its length, the block boot1 writes

p6309.asm is assembled at the kernel's own addresses, so its DECB records are patches. boot1 (src/boot/boot1.asm p63)
writes each through the block that holds its address while the game runs: the kernel at $E000 (block $3F, mapped
already), its banked code at $2000 to $5FFF (the blocks of tools/bank.py BANKS), the rules' common bank at $8000
(block $1F). A record anywhere else is refused here: the rules' other banks share $6000.

lwlink's map adds a section's base to an absolute EQU (MAP EQU $0C00 shows as $EC00), so the constants come from
the kernel's sources (src/kern/*.asm and *.inc: NAME EQU and a number, one value everywhere), the places from the
maps (the labels, and the h63 marks, EQU *).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SYM = re.compile(r"Symbol: ([A-Za-z_][A-Za-z0-9_]*) \(\S*/(\w+)\.o\) = ([0-9A-F]+)$")
# (first, last + 1, block): boot1.asm's table, the same
PLACES = ((0xE000, 0xFE00, 0x3F), (0x3800, 0x4000, 0x2A), (0x4000, 0x4900, 0x29), (0x4900, 0x5000, 0x2F),
          (0x5340, 0x6000, 0x28), (0x8000, 0xA000, 0x1F))


def symbols(path: str, objs=None) -> dict[str, int]:
    seen: dict[str, set[int]] = {}
    for ln in Path(path).read_text().splitlines():
        m = SYM.match(ln)
        if m and (objs is None or m.group(2) in objs):
            seen.setdefault(m.group(1), set()).add(int(m.group(3), 16))
    return {n: v.pop() for n, v in seen.items() if len(v) == 1}


EQU = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s+EQU\s+(\S+)", re.I)


def constants() -> tuple[dict[str, int], set[str]]:
    """the kernel's sources' EQUs of a number (one value in every file), and every name an EQU defines"""
    vals: dict[str, set[int]] = {}
    names: set[str] = set()
    root = Path(__file__).resolve().parent.parent / "src/kern"
    for f in sorted(root.glob("*.asm")) + sorted(root.glob("*.inc")):
        for ln in f.read_text().splitlines():
            m = EQU.match(ln)
            if not m:
                continue
            names.add(m.group(1))
            v = m.group(2)
            try:
                n = int(v[1:], 16) if v.startswith("$") else int(v, 10)
            except ValueError:
                continue
            vals.setdefault(m.group(1), set()).add(n)
    return {k: v.pop() for k, v in vals.items() if len(v) == 1}, names


def inc(n1map: str, rmap: str, out: str) -> int:
    consts, equs = constants()
    s = {n: v for n, v in symbols(n1map).items() if n not in equs or n.startswith("h63")}
    for n, v in symbols(rmap, {"rcom"}).items():
        s.setdefault(n, v)
    for n, v in consts.items():
        s.setdefault(n, v)
    lines = ["* k6309.inc (tools/n6309.py inc; do not edit): the kernel's symbols and the rules' common bank's"]
    lines += ["%-23s EQU     $%04X" % (n, v) for n, v in sorted(s.items())]
    Path(out).write_text("\n".join(lines) + "\n")
    return 0


def records(b: bytes):
    i, out = 0, []
    while b[i] == 0:
        n, a = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        out.append((a, b[i + 5:i + 5 + n]))
        i += 5 + n
    return out


def block(a: int, n: int) -> int:
    for lo, hi, blk in PLACES:
        if lo <= a and a + n <= hi:
            return blk
    raise SystemExit("n6309: a patch at $%04X (%d bytes) is in no place boot1 writes" % (a, n))


def lst(path: str) -> int:
    rs = records(Path(path).read_bytes())
    for a, d in rs:
        print("n6309: $%04X %3d bytes (block $%02X)" % (a, len(d), block(a, len(d))))
    print("n6309: %d patches, %d bytes" % (len(rs), sum(len(d) for a, d in rs)))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 5 and argv[1] == "inc":
        return inc(argv[2], argv[3], argv[4])
    if len(argv) == 3 and argv[1] == "list":
        return lst(argv[2])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
