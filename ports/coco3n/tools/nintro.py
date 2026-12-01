#!/usr/bin/env python3
"""nintro.py: the intro on the CoCo (step N8c, docs/PLAN.md 4.8): INTRO.EXE's scenes as the calls they make.

  nintro.py record OUT.pkl      run INTRO.EXE in the oracle (VGA, AdLib) and record what it draws: every call of the
                                graphics driver (MCGA.OVL's exports) with its arguments and time, the pages whenever a
                                call finds one changed by something else (the pictures' loads), the palettes, the
                                sound calls (PlaySound's read of the sound map), and the screen at every tick
  nintro.py model REC.pkl       the calls replayed on the pages, from the pictures alone: the screen must be the
                                oracle's at every tick (the recording holds all that the intro draws)
  nintro.py pack REC.pkl DIR/x  the CoCo's form: DIR/ops.bin (the op stream), images.bin, snd.bin, marks.pkl
  nintro.py ops DIR             the op stream run (Ops) against the replay at its marks
  nintro.py inc DIR/intro.inc   src/kern/intro.asm's include (and introt.asm, its tables)
  nintro.py dat DECB DIR OUT    INTRO.DAT, with the player assembled
  nintro.py check DIR SESSION   the CoCo's intro (lua/n1.lua N1_INTRO) against the op stream at each mark
  nintro.py taps LST            the mixer's operands for lua/n1.lua N1_INTROSND
  nintro.py sndcheck REC SESS [TIMING]  the intro's sound in that session against the DOS port's player, tick for tick
  nintro.py look REC.pkl DIR    the CoCo's intro as the host sees it: each palette's sixteen colours, the pictures
                                converted as they load, the calls replayed on 4-bit pages; PNGs of the oracle's screen
                                beside the CoCo's every 25 ticks (DIR/look-TICK.png)

The intro (whitepaper 5.15) is code, not data: seven scene functions whose loops draw and wait. Everything they draw
goes through the graphics driver (whitepaper 2.5): CopyPage, CopyRegion (8-pixel columns), ClearPage, DrawLine,
FillRect, GetSpriteCellRle (a shape cut from a page, zeros transparent) and DrawShape (or DrawShapeFlipped) to draw
it, GetPixel and PutPixel (the dissolves), SetPalette; the pictures are unpacked straight into page memory by
LoadPackedImage (ovl0:2B7F). On VGA (StartupGame's case 3, src/I0892.C) the pages are four: 0 the screen (A000h), and
2, 4, 6 (slots 2n and 2n + 1 one buffer). The CoCo replays the calls, not the pixels: the screen changes by 2.5 MB
over the intro, more than the card and the 6809 move in time beside the sound, while the calls are a few thousand.
"""
from __future__ import annotations

import pickle
import sys
from collections import Counter
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import wwfmt  # noqa: E402
sys.path.insert(0, str(HERE.parents[1] / "coco3/tools"))

DS = 0x1E9F                         # INTRO.EXE's DGROUP in the oracle (its load is fixed)
EXPORTS = 0x1ED2                    # the driver's export slots 7 to 46 (EOB's ds:8046 less the 6174h shift)
PAGE_SEGS = 0x28CC                  # gPageSegs (src/I0892.C)
DRAW_PAGE = 0x1FA1                  # gDrawPage (src/IOV0.C)
SOUND_MAP = 0x28A0                  # gSoundMap, a far pointer (src/IOV0.C)
END_TICK = 2730                     # past ShutdownGame (whitepaper 5.15.4: the hand-over at 2723 with AdLib)
CALLS = {7: "CopyPage", 10: "CopyRegion", 11: "ClearPage", 14: "DrawLine", 16: "FillRect", 18: "GetPixel",
         22: "Cut", 29: "PutPixel", 31: "DrawShapeFlipped", 35: "SetRegion", 36: "SetPalette", 38: "DrawShape"}
PICTURES = ["WESTWOOD", "AND", "SSI", "PRESENT", "DAND", "TITLE-V", "TEXT", "TOWRMAGE", "ORB", "WTRDP1", "WTRDP2",
            "WTRDP3", "KING", "ADVENTUR", "HANDS", "TUNNEL", "AVALANCH", "ZOOMTUNL"]
W, H = 320, 200
OVL = (nb.REPO / "build/re/intro-overlays/ovl00.bin").read_bytes()   # INTRO.EXE's overlay 0 (make overlays)


def picture(name: str) -> bytes:
    for pak in ("EOBDATA1.PAK", "EOBDATA4.PAK", "EOBDATA3.PAK", "EOBDATA2.PAK"):
        try:
            d = wwfmt.find("%s:%s.CMP" % (pak, name), nb.EOB)
        except (KeyError, FileNotFoundError, SystemExit):
            continue
        pix, _ = wwfmt.unpack(d)
        return bytes(pix[:64000])
    raise SystemExit("nintro: %s.CMP is in no PAK" % name)


def record(out: str) -> int:
    rets = set()
    r = run(rets)                       # (a first run finds where the cuts return to; hooks are added between chunks)
    if r is None:
        r = run(rets)
    Path(out).write_bytes(pickle.dumps(r))
    ev = r["events"]
    print("nintro: %s: %d calls, %d page looks, %d frames (%d changed), %d sound calls" % (
        out, sum(1 for e in ev if e[1] != "mem"), sum(1 for e in ev if e[1] == "mem"), len(r["frames"]),
        sum(1 for f in r["frames"] if f[1]), len(r["sounds"])))
    return 0


def run(rets: set):
    """one run of the intro: the record, or None if a cut returned where no hook was (rets then holds it)"""
    sys.path.insert(0, str(nb.REPO / "tools"))
    from oracle.run import build_machine
    from oracle.machine import Stop
    import unicorn

    m = build_machine("INTRO.EXE", "3 1 0 homie", sound="adlib")
    tick = m.insn_per_sec / 18.2065
    ev, frames, sounds = [], [], []
    st = {"hooked": False, "next": 0.0, "last": None, "crc": {}, "cut": None, "new": False}

    def w(seg, off):
        b = bytes(m.read(seg, off & 0xFFFF, 2))
        return b[0] | b[1] << 8

    def segs():
        return [w(DS, PAGE_SEGS + 2 * i) for i in range(8)]

    def pages_now(t):
        """a page changed since the last look and not by a call: its bytes (a picture's load, or the load's buffer)"""
        for p, seg in zip((0, 2, 4, 6), segs()[::2]):
            b = bytes(m.ega.vga[:64000]) if p == 0 else bytes(m.read(seg, 0, 64000))   # (A000h: the VGA's model)
            c = zlib.crc32(b)
            if st["crc"].get(p) != c:
                st["crc"][p] = c
                ev.append((t, "mem", p, zlib.compress(b, 1)))

    def call(uc, addr, size, slot):
        t = m.now() / tick
        if t > END_TICK:
            return
        ss, sp = m.get("ss"), m.get("sp")
        a = [w(ss, sp + 4 + 2 * i) for i in range(8)]
        dp = w(DS, DRAW_PAGE)
        if slot not in (18, 29):
            pages_now(t)
        if slot == 36:
            a = list(bytes(m.read(a[1], a[0], 768)))
        if slot == 7:
            sg = segs()
            a = [sg.index(a[0]), sg.index(a[1])]
        ev.append((t, CALLS[slot], dp, a))
        if slot == 22:
            ret = w(ss, sp + 2) * 16 + w(ss, sp)
            st["cut"] = len(ev) - 1
            if ret not in rets:
                rets.add(ret)
                st["new"] = True

    def cut_ret(uc, addr, size, _):
        if st["cut"] is not None:
            t, name, dp, a = ev[st["cut"]]
            ev[st["cut"]] = (t, name, dp, a + [m.get("dx"), m.get("ax")])
            st["cut"] = None

    def sound(uc, access, addr, size, value, _):
        sounds.append((m.now() / tick, addr - st["map"]))

    def blit(uc, addr, size, _):
        t = m.now() / tick
        ss, sp = m.get("ss"), m.get("sp")
        pages_now(t)
        ev.append((t, "BlitImage", 2, [w(ss, sp + 4 + 2 * i) for i in range(7)]))

    def chunk(mm):
        if mm.get("ds") == 0x312E:     # EOB.EXE's DGROUP: the intro has handed over
            raise Stop("hand-over")
        if "map" not in st and w(DS, SOUND_MAP + 2):    # (StartupGame allocates the map after the driver)
            st["map"] = w(DS, SOUND_MAP + 2) * 16 + w(DS, SOUND_MAP)
            mm.uc.hook_add(unicorn.UC_HOOK_MEM_READ, sound, begin=st["map"], end=st["map"] + 119)
        if "ovl" not in st:            # the overlay's code in memory: BlitImage (ovl0:09AD) writes page 2 itself
            mem = bytes(mm.uc.mem_read(0, 0xA0000))
            at = mem.find(OVL[0x9AD:0x9AD + 12])          # (its first bytes, before a relocated call)
            if at >= 0:
                st["ovl"] = at - 0x9AD
                mm.uc.hook_add(unicorn.UC_HOOK_CODE, blit, begin=at, end=at)
        if not st["hooked"]:
            ptrs = [(w(DS, EXPORTS + 4 * (i - 7) + 2), w(DS, EXPORTS + 4 * (i - 7))) for i in range(7, 47)]
            if ptrs[38 - 7][0]:
                for i, (seg, off) in enumerate(ptrs, 7):
                    if i in CALLS:
                        a = seg * 16 + off
                        mm.uc.hook_add(unicorn.UC_HOOK_CODE, call, user_data=i, begin=a, end=a)
                for a in rets:
                    mm.uc.hook_add(unicorn.UC_HOOK_CODE, cut_ret, begin=a, end=a)
                st["hooked"] = True
        t = mm.now()
        while t >= st["next"] and st["next"] / tick <= END_TICK:
            v, d = bytes(mm.ega.vga[:64000]), bytes(mm.ega.dac[:768])
            frames.append((t / tick, zlib.compress(v, 1) if v != st["last"] else None, d))   # (when it was looked at)
            st["last"] = v
            st["next"] += tick

    stop = m.run(int((END_TICK + 2) * tick), on_chunk=chunk)
    print("nintro: the run stopped at tick %.1f (%s)" % (m.now() / tick, stop))
    return None if st["new"] else {"events": ev, "frames": frames, "sounds": sounds}


