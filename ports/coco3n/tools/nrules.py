#!/usr/bin/env python3
"""nrules.py: the native rules' builds and checks (step N5a, docs/PLAN.md 4.5; scripts/n1.sh).

  nrules.py files             the rules' C files (src/rules/*.c, by BANKS; gdata written by the build), for CMOC
  nrules.py gdata O           O/rules/gdata.c: the game's data the rules read (the item types, gClassBaseBits), from
                              the pinned files
  nrules.py split O           CMOC's assembly of each file (O/rules/NAME.s) made into a bank's (O/rules/NAME.asm):
                              its sections named for its bank, a call into another switched bank made a call of its
                              far stub; anything else naming another switched bank's code or constants refused.
                              Writes O/rules/rtab.asm (the common bank's head, the kernel's ENTRIES in rules.inc's
                              order; the far stubs; each switched bank's head), O/rules/rules.link and, from the
                              kernel's map (O/n1.map), O/rules/kern.inc
  nrules.py plant O           split's planted faults, on a copy of O's assembly: a second switched bank, a call into
                              it from bank 1 (made a far call) and a constant of it named there (refused)
  nrules.py map O             lwlink's map of the rules (O/rules.map) checked: each bank's code inside its 8 KB, the
                              variables inside R_BSS to R_BSS_END, no initialised data (nothing runs CMOC's start-up);
                              O/RULES.BIN split into one binary a bank (O/RULES-PP.BIN, PP its physical block); the
                              sizes printed
  nrules.py banks O           tools/bank.py's arguments for the banks: PP:AAAA=O/RULES-PP.BIN ...
  nrules.py host              the host build (the host's cc, src/rules/*.c and src/rules/host/main.c) at
                              build/rules/rules-host
  nrules.py sync              r_sync's tables against the baker's model of them, on the fixture and edited saves
  nrules.py names             r_item_name against the model's DrawItemName, on every item of two saves
  nrules.py ref [COUNT]       the host build's r_roll against the decomp's RollDice (082C:0458) on COUNT states
  nrules.py specs             the harness's checks (lua/n1.lua N1_RULES): "STATE,N ...", N 128 the party's
  nrules.py check RULES.TXT   the CoCo's words (lua/n1.lua's rules.txt) against the host build's
"""
from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = ROOT / "build" / "rules" / "rules-host"
PAGE = 0x2000
# the banks: name, physical block (src/rules/rules.inc), CPU address, C files, assembly files (src/rules/). The
# first is the common bank, mapped in slot 4 whenever the rules run; the others are switched in slot 3
BANKS = (
    ("com", 0x1F, 0x8000, ("dice", "kern", "campc", "gcampc", "gkeys", "gposx", "startc"), ("rcom", "pblit")),
    ("b1", 0x1E, 0x6000, ("party", "items", "sync", "gdata", "sound", "gsnd"), ()),   # (step N8a: sound, gsnd)
    ("b2", 0x1D, 0x6000, ("names", "gnames", "inv", "camp", "gcamp", "swap"), ()),
    ("b3", 0x1C, 0x6000, ("floor", "gfloor", "clock", "enter", "fly", "gfly", "face5", "save"), ()),
    ("b4", 0x1B, 0x6000, ("monst", "gmons", "mlevel", "face4", "sort", "drop"), ()),
    ("b5", 0x3E, 0x6000, ("slots", "gslots", "rest", "select"), ()),
    ("b6", 0x3B, 0x6000, ("combat", "flight", "gcombat"), ()),
    ("b7", 0x3C, 0x6000, ("spells", "gspell"), ()),
    ("b8", 0x3D, 0x6000, ("spellhit", "gspell2", "flash", "gflash", "cursor"), ()),
    ("b9", 0x1A, 0x6000, ("script", "spellui"), ()),   # (step N7b: the spell panel from bank 2)
    ("b10", 0x27, 0x6000, ("burst", "gburst", "wall", "gwall", "scribe", "faces", "keys", "mapkey"), ()),
    ("b11", 0x3E, 0x6000, ("tests", "stest"), ()),     # (step N7c0) the harness's checks: TESTS.BIN, read into $3E
    ("b12", 0x3E, 0x6000, ("panels", "gpanel"), ()),          # (step N7c1) the event panels: PANELS.BIN, into $3E
    ("b13", 0x3E, 0x6000, ("ending", "gending", "savef"), ()),         # (step N7c4b) the ending: after bank 12 in PANELS.BIN
    ("b14", 0x00, 0x6000, ("title", "gtitle"), ("ttext",)),           # (step N7d1) the start: TITLE.BIN, read at the boot into
    ("b15", 0x01, 0x6000, ("chargen", "gchargen", "cptr"), ()),   # the level's pool (startc.c r_title); (step N7d2) its
    ("b16", 0x02, 0x6000, ("chargen2", "gchargen2"), ()),     # character creation, TITLE.BIN's second and third pages
)
# (step N7c0) a bank that shares its page with another's, by the name of its files (O/RULES-NAME.BIN, O/NAME.IMG)
SHARED = {"b11": "TESTS", "b12": "PANELS", "b13": "ENDING", "b14": "TITLE", "b15": "CHARGEN", "b16": "CHARGEN2"}
# (step N5e) the banks in pages boot1 runs in ($39 to $3E: docs/MEMORY.md section 9), which START.IMG cannot carry: read
# from the card after the boot (src/kern/menu.asm mlsave, the card's fifth file, RULES3B.BIN: the page flat)
CARD_BANKS = (0x3B, 0x3C, 0x3D, 0x3E, 0x00, 0x01, 0x02)    # (step N6d) $3E: the camp's overlay, RULES3E.BIN, read as the camp opens;
                                         # (step N7c0) and the harness's checks', TESTS.BIN, read for a check;
                                         # (step N7d1) $00: the start's, TITLE.BIN, read at the boot
# the kernel's entries (src/rules/rules.inc R_, src/kern/n1.asm rcall), in their order at $8000
ENTRIES = ("r_srand", "r_rand", "r_roll", "r_selftest", "r_ptest", "r_sync", "r_enter", "r_set_mouse_item",
           "r_click_hand", "r_click_slot", "r_eat", "r_press", "r_test", "r_level", "r_boot", "r_camp", "r_fpost",
           "r_title", "r_calib")
# a C file written by the build from the game's files, not kept in src/rules/ (cmd_gdata)
GENERATED = ("gdata", "gnames", "gfloor", "gmons", "glevels", "gcombat", "gspell", "gspell2", "gcamp", "gcampc",
             "gslots", "gfly", "gburst", "gflash", "gposx", "gkeys", "gwall", "gpanel", "gending", "gtitle", "gchargen", "gchargen2",
             "gsnd")
# the kernel's addresses the rules' assembly uses (src/rules/rcom.asm)
KERNEL = ("_card_read", "_card_write", "kserv", "umsg", "kptr", "draw", "irq", "firq", "kspan", "kspoff", "kcamp", "kblk", "panel",
          "rcall", "slots", "monst", "span", "kfxj", "slotsb", "bmap", "ovl", "mitems", "mlrd", "fxserv")
SECTIONS = ("code", "rodata", "rwdata", "initgl")
CALLS = ("LBSR", "JSR")
SPECS = ((0x00000001, 64), (0x12345678, 100), (0xDEADBEEF, 127), (0x00000000, 1), (0x7FFFFFFF, 40),
         (0xCAFEF01E, 128))   # a state that leaves 4 members below their maximum, 2 healed to it
PTEST = 128
# the clock's check (step N5c, lua/n1.lua N1_TIMED, src/rules/clock.c r_ttest): its random state
TIMED = 0x0BADF00D
# the scripts' check (step N6, lua/n1.lua N1_STEST, src/rules/script.c r_stest): its random state
STEST = 0x5C219700
STEST_WORDS = ("the INF", "the timer", "the trigger table", "the scripts run", "the maze", "the monsters",
               "the items", "the flags", "the members", "the lists", "the flights", "the scripts' globals",
               "the party's cell", "the random state")


def rules_inc() -> dict:
    out = {}
    for ln in (ROOT / "src" / "rules" / "rules.inc").read_text().splitlines():
        m = re.match(r"(\w+)\s+EQU\s+\$([0-9A-Fa-f]+)", ln)
        if m:
            out[m.group(1)] = int(m.group(2), 16)
    return out


def cmd_files() -> int:
    print(" ".join(c for b in BANKS for c in b[3]))
    return 0


def parse_s(text: str):
    """a CMOC file's (or our assembly's) exports, each with the section it is defined in, and its imports"""
    sec, defs, exports, imports = None, {}, set(), set()
    for ln in text.splitlines():
        if ln.startswith("*"):
            continue
        m = re.match(r"\s+SECTION\s+(\w+)", ln)
        if m:
            sec = m.group(1)
            continue
        m = re.match(r"(\S+)\s+(EXPORT|IMPORT)\s*$", ln)
        if m:
            (exports if m.group(2) == "EXPORT" else imports).add(m.group(1))
            continue
        m = re.match(r"\s+(EXPORT|IMPORT)\s+(\S+)", ln)
        if m:
            (exports if m.group(1) == "EXPORT" else imports).update(m.group(2).split(","))
            continue
        m = re.match(r"([A-Za-z_][\w.]*)(\s|$)", ln)
        if m and sec:
            defs[m.group(1)] = sec
    return {s: defs.get(s) for s in exports}, imports - exports


def cmd_split(o: str) -> int:
    o = Path(o)
    rd = o / "rules"
    inc = rules_inc()
    bad = []
    if inc.get("PHYS_RCOM") != BANKS[0][1] or inc.get("RCOM_BASE") != BANKS[0][2]:
        bad.append("rules.inc's common bank is not BANKS[0]")
    for k, b in enumerate(BANKS[1:], 1):
        if inc.get("PHYS_RB%d" % k) != b[1] or inc.get("RB_BASE") != b[2]:
            bad.append("rules.inc's PHYS_RB%d is not bank %s's" % (k, b[0]))
    for k, e in enumerate(ENTRIES):
        name = "R_" + e[2:].upper()
        if inc.get(name) != BANKS[0][2] + 3 * k:
            bad.append("rules.inc's %s is not $%04X (ENTRIES)" % (name, BANKS[0][2] + 3 * k))
    files = []                                  # (bank, name, text, is CMOC's)
    for bank, phys, base, cs, asms in BANKS:
        for c in cs:
            files.append((bank, c, (rd / (c + ".s")).read_text(), True))
        for a in asms:
            files.append((bank, a, (ROOT / "src" / "rules" / (a + ".asm")).read_text(), False))
    where = {}                                  # symbol: (bank, section)
    parsed = []
    for bank, name, text, cmoc in files:
        exp, imp = parse_s(text)
        for s, sec in exp.items():
            where[s] = (bank, sec)
        parsed.append((bank, name, text, cmoc, imp))
    com = BANKS[0][0]
    far = {b[0]: set() for b in BANKS[1:]}
    for e in ENTRIES:
        if "_" + e not in where:
            bad.append("the entry %s is defined nowhere" % e)
        elif where["_" + e][0] != com:
            far[where["_" + e][0]].add("_" + e)
    if bad:
        for b in bad:
            print("nrules: " + b)
        return 1
    for bank, name, text, cmoc, imp in parsed:
        if not cmoc:
            continue
        local, cur = {}, None                   # the file's own labels and their sections
        for ln in text.splitlines():
            m = re.match(r"\s+SECTION\s+(\w+)", ln)
            if m:
                cur = m.group(1)
            m = re.match(r"([A-Za-z_]\w*)\s+(EQU|FCB|FDB|FCC|RMB)\b", ln)
            if m:
                local[m.group(1)] = cur
        out = []
        for ln in text.splitlines():
            m = re.match(r"(\s+SECTION\s+)(\w+)(.*)", ln)
            if m and m.group(2) in SECTIONS:
                ln = "%s%s_%s%s" % (m.group(1), bank, m.group(2), m.group(3))
            elif not ln.startswith("*") and not re.match(r"\S+\s+(IMPORT|EXPORT)\s*$", ln):
                fields = ln.split("\t")
                code = "\t".join(fields[:3])        # label, operation, operand: CMOC's comment is the fourth
                for s in imp:
                    if s not in where or not re.search(r"(?<![\w.@$])%s(?![\w.@$])" % re.escape(s), code):
                        continue
                    yb, ysec = where[s]
                    if ysec == "bss" or yb == bank or yb == com:
                        continue
                    m2 = re.match(r"(\s+)(%s)(\s+)%s(\s.*)?$" % ("|".join(CALLS), re.escape(s)), ln)
                    if m2:
                        ln = "%sLBSR%sfar%s%s" % (m2.group(1), m2.group(3), s, m2.group(4) or "")
                        far[yb].add(s)
                        own = own_pointer(out, local, where, bank)
                        if own:
                            bad.append("%s.c (bank %s) passes %s, its own bank's, to %s in bank %s, which would read it "
                                       "with its own bank mapped: %s" % (name, bank, own, s, yb, ln.strip()))
                    else:
                        bad.append("%s.c (bank %s) names %s of bank %s other than by a call: %s"
                                   % (name, bank, s, yb, ln.strip()))
            out.append(ln)
        text = "\n".join(out)
        imports = sorted("far" + s for b in far for s in far[b] if re.search(r"\sfar%s\b" % re.escape(s), text))
        end = max(k for k, x in enumerate(out) if re.match(r"\s+END\s*$", x))
        out[end:end] = ["%s\tIMPORT" % s for s in imports]
        (rd / (name + ".asm")).write_text("\n".join(out) + "\n")
    # rtab.asm: the common bank's head, the far stubs, each switched bank's head
    first = lambda e: ("_" + e) if where["_" + e][0] == com else ("far_" + e)
    t = ["* rtab.asm: written by tools/nrules.py split (do not edit): the rules' entries and far stubs", "",
         "        SECTION rhead"]
    t += ["        IMPORT  %s" % first(e) for e in ENTRIES if first(e).startswith("_")]
    t += ["        lbra    %s" % first(e) for e in ENTRIES]
    t += ["        ENDSECTION", "", "        SECTION com_code", "        IMPORT  farcall"]
    heads = []
    for bank, phys, base, cs, asms in BANKS[1:]:
        names = sorted(far[bank])
        heads.append((bank, names))
        for k, s in enumerate(names):
            t += ["        EXPORT  far%s" % s, "far%s ldx     #$%04X" % (s, base + 3 * k),
                  "        ldb     #$%02X" % phys, "        lbra    farcall"]
    t += ["        ENDSECTION"]
    for bank, names in heads:
        t += ["", "        SECTION %s_head" % bank] + ["        IMPORT  %s" % s for s in names]
        t += ["        lbra    %s" % s for s in names] + ["        ENDSECTION"]
    (rd / "rtab.asm").write_text("\n".join(t) + "\n")
    # the link script
    ln = ["section rhead load %X" % BANKS[0][2]]
    ln += ["section %s" % s for sec in SECTIONS for s in ("%s_%s" % (com, sec), sec)]
    for bank, phys, base, cs, asms in BANKS[1:]:
        ln += ["section %s_head load %X" % (bank, base)] + ["section %s_%s" % (bank, s) for s in SECTIONS]
    ln += ["section bss,bss load %X" % inc["R_BSS"]]
    (rd / "rules.link").write_text("\n".join(ln) + "\n")
    # the kernel's addresses
    kmap = {}
    for line in (o / "n1.map").read_text().splitlines():
        m = re.match(r"Symbol: (\S+) \(.+\) = ([0-9A-F]+)", line)
        if m:
            kmap[m.group(1)] = int(m.group(2), 16)
    with open(rd / "kern.inc", "w") as f:
        f.write("* the kernel's addresses for the rules, from %s by tools/nrules.py split (do not edit)\n" % (o / "n1.map"))
        for k in KERNEL:
            if k not in kmap:
                bad.append("the kernel's map has no %s" % k)
            else:
                f.write("%-15s EQU     $%04X\n" % (k, kmap[k]))
    for b in bad:
        print("nrules: " + b)
    print("nrules: %d C files and %d of assembly in %d banks; far entries: %s" % (
        sum(len(b[3]) for b in BANKS), sum(len(b[4]) for b in BANKS), len(BANKS),
        ", ".join("%s %s" % (b, " ".join(sorted(s[1:] for s in far[b]))) for b in far)))
    return 1 if bad else 0


