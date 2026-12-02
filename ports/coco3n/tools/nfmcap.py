#!/usr/bin/env python3
"""nfmcap.py: the AdLib driver's own writes for the CoCo's intro (the FM experiment, tools/nfm.py).

  nfmcap.py intro REC.pkl TIMING OUT.txt   INTRO.EXE's 51 sound calls (the recording's, tools/nintro.py record) at
                                           their ticks on the CoCo's timeline (TIMING, tools/intro_timing.txt), given
                                           to Westwood's AdLib driver; its writes to the OPL2 as a chip log

The driver runs as the DOS port's capture runs it (ports/dos/sound/capture.py): the unpatched rebuild of INTRO.EXE on
the 8088 model of ports/dos/tools/tandybox.py, AdLib card. Every request the program makes itself (QueueSound,
0000:43E7) is skipped; ours are put in its queue (gQueueRing, as _QueueSound does) at the driver's first timer interrupt
after their time. The log's times are seconds from the program's start, as the recording's ticks are.
"""
from __future__ import annotations

import pickle
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(ROOT / "ports/dos/sound"))
sys.path.insert(0, str(HERE))
import capture as C  # noqa: E402

T = C.T
PC_TICK = 65536 / 1193180.0
Q_WRITE, Q_RING, ISR = 0x3F66, 0x3F6A, 0x424D    # src/I_TEXT.ASM: gQueueWrite, gQueueRing, _AdlibTimerIsr (offsets in the
#                                                  driver's segment, _QueueSound's)          # the recording's tick (18.2 a second); the players' tick is a quarter of it


def calls_on_coco(rec: str, timing: str) -> list[tuple[float, int]]:
    """(the CoCo's time in s, the driver's sound) for each of the recording's calls"""
    import nintro
    r = pickle.loads(Path(rec).read_bytes())
    warp = nintro.warp_of(timing)
    return [(warp(t * 4) * PC_TICK / 4, C.INTRO_SOUNDS[g]) for t, g in r["sounds"]]


def intro(rec: str, timing: str, out: str) -> int:
    calls = calls_on_coco(rec, timing)
    m = C.machine("adlib", "INTRO.EXE")
    qseg, qoff = m.build.addr("_QueueSound")
    st = {"late": []}
    todo = list(calls)

    def on_queue(uc, a, size, ud):
        ss, sp = m.get("ss"), m.get("sp")
        ip, cs = struct.unpack("<HH", bytes(uc.mem_read(m.linear(ss, sp), 4)))
        m.set("sp", sp + 4)                     # retf: the program's own request is not made
        m.set("cs", cs)
        m.set("ip", ip)
        uc.emu_stop()
    m.uc.hook_add(T.UC_HOOK_CODE, on_queue, begin=m.linear(qseg, qoff), end=m.linear(qseg, qoff))

    def on_isr(uc, a, size, ud):
        """the driver's timer interrupt: each call due is put in the queue as _QueueSound puts it, so the tick that
        follows starts it"""
        while todo and m.insns >= todo[0][0] * T.CLOCK:
            t, n = todo.pop(0)
            st["late"].append(m.insns / T.CLOCK - t)
            w = struct.unpack("<H", bytes(uc.mem_read(m.linear(qseg, Q_WRITE), 2)))[0]
            uc.mem_write(m.linear(qseg, Q_RING + w), struct.pack("<H", n))
            uc.mem_write(m.linear(qseg, Q_WRITE), struct.pack("<H", (w + 1) & 15))
    m.uc.hook_add(T.UC_HOOK_CODE, on_isr, begin=m.linear(qseg, ISR), end=m.linear(qseg, ISR))

    class Idle:
        def service(self, mach):
            pass

        def progress(self, *a, **k):
            return False
    m.keys = Idle()
    regs = list(m.adlib.regs)
    end = calls[-1][0] + 12.0
    reason = m.run_clocked(int(end * T.CLOCK))
    late = st["late"]
    print("nfmcap: %s at %.1f s; %d of %d calls made, late by %.3f s at most, %.3f on average" % (
        reason, m.insns / T.CLOCK, len(late), len(calls), max(late, default=0), sum(late) / max(1, len(late))))
    if todo:
        raise SystemExit("nfmcap: %d calls not made (no poll after their time)" % len(todo))
    write_log(out, regs, m.adlib_log, m.insns / T.CLOCK)
    return 0


def write_log(out: str, regs, log, length: float):
    lines = ["chip opl", "len %.3f" % length]
    lines += ["init %d %d" % (i, v) for i, v in enumerate(regs) if v]
    lines += ["w %.6f %d %d" % (t / T.CLOCK, r, v) for t, r, v in log]
    Path(out).write_text("\n".join(lines) + "\n")
    print("nfmcap: %s, %d writes" % (out, len(log)))


def main(argv) -> int:
    if len(argv) == 5 and argv[1] == "intro":
        return intro(argv[2], argv[3], argv[4])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