class Model:
    """the driver's calls on four 8-bit pages (page n of slot 2n and 2n + 1)"""

    def __init__(self):
        self.pg = {p: bytearray(64000) for p in (0, 2, 4, 6)}
        self.region = (0, 40, 0, 200)          # SetRegion: left, right (columns), top, bottom (lines)
        self.shapes = {}                       # a cut's far pointer: (width, height, pixels)

    def page(self, slot: int) -> bytearray:
        return self.pg[slot & 6]

    def do(self, name: str, dp: int, a: list):
        if name == "CopyPage":
            self.page(a[1])[:] = self.page(a[0])
        elif name == "CopyRegion":
            # MCGA.OVL 05D4: an origin past the page does nothing, a negative one is 0; cols 1 to 40; a copy that
            # passes the bottom ends at line 198 (QUIRK: `sub cx, SCREEN_HEIGHT - 1`, so line 199 is never copied
            # there); the source is not clipped
            sc, sy, dc, dy, cols, rows, sp, dpg = (v - 65536 if v > 32767 else v for v in a[:8])
            if sc >= 40 or sy >= H or dc >= 40 or dy >= H or not 1 <= cols <= 40:
                return
            sc, sy, dc, dy = max(sc, 0), max(sy, 0), max(dc, 0), max(dy, 0)
            if dy + rows > H:
                rows -= dy + rows - (H - 1)
            if rows < 0:
                return
            if rows == 0 or sy + rows > H:
                raise SystemExit("nintro: CopyRegion %s: outside what the model knows" % a[:8])
            s, d = self.page(sp), self.page(dpg)
            for r in range(rows):
                o, q = (sy + r) * W + sc * 8, (dy + r) * W + dc * 8
                d[q:q + cols * 8] = s[o:o + cols * 8]
        elif name == "ClearPage":
            self.page(dp)[:] = bytes(64000)
        elif name in ("DrawLine", "FillRect"):
            x1, y1, x2, y2, c = (v - 65536 if v > 32767 else v for v in a[:5])
            p = self.page(dp)
            for y in range(max(0, min(y1, y2)), min(H - 1, max(y1, y2)) + 1):
                lo, hi = max(0, min(x1, x2)), min(W - 1, max(x1, x2))
                p[y * W + lo:y * W + hi + 1] = bytes([c & 0xFF]) * (hi - lo + 1)
        elif name == "PutPixel":
            if 0 <= a[0] < W and 0 <= a[1] < H:
                self.page(dp)[a[1] * W + a[0]] = a[2] & 0xFF
        elif name == "BlitImage":
            self.blit(*[v - 65536 if v > 32767 else v for v in a[:7]])
        elif name == "SetRegion":
            self.region = tuple(a[:4])
        elif name == "Cut":
            col, y, cols, rows = a[:4]
            p = self.page(dp + 1)
            pix = bytes(b for r in range(rows) for b in p[(y + r) * W + col * 8:(y + r) * W + (col + cols) * 8])
            self.shapes[(a[8], a[9])] = (cols * 8, rows, pix)
        elif name in ("DrawShape", "DrawShapeFlipped"):
            slot, off, seg, x, y = a[:5]
            x, y = (v - 65536 if v > 32767 else v for v in (x, y))
            w, h, pix = self.shapes[(seg, off)]
            p = self.page(slot)
            left, right, top, bottom = self.region
            for r in range(h):
                yy = y + r
                if not top <= yy < bottom:
                    continue
                for c in range(w):
                    v = pix[r * w + (w - 1 - c if name == "DrawShapeFlipped" else c)]
                    xx = x + c
                    if v and left * 8 <= xx < right * 8:
                        p[yy * W + xx] = v


    def blit(self, x1, y1, x2, y2, width, height, mode):
        """BlitImage (ovl0:09AD, src/IOV0.C) on page 2 (slot 3)"""
        p = self.pg[2]
        src, dst = x1 + y1 * W, x2 + y2 * W
        if mode == 1:
            while height > 0:
                for i in range(0, width, 2):
                    p[dst + i], p[dst + i + 1] = p[src + i], 0
                dst += W
                src += W
                for i in range(0, width, 2):
                    p[dst + i], p[dst + i + 1] = 0, p[src + i + 1]
                dst += W
                src += W
                height -= 2
        elif mode == 2:
            while height > 0:
                for i in range(0, width, 2):
                    p[dst + i], p[dst + i + 1] = p[src + i], 0
                dst += W
                p[dst:dst + width] = bytes(width)
                dst += W
                src += 2 * W
                height -= 2
        elif mode == 3:
            for row in range(height):
                if row % 3:
                    p[dst:dst + width] = bytes(width)
                else:
                    i = 0
                    while i < width - 3:
                        p[dst + i], p[dst + i + 1], p[dst + i + 2] = p[src + i], 0, 0
                        i += 3
                    p[dst + i:dst + width] = bytes(width - i)
                dst += W
                src += W


