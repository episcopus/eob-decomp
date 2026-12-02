#!/usr/bin/env python3
"""nfm.py: the AdLib's music on the CoCo's 6-bit DAC (the FM experiment): an OPL2 reduced on the host to what the
6809 can mix in real time.

The 6809 cannot run the OPL2's two operators per voice per sample (each a log-sine and an exponential lookup, the
modulator's output added to the carrier's phase) for eight voices at a few thousand samples a second. But a voice's
sound at any moment is periodic in its note's phase: both operators run at integer multiples (or a half) of the
note's frequency, and their phases start together at a key-on. So the host runs the chip (ymfm's YM3812,
tools/fm/fmscan.cpp), reads at each tick every channel's patch, note and the two operators' attenuations as the chip
applies them (envelope, total level, key scaling), and gives the CoCo, per voice and tick, one period of the voice's
waveform as the chip makes it at that moment (a wavetable: the modulator's level sets the timbre, the carrier's the
amplitude) and the step of its phase. The CoCo's sample is then per voice a phase step and a table read, as its Tandy
mixer's tones are (src/kern/sndm.asm), and the voices' sum to the DAC.

The tables: the patch played on ymfm with the modulator at the level wanted (`fmscan wave`), its harmonics, and a
table of TLEN samples made from those below the CoCo's half sample rate at the note's pitch (a high note's table has
fewer harmonics, so nothing folds back), scaled to the voice's amplitude in the mixer's units. A voice the chip makes
noisy (feedback that never settles into a period) gets a table of noise with the voice's spectrum instead.

  nfm.py model LOG OUT.wav [--fs HZ] [--voices K] [--ref REF.wav]
                     the chip log (ports/dos/sound's text form) through the reduction and the CoCo's mixer, as a WAV
                     at 44.1 kHz (the DAC holds each sample); with --ref, the 10 ms envelopes' correlation with it
"""
from __future__ import annotations

import argparse
import array
import cmath
import math
import os
import random
import struct
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = HERE.parent
FMSCAN = PORT / "build/fm/fmscan"

OPL_FS = 3579545.0 / 72                 # the chip's sample rate
TICK_HZ = 1193180.0 / 16384             # the AdLib driver's tick (72.8 a second)
DB_UNIT = 0.09375                       # an attenuation unit of the chip (1,023: silence)
LINE_HZ = 3579545.0 / 228               # the GIME's line rate (15,700 lines a second)
TLEN = 64                               # a table's samples (a period)
NLEN = 256                              # a noise table's
SILENT = 8 * 56                         # an operator this attenuated (42 dB) is not heard
LOWEST = 38.0                           # a harmonic below this (Hz) is not heard, and left out (a 17 Hz voice of the
#                                         intro's opening has nearly all of its swing there: what was heard of it was the
#                                         table's and the DAC's steps, and the sums it pushed past the DAC's top)
LOWF = 110.0                            # a note below this (Hz) has a long table (128 bytes) where there are long ones
HOLD = 4.5                              # dB (choose)
NOISY = 0.3                             # fmscan's measure from which a voice is noise


def fs_of(lines: int) -> float:
    return LINE_HZ / lines


# --- the chip, tick by tick ---------------------------------------------------------------------------------------

class Chan:
    __slots__ = ("key", "new", "fnum", "block", "r20", "r23", "r40", "r43", "r60", "r63", "r80", "r83", "re0", "re3",
                 "rc0", "a1", "a2")


def trace(log: str) -> list[list[Chan]]:
    """fmscan trace: each tick of the driver, the nine channels"""
    out = subprocess.run([str(FMSCAN), "trace", log, "%.6f" % TICK_HZ], check=True, capture_output=True, text=True)
    ticks: list[list[Chan]] = []
    for ln in out.stdout.splitlines():
        v = [int(x) for x in ln.split()]
        if v[1] == 0:
            ticks.append([])
        c = Chan()
        (c.key, c.new, c.fnum, c.block, c.r20, c.r23, c.r40, c.r43, c.r60, c.r63, c.r80, c.r83, c.re0, c.re3, c.rc0,
         c.a1, c.a2) = v[2:]
        ticks[-1].append(c)
    return ticks


def bd_at(log: str):
    """register BDh (the depths of vibrato and tremolo) at each tick"""
    ev, v0 = [], 0
    for ln in open(log):
        t = ln.split()
        if t[0] == "init" and int(t[1]) == 0xBD:
            v0 = int(t[2])
        elif t[0] == "w" and int(t[2]) == 0xBD:
            ev.append((float(t[1]), int(t[3])))

    def f(tick: int) -> int:
        v = v0
        for t, x in ev:
            if t > tick / TICK_HZ:
                break
            v = x
        return v
    return f


MULT = [0.5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 12, 12, 15, 15]


# --- the voices a tick gives the mixer ------------------------------------------------------------------------------

class Voice:
    """what a slot of the mixer plays for a tick: the wave (patch and levels), the table's frequency, its amplitude"""
    __slots__ = ("ch", "wave", "freq", "amp_db", "reset", "noise")


def audible(waves, v, fs: float) -> float:
    """a voice's level in dB (0 the loudest): its harmonics from LOWEST to 0.45 FS"""
    z = waves.h[v.wave][1]
    p = sum(abs(x) ** 2 for i, x in enumerate(z) if LOWEST <= (i + 1) * v.freq <= 0.45 * fs)
    return 999.0 if p <= 0 else v.amp_db - 10 * math.log10(p / 4084.0 ** 2)