def own_pointer(out: list[str], local: dict, where: dict, bank: str) -> str | None:
    """(after the host's second play) the arguments a far call pushes: the address of a label of the caller's bank that is
    not bss (its code, constants or string literals) loaded into X and pushed (CMOC: LEAX sym,PCR then PSHS X). The
    callee runs with its own bank mapped where the caller's was, so it would read its own bytes there (the spell
    panel's names, the level-up and status messages). Looked for back to the call or return before this one"""
    for k in range(len(out) - 1, max(-1, len(out) - 80), -1):
        ln = out[k].split("\t")
        op = ln[1].strip() if len(ln) > 1 else ""
        if op in ("LBSR", "JSR", "BSR", "RTS"):
            return None
        if op in ("LEAX", "LDX") and len(ln) > 2:
            m = re.match(r"#?([A-Za-z_]\w*)(\+\d+)?(,PCR)?$", ln[2].strip())
            pushed = False                      # X pushed before it is loaded again (CMOC merges pushes:
            for x in [x for x in out[k + 1:k + 8] if not x.startswith("*")][:4]:   # LEAX, LDB, PSHS X,B,A)
                f = x.split("\t")
                xop = f[1].strip() if len(f) > 1 else ""
                xarg = f[2].strip() if len(f) > 2 else ""
                if xop in ("PSHS", "PSHU") and "X" in xarg.split(","):
                    pushed = True
                    break
                if xop in ("LDX", "LEAX", "PULS", "EXG") or (xop == "TFR" and xarg.endswith(",X")):
                    break
            if m and pushed:
                sym = m.group(1)
                sec = local.get(sym, where.get(sym, (None, None))[1] if where.get(sym, (None,))[0] == bank else None)
                if sec is not None and sec != "bss":
                    return sym
    return None


def cmd_plant(o: str) -> int:
    import shutil
    global BANKS, rules_inc
    o = Path(o)
    t = o / "plant"
    shutil.rmtree(t, ignore_errors=True)
    (t / "rules").mkdir(parents=True)
    for b in BANKS:
        for c in b[3]:
            shutil.copy(o / "rules" / (c + ".s"), t / "rules")
    shutil.copy(o / "n1.map", t)
    (t / "rules" / "plant.s").write_text("\tSECTION\tcode\n_r_x\tEXPORT\n_r_x\tEQU\t*\n\tRTS\n\tENDSECTION\n"
                                         "\tSECTION\trodata\n_r_tab\tEXPORT\n_r_tab\tEQU\t*\n\tFCB\t1\n\tENDSECTION\n\tEND\n")
    pv = BANKS[2][3][0]                         # (and a far call that passes its own bank's string: refused)
    s = (t / "rules" / (pv + ".s")).read_text()
    s = s.replace("\tSECTION\tcode\n", "\tSECTION\tcode\n_r_x\tIMPORT\n"
                  "\tLEAX\tSPLANT+0,PCR\tthe planted pointer\n\tPSHS\tX\n\tLBSR\t_r_x\n", 1)
    s = s.replace("\tSECTION\trodata\n", "\tSECTION\trodata\nSPLANT\tFCB\t0\n", 1)
    (t / "rules" / (pv + ".s")).write_text(s)
    victim = BANKS[1][3][0]
    s = (t / "rules" / (victim + ".s")).read_text()
    s = s.replace("\tSECTION\tcode\n", "\tSECTION\tcode\n_r_x\tIMPORT\n_r_tab\tIMPORT\n"
                  "\tLBSR\t_r_x\t\tthe planted call\n\tLEAX\t_r_tab,PCR\tthe planted reference\n", 1)
    (t / "rules" / (victim + ".s")).write_text(s)
    keep_banks, keep_inc = BANKS, rules_inc
    inc = rules_inc()
    inc["PHYS_RB%d" % len(BANKS)] = 0x1D
    BANKS = BANKS + (("plant", 0x1D, BANKS[1][2], ("plant",), ()),)
    rules_inc = lambda: inc
    import contextlib
    import io
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = cmd_split(str(t))
    finally:
        BANKS, rules_inc = keep_banks, keep_inc
    asm = (t / "rules" / (victim + ".asm")).read_text()
    called = "\tLBSR\tfar_r_x" in asm and "far_r_x\tIMPORT" in asm
    refused = rc == 1 and "names _r_tab of bank plant other than by a call" in buf.getvalue()
    pointer = "passes SPLANT, its own bank's, to _r_x" in buf.getvalue()
    shutil.rmtree(t)
    print("nrules: the planted call %s, the planted reference %s, the planted pointer %s" % (
        "made far" if called else "NOT made far", "refused" if refused else "NOT refused",
        "refused" if pointer else "NOT refused"))
    return 0 if called and refused and pointer else 1


def segments(b: bytes):
    out, i = [], 0
    while b[i] == 0:
        n, a = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        out.append((a, b[i + 5:i + 5 + n]))
        i += 5 + n
    if b[i] != 0xFF:
        raise SystemExit("nrules: RULES.BIN is not a DECB binary")
    return out


def section_bank(name: str) -> str:
    if name in ("rhead",) + SECTIONS:
        return BANKS[0][0]
    if name == "bss":
        return "bss"
    for b in BANKS:
        if name.startswith(b[0] + "_"):
            return b[0]
    return "?"


def cmd_map(o: str) -> int:
    o = Path(o)
    inc = rules_inc()
    secs = []
    for ln in (o / "rules.map").read_text().splitlines():
        m = re.match(r"Section: (\S+) \((.+)\) load at ([0-9A-F]+), length ([0-9A-F]+)", ln)
        if m:
            secs.append((m.group(1), m.group(2), int(m.group(3), 16), int(m.group(4), 16)))
    bad = []
    info = {b[0]: {"c": 0, "rt": 0, "tab": 0, "end": b[2]} for b in BANKS}
    nbss = 0
    for name, obj, at, n in secs:
        bank = section_bank(name)
        if bank == "bss":
            nbss += n
            if not (inc["R_BSS"] <= at and at + n <= inc["R_BSS_END"]):
                bad.append("%s's variables at $%04X to $%04X, outside $%04X to $%04X"
                           % (obj, at, at + n - 1, inc["R_BSS"], inc["R_BSS_END"] - 1))
            continue
        if bank == "?":
            bad.append("%s's section %s is in no bank" % (obj, name))
            continue
        base = next(b[2] for b in BANKS if b[0] == bank)
        if name.endswith(("rwdata", "initgl")) and n:
            bad.append("%s has %d bytes of %s: the rules' variables may not be initialised" % (obj, n, name))
        if n and not (base <= at and at + n <= base + PAGE):
            bad.append("%s's %s at $%04X to $%04X, outside bank %s ($%04X to $%04X)"
                       % (obj, name, at, at + n - 1, bank, base, base + PAGE - 1))
        d = info[bank]
        if obj.endswith(".void_o"):
            d["rt"] += n
        elif name.endswith("rodata"):
            d["tab"] += n
        else:
            d["c"] += n
        d["end"] = max(d["end"], at + n)
    # the binary split by bank: its segments come in the map's order of sections
    data = [s for s in secs if s[3] and section_bank(s[0]) != "bss"]
    out = {b[0]: [] for b in BANKS}
    i = 0
    for a, d in segments((o / "RULES.BIN").read_bytes()):
        if not d:
            continue
        pos, bank = a, None
        while pos < a + len(d):
            if i >= len(data) or data[i][2] != pos:
                raise SystemExit("nrules: RULES.BIN's segment at $%04X does not follow the map" % a)
            sb = section_bank(data[i][0])
            if bank not in (None, sb):
                raise SystemExit("nrules: RULES.BIN's segment at $%04X spans banks %s and %s" % (a, bank, sb))
            bank, pos, i = sb, pos + data[i][3], i + 1
        out[bank].append((a, d))
    for bank, phys, base, cs, asms in BANKS:
        b = b"".join(bytes([0]) + len(d).to_bytes(2, "big") + a.to_bytes(2, "big") + d for a, d in out[bank])
        tag = SHARED.get(bank, "%02X" % phys)
        (o / ("RULES-%s.BIN" % tag)).write_bytes(b + bytes([0xFF, 0, 0, 0, 0]))
        if phys in CARD_BANKS:                  # the page flat, for the card
            flat = bytearray(PAGE)
            for a, d in out[bank]:
                flat[a - base:a - base + len(d)] = d
            (o / (("%s.IMG" % SHARED[bank]) if bank in SHARED else ("RULES%02X.IMG" % phys))).write_bytes(bytes(flat))
        d = info[bank]
        print("nrules: bank %s (block %02X) $%04X to $%04X: %d bytes, %d free: %d of code, %d of CMOC's runtime, "
              "%d of tables" % (bank, phys, base, d["end"] - 1, d["end"] - base, base + PAGE - d["end"], d["c"],
                                d["rt"], d["tab"]))
    print("nrules: %d bytes of variables at $%04X" % (nbss, inc["R_BSS"]))
    for b in bad:
        print("nrules: " + b)
    return 1 if bad else 0


