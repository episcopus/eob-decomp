#!/usr/bin/env python3
"""ncard.py (step N9a): the game on the CompactFlash card of a SuperIDE (or Glenside IDE) that HDB-DOS also uses,
after the poolrad port's tools/ide_card.py (its step 8.12, which played on the owner's CoCo 3 at the first try).

  ncard.py pack BOOT.DSK CARD.IMG OUT.IMG --hdb-offset N --drive D --slot S    (scripts/n1.sh card) the card file
  ncard.py map DEVICE                  read only: which of the 256 HDB-DOS drives hold something; a free run for the game
  ncard.py check DEVICE [FILE]         read only: is this the card, and is the game's place free (or an older build)?
  ncard.py write DEVICE [FILE] --yes   the same checks, then FILE written at its place and read back
  ncard.py saves DEVICE|FILE           read only: the saved game on the card (or in a card file)
  ncard.py pull DEVICE|FILE --to DIR   read only: the card's saved game as SAVE.DAT, SAVELV.DAT and the PC's EOBDATA.SAV

FILE defaults to build/card/EOBIDE.IMG, with build/card/ide.env beside it (the place the build put in the game).

The card is a run of 512-byte sectors. HDB-DOS keeps 256 virtual floppy disks of 630 sectors from the card's HDB-DOS
offset (the SuperIDE sheet's 256 MB card: $052DDC = 339,420; 339,420 + 256 * 630 = 500,700, the card's sectors), each
256-byte sector in the first half of a card sector (the HDB-DOS manual, section 4). The game takes a run of drives
nobody uses (default 210 on: the poolrad port has 200 to 205): the first is a disk HDB-DOS reads, with BOOT.BIN
(`DIR 210`, `LOADM"BOOT:210":EXEC`), and the card image (tools/card.py, "EOBK") fills the next ones, its sector 0 at
the first sector of drive D + 1. That sector is built into the game (src/kern/ide.asm CARD_BASEH, CARD_BASEL), so this
tool writes only where the build said and refuses another place; the game's own driver reads the image, never HDB-DOS.

What `check` looks at, and `write` refuses without --force:
  * the card's size against offset + 256 * 630 (another size has another offset: --hdb-offset and a build for it);
  * a drive the owner uses (--ref-drive, default 4: HDB-DOS's disk on the SuperIDE sheet) has an RS-DOS directory
    where HDB-DOS keeps it, which proves the offset;
  * every sector of the game's drives is all zeros, all $FF (DSKINI's), an empty formatted disk, already the file's,
    or an older build of this game (drive D a disk with BOOT/BIN and drive D + 1 starting "EOBK"): anything else is
    somebody's data.

An update (an older build at the place) keeps the card's saved game: SAVE.DAT and SAVELV.DAT (src/rules/save.c) and
SAVE.DAT's "there" flag are copied from the old image into the new one before it is written (--fresh-saves takes the
build's own). The saved game is the state as the CoCo keeps it in memory, so a build whose state changed cannot read an
older one: then --fresh-saves, or pull it first and give it to the build (scripts/n1.sh card SAVE=EOBDATA.SAV).

DEVICE is the whole card as the computer sees it (macOS: /dev/rdiskN after `diskutil unmountDisk /dev/diskN`, under
sudo; Linux /dev/sdX); a file of the card's size works too, for a try.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
from pathlib import Path

SEC = 512
DRIVE = 630                     # an HDB-DOS drive: 35 tracks of 18 sectors
HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE.parent / "build" / "card" / "EOBIDE.IMG"
FAT = 17 * 18 + 1               # track 17 sector 2: the allocation table (68 granules, $FF free)
DIRS = range(17 * 18 + 2, 17 * 18 + 11)     # track 17 sectors 3 to 11: the directory, 8 entries of 32 bytes a sector
NDIR = 32                       # the card image's directory (tools/card.py): sectors 1 and 2, 32 bytes an entry
KEEP = ("SAVE.DAT", "SAVELV.DAT")   # the saved game's files (src/rules/save.c F_SAVE, F_SAVELV)


# ---- the card file ---------------------------------------------------------------------------------------------

def drive_of_dsk(dsk: bytes) -> bytes:
    """a 35-track RS-DOS disk file as an HDB-DOS drive: each 256-byte sector in the first half of a card sector"""
    if len(dsk) != DRIVE * 256:
        raise SystemExit("ncard: %d bytes is not a 35-track disk" % len(dsk))
    return b"".join(dsk[k * 256:(k + 1) * 256] + bytes(256) for k in range(DRIVE))


def dsk_of_drive(d: bytes) -> bytes:
    return b"".join(d[k * SEC:k * SEC + 256] for k in range(DRIVE))


def entries(img: bytes) -> dict:
    """the card image's directory: name -> (entry index, first sector, length, room in sectors, flags)"""
    if img[0:4] != b"EOBK" or img[4] != 2:
        return {}
    out = {}
    for i in range(NDIR):
        e = img[SEC + i * 32:SEC + (i + 1) * 32]
        name = e[0:12].rstrip(b"\0").decode("ascii", "replace")
        if name:
            start, length, cap = struct.unpack(">IIH", e[12:22])
            out[name] = (i, start, length, cap, e[22])
    return out