def choose(rows, waves, fs: float, k: int, th: float):
    """per tick the K loudest of the voices, none more than TH dB under the loudest; one that played the tick before
    stays until another is HOLD dB louder, so that a voice does not come and go with each tick"""
    out, was = [], set()
    for vs in rows:
        lv = {id(v): audible(waves, v, fs) for v in vs}
        vs = [v for v in vs if lv[id(v)] < 900]
        top = min(lv[id(v)] for v in vs) if vs else 0
        rank = {id(v): lv[id(v)] - (HOLD if v.ch in was else 0) for v in vs}
        vs = sorted((v for v in vs if rank[id(v)] <= top + th), key=lambda v: rank[id(v)])[:k]
        was = {v.ch for v in vs}
        out.append(vs)
    return out


def voices(ticks, bd, fs: float, k: int, qm: int = 2, waves=None, th: float = 99.0):
    """per tick, the audible channels as Voices, the K loudest (with WAVES, by what is heard of them: `choose`); and the
    slot each takes (a channel keeps its slot while it sounds; a key-on starts the phase again)"""
    rows = []
    for t, chans in enumerate(ticks):
        b = bd(t)
        vib_c = 14 if b & 0x40 else 7               # cents
        trem_db = 4.8 if b & 0x80 else 1.0
        lfo_v = math.sin(2 * math.pi * 6.07 * t / TICK_HZ)
        lfo_t = 0.5 - 0.5 * math.cos(2 * math.pi * 3.7 * t / TICK_HZ)
        vs = []
        for ci, c in enumerate(chans):
            add = c.rc0 & 1
            loud = min(c.a1, c.a2) if add else c.a2
            if loud >= SILENT:
                continue
            m1, m2 = c.r20 & 15, c.r23 & 15
            half = m1 == 0 or m2 == 0
            if add:
                tl1 = min(63, (c.a1 - loud + 4) // 8 // qm * qm)
                tl2 = min(63, (c.a2 - loud + 4) // 8 // qm * qm)
            else:
                tl1 = 63 if c.a1 >= SILENT else min(63, (c.a1 + 4) // 8 // qm * qm)
                tl2 = 0
            v = Voice()
            v.ch = ci
            v.wave = (m1, m2, c.re0 & 3, c.re3 & 3, c.rc0 & 15, tl1, tl2, 2048 if half else 1024)
            f = c.fnum * OPL_FS / (1 << (20 - c.block))
            if half:
                f /= 2
            if c.r23 & 0x40:
                f *= 2 ** (vib_c * lfo_v / 1200)
            v.freq = f
            v.amp_db = loud * DB_UNIT + (trem_db * lfo_t if c.r23 & 0x80 else 0)
            v.reset = bool(c.new)
            vs.append(v)
        vs.sort(key=lambda v: v.amp_db)
        rows.append(vs if waves else vs[:k])
    if waves:
        waves.need(v.wave for vs in rows for v in vs)
        rows = choose(rows, waves, fs, k, th)
    # the slots
    slot_of: dict[int, int] = {}
    out = []
    for vs in rows:
        keep = {v.ch for v in vs}
        for ch in list(slot_of):
            if ch not in keep:
                del slot_of[ch]
        used = set(slot_of.values())
        slots = [None] * k
        for v in vs:
            if v.ch not in slot_of:
                s = min(set(range(k)) - used)
                slot_of[v.ch] = s
                used.add(s)
                v.reset = True
            slots[slot_of[v.ch]] = v
        out.append(slots)
    return out


# --- the tables -----------------------------------------------------------------------------------------------------

class Waves:
    """each wave's harmonics and noise measure (fmscan wave), asked for once"""

    def __init__(self):
        self.h: dict[tuple, tuple[float, list[complex]]] = {}

    def need(self, keys):
        todo = sorted(set(keys) - set(self.h))
        if not todo:
            return
        inp = "".join("w%d %d %d %d %d %d %d %d %d\n" % ((i,) + k) for i, k in enumerate(todo))
        out = subprocess.run([str(FMSCAN), "wave"], input=inp, check=True, capture_output=True, text=True).stdout
        for ln in out.splitlines():
            t = ln.split()
            k = todo[int(t[0][1:])]
            z = [complex(float(t[2 + 2 * i]), float(t[3 + 2 * i])) for i in range(64)]
            self.h[k] = (float(t[1]), z)


def table(waves: Waves, wave: tuple, freq: float, fs: float, gain: float):
    """a period of the wave at FREQ (Hz) for a mixer at FS, scaled by GAIN (the mixer's units for the chip's): TLEN
    floats from the harmonics under 0.45 FS (none: None); or for a noise, NLEN samples of noise with its spectrum"""
    noise, z = waves.h[wave]
    if noise >= NOISY:
        return noise_table(wave, z, freq, fs, gain)
    top = min(TLEN // 2 - 1, int(0.45 * fs / freq))
    if top < 1:
        return None
    out = []
    for n in range(TLEN):
        s = 0.0
        for kk in range(top):
            s += (z[kk] * cmath.exp(2j * math.pi * (kk + 1) * n / TLEN)).real
        out.append(s * gain)
    return out


def noise_table(wave, z, freq, fs, gain):
    """NLEN samples (played one a sample) of noise whose spectrum is the voice's: the window's harmonic k is at
    k * FREQ (the window is the table's period); the noise's bin j at j * FS / NLEN takes the nearest harmonic's
    magnitude, a phase at random (the wave's own seed, so a table is the same each time)"""
    rnd = random.Random(hash(wave) & 0xFFFFFFFF)
    mags = [abs(x) for x in z]
    spec = [0j] * (NLEN // 2 + 1)
    for j in range(1, NLEN // 2):
        k = round(j * fs / NLEN / freq)
        m = mags[k - 1] if 1 <= k <= 64 else 0.0
        spec[j] = m * cmath.exp(2j * math.pi * rnd.random())
    # the noise keeps the window's power
    p_want = sum(m * m for m in mags) / 2
    xs = [sum((spec[j] * cmath.exp(2j * math.pi * j * n / NLEN)).real for j in range(1, NLEN // 2)) for n in range(NLEN)]
    p = sum(x * x for x in xs) / NLEN
    sc = math.sqrt(p_want / p) if p > 0 else 0
    return [x * sc * gain for x in xs]


# --- the CoCo's form ---------------------------------------------------------------------------------------------
#
# The mixer (src/kern/sndf.asm): a sample every LINES lines of the GIME; per voice a 16-bit phase stepped, bits 8 to
# 13 the index into the voice's 64-byte table in low RAM, the values (0 to 255, each voice's swing from 0) summed and
# held to 255, the DAC's six bits the top ones. At each tick (the AdLib driver's 72.8 a second) the streams' events: per voice its base
# table (a period, int8, stored once: `norm`), its level (1.5 dB steps), its phase's step, the vibrato and tremolo
# the chip's LFOs give it (run by the tick: VIB, TREM), a new start of its phase; then each voice whose table or
# level (with the tremolo) changed has its table copied from the base, scaled through the level's row of VOL.

QA = 1.5                                # a level step, dB
LONG = 0x4000                           # a long table's id has this bit
NLEV = 32                               # levels 0 to 31 (31 is 46.5 dB down)
VIB_N, TREM_N = 12, 20                  # the LFOs' periods in ticks (6.07 and 3.7 Hz at 72.8)
MUS_SLOTS = 8                           # the music's voices; the click's is the ninth


def lfo_tables():
    """VIB[mode][t]: the phase step's change over 8,192 (0 none, 1 7 cents, 2 14 cents); TREM[mode][t]: levels added
    (0 none, 1 1 dB, 2 4.8 dB), a triangle"""
    vib = [[0] * VIB_N]
    for cents in (7, 14):
        d = (2 ** (cents / 1200) - 1) * 8192
        vib.append([round(math.sin(2 * math.pi * t / VIB_N) * d) for t in range(VIB_N)])
    trem = [[0] * TREM_N]
    for db in (1.0, 4.8):
        trem.append([round((1 - abs(1 - 2 * t / TREM_N)) * db / QA) for t in range(TREM_N)])
    return vib, trem


VIB, TREM = lfo_tables()
BANDS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 19, 24, 31]   # a base table's top harmonic, one of these


def band(top: int) -> int:
    return max(b for b in BANDS if b <= top)


def vol_table(gain: float, bias: int = 0) -> list[list[int]]:
    """VOL[L][n + 128]: the base table's value n at level L in the mixer's units (GAIN: a full carrier's swing), from
    0: each voice's lowest point at the DAC's bottom, so that silence is the bottom, the level the sound has while the
    stick's reads mute it (step N8's listening: a mute from the middle is a 60 Hz buzz); with BIAS (128), about it (the intro,
    which reads no stick: a level's change then moves no offset)"""
    out = []
    for L in range(NLEV):
        g = gain * 10 ** (-QA * L / 20) / 2
        at = bias or round(g)
        out.append([max(0, min(255, round(n * g / 127) + at)) for n in range(-128, 128)])
    return out


class Reduced:
    """a sound in the CoCo's form: the base tables it needs (ids into the shared list), and per tick per slot the
    voice's state (table id, level, step, vib, trem, reset) or None"""

    def __init__(self, rows, ticks):
        self.rows = rows
        self.ticks = ticks


class Norms(dict):
    """the base tables: (wave, lowest harmonic, top harmonic, length) -> id, an id a place of TLEN bytes; a long one
    (2 TLEN) has an even id, and the id with LONG is what a voice's table word carries"""

    def __init__(self):
        super().__init__()
        self.n = 0
        self.gap = []

    def place(self, key) -> int:
        if key not in self:
            if key[3] > TLEN:
                if self.n & 1:
                    self.gap.append(self.n)
                    self.n += 1
                self[key] = self.n | LONG
                self.n += 2
            elif self.gap:
                self[key] = self.gap.pop()
            else:
                self[key] = self.n
                self.n += 1
        return self[key]


def reduce(log: str, fs: float, k: int, norms: Norms, waves: Waves, qm: int = 2, th: float = 99.0,
           long: bool = False, choosy: bool = False) -> list:
    """the chip log to K slots of voice states a tick: (table id, level, step, vib, trem, reset); NORMS gains the base
    tables; with LONG, a note below LOWF a table of 2 TLEN; with CHOOSY, the voices by `choose` and no tremolo of 1 dB
    (less than a level)"""
    ticks = trace(log)
    bd = bd_at(log)
    slots = voices(ticks, bd, fs, k, qm, waves if choosy else None, th)
    waves.need(v.wave for row in slots for v in row if v)
    out = []
    for t, row in enumerate(slots):
        b = bd(t)
        st = []
        for v in row:
            if v is None:
                st.append(None)
                continue
            c = ticks[t][v.ch]
            f = v.freq
            if c.r23 & 0x40:                    # the vibrato is the CoCo's: the note's own pitch here
                f = c.fnum * OPL_FS / (1 << (20 - c.block)) / (2 if v.wave[7] == 2048 else 1)
            while f > 0.45 * fs:
                f /= 2
            top = band(min(TLEN // 2 - 1, int(0.45 * fs / f)))
            low = min(top, max(1, math.ceil(LOWEST / f)))
            n = 2 * TLEN if long and f < LOWF else TLEN
            tid = norms.place((v.wave, low, top, n))
            lev = round((c.a2 if not (c.rc0 & 1) else min(c.a1, c.a2)) * DB_UNIT / QA)
            if lev >= NLEV:
                st.append(None)
                continue
            vib = (2 if b & 0x40 else 1) if c.r23 & 0x40 else 0
            trem = (2 if b & 0x80 else 0 if choosy else 1) if c.r23 & 0x80 else 0
            stp = round(f * (n * 256) / fs)
            st.append((tid, lev, stp, vib, trem, v.reset))
        out.append(st)
    return out


def cap_copies(rows, cmax: int):
    """at most CMAX tables a tick to be copied (a new base or a new level; a long one counts two): the CoCo's tick
    copies each at about 800 cycles, and a tick that runs past the next one's time costs the intro its drawing and, past four,
    the music its ticks. The rest keep what they had and take theirs at a later tick: new notes first, then the
    largest change of level"""
    out, cur = [], [None] * (len(rows[0]) if rows else 0)
    pend_rst = [False] * len(cur)
    for row in rows:
        want = []
        for s, v in enumerate(row):
            c = cur[s]
            if v is None:
                continue
            if c is None or v[0] != c[0] or v[1] != c[1]:
                new = c is None or v[0] != c[0] or v[5]
                want.append((0 if new else 1, -abs(v[1] - (c[1] if c else 0)), s))
        take, left = set(), cmax
        for _, _, s in sorted(want):
            cost = 2 if row[s][0] & LONG else 1
            if cost <= left or not take:
                take.add(s)
                left -= cost
        nrow = []
        for s, v in enumerate(row):
            c = cur[s]
            if v is None:
                nrow.append(None)
                cur[s] = None
                pend_rst[s] = False
                continue
            if c is None or v[0] != c[0] or v[1] != c[1]:
                if s in take:
                    nv = (v[0], v[1], v[2], v[3], v[4], v[5] or pend_rst[s])
                    pend_rst[s] = False
                elif c is None:
                    nrow.append(None)                # (a new voice a tick later)
                    pend_rst[s] = True
                    continue
                else:
                    pend_rst[s] = pend_rst[s] or v[5]
                    nv = c[:5] + (False,) if v[0] != c[0] else (c[0], c[1], v[2], v[3], v[4], False)
            else:
                nv = v[:5] + (v[5] or pend_rst[s],)
                pend_rst[s] = False
            nrow.append(nv)
            cur[s] = nv
        out.append(nrow)
    return out


def norm_tables(norms: Norms, waves: Waves, fs: float) -> dict[int, list[int]]:
    """each base table by its id: TLEN (or 2 TLEN) int8, the period with the harmonics from LOWEST to 0.45 FS at its
    note, 127 a full carrier"""
    out = {}
    for (wave, low, top, size), i in norms.items():
        _, z = waves.h[wave]
        t = []
        for n in range(size):
            s = 0.0
            for kk in range(low - 1, top):
                s += (z[kk] * cmath.exp(2j * math.pi * (kk + 1) * n / size)).real
            t.append(max(-128, min(127, round(s * 127 / 4084))))
        out[i] = t
    return out


def encode(rows, nslots: int, base: int = 0) -> bytes:
    """the stream: per tick H (bit s: slot BASE + s has an event), then per such slot an event byte E and its payload;
    H = 0 and n: n ticks with no event (n = 0: the end). E < 80h: the level E alone. E >= 80h: bit 6 a word follows,
    the table (bits 0 to 9, bit 14 a long one) with the vibrato (10, 11) and the tremolo (12, 13); bit 5 a word, the step; bit 4 the
    phase from 0; bit 3 the slot silent; bit 0 a byte, the level"""
    out = bytearray()
    prev = [None] * nslots
    idle = 0
    for row in rows:
        h, body = 0, bytearray()
        for s in range(nslots):
            v, p = row[s], prev[s]
            if v == p or (v is not None and p is not None and v[:5] == p[:5] and not v[5]):
                continue
            h |= 1 << s
            if v is None:
                body.append(0x88)
            elif p is not None and v[0] == p[0] and v[2:5] == p[2:5] and not v[5]:
                body.append(v[1])
            else:
                e = 0x80
                pay = bytearray()
                if p is None or v[0] != p[0] or v[3:5] != p[3:5]:
                    e |= 0x40
                    pay += (v[0] | v[3] << 10 | v[4] << 12).to_bytes(2, "big")
                if p is None or v[2] != p[2]:
                    e |= 0x20
                    pay += v[2].to_bytes(2, "big")
                if v[5] or p is None:
                    e |= 0x10
                if p is None or v[1] != p[1]:
                    e |= 0x01
                    pay.append(v[1])
                body.append(e)
                body += pay
            prev[s] = v
        if not h:
            idle += 1
            if idle == 255:
                out += bytes([0, 255])
                idle = 0
            continue
        if idle:
            out += bytes([0, idle])
            idle = 0
        out.append(h)
        out += body
    if idle:
        out += bytes([0, idle])
    out += bytes([0, 0])
    return bytes(out)


class Mixer:
    """src/kern/sndf.asm, operation for operation: the streams read a tick at a time, the slots' states, the tables
    copied and scaled, the samples"""

    def __init__(self, norm, vol, fs: float, nslots: int, bias: int = 0):
        self.norm, self.vol, self.fs, self.n, self.bias = norm, vol, fs, nslots, bias
        self.tabid = [0] * nslots
        self.lev = [0] * nslots
        self.base = [0] * nslots
        self.vib = [0] * nslots
        self.trem = [0] * nslots
        self.on = [False] * nslots
        self.phase = [0] * nslots
        self.buf = [[0] * TLEN for _ in range(nslots)]
        self.bufkey = [None] * nslots
        self.step = [0] * nslots
        self.t = 0                              # the tick count (the LFOs')
        self.copies = 0
        self.clips = 0

    def event(self, s: int, e: int, data, i: int) -> int:
        if e < 0x80:
            self.lev[s] = e
            return i
        if e & 0x08:
            self.on[s] = False
            return i
        if e & 0x40:
            w = data[i] << 8 | data[i + 1]
            i += 2
            self.tabid[s], self.vib[s], self.trem[s] = w & (0x3FF | LONG), (w >> 10) & 3, (w >> 12) & 3
        if e & 0x20:
            self.base[s] = data[i] << 8 | data[i + 1]
            i += 2
        if e & 0x10:
            self.phase[s] = 0
        if e & 0x01:
            self.lev[s] = data[i]
            i += 1
        self.on[s] = True
        return i

    def settle(self):
        """after the tick's events: each voice's table (copied when its base or its level with the tremolo changed)
        and its step with the vibrato"""
        for s in range(self.n):
            if not self.on[s]:
                continue
            lv = min(NLEV - 1, self.lev[s] + TREM[self.trem[s]][self.t % TREM_N])
            key = (self.tabid[s], lv)
            if key != self.bufkey[s]:
                row = self.vol[lv]
                self.buf[s] = [row[x + 128] for x in self.norm[self.tabid[s]]]
                self.bufkey[s] = key
                self.copies += 1
            v = VIB[self.vib[s]][self.t % VIB_N]
            d = (self.base[s] * abs(v)) >> 13
            self.step[s] = (self.base[s] + (d if v >= 0 else -d)) & 0xFFFF
        self.t += 1

    def samples(self, n: int, out):
        act = [s for s in range(self.n) if self.on[s]]
        for _ in range(n):
            u = self.bias - self.bias * len(act)
            for s in act:
                p = (self.phase[s] + self.step[s]) & 0xFFFF
                self.phase[s] = p
                u += self.buf[s][(p >> 8) & (len(self.buf[s]) - 1)]
            if not 0 <= u <= 255:
                u = 255 if u > 0 else 0
                self.clips += 1
            out.append(u >> 2)


class Stream:
    def __init__(self, data: bytes, base: int):
        self.d, self.i, self.idle, self.base = data, 0, 0, base

    def tick(self, mx: Mixer) -> bool:
        """one tick of the stream's events into the mixer; False at its end"""
        if self.i is None:
            return False
        if self.idle:
            self.idle -= 1
            return True
        h = self.d[self.i]
        self.i += 1
        if h == 0:
            n = self.d[self.i]
            self.i += 1
            if n == 0:
                self.i = None
                return False
            self.idle = n - 1
            return True
        for s in range(8):
            if h >> s & 1:
                e = self.d[self.i]
                self.i = mx.event(self.base + s, e, self.d, self.i + 1)
        return True


def tick_samples(fs: float):
    """the samples a tick, whole and the fraction in 256ths, as the mixer counts them"""
    x = fs / TICK_HZ
    return int(x), round((x - int(x)) * 256)


def play(streams, norm, vol, fs: float, nslots: int, nticks: int, bias: int = 0):
    """the mixer from silence, each (tick, stream) started at its tick; the DAC's levels"""
    mx = Mixer(norm, vol, fs, nslots, bias)
    tn, tf = tick_samples(fs)
    acc = 0
    out = array.array("B")
    live = []
    for t in range(nticks):
        for t0, st in streams:
            if t0 == t:
                live.append(st)
        for st in list(live):
            if not st.tick(mx):
                live.remove(st)
                for s in range(st.base, st.base + 8):
                    if s < nslots:
                        mx.on[s] = False
        mx.settle()
        acc += tf
        n = tn + (acc >> 8)
        acc &= 255
        mx.samples(n, out)
    return out, mx


# --- the mixer --------------------------------------------------------------------------------------------------------

def mix(slots_by_tick, waves: Waves, fs: float, gain: float, qa: float = 1.5):
    """the CoCo's samples (each the DAC's 6-bit level) and what the tables cost: each tick the slots' tables (wave, top
    harmonic, amplitude step), the 16-bit phase stepped (a table's index the phase's bits 8 to 13, a noise's 8 to 15),
    the int8 samples summed from 128 and clamped to 0..255, the top six bits"""
    tick_n = fs / TICK_HZ
    k = len(slots_by_tick[0])
    phase = [0] * k
    step = [0] * k
    tab: list = [None] * k
    out = array.array("B")
    cache: dict = {}
    keys_per_tick = []
    clips = 0
    acc = 0.0
    for slots in slots_by_tick:
        keys = []
        for s, v in enumerate(slots):
            if v is None:
                tab[s] = None
                continue
            nz = waves.h[v.wave][0] >= NOISY
            f = v.freq
            while not nz and f > 0.45 * fs:
                f /= 2                              # past the half sample rate: an octave down
            top = 0 if nz else min(TLEN // 2 - 1, int(0.45 * fs / f))
            aq = round(v.amp_db / qa)
            key = (v.wave, top, aq, nz)
            keys.append(key)
            if key not in cache:
                t = table(waves, v.wave, f, fs, gain * 10 ** (-aq * qa / 20))
                cache[key] = None if t is None else [max(-128, min(127, round(x))) for x in t]
            tab[s] = cache[key]
            if nz:
                step[s] = 256                       # a noise: one sample a sample
            else:
                step[s] = round(f * (TLEN * 256) / fs) & 0xFFFF
            if v.reset:
                phase[s] = 0
        keys_per_tick.append(keys)
        acc += tick_n
        n = int(acc)
        acc -= n
        act = [(s, tab[s], step[s], tab[s] is not None and len(tab[s]) == NLEN) for s in range(k) if tab[s] is not None]
        for _ in range(n):
            u = 128
            for s, t, st, nz in act:
                p = (phase[s] + st) & 0xFFFF
                phase[s] = p
                u += t[(p >> 8) & (NLEN - 1 if nz else TLEN - 1)]
            if u < 0:
                u, clips = 0, clips + 1
            elif u > 255:
                u, clips = 255, clips + 1
            out.append(u >> 2)
    return out, cache, keys_per_tick, clips


def write_wav(path: str, levels, fs: float, rate: int = 44100):
    """the DAC's levels held for each sample, at RATE, with the AC coupling's 20 Hz high pass"""
    n = int(len(levels) * rate / fs)
    r = math.exp(-2 * math.pi * 20.0 / rate)
    hx = hy = 0.0
    buf = array.array("h")
    for i in range(n):
        x = (levels[min(len(levels) - 1, int(i * fs / rate))] - 31.5) / 32.0
        y = r * (hy + x - hx)
        hx, hy = x, y
        buf.append(max(-32767, min(32767, int(y * 20000))))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(buf.tobytes())


def envelope(path: str, ms: float = 10.0) -> list[float]:
    with wave.open(path, "rb") as w:
        rate, n = w.getframerate(), w.getnframes()
        data = array.array("h", w.readframes(n))
    step = int(rate * ms / 1000)
    return [math.sqrt(sum(x * x for x in data[i:i + step]) / step) for i in range(0, len(data) - step, step)]


def corr(a, b) -> float:
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sab / (sa * sb) if sa and sb else 0.0


def cmd_model(a) -> int:
    fs = fs_of(a.lines)
    ticks = trace(a.log)
    slots = voices(ticks, bd_at(a.log), fs, a.voices)
    waves = Waves()
    waves.need(v.wave for row in slots for v in row if v)
    # the gain: the chip's full-scale carrier (about 4,084) to GAIN_FS of the mixer's units
    gain = a.gain / 4084.0
    lv, cache, kpt, clips = mix(slots, waves, fs, gain)
    write_wav(a.out, lv, fs)
    live = [len(set(k)) for k in kpt]
    new = 0
    seen_prev: set = set()
    for k in kpt:
        new += len(set(k) - seen_prev)
        seen_prev = set(k)
    noisy = sum(1 for w in waves.h.values() if w[0] >= NOISY)
    print("nfm: %s: %.1f s at %.0f Hz, %d voices; %d waves (%d noise), %d tables; %d changes of table (%.1f a tick); "
          "%d samples clipped" % (a.out, len(lv) / fs, fs, a.voices, len(waves.h), noisy, len(cache), new,
                                  new / len(kpt), clips))
    if a.ref:
        print("nfm: envelope correlation with %s: %.3f" % (a.ref, corr(envelope(a.out), envelope(a.ref))))
    return 0


DBLK = [0x16, 0x17, 0x18, 0x03]         # the data's blocks during the start (src/kern/sndf.asm's window, slot 5)
DWIN = 0xA000
BLK = 0x2000


INTRO_DBLK = [0x16, 0x17, 0x28, 0x29] + list(range(0x2B, 0x30))   # the intro's (src/kern/intro.asm FM_SOUND: $28 to
#                    $2F are read back from START.IMG as it ends; not $2A, which holds one of boot1's 6309 patches)


def layout(norm, streams, dblk=None):
    """the data's bytes (the base tables from 0, then each stream) and each stream's start (its block's index, its
    address in the window)"""
    dblk = dblk or DBLK
    d = bytearray(TLEN * max((i & ~LONG) + len(t) // TLEN for i, t in norm.items()))
    for i, t in norm.items():
        at = TLEN * (i & ~LONG)
        d[at:at + len(t)] = bytes(x & 0xFF for x in t)
    starts = []
    for st in streams:
        starts.append((len(d) >> 13, DWIN + (len(d) & (BLK - 1))))
        d += st
    if len(d) > len(dblk) * BLK:
        raise SystemExit("nfm: the data is %d bytes, more than %d blocks" % (len(d), len(dblk)))
    return bytes(d), starts


def chargen_form(music: str, click: str, lines: int, gain: float):
    fs = fs_of(lines)
    waves = Waves()
    norms = Norms()
    mus = reduce(music, fs, MUS_SLOTS, norms, waves)
    clk = reduce(click, fs, 1, norms, waves)
    norm = norm_tables(norms, waves, fs)
    vol = vol_table(gain)
    return fs, mus, clk, norm, vol, encode(mus, MUS_SLOTS), encode(clk, 1)


def cmd_chargen(a) -> int:
    """character creation's music (game sound 14h) and the click (4Ch) in the CoCo's form; the music's WAV as the
    mixer plays it; with --dir, the mixer's includes and data (fmd.inc, fmdt.inc, data.bin, vol.bin)"""
    fs, mus, clk, norm, vol, ms, cs = chargen_form(a.music, a.click, a.lines, a.gain)
    lv, mx = play([(0, Stream(ms, 0))], norm, vol, fs, MUS_SLOTS + 1, len(mus) + 2)
    write_wav(a.out, lv, fs)
    print("nfm: the music %d ticks, %d bytes; the click %d ticks, %d bytes; %d base tables (%d bytes); %d copies "
          "(%.2f a tick); %s: %.1f s, %d samples held at the DAC's top" % (
              len(mus), len(ms), len(clk), len(cs), len(norm), len(norm) * TLEN, mx.copies, mx.copies / len(mus),
              a.out, len(lv) / fs, mx.clips))
    if a.ref:
        print("nfm: envelope correlation with %s: %.3f" % (a.ref, corr(envelope(a.out), envelope(a.ref))))
    if a.dir:
        write_dir(Path(a.dir), fs, norm, vol, [ms, cs], DBLK, a.lines, MUS_SLOTS + 1, MUS_SLOTS, 0, TLEN)
    return 0


def write_dir(d: Path, fs: float, norm, vol, streams, dblk, lines: int, nv: int, mus: int, bias: int, bufn: int):
    """the mixer's includes (fmd.inc: the counts and the streams' starts; fmp.inc: what its starter needs, the lines a
    sample and a tick's samples; fmdt.inc: DBLK and the LFOs' rows; fmv.inc: the voices' records) and its data (data.bin: the base tables and the streams, in DBLK's blocks; vol.bin: the levels' rows)"""
    d.mkdir(parents=True, exist_ok=True)
    data, ((mb, ma), (cb, ca)) = layout(norm, streams, dblk)
    tn, tf = tick_samples(fs)
    (d / "fmd.inc").write_text("\n".join([
        "* fmd.inc (tools/nfm.py; do not edit)",
        "TICK_N          EQU     %d" % tn,
        "TICK_F          EQU     %d" % tf,
        "NV              EQU     %d" % nv,
        "MUS_N           EQU     %d" % mus,
        "BIAS            EQU     %d" % bias,
        "DACOFF          EQU     %d" % (bias | 3),
        "VIB_N           EQU     %d" % VIB_N,
        "TREM_N          EQU     %d" % TREM_N,
        "M_BLK           EQU     %d" % mb,
        "M_ADDR          EQU     $%04X" % ma,
        "C_BLK           EQU     %d" % cb,
        "C_ADDR          EQU     $%04X" % ca, ""]))
    rows = ["* fmdt.inc (tools/nfm.py; do not edit)",
            "DBLK    FCB     " + ",".join("$%02X" % b for b in dblk)]
    for name, tab in (("VIBT", VIB), ("TREMT", TREM)):
        rows.append(name)
        for r in tab:
            rows.append("        FCB     " + ",".join("$%02X" % (v & 0xFF) for v in r))
    (d / "fmdt.inc").write_text("\n".join(rows) + "\n")
    (d / "fmp.inc").write_text("* fmp.inc (tools/nfm.py; do not edit)\nFM_LINES        EQU     %d\n"
                               "FM_TICK         EQU     %d\n" % (lines, tn))
    rec = ["* fmv.inc (tools/nfm.py; do not edit): src/kern/sndf.asm's voices"]
    for v in range(nv):
        rec += ["        FCB     0,0,0,0,0,0", "        FDB     0,0", "        FCB     $FF,$3F", "        FDB     0,0,0",
                "        FDB     BUF+%d,ph+%d" % (v * bufn, 2 * v)]
    (d / "fmv.inc").write_text("\n".join(rec) + "\n")
    (d / "data.bin").write_bytes(data.ljust(len(dblk) * BLK, b"\0"))
    (d / "vol.bin").write_bytes(bytes(v & 0xFF for row in vol for v in row))
    print("nfm: %s: the data %d bytes of %d" % (d, len(data), len(dblk) * BLK))


INTRO_QM, INTRO_GAIN = 4, 230.0         # the intro's modulator step (3 dB: its tables fit) and gain (its peaks fit)
INTRO_CMAX = 2                          # the intro's copies a tick (cap_copies)
INTRO_LINES = int(os.environ.get("FM_ILINES", 5))          # its lines a sample (5: 3,140 samples a second)
INTRO_VOICES = int(os.environ.get("FM_IVOICES", 5))        # its voices (scripts/n1.sh: to try others)
INTRO_TH = 24.0                         # none more than so many dB under the loudest
INTRO_BIAS = 128


def intro_form(log: str, lines: int = INTRO_LINES, gain: float = INTRO_GAIN, k: int = INTRO_VOICES):
    fs = fs_of(lines)
    waves = Waves()
    norms = Norms()
    rows = cap_copies(reduce(log, fs, k, norms, waves, INTRO_QM, INTRO_TH, True, True), INTRO_CMAX)
    norm = norm_tables(norms, waves, fs)
    return fs, rows, norm, vol_table(gain, INTRO_BIAS), encode(rows, k)


def cmd_intro(a) -> int:
    """the intro's sound (tools/nfmcap.py's log: the AdLib driver given INTRO.EXE's calls on the CoCo's timeline) in
    the CoCo's form; its WAV as the mixer plays it; the mixer's includes and data in DIR (src/kern/sndf.asm INTRO)"""
    fs, rows, norm, vol, st = intro_form(a.log, a.lines, a.gain, a.voices)
    lv, mx = play([(0, Stream(st, 0))], norm, vol, fs, a.voices, len(rows) + 2, INTRO_BIAS)
    write_wav(a.out, lv, fs)
    print("nfm: the intro %d ticks, %d bytes; %d base tables (%d bytes); %d copies (%.2f a tick); %s: %.1f s, "
          "%d samples held at the DAC's top" % (len(rows), len(st), len(norm), len(norm) * TLEN, mx.copies,
                                                 mx.copies / len(rows), a.out, len(lv) / fs, mx.clips))
    write_dir(Path(a.dir), fs, norm, vol, [st, bytes([0, 0])], INTRO_DBLK, a.lines, a.voices, a.voices, INTRO_BIAS,
              2 * TLEN)
    return 0


def cmd_pack(a) -> int:
    """FMM.BIN, the card's file (src/kern/sndf.asm): blocks $14 (the tick's code at $6000, the low code in its last
    512 bytes, which the start copies to $0200), $15 (the levels' table), then the data's (DBLK's order)"""
    b = Path(a.decb).read_bytes()
    d = Path(a.dir)
    blk14 = bytearray(BLK)
    i = 0
    while b[i] == 0:
        n, at = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        seg = b[i + 5:i + 5 + n]
        if 0x0200 <= at and at + n <= 0x0400:
            o = 0x1E00 + at - 0x0200
        elif 0x6000 <= at and at + n <= 0x7E00:
            o = at - 0x6000
        else:
            raise SystemExit("nfm: a segment of %d bytes at $%04X is outside the code's room" % (n, at))
        blk14[o:o + n] = seg
        i += 5 + n
    img = bytes(blk14) + (d / "vol.bin").read_bytes() + (d / "data.bin").read_bytes()
    assert len(img) % BLK == 0
    Path(a.out).write_bytes(img)
    print("nfm: %s, %d KB" % (a.out, len(img) // 1024))
    return 0


def cmd_taps(a) -> int:
    """lua/n1.lua N1_FM: tickn, vrec, the voices (src/kern/sndf.asm's listing)"""
    import re
    at = {}
    for ln in Path(a.lst).read_text().splitlines():
        m = re.match(r"\[ G\] (\w+)\s+([0-9A-F]{4})", ln.strip())
        if m:
            at[m.group(1)] = int(m.group(2), 16)
    print("%04X %04X %X" % (at["tickn"], at["vrec"], at["NV"]))
    return 0


def cmd_check(a) -> int:
    """the session's ticks (lua/n1.lua N1_FM, fm.txt) against the mixer's model given the same requests: at each tick
    the live voices, each one's table (its base and its level with the tremolo) and its step ("F TIME ACKS voice:table:level:step
    ...", TIME MAME's seconds, ACKS the FIRQs since the last tick)"""
    if a.intro:
        fs, _, norm, vol, ms = intro_form(a.music, a.lines or INTRO_LINES, k=a.voices)
        cs, nv = bytes([0, 0]), a.voices
    else:
        fs, mus, clk, norm, vol, ms, cs = chargen_form(a.music, a.click, a.lines or 4, a.gain)
        nv = MUS_SLOTS + 1
    mx = Mixer(norm, vol, fs, nv)
    streams = {}
    n = bad = reqs = 0
    for ln in Path(a.session, "fm.txt").read_text().splitlines():
        t = ln.split()
        if t[0] == "R":
            k = int(t[1])
            reqs += 1
            if k == 3:
                streams.clear()
                mx.on = [False] * mx.n
                continue
            st = Stream(ms, 0) if k == 1 else Stream(cs, MUS_SLOTS)
            streams[k] = st
            for s in range(st.base, min(mx.n, st.base + (8 if k == 1 else 1))):
                mx.on[s] = False
                mx.bufkey[s] = None
            continue
        for k in sorted(streams):
            st = streams[k]
            if not st.tick(mx):
                del streams[k]
                for s in range(st.base, min(mx.n, st.base + (8 if k == 1 else 1))):
                    mx.on[s] = False
        mx.settle()
        want = ["%d:%d:%d:%d" % (s, mx.bufkey[s][0] & 0x3FF, mx.bufkey[s][1], mx.step[s]) for s in range(mx.n) if mx.on[s]]
        n += 1
        if t[3:] != want:
            bad += 1
            if bad <= 5:
                print("nfm: tick %d: the CoCo %s, the model %s" % (n, " ".join(t[3:]), " ".join(want)))
    print("nfm: %d ticks, %d requests; %d not the model's" % (n, reqs, bad))
    return 1 if bad or not n else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("model")
    m.add_argument("log")
    m.add_argument("out")
    m.add_argument("--lines", type=int, default=3, help="the GIME's lines a sample (3: 5,233 Hz)")
    m.add_argument("--voices", type=int, default=8)
    m.add_argument("--gain", type=float, default=40.0, help="a carrier at full level, in the mixer's units (4 a DAC step)")
    m.add_argument("--ref")
    c = sub.add_parser("chargen")
    c.add_argument("music")
    c.add_argument("click")
    c.add_argument("out")
    c.add_argument("--lines", type=int, default=4)
    c.add_argument("--gain", type=float, default=210.0)
    c.add_argument("--ref")
    c.add_argument("--dir", help="write the mixer's includes and data here")
    k = sub.add_parser("pack")
    k.add_argument("decb")
    k.add_argument("dir")
    k.add_argument("out")
    t = sub.add_parser("taps")
    t.add_argument("lst")
    h = sub.add_parser("check")
    h.add_argument("music")
    h.add_argument("click")
    h.add_argument("session")
    h.add_argument("--lines", type=int, default=0)
    h.add_argument("--voices", type=int, default=INTRO_VOICES)
    h.add_argument("--gain", type=float, default=210.0)
    h.add_argument("--intro", action="store_true", help="the intro's: MUSIC its log, CLICK unused")
    i = sub.add_parser("intro")
    i.add_argument("log")
    i.add_argument("out")
    i.add_argument("dir")
    i.add_argument("--lines", type=int, default=INTRO_LINES)
    i.add_argument("--voices", type=int, default=INTRO_VOICES)
    i.add_argument("--gain", type=float, default=INTRO_GAIN)
    a = ap.parse_args(argv)
    return {"model": cmd_model, "chargen": cmd_chargen, "pack": cmd_pack, "taps": cmd_taps, "check": cmd_check,
            "intro": cmd_intro}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
