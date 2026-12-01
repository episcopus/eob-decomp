#!/usr/bin/env python3
"""nsound.py: the dungeon's sound (step N8a, docs/PLAN.md 4.8): the game's own PC speaker sounds (PCGAMESN.DAT, one
voice) played on the CoCo's 6-bit DAC as a square wave, each edge made by the GIME timer's interrupt
(../coco3/docs/SOUND-STUDY.md, the speaker route; the host's decision of 2026-11-15).

The PC: `LoadSoundDriver` (177D:000A) reads PCGAMESN.DAT's 120-byte map (a game sound to a driver sound) and its
block (u16 offsets, the first one the size of their table, then the songs). `PlaySound` (177D:0070) and
`PlaySoundAtCell` (177D:0106) hand a song to `StartSound` (1948:0418), which the next pass of the driver's timer
(291 Hz, `_SoundTick` 1948:0050) starts. A song is a stream (whitepaper 5.14.4): a note is two bytes, its index in the
96-word note table (0 a rest) and a duration; commands E2 (the length multiplier), E8 and E9 (less, more), E6 (a note by
frequency), CD, CE and D1, D2 (two nested loops), and any other byte from 80h ends it. On the PC speaker one voice
plays (gVoiceCount 1).

The CoCo's form of a song is the PC's with two changes, made here: E6's frequency word becomes the tone's step (the
16-bit phase's step at a sample of 3 lines of the GIME's line clock, 63.695 us or 76 counts of the PC's timer: src/kern
/snd.asm), as the note table's 96 words are, so the 6809 never divides; and every word is big-endian. `Speaker` is the PC's driver for voice 0, tick by tick, on
either form; `check` proves the CoCo's form gives the same notes as the PC's for every song.

  nsound.py check              every song, the PC's form against the CoCo's (the same tones, tick for tick)
  nsound.py asm OUT.asm        the player's data for src/kern/sndp.asm: the map, the songs' addresses, the half
                               periods of the note table, the songs
  nsound.py show N             driver sound N tick by tick
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import wwfmt  # noqa: E402

PIT = 1193180.0
LINE_PIT = 76                    # the GIME's line (228 counts of 279.365 ns) is 76 counts of the PC's timer (3 of 279 ns)
TICK_LINES = 1024 / 19           # the driver's tick, PIT divisor 1000h: 12,288 fast counts, 53.89 lines

# 1948's gNoteTablePc (DGROUP:88BA), the PC speaker's divisor of each note (0 a rest)
NOTE_PC = [0, 0xFDFF, 0xEFA2, 0xE241, 0xD582, 0xC998, 0xBE3D, 0xB38A, 0xA97C, 0x9FF2, 0x96FC, 0x8E89,
           0x8683, 0x7EF7, 0x77D9, 0x7121, 0x6AC7, 0x64C6, 0x5F1F, 0x59CA, 0x54BE, 0x4FFD, 0x4B7E, 0x4742,
           0x4342, 0x3F7B, 0x3BDB, 0x388F, 0x3562, 0x3263, 0x2F8F, 0x2CE4, 0x2A5F, 0x27FE, 0x25C0, 0x23A1,
           0x21A1, 0x1FBE, 0x1DF6, 0x1C48, 0x1AB1, 0x1932, 0x17C8, 0x1672, 0x1530, 0x13FF, 0x12E0, 0x11D1,
           0x10D1, 0xFDF, 0xEFB, 0xE24, 0xD59, 0xC99, 0xBE4, 0xB39, 0xA98, 0xA00, 0x970, 0x8E8,
           0x868, 0x7F0, 0x77E, 0x712, 0x6AC, 0x64C, 0x5F2, 0x59D, 0x54C, 0x500, 0x4B8, 0x474,
           0x434, 0x3F8, 0x3BF, 0x382, 0x356, 0x326, 0x2F9, 0x2CE, 0x2A6, 0x280, 0x25C, 0x23A,
           0x21A, 0x1FC, 0x1DF, 0x1C4, 0x1AB, 0x193, 0x17C, 0x167, 0x153, 0x140, 0x12E, 0x11D]
NSONGS = 67                      # the block's songs (its first word, 600, is the table's 300 words; 67 are songs)


def pcgamesn() -> tuple[bytes, bytes]:
    """the map (120 bytes) and the driver's block"""
    d = wwfmt.find("EOBDATA1.PAK:PCGAMESN.DAT", nb.EOB)
    return d[:120], d[120:]