def pack(a) -> int:
    boot = Path(a.boot).read_bytes()
    card = Path(a.card).read_bytes()
    if card[0:4] != b"EOBK":
        raise SystemExit("ncard: %s is not a card image" % a.card)
    nimg = -(-len(card) // (DRIVE * SEC))
    out = drive_of_dsk(boot) + card.ljust(nimg * DRIVE * SEC, b"\0")
    Path(a.out).write_bytes(out)
    base = a.hdb_offset + (a.drive + 1) * DRIVE
    env = {"IDE_HDB_OFFSET": a.hdb_offset, "IDE_DRIVE": a.drive, "IDE_SLOT": a.slot, "IDE_DRIVES": nimg + 1,
           "IDE_LBA0": a.hdb_offset + a.drive * DRIVE, "CARD_BASE": base}
    Path(a.out).with_name("ide.env").write_text("".join("%s=%d\n" % kv for kv in env.items()))
    back = Path(a.out).read_bytes()             # the file again, both ways: the boot drive is the disk, the rest the image
    assert dsk_of_drive(back[:DRIVE * SEC]) == boot and back[DRIVE * SEC:DRIVE * SEC + len(card)] == card
    print("ncard: %s: boot drive %d (BOOT.BIN), the image in drives %d to %d from card sector %d ($%06X); "
          "Multi-Pak slot %d" % (a.out, a.drive, a.drive + 1, a.drive + nimg, base, base, a.slot))
    return 0


# ---- the card ----------------------------------------------------------------------------------------------------

def size_of(fd) -> int:
    n = os.lseek(fd, 0, os.SEEK_END)
    if n == 0:
        sys.stderr.write("note: the device's size is not known (a raw disk of macOS may not say): no size check\n")
    return n // SEC


def read(fd, lba, n) -> bytes:
    return os.pread(fd, n * SEC, lba * SEC)


def printable(b) -> bool:
    return all(0x20 <= c < 0x7F for c in b)


def names(fd, lba) -> list:
    """the RS-DOS directory of the drive at card sector lba (its first sector of directory)"""
    s = read(fd, lba + DIRS[0], 1)[:256]
    out = []
    for e in range(8):
        ent = s[e * 32:e * 32 + 32]
        if len(ent) == 32 and ent[0] not in (0, 0xFF) and printable(ent[:8]) and printable(ent[8:11]):
            out.append(ent[:8].decode().rstrip() + "/" + ent[8:11].decode().rstrip())
    return out


def uniform(s) -> bool:
    return s.count(s[0]) == SEC and s[0] in (0, 0xFF)


def drive_info(fd, lba):
    d = read(fd, lba, DRIVE)
    if len(d) < DRIVE * SEC:
        return None
    sec = lambda k: d[k * SEC:(k + 1) * SEC]
    odd = [k for k in range(DRIVE) if not uniform(sec(k))]
    empty = sec(FAT)[:68] == b"\xff" * 68 and all(sec(k)[e * 32] in (0, 0xFF) for k in DIRS for e in range(8))
    return {"odd": odd, "empty": empty, "data": d}


def state(info, content=None) -> str:
    if info is None:
        return "short"
    if content is not None and info["data"] == content:
        return "ours"
    if not info["odd"]:
        return "blank"
    return "empty" if info["empty"] else "used"


def describe(info) -> str:
    return ", ".join("t%d s%d %s" % (k // 18, k % 18 + 1, info["data"][k * SEC:k * SEC + 8].hex())
                     for k in info["odd"][:4]) + (" ..." if len(info["odd"]) > 4 else "")


def previous(fd, lba0) -> int | None:
    """an older build at lba0 (its boot drive has BOOT/BIN, the next drive starts "EOBK"): its drives, the boot drive
    and the image's to its last file's room; else None"""
    if "BOOT/BIN" not in names(fd, lba0):
        return None
    e = entries(read(fd, lba0 + DRIVE, 3))
    if not e:
        return None
    end = max(s + cap for _i, s, _ln, cap, _fl in e.values())
    return 1 + -(-end // DRIVE)


def region(fd, lba0, n, content, first, old) -> str:
    seen, nprev = set(), 0
    for i in range(n):
        info = drive_info(fd, lba0 + i * DRIVE)
        st = state(info, None if content is None else content[i * DRIVE * SEC:(i + 1) * DRIVE * SEC])
        if st == "used" and old is not None and i < old:
            st = "previous"                     # (an older build's drives: its boot disk and image, written by us)
            nprev += 1
        seen.add(st)
        if st in ("used", "short"):
            return "drive %d (card sector %d) is %s: %s" % (first + i, lba0 + i * DRIVE,
                                                           "in use" if st == "used" else "past the card's end",
                                                           describe(info) if info else "")
    if "previous" in seen:
        return "previous build of the game (%d of its drives replaced)" % nprev
    return "ours" if seen == {"ours"} else "free (%s)" % ", ".join(sorted(seen))


def env_of(path: Path) -> dict:
    p = path.with_name("ide.env")
    if not p.exists():
        raise SystemExit("ncard: %s is not there: the card file comes from scripts/n1.sh card (make n1-card)" % p)
    return {k: int(v) for k, v in (ln.split("=", 1) for ln in p.read_text().split())}


def old_image(fd, lba0, drives) -> bytes:
    """the card image of the build at lba0 (drives: the run, its boot drive included)"""
    return read(fd, lba0 + DRIVE, (drives - 1) * DRIVE)


def carry_saves(new: bytearray, old: bytes) -> list:
    """the saved game of the old image into the new one (both from their sector 0); lines that say what"""
    en, eo = entries(bytes(new[:3 * SEC])), entries(old[:3 * SEC])
    out = []
    for name in KEEP:
        if name not in en or name not in eo:
            raise SystemExit("ncard: %s is not in both images' directories" % name)
        i, s, ln, cap, fl = en[name]
        _io, so, lno, capo, flo = eo[name]
        if lno > cap * SEC:
            raise SystemExit("ncard: the card's %s (%d bytes) does not fit the build's room (%d sectors)" % (name, lno, cap))
        new[s * SEC:(s + cap) * SEC] = old[so * SEC:(so + min(cap, capo)) * SEC].ljust(cap * SEC, b"\0")
        e = SEC + i * 32
        new[e + 16:e + 20] = struct.pack(">I", lno)
        new[e + 22] = (new[e + 22] & ~1) | (flo & 1)
        out.append("%s: %d bytes%s" % (name, lno, "" if flo & 1 else " (not there: no saved game yet)"))
    return out


def save_of(img: bytes):
    """(SAVE.DAT, SAVELV.DAT, there) of a card image"""
    e = entries(img[:3 * SEC])
    if not e:
        raise SystemExit("ncard: no card image there")
    s, lv = e["SAVE.DAT"], e["SAVELV.DAT"]
    return img[s[1] * SEC:s[1] * SEC + s[2]], img[lv[1] * SEC:lv[1] * SEC + lv[2]], bool(s[4] & 1)


def image_at(fd, a) -> tuple:
    """the card image on DEVICE (the game's place from the file's ide.env) or in a card file; and what it is"""
    h = read(fd, DRIVE, 1)
    if h[0:4] == b"EOBK" and size_of(fd) < 64 * DRIVE:                  # a card file (EOBIDE.IMG)
        return read(fd, DRIVE, size_of(fd) - DRIVE), "%s: a card file" % a.device
    env = env_of(Path(a.file))
    lba0 = env["IDE_LBA0"]
    n = previous(fd, lba0)
    if n is None:
        raise SystemExit("ncard: no build of the game at drive %d of %s" % (env["IDE_DRIVE"], a.device))
    return old_image(fd, lba0, n), "%s: the game at drive %d" % (a.device, env["IDE_DRIVE"])


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["pack", "map", "check", "write", "saves", "pull"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--hdb-offset", type=int)
    ap.add_argument("--drive", type=int)
    ap.add_argument("--slot", type=int, default=1)
    ap.add_argument("--drives", type=int, help="map: the run of free drives to look for (default the build's)")
    ap.add_argument("--ref-drive", type=int, default=4, help="a drive the owner uses, to prove the offset (default 4)")
    ap.add_argument("--yes", action="store_true", help="write: really write")
    ap.add_argument("--force", action="store_true", help="write although a check says no (the drives' data is lost)")
    ap.add_argument("--fresh-saves", action="store_true", help="update: the build's saved game, not the card's")
    ap.add_argument("--to", help="pull: the folder for the files")
    a = ap.parse_args(argv)
    if a.cmd == "pack":
        if len(a.args) != 3 or a.hdb_offset is None or a.drive is None:
            ap.error("pack BOOT.DSK CARD.IMG OUT.IMG --hdb-offset N --drive D [--slot S]")
        a.boot, a.card, a.out = a.args
        return pack(a)
    if not a.args:
        ap.error("say the card: /dev/rdiskN (macOS, under sudo), or a file")
    a.device = a.args[0]
    a.file = a.args[1] if len(a.args) > 1 else str(DEFAULT_FILE)
    fd = os.open(a.device, os.O_RDONLY)

    if a.cmd in ("saves", "pull"):
        img, what = image_at(fd, a)
        os.close(fd)
        save, savelv, there = save_of(img)
        print(what)
        print("saved game: %s (SAVE.DAT %d bytes, SAVELV.DAT %d bytes)" % ("there" if there else "none yet", len(save), len(savelv)))
        if a.cmd == "pull":
            if not there:
                print("nothing to pull")
                return 1
            to = Path(a.to or ".")
            to.mkdir(parents=True, exist_ok=True)
            (to / "SAVE.DAT").write_bytes(save)
            (to / "SAVELV.DAT").write_bytes(savelv)
            sys.path.insert(0, str(HERE))
            import nsave
            (to / "EOBDATA.SAV").write_bytes(nsave.export(save, savelv))
            print("written: %s (SAVE.DAT, SAVELV.DAT, and the PC's EOBDATA.SAV)" % to)
        return 0

    if a.cmd == "map":
        off = a.hdb_offset if a.hdb_offset is not None else env_of(Path(a.file)).get("IDE_HDB_OFFSET", 339420) \
            if Path(a.file).with_name("ide.env").exists() else 339420
        if a.drives is None:
            a.drives = env_of(Path(a.file))["IDE_DRIVES"] if Path(a.file).with_name("ide.env").exists() else 22
        total = size_of(fd)
        nd = min(256, (total - off) // DRIVE) if total else 256
        m = []
        for dr in range(nd):
            info = drive_info(fd, off + dr * DRIVE)
            st = state(info)
            m.append((dr, st, info, names(fd, off + dr * DRIVE) if st == "used" else []))
        os.close(fd)
        sym = {"blank": ".", "empty": "e", "used": "#", "short": "?"}
        print("HDB-DOS offset %d: %d drives ('.' blank, 'e' formatted with no files, '#' holds something):" % (off, nd))
        for r in range(0, nd, 32):
            print("  %3d  %s" % (r, "".join(sym[x[1]] for x in m[r:r + 32])))
        for dr, st, info, nm in m:
            if st == "used":
                print("  drive %3d: %3d of %d sectors in use%s" % (dr, len(info["odd"]), DRIVE, "; " + ", ".join(nm[:6]) if nm else ""))
        if Path(a.file).with_name("ide.env").exists():
            env = env_of(Path(a.file))
            d0 = env["IDE_DRIVE"]
            mine = [m[d][1] for d in range(d0, min(nd, d0 + env["IDE_DRIVES"]))]
            print("the build's place, drives %d to %d: %s" % (d0, d0 + env["IDE_DRIVES"] - 1,
                  "free" if len(mine) == env["IDE_DRIVES"] and set(mine) <= {"blank", "empty"} else
                  "NOT free (%s): build for another place" % ", ".join(sorted(set(mine)))))
        run, got = 0, None
        for dr in range(min(nd, 255) - 1, -1, -1):          # the highest run below 255 (NitrOS-9's boot disk)
            run = run + 1 if m[dr][1] in ("blank", "empty") else 0
            if run == a.drives:
                got = dr
                break
        print("no run of %d free drives below 255" % a.drives if got is None else
              "the highest free run of %d drives below 255 starts at drive %d (make n1-card IDE_DRIVE=%d IDE_HDB_OFFSET=%d)"
              % (a.drives, got, got, off))
        return 0

    env = env_of(Path(a.file))
    content = Path(a.file).read_bytes()
    if len(content) % (DRIVE * SEC) or len(content) // (DRIVE * SEC) != env["IDE_DRIVES"]:
        raise SystemExit("ncard: %s is not the %d drives its ide.env says" % (a.file, env["IDE_DRIVES"]))
    for opt, key in (("hdb_offset", "IDE_HDB_OFFSET"), ("drive", "IDE_DRIVE")):
        if getattr(a, opt) is not None and getattr(a, opt) != env[key]:
            raise SystemExit("ncard: the build put the game at %s %d, not %d: it would not find itself. Build again "
                             "(make n1-card %s=%d)" % (key, env[key], getattr(a, opt), key, getattr(a, opt)))
    off, drv, nd = env["IDE_HDB_OFFSET"], env["IDE_DRIVE"], env["IDE_DRIVES"]
    lba0, secs = env["IDE_LBA0"], nd * DRIVE
    problems = []
    total = size_of(fd)
    if total:
        want = off + 256 * DRIVE
        print("card: %d sectors (%d MB); HDB-DOS's drives end at sector %d%s" % (total, total * SEC >> 20, want,
                                                                                "" if total >= want else "  <-- smaller"))
        if total < want:
            problems.append("the card has %d sectors, fewer than offset + 256 drives (%d): another offset" % (total, want))
        if lba0 + secs > total:
            problems.append("the game's drives would end past the card's end")
    ref = names(fd, off + a.ref_drive * DRIVE)
    print("reference drive %d: %s" % (a.ref_drive, ", ".join(ref) if ref else "no directory"))
    if not ref:
        problems.append("drive %d has no directory where HDB-DOS keeps it: %d is probably not this card's offset" % (a.ref_drive, off))
    old = previous(fd, lba0)
    st = region(fd, lba0, nd, content, drv, old)
    print("the game's drives %d to %d (card sectors %d to %d): %s" % (drv, drv + nd - 1, lba0, lba0 + secs - 1, st))
    if not (st == "ours" or st.startswith("free") or st.startswith("previous")):
        problems.append("the game's drives are not free: %s" % st)
    new = bytearray(content)
    if st.startswith("previous"):
        if a.fresh_saves:
            print("UPDATE: the card's saved game is replaced by the build's (--fresh-saves)")
        else:
            img = bytearray(new[DRIVE * SEC:])
            try:
                lines = carry_saves(img, old_image(fd, lba0, old))
            except SystemExit as e:
                problems.append("%s: --fresh-saves to lose the card's saved game" % e)
            else:
                new[DRIVE * SEC:] = img
                print("UPDATE: the older build replaced, the card's saved game kept: " + "; ".join(lines))
    os.close(fd)
    if a.cmd == "check":
        print("OK: nothing in the way" if not problems else "NOT OK:\n  " + "\n  ".join(problems))
        return 1 if problems else 0
    if problems and not a.force:
        print("NOT writing:\n  " + "\n  ".join(problems))
        return 1
    if not a.yes:
        print("would write %s (%d sectors) at card sector %d of %s: say --yes" % (a.file, len(new) // SEC, lba0, a.device))
        return 2
    fd = os.open(a.device, os.O_RDWR)
    step = 128 * SEC
    for p in range(0, len(new), step):
        chunk = bytes(new[p:p + step])
        assert os.pwrite(fd, chunk, lba0 * SEC + p) == len(chunk), "a short write"
    os.fsync(fd)
    back = b"".join(os.pread(fd, min(step, len(new) - p), lba0 * SEC + p) for p in range(0, len(new), step))
    os.close(fd)
    if back != bytes(new):
        print("VERIFY FAILED: what was read back is not what was written")
        return 1
    print("written and read back: %d sectors at card sector %d (drives %d to %d). On the CoCo: DIR %d, then "
          "LOADM\"BOOT:%d\":EXEC" % (len(new) // SEC, lba0, drv, drv + nd - 1, drv, drv))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
