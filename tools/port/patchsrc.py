#!/usr/bin/env python3
"""patchsrc.py: patched copies of the units of src/ the port changes on purpose (port/patches/README.md).

  patchsrc.py OUT_DIR [PATCH...]

Copies each unit a patch names (its `+++ b/UNIT.C` lines), and EOB.H, into OUT_DIR and applies the patches there with
no fuzz, so a change in src/ under a patch fails. OUT_DIR is made again each time; src/ is not changed. tc2c reads the
copy in place of src/'s file (the same stem, so its literals and its addresses are the same).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    out, patches = Path(argv[0]), [Path(p).resolve() for p in argv[1:]]
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    units = {u for p in patches for u in re.findall(r"^\+\+\+ b/(\S+)", p.read_text(encoding="latin-1"), re.M)}
    for u in sorted(units | {"EOB.H"}):
        shutil.copyfile(ROOT / "src" / u, out / u)
    for p in patches:
        r = subprocess.run(["patch", "-p1", "--fuzz=0", "--no-backup-if-mismatch", "-i", str(p)], cwd=out, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("patchsrc: %s does not apply: refresh it against src/\n%s" % (p.name, r.stdout + r.stderr))
    return 0


if __name__ == "__main__":
    sys.exit(main())