def half(div: int) -> int:
    """a PC divisor's tone as the CoCo plays it (step N8a, src/kern/snd.asm): the 16-bit phase's step at a sample of
    3 lines (the square wave's period is div / 76 lines: 65536 * 3 * 76 / div), rounded, then halved (an octave down)
    while it passes 32768 (a half period under 3 lines, 2.6 kHz)"""
    v = (65536 * 3 * LINE_PIT * 2 + div) // (2 * div)
    while v > 32768:
        v = (v + 1) // 2
    return v


def e6_div(f: int) -> int:
    """E6's divisor on the PC speaker: 0012_34DCh / f, the 16-bit quotient (1948:01E3; a word of 18 or less
    overflows the division, INT 0, which no song has)"""
    q = 0x1234DC // f
    if q > 0xFFFF:
        raise SystemExit("nsound: an E6 of %d overflows the PC's division" % f)
    return q


class Speaker:
    """_SoundTick (1948:0050) for voice 0 on the PC speaker (gVoiceCount 1), on a song's bytes `b`. `coco`: the
    CoCo's form (E6 holds the half period). Each tick() gives the tone after it: 0 off, else the half period
    (12.4 lines). The repeat counters are not reset when a song starts (the PC's QUIRK, 1948:007C)"""

    def __init__(self, block: bytes, coco: bool = False):
        self.b = block
        self.coco = coco
        self.r1 = self.r2 = 0
        self.playing = False
        self.req = None
        self.on = False
        self.half = 0

    def start(self, off: int) -> None:
        self.req = off

    def _len(self, d: int) -> int:
        return ((((d + 1) & 0xFF) * self.mul) - 1) & 0xFFFF

    def tick(self) -> int:
        b = self.b
        if self.req is not None:
            self.base, self.req = self.req, None
            self.playing, self.readnext, self.silent, self.mul, self.pos, self.dur = True, True, False, 1, 0, 0
        if self.playing:
            if self.readnext:
                p = self.base + self.pos
                while True:
                    a = b[p]
                    if a < 0x80:
                        if a > 0x5F:                # 60h to 7Fh: muted for good (1948:010B), as an end
                            self.silent, self.on = True, False
                            break
                        h = half(NOTE_PC[a]) if NOTE_PC[a] else 0
                        if h:
                            self.half, self.on = h, True
                        else:
                            self.on = False
                        self.dur = self._len(b[p + 1])
                        p += 2
                        self.readnext = False
                        break
                    if a in (0xCE, 0xD2):
                        attr = "r1" if a == 0xCE else "r2"
                        setattr(self, attr, (getattr(self, attr) - 1) & 0xFF)
                        if getattr(self, attr) == 0:
                            p += 3
                            continue
                        w = struct.unpack_from(">H" if self.coco else "<H", b, p + 1)[0]
                        np = (p - self.base) + 1 - w
                        if not -0x8000 <= np <= 0x7FFF:
                            raise SystemExit("nsound: a loop overflows (1948:0174), which no song does")
                        p = self.base + np
                        continue
                    if a in (0xCD, 0xD1):
                        setattr(self, "r1" if a == 0xCD else "r2", b[p + 1] or 1)
                        p += 2
                        continue
                    if a == 0xE6:
                        w = struct.unpack_from(">H" if self.coco else "<H", b, p + 1)[0]
                        h = w if self.coco else half(e6_div(w))
                        if h:
                            self.half, self.on = h, True
                        else:
                            self.on = False
                        self.dur = self._len(b[p + 3])
                        p += 4
                        self.readnext = False
                        break
                    if a == 0xE2:
                        self.mul = b[p + 1] or 1
                        p += 2
                        continue
                    if a == 0xE8:
                        self.mul = (self.mul - b[p + 1]) & 0xFF      # (no clamp: 1948:0228)
                        p += 2
                        continue
                    if a == 0xE9:
                        s = self.mul + b[p + 1]
                        ov = ((self.mul ^ s) & (b[p + 1] ^ s) & 0x80) != 0
                        self.mul = 0xFF if ov else s & 0xFF
                        p += 2
                        continue
                    self.silent, self.on = True, False      # endCommand
                    break
                self.pos = p - self.base
            elif not self.silent:
                self.dur = (self.dur - 1) & 0xFFFF
                if self.dur & 0x8000 and self.dur != 0xFFFF:
                    self.readnext = True
            if self.silent:
                self.playing = False
        return self.half if self.on else 0


