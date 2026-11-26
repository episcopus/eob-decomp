#!/usr/bin/env python3
"""bakeoff.py: the 6809 C compilers measured on the rules' kind of code (step N5.0, docs/PLAN.md 4.5).

  bakeoff.py host                 the reference checksums (clang on the Mac), build/bakeoff/host.txt
  bakeoff.py build VARIANT        one compiler at one setting: its image and its sizes, build/bakeoff/VARIANT/
  bakeoff.py run VARIANT          the image in MAME's CoCo 3 (lua/bakeoff.lua): each kernel's cycles, the checksums
  bakeoff.py all [VARIANT ...]    build and run each (default: every variant whose compiler is installed), then table
  bakeoff.py table                the table of every variant measured, build/bakeoff/TABLE.md

The corpus is bakeoff/rules.c (the routines) and bakeoff/driver.c (the state, the loops, the markers). Sizes:
the routines' code (rules.c's code section alone), their constant and variable data, and everything linked (the
driver and the runtime helpers each compiler pulls in). Cycles: kernel 1 to 12 minus kernel 0's per call (the
loop and the fold) times the calls. A variant whose checksums differ from the host's is marked wrong.

A variant is a compiler and its flags (VARIANTS). CMOC runs in the coco-dev image (scripts/lib.sh); vbcc is its
release archive unpacked in build/bakeoff/dl/vbcc (x86 binaries, run emulated); the two GCCs are built by
scripts/bakeoff-gcc.sh into build/bakeoff/tc/ and run in the eob-bakeoff image (docker/bakeoff.Dockerfile).
BAKE_TRACEFILE=/work/... runs MAME under its debugger and writes an instruction trace (lua/bakeoff.lua).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "build" / "bakeoff"
SRC = ROOT / "bakeoff"
IMAGE = "jamieleecho/coco-dev:latest"
ORG = 0x2000
CALLS = [200, 200, 100, 100, 100, 50, 60, 12, 60, 200, 60, 40, 150]   # driver.c's loops, kernel 0 to 12
NAMES = ["baseline", "rand", "RollDice", "RollToHit", "RollAttackDamage", "ScanListItem", "FindCarriedSlot",
         "SortSpellSlots", "AddExperience", "StepIfOpen", "timers' tick", "script loop", "monster step"]

PROBES = {13: "32-bit shift in an unbraced loop body", 14: "unsigned char not promoted before a shift"}

# a variant: (compiler, flags)
VARIANTS = {
    "cmoc-O2": ("cmoc", ["-O2"]),
    "cmoc-O2-ofp": ("cmoc", ["-O2", "-fomit-frame-pointer"]),
    "cmoc-trace": ("cmoc", ["-O2", "-DBAKE_TRACE"]),
    "vbcc-O1": ("vbcc", ["-O"]),
    "vbcc-size": ("vbcc", ["-O=-1", "-size"]),
    "vbcc-speed": ("vbcc", ["-O=-1", "-speed"]),
    "vbcc-O1-wide": ("vbcc", ["-O", "-rmcfg-short-push"]),
    "vbcc-size-wide": ("vbcc", ["-O=-1", "-size", "-rmcfg-short-push"]),
    "vbcc-speed-wide": ("vbcc", ["-O=-1", "-speed", "-rmcfg-short-push"]),
    "gcclw16-Os": ("gcclw", ["-Os"]),
    "gcclw16-O2": ("gcclw", ["-O2"]),
    "gcclw16-Os-6309": ("gcclw", ["-Os", "-m6309"]),
    "gccjk-Os": ("gccjk", ["-Os"]),
    "gccjk-O2": ("gccjk", ["-O2"]),
    "gccjk-Os-6309": ("gccjk", ["-Os", "-m6309"]),
    "gccjk-O2-6309": ("gccjk", ["-O2", "-m6309"]),
}
GCCJK = "build/bakeoff/tc/gcc-jk"       # scripts/bakeoff-gcc.sh jk
FREE = "-ffreestanding -fno-tree-loop-distribute-patterns"    # no C library: no memset for driver.c's clearing loop
GCCLW = "build/bakeoff/tc/gcc-lw16"     # scripts/bakeoff-gcc.sh lw16
BUILDER = "eob-bakeoff"                 # docker/bakeoff.Dockerfile
VBCC = "build/bakeoff/dl/vbcc/vbcc6809/vbcc6809_linux/vbcc"   # the release's x86 binaries (the image runs them emulated)


def docker(cmd: str, image: str = IMAGE, check: bool = True) -> str:
    import os
    if image == BUILDER:
        subprocess.run(["docker", "build", "-q", "-t", BUILDER, "-f", str(ROOT / "docker" / "bakeoff.Dockerfile"),
                        str(ROOT / "docker")], check=True, capture_output=True)
    r = subprocess.run(["docker", "run", "--rm", "-i", "-v", "%s:/work" % ROOT, "-w", "/work", "-e", "HOME=/tmp",
                        "--user", "%d:%d" % (os.getuid(), os.getgid()), image, "sh", "-c", cmd],
                       capture_output=True, text=True)
    if r.returncode and check:
        raise SystemExit("bakeoff: %s\n%s%s" % (cmd, r.stdout, r.stderr))
    return r.stdout + r.stderr


def decb_segments(b: bytes):
    """a DECB binary's segments [(address, bytes)] and its entry"""
    out, i = [], 0
    while b[i] == 0:
        n, a = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        out.append((a, b[i + 5:i + 5 + n]))
        i += 5 + n
    if b[i] != 0xFF:
        raise SystemExit("bakeoff: not a DECB binary")
    return out, int.from_bytes(b[i + 3:i + 5], "big")