def model(rec: str, debug: bool = False) -> int:
    r = pickle.loads(Path(rec).read_bytes())
    pics = {zlib.crc32(picture(n)): n for n in PICTURES}
    mdl = Model()
    ev = sorted(r["events"], key=lambda e: e[0])
    loads, junk, bad = [], 0, 0
    k = 0
    frame = bytes(64000)
    pre = None
    for t, z, _dac in r["frames"]:
        while k < len(ev) and ev[k][0] < t:
            e = ev[k]
            k += 1
            if k == len(ev) or ev[k][0] >= t:
                pre = bytes(mdl.pg[0])         # (the call the frame may have caught while it drew, if it is long:
                                               # the frames after it too)
            if e[1] == "mem":
                b = zlib.decompress(e[3])
                if b == bytes(mdl.pg[e[2]]):
                    continue
                name = pics.get(zlib.crc32(b))
                if name:
                    loads.append((e[0], e[2], name))
                    mdl.pg[e[2]][:] = b
                else:
                    junk += 1                  # (LoadPackedImage's buffer: the packed file; left as it was)
                    if debug:
                        o = bytes(mdl.pg[e[2]])
                        d = [i for i in range(64000) if o[i] != b[i]]
                        ys, xs = [i // W for i in d], [i % W for i in d]
                        print("nintro: tick %.1f: page %d, %d bytes changed by no call (x %d to %d, y %d to %d); "
                              "the calls before: %s" % (e[0], e[2], len(d), min(xs), max(xs), min(ys), max(ys),
                                                         [(round(x[0], 1), x[1], x[2], x[3][:8]) for x in ev[k - 5:k - 1]
                                                          if x[1] != "mem"]))
                continue
            if e[1] == "GetPixel":
                continue
            mdl.do(e[1], e[2], e[3])
        if z is not None:
            frame = zlib.decompress(z)
        post = bytes(mdl.pg[0])
        if post != frame and (pre is None or any(f != a and f != b for f, a, b in zip(frame, pre, post))):
            n = sum(1 for i in range(64000) if post[i] != frame[i])
            if bad < 400:
                print("nintro: tick %.2f: %d pixels of the screen not the model's" % (t, n))
            bad += 1
    for t, p, n in loads:
        print("nintro: tick %7.1f: %s into page %d" % (t, n, p))
    print("nintro: %d ticks, %d with the screen not the model's; %d loads, %d other changes (load buffers)" % (
        len(r["frames"]), bad, len(loads), junk))
    return 1 if bad else 0


GAMUT = None


def gamut():
    global GAMUT
    if GAMUT is None:
        sys.path.insert(0, str(nb.REPO / "ports/coco3/tools"))
        import gime
        GAMUT = gime.GAMUT
    return GAMUT


def vga_cols(pal: list[int]):
    return [tuple(nb.vga_rgb(v & 0x3F) for v in pal[3 * i:3 * i + 3]) for i in range(256)]


class Epoch:
    """a palette's time (SetPalette to the next): its sixteen GIME colours, slot 0 black (index 0 and only index 0:
    the shapes' transparent colour), each VGA index's slot at each place of a 2x2 cell (dithered), and its nearest
    (the fills and lines)"""

    def __init__(self, t: float, pal: list[int]):
        self.t, self.pal, self.cl = t, pal, vga_cols(pal)
        self.gime = None

    def choose(self, cnt):
        import npal
        import palette_study as ps
        chosen = npal.choose(ps.Hist(Counter({self.cl[v]: n for v, n in cnt.items() if v}), True), [0], 14)
        self.gime = [0] + chosen + [0]          # (slot 15 black too: the dark colours' dither, never transparent)
        tabs = npal.view_tables(self.cl, self.gime[:15])
        self.tab = [[(15 if s == 0 else s) if v else 0 for v, s in enumerate(t)] for t in tabs]
        self.near = [0] + [1 + self.gime[1:].index(npal.nearest(self.cl[v], self.gime[1:])) for v in range(1, 256)]


def epochs(r) -> list[Epoch]:
    eps = [Epoch(t, a) for t, n, _, a in sorted(r["events"], key=lambda e: e[0]) if n == "SetPalette"]
    cnts = [Counter() for _ in eps]
    for t, z, _ in r["frames"][::3]:
        pass
    frame = bytes(64000)
    for i, (t, z, _) in enumerate(r["frames"]):
        if z is not None:
            frame = zlib.decompress(z)
        if i % 4:
            continue
        k = max(j for j, e in enumerate(eps) if e.t <= t) if eps[0].t <= t else 0
        cnts[k].update(frame[::7])
    for e, c in zip(eps, cnts):
        e.choose(c or Counter({0: 1}))
    return eps


class CoCo(Model):
    """the CoCo's replay: 4-bit pages (a byte a pixel here), the pictures converted as they load, the fills in their
    nearest, the dissolves' pixels as they are read"""

    def __init__(self):
        super().__init__()
        self.ep = None
        self.got = 0

    def load(self, page: int, pix: bytes, ep: Epoch):
        self.pg[page][:] = bytes(ep.tab[((i // W) & 1) * 2 + (i % W & 1)][v] for i, v in enumerate(pix))

    def do(self, name: str, dp: int, a: list):
        if name == "GetPixel":
            self.got = self.page(dp)[a[1] * W + a[0]] if 0 <= a[0] < W and 0 <= a[1] < H else 0
            return
        if name == "PutPixel":
            a = [a[0], a[1], self.got]
        elif name in ("DrawLine", "FillRect"):          # (in the 2x2 pattern of its colour, as the pictures)
            x1, y1, x2, y2, c = (v - 65536 if v > 32767 else v for v in a[:5])
            p = self.page(dp)
            for y in range(max(0, min(y1, y2)), min(H - 1, max(y1, y2)) + 1):
                for x in range(max(0, min(x1, x2)), min(W - 1, max(x1, x2)) + 1):
                    p[y * W + x] = self.ep.tab[(y & 1) * 2 + (x & 1)][c & 0xFF]
            return
        super().do(name, dp, a)


def look(rec: str, out: str) -> int:
    from PIL import Image
    r = pickle.loads(Path(rec).read_bytes())
    eps = epochs(r)
    pics = {zlib.crc32(picture(n)): n for n in PICTURES}
    ev = sorted(r["events"], key=lambda e: e[0])
    mdl, cc = Model(), CoCo()
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    k, frame, nx = 0, bytes(64000), 0
    g = gamut()
    for t, z, _ in r["frames"]:
        while k < len(ev) and ev[k][0] < t:
            e = ev[k]
            k += 1
            if e[1] == "mem":
                b = zlib.decompress(e[3])
                if b != bytes(mdl.pg[e[2]]) and zlib.crc32(b) in pics:
                    mdl.pg[e[2]][:] = b
                    if cc.ep:
                        cc.load(e[2], b, cc.ep)
                continue
            if e[1] == "SetPalette":            # every page afresh in the new colours (the PC's indices keep theirs)
                cc.ep = next(x for x in eps if x.t == e[0])
                for pn in (0, 2, 4, 6):
                    cc.load(pn, bytes(mdl.pg[pn]), cc.ep)
                continue
            if e[1] != "GetPixel":
                mdl.do(e[1], e[2], e[3])
            cc.do(e[1], e[2], e[3])
        if z is not None:
            frame = zlib.decompress(z)
        if t >= nx and cc.ep is not None:
            nx += 25
            im = Image.new("RGB", (640, 200))
            cl = cc.ep.cl
            im.paste(Image.frombytes("RGB", (W, H), bytes(c for v in frame for c in cl[v])), (0, 0))
            im.paste(Image.frombytes("RGB", (W, H), bytes(c for v in cc.pg[0] for c in g[cc.ep.gime[v]])), (W, 0))
            im.resize((1280, 480), Image.NEAREST).save(o / ("look-%04d.png" % int(t)))
    print("nintro: %s: %d looks; the palettes: %s" % (out, nx // 25, ["%.0f: %s" % (e.t, e.gime) for e in eps]))
    return 0


# --- the CoCo's form: INTRO.DAT (src/kern/intro.asm reads it) -------------------------------------------------------
#
# The card's file, in sectors: 0 the header; 1 to 16 the player (src/kern/intro.asm, its block, which the rules'
# r_title reads and calls); then the op stream (whole blocks, read to OPS_BLK on), the sound stream (to SND_BLK on),
# the pictures (64 sectors each, 32,000 bytes of 4-bit pixels, two a byte, the left one high).
# The header (big-endian): "EOBI", the op stream's first sector (u16) and blocks (u8), the sound's (u16, u8), the
# pictures' first sector (u16), the marks (u8).
#
# The op stream (src/kern/intro.asm run): a page is one of four (0 the screen, 1 to 3 the PC's pages 2, 4, 6), each a
# set of four consecutive blocks; a load reads into the spare set and swaps it in. Times are the mixer's ticks
# (72.8 a second, four to the PC's): an op runs at WAIT's tick or later.
OP_END, OP_WAIT, OP_LOAD, OP_PAL, OP_COPYPAGE, OP_RECT, OP_CLEAR, OP_FILL, OP_CUT, OP_SHAPE, OP_DISSOLVE, OP_BLIT, \
    OP_MARK, OP_HLINE, OP_VLINE, OP_CUTR, OP_SHAPER = range(17)
OP_NEXT = 0xFF                      # the stream goes on at the next block's start
BLK = 8192
SETS = 5                            # page sets: four pages and the spare (blocks SET_BLK + 4 n)
SET_BLK, SND_BLK, CODE_BLK, ARENA_BLK, OPS_BLK = 0x00, 0x14, 0x18, 0x20, 0x30
SND_BLKS, ARENA_BLKS, OPS_BLKS = 3, 7, 8
HDR_SECTORS, CODE_SECTORS = 1, 16
MARK_GAP = 24                       # a mark where the screen stays as it is this many mixer ticks (the harness looks)


def rle_class(b: int) -> int:
    """a shape's byte: 0 transparent, 1 opaque, 2 one nibble transparent"""
    return 0 if b == 0 else 1 if b & 0xF0 and b & 0x0F else 2


def rle_row(row: bytes) -> bytes:
    """a shape's row as src/kern/intro.asm o_cutr writes it: runs of one class, at most 63 bytes: n (1 to 63) n bytes
    passed, 80h + n and n bytes copied, C0h + n and n bytes merged; 0 the row's end"""
    out, i = bytearray(), 0
    while i < len(row):
        c, n = rle_class(row[i]), 1
        while i + n < len(row) and n < 63 and rle_class(row[i + n]) == c:
            n += 1
        if c == 0:
            out.append(n)
        else:
            out.append((0x80 if c == 1 else 0xC0) | n)
            out += row[i:i + n]
        i += n
    out.append(0)
    return bytes(out)


def pack_page(nib) -> bytes:
    return bytes((nib[i] << 4) | nib[i + 1] for i in range(0, 64000, 2))


def dissolves(ev):
    """the runs of GetPixel and PutPixel (Dissolve, ovl0:2C0D): each (index of its first, of its last, x0, y0, X, Y,
    the time of each row's first PutPixel, from, to), checked against Dissolve's walk"""
    out, i = [], 0
    while i < len(ev):
        if ev[i][1] != "GetPixel":
            i += 1
            continue
        j = i
        while j < len(ev) and ev[j][1] in ("GetPixel", "PutPixel"):
            j += 1
        pairs = [(ev[k], ev[k + 1]) for k in range(i, j, 2)]
        xs = [g[3][0] for g, _ in pairs]
        ys = [g[3][1] for g, _ in pairs]
        x0, y0 = min(xs), min(ys)
        w, h = len(set(xs)), len(set(ys))
        X = [x - x0 for x in xs[:w]]
        Y = [y - y0 for y in ys[:h]]
        for n, (g, p) in enumerate(pairs):
            row, col = divmod(n, w)
            if (g[3][0], g[3][1]) != (x0 + X[col], y0 + Y[(row + col) % h]) or p[3][:2] != g[3][:2]:
                raise SystemExit("nintro: the GetPixel run at tick %.1f is not Dissolve's walk" % g[0])
        if len(pairs) != w * h:
            raise SystemExit("nintro: the dissolve at tick %.1f has %d pixels, not %d" % (pairs[0][0][0], len(pairs), w * h))
        pace = [pairs[r * w][1][0] for r in range(h)]
        out.append((i, j - 1, x0, y0, X, Y, pace, pairs[0][0][2], pairs[0][1][2]))
        i = j
    return out


def live_after(ev, k: int, page: int) -> bool:
    """whether page's content matters after event k: read (copied, cut, dissolved from, shown) before it is wholly
    written (a load, CopyPage to it, ClearPage)"""
    if page == 0:
        return True
    pics = None
    for t, n, dp, a in ev[k + 1:]:
        if n == "mem" and dp == page:
            if pics is None:
                pics = {zlib.crc32(picture(x)) for x in PICTURES}
            if zlib.crc32(zlib.decompress(a)) in pics:
                return False
        elif n == "CopyPage":
            if a[0] & 6 == page:
                return True
            if a[1] & 6 == page:
                return False
        elif n == "CopyRegion" and a[6] & 6 == page:
            return True
        elif n == "Cut" and (dp + 1) & 6 == page:
            return True
        elif n == "GetPixel" and dp & 6 == page:
            return True
        elif n == "BlitImage" and page == 2:
            return True
        elif n == "ClearPage" and dp & 6 == page:
            return False
    return False


class Packer:
    def __init__(self):
        self.ops = bytearray()
        self.blk_left = BLK
        self.images, self.img_ix = [], {}
        self.wait = -1
        self.marks = 0
        self.warp = lambda t: t

    def op(self, b: bytes):
        if len(b) + 1 > self.blk_left:                  # (an op never crosses a block: NEXT, and the rest skipped)
            self.ops.append(OP_NEXT)
            self.ops += bytes(self.blk_left - 1)
            self.blk_left = BLK
        self.ops += b
        self.blk_left -= len(b)

    def at(self, t: float):
        tt = int(self.warp(int(t * 4)))
        if tt > self.wait:
            self.wait = tt
            self.op(bytes([OP_WAIT]) + tt.to_bytes(2, "big"))

    def image(self, packed: bytes) -> int:
        k = self.img_ix.get(packed)
        if k is None:
            k = self.img_ix[packed] = len(self.images)
            self.images.append(packed)
        return k


def warp_of(timing: str | None):
    """the CoCo's timeline (tools/intro_timing.txt, nintro.py timing): each WAIT's tick, the PC's (four a PC tick) and
    the CoCo's; a time between two WAITs keeps its distance from the first, short of the next; none: the PC's"""
    pts = []
    if timing and Path(timing).exists():
        for ln in Path(timing).read_text().splitlines():
            if ln and not ln.startswith("#"):
                a, b = ln.split()
                pts.append((int(a), int(b)))
    if not pts:
        return lambda t: t
    import bisect
    keys = [a for a, _ in pts]

    def f(t: float) -> float:
        k = bisect.bisect_right(keys, t) - 1
        if k < 0:
            return t
        a, b = pts[k]
        v = b + (t - a)
        if k + 1 < len(pts):
            v = min(v, pts[k + 1][1])
        return v
    return f


def pack(rec: str, out: str, timing: str | None = None) -> int:
    """INTRO.DAT's ops and pictures, and the model of what the CoCo shows at each mark (marks.pkl beside it); with
    a timing, on the CoCo's timeline"""
    r = pickle.loads(Path(rec).read_bytes())
    warp = warp_of(timing)
    eps = epochs(r)
    pics = {zlib.crc32(picture(n)): n for n in PICTURES}
    ev = sorted(r["events"], key=lambda e: e[0])
    dis = {d[0]: d for d in dissolves(ev)}
    mdl, cc = Model(), CoCo()
    pk = Packer()
    pk.warp = warp
    # the shapes' places in the arena: each from its cut to its last draw, first fit
    cuts, draws, odd, plain = {}, {}, set(), set()
    for i, (t, n, dp, a) in enumerate(ev):
        if n == "Cut":
            cuts[i] = (a[8], a[9], a[2] * 4 * a[3], a[2] * 4 + 1, a[3])
        elif n in ("DrawShape", "DrawShapeFlipped"):
            key = (a[2], a[1])
            c = max(k for k, v in cuts.items() if (v[0], v[1]) == key and k < i)
            draws[c] = i
            x = a[3] - 65536 if a[3] > 32767 else a[3]
            if n == "DrawShape" and a[3] & 1:          # (an odd x unflipped: the shifted copy)
                odd.add(c)
            if n == "DrawShapeFlipped" or x & 1 or x < 0 or x + cuts[c][2] // cuts[c][4] * 2 > W:
                plain.add(c)                            # (else run-length rows: OP_CUTR, OP_SHAPER)
    place, place2, live = {}, {}, []

    def fit(size, c):
        lo = 0
        for _, _, a, b in sorted(live, key=lambda v: v[2]):
            if lo + size <= a:
                break
            lo = max(lo, b)
        if lo + size > ARENA_BLKS * BLK:
            raise SystemExit("nintro: the shapes need more than %d blocks" % ARENA_BLKS)
        live.append((c, draws[c], lo, lo + size))
        return lo

    shape_at = {}                                       # a far pointer: (its place, its width, height)
    last_page0, last_mark = 0.0, -1e9
    k = 0
    snaps, held = [], []
    while k < len(ev):
        t, n, dp, a = ev[k]
        if n == "mem":
            b = zlib.decompress(a)
            if b != bytes(mdl.pg[dp]) and zlib.crc32(b) in pics:
                mdl.pg[dp][:] = b
                if cc.ep:
                    cc.load(dp, b, cc.ep)
                    held.append((t, dp, pack_page(cc.pg[dp])))
            k += 1
            continue
        if n != "SetPalette":                   # (a picture's load just before a palette change: the change loads it)
            for ht, hp, img in held:
                pk.at(ht)
                pk.op(bytes([OP_LOAD, hp // 2]) + pk.image(img).to_bytes(2, "big"))
        held = []
        pk.at(t)
        if n == "SetPalette":
            cc.ep = next(x for x in eps if x.t == t)
            for p in (2, 4, 6, 0):              # (the screen's last: a load reads into the spare set, which after
                if not live_after(ev, k, p):   # the screen's swap is the set still shown until PAL)
                    continue
                cc.load(p, bytes(mdl.pg[p]), cc.ep)
                if not any(mdl.pg[p]):
                    pk.op(bytes([OP_CLEAR, p // 2]))
                else:
                    pk.op(bytes([OP_LOAD, p // 2]) + pk.image(pack_page(cc.pg[p])).to_bytes(2, "big"))
            pk.op(bytes([OP_PAL]) + bytes(cc.ep.gime))
        elif k in dis:
            _, last, x0, y0, X, Y, pace, src, dst = dis[k]
            w, h = len(X), len(Y)
            body = bytes([OP_DISSOLVE, src // 2, dst // 2]) + w.to_bytes(2, "big") + bytes([h, y0])
            body += b"".join((((x0 + x) >> 1) | ((x0 + x) & 1) << 15).to_bytes(2, "big") for x in X)
            body += bytes(Y.index(v) for v in range(h))                 # Yinv: the place of each y in Y
            body += b"".join(int(warp(int(p * 4))).to_bytes(2, "big") for p in pace)
            pk.op(body)
            for g, p in zip(ev[k:last + 1:2], ev[k + 1:last + 1:2]):
                mdl.do(p[1], p[2], p[3])
                cc.do(g[1], g[2], g[3])
                cc.do(p[1], p[2], p[3])
            if dst == 0:
                last_page0 = ev[last][0]
            k = last + 1
            continue
        elif n == "CopyPage":
            pk.op(bytes([OP_COPYPAGE, (a[0] & 6) // 2, (a[1] & 6) // 2]))
        elif n == "CopyRegion":
            sc, sy, dc, dy, cols, rows, sp, dpg = (v - 65536 if v > 32767 else v for v in a[:8])
            if not (sc >= 40 or sy >= H or dc >= 40 or dy >= H or not 1 <= cols <= 40):
                sc, sy, dc, dy = max(sc, 0), max(sy, 0), max(dc, 0), max(dy, 0)
                if dy + rows > H:
                    rows -= dy + rows - (H - 1)
                if rows > 0:
                    pk.op(bytes([OP_RECT, sc, sy, dc, dy, cols, rows, (sp & 6) // 2, (dpg & 6) // 2]))
        elif n == "ClearPage":
            pk.op(bytes([OP_CLEAR, (dp & 6) // 2]))
        elif n in ("DrawLine", "FillRect"):
            x1, y1, x2, y2, c = (v - 65536 if v > 32767 else v for v in a[:5])
            lo, hi = max(0, min(x1, x2)), min(W - 1, max(x1, x2))
            ylo, yhi = max(0, min(y1, y2)), min(H - 1, max(y1, y2))
            if lo <= hi and ylo <= yhi:
                tb = cc.ep.tab
                pe, po = (tb[0][c & 0xFF] << 4) | tb[1][c & 0xFF], (tb[2][c & 0xFF] << 4) | tb[3][c & 0xFF]
                if (lo, hi) == (0, W - 1) and ylo == yhi:      # (DrawGrid's lines: a whole line, a whole column)
                    pk.op(bytes([OP_HLINE, (dp & 6) // 2, ylo, po if ylo & 1 else pe]))
                elif (ylo, yhi) == (0, H - 1) and lo == hi:
                    pk.op(bytes([OP_VLINE, (dp & 6) // 2]) + lo.to_bytes(2, "big") + bytes([pe, po]))
                else:
                    pk.op(bytes([OP_FILL, (dp & 6) // 2]) + lo.to_bytes(2, "big") + bytes([ylo]) + hi.to_bytes(2, "big")
                          + bytes([yhi, pe, po]))
        elif n == "Cut":
            col, y, cols, rows = a[:4]
            live[:] = [v for v in live if v[1] >= k]    # (the shapes whose last draw is past)
            src = cc.page(dp + 1)
            if k in plain:
                place[k] = fit(cuts[k][2], k)
                if k in odd:
                    place2[k] = fit(cuts[k][3] * cuts[k][4], k)
                shape_at[(a[8], a[9])] = (place[k], cols * 8, rows, place2.get(k), None)
                pk.op(bytes([OP_CUT, ((dp + 1) & 6) // 2, col, y, cols, rows]) + place[k].to_bytes(2, "big")
                      + place2.get(k, 0xFFFF).to_bytes(2, "big"))
            else:
                rle = [rle_row(bytes((src[(y + r) * W + col * 8 + 2 * b] << 4) | src[(y + r) * W + col * 8 + 2 * b + 1]
                                     for b in range(cols * 4))) for r in range(rows)]
                offs = [sum(len(v) for v in rle[:r]) for r in range(rows)]
                place[k] = fit(sum(len(v) for v in rle), k)
                shape_at[(a[8], a[9])] = (place[k], cols * 8, rows, None, offs)
                pk.op(bytes([OP_CUTR, ((dp + 1) & 6) // 2, col, y, cols, rows]) + place[k].to_bytes(2, "big"))
        elif n in ("DrawShape", "DrawShapeFlipped"):
            slot, off, seg, x, y = a[:5]
            x, y = (v - 65536 if v > 32767 else v for v in (x, y))
            base, w, h, base2, offs = shape_at[(seg, off)]
            r0, r1 = max(0, -y), min(h, H - y)
            c0, c1 = max(0, -x), min(w, W - x)
            if offs is not None and r0 < r1:            # (run-length rows: unflipped, x even, inside the width)
                pk.op(bytes([OP_SHAPER, (slot & 6) // 2]) + (base + offs[r0]).to_bytes(2, "big")
                      + bytes([r1 - r0, y + r0, x // 2]))
            elif r0 < r1 and c0 < c1:
                flip = n == "DrawShapeFlipped"
                sx, stride = ((w - 1 - c0) if flip else c0), w // 2
                if not flip and x & 1:                      # (the copy a pixel right: pixel j is its j + 1)
                    base, sx, stride = base2, c0 + 1, w // 2 + 1
                pk.op(bytes([OP_SHAPE, (slot & 6) // 2]) + (base + r0 * stride).to_bytes(2, "big")
                      + bytes([stride, r1 - r0, y + r0]) + sx.to_bytes(2, "big") + (c1 - c0).to_bytes(2, "big")
                      + (x + c0).to_bytes(2, "big") + bytes([flip]))
        elif n == "BlitImage":
            x1, y1, x2, y2, wd, ht, mode = a[:7]
            if x1 & 1 or x2 & 1 or wd & 1 or ht & 1 or not 1 <= mode <= 3:
                raise SystemExit("nintro: BlitImage %s: only even places and sizes are known" % a[:7])
            body = bytes([OP_BLIT, x1 // 2, y1, x2 // 2, y2, wd // 2, ht, mode])
            if mode == 3:                               # the row's mask: the pixels i = 0, 3, 6 ... below wd - 3
                keep = {i for i in range(0, wd - 3, 3)}
                body += bytes((0xF0 if 2 * j in keep else 0) | (0x0F if 2 * j + 1 in keep else 0) for j in range(wd // 2))
            pk.op(body)
        elif n == "SetRegion":
            if tuple(a[:4]) != (0, 40, 0, 200):
                raise SystemExit("nintro: SetRegion %s: only the whole screen is known" % a[:4])
        if n not in ("SetPalette", "GetPixel"):
            mdl.do(n, dp, a)
            cc.do(n, dp, a)
        if n in ("CopyPage", "CopyRegion", "ClearPage", "DrawLine", "FillRect", "DrawShape", "DrawShapeFlipped",
                 "SetPalette"):
            if n == "SetPalette" or (n == "CopyPage" and a[1] & 6 == 0) or (n == "CopyRegion" and a[7] & 6 == 0) or (
                    n in ("ClearPage", "DrawLine", "FillRect") and dp & 6 == 0) or (
                    n in ("DrawShape", "DrawShapeFlipped") and a[0] & 6 == 0):
                last_page0 = t
        k += 1
        nxt = ev[k][0] if k < len(ev) else t + 100
        if cc.ep is not None and nxt - t >= MARK_GAP / 4 and t - last_mark >= 40:
            last_mark = t
            pk.op(bytes([OP_MARK, pk.marks & 0xFF]))
            snaps.append((t, pk.marks, pack_page(cc.pg[0]), list(cc.ep.gime)))
            pk.marks += 1
    pk.op(bytes([OP_END]))

    o = Path(out)
    o.parent.mkdir(parents=True, exist_ok=True)
    ops = prune(bytes(pk.ops), b"".join(im + bytes(512 * 64 - len(im)) for im in pk.images))
    (o.parent / "ops.bin").write_bytes(ops)
    (o.parent / "images.bin").write_bytes(b"".join(im + bytes(512 * 64 - len(im)) for im in pk.images))
    (o.parent / "marks.pkl").write_bytes(pickle.dumps(snaps))
    snd = sound_stream(sound_rows(r, warp))
    if len(snd) > SND_BLKS * BLK:
        raise SystemExit("nintro: the sound is %d bytes, more than %d blocks" % (len(snd), SND_BLKS))
    (o.parent / "snd.bin").write_bytes(snd)
    print("nintro: the sound: %d bytes" % len(snd))
    print("nintro: %d bytes of ops (%d blocks), %d pictures (%d KB), %d marks, %d dissolves" % (
        len(ops), (len(ops) + BLK - 1) // BLK, len(pk.images), 32 * len(pk.images), pk.marks, len(dis)))
    return 0


def split_ops(raw: bytes) -> list[bytes]:
    """the stream's ops in order (NEXT and the block's rest left out), END last"""
    out, i = [], 0
    while True:
        c = raw[i]
        if c == OP_NEXT:
            i = (i // BLK + 1) * BLK
            continue
        n = op_len(raw, i)
        out.append(raw[i:i + n])
        if c == OP_END:
            return out
        i += n


DRAWS = (OP_RECT, OP_SHAPE, OP_FILL, OP_HLINE, OP_VLINE, OP_COPYPAGE, OP_CLEAR, OP_SHAPER)


def prune(raw: bytes, images: bytes) -> bytes:
    """(the host's playing: the kings' and the hands' scenes chugged) the stream with each drawing op cut to the rows and
    columns it changes, and the ops that change nothing left out: the PC draws its frames whole (a background put back,
    the sprites again) where most of the bytes stay as they were. Each op is run on the CoCo's model (Ops) and its
    page compared before and after; the cut op writes the same values where they change, so the state after every op is
    the stream's as it was (nintro.py ops holds the marks to it)"""
    m = Ops(images)
    pk = Packer()
    before = after = 0
    for op in split_ops(raw):
        c = op[0]
        if c not in DRAWS:
            m.run(op + bytes([OP_END]))
            if c == OP_END:
                break
            pk.op(op)
            continue
        dst = {OP_RECT: op[8] if c == OP_RECT else 0, OP_COPYPAGE: op[2] if c == OP_COPYPAGE else 0}.get(c, op[1])
        old = bytes(m.pg[dst])
        m.run(op + bytes([OP_END]))
        new = m.pg[dst]
        rows = [y for y in range(H) if old[y * W:(y + 1) * W] != new[y * W:(y + 1) * W]]
        before += 1
        if not rows:
            continue
        after += 1
        y0, y1 = rows[0], rows[-1]
        if c in (OP_HLINE, OP_VLINE):                   # (a whole line: its own op is the fastest)
            pk.op(op)
            continue
        if c == OP_SHAPER:                              # (its rows: the first changed one's place in the arena)
            at, dy = (op[2] << 8) | op[3], op[5]
            for _ in range(y0 - dy):
                while m.arena[at]:
                    code = m.arena[at]
                    at += 1 + (code & 0x3F if code & 0x80 else 0)
                at += 1
            pk.op(bytes([OP_SHAPER, op[1]]) + at.to_bytes(2, "big") + bytes([y1 - y0 + 1, y0, op[6]]))
            continue
        if c in (OP_RECT, OP_COPYPAGE):                 # (in groups of rows, each its columns, where that is cheaper)
            if c == OP_RECT:
                sc, sy, dc, dy, cols, nrows, sp, dp_ = op[1:9]
            else:
                sc, sy, dc, dy, cols, nrows, sp, dp_ = 0, 0, 0, 0, 40, H, op[1], op[2]
            groups = []
            for y in rows:
                xs = [x for x in range(W) if old[y * W + x] != new[y * W + x]]
                a, b = xs[0] // 8, xs[-1] // 8
                if groups:
                    g0, g1, ga, gb = groups[-1]
                    join = (y - g0 + 1) * (max(gb, b) - min(ga, a) + 1) * 28
                    split = (g1 - g0 + 1) * (gb - ga + 1) * 28 + 300 + (b - a + 1) * 28
                    if join <= split:
                        groups[-1] = (g0, y, min(ga, a), max(gb, b))
                        continue
                groups.append((y, y, a, b))
            for g0, g1, a, b in groups:
                pk.op(bytes([OP_RECT, sc + a - dc, sy + g0 - dy, a, g0, b - a + 1, g1 - g0 + 1, sp, dp_]))
            continue
        xs = [x for y in rows for x in range(W) if old[y * W + x] != new[y * W + x]]
        x0, x1 = min(xs), max(xs)
        if c in (OP_RECT, OP_COPYPAGE):
            if c == OP_RECT:
                sc, sy, dc, dy, cols, nrows, sp, dp_ = op[1:9]
            else:
                sc, sy, dc, dy, cols, nrows, sp, dp_ = 0, 0, 0, 0, 40, H, op[1], op[2]
            c0, c1 = x0 // 8, x1 // 8
            pk.op(bytes([OP_RECT, sc + c0 - dc, sy + y0 - dy, c0, y0, c1 - c0 + 1, y1 - y0 + 1, sp, dp_]))
        elif c == OP_SHAPE:
            at, stride, dy = (op[2] << 8) | op[3], op[4], op[6]
            sx, dx, flip = (op[7] << 8) | op[8], (op[11] << 8) | op[12], op[13]
            sx = sx - (x0 - dx) if flip else sx + (x0 - dx)
            pk.op(bytes([OP_SHAPE, op[1]]) + (at + (y0 - dy) * stride).to_bytes(2, "big") + bytes([stride, y1 - y0 + 1, y0])
                  + sx.to_bytes(2, "big") + (x1 - x0 + 1).to_bytes(2, "big") + x0.to_bytes(2, "big") + bytes([flip]))
        else:
            if c == OP_FILL:
                pe, po = op[8], op[9]
            elif c == OP_HLINE:
                pe = po = op[3]
            elif c == OP_VLINE:
                pe, po = op[4], op[5]
            else:
                pe = po = 0
            pk.op(bytes([OP_FILL, dst]) + x0.to_bytes(2, "big") + bytes([y0]) + x1.to_bytes(2, "big") + bytes([y1, pe, po]))
    pk.op(bytes([OP_END]))
    if len(pk.ops) > OPS_BLKS * BLK:
        raise SystemExit("nintro: the op stream is %d bytes, more than %d blocks" % (len(pk.ops), OPS_BLKS))
    print("nintro: the drawing ops cut to what they change: %d of %d kept" % (after, before))
    return bytes(pk.ops)


class Ops:
    """src/kern/intro.asm's run, op for op: four pages of 4-bit pixels (one a byte here), the shape arena, the
    palette; at each MARK the screen and the palette"""

    def __init__(self, images: bytes):
        self.images = images
        self.pg = [bytearray(64000) for _ in range(4)]
        self.arena = bytearray(ARENA_BLKS * BLK)
        self.pal = [0] * 16
        self.marks = []

    def nib(self, p, x, y):
        return self.pg[p][y * W + x]

    def run(self, ops: bytes):
        i = 0
        u16 = lambda j: (ops[j] << 8) | ops[j + 1]  # noqa: E731
        while True:
            c = ops[i]
            if c == OP_END:
                return
            if c == OP_NEXT:
                i = (i // BLK + 1) * BLK
            elif c == OP_WAIT:
                i += 3
            elif c == OP_LOAD:
                p, img = ops[i + 1], u16(i + 2)
                b = self.images[img * 32768:img * 32768 + 32000]
                self.pg[p][:] = bytes(v for x in b for v in (x >> 4, x & 15))
                i += 4
            elif c == OP_PAL:
                self.pal = list(ops[i + 1:i + 17])
                i += 17
            elif c == OP_COPYPAGE:
                self.pg[ops[i + 2]][:] = self.pg[ops[i + 1]]
                i += 3
            elif c == OP_RECT:
                sc, sy, dc, dy, cols, rows, sp, dpg = ops[i + 1:i + 9]
                for r in range(rows):
                    o, q = (sy + r) * W + sc * 8, (dy + r) * W + dc * 8
                    self.pg[dpg][q:q + cols * 8] = self.pg[sp][o:o + cols * 8]
                i += 9
            elif c == OP_CLEAR:
                self.pg[ops[i + 1]][:] = bytes(64000)
                i += 2
            elif c == OP_FILL:
                p, x1, y1, x2, y2, pe, po = ops[i + 1], u16(i + 2), ops[i + 4], u16(i + 5), ops[i + 7], ops[i + 8], ops[i + 9]
                for y in range(y1, y2 + 1):
                    pat = po if y & 1 else pe
                    for x in range(x1, x2 + 1):
                        self.pg[p][y * W + x] = (pat & 15) if x & 1 else pat >> 4
                i += 10
            elif c == OP_HLINE:
                p, y, pat = ops[i + 1:i + 4]
                self.pg[p][y * W:(y + 1) * W] = bytes([pat >> 4, pat & 15]) * (W // 2)
                i += 4
            elif c == OP_VLINE:
                p, x, pe, po = ops[i + 1], u16(i + 2), ops[i + 4], ops[i + 5]
                for y in range(H):
                    pat = po if y & 1 else pe
                    self.pg[p][y * W + x] = (pat & 15) if x & 1 else pat >> 4
                i += 6
            elif c == OP_CUT:
                p, col, y, cols, rows, at = ops[i + 1], ops[i + 2], ops[i + 3], ops[i + 4], ops[i + 5], u16(i + 6)
                at2 = u16(i + 8)
                for r in range(rows):
                    for b in range(cols * 4):
                        x = col * 8 + 2 * b
                        self.arena[at + r * cols * 4 + b] = (self.nib(p, x, y + r) << 4) | self.nib(p, x + 1, y + r)
                    if at2 != 0xFFFF:                       # the copy a pixel right
                        row = [0] + [self.nib(p, col * 8 + j, y + r) for j in range(cols * 8)] + [0]
                        q = at2 + r * (cols * 4 + 1)
                        self.arena[q:q + cols * 4 + 1] = bytes((row[2 * b] << 4) | row[2 * b + 1]
                                                               for b in range(cols * 4 + 1))
                i += 10
            elif c == OP_SHAPE:
                p, at, stride, rows, dy = ops[i + 1], u16(i + 2), ops[i + 4], ops[i + 5], ops[i + 6]
                sx, cnt, dx, flip = u16(i + 7), u16(i + 9), u16(i + 11), ops[i + 13]
                for r in range(rows):
                    row = at + r * stride
                    for j in range(cnt):
                        s = sx - j if flip else sx + j
                        b = self.arena[row + s // 2]
                        v = (b & 15) if s & 1 else b >> 4
                        if v:
                            self.pg[p][(dy + r) * W + dx + j] = v
                i += 14
            elif c == OP_CUTR:
                p, col, y, cols, rows, at = ops[i + 1], ops[i + 2], ops[i + 3], ops[i + 4], ops[i + 5], u16(i + 6)
                for r in range(rows):
                    row = rle_row(bytes((self.nib(p, col * 8 + 2 * b, y + r) << 4) | self.nib(p, col * 8 + 2 * b + 1, y + r)
                                        for b in range(cols * 4)))
                    self.arena[at:at + len(row)] = row
                    at += len(row)
                i += 8
            elif c == OP_SHAPER:
                p, at, rows, dy, xb = ops[i + 1], u16(i + 2), ops[i + 4], ops[i + 5], ops[i + 6]
                for r in range(rows):
                    x = xb
                    while True:
                        code = self.arena[at]
                        at += 1
                        if code == 0:
                            break
                        n = code & 0x3F if code & 0x80 else code
                        if code & 0x80:
                            for b in self.arena[at:at + n]:
                                q = (dy + r) * W + 2 * x
                                if b >> 4:
                                    self.pg[p][q] = b >> 4
                                if b & 15:
                                    self.pg[p][q + 1] = b & 15
                                x += 1
                            at += n
                        else:
                            x += n
                i += 7
            elif c == OP_DISSOLVE:
                src, dst, w, h, y0 = ops[i + 1], ops[i + 2], u16(i + 3), ops[i + 5], ops[i + 6]
                X = [((v & 0x7FFF) << 1) | (v >> 15) for v in (u16(i + 7 + 2 * j) for j in range(w))]
                Yinv = list(ops[i + 7 + 2 * w:i + 7 + 2 * w + h])
                for row in range(h):                    # (each step-row in y's order: the same at its end)
                    for s_ in range(h):
                        col = (Yinv[s_] - row) % h
                        while col < w:
                            x, y = X[col], y0 + s_
                            self.pg[dst][y * W + x] = self.pg[src][y * W + x]
                            col += h
                i += 7 + 2 * w + 3 * h
            elif c == OP_BLIT:
                x1, y1, x2, y2, wd, ht, mode = ops[i + 1:i + 8]
                m = Model()
                m.pg[2] = self.pg[1]
                m.blit(2 * x1, y1, 2 * x2, y2, 2 * wd, ht, mode)
                i += 8 + (wd if mode == 3 else 0)
            elif c == OP_MARK:
                self.marks.append((ops[i + 1], pack_page(self.pg[0]), list(self.pal)))
                i += 2
            else:
                raise SystemExit("nintro: op %02X at %d" % (c, i))


def check_ops(d: str) -> int:
    """the op stream run (Ops) gives at each mark the screen the CoCo's replay had there (marks.pkl)"""
    o = Path(d)
    ops = Ops((o / "images.bin").read_bytes())
    ops.run((o / "ops.bin").read_bytes())
    snaps = pickle.loads((o / "marks.pkl").read_bytes())
    bad = sum(1 for (_, n, scr, pal), (m, s2, p2) in zip(snaps, ops.marks) if (scr, pal) != (s2, p2) or n != m)
    print("nintro: the op stream: %d marks, %d not the replay's" % (len(ops.marks), bad + abs(len(snaps) - len(ops.marks))))
    return 1 if bad or len(snaps) != len(ops.marks) else 0


# --- the intro's sound: one stream (src/kern/intro.asm's mixer) ------------------------------------------------------
#
# The DOS port's Tandy player (ports/dos/sound/sndat.py Player, SNSOUND.DAT) given INTRO.EXE's PlaySound calls at their
# ticks (the recording's; the player's tick is four of the PC's), its chip's state after each of its ticks, as one
# stream for the mixer: each tick a byte H of what changed, then the values; H = 0 and n: n ticks with no change (0:
# the end). H bits 0 to 2: a tone's step (a word: tools/nsound.py mix_inc); 3 to 5: its amplitude (a byte, AMPS);
# 6: the noise's shift (a byte of flags, bit 0 white, bit 1 the register reset to 4000h as a write of the chip's noise
# register resets it, then the step of its shift clock: tone 2's pitch, not capped, when bits 0 and 1 of the register
# are 3, else 3,579,545 / (512 << rate)); 7: its amplitude.
NOISE_RATE = [3579545.0 / (512 << r) for r in range(3)]


def noise_step(reg, t2) -> int:
    import nsound as ns
    f = TANDY_F(t2) if reg & 3 == 3 else NOISE_RATE[reg & 3]
    return min(65535, round(f * 65536 / ns.MIX_FS))


def TANDY_F(period: int) -> float:
    return 3579545.0 / (32 * (period or 1024))


def sound_rows(r, warp=lambda t: t) -> list:
    """each player tick: the chip's registers after it, the tones and volumes written, the noise register written (the
    calls at their ticks on the CoCo's timeline, warp)"""
    import nsound as ns
    sd = ns.sndat()
    m, blk = ns.sn_data("SNSOUND.DAT")
    reqs = {}
    for t, g in r["sounds"]:
        reqs.setdefault(round(warp(t * 4)), []).append(g)
    n = round(warp(r["frames"][-1][0] * 4)) + 8
    pl = sd.Player(blk)
    reg = dict(sd.SILENT)
    latch, rows = None, []
    for t in range(n):
        writes = []
        for k in range(4):
            st = None
            if k == 0 and t in reqs:
                st = (ns.sn_word(m, blk, reqs[t][-1]), sd.NO_DISTANCE)
            writes += pl.call(st)
        wt, wv, wn = set(), set(), False
        for b in writes:
            if b & 0x80:
                c = (b >> 5) & 3
                latch = c
                if b & 0x10:
                    reg["v%d" % c] = b & 15
                    wv.add(c)
                elif c < 3:
                    reg["t%d" % c] = (reg["t%d" % c] & ~15) | (b & 15)
                    wt.add(c)
                else:
                    reg["n"] = b & 7
                    wn = True
            elif latch is not None and latch < 3:
                reg["t%d" % latch] = (reg["t%d" % latch] & 15) | ((b & 63) << 4)
        rows.append((dict(reg), wt, wv, wn))
    return rows


def sound_stream(rows) -> bytes:
    import nsound as ns
    out, idle = bytearray(), 0
    for rg, wt, wv, wn in rows:
        h, vals = 0, bytearray()
        for c in range(3):
            if c in wt:
                h |= 1 << c
                vals += ns.mix_inc(rg["t%d" % c]).to_bytes(2, "big")
        for c in range(3):
            if c in wv:
                h |= 8 << c
                vals.append(ns.AMPS[rg["v%d" % c]])
        if wn or (2 in wt and rg["n"] & 3 == 3):
            h |= 0x40
            vals.append((1 if rg["n"] & 4 else 0) | (2 if wn else 0))
            vals += noise_step(rg["n"], rg["t2"]).to_bytes(2, "big")
        if 3 in wv:
            h |= 0x80
            vals.append(ns.AMPS[rg["v3"]])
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
        out += vals
    out += bytes([0, 0])
    return bytes(out)


def inc(out: str) -> int:
    """src/kern/intro.asm's include: the ops' codes and the blocks"""
    names = ["OP_END", "OP_WAIT", "OP_LOAD", "OP_PAL", "OP_COPYPAGE", "OP_RECT", "OP_CLEAR", "OP_FILL", "OP_CUT",
             "OP_SHAPE", "OP_DISSOLVE", "OP_BLIT", "OP_MARK", "OP_HLINE", "OP_VLINE", "OP_CUTR", "OP_SHAPER", "SET_BLK",
             "SND_BLK",
             "CODE_BLK", "ARENA_BLK", "OPS_BLK"]
    g = globals()
    lines = ["* intro.inc (tools/nintro.py inc; do not edit)"]
    lines += ["%-15s EQU     $%02X" % (n, g[n]) for n in names]
    Path(out).write_text("\n".join(lines) + "\n")
    keep = []
    for j in range(256):                                # (read at keep+128 with the byte as a signed offset)
        b = j ^ 0x80
        keep.append((0 if b & 0xF0 else 0xF0) | (0 if b & 0x0F else 0x0F))
    t = ["* introt.asm (tools/nintro.py inc; do not edit)", "rowoff"]
    t += ["        FDB     " + ",".join("$%04X" % (y * 160) for y in range(k, min(k + 10, H))) for k in range(0, H, 10)]
    t += ["keep"] + ["        FCB     " + ",".join("$%02X" % v for v in keep[k:k + 16]) for k in range(0, 256, 16)]
    (Path(out).parent / "introt.asm").write_text("\n".join(t) + "\n")
    return 0


def dat(decb: str, d: str, out: str) -> int:
    """INTRO.DAT: the header, the player (the decb's segments at $2000 to $3DFF and $0200 to $03FF, the latter at
    $3E00), the op stream, the sound, the pictures"""
    b = Path(decb).read_bytes()
    code = bytearray(0x2000)
    i = 0
    while b[i] == 0:
        n, at = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        seg = b[i + 5:i + 5 + n]
        if 0x0200 <= at and at + n <= 0x0400:
            o = 0x1E00 + at - 0x0200
        elif 0x2000 <= at and at + n <= 0x3C00:
            o = at - 0x2000
        else:
            raise SystemExit("nintro: a segment of %d bytes at $%04X is outside the player's room" % (n, at))
        code[o:o + n] = seg
        i += 5 + n
    dd = Path(d)
    ops, snd, imgs = (dd / "ops.bin").read_bytes(), (dd / "snd.bin").read_bytes(), (dd / "images.bin").read_bytes()
    nb_ops, nb_snd = (len(ops) + BLK - 1) // BLK, (len(snd) + BLK - 1) // BLK
    ops_at = HDR_SECTORS + CODE_SECTORS
    snd_at = ops_at + 16 * nb_ops
    img_at = snd_at + 16 * nb_snd
    hdr = bytearray(512)
    hdr[0:4] = b"EOBI"
    hdr[4:6], hdr[6] = ops_at.to_bytes(2, "big"), nb_ops
    hdr[7:9], hdr[9] = snd_at.to_bytes(2, "big"), nb_snd
    hdr[10:12] = img_at.to_bytes(2, "big")
    f = bytes(hdr) + bytes(code) + ops.ljust(nb_ops * BLK, b"\0") + snd.ljust(nb_snd * BLK, b"\0") + imgs
    Path(out).write_bytes(f)
    print("nintro: %s, %d KB (the player %d bytes of its block)" % (out, len(f) // 1024, max(
        k for k in range(0x1E00) if code[k]) + 1))
    return 0


def check(d: str, session: str) -> int:
    """the CoCo's intro (lua/n1.lua N1_INTRO: SESSION/IMM.png at each mark, intro.txt) against the op stream's run
    (Ops): each mark's screen, pixel for pixel; and how late the player ran (the clock at each mark against the mark's
    tick, the WAIT before it)"""
    from PIL import Image
    g = gamut()
    o, ss = Path(d), Path(session)
    raw = (o / "ops.bin").read_bytes()
    ops = Ops((o / "images.bin").read_bytes())
    ops.run(raw)
    want, i, wt = [], 0, 0                      # each mark's tick: the last WAIT before it
    while raw[i] != OP_END:
        c = raw[i]
        if c == OP_NEXT:
            i = (i // BLK + 1) * BLK
            continue
        if c == OP_WAIT:
            wt = (raw[i + 1] << 8) | raw[i + 2]
        if c == OP_MARK:
            want.append(wt)
        i += op_len(raw, i)
    log = {}
    end = None
    for ln in (ss / "intro.txt").read_text().splitlines():
        a = ln.split()
        if a[0] == "M":
            log[int(a[1])] = (int(a[2]), float(a[3]))
        elif a[0] == "END":
            end = float(a[1])
    bad, late = 0, []
    for k, (n, scr, pal) in enumerate(ops.marks):
        f = ss / ("I%02d.png" % n)
        if not f.exists():
            print("nintro: mark %d: no shot" % n)
            bad += 1
            continue
        px = Image.open(f).convert("RGB").load()
        diff = [(x, y) for y in range(H) for x in range(W)
                if px[2 * x, 22 + y] != g[pal[(scr[y * 160 + x // 2] >> (0 if x & 1 else 4)) & 15]]]
        clk = log.get(n, (0, 0))[0]
        late.append((clk - want[k]) / 72.82)
        bad += bool(diff)
        print("nintro: mark %2d (tick %5d, the clock %5d: %+.2f s): %s" % (
            n, want[k], clk, late[-1], "the model's" if not diff else "%d pixels differ (x %d to %d, y %d to %d)" % (
                len(diff), min(p[0] for p in diff), max(p[0] for p in diff), min(p[1] for p in diff),
                max(p[1] for p in diff))))
    print("nintro: %d marks, %d not the model's; the player at most %.2f s late; the intro %.1f s" % (
        len(ops.marks), bad, max(late or [0]), end or 0))
    return 1 if bad or end is None else 0


def op_len(raw: bytes, i: int) -> int:
    """an op's bytes, its code included"""
    c = raw[i]
    fixed = {OP_END: 1, OP_WAIT: 3, OP_LOAD: 4, OP_PAL: 17, OP_COPYPAGE: 3, OP_RECT: 9, OP_CLEAR: 2, OP_FILL: 10,
             OP_CUT: 10, OP_SHAPE: 14, OP_CUTR: 8, OP_SHAPER: 7, OP_MARK: 2, OP_HLINE: 4, OP_VLINE: 6}
    if c in fixed:
        return fixed[c]
    if c == OP_DISSOLVE:
        w, h = (raw[i + 3] << 8) | raw[i + 4], raw[i + 5]
        return 7 + 2 * w + 3 * h
    if c == OP_BLIT:
        return 8 + (raw[i + 5] if raw[i + 7] == 3 else 0)
    raise SystemExit("nintro: op %02X at %d" % (c, i))


def taps(lst: str) -> str:
    """lua/n1.lua N1_INTROSND: the operands of src/kern/intro.asm's sample code (inc0, inc1, inc2, ninc: the words
    after the label's opcode; tapm: its byte)"""
    import re
    at = {}
    for ln in Path(lst).read_text().splitlines():
        m = re.match(r"([0-9A-F]{4}) \S*\s+\(.*?\):\d+\s+(inc0|inc1|inc2|ninc|tapm)\s", ln)
        if m:
            at[m.group(2)] = int(m.group(1), 16) + 1
    return " ".join("%04X" % at[k] for k in ("inc0", "inc1", "inc2", "ninc", "tapm"))


def sndcheck(rec: str, session: str, timing: str | None = None) -> int:
    """the intro's sound (lua/n1.lua N1_INTROSND, intsnd.txt): at each tick of the mixer, its tones and its noise
    against the DOS port's player's chip (sound_rows) at the same tick: each sounding tone's step (mix_inc of its
    period), the noise's shift step and taps while it sounds, every amplitude"""
    import nsound as ns
    r = pickle.loads(Path(rec).read_bytes())
    rows = sound_rows(r, warp_of(timing))
    got = {}
    for ln in Path(session, "intsnd.txt").read_text().splitlines():
        a = ln.split()
        if a[0] == "S":
            got[int(a[1])] = [int(x) for x in a[2:]]

    def want(k):
        rg = rows[k][0]
        amps = [ns.AMPS[rg["v%d" % c]] for c in range(4)]
        return amps, [ns.mix_inc(rg["t%d" % c]) for c in range(3)], noise_step(rg["n"], rg["t2"]), \
            0x11 if rg["n"] & 4 else 0x01

    def same(c, k):
        v = got[c]
        amps, steps, nstep, tap = want(k)
        if v[5:9] != amps:
            return False
        if any(amps[t] and v[t] != steps[t] for t in range(3)):
            return False
        return not amps[3] or (v[3], v[4]) == (nstep, tap)

    best = None
    for lag in (1, 2, 3):                           # (the clock written before the tick's changes: the state of the
        ok = [c for c in got if 0 <= c - lag < len(rows)]   # tick lag before)
        bad = [c for c in ok if not same(c, c - lag)]
        if best is None or len(bad) < len(best[1]):
            best = (lag, bad, ok)
    lag, bad, ok = best
    print("nintro: the intro's sound: %d ticks (%.1f s), the calls %d, %d not the DOS port's player's (the clock %d "
          "ticks after its state)%s" % (len(ok), len(ok) / 72.82, len(r["sounds"]), len(bad), lag,
                                         "" if not bad else ": first at tick %d, %s against %s" % (
                                             bad[0] - lag, got[bad[0]], want(bad[0] - lag))))
    return 1 if bad or not ok else 0


def timing(d: str, session: str, out: str) -> int:
    """tools/intro_timing.txt from a timing run (scripts/n1.sh introtime: "R n clock" as the n-th WAIT is reached,
    no holds): each WAIT on the CoCo's timeline where that run let it go, the later of its tick and the clock as it
    was reached. A burst of drawing longer than the PC's runs late and the waits after it give the time back, as
    before; on this timeline the same run is never late, and the sound's calls (warp_of) come where their scenes
    are on the CoCo"""
    raw = (Path(d) / "ops.bin").read_bytes()
    old = {}
    if Path(out).exists():                              # (the stream measured may be on a timeline already)
        for ln in Path(out).read_text().splitlines():
            if ln and not ln.startswith("#"):
                a, b = ln.split()
                old[int(b)] = int(a)
    T, i = [], 0
    while raw[i] != OP_END:
        if raw[i] == OP_NEXT:
            i = (i // BLK + 1) * BLK
            continue
        if raw[i] == OP_WAIT:
            T.append((raw[i + 1] << 8) | raw[i + 2])
        i += op_len(raw, i)
    reach = {}
    for ln in Path(session, "intro.txt").read_text().splitlines():
        a = ln.split()
        if a[0] == "R":
            reach[int(a[1])] = int(a[2])
    if len(reach) < len(T):
        raise SystemExit("nintro: the timing run reached %d of %d WAITs" % (len(reach), len(T)))
    Rs = [reach[k + 1] for k in range(len(T))]
    pc = [old.get(t, t) for t in T]                     # the PC's ticks of the WAITs
    new = [max(a, b) for a, b in zip(Rs, T)]            # each WAIT where the run let it go
    lines = ["# tools/nintro.py timing (scripts/n1.sh introtime): each WAIT's tick, the PC's and the CoCo's (72.8 a "
             "second); the CoCo's intro %.1f s, the PC's %.1f s" % (new[-1] / 72.82, pc[-1] / 72.82)]
    lines += ["%d %d" % (a, b) for a, b in zip(pc, new)]
    Path(out).write_text("\n".join(lines) + "\n")
    print("nintro: %s: %d WAITs, the CoCo's intro %.1f s against the PC's %.1f s" % (
        out, len(T), new[-1] / 72.82, pc[-1] / 72.82))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "record":
        return record(argv[2])
    if len(argv) == 3 and argv[1] == "taps":
        print(taps(argv[2]))
        return 0
    if len(argv) in (4, 5) and argv[1] == "sndcheck":
        return sndcheck(argv[2], argv[3], argv[4] if len(argv) == 5 else None)
    if len(argv) == 4 and argv[1] == "check":
        return check(argv[2], argv[3])
    if len(argv) == 3 and argv[1] == "inc":
        return inc(argv[2])
    if len(argv) == 5 and argv[1] == "dat":
        return dat(argv[2], argv[3], argv[4])
    if len(argv) in (4, 5) and argv[1] == "pack":
        return pack(argv[2], argv[3], argv[4] if len(argv) == 5 else None)
    if len(argv) == 5 and argv[1] == "timing":
        return timing(argv[2], argv[3], argv[4])
    if len(argv) == 3 and argv[1] == "ops":
        return check_ops(argv[2])
    if len(argv) == 4 and argv[1] == "look":
        return look(argv[2], argv[3])
    if len(argv) in (3, 4) and argv[1] == "model":
        return model(argv[2], len(argv) == 4)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