def song_offsets(block: bytes) -> list[int]:
    return [struct.unpack_from("<H", block, 2 * i)[0] for i in range(NSONGS)]


def song_spans(block: bytes) -> list[tuple[int, int]]:
    offs = song_offsets(block)
    starts = sorted(set(offs))
    out = []
    for o in offs:
        nx = [s for s in starts if s > o]
        out.append((o, (nx[0] if nx else len(block)) - o))
    return out


def scan(block: bytes, off: int):
    """the song's commands in order (offset, length, kind), to its end: a walk of the bytes, not of the loops"""
    p = off
    while True:
        a = block[p]
        if a < 0x80:
            if a > 0x5F:
                return
            yield p, 2, "note"
            p += 2
        elif a in (0xCE, 0xD2):
            yield p, 3, "loop"
            p += 3
        elif a in (0xCD, 0xD1, 0xE2, 0xE8, 0xE9):
            yield p, 2, "set"
            p += 2
        elif a == 0xE6:
            yield p, 4, "e6"
            p += 4
        else:
            yield p, 1, "end"
            return


def coco_block(block: bytes) -> bytes:
    """the CoCo's form: each E6's frequency word replaced by its tone's step, and every word big-endian, as the 6809
    reads it (the loops' offsets too; the same sizes, so the offsets hold)"""
    out = bytearray(block)
    done = set()
    for off, _ in song_spans(block):
        for p, n, k in scan(block, off):
            if p in done:
                continue
            done.add(p)
            if k == "e6":
                struct.pack_into(">H", out, p + 1, half(e6_div(struct.unpack_from("<H", block, p + 1)[0])))
            elif k == "loop":
                struct.pack_into(">H", out, p + 1, struct.unpack_from("<H", block, p + 1)[0])
    return bytes(out)


def run(sp: Speaker, off: int, limit: int = 4000) -> list[int]:
    sp.start(off)
    out = []
    for _ in range(limit):
        out.append(sp.tick())
        if not sp.playing:
            break
    return out


def reachable(m: bytes) -> list[int]:
    """the songs a game sound can start: PlaySound's map values below 96h and PlaySoundAtCell's any (its QUIRK
    177D:0288), each to seven bits (177D:00D2, 0240); 0, the silence, besides"""
    return sorted({v & 0x7F for v in m} | {0})


def coco_songs(m: bytes, b: bytes) -> tuple[bytes, list[int]]:
    """the CoCo's songs: each reachable one's bytes (from its offset to the next song's) in the CoCo's form, one after
    another; each song's offset in them (an unreachable one: song 0's, the silence)"""
    cb = coco_block(b)
    spans = song_spans(b)
    data, at = bytearray(), {}
    for i in reachable(m):
        o, n = spans[i]
        at[i] = len(data)
        data += cb[o:o + n]
    return bytes(data), [at.get(i, at[0]) for i in range(NSONGS)]


def cmd_check() -> int:
    m, b = pcgamesn()
    data, at = coco_songs(m, b)
    bad = 0
    offs = song_offsets(b)
    for i in reachable(m):
        if run(Speaker(b), offs[i]) != run(Speaker(data, coco=True), at[i]):
            bad += 1
            print("nsound: song %d differs" % i)
    # in one long run (the repeat counters carry over), every song after every other
    pc, co = Speaker(b), Speaker(data, coco=True)
    for i in reachable(m):
        for j in (i, reachable(m)[(i * 7 + 3) % len(reachable(m))]):
            if run(pc, offs[j]) != run(co, at[j]):
                bad += 1
    print("nsound: %d of %d songs reachable, %d bytes; the CoCo's form %s" % (len(reachable(m)), NSONGS, len(data),
          "the PC's tone for tone" if not bad else "DIFFERENT"))
    return 1 if bad else 0


