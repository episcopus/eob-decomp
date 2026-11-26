#!/usr/bin/env python3
"""nrules.py: the native rules' builds and checks (step N5a, docs/PLAN.md 4.5; scripts/n1.sh).

  nrules.py map RULES.MAP     lwlink's map of the rules' bank (src/rules/rules.link) checked: the bank below
                              $8000, the variables inside $1FC0 to $1FFF (src/rules/rules.inc R_BSS), no
                              initialised data (rwdata, initgl: no start-up runs them); the sizes printed
  nrules.py host              the host build (the host's cc, src/rules/*.c and src/rules/host/main.c) at
                              build/rules/rules-host
  nrules.py ref [COUNT]       the host build's r_roll against the decomp's RollDice (082C:0458) on COUNT states
  nrules.py specs             the harness's checks of the dice (lua/n1.lua N1_RULES): "STATE,N ..."
  nrules.py check RULES.TXT   the CoCo's words (lua/n1.lua's rules.txt) against the host build's
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = ROOT / "build" / "rules" / "rules-host"
BSS, BSS_END, BANK_END = 0x1FC0, 0x2000, 0x8000
SPECS = ((0x00000001, 64), (0x12345678, 100), (0xDEADBEEF, 127), (0x00000000, 1), (0x7FFFFFFF, 40))


def cmd_map(path: str) -> int:
    secs = []
    for ln in Path(path).read_text().splitlines():
        m = re.match(r"Section: (\S+) \((.+)\) load at ([0-9A-F]+), length ([0-9A-F]+)", ln)
        if m:
            secs.append((m.group(1), m.group(2), int(m.group(3), 16), int(m.group(4), 16)))
    bad = []
    size = {}
    for name, obj, at, n in secs:
        size[name] = size.get(name, 0) + n
        if name == "bss":
            if not (BSS <= at and at + n <= BSS_END):
                bad.append("%s's variables at $%04X to $%04X, outside $%04X to $%04X" % (obj, at, at + n - 1, BSS, BSS_END - 1))
        elif name in ("rwdata", "initgl"):
            if n:
                bad.append("%s has %d bytes of %s: the rules' variables may not be initialised" % (obj, n, name))
        elif at + n > BANK_END:
            bad.append("%s's %s ends at $%04X, past the bank" % (obj, name, at + n - 1))
    runtime = sum(n for name, obj, at, n in secs if name == "code" and obj.endswith(".void_o"))
    end = max(at + n for name, obj, at, n in secs if name != "bss")
    print("nrules: the bank $6000 to $%04X (%d bytes, %d free): %d of C, %d of CMOC's runtime, %d of tables; "
          "%d bytes of variables" % (end - 1, end - 0x6000, BANK_END - end, size.get("code", 0) - runtime, runtime,
                                     size.get("rodata", 0), size.get("bss", 0)))
    for b in bad:
        print("nrules: " + b)
    return 1 if bad else 0


def cmd_host() -> int:
    HOST.parent.mkdir(parents=True, exist_ok=True)
    src = sorted(str(p) for p in (ROOT / "src" / "rules").glob("*.c")) + [str(ROOT / "src/rules/host/main.c")]
    subprocess.run(["cc", "-std=c99", "-O1", "-Wall", "-Wno-unused-function", "-DRULES_HOST", "-o", str(HOST)] + src,
                   check=True)
    return 0


def host(*args) -> str:
    cmd_host()
    return subprocess.run([str(HOST)] + [str(a) for a in args], check=True, capture_output=True, text=True).stdout


def cmd_ref(count: int) -> int:
    cmd_host()
    r = subprocess.run([str(HOST), "ref", str(count)], capture_output=True, text=True)
    print("nrules: " + r.stdout.strip())
    return r.returncode


def cmd_check(path: str) -> int:
    rows = [ln.split() for ln in Path(path).read_text().splitlines() if ln.strip()]
    if len(rows) != len(SPECS):
        print("nrules: %d checks of the dice in %s, %d asked for" % (len(rows), path, len(SPECS)))
        return 1
    bad = 0
    for (state, n), row in zip(SPECS, rows):
        want = host("dice", "%08x" % state, n).split()
        got = row[2:]
        if row[0] != "%08x" % state or int(row[1]) != n or got != want:
            bad += 1
            k = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            print("nrules: state %08x, %d rolls: the CoCo's word %d is %s, the host's %s"
                  % (state, n, k, got[k] if k < len(got) else "missing", want[k] if k < len(want) else "missing"))
    print("nrules: %d checks of the dice (%d rolls) on the CoCo, %d differ from the host build"
          % (len(rows), sum(n for _, n in SPECS), bad))
    return 1 if bad else 0


def main(argv) -> int:
    what = argv[1] if len(argv) > 1 else ""
    if what == "map" and len(argv) == 3:
        return cmd_map(argv[2])
    if what == "host":
        return cmd_host()
    if what == "ref":
        return cmd_ref(int(argv[2]) if len(argv) > 2 else 20000)
    if what == "specs":
        print(" ".join("%08x,%d" % s for s in SPECS))
        return 0
    if what == "check" and len(argv) == 3:
        return cmd_check(argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
