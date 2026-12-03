#!/usr/bin/env python3
"""nprof.py: where the CPU's time goes (scripts/n1.sh prof; lua/n1.lua N1_PROF).

  nprof.py PROF.TXT [--magic HHHH] [--top N]
  nprof.py --trace TRACE.tr ... [--top N]

PROF.TXT has a line a frame: the CPU's PC, the blocks of slots 1 to 4 and the harness's magic word ($FE). Each
sample is named by the routine around it: the kernel's (build/n1/n1.map, its banked sections by the block their
slot holds), the rules' (build/n1/rules.map, a bank by its block in slot 3 or 4), the sound player's block, the
low code. --magic keeps the samples of one part ("4E31" the dungeon, "5431" the start's waits). A block that two
banks share ($3E) is named by the last bank that names it.

A sample a frame is taken at the same point of every frame, so it over-counts the code that runs then (the stick's
read after the vertical border). --trace counts instead every instruction of MAME's debugger traces (lua/n1.lua
N1_TRACE: each key's redraw), with a 6809's cycles estimated from the mnemonic and the addressing mode; the banked
code by address only (the kernel's banks do not overlap; the rules' at $6000 and $8000 are named "rules").
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import nrules  # noqa: E402

O = ROOT / "build/n1"
SYM = re.compile(r"Symbol: (\S+) \(\S*/(\w+)\.o\) = ([0-9A-F]+)")
# the kernel's banked sections: the object, the block its slot holds, the range (src/kern/n1.link, tools/bank.py)
KBANKS = (("text", 0x2A, 0x3800, 0x4000), ("ptr", 0x2A, 0x3800, 0x4000), ("inv", 0x29, 0x4000, 0x48C0),
          ("menu", 0x28, 0x5340, 0x6000), ("fx", 0x2F, 0x4900, 0x5000))


def syms(path: Path):
    out = []
    for ln in path.read_text().splitlines():
        m = SYM.match(ln)
        if m and not m.group(1).startswith("\\"):
            out.append((int(m.group(3), 16), m.group(1), m.group(2)))
    return sorted(out)


def look(lst, pc):
    best = None
    for a, n, f in lst:
        if a <= pc:
            best = (n, f)
        else:
            break
    return best


LONG = {"LDD", "LDX", "LDY", "LDU", "LDS", "CMPD", "CMPX", "CMPY", "CMPU", "CMPS", "ADDD", "SUBD", "STD", "STX",
        "STY", "STU", "STS"}
INH = {"MUL": 11, "RTS": 5, "ABX": 3, "RTI": 15, "TFR": 6, "EXG": 8, "SWI": 19, "SYNC": 4, "CWAI": 20}


def cycles(mn: str, op: str) -> int:
    """a 6809's cycles for an instruction as MAME's trace shows it (an estimate: indexed modes roughly)"""
    if mn in INH:
        return INH[mn]
    if mn in ("PSHS", "PULS", "PSHU", "PULU"):
        regs = op.split(",") if op else []
        return 5 + sum(2 if r in ("D", "X", "Y", "U", "S", "PC") else 1 for r in regs)
    if mn.startswith("LB") and mn != "LBSR":
        return 6
    if mn == "LBSR":
        return 9
    if mn == "BSR":
        return 7
    if mn.startswith("B") and mn not in ("BITA", "BITB") and (op.startswith("$") and len(op) == 5):
        return 3
    if not op:
        return 2
    lng = mn in LONG
    if op.startswith("#"):
        return 4 if lng and mn != "LDD" and mn != "LDX" and mn != "LDU" else (3 if lng else 2)
    base = 5 if lng else 4
    if mn.startswith("LEA"):
        base = 4
    if mn in ("JSR",):
        base = 7
    if mn in ("JMP",):
        base = 3
    if "," in op or op.startswith("["):
        x = op.strip("[]")
        if x.endswith("++") or x.startswith(",--"):
            base += 3
        elif x.endswith("+") or x.startswith(",-"):
            base += 2
        elif x.split(",")[0] in ("A", "B"):
            base += 1
        elif x.split(",")[0] == "D":
            base += 4
        elif x.split(",")[0] not in ("",):
            base += 1
        if op.startswith("["):
            base += 3
        return base
    if op.startswith("$") and len(op) <= 3 or op.startswith("<"):
        return base                     # direct
    return base + 1                     # extended


def trace(paths, top: int) -> int:
    kern = syms(O / "n1.map")
    kmain = [s for s in kern if s[0] >= 0xE000 or s[0] < 0x6000]
    n, cy = collections.Counter(), collections.Counter()
    for path in paths:
        for ln in open(path, errors="replace"):
            if len(ln) < 7 or ln[4] != ":":
                continue
            try:
                pc = int(ln[:4], 16)
            except ValueError:
                continue
            f = ln[6:].split()
            mn, op = (f[0] if f else ""), (f[1] if len(f) > 1 else "")
            if pc >= 0xE000 or 0x2000 <= pc < 0x6000:
                r = look(kmain, pc)
                name = r and "%s (%s)" % r or "?"
            elif 0x6000 <= pc < 0xA000:
                name = "rules $%04X" % (pc & 0xE000)
            elif pc < 0x2000:
                name = "low $%04X" % (pc & 0xFF00)
            else:
                name = "other $%04X" % (pc & 0xF000)
            n[name] += 1
            cy[name] += cycles(mn, op)
    tot, totc = sum(n.values()), sum(cy.values())
    print("%d instructions, about %d cycles (%.1f ms at 1.79 MHz)" % (tot, totc, totc / 1789.773))
    for name, v in cy.most_common(top):
        print("%5.1f%% %7d cyc %6d ins  %s" % (100 * v / totc, v, n[name], name))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) > 2 and argv[1] == "--trace":
        top = 30
        paths = [x for x in argv[2:] if not x.startswith("--top")]
        if "--top" in argv:
            i = argv.index("--top")
            top = int(argv[i + 1])
            paths = [x for x in argv[2:] if x not in ("--top", argv[i + 1])]
        return trace(paths, top)
    ap = argparse.ArgumentParser()
    ap.add_argument("prof")
    ap.add_argument("--magic")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args(argv[1:])
    kern = syms(O / "n1.map")
    kmain = [s for s in kern if s[0] >= 0xE000]
    kbank = {o: [s for s in kern if s[2] == o] for o, *_ in KBANKS}
    file_bank = {}
    for name, blk, base, cs, asms in nrules.BANKS:
        for f in cs + asms:
            file_bank[f] = blk
    rules = collections.defaultdict(list)
    for s in syms(O / "rules.map"):
        if s[2] in file_bank:
            rules[file_bank[s[2]]].append(s)
    c = collections.Counter()
    for ln in open(a.prof):
        f = ln.split()
        if len(f) == 6:
            pc, s1, s2, s3, s4, mg = int(f[0], 16), int(f[1], 16), int(f[2], 16), int(f[3], 16), int(f[4], 16), f[5]
        else:
            pc, s3, s4, mg = int(f[0], 16), int(f[1], 16), int(f[2], 16), f[3]
            s1 = s2 = -1
        if a.magic and mg.upper() != a.magic.upper():
            continue
        n = None
        if pc >= 0xE000:
            r = look(kmain, pc)
            n = r and "%s (%s)" % r
        elif 0x2000 <= pc < 0x6000:
            blk = s1 if pc < 0x4000 else s2
            for o, b, lo, hi in KBANKS:
                if b == blk and lo <= pc < hi:
                    r = look(kbank[o], pc)
                    n = r and "%s (%s)" % r
            n = n or "slot%d %02X" % (1 if pc < 0x4000 else 2, blk)
        elif 0x6000 <= pc < 0x8000:
            r = look(rules.get(s3, []), pc)
            n = r and "%s [%s]" % r or ("the sound player" if s3 == 0x19 else "slot3 %02X" % s3)
        elif 0x8000 <= pc < 0xA000:
            r = look(rules.get(s4, []), pc)
            n = r and "%s [%s]" % r or "slot4 %02X" % s4
        elif pc < 0x2000:
            n = "low $%04X" % (pc & 0xFF00)
        n = n or "other $%04X" % (pc & 0xF000)
        c[n] += 1
    tot = sum(c.values())
    for n, v in c.most_common(a.top):
        print("%5.1f%%  %s" % (100 * v / tot, n))
    print("%d samples" % tot)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