def cmd_show(n: int) -> int:
    m, b = pcgamesn()
    sp = Speaker(b)
    for t, h in enumerate(run(sp, song_offsets(b)[n])):
        print(t, h, "%.0f Hz" % (h * 5244.76 / 65536) if h else "off")
    return 0


TOP = 0x8000                     # the player's page ends here in slot 3 (src/kern/snd.inc SND_BASE)


def gsnd_c() -> str:
    """the rules' table (gsnd.c, the common bank; tools/nrules.py gdata): a game sound to a driver sound (PCGAMESN.DAT's
    first 120 bytes), and each driver sound's song as its address in the player's page (the request the rules'
    k_snd makes, src/kern/snd.inc S_REQ)"""
    m, b = pcgamesn()
    data, at = coco_songs(m, b)
    base = TOP - len(data)
    c = ["/* gsnd.c: PCGAMESN.DAT's map, a game sound to the driver's, and each driver sound's song in the player's page",
         "   (tools/nsound.py gsnd_c; do not edit) */", "#include \"rules.h\"", "", "const u8 g_snd_map[120] = {"]
    for k in range(0, 120, 16):
        c.append("    " + ", ".join("%d" % v for v in m[k:k + 16]) + ",")
    c += ["};", "const u16 g_snd_song[%d] = {" % NSONGS]
    for k in range(0, NSONGS, 8):
        c.append("    " + ", ".join("0x%04X" % (base + o) for o in at[k:k + 8]) + ",")
    c.append("};")
    return "\n".join(c) + "\n"


def cmd_asm(out: str) -> int:
    """the player's data (src/kern/sndp.asm INCLUDEs it): S_INC the note table's steps (the octave cap applied), then
    at S_DATA, the page's top, the songs in the CoCo's form (gsnd_c gives the rules their addresses)"""
    m, b = pcgamesn()
    data, at = coco_songs(m, b)
    base = TOP - len(data)
    lines = ["* the dungeon's sound data, from PCGAMESN.DAT (tools/nsound.py asm; do not edit)",
             "S_DATA          EQU     $%04X" % base, "S_INC"]
    hs = [half(d) if d else 0 for d in NOTE_PC]
    for k in range(0, 96, 12):
        lines.append("        FDB     " + ",".join("$%04X" % v for v in hs[k:k + 12]))
    lines.append("S_CODE_END")
    lines.append("        ORG     S_DATA")
    for k in range(0, len(data), 16):
        lines.append("        FCB     " + ",".join("$%02X" % v for v in data[k:k + 16]))
    Path(out).write_text("\n".join(lines) + "\n")
    print("nsound: %s, %d bytes of songs from $%04X" % (out, len(data), base))
    return 0


LINE = 228 / 3579545.0            # the GIME's line, seconds
FS = 87 / (262 * LINE)            # a dense frame's samples: 87 in 262 lines (src/kern/snd.asm)
TICK_S = 12288 / 3579545.0        # the driver's tick, seconds


def cmd_taps(lst: str) -> int:
    """the FIRQ's patched operands (src/kern/snd.asm dlo, dinc, dhi), for lua/n1.lua N1_SNDT: from its listing (the
    constant page's section at $FE00)"""
    at = {}
    for ln in Path(lst).read_text().splitlines():
        p = ln.split()
        for name in ("dlo", "dinc", "dhi"):
            if len(p) > 3 and p[0].isalnum() and len(p[0]) == 4 and name in p[2:4] and p[p.index(name) - 1].endswith(")"):
                at[name] = 0xFE00 + int(p[0], 16) + 1
    if len(at) != 3:
        # the listing's columns: an address, the bytes, (file):line, the label
        import re
        for ln in Path(lst).read_text().splitlines():
            m = re.match(r"([0-9A-F]{4}) \S+\s+\(.*?\):\d+\s+(dlo|dinc|dhi)\s", ln)
            if m:
                at[m.group(2)] = 0xFE00 + int(m.group(1), 16) + 1
    print("%04X %04X %04X" % (at["dlo"], at["dinc"], at["dhi"]))
    return 0