def gdata() -> str:
    """gdata.c: the game's data the rules read, from the pinned files (never kept in the repository): ITEMTYPE.DAT's
    records (a u16 count, then 16 bytes a type: tools/re/eobfmt.py) and gClassBaseBits (15 bytes at ds:1231)"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    class L1:
        n = 1

    it = nslots.find("ITEMTYPE.DAT", L1)
    n = struct.unpack_from("<H", it, 0)[0]
    if len(it) < 2 + 16 * n or n > 255:
        raise SystemExit("nrules: ITEMTYPE.DAT holds %d bytes for %d types" % (len(it), n))
    bits = nslots.sbytes(0x1231, 15)
    rows = ["    {%s}," % ", ".join("0x%02X" % b for b in it[2 + 16 * k:2 + 16 * (k + 1)]) for k in range(n)]
    dg = nslots.dg()
    feel_end = dg.index(b"\0\0", 0x3893) + 2
    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    return ("/* gdata.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_item_types[%d][16] = {\n%s\n};\n" % (n, "\n".join(rows))
            + "const u8 g_ntypes = %d;\n" % n
            + "const s8 g_class_bits[15] = {%s};\n" % lst(bits)
            + "const s16 g_dex_ac[32] = {%s};\n" % lst(nslots.swords(0x349E, 32))
            + "const s8 g_class_slots[60] = {%s};\n" % lst(nslots.sbytes(0x35D4, 60))
            + "const s8 g_armour_slots[5] = {%s};\n" % lst(nslots.sbytes(0x553E, 5))
            + "const u16 g_slot_mask[35] = {%s};\n" % lst(w & 0xFFFF for w in nslots.swords(0x1C8D, 35))
            + "const s16 g_hand_split[6] = {%s};\n" % lst(nslots.swords(0x36B0, 6))
            + "const u8 g_feelings[%d] = {%s};\n" % (feel_end - 0x3893, lst(dg[0x3893:feel_end]))
            + saves(dg, nslots, lst))


def saves(dg: bytes, nslots, lst) -> str:
    """(step N5c) the saving throws' tables: the four of ds:337A to ds:3406 as one (g_saves), where each of
    gSaveTables' six far pointers (ds:3406) points in it, gSaveMaxLevel (ds:341E), gSaveLevelStep (ds:3424),
    gSaveRowLength (ds:342A) and gConSaveBonus (ds:54F6, 20 bytes)"""
    import struct
    at = []
    for k in range(6):
        off, seg = struct.unpack_from("<HH", dg, 0x3406 + 4 * k)
        if not 0x337A <= off < 0x3406:
            raise SystemExit("nrules: gSaveTables[%d] points outside ds:337A to ds:3406" % k)
        at.append(off - 0x337A)
    return ("const s8 g_saves[140] = {%s};\n" % lst(nslots.sbytes(0x337A, 140))
            + "const u8 g_save_at[6] = {%s};\n" % lst(at)
            + "const s8 g_save_max[6] = {%s};\n" % lst(nslots.sbytes(0x341E, 6))
            + "const s8 g_save_step[6] = {%s};\n" % lst(nslots.sbytes(0x3424, 6))
            + "const s8 g_save_row[6] = {%s};\n" % lst(nslots.sbytes(0x342A, 6))
            + "const s8 g_con_save[20] = {%s};\n" % lst(nslots.sbytes(0x54F6, 20)))


def spell_names() -> list[bytes]:
    """the mage's 26 and the cleric's 25 spell names (gMageSpellNames ds:1278, gClericSpellNames ds:12E0: far
    pointers into DGROUP), gNameTable's order"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots
    dg = nslots.dg()
    ptrs = struct.unpack_from("<102H", dg, 0x1278)
    if len(set(ptrs[1::2])) != 1:
        raise SystemExit("nrules: the spell names are not all in one segment")
    return [dg[off:dg.index(b"\0", off)] for off in ptrs[0::2]]


def gnames() -> str:
    """gnames.c (bank 2): the names DrawItemName (0BD2:05B5) reads, from the pinned files: the item names (ITEM.DAT's
    second part, a u16 count and 35 bytes a name: gItemNames, 1F28:0000), the mage and cleric spells' (the far
    pointers gMageSpellNames, ds:1278, 26, and gClericSpellNames, ds:12E0, 25, into DGROUP), and the bytes of the
    ring, potion and wand names (gRingNames ds:37B4, gPotionNames ds:37E1, gWandNames ds:3837, to ds:3875), which
    SkipStrings walks. Each list as its strings 0-ended and their places"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    class L1:
        n = 1

    it = nslots.find("ITEM.DAT", L1)
    n = struct.unpack_from("<H", it, 0)[0]
    o = 2 + 14 * n
    m = struct.unpack_from("<H", it, o)[0]
    names = [it[o + 2 + 35 * k:o + 2 + 35 * (k + 1)].split(b"\0")[0] for k in range(m)]
    dg = nslots.dg()
    spells = spell_names()

    def packed(name, strs):
        blob, at = b"", []
        for x in strs:
            at.append(len(blob))
            blob += x + b"\0"
        return ("const u8 %s[%d] = {%s};\n" % (name, len(blob), ", ".join(str(b) for b in blob))
                + "const u16 %s_at[%d] = {%s};\n" % (name, len(at), ", ".join(str(a) for a in at)))

    skip = dg[0x37B4:0x3875]
    if len(spells) != 51 or len(skip) != 193:
        raise SystemExit("nrules: the names' sizes are not rules.h's (G_NSPELLS, G_NSKIP)")
    return ("/* gnames.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + packed("g_names", names) + "const u8 g_nnames = %d;\n" % m
            + packed("g_spells", spells)
            + "const u8 g_skip[%d] = {%s};\n" % (len(skip), ", ".join(str(b) for b in skip)))


def gfloor() -> str:
    """gfloor.c (bank 3): gIconPictureIndex (ds:181F: 90 bytes and the 10 after, as an icon up to 99 reads them) and
    gItemJitter (ds:6FAE, 8 words)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    return ("/* gfloor.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const s8 g_icon_pic[100] = {%s};\n" % lst(nslots.sbytes(0x181F, 100))
            + "const s16 g_jitter[8] = {%s};\n" % lst(nslots.swords(0x6FAE, 8)))