def build_cmoc(v: str, flags) -> dict:
    d = OUT / v
    d.mkdir(parents=True, exist_ok=True)
    rel = "build/bakeoff/%s" % v
    f = " ".join(flags)
    log = docker("cmoc --version | head -1; "
                 "cmoc --coco -c %s -o %s/rules.o bakeoff/rules.c && cmoc --coco -c %s -o %s/driver.o bakeoff/driver.c && "
                 "cmoc --coco -c %s -o %s/probes.o bakeoff/probes.c && "
                 "cmoc --coco --org=%04X --intermediate --intdir=%s -o %s/bake.bin %s/driver.o %s/rules.o %s/probes.o && "
                 "lwobjdump %s/rules.o" % (f, rel, f, rel, f, rel, ORG, rel, rel, rel, rel, rel, rel))
    version = log.splitlines()[0]
    warnings = sorted({ln.strip() for ln in log.splitlines() if "warning" in ln})
    secs, cur = {}, None
    for ln in log.splitlines():
        m = re.match(r"SECTION (\S+)", ln)
        if m:
            cur = m.group(1)
        m = re.match(r"\s+CODE ([0-9A-Fa-f]+) bytes", ln)
        if m and cur:
            secs[cur] = secs.get(cur, 0) + int(m.group(1), 16)
    segs, entry = decb_segments((d / "bake.bin").read_bytes())
    return {"compiler": version, "flags": f, "sections": secs, "warnings": warnings,
            "code": secs.get("code", 0), "data": secs.get("rodata", 0) + secs.get("rwdata", 0) + secs.get("initgl", 0),
            "image": sum(len(s) for _, s in segs), "segments": [(a, s.hex()) for a, s in segs], "entry": entry}


def build_vbcc(v: str, flags) -> dict:
    """vc with the release's sim6809 configuration, compile only; vasm for bakeoff/vbcc/start.s; vlink with
    bakeoff/vbcc/bake.cmd into one raw block at ORG, the release's libvc for the helpers"""
    d = OUT / v
    d.mkdir(parents=True, exist_ok=True)
    rel = "build/bakeoff/%s" % v
    f = " ".join(flags)
    if ORG != 0x2000:
        raise SystemExit("bakeoff: bakeoff/vbcc/bake.cmd links at $2000")
    log = docker("export VBCC=/work/%s PATH=/work/%s/bin:$PATH; "
                 "for f in driver rules probes; do vc +$VBCC/config/s6809 -c %s bakeoff/$f.c -o %s/$f.o || exit 1; done && "
                 "vasm6809_std -quiet -nowarn=62 -opt-branch -opt-offset -Fvobj bakeoff/vbcc/start.s -o %s/start.o && "
                 "vlink -b rawbin1 -Tbakeoff/vbcc/bake.cmd -L$VBCC/targets/6809-sim/lib -M%s/bake.map %s/start.o "
                 "%s/driver.o %s/rules.o %s/probes.o -o %s/bake.bin -lvc && vobjdump %s/rules.o"
                 % (VBCC, VBCC, f, rel, rel, rel, rel, rel, rel, rel, rel, rel))
    version = "vbcc 6809 release 1 preview (20260125)"
    warnings = sorted({ln.strip() for ln in log.splitlines() if ln.startswith("warning")})
    secs = {n: int(z) for n, z in re.findall(r'SECTION "([^"]+)".*\n.*Total size: (\d+)', log)}
    b = (d / "bake.bin").read_bytes()
    return {"compiler": version, "flags": f, "sections": secs, "warnings": warnings,
            "code": secs.get(".text", 0), "data": secs.get(".rodata", 0) + secs.get(".data", 0) + secs.get(".dpage", 0),
            "image": len(b), "segments": [(ORG, b.hex())], "entry": ORG}