def model_changes(addr: int, lev: int):
    """the tone changes the model gives for the song at `addr` in the player's page: [(tick, step, level)], the tone
    off as (0, $82), from the state before it (off)"""
    m, b = pcgamesn()
    data, at = coco_songs(m, b)
    base = TOP - len(data)
    sp = Speaker(data, coco=True)
    out, last = [], (0, SND_LOW)
    for t, h in enumerate(run(sp, addr - base)):
        cur = (h, lev) if h else (0, SND_LOW)
        if cur != last:
            out.append((t, cur[0], cur[1]))
            last = cur
    return out


def cmd_dac(d: str, wav: bool = True) -> int:
    """the sound test's log (lua/n1.lua N1_SND, snd.txt): for each song asked for, the tone changes the FIRQ made (T)
    against the model's, in order, each at the model's tick (within 2 samples and a frame's rounding: the player
    works a frame ahead, so only the times between changes are compared); and the DAC's halves between two changes
    (W: the samples' values) at the step's rate, 2 * step / 65536 a sample, within 2 halves. And a WAV of each"""
    lines = Path(d, "snd.txt").read_text().splitlines()
    reqs, cur = [], None
    for ln in lines:
        p = ln.split()
        if p[0] == "R":
            cur = {"addr": int(p[1], 16), "lev": int(p[2]), "t": float(p[3]), "T": [], "W": []}
            reqs.append(cur)
        elif p[0] == "T" and cur:
            cur["T"].append((float(p[1]), int(p[2]), int(p[3])))
        elif p[0] == "W" and cur:
            cur["W"].append((float(p[1]), int(p[2])))
    bad = 0
    for r in reqs:
        want = model_changes(r["addr"], r["lev"])
        got = r["T"]
        msg = []
        if [(s, l) for _, s, l in want] != [(s, l) for _, s, l in got]:
            msg.append("the changes differ: model %s, CoCo %s" % ([(s, l) for _, s, l in want][:8], [(s, l) for _, s, l in got][:8]))
        else:
            for (t0, _, _), (t1, _, _), (g0, _, _), (g1, _, _) in zip(want, want[1:], got, got[1:]):
                dt = (g1 - g0) - (t1 - t0) * TICK_S
                if abs(dt) > 2.5 / FS:
                    msg.append("a change %.2f ms off the model's" % (1000 * dt))
                    break
            seg = [(got[i][0], got[i + 1][0] if i + 1 < len(got) else got[i][0], got[i][1], got[i][2])
                   for i in range(len(got))]
            for a, b, step, hi in seg:
                if step == 0 or b - a < 0.015:
                    continue
                # (the FIRQ's samples, in runs of one every 3 lines: while the stick reads, src/kern/ptr.asm adc, the
                # DAC is its, and the FIRQ writes none)
                import bisect
                trial = [t for t, v in r["W"] if v not in (hi, SND_LOW)]

                def near(t):
                    k = bisect.bisect_left(trial, t - 4 * LINE)
                    return k < len(trial) and trial[k] < t + 4 * LINE
                ws = [(t, v) for t, v in r["W"] if a + 0.001 < t < b - 0.001 and v in (hi, SND_LOW)
                      and not near(t)]
                # (across a gap the stick left, n samples, the halves the step gives in n, of the parity the two
                # samples show: the stick's reads, about one a frame, would otherwise take flips and not samples)
                flips = pairs = 0
                for (t0, x), (t1, y) in zip(ws, ws[1:]):
                    n = max(1, round((t1 - t0) / (3 * LINE)))
                    pairs += n
                    if n == 1:
                        flips += x != y
                    else:
                        e = 2 * step * n / 65536
                        flips += 2 * int(e / 2) + 1 if x != y else 2 * int(e / 2 + 0.5)
                exp = 2 * step * pairs / 65536
                if abs(flips - exp) > 2:
                    msg.append("a tone with %d halves in %d samples, the model's %.1f" % (flips, pairs, exp))
        print("nsound: song at $%04X, level $%02X: %d changes, %s" % (r["addr"], r["lev"], len(got), "; ".join(msg) or "the model's"))
        bad += bool(msg)
        if wav and r["W"]:
            dac_wav(r["W"], Path(d) / ("song-%04X.wav" % r["addr"]))
    return 1 if bad else 0