def gmons() -> str:
    """(step N5d) gmons.c (bank 4): gMonsterTypes (ds:1A3B, 22 rows of 27 bytes) and gDirectionFromMask (ds:7FBC, the
    direction helper's 16 bytes)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    dg = nslots.dg()
    rows = ["    {%s}," % ", ".join(str(b) for b in dg[0x1A3B + 27 * k:0x1A3B + 27 * (k + 1)]) for k in range(22)]
    return ("/* gmons.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_mtypes[22][27] = {\n%s\n};\n" % "\n".join(rows)
            + "const u8 g_dir_mask[16] = {%s};\n" % ", ".join(str(b) for b in dg[0x7FBC:0x7FBC + 16]))


def glevels() -> str:
    """(step N5d) glevels.c (bank 5): the twelve LEVELn.INF files' monsters as LoadLevel reads them: the speed pairs
    (group, ticks; 0FFh-ended, in 16 bytes) and the 30 records of 14 bytes (the PC's order)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake
    import nslots

    sp, mi = [], []
    for n in range(1, 13):
        pairs, raw = nslots.Monsters.inf_raw(nbake.Level(n))
        if len(pairs) > 16:
            raise SystemExit("nrules: LEVEL%d.INF has more speed pairs than 16 bytes hold" % n)
        sp.append("    {%s}," % ", ".join(str(b) for b in pairs + bytes(16 - len(pairs))))
        mi.append("    {%s}," % ", ".join(str(b) for b in b"".join(raw)))
    return ("/* glevels.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_mspeed[12][16] = {\n%s\n};\n" % "\n".join(sp)
            + "const u8 g_minit[12][420] = {\n%s\n};\n" % "\n".join(mi))


INF_SECTORS = 20             # (step N6) a level's INF in LEVMON.BIN, up to 8,720 bytes: the INF (the largest, level 2's,
                             # 7,444), then at WALLTAB_AT its walls' handlers (step N6d: walltab)
WALLTAB_AT = 7500


def walltab(n: int) -> bytes:
    """(step N6d) level n's walls for DispatchWallHandler (122E:0896, src/rules/wall.c): gWallHandlerIndex as the level
    leaves it (the game's table at ds:1905, then the INF's DefineWallType records: ovl3:01C8; nothing resets it between
    levels, so a type the level does not define keeps the game's), 256 bytes; then, for each wall type whose handler
    tests a rectangle against the click, [type, count, (x0, y0, x1, y1) * count], inclusive (IsPointInsideRect
    082C:0613), clamped to 0..255; a type 0 with count 0 ends them. The door button (handler 1, DoorButtonAction
    122E:04CA): gDoorButtons[gDoorButtonIndex[type]] (LoadDoorShapes' places and shapes) grown by 4, on levels 4 to 6
    shifted by the door's step from its family's first type times 9 (or 4 from type 1Eh); the decorations (handlers 2,
    3, 4, 10: IsWallDecorClicked 122E:0055): each record of the type's chain, read one byte into it as gSlotRegions
    (ds:E06B, one past gWallRecs' copies at ds:E06A): its second cell's shape at its second place, grown by 3,
    mirrored about 176 by flag bit 0. A record with no shape gives none (none is in a level's maze). QUIRK 122E:0055: a
    type with no decoration still tests one region, record -1, the bytes before gSlotRegions: on every level they name
    shape 0 at (0, 0), so its rectangle is shape 0's from (-3, -3); where the level loaded no shape 0 (levels 7 to 9)
    the PC reads a null pointer (the DOS game the interrupt table, the decomp's port its own memory at 0): baked as the
    smallest region, (-3, -3) to (3, 3)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import struct
    import nbake
    import nslots

    lv = nbake.Level(n)
    inf = lv.inf
    hnd = list(nslots.sbytes(0x1905, 256))
    p = 2 + 12 + 0x18 + 4 + 5 + 13 + 13
    while inf[p] != 0xFF:
        p += 2
    p += 1 + 0x1A4
    count = struct.unpack_from("<H", inf, p)[0]
    p += 2
    for _ in range(count):
        op = inf[p]
        p += 1
        if op == 0xEC:
            p += 0x18
            continue
        kind, _vs, _rec, h, _fl = inf[p:p + 5]
        hnd[kind] = h
        p += 5
    dec = nslots.Decor(lv)
    doors = nslots.Doors(lv)
    bidx = nslots.sbytes(0x59F8, 32)
    first = nslots.sbytes(0x59D8, 32)
    clamp = lambda v: max(0, min(255, v))       # noqa: E731
    out = bytearray(v & 0xFF for v in hnd)
    for k in range(1, 256):
        h, rects = hnd[k] & 0xFF, []
        if h == 1 and k < 32:
            i = bidx[k] - 256 if bidx[k] > 127 else bidx[k]
            b = doors.buttons[i] if 0 <= i < 6 else None
            if b is not None:
                sh, bx, by = b
                x, y = bx - 4, by - 4
                if n in (4, 5, 6):
                    x += (k - first[k]) * 9 if k < 0x1E else 4
                rects.append((x, y, x + sh.w + 8, y + sh.h + 8))
        elif h in (2, 3, 4, 10):
            i = dec.head[k]
            if i == 0:                          # QUIRK 122E:0055: no decoration: record -1, gSlotRegions' bytes before
                sh = dec.shapes.get(0)          # it (ds:E037 on: kind 0, next 0, flags 0, at 0, 0 on every level,
                rects.append((-3, -3, 3 + (sh.w if sh else 0), 3 + (sh.h if sh else 0)))   # level D's walls scene)
            while i > 0:
                w = dec.walls[i - 1]
                sh = dec.shapes.get(w.cells[1]) if w.cells[1] != 0xFF else None
                if sh is not None:
                    left, top, wd, ht = w.x[1] - 3, w.y[1] - 3, sh.w + 6, sh.h + 6
                    if w.flags & 1:
                        left = 0xB0 - left - wd
                    rects.append((left, top, left + wd, top + ht))
                i = w.next if w.next and w.next < 128 else 0
        if rects:
            out += bytes([k, len(rects)]) + b"".join(bytes(clamp(v) for v in r) for r in rects)
    out += b"\0\0"
    if WALLTAB_AT + len(out) > INF_SECTORS * 436:
        raise SystemExit("nrules: level %d's walls end at %d, past its sectors" % (n, WALLTAB_AT + len(out)))
    return bytes(out)


def inf_plus(n: int) -> bytes:
    """(step N6d) level n's INF as the rules read it (src/rules/script.c ib): the INF to WALLTAB_AT, then its walls"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake

    return bytes(nbake.Level(n).inf).ljust(WALLTAB_AT, b"\0")[:WALLTAB_AT] + walltab(n)


def cmd_levmon(o: str) -> int:
    """(step N5g) LEVMON.BIN, the card's eighth file: a sector a level, its 30 monster records of 14 bytes then its
    speed pairs (16 bytes), as glevels() has them (src/rules/mlevel.c reads them at the level's entry); then (step N6)
    the levels' INFs"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake
    import nslots

    out = b""
    for n in range(1, 13):
        pairs, raw = nslots.Monsters.inf_raw(nbake.Level(n))
        sec = b"".join(raw) + pairs + bytes(16 - len(pairs))
        if len(sec) != 436:
            raise SystemExit("nrules: level %d's monsters are %d bytes, not 436" % (n, len(sec)))
        out += sec.ljust(512, b"\0")
    # (step N6) then each level's INF, which the level scripts read (src/rules/script.c ib): INF_SECTORS sectors a
    # level, each holding 436 of its bytes as k_mread copies them
    for n in range(1, 13):
        inf = inf_plus(n)
        if len(inf) > INF_SECTORS * 436:
            raise SystemExit("nrules: level %d's INF is %d bytes, more than %d sectors hold" % (n, len(inf), INF_SECTORS))
        for k in range(INF_SECTORS):
            out += inf[k * 436:(k + 1) * 436].ljust(512, b"\0")
    if 13 + 12 * INF_SECTORS - 1 > 255:
        raise SystemExit("nrules: LEVMON.BIN's sectors pass k_mread's byte")
    f = Path(o) / "LEVMON.BIN"
    if not f.exists() or f.read_bytes() != out:
        f.write_bytes(out)
    return 0


def gcombat() -> str:
    """(step N5e) gcombat.c (bank 6): what the party's blows read (rules.h): copies of ITEMTYPE.DAT's records and of
    gMonsterTypes, and the character tables of src/E0A72.C and its neighbours, each as long as the PC reads it"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    class L1:
        n = 1

    it = nslots.find("ITEMTYPE.DAT", L1)
    n = struct.unpack_from("<H", it, 0)[0]
    dg = nslots.dg()
    if nslots.sbytes(0x3430, 5) != nslots.sbytes(0x3453, 5):
        raise SystemExit("nrules: the strength's two percentile steps differ")
    at = []
    for k in range(6):
        off = struct.unpack_from("<H", dg, 0x35BC + 4 * k)[0]
        if not 0x34D0 <= off < 0x35BC or (off - 0x34D0) % 4:
            raise SystemExit("nrules: gExpTables[%d] points outside ds:34D0 to ds:35BC" % k)
        at.append((off - 0x34D0) // 4)
    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    rows = lambda b, w, k: "\n".join("    {%s}," % lst(b[w * i:w * (i + 1)]) for i in range(k))   # noqa: E731
    return ("/* gcombat.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_ctypes[%d][16] = {\n%s\n};\n" % (n, rows(it[2:], 16, n))
            + "const u8 g_cmtypes[22][27] = {\n%s\n};\n" % rows(dg[0x1A3B:], 27, 22)
            + "const s8 g_target_pos[32] = {%s};\n" % lst(nslots.sbytes(0x329B, 32))
            + "const s8 g_str_steps[5] = {%s};\n" % lst(nslots.sbytes(0x3430, 5))
            + "const s8 g_str_hit_pct[5] = {%s};\n" % lst(nslots.sbytes(0x3435, 5))
            + "const s8 g_str_hit[26] = {%s};\n" % lst(nslots.sbytes(0x3439, 26))
            + "const s8 g_str_dmg_pct[5] = {%s};\n" % lst(nslots.sbytes(0x3458, 5))
            + "const s8 g_str_dmg[26] = {%s};\n" % lst(nslots.sbytes(0x345C, 26))
            + "const s16 g_dex_missile[26] = {%s};\n" % lst(nslots.swords(0x3474, 26))
            + "const s8 g_combat_group[16] = {%s};\n" % lst(nslots.sbytes(0x116E, 16))
            + "const s8 g_gain_per_step[4] = {%s};\n" % lst(nslots.sbytes(0x3610, 4))
            + "const s8 g_levels_per_step[4] = {%s};\n" % lst(nslots.sbytes(0x3614, 4))
            + "const s8 g_hit_die[3][16] = {{%s}, {%s}, {%s}};\n" % (lst(nslots.sbytes(0x174B, 16)),
                                                                   lst(nslots.sbytes(0x175A, 16)),
                                                                   lst(nslots.sbytes(0x1769, 16)))
            + "const s8 g_con_hp[25] = {%s};\n" % lst(nslots.sbytes(0x1778, 25))
            + "const s8 g_class_count[16] = {%s};\n" % lst(nslots.sbytes(0x115F, 16))
            + "const s8 g_cclass_slots[60] = {%s};\n" % lst(nslots.sbytes(0x35D4, 60))
            + "const s32 g_exp[59] = {%s};\n" % lst(struct.unpack_from("<59l", dg, 0x34D0))
            + "const u8 g_exp_at[6] = {%s};\n" % lst(at)
            + "const u8 g_wall_handler[256] = {%s};\n" % lst(dg[0x1905:0x1905 + 256])
            + "const s8 g_view_rel[16] = {%s};\n" % lst(nslots.sbytes(0x1A2B, 16))
            + "const s8 g_view_to_cell[16] = {%s};\n" % lst(nslots.sbytes(0x1A1B, 16))
            + "const u8 g_next_pos[16] = {%s};\n" % lst(dg[0x5CAB:0x5CAB + 16])
            + "const s8 g_cicon_pic[100] = {%s};\n" % lst(nslots.sbytes(0x181F, 100))
            + "const s8 g_ammo[8] = {%s};\n" % lst(nslots.sbytes(0x5536, 8)))


def gspell() -> str:
    """(step N5f) gspell.c (bank 7): gSpells' records (ds:1344, 53 of 19 bytes: the flag bytes, the far pointers),
    each one's name (its far pointer's string: "armor", "burning hands", ...), and the
    spell unit's tables, with copies of the item types, the monster types, gClassSlotBaseClass, gViewRelativePos and
    gViewToCellPos"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    class L1:
        n = 1

    it = nslots.find("ITEMTYPE.DAT", L1)
    n = struct.unpack_from("<H", it, 0)[0]
    dg = nslots.dg()
    flags, m12, ap, dd, rm, nidx, sounds = [], [], [], [], [], [], []
    for k in range(53):
        r = dg[0x1344 + 19 * k:0x1344 + 19 * (k + 1)]
        off = struct.unpack_from("<H", r, 0)[0]
        e = dg.index(b"\0", off) if off else off
        nidx.append(dg[off:e] if off and k else b"")
        flags.append(r[4])
        m12.append(r[0x12])
        sounds.append(r[0x11])                  # (step N8a) the spell's sound
        ap.append(struct.unpack_from("<L", r, 5)[0])
        dd.append(struct.unpack_from("<L", r, 9)[0])
        rm.append(struct.unpack_from("<L", r, 13)[0])
    cone = []
    for d in range(4):
        off = struct.unpack_from("<H", dg, 0x5763 + 4 * d)[0]
        cone += list(nslots.sbytes(off, 7))
    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    rows = lambda b, w, k: "\n".join("    {%s}," % lst(b[w * i:w * (i + 1)]) for i in range(k))   # noqa: E731
    return ("const u8 g_spell_flags[53] = {%s};\n" % lst(flags)
            + "const u8 g_spell_m12[53] = {%s};\n" % lst(m12)
            + "const u8 g_spell_sound[53] = {%s};\n" % lst(sounds)
            + "const u16 g_spell_apply[53] = {%s};\n" % lst("0x%04X" % (v & 0xFFFF) for v in ap)
            + "const u32 g_spell_dd[53] = {%s};\n" % lst("0x%08XUL" % v for v in dd)
            + "const u16 g_spell_remove[53] = {%s};\n" % lst("0x%04X" % (v & 0xFFFF) for v in rm)
            + "const u8 g_sname[%d] = {%s};\n" % (sum(len(x) + 1 for x in nidx), lst(b"".join(x + b"\0" for x in nidx)))
            + "const u16 g_sname_at[53] = {%s};\n" % lst([sum(len(x) + 1 for x in nidx[:k]) for k in range(53)])
            + "const s8 g_emodes[12][4] = {\n%s\n};\n" % rows(nslots.sbytes(0x56E7, 48), 4, 12)
            + "const s8 g_front_rank[10] = {%s};\n" % lst(nslots.sbytes(0x5717, 10))
            + "const s8 g_neighbour[4] = {%s};\n" % lst(nslots.sbytes(0x5733, 4))
            + "const s8 g_cone[28] = {%s};\n" % lst(cone)
            + "const s8 g_hit_order[64] = {%s};\n" % lst(nslots.sbytes(0x32C3, 64))
            + "const s8 g_near_pair[8] = {%s};\n" % lst(nslots.sbytes(0x32BB, 8))
            + "const s8 g_turn[150] = {%s};\n" % lst(nslots.sbytes(0x3618, 150))
            + "const s8 g_wand_spells[7] = {%s};\n" % lst(nslots.sbytes(0x38FA, 7))
            + "const u8 g_smtypes[22][27] = {\n%s\n};\n" % rows(dg[0x1A3B:], 27, 22)
            + "const s8 g_sclass_slots[60] = {%s};\n" % lst(nslots.sbytes(0x35D4, 60))
            + "const s8 g_s_view_rel[16] = {%s};\n" % lst(nslots.sbytes(0x1A2B, 16))
            + "const s8 g_s_view_to_cell[16] = {%s};\n" % lst(nslots.sbytes(0x1A1B, 16))
            + "const s8 g_slot_row[18] = {%s};\n" % lst(nslots.sbytes(0x1A09, 18)))


B8_NAMES = ("g_spell_dd", "g_emodes", "g_front_rank", "g_neighbour", "g_cone", "g_hit_order", "g_near_pair", "g_turn",
            "g_wand_spells", "g_smtypes", "g_s_view_rel", "g_slot_row")


def gspell_split() -> tuple[str, str]:
    """(step N5f) gspell's definitions in two files: bank 8's (spellhit.c's) and bank 7's (spells.c's)"""
    head = ("/* %s: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n')
    defs = re.split(r"(?m)^(?=const )", gspell())
    b7 = [d for d in defs if d.strip() and not any(re.match(r"const \w+ %s\b" % n, d) for n in B8_NAMES)]
    b8 = [d for d in defs if d.strip() and any(re.match(r"const \w+ %s\b" % n, d) for n in B8_NAMES)]
    return head % "gspell.c" + "".join(b7), head % "gspell2.c" + "".join(b8)


# (step N5g) the gCampStrings messages the camp's screens show (src/rules/camp.c r_box, r_ask, r_build): the member's
# prompts (17h, 1Ah), the boxes (18h, 19h, 1Bh, 1Ch, 2Bh, 2Ch), the rest's questions (28h, 29h, 2Fh, 3Bh) and title
# (2Ah), the spells' header (25h)
CAMP_MSGS = (0x17, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x25, 0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2F, 0x3B,
             0x0E, 0x0F, 0x10, 0x2D, 0x2E, 0x35, 0x36, 0x37,     # (step N7a) the Game Options'
             0x30, 0x31, 0x32, 0x33, 0x34)                       # (step N7b) Scribe Scrolls'


def gcamp() -> tuple[str, str]:
    """(step N5g) gcamp.c (bank 2, src/rules/camp.c): the messages CAMP_MSGS of gCampStrings (2003:0000, by number:
    g_camp_at, 0 the empty string for the others); and gcampc.c (the common bank, src/rules/campc.c and every camp
    file): gClassBaseBits (ds:1231), the boxes of the buttons of menus 3 to 5 (gButtonDefs 17 to 33, 208E:0000: x and
    width in pixels, y, height, flags), gSelectFrameRects' six of the members (ds:5482) and gSelectFrameColours
    (ds:1CE7)"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots
    import nui

    menus, defs, strings = nui.camp_tables()
    dg = nslots.dg()
    # (step N7b) every message the rules' C hands the camp's screens as a number (r_box, r_ask, r_select_member, r_build's
    # second argument, r_msg_text's last) must be one of CAMP_MSGS: the others are the empty string, which the host
    # build cannot see (it draws nothing). N7a's boxes were empty until this check
    used = set()
    for f in sorted((ROOT / "src" / "rules").glob("*.c")):
        text = f.read_text()
        for m in re.finditer(r"\br_(box|ask|select_member|build|msg_text)\(([^;]*)", text):
            args = m.group(2)
            if m.group(1) == "build":
                args = args.split(",", 1)[1] if "," in args else ""
            elif m.group(1) == "msg_text":
                args = args.rsplit(",", 1)[-1]
            used |= {int(v, 16) for v in re.findall(r"0x([0-9A-Fa-f]+)", args)}
    if used - set(CAMP_MSGS):
        raise SystemExit("nrules: the rules use camp messages %s, which CAMP_MSGS does not have"
                         % ", ".join("%02Xh" % v for v in sorted(used - set(CAMP_MSGS))))
    blob, at = b"\0", []
    for k in range(0x3C):
        if k in CAMP_MSGS:
            at.append(len(blob))
            blob += strings[k] + b"\0"
        else:
            at.append(0)
    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    first, last = menus[3][2], menus[6][2] + menus[6][3]     # (step N7b: through menu 6, Scribe Scrolls')
    rects = [struct.unpack_from("<4h", dg, 0x5482 + 8 * i) for i in range(6)]
    return ("/* gcamp.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_camp_msg[%d] = {%s};\n" % (len(blob), lst(blob))
            + "const u16 g_camp_at[60] = {%s};\n" % lst(at),
            "/* gcampc.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const s8 g_cbits[15] = {%s};\n" % lst(nslots.sbytes(0x1231, 15))
            + "const s16 g_bx[%d] = {%s};\n" % (last - first, lst(defs[i].x for i in range(first, last)))
            + "const s16 g_bw[%d] = {%s};\n" % (last - first, lst(defs[i].w for i in range(first, last)))
            + "const u8 g_by[%d] = {%s};\n" % (last - first, lst(defs[i].y for i in range(first, last)))
            + "const u8 g_bh[%d] = {%s};\n" % (last - first, lst(defs[i].h for i in range(first, last)))
            + "const u8 g_bf[%d] = {%s};\n" % (last - first, lst(defs[i].flags & 0xFF for i in range(first, last)))
            + "const u8 g_bk[%d] = {%s};\n" % (last - first, lst(defs[i].key & 0xFF for i in range(first, last)))
            + "const s16 g_frame[24] = {%s};\n" % lst(v for r in rects for v in r)
            + "const s8 g_frame_col[32] = {%s};\n" % lst(nslots.sbytes(0x1CE7, 32)))


def gslots() -> str:
    """(step N5g) gslots.c (bank 5, src/rules/slots.c): eov1's spell tables as one, ds:62AF to ds:63CB
    (gMageSpellLevels, gClericSpellLevels, gMemberBoxes, gMemberBoxColumn, gMemberBoxTop, gClericSpellsPerLevel,
    gClericWisdomBonus, gPaladinSpellsPerLevel, gMageSpellsPerLevel), read past each table's end as the PC does"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    return ("/* gslots.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const s8 g_stab[%d] = {%s};\n" % (0x63CB - 0x62AF, lst(nslots.sbytes(0x62AF, 0x63CB - 0x62AF))))


def gfly() -> str:
    """(step N5h) gfly.c (bank 3, src/rules/fly.c): DrawSlotProjectiles' tables (ovl4:19C4, tools/nslots.py Tables)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    t = nslots.tables()
    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    rows = (("s8", "g_fly_order", t.fly_order), ("s8", "g_fly_rel", t.rel_pos), ("s8", "g_fly_y", t.fly_y),
            ("s8", "g_fly_row", t.slot_row), ("s8", "g_fly_frame", t.fly_frame), ("s8", "g_fly_fixx", t.fly_fixx),
            ("s8", "g_fly_flip", t.fly_flip), ("s8", "g_fly_thrown", t.thrown_shape), ("u8", "g_fly_x", t.fly_x),
            ("u8", "g_fly_size", [v for wh in t.size2 for v in wh]), ("s8", "g_fly_vcell", nslots.sbytes(0x199D, 72)))
    return ("/* gfly.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "".join("const %s %s[%d] = {%s};\n" % (ty, name, len(v), lst(v)) for ty, name, v in rows))


def gburst() -> str:
    """(step N5h) gburst.c (the common bank, src/rules/burst.c): AnimateEffect's and the cone's tables: each slot's
    centre (gViewPosX's fifth place), gDepthFirstDrawSlot's first four (the mask's first slot by row), gModeRampIndex
    (ds:55E6), gAnimTable's three colour tables (bytes of gDepthFirstDrawSlot from 4, 17 and 27, to their 0) and the
    cone's (gConeOfColdColours, words, as bytes)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    t = nslots.tables()
    lst = lambda v: ", ".join(str(x) for x in v)      # noqa: E731
    depth = nslots.sbytes(0x55EF, 38)
    anim = []
    for a in (4, 17, 27):
        k = depth.index(0, a)
        anim.append(depth[a:k + 1])
    cone = nslots.swords(0x5737, 8)
    rows = [("s16", "g_posx", [t.posx[s * 5 + 4] for s in range(18)]), ("s8", "g_depth_first", depth[:4]),
            ("s8", "g_mode_ramp", nslots.sbytes(0x55E6, 9)), ("s8", "g_cone_cols", cone)]
    rows += [("s8", "g_anim%d" % i, v) for i, v in enumerate(anim)]
    # (step N5h) FlashPartyMembers' (0EF3:0665, DrawFlashFrame 05BD), FlashViewDamage's (06E7) and CastBurningHands'
    # (0F99) tables: ds:5621 to ds:56E6, gFlashPass2 as big-endian longs; ds:571B to ds:5736
    dg = nslots.dg()
    rows += [("u8", "g_fl_pass", list(dg[0x5621:0x5629])), ("u8", "g_fl_fmask", list(dg[0x5629:0x562D])),
             ("u8", "g_fl_shift", list(dg[0x562D:0x5631])), ("u8", "g_fl_delta", list(dg[0x5631:0x5639])),
             ("u8", "g_fl_bx", nslots.swords(0x5639, 6)), ("u8", "g_fl_by", list(dg[0x5645:0x564B])),
             ("u8", "g_fl2_pass", [b for k in range(11) for b in dg[0x564B + 4 * k:0x564F + 4 * k][::-1]]),
             ("u8", "g_fl2_shift", list(dg[0x56B7:0x56C7])), ("u8", "g_fl2_x", list(dg[0x56C7:0x56D7])),
             ("u8", "g_fl2_y", list(dg[0x56D7:0x56E7])), ("s8", "g_bh_shape", nslots.sbytes(0x571B, 6)),
             ("u8", "g_bh_x", nslots.swords(0x5721, 6)), ("u8", "g_bh_y", list(dg[0x572D:0x5733]))]
    # (step N6d) three files: the bursts' own (bank 10, with burst.c), the flashes' (bank 8, with flash.c) and the slots'
    # centres, which fly.c reads too (the common bank)
    def one(name, keep):
        return ("/* %s: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
                '#include "rules.h"\n\n' % name
                + "".join("const %s %s[%d] = {%s};\n" % (ty, nm, len(v), lst(v)) for ty, nm, v in rows if keep(nm)))
    return (one("gburst.c", lambda nm: nm != "g_posx" and not nm.startswith(("g_fl", "g_bh"))),
            one("gflash.c", lambda nm: nm.startswith(("g_fl", "g_bh"))), one("gposx.c", lambda nm: nm == "g_posx"))


def gwall() -> str:
    """(step N6d) gwall.c (bank 10, src/rules/wall.c): gForceDoorRoll (ds:59B0, 20 words) and the 16 words after it
    (gDoorFirstWallType's bytes), which a strength past 19 reads (ForceDoorAction 122E:0325)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    v = nslots.swords(0x59B0, 36)
    # (step N7a) gViewToCellPos again (ds:1A1B), for RemovePartyMember in save.c (no bank reads another's constants)
    vtc = nslots.sbytes(0x1A1B, 16)
    # (step N7b) the 33 names ScribeScrolls reads at gMageSpellNames (ds:1278, 26 far pointers into DGROUP): spells 26
    # to 32 read on into gClericSpellNames (ds:12E0), as the PC does (QUIRK ovl1:1691)
    import struct
    dg = nslots.dg()
    names = []
    for k in range(33):
        off = struct.unpack_from("<H", dg, 0x1278 + 4 * k)[0]
        names.append(dg[off:dg.index(b"\0", off)])
    blob = b"".join(n + b"\0" for n in names)
    at = [sum(len(n) + 1 for n in names[:k]) for k in range(33)]
    lst = lambda w: ", ".join(str(x) for x in w)      # noqa: E731
    return ("/* gwall.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\nconst s16 g_force_roll[36] = {%s};\n' % ", ".join(str(x) for x in v)
            + "const s8 g_w_view_to_cell[16] = {%s};\n" % ", ".join(str(x) for x in vtc)
            + "const u8 g_mnames[%d] = {%s};\n" % (len(blob), lst(blob))
            + "const u16 g_mnames_at[33] = {%s};\n" % lst(at))


def gkeys() -> str:
    """(step N5b7) gkeys.c (the common bank; src/rules/keys.c, bank 8): the keyed nodes of the lists src/kern/ptr.asm walks, in the
    CoCo's orders (list 1b, 2b, 3b as tools/nui.py info_nodes_coco, the spell panel's, list 5): 5 bytes each, its
    index, its key's low byte, a byte (bit 0 the key's 100h, bit 7 the word +08: the right button), the callback's kind
    as nui.node_table gives it, its argument (the node's slot for SelectNextMember and SelectPrevMember); 0FFh ends"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nui

    out = ["/* gkeys.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
           '#include "rules.h"\n\n']
    for name, nodes in (("g_k1b", nui.map_nodes()), ("g_k2b", nui.inventory_nodes()), ("g_k3b", nui.info_nodes_coco()),
                        ("g_ksp", nui.spell_nodes()), ("g_k4", nui.swap_nodes()), ("g_k5", nui.target_nodes())):
        t = nui.node_table(nodes)
        rows = []
        for i, n in enumerate(nodes):
            if n.flags & nui.NODE_INACTIVE:
                continue
            kind, arg = t[9 * i + 7], t[9 * i + 8]
            if kind == 2:                       # (the moves' keypad keys: no CoCo key is one outside the camp)
                continue
            if n.callback in ("next", "prev"):
                arg = n.slot
            for k, right in ((n.key06, 0), (n.key08, 0x80)):
                if k:
                    rows += [i, k & 0xFF, (k >> 8) | right, kind, arg & 0xFF]
        rows.append(0xFF)
        out.append("const u8 %s[%d] = {%s};\n" % (name, len(rows), ", ".join(str(v) for v in rows)))
    return "".join(out)


def glevel(o: Path) -> str:
    """glevel.h (the CoCo build): the level's addresses the rules read, from the baker's O/level.inc (every level
    has its tables at level 1's places)"""
    want = ("L_MAZE", "L_FLAGS", "I_PICS", "L_MONS", "L_VMPSET", "L_FXC")
    got = {}
    for ln in (o / "level.inc").read_text().splitlines():
        m = re.match(r"(\w+)\s+EQU\s+\$([0-9A-Fa-f]+)", ln)
        if m and m.group(1) in want:
            got[m.group(1)] = int(m.group(2), 16)
    if set(got) != set(want):
        raise SystemExit("nrules: %s has no %s" % (o / "level.inc", ", ".join(sorted(set(want) - set(got)))))
    # (step N7c3) and the interface's (O/ui.inc): the portraits' directory and the first four places' storages
    uwant = ("PHYS_UI", "U_PORTS", "U_FACEBK", "U_FACE0", "U_FACE1", "U_FACE2", "U_FACE3")
    for ln in (o / "ui.inc").read_text().splitlines():
        m = re.match(r"(\w+)\s+EQU\s+\$([0-9A-Fa-f]+)", ln)
        if m and m.group(1) in uwant:
            got[m.group(1)] = int(m.group(2), 16)
    if not set(uwant) <= set(got):
        raise SystemExit("nrules: %s has no %s" % (o / "ui.inc", ", ".join(sorted(set(uwant) - set(got)))))
    return ("/* glevel.h: written by tools/nrules.py gdata from the baker's level.inc and ui.inc (do not edit) */\n"
            + "".join("#define %s 0x%04X\n" % (k, got[k]) for k in want + uwant))


# (step N7c1) the event panels (src/rules/panels.c, bank 12): their menus (far pointers into DGROUP), each in the
# order g_pmenu's entries name them; the rows' places; the strings the code passes
PANEL_MENUS = (("yesno", 0x7B23, 2), ("tendtalk", 0x7BA6, 3), ("tendleave", 0x7BB2, 2), ("proposal", 0x7BBA, 2),
               ("helphim", 0x7BC2, 2), ("heal", 0x7BCA, 2), ("healres", 0x7BD2, 3), ("attack", 0x7BDE, 2),
               ("killher", 0x7BE6, 3), ("surrender", 0x7BF2, 2), ("freehim", 0x7BFA, 3))
PANEL_STRS = (("cancel", 0x7B9F), ("more", 0x7CB7), ("six", 0x7CBC), ("joins", 0x7D0E), ("luck", 0x7D77),
              ("which", 0x7D9E))
POOL, POOL_N = 0x7298, 9                        # gCharPool: nine records of 243 bytes
TEXT_SECTORS = 32                               # PANELS.DAT: TEXT.DAT in its first 32 sectors, then the pool


def panels_dat(coco: bool = True) -> bytes:
    """(step N7c1) PANELS.DAT, the card's fourteenth file: TEXT.DAT (its offsets' table, then its 51 strings) in its
    first TEXT_SECTORS sectors, then gCharPool's nine records, which panels.c reads a byte at a time (add_member
    copies one into the state as it is). On the card (coco) each record's fields of two and four bytes are the 6809's
    order, as tools/nsave.py makes the saved game's (step N9d: they were the PC's, so a member who joined had his
    items' numbers reversed, copied from wherever those pointed); the host build's copy (gpanel.c g_pdat) keeps the
    PC's"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots
    import nsave

    class L1:
        n = 1

    text = nslots.find("TEXT.DAT", L1)
    if len(text) > TEXT_SECTORS * 512:
        raise SystemExit("nrules: TEXT.DAT is %d bytes, more than %d sectors" % (len(text), TEXT_SECTORS))
    pool = bytearray(nslots.dg()[POOL:POOL + nsave.CHAR * POOL_N])
    if coco:
        for k in range(POOL_N):
            for off, w, n in nsave.CHAR_FIELDS:
                for j in range(n):
                    a = nsave.CHAR * k + off + w * j
                    pool[a:a + w] = pool[a:a + w][::-1]
    return text.ljust(TEXT_SECTORS * 512, b"\0") + bytes(pool)


def gpanel() -> str:
    """(step N7c1) gpanel.c (bank 12): the panels' menus and strings (g_pstr, NUL-ended, at g_pstr_at), each menu's
    first string (g_pmenu), the rows' places (gMenuRowX ds:7B89, gMenuRowYOffset ds:7B94), gViewToCellPos (ds:1A1B,
    no bank reads another's constants), the item types whose class (m09, +9, its low 7 bits) is 8 (BuildDeathList's
    bones, as bits); for the host build, PANELS.DAT itself (the CoCo reads it from the card)"""
    import struct
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots

    class L1:
        n = 1

    dg = nslots.dg()
    strs, menu_at = [], []
    for name, at, n in PANEL_MENUS:
        menu_at.append(len(strs))
        for k in range(n):
            off = struct.unpack_from("<H", dg, at + 4 * k)[0]
            strs.append(dg[off:dg.index(b"\0", off)])
    str_at = {}
    for name, off in PANEL_STRS:
        str_at[name] = len(strs)
        strs.append(dg[off:dg.index(b"\0", off)])
    j = strs[str_at["joins"]]
    if not j.startswith(b"%s"):
        raise SystemExit("nrules: AddCharPanel's format is not \"%s ...\"")
    strs[str_at["joins"]] = j[2:]               # (the name put before it by the code)
    want = {"cancel": 26, "more": 27, "six": 28, "joins": 29, "luck": 30, "which": 31}   # (panels.c PS_)
    if str_at != want:
        raise SystemExit("nrules: the panels' strings are at %s, not panels.c's PS_ %s" % (str_at, want))
    blob = b"".join(x + b"\0" for x in strs)
    at = [sum(len(x) + 1 for x in strs[:k]) for k in range(len(strs))]
    it = nslots.find("ITEMTYPE.DAT", L1)
    nt = struct.unpack_from("<H", it, 0)[0]
    bones = [0] * ((nt + 7) // 8)
    for t in range(nt):
        if it[2 + 16 * t + 9] & 0x7F == 8:
            bones[t >> 3] |= 1 << (t & 7)
    lst = lambda w: ", ".join(str(x) for x in w)      # noqa: E731
    dat = panels_dat(coco=False)
    return ("/* gpanel.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_pstr[%d] = {%s};\n" % (len(blob), lst(blob))
            + "const u16 g_pstr_at[%d] = {%s};\n" % (len(at), lst(at))
            + "const u8 g_pmenu[%d] = {%s};\n" % (len(menu_at), lst(menu_at))
            + "const u8 g_prow_x[11] = {%s};\n" % lst(dg[0x7B89:0x7B89 + 11])
            + "const s8 g_prow_y[11] = {%s};\n" % lst(nslots.sbytes(0x7B94, 11))
            + "const s8 g_pvtc[16] = {%s};\n" % lst(nslots.sbytes(0x1A1B, 16))
            + "const u8 g_pbones[%d] = {%s};\n" % (len(bones), lst(bones))
            + "const u8 g_pntypes = %d;\n" % nt

            + "#ifdef RULES_HOST\nconst u8 g_pdat[%d] = {%s};\n#endif\n" % (len(dat), lst(dat)))


# (step N7c4b) WinnerPanel's strings (ovl5:160A): MessagePanel's word, the winners' title, the separator, the
# password's format (its "%04x" written by ending.c), in ending.c's ES_ order
ENDING_STRS = (("more", 0x7CB7), ("title", 0x7E5C), ("sep", 0x7EDB), ("password", 0x7EDD))


def gending() -> str:
    """(step N7c4b) gending.c (bank 13): g_estr, NUL-ended, at g_estr_at; the format split at its "%04x" (the
    password's start, then its end)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots
    dg = nslots.dg()
    strs = [dg[off:dg.index(b"\0", off)] for _, off in ENDING_STRS]
    fmt = strs.pop()
    if fmt.count(b"%04x") != 1 or b"%" in fmt.replace(b"%04x", b""):
        raise SystemExit("nrules: WinnerPanel's format is not one \"%04x\"")
    strs += fmt.split(b"%04x")
    blob = b"".join(x + b"\0" for x in strs)
    at = [sum(len(x) + 1 for x in strs[:k]) for k in range(len(strs))]
    lst = lambda w: ", ".join(str(x) for x in w)      # noqa: E731
    return ("/* gending.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_estr[%d] = {%s};\n" % (len(blob), lst(blob))
            + "const u8 g_estr_at[%d] = {%s};\n" % (len(at), lst(at)))


# (step N7d1) the title's strings: gOptionNames' three (ds:65DE points at them) and LoadGamePanel's message; (step N7d2)
# character creation's: gStrSelectBoxPrompt, the pickers' captions, then the race, class and alignment names (src/rules/
# start.h TS_)
TITLE_STRS = (("load", 0x67A7), ("new", 0x67BE), ("exit", 0x67D1), ("unable", 0x67DE), ("prompt", 0x61CB),
              ("race", 0x623F), ("class", 0x624C), ("align", 0x625A))
TITLE_LISTS = ((0x11AD, 12), (0x11DD, 15), (0x1240, 9), (0x115D + 4 * 8, 6))   # gRaceNames, gClassNames,
# gAlignmentNames, gAbilityAbbrevs' 8 to 13 (far pointers); (step N7d2b) then DrawCharPanel's labels, the name's prompt,
# gStrBlankName, gStrPartyComplete, gStrEnteringGame
TITLE_MORE = (0x6197, 0x626C, 0x618C, 0x613D, 0x6207)


def gtitle() -> str:
    """(steps N7d1, N7d2) gtitle.c (bank 14): g_tstr, NUL-ended, at g_tstr_at (words); the 8 by 8 font (FONT8.FNT: 128
    glyphs of 8 rows, a byte a row, its high bit the left pixel); the PC's key number of each CoCo key (its matrix row *
    8 + column: tools/nui.py KEY_MAP, the kernel's I_KMAP, every key the start's); gPanels (ds:017F: x, y, width,
    height, the selected row, colour A, colour B, a byte each)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nslots
    import nui
    dg = nslots.dg()
    if [struct.unpack_from("<H", dg, 0x65DE + 4 * k)[0] for k in range(3)] != [off for _, off in TITLE_STRS[:3]]:
        raise SystemExit("nrules: gOptionNames (ds:65DE) does not point at TITLE_STRS")
    offs = [off for _, off in TITLE_STRS]
    for table, n in TITLE_LISTS:
        offs += [struct.unpack_from("<H", dg, table + 4 * k)[0] for k in range(n)]
    offs += list(TITLE_MORE)
    strs = [dg[off:dg.index(b"\0", off)] for off in offs]
    blob = b"".join(x + b"\0" for x in strs)
    at = [sum(len(x) + 1 for x in strs[:k]) for k in range(len(strs))]
    f = nui.font8()
    if (f.w, f.h, f.bpr) != (8, 8, 1):
        raise SystemExit("nrules: FONT8.FNT is not 8 by 8")
    font = b"".join(r for ch in range(128) for r in f.rows(ch))
    f6 = nui.font6()
    if (f6.w, f6.h, f6.bpr) != (6, 6, 1):
        raise SystemExit("nrules: FONT6.FNT is not 6 by 6")
    font6 = b"".join(r for ch in range(128) for r in f6.rows(ch))
    keys = [k & 0x7F for k in nui.KEY_MAP] + [0] * (64 - len(nui.KEY_MAP))
    panels = []
    for k in range(8):
        x, y, w, h, sel, a, b = struct.unpack_from("<7h", dg, 0x017F + 16 * k)
        panels += [x, y, w, h, sel, a, b]
    lst = lambda w: ", ".join(str(x) for x in w)      # noqa: E731
    import nstart
    credit = nstart.credit()                            # (after 1.2.0) the port's line, title.c t_title
    return ("/* gtitle.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_tstr[%d] = {%s};\n" % (len(blob), lst(blob))
            + "const u16 g_tstr_at[%d] = {%s};\n" % (len(at), lst(at))
            + "const u8 g_font8[%d] = {%s};\n" % (len(font), lst(font))
            + "const u8 g_font6[%d] = {%s};\n" % (len(font6), lst(font6))
            + "const u8 g_tkeys[64] = {%s};\n" % lst(keys)
            + "const u8 g_tpanels[56] = {%s};\n" % lst(panels)
            + "const char g_credit[%d] = {%s};\n" % (len(credit) + 1, lst(credit + b"\0")))


def gchargen() -> str:
    """(step N7d2) gchargen.c (bank 15): the row definitions' keys (206B:0000, 41 of them, the fifth byte); gRaceClassMasks
    and gClassAlignmentMasks (ds:6081, 6099: the low words); the icons (2084:0000: each one's m04 to m08) and their
    rectangles (2080:0000: 40 of left, top, width, height); gSelectFrameRects (ds:5482, words) and the VGA modes'
    gSelectFrameColours (ds:1CE7); (step N7d3) gStartItems (ds:60D5, item and slot words) from the four bytes before
    it (QUIRK ds:6101: a class's entry -1 reads them, the last of gClassAlignmentMasks), gClassStartItems (ds:6101),
    gClassBaseBits (ds:1231); (step N7d4) the row definitions' boxes (their first four bytes: x in columns, y, width,
    height) and the pointer's shape (SetPointerShape, ovl2:0000: gItemIcons[0], ITEMICN's first cell, 16 by 16, its
    VGA colours 0Ch to 0Fh, 0 none) for cptr.c"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nchargen
    import nslots
    dg = nslots.dg()
    rows = [nchargen.far(0x206B, 8 * i + 4, 1)[0] for i in range(41)]
    crect = b"".join(nchargen.far(0x206B, 8 * i, 4) for i in range(41))  # (step N7d4) the boxes: column, y, w, h
    import nbake
    import nui
    pointer = nslots.Shape(nui.picture("ITEMICN", nbake.Level(1)), 0, 0, 2, 16)     # (step N7d4) gItemIcons[0]
    ptr = [0 if v is None else v for v in pointer.px]
    if set(ptr) - {0, 0x0C, 0x0D, 0x0E, 0x0F}:
        raise SystemExit("nrules: the pointer's colours are not 0Ch to 0Fh")
    race = [struct.unpack_from("<I", dg, 0x6081 + 4 * k)[0] & 0xFFFF for k in range(6)]
    align = [struct.unpack_from("<I", dg, 0x6099 + 4 * k)[0] & 0xFFFF for k in range(15)]
    icons = b"".join(nchargen.far(0x2084, 9 * i + 4, 5) for i in range(17)) + nchargen.far(0x2080, 0, 160)
    rects = list(struct.unpack_from("<56H", dg, 0x5482))
    colours = dg[0x1CE7:0x1CE7 + 32]
    if (tuple(race), tuple(align)) != (nchargen.RACE_MASKS, nchargen.ALIGN_MASKS):
        raise SystemExit("nrules: the masks are not tools/nchargen.py's")
    lst = lambda w: ", ".join(str(x) for x in w)      # noqa: E731
    return ("/* gchargen.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const u8 g_crows[41] = {%s};\n" % lst(rows)
            + "const u16 g_race_masks[6] = {%s};\n" % lst(race)
            + "const u16 g_align_masks[15] = {%s};\n" % lst(align)
            + "const u8 g_icons[%d] = {%s};\n" % (len(icons), lst(icons))
            + "const u16 g_frame_rects[56] = {%s};\n" % lst(rects)
            + "const u8 g_frame_colours[32] = {%s};\n" % lst(colours)
            + "const s16 g_start_items[24] = {%s};\n" % lst(struct.unpack_from("<24h", dg, 0x60D1))
            + "const s8 g_class_start[60] = {%s};\n" % lst(nslots.sbytes(0x6101, 60))
            + "const s8 g_start_bits[15] = {%s};\n" % lst(nslots.sbytes(0x1231, 15))
            + "const u8 g_crect[164] = {%s};\n" % lst(crect)
            + "const u8 g_tptr[256] = {%s};\n" % lst(ptr))


def gchargen2() -> str:
    """(step N7d2b) gchargen2.c (bank 16): gRaceAbilityBonus (ds:5EB1, 6 by 6 words), the class rows of ds:5EF9 (the
    three start levels and the class count, 4 bytes a class), gRaceMinAbilities, gRaceMaxAbilities (ds:5F35, 5F7D: 6
    by 6), gClassMinAbilities (ds:5FC5: 15 by 6), gClassCombatGroup (ds:116E), the row definitions (206B:0000: x in
    columns, y, width, height, key), and each key number's character for the name (tools/nui.py KEY_MAP: the letters,
    digits and signs as typed; ENTER 0Dh, BREAK 1Bh, LEFT 8, RIGHT the PC's right arrow B3h)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nchargen
    import nslots
    import nui
    dg = nslots.dg()
    bonus = struct.unpack_from("<36h", dg, 0x5EB1)
    levels = dg[0x5EF9:0x5EF9 + 60]
    rmin, rmax = struct.unpack_from("<36h", dg, 0x5F35), struct.unpack_from("<36h", dg, 0x5F7D)
    cmin = struct.unpack_from("<90h", dg, 0x5FC5)
    group = [b - 256 if b > 127 else b for b in dg[0x116E:0x116E + 15]]
    rows = b"".join(nchargen.far(0x206B, 8 * i, 5) for i in range(41))
    chars = "@ABCDEFGHIJKLMNOPQRSTUVWXYZ\0\0\0\0 0123456789:;,-./"
    asc = [0] * 128
    for i, ch in enumerate(chars):
        k = nui.KEY_MAP[i] & 0x7F
        if k and ch != "\0" and ch != "@":
            asc[k] = ord(ch)
    asc[0x2B], asc[0x6E], asc[0x5C], asc[0x66] = 0x0D, 0x1B, 0x08, 0xB3
    lst = lambda w: ", ".join(str(x) for x in w)      # noqa: E731
    return ("/* gchargen2.c: written by tools/nrules.py gdata from the game's files (do not edit, never commit) */\n"
            '#include "rules.h"\n\n'
            + "const s8 g_race_bonus[36] = {%s};\n" % lst(bonus)
            + "const u8 g_start_lv[60] = {%s};\n" % lst(levels)
            + "const s16 g_race_min[36] = {%s};\n" % lst(rmin)
            + "const s16 g_race_max[36] = {%s};\n" % lst(rmax)
            + "const s16 g_class_min[90] = {%s};\n" % lst(cmin)
            + "const s8 g_cgroup[15] = {%s};\n" % lst(group)
            + "const u8 g_crowdefs[205] = {%s};\n" % lst(rows)
            + "const u8 g_kascii[128] = {%s};\n" % lst(asc))


def cmd_gdata(o: str) -> int:
    rd = Path(o) / "rules"
    rd.mkdir(parents=True, exist_ok=True)
    gen = [("gdata.c", gdata()), ("gnames.c", gnames()), ("gfloor.c", gfloor()), ("gmons.c", gmons()),
           ("glevels.c", glevels()), ("gcombat.c", gcombat())] + list(zip(("gspell.c", "gspell2.c"), gspell_split()))
    gen += list(zip(("gcamp.c", "gcampc.c"), gcamp())) + [("gslots.c", gslots()), ("gfly.c", gfly())]
    gen += list(zip(("gburst.c", "gflash.c", "gposx.c"), gburst())) + [("gkeys.c", gkeys()), ("gwall.c", gwall())]
    gen += [("gpanel.c", gpanel()), ("gending.c", gending()), ("gtitle.c", gtitle()), ("gchargen.c", gchargen()),
            ("gchargen2.c", gchargen2())]
    import nsound                               # (step N8a) the dungeon's sound: the map and the songs' addresses
    gen.append(("gsnd.c", nsound.gsnd_c()))
    dat = Path(o) / "PANELS.DAT"                # (step N7c1) the card's fourteenth file
    if not dat.exists() or dat.read_bytes() != panels_dat():
        dat.write_bytes(panels_dat())
    if (Path(o) / "level.inc").exists():
        gen.append(("glevel.h", glevel(Path(o))))
    for name, text in gen:
        f = rd / name
        if not f.exists() or f.read_text() != text:
            f.write_text(text)
    return 0


def cmd_host() -> int:
    HOST.parent.mkdir(parents=True, exist_ok=True)
    cmd_gdata(str(HOST.parent.parent))
    src = (sorted(str(p) for p in (ROOT / "src" / "rules").glob("*.c"))
           + [str(HOST.parent / (g + ".c")) for g in GENERATED] + [str(ROOT / "src/rules/host/main.c")])
    subprocess.run(["cc", "-std=c99", "-O1", "-Wall", "-Wno-unused-function", "-DRULES_HOST", "-I", str(ROOT / "src" / "rules"),
                    "-o", str(HOST)] + src, check=True)
    return 0


def host(*args) -> str:
    return subprocess.run([str(HOST)] + [str(a) for a in args], check=True, capture_output=True, text=True).stdout


def cmd_ref(count: int) -> int:
    cmd_host()
    r = subprocess.run([str(HOST), "ref", str(count)], capture_output=True, text=True)
    print("nrules: " + r.stdout.strip())
    return r.returncode


def cmd_sync() -> int:
    """r_sync's tables (the host build) against the baker's model of them (tools/nui.py member_record,
    inventory_record, info_record and the party's flags), on the fixture save and tools/hostshots.py's edited
    saves (every status, every place full, the quivers, the bar graphs, three classes, seven-digit experience)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake as nb
    import nui
    import nsave
    import hostshots

    cmd_host()
    base = (ROOT.parent.parent / "eob" / "EOBDATA.SAV").read_bytes()
    saves = {"fixture": base, "inventory": hostshots.inventory_save(base, 0), "inventory-bars":
             hostshots.inventory_save(base, 1), "info": hostshots.info_save(base, 0), "info-bars":
             hostshots.info_save(base, 1)}
    lv = nb.Level(1)
    bad = 0
    for name, save in saves.items():
        g = nui.Game(lv, save)
        want = (b"".join(nui.member_record(g, w) for w in range(6))
                + bytes([g.spell_flags, g.bar_graphs_on, g.moving_member & 0xFF, nui.prefs_byte(g)]))
        want = [want, b"".join(nui.inventory_record(g, w) for w in range(6)),
                b"".join(nui.info_record(g, w) for w in range(6))]
        st = HOST.parent / ("sync-%s.st" % name)
        st.write_bytes(bytes(nsave.state(save)))
        got = [bytes.fromhex(h) for h in host("sync", st).split()]
        for table, w, gt in zip(("party", "inventories", "information"), want, got):
            if w != gt:
                bad += 1
                k = next(i for i in range(min(len(w), len(gt)) + 1) if i >= min(len(w), len(gt)) or w[i] != gt[i])
                print("nrules: %s: the %s table's byte %d is %s, the model's %s"
                      % (name, table, k, gt[k:k + 1].hex() or "missing", w[k:k + 1].hex() or "missing"))
    print("nrules: r_sync on %d saves (%s): %d of %d tables differ from the model's"
          % (len(saves), ", ".join(saves), bad, 3 * len(saves)))
    return 1 if bad else 0


def cmd_names() -> int:
    """r_item_name (the host build) against the model's DrawItemName (tools/nui.py item_name) on every item of the
    fixture save, and of it with every item identified (flags bit 6) and given values (-3 to 9 for weapons and
    armour, 0 to 12 for the rest: every kind's branch, cursed included, the scrolls', rings', potions' and wands'
    names)"""
    import struct as st
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake as nb
    import nui
    import nsave

    cmd_host()
    base = (ROOT.parent.parent / "eob" / "EOBDATA.SAV").read_bytes()
    lv = nb.Level(1)
    g0 = nui.Game(lv, base)
    ided = bytearray(base)
    for i in range(500):
        o = 0x5F2 + 14 * i
        ided[o + 2] |= 0x40
        # values below 0 only where they mean cursed: the scrolls', rings', potions' and wands' index tables (no
        # item of the game has a value below 0 there; the PC reads before its tables)
        cls = g0.types[base[o + 4]][14] & 0x7F if base[o + 4] < len(g0.types) else 0
        ided[o + 13] = (((i % 13) - 3) if cls < 4 else i % 13) & 0xFF
    bad = n = 0
    for name, save in (("fixture", base), ("identified", bytes(ided))):
        g = nui.Game(lv, save)
        stf = HOST.parent / ("names-%s.st" % name)
        stf.write_bytes(bytes(nsave.state(save)))
        got = {}
        for ln in host("names", stf).splitlines():
            k, _, nm = ln.partition(" ")
            got[int(k)] = nm.encode("latin-1")
        for i in range(1, 500):
            try:
                want = nui.item_name(g, i)
            except (IndexError, ValueError):
                continue                        # a record whose indexes leave the tables (free records)
            n += 1
            if got.get(i) != want:
                bad += 1
                if bad <= 10:
                    print("nrules: %s: item %d is %r, the model's %r" % (name, i, got.get(i), want))
    print("nrules: r_item_name on %d items: %d differ from the model's DrawItemName" % (n, bad))
    return 1 if bad else 0


def cmd_timed(path: str, fixture: Path) -> int:
    """(step N5c) the clock on the CoCo: its rate (lua/n1.lua N1_TIMED: the ticks counted while it ran 10 s of the
    machine's time, within a tick of 18.2065 a second) and r_ttest's words against the host build's"""
    rows = [ln.split() for ln in Path(path).read_text().splitlines() if ln.strip()]
    if len(rows) != 2 or rows[0][0] != "clock":
        print("nrules: %s is not the clock's check" % path)
        return 1
    bad = 0
    n, secs = int(rows[0][1]), float(rows[0][2])
    if abs(n - 18.2065 * secs) > 1.5:
        print("nrules: the CoCo's clock counted %d ticks in %.2f s, not %.1f" % (n, secs, 18.2065 * secs))
        bad += 1
    want = host("ttest", "%08x" % TIMED, fixture).split()[:83]
    got = rows[1][1:]
    if rows[1][0] != "%08x" % TIMED or got != want:
        k = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
        print("nrules: the clock's check: the CoCo's word %d is %s, the host's %s"
              % (k, got[k] if k < len(got) else "missing", want[k] if k < len(want) else "missing"))
        bad += 1
    print("nrules: the CoCo's clock %d ticks in %.2f s (%.3f a second); its timed effects (%d words) %s the host "
          "build's" % (n, secs, n / secs, len(got), "differ from" if bad else "the same as"))
    return 1 if bad else 0


def cmd_mtest(path: str, fixture: Path) -> int:
    """(step N5d) the monsters on the CoCo (lua/n1.lua, after the clock's check: src/rules/monst.c r_mtest on level 1)
    against the host build's on the CoCo's maze and wall flags, from the same random state, the view's cells the
    CoCo's (its first 15 words)"""
    row = Path(path).read_text().split()
    if len(row) != 4 + 116:
        print("nrules: %s is not the monsters' check" % path)
        return 1
    st, dc, mz, fl, got = row[0], int(row[1]), bytes.fromhex(row[2]), bytes.fromhex(row[3]), row[4:]
    lvf = fixture.parent / "mtest-level.bin"
    lvf.write_bytes(mz + fl)
    os.environ["LEVD_LEVELS"] = str(lvtab(HOST.parent / "levels.bin"))   # (step N6d) the walls' handlers
    want = host("mtest", st, fixture, lvf, str(dc), " ".join(got[:15])).split()
    bad = 0
    if got[15:116] != want[15:116]:
        k = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b and i >= 15)
        print("nrules: the monsters' check: the CoCo's word %d is %s, the host's %s" % (k, got[k], want[k]))
        bad += 1
    moved = sum(1 for i in range(30) if got[15 + 3 * i] != "0000")
    print("nrules: the CoCo's monsters (%d of them, 48 updates) and the party's blows %s the host build's; %s views "
          "drawn from the rules" % (moved, "differ from" if bad else "the same as", want[-2] if len(want) > 117 else "?"))
    return 1 if bad else 0


def lvtab(path: Path) -> Path:
    """(step N6c) the twelve levels as their files have them, for the host build (src/rules/host/main.c hl_load): each
    level's maze (4,096 bytes: L_MAZE), its wall types' flags (256: L_FLAGS) and its INF (7,500: gLevelInf)"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake

    out = b""
    for n in range(1, 13):
        lv = nbake.Level(n)
        out += bytes(lv.maze) + bytes(lv.flags).ljust(256, b"\0")[:256] + inf_plus(n).ljust(INF_SECTORS * 436, b"\0")
    if not path.exists() or path.read_bytes() != out:
        path.write_bytes(out)
    return path


def cmd_saves(path: str, card: str) -> int:
    """(step N7a) the save's check (lua/n1.lua N1_SAVES): the state's digests (src/rules/save.c r_gtest) after the save
    and after the load the same, and the card read back after the session (tools/card.py extract) holding that state:
    SAVE.DAT's members (less their timers), header, items, options and spell items' types, SAVELV.DAT's slot of the
    level its maze and monsters; LEVELS.TMP the saved levels again (the load copied them back)"""
    words = {}
    for ln in Path(path).read_text().splitlines():
        p = ln.split()
        words[p[0]] = [int(w, 16) for w in p[1:]]
    if "SAVED" not in words or "LOADED" not in words:
        print("nrules: the save's check made no digests")
        return 1

    def dsum(b):
        return sum(v * ((k >> 2) + 1) for k, v in enumerate(b)) & 0xFFFF

    st = Path(card, "SAVE.DAT").read_bytes()
    chars = b"".join(st[243 * i:243 * i + 0xAD] + st[243 * i + 0xD5:243 * (i + 1)] for i in range(6))
    lvs, tmp = Path(card, "SAVELV.DAT").read_bytes(), Path(card, "LEVELS.TMP").read_bytes()
    a, b = words["SAVED"], words["LOADED"]
    lv = a[7] & 0xFF
    slot = lvs[(lv - 1) * 5120:lv * 5120]
    card_w = [dsum(chars), dsum(st[0x5B2:0x5F2]), dsum(st[0x5F2:0x214A]), dsum(st[0x214A:0x21AD]), dsum(slot[:4096]),
              dsum(slot[4096:4096 + 840])]
    bad = []
    names = ("the members", "the header", "the items", "the options and spell items", "the maze", "the monsters",
             "the party's cell", "its facing and level")
    for k in range(8):
        if a[k] != b[k]:
            bad.append("%s %04x after the save, %04x after the load" % (names[k], a[k], b[k]))
    for k in range(6):
        if card_w[k] != a[k]:
            bad.append("%s %04x on the card, %04x in memory" % (names[k], card_w[k], a[k]))
    if lvs[:len(tmp)] != tmp:
        bad.append("LEVELS.TMP is not the saved levels after the load")
    for x in bad:
        print("nrules: the save's check: " + x)
    print("nrules: Save Game and Load Game on the CoCo: the state after the load %s the state saved (level %d, cell "
          "%d), the card's SAVE.DAT and SAVELV.DAT %s" % ("NOT" if any("after the load" in x for x in bad) else "the same as",
                                                          lv, a[6], "differ" if bad else "hold it"))
    return 1 if bad else 0


def cmd_scribe(path: str, spec: str) -> int:
    """(step N7b) Scribe Scrolls on the CoCo (lua/n1.lua N1_SCRIBE): member 3's book after it has the scrolls' spells
    too, the other books are as before, the scrolls are gone from member 0's hands"""
    w = {}
    for ln in Path(path).read_text().splitlines():
        p = ln.split()
        w[p[0]] = [int(x, 16) for x in p[1:]]
    if "BEFORE" not in w or "AFTER" not in w:
        print("nrules: Scribe Scrolls' check made no records")
        return 1
    books = {k: [(v[2 * i] << 16) | v[2 * i + 1] for i in range(6)] for k, v in w.items()}
    want = list(books["BEFORE"])
    for t in spec.split():
        want[3] |= 1 << (int(t.split(":")[2]) - 1)
    bad = []
    if books["AFTER"] != want:
        bad.append("the books %s, the rule %s" % (["%x" % b for b in books["AFTER"]], ["%x" % b for b in want]))
    if w["AFTER"][12:14] != [0, 0]:
        bad.append("member 0's hands hold %d and %d" % tuple(w["AFTER"][12:14]))
    for b in bad:
        print("nrules: Scribe Scrolls on the CoCo: " + b)
    print("nrules: Scribe Scrolls on the CoCo: member 3's book %x to %x, the scrolls %s" % (
        books["BEFORE"][3], books["AFTER"][3], "gone" if not bad else "NOT as the rule"))
    return 1 if bad or sprows(path) else 0


def sprows(path: str) -> int:
    """(after the host's second play) the spell panel's rows on the CoCo (src/rules/spellui.c r_spell_rows, r_htest 143;
    lua/n1.lua SPROWS lines): for each book and level, each row the name of its slot's spell (gNameTable: the mage's
    v, the cleric's 26 + v; a slot below 0 empty), at most 18 letters, then ABORT SPELL, as DrawSpellPanel shows them"""
    names = spell_names()
    n, bad, named = 0, [], 0
    for ln in Path(path).read_text().splitlines():
        p = ln.split()
        if not p or p[0] != "SPROWS":
            continue
        who, cl, lv = int(p[1]), int(p[2]), int(p[3])
        b = b"".join(int(x, 16).to_bytes(2, "big") for x in p[4:])
        book = [x - 256 if x > 127 else x for x in b[:6]]
        rows = b[8:].split(b"\0")[:7]
        want = [(names[26 + v] if cl else names[v])[:18] if v >= 0 else b"" for v in book] + [b"ABORT SPELL"]
        n += 1
        named += sum(1 for r in want[:6] if r)
        if rows != want or b[6] != lv:
            bad.append("member %d %s level %d: %r, the rule %r" % (who, "cleric" if cl else "mage", lv + 1, rows, want))
    for x in bad:
        print("nrules: the spell panel's rows: " + x)
    print("nrules: the spell panel's rows on the CoCo: %d books and levels (%d names), %d not the rule" % (
        n, named, len(bad)))
    if named == 0:
        print("nrules: the spell panel's rows: no row named a spell")
    return 1 if bad or n == 0 or named == 0 else 0


def cmd_panels(path: str) -> int:
    """(step N7c1) the event panels on the CoCo (lua/n1.lua N1_PANELS, tools/n1check.py PANELS): after level 4's,
    Taghor is member 4 and gGameFlags has 2000h and 4000h (talked to, tended); after level 5's, Dohrum is member 5 and
    the flags have 8000h and 10000h (the proposal heard, helped)"""
    want = {4: (4, b"Tagh", 0x6000), 5: (5, b"Dohr", 0x18000)}
    bad, seen = [], set()
    for ln in Path(path).read_text().splitlines():
        p = ln.split()
        if p[0] == "DROP":                      # (step N7c3) Drop Character of member 5 after them: not alive
            w = [int(x, 16) for x in p[1:]]
            if w[2 + 3 * 5] & 1:
                bad.append("member 5 is alive after Drop Character")
            print("nrules: Drop Character on the CoCo: member 5 %s" % ("still there" if w[17] & 1 else "dropped"))
            seen.add("drop")
            continue
        lv, w = int(p[0]), [int(x, 16) for x in p[1:]]
        flags = (w[0] << 16) | w[1]
        names = [bytes([w[3 + 3 * i] >> 8, w[3 + 3 * i] & 0xFF, w[4 + 3 * i] >> 8, w[4 + 3 * i] & 0xFF])
                 for i in range(6)]
        alive = [w[2 + 3 * i] & 1 for i in range(6)]
        seen.add(lv)
        who, name, f = want.get(lv, (None, None, 0))
        if who is not None and (not alive[who] or names[who] != name):
            bad.append("after level %d's panel member %d is %s (%s), not %s" % (lv, who, names[who],
                                                                             "alive" if alive[who] else "not alive",
                                                                             name.decode()))
        if flags & f != f:
            bad.append("after level %d's panel the game flags are %08x, without %x" % (lv, flags, f))
        print("nrules: the panel on level %d on the CoCo: the party %s, the game flags %08x" % (
            lv, ", ".join(n.rstrip(b"\0").decode("latin-1") for n, a in zip(names, alive) if a), flags))
    if seen != set(want) | {"drop"}:
        bad.append("the panels' records are for %s" % sorted(str(x) for x in seen))
    for b in bad:
        print("nrules: the panels on the CoCo: " + b)
    return 1 if bad else 0


def cmd_stest(path: str) -> int:
    """(step N6) the scripts on the CoCo (lua/n1.lua N1_STEST, a session of its own from the boot: src/rules/script.c
    r_stest on each level in turn, the clock stopped) against the host build's from the saved game the CoCo booted,
    on the CoCo's mazes and wall flags as each level's pack has them, the INFs the game's own files"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nsave

    cmd_host()
    fixture = HOST.parent / "fixture.st"
    fixture.write_bytes(bytes(nsave.state((ROOT.parent.parent / "eob" / "EOBDATA.SAV").read_bytes())))
    rows = [ln.split() for ln in Path(path).read_text().splitlines() if ln.strip()]
    if len(rows) != 12 or any(len(r) != 4 + 14 for r in rows):
        print("nrules: %s is not the scripts' check (%d rows)" % (path, len(rows)))
        return 1
    lvs = HOST.parent / "stest-levels.bin"
    lvs.write_bytes(b"".join(bytes.fromhex(r[2]) + bytes.fromhex(r[3]) + int(r[1]).to_bytes(2, "big") for r in rows))
    slots = HOST.parent / "stest-slots.bin"
    slots.write_bytes(nsave.levels((ROOT.parent.parent / "eob" / "EOBDATA.SAV").read_bytes(), host=True))
    want = [ln.split() for ln in host("stest", "%08x" % STEST, fixture, lvtab(HOST.parent / "levels.bin"), slots,
                                      lvs).splitlines()]
    bad = runs = 0
    for row, w in zip(rows, want):
        got = row[4:]
        if got != w[1:]:
            k = next(i for i, (a, b) in enumerate(zip(got, w[1:])) if a != b)
            print("nrules: the scripts' check on level %s: %s %s on the CoCo, %s on the host build"
                  % (row[0], STEST_WORDS[k], got[k], w[1 + k]))
            bad += 1
        runs += int(got[3], 16)
    print("nrules: the scripts on the CoCo, twelve levels (%d scripts run; the INFs read from the card), %s the host "
          "build's" % (runs, "%d differ from" % bad if bad else "the same as"))
    return 1 if bad else 0


def cmd_check(path: str, timed: str | None = None, mtest: str | None = None) -> int:
    sys.path.insert(0, str(ROOT / "tools"))
    import nsave

    cmd_host()
    fixture = HOST.parent / "fixture.st"           # the saved game the CoCo reads at boot (SAVE.DAT), the PC's order
    fixture.write_bytes(bytes(nsave.state((ROOT.parent.parent / "eob" / "EOBDATA.SAV").read_bytes())))
    rows = [ln.split() for ln in Path(path).read_text().splitlines() if ln.strip()]
    if len(rows) != len(SPECS):
        print("nrules: %d checks in %s, %d asked for" % (len(rows), path, len(SPECS)))
        return 1
    bad = rolls = 0
    for (state, n), row in zip(SPECS, rows):
        if n == PTEST:
            what = "the party"
            want = host("ptest", "%08x" % state, row[2], fixture).split()
            got = row[3:]
        else:
            what = "%d rolls" % n
            rolls += n
            want = host("dice", "%08x" % state, n).split()
            got = row[2:]
        if row[0] != "%08x" % state or int(row[1]) != n or got != want:
            bad += 1
            k = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            print("nrules: state %08x, %s: the CoCo's word %d is %s, the host's %s"
                  % (state, what, k, got[k] if k < len(got) else "missing", want[k] if k < len(want) else "missing"))
    print("nrules: %d checks on the CoCo (%d rolls of the dice; the party wounded and healed), %d differ from the "
          "host build" % (len(rows), rolls, bad))
    if timed is not None:
        bad += cmd_timed(timed, fixture)
    if mtest is not None:
        bad += cmd_mtest(mtest, fixture)
    return 1 if bad else 0


def main(argv) -> int:
    what = argv[1] if len(argv) > 1 else ""
    if what == "files":
        return cmd_files()
    if what == "split" and len(argv) == 3:
        return cmd_split(argv[2])
    if what == "plant" and len(argv) == 3:
        return cmd_plant(argv[2])
    if what == "map" and len(argv) == 3:
        return cmd_map(argv[2])
    if what == "banks" and len(argv) == 3:
        print(" ".join("%02X:%04X=%s/RULES-%02X.BIN" % (b[1], b[2], argv[2], b[1]) for b in BANKS
                       if b[1] not in CARD_BANKS))
        return 0
    if what == "gdata" and len(argv) == 3:
        return cmd_gdata(argv[2])
    if what == "levmon" and len(argv) == 3:
        return cmd_levmon(argv[2])
    if what == "host":
        return cmd_host()
    if what == "sync":
        return cmd_sync()
    if what == "names":
        return cmd_names()
    if what == "ref":
        return cmd_ref(int(argv[2]) if len(argv) > 2 else 20000)
    if what == "specs":
        print(" ".join("%08x,%d" % s for s in SPECS))
        return 0
    if what == "timed":
        print("%08x" % TIMED)
        return 0
    if what == "stest" and len(argv) == 2:
        print("%08x" % STEST)
        return 0
    if what == "stest" and len(argv) == 3:
        return cmd_stest(argv[2])
    if what == "saves" and len(argv) == 4:
        return cmd_saves(argv[2], argv[3])
    if what == "scribe" and len(argv) == 4:
        return cmd_scribe(argv[2], argv[3])
    if what == "panels" and len(argv) == 3:
        return cmd_panels(argv[2])
    if what == "check" and len(argv) in (3, 4, 5):
        return cmd_check(argv[2], argv[3] if len(argv) >= 4 else None, argv[4] if len(argv) == 5 else None)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