def lwobj_sections(log: str) -> dict:
    """the code bytes of each section in lwobjdump's listing"""
    secs, cur = {}, None
    for ln in log.splitlines():
        m = re.match(r"SECTION (\S+)", ln)
        if m:
            cur = m.group(1)
        m = re.match(r"\s+CODE ([0-9A-Fa-f]+) bytes", ln)
        if m and cur:
            secs[cur] = secs.get(cur, 0) + int(m.group(1), 16)
    return secs


def build_gcclw(v: str, flags) -> dict:
    """GCC 16.1.0 with lwtools' patch: gcc -c (lwasm through lwtools' as wrapper), lwlink with bakeoff/gcc/bake.link
    and the compiler's libgcc. As built by scripts/bakeoff-gcc.sh its libgcc has no 16-bit division nor 32-bit
    multiply or divide, so the link fails: the build records the routines' sizes and the symbols it lacks."""
    d = OUT / v
    d.mkdir(parents=True, exist_ok=True)
    rel = "build/bakeoff/%s" % v
    f = " ".join(flags)
    (d / "bake.bin").unlink(missing_ok=True)
    log = docker("export PATH=/work/%s/bin:$PATH; m6809-unknown-none-gcc --version | head -1; "
                 "for f in driver rules probes; do m6809-unknown-none-gcc %s -c bakeoff/$f.c -o %s/$f.o || exit 1; done && "
                 "lwasm --obj -o %s/start.o bakeoff/gcc/start.s && lwobjdump %s/rules.o && echo LINK && "
                 "lwlink --format=raw --script=bakeoff/gcc/bake.link --map=%s/bake.map -o %s/bake.bin %s/start.o "
                 "%s/driver.o %s/rules.o %s/probes.o -L$(dirname $(m6809-unknown-none-gcc -print-libgcc-file-name)) -lgcc"
                 % (GCCLW, f, rel, rel, rel, rel, rel, rel, rel, rel, rel), image=BUILDER, check=False)
    version = log.splitlines()[0].strip()
    if "LINK" not in log:
        raise SystemExit("bakeoff: %s: did not compile\n%s" % (v, log))
    head, link = log.split("LINK", 1)
    secs = lwobj_sections(head)
    warnings = sorted({ln.strip() for ln in head.splitlines() if "warning" in ln and "deprecated" not in ln})
    missing = sorted(set(re.findall(r"External symbol (\S+) not found", link)))
    r = {"compiler": version, "flags": f, "sections": secs, "warnings": warnings,
         "code": secs.get(".text", 0), "data": secs.get(".rodata", 0),
         "note": "its constant tables are in .text (counted as code); its zeroed variables in .data (not counted)"}
    if missing or not (d / "bake.bin").exists():
        r.update(linked=False, missing=missing, image=0, segments=[], entry=0)
        return r
    b = (d / "bake.bin").read_bytes()
    r.update(linked=True, image=len(b), segments=[(ORG, b.hex())], entry=ORG)
    return r