def dac_wav(ws, path, rate=44100):
    """the DAC's values as heard: held between writes, the DC taken off (a 20 Hz high pass), 16 bits"""
    import wave
    t0, t1 = ws[0][0], ws[-1][0] + 0.05
    n = int((t1 - t0) * rate)
    out, k, v = [], 0, ws[0][1]
    hx = hy = 0.0
    r = 2.718281828 ** (-2 * 3.14159265 * 20 / rate)
    for i in range(n):
        t = t0 + i / rate
        while k < len(ws) and ws[k][0] <= t:
            v = ws[k][1]
            k += 1
        x = ((v >> 2) - 32) / 32.0
        y = r * (hy + x - hx)
        hx, hy = x, y
        out.append(max(-32767, min(32767, int(y * 20000))))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<%dh" % len(out), *out))


SND_LOW = 2                                                         # src/kern/snd.inc: the low half, silence
LEVELS = [SND_LOW + 8 * a for a in (28, 28, 20, 14, 10, 7, 5, 4, 3, 2, 1)]   # src/rules/sound.c g_snd_lev


def cmd_specs() -> int:
    """the sound test's songs (lua/n1.lua N1_SND): every reachable song but the silence, at the levels in turn, each
    given its length and 150 ms ("LEVEL:ADDR:MS")"""
    m, b = pcgamesn()
    data, at = coco_songs(m, b)
    base = TOP - len(data)
    out = []
    for k, i in enumerate(x for x in reachable(m) if x):
        n = len(run(Speaker(data, coco=True), at[i]))
        out.append("%d:%04X:%d" % (LEVELS[k % len(LEVELS)], base + at[i], int(n * TICK_S * 1000) + 150))
    print(" ".join(out))
    return 0


# (step N8b) the Tandy design for the start: ports/dos/sound's SN.DAT through its own player's model (sndat.py Player,
# SNPLAY.ASM call for call), each sound's chip states tick by tick, as streams for src/kern/sndm.asm's mixer
DOS_SOUND = nb.REPO / "ports" / "dos" / "sound"
DOS_BUILD = nb.REPO / "ports" / "dos" / "build" / "sound"
MIX_LINES = 3                                   # the mixer's sample: 3 lines (src/kern/sndm.asm)
MIX_FS = 1 / (MIX_LINES * 228 / 3579545.0)      # 5,233.3 a second
TANDY = 3579545.0                               # the SN76489's clock on a Tandy 1000
AMPS = [round(15 * 10 ** (-2 * v / 20)) for v in range(15)] + [0]   # a channel's attenuation (2 dB steps) as an amplitude
TICKS_PER_S = 1193182 / 0x1000 / 4              # the Tandy driver's tick: every fourth pass of 291 Hz, 72.82 a second


def sndat():
    sys.path.insert(0, str(DOS_SOUND))
    import sndat as m
    return m


def sn_data(name: str) -> tuple[bytes, bytes]:
    """SN.DAT or SNSOUND.DAT: the map, the block rebased (sndat.rebase)"""
    f = DOS_BUILD / name
    if not f.exists():
        raise SystemExit("nsound: %s is missing: make -C ports/dos sn" % f)
    d = f.read_bytes()
    return d[:120], sndat().rebase(d[120:])


def sn_word(m: bytes, blk: bytes, sound: int) -> int:
    drv = m[sound] & 0x7F
    return int.from_bytes(blk[2 * drv:2 * drv + 2], "little")


def mix_inc(period: int) -> int:
    """a tone's period as the mixer's phase step: f = 3579545 / (32 period) (0 is 1024), 65536 f / FS; an octave
    down while it passes 32768 (over half the sample rate)"""
    f = TANDY / (32 * (period or 1024))
    v = round(f * 65536 / MIX_FS)
    while v > 32768:
        v = (v + 1) // 2
    return v


def sn_ticks(blk: bytes, word: int):
    """the sound alone from a player at rest, tick by tick to the tick before its end (its end tick is the release's:
    the stream's end mark is read then): the chip's registers after the tick and the channels it wrote (a tone, a
    volume: a write takes the channel in the DOS player, sndat.py Player.owns, even of the value it had)"""
    sd = sndat()
    out, flag, end, _ = sd.play(blk, word)
    reg = dict(sd.SILENT)
    latch = None
    rows = []
    by = {}
    for t, b in out:
        by.setdefault(t, []).append(b)
    for t in range(end):
        wt, wv = set(), set()
        for b in by.get(t, ()):
            if b & 0x80:
                c = (b >> 5) & 3
                latch = c
                if b & 0x10:
                    reg["v%d" % c] = b & 15
                    wv.add(c)
                elif c < 3:
                    reg["t%d" % c] = (reg["t%d" % c] & ~15) | (b & 15)
                    wt.add(c)
            elif latch is not None and latch < 3:
                reg["t%d" % latch] = (reg["t%d" % latch] & 15) | ((b & 63) << 4)
        rows.append((dict(reg), wt, wv))
    return rows, flag


def stream(rows) -> bytes:
    """the mixer's form: each tick a byte of the channels written (bits 0 to 2 a tone's period, as the mixer's phase
    step; 3 to 5 its volume, as an amplitude), then the steps (big-endian words) and the amplitudes; a 0 and a count
    for that many ticks with no write; 80h the end"""
    out = bytearray()
    idle = 0
    for r, wt, wv in rows:
        h, vals = 0, bytearray()
        for c in range(3):
            if c in wt:
                h |= 1 << c
                vals += mix_inc(r["t%d" % c]).to_bytes(2, "big")
        for c in range(3):
            if c in wv:
                h |= 8 << c
                vals.append(AMPS[r["v%d" % c]])
        if h == 0:
            idle += 1
            if idle == 255:
                out += bytes([0, idle])
                idle = 0
            continue
        if idle:
            out += bytes([0, idle])
            idle = 0
        out.append(h)
        out += vals
    if idle:
        out += bytes([0, idle])
    out.append(0x80)
    return bytes(out)


def start_streams():
    """(step N8b) character creation's two sounds in the Tandy design: game sound 14h (the music, which sets the script
    flag at its end) and 4Ch (FlashPanelIcon's click)"""
    m, blk = sn_data("SN.DAT")
    mus, flag = sn_ticks(blk, sn_word(m, blk, 0x14))
    clk, _ = sn_ticks(blk, sn_word(m, blk, 0x4C))
    return stream(mus), stream(clk), mus, clk


def cmd_start(out: str) -> int:
    """src/kern/sndm.asm's data: S_MUS and S_CLK, the streams"""
    mus, clk, rm, rc = start_streams()
    lines = ["* character creation's sound in the Tandy design (tools/nsound.py start; do not edit)"]
    for name, b in (("S_CLK", clk), ("S_MUS", mus)):
        lines.append(name)
        for k in range(0, len(b), 16):
            lines.append("        FCB     " + ",".join("$%02X" % v for v in b[k:k + 16]))
    Path(out).write_text("\n".join(lines) + "\n")
    print("nsound: %s, the music %d bytes (%d ticks), the click %d (%d)" % (out, len(mus), len(rm), len(clk), len(rc)))
    return 0


def cmd_pack(decb: str, out: str) -> int:
    """SNDM.BIN, the card's file (src/kern/sndm.asm): the data assembled at $6000 as blocks $14 and $15 hold them (16
    KB), the mixer's code assembled at $0200 in their last 512 bytes, which the start copies there"""
    b = Path(decb).read_bytes()
    img = bytearray(0x4000)
    i = 0
    while b[i] == 0:
        n, at = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        d = b[i + 5:i + 5 + n]
        if 0x0200 <= at < 0x0400:
            o = 0x3E00 + at - 0x0200
        elif 0x6000 <= at and at + n <= 0x9E00:
            o = at - 0x6000
        else:
            raise SystemExit("nsound: a segment of %d bytes at $%04X is outside the code's and the data's room" % (n, at))
        img[o:o + n] = d
        i += 5 + n
    Path(out).write_bytes(bytes(img))
    print("nsound: %s, 16 KB" % out)
    return 0