def build_gccjk(v: str, flags) -> dict:
    """JKBert's GCC 16.2.0 port: gcc -c, GNU as for bakeoff/gccjk/start.s (the startup and our __umodqi3), ld with
    bakeoff/gccjk/bake.ld and the multilib's libgcc, objcopy to one raw block at ORG. -m6309 runs on MAME's coco3h."""
    d = OUT / v
    d.mkdir(parents=True, exist_ok=True)
    rel = "build/bakeoff/%s" % v
    f = " ".join(flags)
    if ORG != 0x2000:
        raise SystemExit("bakeoff: bakeoff/gccjk/bake.ld links at $2000")
    fix = fixo = ""
    if "-m6309" in flags:           # libgcc's 6309 __mulsi3 treats MULD as unsigned (bakeoff/gccjk/mulsi3-6309.s)
        fix = "m6809-unknown-elf-gcc -m6309 -c -o %s/mulsi3.o bakeoff/gccjk/mulsi3-6309.s; " % rel
        fixo = "%s/mulsi3.o" % rel
    log = docker("export PATH=/work/%s/bin:$PATH; m6809-unknown-elf-gcc --version | head -1; set -e; "
                 "for f in driver rules probes; do m6809-unknown-elf-gcc %s %s -c bakeoff/$f.c -o %s/$f.o; done; "
                 "m6809-unknown-elf-as -o %s/start.o bakeoff/gccjk/start.s; %s"
                 "m6809-unknown-elf-gcc %s -nostdlib -T bakeoff/gccjk/bake.ld -o %s/bake.elf %s/start.o %s %s/driver.o "
                 "%s/rules.o %s/probes.o -lgcc -Wl,-Map=%s/bake.map; "
                 "m6809-unknown-elf-objcopy -O binary %s/bake.elf %s/bake.bin; m6809-unknown-elf-size -A %s/rules.o"
                 % (GCCJK, FREE, f, rel, rel, fix, f, rel, rel, fixo, rel, rel, rel, rel, rel, rel, rel), image=BUILDER)
    version = log.splitlines()[0].strip()
    secs = {}
    for n, z in re.findall(r"^(\.\S+)\s+(\d+)\s+\d+\s*$", log, re.M):
        secs[n] = secs.get(n, 0) + int(z)
    code = sum(z for n, z in secs.items() if n.startswith(".text"))
    data = sum(z for n, z in secs.items() if n.startswith(".rodata") or n.startswith(".data"))
    warnings = sorted({ln.strip() for ln in log.splitlines() if "warning" in ln})
    b = (d / "bake.bin").read_bytes()
    return {"compiler": version, "flags": f, "sections": secs, "warnings": warnings, "code": code, "data": data,
            "linked": True, "image": len(b), "segments": [(ORG, b.hex())], "entry": ORG,
            "machine": "coco3h" if "-m6309" in flags else "coco3"}


BUILDERS = {"cmoc": build_cmoc, "vbcc": build_vbcc, "gcclw": build_gcclw, "gccjk": build_gccjk}


def cmd_host() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    exe = OUT / "host"
    subprocess.run(["clang", "-DBAKE_HOST", "-O1", "-o", str(exe), str(SRC / "driver.c"), str(SRC / "rules.c"),
                    str(SRC / "probes.c")], check=True)
    txt = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    (OUT / "host.txt").write_text(txt)
    print("bakeoff: host checksums in %s" % (OUT / "host.txt"))
    return 0


def cmd_build(v: str) -> int:
    comp, flags = VARIANTS[v]
    r = BUILDERS[comp](v, flags)
    d = OUT / v
    (d / "image.txt").write_text("".join("%04X %s\n" % (a, h) for a, h in r.pop("segments")))
    (d / "build.json").write_text(json.dumps(r, indent=1) + "\n")
    print("bakeoff: %s: %s %s, the routines %d bytes of code and %d of data, %d bytes in all"
          % (v, r["compiler"], r["flags"], r["code"], r["data"], r["image"]))
    for w in r.get("warnings", []):
        print("bakeoff: %s: %s" % (v, w))
    if r.get("linked") is False:
        print("bakeoff: %s: does not link; missing %s" % (v, ", ".join(r["missing"]) or "(see the map)"))
    return 0