def mix_taps(lst: str) -> str:
    """lua/n1.lua N1_SNDM: the mixer's operands (src/kern/sndm.asm: inc0, inc1, inc2's words, amp0 to amp2), the last
    written of them (amp2) first"""
    import re
    at = {}
    for ln in Path(lst).read_text().splitlines():
        m = re.match(r"([0-9A-F]{4}) \S*\s+\(.*?\):\d+\s+(inc0|inc1|inc2|amp0|amp1|amp2)\s", ln)
        if m:
            at[m.group(2)] = int(m.group(1), 16) + (1 if m.group(2).startswith("inc") else 0)
    return " ".join("%04X" % at[k] for k in ("amp2", "inc0", "inc1", "inc2", "amp0", "amp1"))


def mix_model(reqs, n):
    """the DOS port's player (sndat.py Player) with character creation's requests [(tick, kind)] (1 the music, 2 the
    click): each tick's tones as the mixer has them, (step, amplitude) of each, the step None where the tone is silent"""
    sd = sndat()
    m, blk = sn_data("SN.DAT")
    words = {1: sn_word(m, blk, 0x14), 2: sn_word(m, blk, 0x4C)}
    p = sd.Player(blk)
    reg = dict(sd.SILENT)
    latch = None
    want = dict(reqs)
    out = []
    for t in range(n):
        writes = []
        for k in range(4):
            st = (words[want[t]], sd.NO_DISTANCE) if k == 0 and t in want else None
            writes += p.call(st)
        for b in writes:
            if b & 0x80:
                c = (b >> 5) & 3
                latch = c
                if b & 0x10:
                    reg["v%d" % c] = b & 15
                elif c < 3:
                    reg["t%d" % c] = (reg["t%d" % c] & ~15) | (b & 15)
            elif latch is not None and latch < 3:
                reg["t%d" % latch] = (reg["t%d" % latch] & 15) | ((b & 63) << 4)
        row = []
        for c in range(3):
            a = AMPS[reg["v%d" % c]]
            row.append((mix_inc(reg["t%d" % c]) if a else None, a))
        out.append(row)
    return out


def cmd_mixcheck(d: str) -> int:
    """(step N8b) character creation's session (lua/n1.lua N1_SNDM, sndm.txt): each tick of the mixer ("M step0 step1
    step2 amp0 amp1 amp2") and each request ("R kind"), the request taken at the next tick; the tones the DOS port's
    player gives for the same requests at the same ticks, tick for tick (a silent tone's step apart)"""
    rows, reqs = [], []
    for ln in Path(d, "sndm.txt").read_text().splitlines():
        p = ln.split()
        if p[0] == "R" and int(p[1]) in (1, 2):
            reqs.append((len(rows), int(p[1])))
        elif p[0] == "M":
            v = [int(x) for x in p[1:7]]
            rows.append([(v[c], v[3 + c]) for c in range(3)])
    if not reqs:
        print("nsound: character creation asked for no sound")
        return 1
    t0 = reqs[0][0]
    rows = rows[t0:]
    want = mix_model([(t - t0, k) for t, k in reqs], len(rows))
    bad = None
    for t, (g, w) in enumerate(zip(rows, want)):
        for c in range(3):
            if g[c][1] != w[c][1] or (w[c][1] and g[c][0] != w[c][0]):
                bad = (t, c, g[c], w[c])
                break
        if bad:
            break
    nclk = sum(1 for _, k in reqs if k == 2)
    nmus = sum(1 for _, k in reqs if k == 1)
    if bad:
        print("nsound: character creation's sound: tick %d tone %d is %s, the player's %s" % bad)
        return 1
    print("nsound: character creation's sound: %d ticks (%.1f s), the music asked for %d times and the click %d, every "
          "tone the DOS port's player's" % (len(rows), len(rows) / TICKS_PER_S, nmus, nclk))
    return 0


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "check":
        return cmd_check()
    if argv[0] == "show":
        return cmd_show(int(argv[1]))
    if argv[0] == "asm":
        return cmd_asm(argv[1])
    if argv[0] == "specs":
        return cmd_specs()
    if argv[0] == "start":
        return cmd_start(argv[1])
    if argv[0] == "pack":
        return cmd_pack(argv[1], argv[2])
    if argv[0] == "mixtaps":
        print(mix_taps(argv[1]))
        return 0
    if argv[0] == "mixcheck":
        return cmd_mixcheck(argv[1])
    if argv[0] == "taps":
        return cmd_taps(argv[1])
    if argv[0] == "dac":
        return cmd_dac(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