def cmd_run(v: str) -> int:
    import os
    d = OUT / v
    b = json.loads((d / "build.json").read_text())
    if b.get("linked") is False:
        (d / "run.json").unlink(missing_ok=True)
        print("bakeoff: %s: not run (it does not link)" % v)
        return 0
    rel = "build/bakeoff/%s/image.txt" % v
    r = subprocess.run(["docker", "run", "--rm", "-i", "-v", "%s:/work" % ROOT, "-w", "/work", "-e", "HOME=/tmp",
                        "--user", "%d:%d" % (os.getuid(), os.getgid()), "-e", "BAKE_IMG=/work/" + rel,
                        "-e", "BAKE_ENTRY=%04X" % b["entry"], "-e", "BAKE_DUMP=" + os.environ.get("BAKE_DUMP", ""),
                        "-e", "BAKE_TRACEFILE=" + os.environ.get("BAKE_TRACEFILE", ""), IMAGE,
                        "mame", b.get("machine", "coco3"), "-rompath", "/work/roms", "-ramsize", "512K", "-video", "none", "-sound", "none",
                        "-nothrottle", "-skip_gameinfo", "-window", "-nvram_directory", "/tmp/mame", "-cfg_directory",
                        "/tmp/mame", "-homepath", "/tmp/mame", "-seconds_to_run", "200"]
                       + (["-debug", "-debugger", "none"] if os.environ.get("BAKE_TRACEFILE") else [])
                       + ["-autoboot_script", "/work/lua/bakeoff.lua"], capture_output=True, text=True)
    out = r.stdout + r.stderr
    (d / "run.log").write_text(out)
    dump = re.search(r"^D ([0-9a-f]+)", out, re.M)
    if dump:
        (d / "dump.hex").write_text(dump.group(1) + "\n")
    cyc = {int(k): float(c) for k, c in re.findall(r"^K (\d+) (\d+)", out, re.M)}
    res = {int(k): v_ for k, v_ in re.findall(r"^R (\d+) ([0-9a-f]+)", out, re.M)}
    host = dict((int(k), v_) for k, v_ in (ln.split() for ln in (OUT / "host.txt").read_text().splitlines()))
    wrong = sorted(k for k in host if k < 13 and res.get(k) != host[k])
    probes = sorted(k for k in host if k >= 13 and res.get(k) != host[k])
    if "DONE" not in out:
        print(out)
        raise SystemExit("bakeoff: %s: the run did not end" % v)
    base = cyc[0] / CALLS[0] if 0 in cyc else 0
    net = {k: cyc[k] - base * CALLS[k] for k in cyc if k}
    (d / "run.json").write_text(json.dumps({"cycles": cyc, "net": net, "results": res, "wrong": wrong, "probes": probes}, indent=1) + "\n")
    print("bakeoff: %s: %d kernels timed, %s; %.0f cycles in all (net of the baseline); probes failed: %s"
          % (v, len(net), "checksums all right" if not wrong else "WRONG: kernels %s" % wrong, sum(net.values()),
             ", ".join(PROBES[k] for k in probes) or "none"))
    return 0


def cmd_table() -> int:
    rows = []
    for v in VARIANTS:
        if "trace" in v:
            continue
        d = OUT / v
        if not (d / "build.json").exists():
            continue
        b = json.loads((d / "build.json").read_text())
        if b.get("linked") is False:
            rows.append((v, b, None))
        elif (d / "run.json").exists():
            rows.append((v, b, json.loads((d / "run.json").read_text())))
    if not rows:
        raise SystemExit("bakeoff: nothing measured yet")
    lines = ["# The compiler bake-off (tools/bakeoff.py; docs/PLAN.md 4.5)", "",
             "| Variant | Compiler | Flags | Routines' code | Their data | All linked | Cycles, net | Checksums | Probes failed |",
             "|---|---|---|---:|---:|---:|---:|---|---|"]
    for v, b, r in rows:
        if r is None:
            lines.append("| %s | %s | %s | %d | %d | does not link | | | |" % (v, b["compiler"], b["flags"], b["code"], b["data"]))
            continue
        lines.append("| %s | %s | %s | %d | %d | %d | %.0f | %s | %s |" % (
            v, b["compiler"], b["flags"], b["code"], b["data"], b["image"], sum(r["net"].values()),
            "right" if not r["wrong"] else "wrong: %s" % ", ".join(map(str, r["wrong"])),
            "; ".join(PROBES[k] for k in r.get("probes", [])) or "none"))
    rows = [x for x in rows if x[2] is not None]
    lines += ["", "Cycles of each routine, net of the baseline's loop:", "",
              "| Routine | " + " | ".join(v for v, _, _ in rows) + " |", "|---|" + "---:|" * len(rows)]
    for k in range(1, 13):
        lines.append("| %s | %s |" % (NAMES[k], " | ".join("%.0f" % r["net"].get(str(k), 0) for _, _, r in rows)))
    (OUT / "TABLE.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    c = argv[1]
    if c == "host":
        return cmd_host()
    if c == "build":
        return cmd_build(argv[2])
    if c == "run":
        return cmd_run(argv[2])
    if c == "table":
        return cmd_table()
    if c == "all":
        cmd_host()
        for v in argv[2:] or list(VARIANTS):
            cmd_build(v)
            cmd_run(v)
        return cmd_table()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
