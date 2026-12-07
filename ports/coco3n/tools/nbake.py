#!/usr/bin/env python3
"""nbake.py: the native port's baker (step N1). Everything the CoCo would otherwise work out at run
time is worked out here, once, from the game's own files in eob/ and the decomp's tables.

  nbake.py level N OUT_DIR [--png]     bake level N's dungeon view: the native blocks, the piece tables,
                                       the maze, the palette, the play screen (and pictures to look at)
  nbake.py check N                     the proofs that need no emulator (below)
  nbake.py levels OUT                  every level's pack, LEVELS.PAK for the card (the engine's loadlvl)

The 3D view (whitepaper 5.12) is a 22 by 15 map of 8 by 8 blocks. `BuildViewBlockMap` (src/EOV4.C,
ovl4:044B) fills it with block words from the level's .VMP through 25 placements, nearest last, and
`DrawTile` (port/asm/E17A6.c, the MCGA branch L0ADA) turns each word into pixels: a block of the .VCN
through plane table B, the background layer's block through table A, or a block drawn over the
background with colour 0 transparent. `model_map` and `model_view` below are those two functions
transcribed, and are the reference.

The native view does the same work with nothing left to compute. A placement's rectangle always lands
on the same blocks of the view, and the background under it depends only on the floor's parity, so
for each placement, each of the six wall sets of a .VMP and each parity the baker writes the list of
(position, native block) pairs the placement stores. A native block is the 8 by 8 pixels of a view
position as the GIME shows them: already composed (a block over the background is one block),
already mirrored, already dithered (the 2x2 pattern of the palette study; a block's origin is even, so
its pattern's phase is the same at every position), four bits a pixel, 32 bytes, the GIME's own format.
Equal blocks are stored once. The CoCo then fills a map of 330 block numbers (the background of the
parity, then each placement's list) and copies 330 blocks of 32 bytes to the screen.

`check` proves the piece tables equal the model: for every cell of the level, every facing, the
native map's blocks, drawn, are the model's pixels through the dither, pixel for pixel. The model
itself is checked against the host port's screenshots by `viewref.py`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools" / "re"))
import wwfmt  # noqa: E402
import palset  # noqa: E402
from gime import gime_rgb, vga_rgb  # noqa: E402
sys.path.insert(0, str(HERE))
import npal  # noqa: E402

EOB = str(REPO / "eob")

# ---- the decomp's tables (src/D07C8.C), as the program's data image has them
WALL_VMP_SET = [0, 1, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 5] + [0] * 45   # ds:1879
WALL_HANDLER = [0, 0, 0, 1, 1, 1, 1, 1, 6, 0, 0, 0, 0, 1, 1, 1, 1, 1, 6] + [0] * 51                           # ds:1905
WALL_FLAGS = [7, 0, 64, -88, -120, -120, -120, -97, -88, -120, -120, -120, -97, -86, -118, -118, -118, -97,
              -86, -118, -118, -118, -97, 3, 3] + [0] * 45                                              # ds:194B
VIEW_CELL_OFFSETS = [                                                                                   # ds:199D
    -99, -98, -97, -96, -95, -94, -93, -66, -65, -64, -63, -62, -33, -32, -31, -1, 0, 1, -93, -61,
    -29, 3, 35, 67, 99, -62, -30, 2, 34, 66, -31, 1, 33, -32, 0, 32, 99, 98, 97, 96, 95, 94, 93, 66,
    65, 64, 63, 62, 33, 32, 31, 1, 0, -1, 93, 61, 29, -3, -35, -67, -99, 62, 30, -2, -34, -66, 31,
    -1, -33, 32, 0, -32]
DIR_CELL_OFFSET = [-32, 1, 32, -1]                                                                      # ds:1790

# Which archive holds a level's files (eob/EOBDATAn.PAK, whitepaper 4.1)
LEVEL_PAK = {1: 3, 2: 3, 3: 3, 4: 4, 5: 4, 6: 4, 7: 6, 8: 6, 9: 6, 10: 5, 11: 5, 12: 5}
SET_PAK = {"BRICK": 3, "BLUE": 4, "DROW": 6, "GREEN": 5, "XANATHA": 5}

# ---- BuildViewBlockMap's placements, in its order (src/EOV4.C:468): x, y, x2, width, height, mirrored.
# The op number is the index; the background (op BG) goes to the second layer (rows 15 to 29).
PLACE = [
    (-2, 3, 0x66, 3, 5, 0), (0x15, 3, 0x66, 3, 5, 1), (2, 3, 0x66, 3, 5, 0), (0x11, 3, 0x66, 3, 5, 1),
    (8, 3, 0x61, 1, 5, 0), (0xd, 3, 0x61, 1, 5, 1),
    (-4, 3, 0x81, 6, 5, 0), (0x14, 3, 0x81, 6, 5, 0), (2, 3, 0x81, 6, 5, 0), (0xe, 3, 0x81, 6, 5, 0),
    (8, 3, 0x81, 6, 5, 0),
    (0, 3, 0x75, 2, 6, 0), (0x14, 3, 0x75, 2, 6, 1), (6, 2, 0x51, 2, 8, 0), (0xe, 2, 0x51, 2, 8, 1),
    (-4, 2, 0x9f, 10, 8, 0), (0x10, 2, 0x9f, 10, 8, 0), (6, 2, 0x9f, 10, 8, 0),
    (3, 1, 0x2d, 3, 12, 0), (0x10, 1, 0x2d, 3, 12, 1),
    (-13, 1, 0xef, 16, 12, 0), (0x13, 1, 0xef, 16, 12, 0), (3, 1, 0xef, 16, 12, 0),
    (0, 0, 0, 3, 15, 0), (0x13, 0, 0, 3, 15, 1),
]
NOPS = len(PLACE)
BG = (0, 15, -330, 22, 15)   # CopyViewColumn(0, 0xf, 1, 0xfeb6, 0x16, 0xf): wall type 1 is set 1, the file's first 330 words


def s8(v):
    return v - 256 if v > 127 else v


class Level:
    """what LoadLevel (ovl3:0A7C) reads for the view: the maze, the wall types, the .VMP, .VCN, .PAL"""

    def __init__(self, n: int):
        self.n = n
        pak = "EOBDATA%d.PAK" % LEVEL_PAK[n]
        inf, _ = wwfmt.unpack(wwfmt.find("%s:LEVEL%d.INF" % (pak, n), EOB))
        self.inf = inf
        name = lambda off: inf[off:inf.index(b"\0", off)].decode("ascii")   # noqa: E731
        self.maze_name, self.vmp_name, self.vcn_name = name(2), name(14), name(26)
        self.vset = self.vmp_name.upper()
        maze = wwfmt.maze(wwfmt.find("%s:%s" % (pak, self.maze_name), EOB))
        self.maze = bytearray(maze["cells"])
        spak = "EOBDATA%d.PAK" % SET_PAK[self.vset]
        self.vmp = wwfmt.words(wwfmt.find("%s:%s.VMP" % (spak, self.vset), EOB))
        vcn, _ = wwfmt.unpack(wwfmt.find("%s:%s.VCN" % (spak, self.vcn_name.upper()), EOB))
        self.nblocks = struct.unpack_from("<H", vcn)[0]
        self.table_a, self.table_b = list(vcn[2:18]), list(vcn[18:34])
        self.blocks = vcn[34:]
        pal = wwfmt.find("%s:%s.PAL" % (spak, self.vset), EOB)
        self.cols = [tuple(vga_rgb(v & 0x3F) for v in pal[3 * i:3 * i + 3]) for i in range(256)]   # the DAC takes the low six bits (whitepaper 5.13.7)
        self.vmp_set = list(WALL_VMP_SET)
        self.flags = [f & 0xFF for f in WALL_FLAGS]
        self.handler = list(WALL_HANDLER)          # gWallHandlerIndex (DispatchWallHandler, step N4c's view click)
        self.wall_types()

    def wall_types(self):
        """the INF's records after the header (LoadLevel): EC wall sets, else DefineWallType's five bytes"""
        p = 2 + 12 + 0x18 + 4
        p += 5          # timer mode, period, steps
        p += 13 + 13    # the two monster shape loads
        while self.inf[p] != 0xFF:
            p += 2
        p += 1
        p += 0x1A4      # the 30 monster records (a new level: InitMonster)
        count = struct.unpack_from("<H", self.inf, p)[0]
        p += 2
        self.defined = []
        for _ in range(count):
            op = self.inf[p]
            p += 1
            if op == 0xEC:
                p += 0x18
            else:
                kind, vset, _rec, hnd, flags = self.inf[p:p + 5]
                self.vmp_set[kind] = vset
                self.handler[kind] = hnd
                self.flags[kind] = flags ^ 4
                self.defined.append(kind)
                p += 5

    def side(self, cell: int, s: int) -> int:
        return self.maze[cell * 4 + s]


# ---- the model: BuildViewBlockMap and DrawTile

def model_map(lv: Level, cell: int, d: int, put=None):
    """the 660 block words (wall layer, background layer) for the party at `cell` facing `d`; `put(op,
    kind)` is told each placement that is drawn, with the wall type it draws"""
    m = [0] * 660
    front, right, left = (d + 2) & 3, (d + 1) & 3, (d + 3) & 3
    parity = ((cell >> 5) + (cell & 31) + d) & 1

    def copy(x, y, kind, x2, w, h, mirror):
        vs = lv.vmp_set[kind]
        if vs == 0:
            return
        base = (vs - 1) * 431 + x2 + 330
        for r in range(h):
            for c in range(w):
                if not 0 <= x + c < 22:
                    continue
                if mirror:
                    word = lv.vmp[base + w * r + (w - 1 - c)]
                    if word == 0:
                        continue
                    word ^= 0x4000
                else:
                    word = lv.vmp[base + w * r + c]
                    if word == 0:
                        continue
                m[(y + r) * 22 + x + c] = word

    copy(BG[0], BG[1], 1, BG[2], BG[3], BG[4], parity)
    cells = [(cell + VIEW_CELL_OFFSETS[d * 18 + i]) & 0x3FF for i in range(18)]
    w = lambda i, s: lv.side(cells[i], s)   # noqa: E731
    fl = lv.flags
    live = lambda k: k != 0 and not (fl[k] & 8)   # noqa: E731

    def op(n, kind):
        x, y, x2, ww, h, mirror = PLACE[n]
        if put:
            put(n, kind)
        copy(x, y, kind, x2, ww, h, mirror)

    if w(0, right):
        op(0, w(0, right))
    if w(6, left):
        op(1, w(6, left))
    slot, slot2 = w(1, right), w(2, front)
    if live(slot) and not (fl[slot2] & 8):
        op(2, slot)
    elif slot and (fl[slot2] & 8):
        op(2, slot2)
    slot, slot2 = w(5, left), w(4, front)
    if live(slot) and not (fl[slot2] & 8):
        op(3, slot)
    elif slot and (fl[slot2] & 8):
        op(3, slot2)
    if w(2, right):
        op(4, w(2, right))
    if w(4, left):
        op(5, w(4, left))
    for n, i in ((6, 1), (7, 5), (8, 2), (9, 4)):
        if live(w(i, front)):
            op(n, w(i, front))
    if w(3, front):
        op(10, w(3, front))
    if w(7, right):
        op(11, w(7, right))
    if w(11, left):
        op(12, w(11, left))
    if w(8, right):
        op(13, w(8, right))
    if w(10, left):
        op(14, w(10, left))
    if live(w(8, front)):
        op(15, w(8, front))
    if live(w(10, front)):
        op(16, w(10, front))
    if w(9, front):
        op(17, w(9, front))
    if w(12, right):
        op(18, w(12, right))
    if w(14, left):
        op(19, w(14, left))
    if not (fl[w(12, front)] & 8):
        op(20, w(12, front))
    if not (fl[w(14, front)] & 8):
        op(21, w(14, front))
    if w(13, front):
        op(22, w(13, front))
    slot, slot2 = w(15, right), w(17, left)
    if 6 < lv.n < 10:
        if slot2 in (0x17, 0x18):
            slot2 = 0
    elif lv.n > 3:
        if slot == 0x18:
            slot = 0
        if slot2 == 0x17:
            slot2 = 0
    if slot:
        op(23, slot)
    if slot2:
        op(24, slot2)
    return m


def block_pixels(lv: Level, n: int, mirror: bool, table) -> list[int]:
    """an 8 by 8 block of the .VCN through a plane table, as palette indices, row by row"""
    b = lv.blocks[n * 32:(n + 1) * 32]
    out = []
    for r in range(8):
        row = []
        for k in range(4):
            v = b[r * 4 + k]
            row += [v >> 4, v & 15]
        if mirror:
            row.reverse()
        out += [table[p] for p in row]
    return out


def tile_pixels(lv: Level, word: int, bgword: int) -> tuple[int, ...]:
    """DrawTile's MCGA branch for one map word over its background word (port/asm/E17A6.c, DrawTile_slow)"""
    second = 0
    if word >= 0x8000:
        second = word - 0x8000
        word = 0
    mirror = bool(word & 0x4000)
    n = word & 0x3FFF
    table = lv.table_b
    if n == 0:
        table = lv.table_a
        if bgword & 0x4000:
            mirror = True
        n = bgword & 0x3FFF
    px = block_pixels(lv, n, mirror, table)
    if second:
        over = block_pixels(lv, second & 0x3FFF, bool(second & 0x4000), lv.table_b)
        px = [o if o else p for p, o in zip(px, over)]
    return tuple(px)


def model_view(lv: Level, m) -> list[int]:
    """the view's 176 by 120 palette indices from a 660-word map"""
    out = [0] * (176 * 120)
    for i in range(330):
        px = tile_pixels(lv, m[i], m[330 + i])
        by, bx = divmod(i, 22)
        for r in range(8):
            out[(by * 8 + r) * 176 + bx * 8:(by * 8 + r) * 176 + bx * 8 + 8] = px[r * 8:r * 8 + 8]
    return out


# ---- the native form

class Native:
    """native blocks (GIME nibbles, dithered), each stored once"""

    def __init__(self, view_tables):
        self.view = view_tables     # palset's 4 x 256: the dithered colour of each index at each 2x2 place
        self.index = {}
        self.data = []

    def gime(self, px) -> bytes:
        b = bytearray(32)
        for r in range(8):
            for k in range(4):
                hi = self.view[(r & 1) * 2][px[r * 8 + 2 * k]]
                lo = self.view[(r & 1) * 2 + 1][px[r * 8 + 2 * k + 1]]
                b[r * 4 + k] = (hi << 4) | lo
        return bytes(b)

    def block(self, px) -> int:
        g = self.gime(px)
        if g not in self.index:
            self.index[g] = len(self.data)
            self.data.append(g)
        return self.index[g]


class Sprites:
    """masked sprites (steps N2c, N3): a shape as the GIME shows it at a line parity, mirrored or not: a
    header of its width in bytes and its height, then each line as its first byte with anything drawn, the
    count of bytes to its last, and those bytes as pairs (mask, pixels); a line with nothing drawn is 0, 0.
    Each stored once, never across an 8 KB page"""

    def __init__(self, view_tables):
        self.view = view_tables
        self.index = {}
        self.data = []          # (bytes, page, offset): the page and offset once place() has run
        self.pages = []

    def sprite(self, sh, flipped: bool, phase: int) -> int:
        key = (id(sh), flipped, phase)
        if key in self.index:
            return self.index[key]
        wb = sh.w // 2
        b = bytearray([wb, sh.h])
        for r in range(sh.h):
            pairs = []
            for k in range(wb):
                v = m = 0
                for h, c in ((4, 2 * k), (0, 2 * k + 1)):
                    i = sh.px[r * sh.w + (sh.w - 1 - c if flipped else c)]
                    if i is None:
                        m |= 15 << h
                    else:
                        v |= self.view[((phase + r) & 1) * 2 + (c & 1)][i] << h
                pairs.append((m, v))
            drawn = [k for k, (m, _) in enumerate(pairs) if m != 0xFF]
            if not drawn:
                b += b"\0\0"
                continue
            b += bytes([drawn[0], drawn[-1] - drawn[0] + 1])
            for m, v in pairs[drawn[0]:drawn[-1] + 1]:
                b += bytes([m, v])
        self.data.append((bytes(b), None, None))
        self.index[key] = len(self.data) - 1
        return self.index[key]

    def place(self, cap=None):
        """each sprite's page and offset: the largest first, each into the first page it fits in (no
        sprite crosses a page); `cap` (step N8a): {page: bytes} a page may hold less"""
        cap = cap or {}
        self.pages = []
        order = sorted(range(len(self.data)), key=lambda i: -len(self.data[i][0]))
        for i in order:
            b = self.data[i][0]
            for k, pg in enumerate(self.pages):
                if len(pg) + len(b) <= cap.get(k, PAGE):
                    break
            else:
                self.pages.append(bytearray())
                k = len(self.pages) - 1
            self.data[i] = (b, k, len(self.pages[k]))
            self.pages[k] += b


SWAP = bytes(((v << 4) | (v >> 4)) & 0xFF for v in range(256))   # a byte's two pixels the other way round


def blit_sprite(g: bytearray, spr: bytes, x: int, y: int, clip, mirror: bool = False, width: int = 88, lines: int = 120):
    """the program's sprite draw (src/kern/n1.asm spr) on a view in the GIME's form: the sprite at pixel x
    (even), line y, inside columns [clip[0], clip[1]) (of 8 pixels) and lines [clip[2], clip[3]); mirrored,
    each line is drawn from its last byte to its first with each byte's two pixels swapped (step M2: a
    monster's mirrored shape is its shape drawn so, not a second copy); on a screen `width` bytes by `lines` (step
    N5h: the whole screen, 160 by 200)"""
    wb, h = spr[0], spr[1]
    xb = x >> 1
    ca, cb = max(clip[0] * 4, xb), min(clip[1] * 4, xb + wb)
    ra, rb = max(clip[2], y, 0), min(clip[3], y + h, lines)
    if cb <= ca or rb <= ra:
        return
    lo, hi = ca - xb, cb - xb             # the clip's columns, in the sprite's bytes
    p = 2
    for r in range(y, rb):
        left, n = spr[p], spr[p + 1]
        if r >= ra:
            first = wb - left - n if mirror else left
            c0, c1 = max(first, lo), min(first + n, hi)
            for c in range(c0, c1):
                o = r * width + xb + c
                if mirror:
                    k = p + 2 + 2 * (wb - 1 - c - left)
                    g[o] = (g[o] & SWAP[spr[k]]) | SWAP[spr[k + 1]]
                else:
                    k = p + 2 + 2 * (c - left)
                    g[o] = (g[o] & spr[k]) | spr[k + 1]
        p += 2 + 2 * n


class Decorated:
    """what bake_decor makes of a level's slots: the decorations' records (dec), each decorated wall
    type's and door's row (dk), the draw lists by (slot, face, row) (each draw: sprite, x, y, clip,
    mirrored), the doors, the sprites (sp), the items and their pictures' sprites, the monsters and theirs"""

    def __init__(self, **kw):
        self.__dict__.update(kw)


def decor_cmd(sp, sh, x: int, y: int, fl: bool, clip):
    """a decoration's or a door's draw: its sprite dithered at its line's parity; mirrored (step N6), the
    unmirrored sprite drawn mirrored (blit_sprite), so that one copy serves both"""
    import nslots
    if nslots.DECOR_MIRROR and fl:
        if sh.w & 1:
            raise SystemExit("nbake: a mirrored decoration is %d pixels wide, not even" % sh.w)
        return sp.sprite(sh, False, y & 1), x & -2, y, clip, True
    return sp.sprite(sh, fl, y & 1), x & -2, y, clip, False


def bake_decor(lv: Level, view_tables):
    """what DrawViewSlots draws over the walls (tools/nslots.py) as draw lists: for each slot, face (0 the
    slot's first decorated face, B; 1 its second, A; 2 its door) and wall type, the sprites the decorations'
    chain or the door's leaf draw, in order, each with its clip (DrawSlotDecorations: the whole view, which
    the program narrows to the slot's span, ComputeViewSpan, in whole 8-pixel columns; DrawSlotDoor: its
    own). A decoration's sprite is its shape dithered at its line's parity, stored once for every draw of it
    (step M2, docs/MEMORY.md: before, each draw was pre-composed into 8 by 8 overlay blocks at its place).
    No decoration record of any level uses the parity (flag bit 1): the baker stops if one does."""
    import nslots
    dec = nslots.Decor(lv)
    doors = nslots.Doors(lv)
    t = nslots.tables()
    if any(w.flags & 2 for w in dec.walls):
        raise SystemExit("nbake: level %d has a decoration drawn by the parity; the lists have no parity" % lv.n)
    in_maze = set(lv.maze)
    deco = [k for k in range(256) if dec.head[k] > 0]
    # the doors in the maze and every state of their families (a door opens by its wall type stepping from
    # the family's base, gDoorStepBase, to base + 4)
    fam = {t.step_base[k] for k in in_maze if k < len(lv.flags) and lv.flags[k] & 8 and 3 <= k <= 22}
    door = sorted({k for k in in_maze if k < len(lv.flags) and lv.flags[k] & 8} |
                  {b + i for b in fam for i in range(5) if lv.flags[b + i] & 8})
    kinds = sorted(set(deco) | set(door))
    if len(kinds) > DK_MAX:
        raise SystemExit("nbake: level %d has %d wall types with overlays, more than %d" % (lv.n, len(kinds), DK_MAX))
    dk = {k: i + 1 for i, k in enumerate(kinds)}
    sp = Sprites(view_tables)
    lists = {}
    for slot in range(18):
        for fi, face in enumerate((2 * slot + 1, 2 * slot)):
            if t.faces[face] is None:
                continue
            for k in deco:
                cmds = []
                for sh, x, y, fl in nslots.face_draws(lv, dec, k, slot, face, 0):
                    cmds.append(decor_cmd(sp, sh, x, y, fl, (0, 22, 0, 120)))
                if cmds:
                    lists[slot, fi, dk[k]] = cmds
        if slot < 15:
            for k in door:
                cmds = []
                for sh, x, y, fl, clip in nslots.door_draws(lv, doors, dec, k, slot):
                    cmds.append(decor_cmd(sp, sh, x, y, fl, clip))
                if cmds:
                    lists[slot, 2, dk[k]] = cmds
    # the floor's items (DrawSlotItems): every picture the level's items use, at its four sizes, dithered
    # from its own top line (an item's line parity changes with its jitter; one copy instead of two)
    items = nslots.Items(lv)
    pics = {}
    for cell, fields in items.cells.items():
        for f in fields:
            p = t.pic_index[items.recs[f][0]]
            if p not in pics:
                pics[p] = [sp.sprite(sh, False, 0) for sh in items.pictures[p]]
    # the monsters (DrawSlotMonsters): each kind's shapes at the sizes the frame tables may ask for (shapes 1
    # to 4 at all three distances, 5 and 6, the attack frames, at the nearest only), dithered from their own
    # top line as the items; a mirrored frame is the same sprite drawn mirrored (step M2)
    mons = nslots.Monsters(lv, nslots.Monsters.from_inf(lv))
    neg = {abs(v) for v in t.mon_frames + t.mon_mirror if v < 0}
    msp = {}
    for kind in (0, 1):
        if mons.loaded[kind * 0x12] is None:
            continue
        for shp in range(1, 7):
            for steps in ((0, 1, 2) if shp <= 4 else (0,)):
                sh = mons.shape(kind * 0x12 + shp, steps)
                if sh.w & 1:
                    raise SystemExit("nbake: level %d: monster shape %d is %d pixels wide, not even" % (lv.n, shp, sh.w))
                n = sp.sprite(sh, False, 0)
                for fl in ((False, True) if shp in neg else (False,)):
                    msp[kind, shp, steps, fl] = n
    sp.place()
    return Decorated(dec=dec, dk=dk, lists=lists, doors=doors, sp=sp, items=items, pics=pics, mons=mons, msp=msp)


def bg_layer(lv: Level, parity: int) -> list[int]:
    m = [0] * 660
    vs = 1
    x, y, x2, w, h = BG
    base = (vs - 1) * 431 + x2 + 330
    for r in range(h):
        for c in range(w):
            word = lv.vmp[base + w * r + (w - 1 - c)] if parity else lv.vmp[base + w * r + c]
            if word == 0:
                continue
            if parity:
                word ^= 0x4000
            m[(y + r) * 22 + x + c] = word
    return m[330:]


def piece_words(lv: Level, op: int, vs: int) -> list[tuple[int, int]]:
    """(position, word) that placement `op` stores for wall set `vs`, in the order CopyViewColumn stores them"""
    x, y, x2, w, h, mirror = PLACE[op]
    base = (vs - 1) * 431 + x2 + 330
    out = []
    for r in range(h):
        for c in range(w):
            if not 0 <= x + c < 22:
                continue
            word = lv.vmp[base + w * r + (w - 1 - c)] if mirror else lv.vmp[base + w * r + c]
            if word == 0:
                continue
            if mirror:
                word ^= 0x4000
            out.append(((y + r) * 22 + x + c, word))
    return out


def bake_tables(lv: Level, nat: Native):
    """bg[parity][330] and pieces[parity][op][vs] as native block numbers"""
    bg = [[nat.block(tile_pixels(lv, 0, b)) for b in bg_layer(lv, p)] for p in (0, 1)]
    pieces = [[[None] * 7 for _ in range(NOPS)] for _ in (0, 1)]
    for p in (0, 1):
        bgw = bg_layer(lv, p)
        for op in range(NOPS):
            for vs in range(1, 7):
                pieces[p][op][vs] = [(pos, nat.block(tile_pixels(lv, word, bgw[pos])))
                                     for pos, word in piece_words(lv, op, vs)]
    return bg, pieces


def native_map(lv: Level, bg, pieces, cell: int, d: int) -> list[int]:
    """what the CoCo computes: the background's blocks, then each placement's list"""
    parity = ((cell >> 5) + (cell & 31) + d) & 1
    m = list(bg[parity])

    def put(op, kind):
        vs = lv.vmp_set[kind]
        if vs:
            for pos, blk in pieces[parity][op][vs]:
                m[pos] = blk

    model_map(lv, cell, d, put)
    return m


# ---- the palette and the play screen

PLAYFIELD = "EOBDATA5.PAK:PLAYFLD.CPS"


def playfield_page() -> bytes:
    page, _ = wwfmt.unpack(wwfmt.find(PLAYFIELD, EOB))
    return page[:64000]


COMPASS_X, COMPASS_Y = (112, 77, 149), (127, 154, 154)   # gCompassX, gCompassY (ds:728A, ds:7290)
COMPASS_TOPS, COMPASS_HS = (120, 137, 147), (17, 10, 10)    # gCompassRowTops, gCompassRowHeights (ds:65C3, ds:65C0)


def compass_shapes():
    """gCompassIcons (LoadDecorateIcons, ovl2:0577): three rows of four facings, 24 pixels wide, from DECORATE"""
    import nslots
    page, _ = wwfmt.unpack(nslots.find("DECORATE.CPS", Level(1)))
    return [[nslots.Shape(page, j * 3, COMPASS_TOPS[i], 3, COMPASS_HS[i]) for j in range(4)] for i in range(3)]


def with_compass(page: bytes, d: int, shapes=None) -> bytes:
    """DrawCompass (ovl4:1EDE) for facing d over a page: the three icons by DrawShape, colour 0 transparent,
    no clip; every icon's transparent pixels are the same four facings over, so nothing of an earlier
    facing shows through"""
    shapes = shapes or compass_shapes()
    out = bytearray(page)
    for i in range(3):
        sh = shapes[i][d]
        for r in range(sh.h):
            for c in range(sh.w):
                v = sh.px[r * sh.w + c]
                if v is not None:
                    out[(COMPASS_Y[i] + r) * 320 + COMPASS_X[i] + c] = v
    return bytes(out)


def compass_bin(play: bytes, cols, top, bottom, view) -> bytes:
    """the program's compass (src/kern/n1.asm compass): for each facing, for each icon, its rectangle of
    the screen as the GIME shows it after DrawCompass (a word: the offset in the screen; the width in
    bytes; the lines; the bytes). The icons are below the split: the interface's solid colours, the same
    on every level"""
    shapes = compass_shapes()
    for i in range(3):
        if len({tuple(v is None for v in shapes[i][j].px) for j in range(4)}) != 1:
            raise SystemExit("nbake: compass row %d's transparent pixels differ between facings" % i)
    out = bytearray()
    for d in range(4):
        g = npal.convert_play(with_compass(play, d, shapes), cols, top, bottom, view)
        for i in range(3):
            b0, b1 = COMPASS_X[i] // 2, (COMPASS_X[i] + 23) // 2
            out += struct.pack(">HBB", COMPASS_Y[i] * 160 + b0, b1 - b0 + 1, COMPASS_HS[i])
            for r in range(COMPASS_HS[i]):
                o = (COMPASS_Y[i] + r) * 160
                out += g[o + b0:o + b1 + 1]
    return bytes(out)


def compose(page: bytes, view: list[int]) -> bytes:
    out = bytearray(page)
    for y in range(120):
        out[y * 320:y * 320 + 176] = bytes(view[y * 176:(y + 1) * 176])
    return bytes(out)


def sample_cells(lv: Level, k: int = 48):
    """cells the party can stand in (all four sides' types known), spread over the map"""
    out = []
    for c in range(1024):
        if lv.side(c, 0) or lv.side(c, 1) or lv.side(c, 2) or lv.side(c, 3):
            if any(lv.flags[lv.side((c + DIR_CELL_OFFSET[h]) & 0x3FF, (h + 2) & 3)] & 1 for h in range(4)):
                out.append(c)
    step = max(1, len(out) // k)
    return out[::step][:k]


def choose_palette(lv: Level, play: bytes):
    pages = [compose(play, model_view(lv, model_map(lv, c, d))) for c in sample_cells(lv, 24) for d in (0, 1)]
    pal = palset.choose16(pages, lv.cols, palset.VIEW, palset.BACK, palset.MARGIN)
    near, back, view, _ = palset.tables(lv.cols, pal, palset.MARGIN)
    pset = palset.pack(pal, near, back, view, palset.VIEW, palset.BACK)
    return pal, view, pset


def choose_bands(lv: Level, play: bytes):
    """the screen's two palettes (tools/npal.py): the level's above the split, chosen from views of the
    level with their decorations and from all of its decorations' shapes (a quarter of the samples'
    weight), and the interface's below it; and the view's dither tables"""
    import nslots
    from collections import Counter
    import nui
    shared = npal.shared_colours(play, lv.cols, nui.picture("INVENT", lv))
    bottom = npal.bottom_palette(play, lv.cols, shared)
    dec = nslots.Decor(lv)
    doors = nslots.Doors(lv)
    pages = [compose(play, nslots.full_view(lv, dec, c, d, doors)) for c in sample_cells(lv, 24) for d in (0, 1)]
    extra = Counter()          # every decoration, door and monster shape's pixels, a quarter of the views' weight
    mons = nslots.Monsters(lv)
    shapes = (list(dec.shapes.values()) + [sh for sh in doors.shapes if sh] + [b[0] for b in doors.buttons if b]
              + [sh for sh in mons.loaded if sh] * 4)          # the level's two monster kinds, weighed up
    for sh in shapes:
        extra.update(lv.cols[v] for v in sh.px if v is not None)
    total = sum(extra.values())
    if total:
        scale = len(pages) * 176 * 120 / 4 / total
        extra = Counter({c: n * scale for c, n in extra.items()})
    top = npal.top_palette(pages, lv.cols, shared, extra)
    return top, bottom, npal.view_tables(lv.cols, top)


def gime_png(gime: bytes, pal: list[int], path: Path, w=320, h=200):
    from PIL import Image
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            v = gime[y * (w // 2) + x // 2]
            v = (v >> 4) if x % 2 == 0 else (v & 15)
            px[x, y] = gime_rgb(pal[v])
    im.save(path)


def native_view_gime(nat: Native, m: list[int]) -> bytes:
    """88 by 120 bytes: the view as the CoCo draws it from a native map"""
    out = bytearray(88 * 120)
    for i in range(330):
        by, bx = divmod(i, 22)
        b = nat.data[m[i]]
        for r in range(8):
            out[(by * 8 + r) * 88 + bx * 4:(by * 8 + r) * 88 + bx * 4 + 4] = b[r * 4:r * 4 + 4]
    return bytes(out)


def model_view_gime(view_tables, v: list[int], flip=None) -> bytes:
    """the model's view through the level's dither; flip, when given, is per pixel: bit 0 the dither's line
    parity flipped there (a sprite dithered from its own top line), bit 1 its column parity (a monster drawn
    mirrored from its unmirrored sprite)"""
    out = bytearray(88 * 120)
    for y in range(120):
        for x in range(0, 176, 2):
            f0 = flip[y * 176 + x] if flip else 0
            f1 = flip[y * 176 + x + 1] if flip else 0
            hi = view_tables[((y ^ f0) & 1) * 2 + (f0 >> 1 & 1)][v[y * 176 + x]]
            lo = view_tables[((y ^ f1) & 1) * 2 + (1 ^ (f1 >> 1 & 1))][v[y * 176 + x + 1]]
            out[y * 88 + x // 2] = (hi << 4) | lo
    return bytes(out)


# ---- the CoCo's images

PAGE = 8192
BLOCKS_PER_PAGE = PAGE // 32
LEVEL_BASE = 0x2000          # the level's tables in the CPU map (slots 1 and 2), src/kern/n1.asm
LEVEL_SIZE = 0x4000
WIN_BASE = 0x6000            # the window (slots 3 to 6): the draw lists, then the piece runs, while the map is built
WIN_SIZE = 0x8000
PHYS_LEVEL = 0x20            # the level's tables, two blocks
PHYS_WIN = 0x22              # the window's first physical block; it takes as many as it needs, up to WIN_MAX
WIN_MAX = 5                  # (no level's window takes more: the sixth, 27h, is a rules bank's since step N5a, RESERVED; the
                             # seventh, 28h, the camp menu's since N4f, PHYS_MENU; the eighth, 29h, the inventory's since N4d,
                             # tools/nui.py PHYS_UIC)
PHYS_UI = 0x2A               # the interface's pages for the whole game (step N4, docs/PLAN.md 4.4), six blocks


def _rules_inc() -> dict:
    out = {}
    for ln in (Path(__file__).resolve().parent.parent / "src" / "rules" / "rules.inc").read_text().splitlines():
        m = re.match(r"(PHYS_\w+)\s+EQU\s+\$([0-9A-Fa-f]+)", ln)
        if m:
            out[m.group(1)] = int(m.group(2), 16)
    return out


_RI = _rules_inc()
PHYS_RULES = _RI["PHYS_RCOM"]  # the rules' common bank (step N5a, src/rules/rules.inc), at $8000 while they run
# the rules' banks in use (the common one, then PHYS_RB1, ...): START.IMG carries them, tools/bank.py fills them
# (step N7d1) but the start's (bank 14 on): read into the level's pool at the boot, gone when the first level comes
START_BANKS = (14, 15, 16)
RULES_PAGES = [PHYS_RULES] + [_RI["PHYS_RB%d" % k] for k in range(1, 16)
                              if "PHYS_RB%d" % k in _RI and k not in START_BANKS]
# (step N5e) those in the pages boot1 runs in ($39 to $3E) are read from the card after the boot (tools/nrules.py
# CARD_BANKS), not carried by START.IMG
START_RULES = [p for p in RULES_PAGES if not 0x39 <= p <= 0x3E]
# the page budget (docs/MEMORY.md section 4, settled in N5a against the worst level, 3 and 6: 27 pages of blocks and
# sprites, a window of 5; 26 since step N6, the decorations and doors mirrored as they are drawn): what no level may take
RESERVED = {
    0x1A: "rules' code (N6: the level scripts)",
    0x1B: "rules' code", 0x1C: "rules' code", 0x1D: "rules' code", 0x1E: "rules' code", 0x1F: "rules' common bank",
    0x27: "rules' code",
    _RI["PHYS_STATE"]: "game state", _RI["PHYS_STATE"] + 1: "game state",
    0x3B: "rules' code (N5e; was the overlay area's, M3)", 0x3C: "rules' code (N5f; was the overlay area's, M3)", 0x3D: "rules' code (N5f; was kept for sound, N8)", 0x3E: "the floor pictures' cache (N5b6)",
}
# the physical blocks a level's native blocks and sprites may take, in order: below the tables (but the rules'), then
# the window's that it leaves, from the last down
# (step N8a) the dungeon's sound player (src/kern/sndp.asm) lives in the pool's last page from SND_ROOM: no level fills
# that page further (level 11 fills it to $0D44, the most). The kernel's loadlvl reads 7 sectors of the page (to
# SND_READ, n1.asm SND_ROOMS), so a pack that fills the page carries the player's first bytes up to there (its code,
# never its variables: cmd_levels from SOUND.BIN), and they are read again as they were
SND_PAGE, SND_ROOM, SND_READ = 0x19, 0x0D44, 0x0E00
FREE_PAGES = ([k for k in range(0x00, PHYS_LEVEL) if k not in RESERVED]
              + list(range(PHYS_WIN + WIN_MAX - 1, PHYS_WIN - 1, -1)))
assert not set(RULES_PAGES) - set(RESERVED) and not set(FREE_PAGES) & set(RESERVED)
BWIN_BASE = 0x6000           # the block window, where the program reads native blocks and sprites
DK_MAX = 63                  # decorated wall types and doors a level may have (L_DEC's rows)
NFACE = 3                    # a slot's draw lists: its first face (B), its second (A), its door
SIDE_DP = {"front": 0x83, "right": 0x84, "left": 0x85}   # src/kern/n1.asm's front, right, left
PHYS_SCR = (0x30, 0x34)      # the two screens
MIRROR = 0x8000              # a sprite's address with this bit: drawn mirrored


def blk_id(n: int) -> int:
    """a native block as the CoCo names it: the physical block in the high byte, its 32-byte slot in the low"""
    page, k = divmod(n, BLOCKS_PER_PAGE)
    return (FREE_PAGES[page] << 8) | k


def runs(lst):
    """a piece's (position, block) pairs as runs of neighbours: count, the map offset, the blocks; 0 ends"""
    out, i = bytearray(), 0
    while i < len(lst):
        j = i
        while j + 1 < len(lst) and lst[j + 1][0] == lst[j][0] + 1 and j + 1 - i < 255:
            j += 1
        out += bytes([j - i + 1]) + struct.pack(">H", 2 * lst[i][0])
        out += b"".join(struct.pack(">H", blk_id(n)) for _, n in lst[i:j + 1])
        i = j + 1
    return bytes(out + b"\0")


def sprite_cmd(decor, nat_pages: int, n: int, x: int, y: int, clip, mirror: bool) -> bytes:
    """a draw as the program copies it into OLIST: the sprite's address in the block window (MIRROR: drawn
    mirrored), its physical block, x and y (signed words), the clip (columns x0, x1, lines y0, y1)"""
    _, page, off = decor.sp.data[n]
    return struct.pack(">HBhhBBBB", (BWIN_BASE + off) | (MIRROR if mirror else 0), FREE_PAGES[nat_pages + page],
                       x, y, *clip)


def view_mon(r: bytes) -> bytes:
    """a struct Monster record (28 bytes, the PC's order) as L_MONS has it for the view (src/rules/monst.c r_mpost):
    type, alternate shapes, cell (big-endian), place, facing, phase, attack frame, draw offset, 0"""
    return bytes([r[0], r[7]]) + r[2:4][::-1] + bytes([r[4], r[5], r[6], r[10], r[0x17], 0])


def level_image(lv: Level, bg, pieces, start_cell: int, start_dir: int, top: list[int], bottom: list[int],
                decor=None, nat_pages: int = 0, view=None):
    """the 16 KB the program maps at $2000 (tables) and the window it maps at $6000 while it builds the map
    (the draw lists and their fixed tables from WIN_BASE in PHYS_WIN on, then the piece runs from the block
    the lists end in, mapped from L_PWIN); and the assembler's symbols"""
    img, pimg = bytearray(LEVEL_SIZE), bytearray()
    sym = {}
    at = 0

    def put(name, data, align=1):
        nonlocal at
        at = (at + align - 1) // align * align
        sym[name] = LEVEL_BASE + at
        img[at:at + len(data)] = data
        at += len(data)

    put("L_MAZE", bytes(lv.maze), 256)
    put("L_INFO", struct.pack(">BHB", lv.n, start_cell, start_dir))   # the level, where the party starts
    put("L_PWIN", b"\0")                  # the piece runs' first physical block (set below)
    put("L_VMPSET", bytes(lv.vmp_set))
    put("L_FLAGS", bytes(lv.flags))
    put("L_VIEWOFF", bytes(v & 0xFF for v in VIEW_CELL_OFFSETS))
    put("L_DIROFF", struct.pack(">4h", *DIR_CELL_OFFSET))
    put("L_PALTOP", bytes(top))           # the level's 16 above the split (tools/npal.py)
    put("L_PALBOT", bytes(bottom))        # the interface's 16 below it
    # (step N5h) the bursts' colours (src/rules/burst.c): VGA colours 0 to 15, each the nearest of the 16 above the split
    put("L_FXC", bytes(top.index(npal.nearest(lv.cols[i], top)) for i in range(16)))
    # the interface's tables of the level (step N4, src/kern/ui.asm uilevel copies them to RAM): a picture's
    # slot at each place of the dither pattern above the split (the view's tables), a solid colour's slot
    put("L_DTOP", b"".join(bytes(t) for t in view) if view else bytes(1024))
    if view:                              # the pointer's four colours (src/kern/ptr.asm ptab): one slot each, at every place
        for v in range(0x0C, 0x10):
            if len({view[p][v] for p in range(4)}) != 1:
                raise SystemExit("nbake: level %d: the pointer's colour %02Xh dithers above the split" % (lv.n, v))
    put("L_STOP", bytes(npal.solid_slot(lv.cols, top, bottom, 0, v) for v in range(256)))
    put("L_BG0", b"".join(struct.pack(">H", blk_id(n)) for n in bg[0]))
    put("L_BG1", b"".join(struct.pack(">H", blk_id(n)) for n in bg[1]))
    # per parity, per op, per wall set 0..7, a word: the runs' address in the window (0: nothing)
    put("L_PIECES0", bytes(2 * NOPS * 8))
    put("L_PIECES1", bytes(2 * NOPS * 8))
    plists, prefs = {}, []
    for p in (0, 1):
        for op in range(NOPS):
            for vs in range(1, 7):
                lst = pieces[p][op][vs]
                if not lst:
                    continue
                key = tuple(lst)
                if key not in plists:
                    plists[key] = len(pimg)
                    pimg += runs(lst)
                prefs.append((sym["L_PIECES%d" % p] - LEVEL_BASE + 2 * (op * 8 + vs), plists[key]))
    # the slots (step N2): each wall type's row (L_DECK, 0: none), each face's side (the direct page byte that
    # holds it, 0: none), the draw order, ComputeViewSpan's two tables; L_DEC is per slot and face, per row, a
    # word: the draw list's address in the window (0: nothing); a list is the count, then each draw as
    # sprite_cmd gives it
    import nslots
    t = nslots.tables()
    dk = decor.dk if decor else {}
    mrecs = decor.mons.recs if decor else [bytes(28)] * 30
    put("L_MONS", b"".join(view_mon(r) for r in mrecs))   # 30 monsters: type, alt, cell (big-endian), place, facing,
                                                            # phase, attack, offset (step N5d: the rules write them)
    put("L_STEPBASE", bytes(nslots_step_base()))   # gDoorStepBase: a door family's closed type (its open one is + 4)
    put("L_DECK", bytes(dk.get(k, 0) for k in range(256)))
    faces = []
    for slot in range(18):
        faces += [t.faces[2 * slot + 1], t.faces[2 * slot], "front" if slot < 15 else None]
    put("L_FACES", bytes(SIDE_DP[f] if f else 0 for f in faces))
    put("L_ORDER", bytes(t.draw_order))
    put("L_SPANW", bytes(v & 0xFF for v in t.span_wall))
    put("L_SPAND", bytes(v & 0xFF for v in t.span_door))
    put("L_DEC", bytes(2 * 18 * NFACE * (DK_MAX + 1)))
    limg = bytearray()
    # the items (step N2e), first in the window: each cell's item list (a word: its address, 0 none); per
    # facing, slot and place in the cell (0 to 3, 4 a niche) the size and the place DrawSlotItems gives
    # (frame, -1 none; x; y; 1 when the item is clipped to gItemClipSlot's span and raised 4 in front of a
    # door); gItemClipSlot; then each picture's four sprites (physical block, address, width in bytes,
    # height) and the lists: the count, then per item its place, x and y jitter, its picture's entry
    sym["I_CELLS"] = WIN_BASE
    sym["I_POS"] = WIN_BASE + 2048
    sym["I_CLIP"] = WIN_BASE + 2048 + 4 * 18 * 5 * 5
    limg += bytes(2048)
    if decor:
        for d in range(4):
            for slot in range(18):
                row = t.slot_row[slot]
                for cls in range(5):
                    if cls == 4:
                        frame, x, y = t.scale[row * 4 + 0], t.center_x[slot], t.niche_y[row]
                        cond = 1 if frame != 0 else 0   # a niche's sprite is 0 by the door test
                    else:
                        sprite = t.rel_pos[d * 4 + cls]
                        k = slot * 5 + sprite
                        frame, x, y = t.scale[row * 4 + sprite], t.posx[k] + 0x58, t.posy[k] + 0x7C
                        cond = 1 if sprite < 2 and frame != 0 else 0
                    limg += struct.pack(">bhBB", frame, x, y, cond)
        limg += bytes(v & 0xFF for v in t.clip_slot)
    else:
        limg += bytes(4 * 18 * 5 * 5 + 18)
    # the monsters' tables (step N3), at fixed places: the frames (gMonsterFrames, then the mirror-step
    # table), the draw order, gViewRelativePos, per slot and place x (word, + 58h) and y (+ 7Fh), the shrink
    # steps by slot, gMonsterYAdjust, per type bit 1 the mirror-step table and bit 0 m15 == 1, and per
    # kind, shape, steps and mirror the sprite (physical block, address with MIRROR when mirrored, width in
    # bytes, height; 0 none)
    sym["M_FRAMES"] = WIN_BASE + len(limg)
    limg += bytes(v & 0xFF for v in t.mon_frames + t.mon_mirror)
    sym["M_ORDER"] = WIN_BASE + len(limg)
    limg += bytes(t.mon_order)
    sym["M_REL"] = WIN_BASE + len(limg)
    limg += bytes(v & 0xFF for v in t.rel_pos)
    sym["M_POS"] = WIN_BASE + len(limg)
    for k in range(90):
        limg += struct.pack(">hB", t.posx[k] + 0x58, (t.posy[k] + 0x7F) & 0xFF)
    sym["M_SHRINK"] = WIN_BASE + len(limg)
    limg += bytes(t.mon_shrink[t.slot_row[slot]] & 0xFF for slot in range(18))
    sym["M_YADJ"] = WIN_BASE + len(limg)
    limg += bytes(v & 0xFF for v in t.mon_yadj)
    sym["M_TYPE"] = WIN_BASE + len(limg)
    limg += bytes((2 if ty[0x0E] & 2 else 0) | (1 if ty[0x15] == 1 else 0) for ty in t.mon_types)
    sym["M_SPR"] = WIN_BASE + len(limg)
    mtab = bytearray(2 * 6 * 3 * 2 * 5)
    if decor:
        for (kind, shp, steps, fl), n in decor.msp.items():
            b, page, off = decor.sp.data[n]
            struct.pack_into(">BHBB", mtab, ((((kind * 6 + shp - 1) * 3 + steps) * 2) + fl) * 5,
                             FREE_PAGES[nat_pages + page], (BWIN_BASE + off) | (MIRROR if fl else 0), b[0], b[1])
    limg += mtab
    # the floor's items (step N5b6): the 37 pictures at their four sizes (38 indexes, 14 none) (I_PICS, 5 bytes a size: physical block,
    # address, width in bytes, height): the pictures of the level's own items (a new game's) in its sprite pages;
    # every other with block 0 and its sprite's offset in the picture's blob, which follows the level's blocks in
    # its pack and which src/kern/n1.asm loads into $3E (PHYS_ICACHE) when the rules put the picture on the floor
    # (I_PSRC: each picture's first sector from the pack's first and its sectors, written by Baked.pack); then
    # I_LISTS, the cells' lists the rules write there (src/rules/floor.c): I_CELLS points into it
    item_bytes = 0
    if decor:
        items, pics, sp = decor.items, decor.pics, decor.sp
        sym["I_PICS"] = WIN_BASE + len(limg)
        for p, (blob, offs, dims) in enumerate(item_blobs(items, view)):
            for k in range(4):
                if p in pics:
                    b, page, off = sp.data[pics[p][k]]
                    limg += struct.pack(">BHBB", FREE_PAGES[nat_pages + page], BWIN_BASE + off, b[0], b[1])
                else:
                    limg += struct.pack(">BHBB", 0, offs[k], *dims[k])
        sym["I_PSRC"] = WIN_BASE + len(limg)
        limg += bytes(3 * NPICS)
        sym["I_LISTS"] = WIN_BASE + len(limg)
        limg += bytes(I_LISTS_SIZE)
        item_bytes = I_LISTS_SIZE
        dlists = {}
        for (slot, fi, k), ent in sorted(decor.lists.items()):
            key = tuple(ent)
            if key not in dlists:
                dlists[key] = WIN_BASE + len(limg)
                limg += bytes([len(ent)])
                for n, x, y, clip, mirror in ent:
                    limg += sprite_cmd(decor, nat_pages, n, x, y, clip, mirror)
            o = sym["L_DEC"] - LEVEL_BASE + 2 * ((slot * NFACE + fi) * (DK_MAX + 1) + k)
            struct.pack_into(">H", img, o, dlists[key])
    # the piece runs after the lists, from the block the lists end in
    pw, pofs = divmod(len(limg), PAGE)
    img[sym["L_PWIN"] - LEVEL_BASE] = PHYS_WIN + pw
    for o, off in prefs:
        struct.pack_into(">H", img, o, WIN_BASE + pofs + off)
    win = bytes(limg) + bytes(pimg)
    sym["L_END"] = LEVEL_BASE + at
    sym["NOPS"] = NOPS
    sym["DK_ROW"] = DK_MAX + 1
    sym["NFACE"] = NFACE
    sym["PHYS_WIN"] = PHYS_WIN
    sym["PHYS_LEVEL"] = PHYS_LEVEL
    sym["PHYS_SCRA"], sym["PHYS_SCRB"] = PHYS_SCR
    sym["NSHARED"] = npal.NSHARED
    if at > LEVEL_SIZE:
        raise SystemExit("nbake: the level's tables are %d bytes, more than %d" % (at, LEVEL_SIZE))
    if len(limg) > WIN_SIZE:
        raise SystemExit("nbake: the draw lists are %d bytes, more than %d" % (len(limg), WIN_SIZE))
    if pofs + len(pimg) > WIN_SIZE:
        raise SystemExit("nbake: the piece runs are %d bytes from %d, more than the window" % (len(pimg), pofs))
    if os.environ.get("NBAKE_SIZES"):
        print("nbake: level %d: lists %d bytes (items' %d), piece runs %d, window %d of %d" % (
            lv.n, len(limg), item_bytes, len(pimg), len(limg) + len(pimg), WIN_MAX * PAGE), flush=True)
    return bytes(img), win, sym, len(plists)


def nslots_step_base():
    import nslots
    return [v & 0xFF for v in nslots.tables().step_base[:32]]


def start_cell(lv: Level):
    """where the party starts on the level: level 1 where a new game starts; the others (until the stairs'
    scripts, N6) a cell in the middle of the level's floor, facing north"""
    if lv.n == 1:
        return 490, 0          # ResetMapScreen: a new game starts at cell 0x1EA facing north (whitepaper 5.3.4)
    cells = sample_cells(lv, 48)
    return cells[len(cells) // 2], 0


def win_pages(win: bytes) -> int:
    return (len(win) + PAGE - 1) // PAGE


NPICS = 51                   # the floor items' picture indexes: ITEML1's 14 rows (0 to 13), ITEMS1's 23 (15 to 37); (step
#                              N5h) THROWN's 12 rows (38 to 49, nslots.THROWN) and the flames (50, nslots.FLAMES)
I_LISTS_SIZE = 3072          # the cells' item lists the rules write in the window (step N5b6; src/rules/floor.c)


def item_blobs(items, view):
    """each of the floor pictures as the card carries it (step N5b6): its four sprites one after the other, in
    the level's dither (Sprites' format: the width in bytes and the height, then the lines); with each sprite's
    offset in the blob and its width in bytes and height. A picture index with no picture (15, between the two
    sheets) is an empty blob"""
    sp = Sprites(view)
    out = []
    for p in range(NPICS):
        if p not in items.pictures:
            out.append((b"", [0] * 4, [(0, 0)] * 4))
            continue
        blob, offs, dims = b"", [], []
        for sh in items.pictures[p]:
            b = sp.data[sp.sprite(sh, False, 0)][0]
            offs.append(len(blob))
            dims.append((b[0], b[1]))
            blob += b
        out.append((blob, offs, dims))
    return out


def pack_blocks(blocks: list[bytes], level: bytes, win: bytes, sprites=None):
    """a level's pack as 8 KB blocks and the physical block each goes to: the native blocks, the sprites'
    pages after them, the tables, the window"""
    out = []
    data = b"".join(blocks)
    for k in range(0, len(data), PAGE):
        out.append(data[k:k + PAGE].ljust(PAGE, b"\0"))
    for pg in (sprites.pages if sprites and sprites.data else ()):
        out.append(bytes(pg).ljust(PAGE, b"\0"))
    nwin = win_pages(win)
    if nwin > WIN_MAX:
        raise SystemExit("nbake: the window is %d blocks, more than %d" % (nwin, WIN_MAX))
    room = len(FREE_PAGES) - nwin           # the window's blocks are the last of FREE_PAGES
    if len(out) > room:
        raise SystemExit("nbake: the blocks need %d pages, more than %d" % (len(out), room))
    phys = FREE_PAGES[:len(out)]
    if SND_PAGE in phys and any(out[phys.index(SND_PAGE)][SND_ROOM:]):
        raise SystemExit("nbake: the blocks fill page %02X past $%04X, the sound player's (step N8a)" % (SND_PAGE, SND_ROOM))
    for k in range(2):
        out.append(level[k * PAGE:(k + 1) * PAGE])
        phys.append(PHYS_LEVEL + k)
    for k in range(nwin):
        out.append(win[k * PAGE:(k + 1) * PAGE].ljust(PAGE, b"\0"))
        phys.append(PHYS_WIN + k)
    return out, phys


def image(out, phys) -> bytes:
    """boot1's format (src/boot/boot1.asm), and the engine's for a level pack (src/kern/n1.asm,
    loadlvl): a header sector (the count, each block's physical block), then 16 sectors a block"""
    hdr = bytes([len(phys)] + phys).ljust(512, b"\0")
    return hdr + b"".join(out)


class Baked:
    """a level as the baker makes it: palettes, native blocks, the walls' tables, the slots' sprites and
    draw lists, the play screen; and the two renderings the proofs compare"""

    def __init__(self, n: int, play: bytes | None = None):
        self.lv = lv = Level(n)
        play = play or playfield_page()
        self.top, self.bottom, self.view = choose_bands(lv, play)
        self.nat = Native(self.view)
        self.bg, self.pieces = bake_tables(lv, self.nat)
        self.decor = bake_decor(lv, self.view)
        self.screen = npal.convert_play(play, lv.cols, self.top, self.bottom, self.view)
        self.cell, self.dir = start_cell(lv)
        self.nat_pages = (len(self.nat.data) + BLOCKS_PER_PAGE - 1) // BLOCKS_PER_PAGE
        # (step N8a) the sound's player sits at the top of SND_PAGE: the sprites' page that falls there holds less
        self.decor.sp.place(cap={FREE_PAGES.index(SND_PAGE) - self.nat_pages: SND_ROOM})

    def image(self):
        level, pimg, sym, nlists = level_image(self.lv, self.bg, self.pieces, self.cell, self.dir, self.top,
                                               self.bottom, self.decor, self.nat_pages, self.view)
        return level, pimg, sym, nlists

    def pack(self):
        """the pack's blocks and their physical blocks; and (self.tail) the floor pictures' blobs that follow the
        blocks in the pack, each from a sector of its own, whose places I_PSRC in the window gets here"""
        level, pimg, sym, _ = self.image()
        out, phys = pack_blocks(self.nat.data, level, pimg, self.decor.sp)
        tail = bytearray()
        first = 1 + 16 * len(out)
        nwin = sum(1 for b in phys if PHYS_WIN <= b < PHYS_WIN + WIN_MAX)
        src = bytearray(3 * NPICS)
        for p, (blob, _, _) in enumerate(item_blobs(self.decor.items, self.view)):
            n = (len(blob) + 511) // 512
            struct.pack_into(">HB", src, 3 * p, first + len(tail) // 512, n)
            tail += blob.ljust(512 * n, b"\0")
        if len(tail) // 512 > 0xFFFF - first:
            raise SystemExit("nbake: the floor pictures' sectors do not fit a word")
        o = sym["I_PSRC"] - WIN_BASE
        if o % PAGE + len(src) > PAGE:
            raise SystemExit("nbake: I_PSRC crosses a page of the window")
        page = bytearray(out[len(out) - nwin + o // PAGE])
        page[o % PAGE:o % PAGE + len(src)] = src
        out[len(out) - nwin + o // PAGE] = bytes(page)
        self.tail = bytes(tail)
        return out, phys, sym

    def item_sprite(self, p: int, k: int) -> bytes:
        """picture p's sprite at size k as the CoCo draws it: from the level's pages, or (step N5b6) as its blob on
        the card, which the program loads into its cache (the same bytes)"""
        if p in self.decor.pics:
            return self.decor.sp.data[self.decor.pics[p][k]][0]
        if not hasattr(self, "_isp"):
            self._isp = Sprites(self.view)
        return self._isp.data[self._isp.sprite(self.decor.items.pictures[p][k], False, 0)][0]

    def native_gime(self, cell: int, d: int, start: int = 0, blank: bool = False) -> bytes:
        """the view as the CoCo draws it: the native map's blocks, then each slot's draw lists in draw
        order, clipped to the slot's span; (step N5h) from place `start` of the draw order, on a view of 0s with
        `blank` (a burst's mask: src/rules/rcom.asm k_mask)"""
        import nslots
        lv, t, dc = self.lv, nslots.tables(), self.decor
        if blank:
            g = bytearray(88 * 120)
        else:
            g = bytearray(native_view_gime(self.nat, native_map(lv, self.bg, self.pieces, cell, d)))
        sp, items, pics, mons, msp = dc.sp, dc.items, dc.pics, dc.mons, dc.msp
        floor = getattr(self, "floor", None) or items      # the rules' floor (step N5b6: nslots.Floor), else baked
        cells = nslots.view_cells(cell, d)
        sides = {"front": (d + 2) & 3, "right": (d + 1) & 3, "left": (d + 3) & 3}
        for slot in t.draw_order[start:]:
            left, right = nslots.span(lv, cells, sides["front"], slot)
            if right < left:
                continue
            for fi, side in enumerate((t.faces[2 * slot + 1], t.faces[2 * slot], "front")):
                if side is None:
                    continue
                k = dc.dk.get(lv.side(cells[slot], sides[side]))
                if fi == 2 and cells[slot] in floor.cells:
                    for sh, x, y, c, f in nslots.item_draws(lv, floor, cells, d, slot, (left, right),
                                                            lambda s_: nslots.span(lv, cells, sides["front"], s_)):
                        p = t.pic_index[floor.recs[f][0]]
                        blit_sprite(g, self.item_sprite(p, floor.pictures[p].index(sh)), x & -2, y,
                                    (c[0], c[1], 0, 120))
                if fi < 2 or slot < 15:
                    for n, x, y, clip, mirror in dc.lists.get((slot, fi, k), ()):
                        blit_sprite(g, sp.data[n][0], x, y, (max(clip[0], left), min(clip[1], right), clip[2], clip[3]),
                                    mirror)
                if fi == 2 and slot < 15 and mons.count(cells[slot]) & 7:
                    for sh, x, y, fl in nslots.monster_draws(lv, mons, cells, d, slot):
                        n = msp[next(key for key in msp if mons.shape(key[0] * 0x12 + key[1], key[2]) is sh
                                      and key[3] == fl)]
                        blit_sprite(g, sp.data[n][0], x & -2, y, (left, right, 0, 120), fl)
            for p, k, x, y, fl in nslots.flight_draws(lv, getattr(self, "flights", ()), floor, cells, d, slot):
                blit_sprite(g, self.item_sprite(p, k), x & -2, y, (0, 22, 0, 120), fl)   # (step N5h) the flights
        return bytes(g)

    def model_gime(self, cell: int, d: int) -> bytes:
        """the decomp's view (the walls, then DrawViewSlots' decorations) through the level's dither"""
        import nslots
        v = model_view(self.lv, model_map(self.lv, cell, d))
        flip = [0] * (176 * 120)
        dc = self.decor
        nslots.model_slots(self.lv, dc.dec, cell, d, v, doors=dc.doors, items=dc.items, flip=flip, mons=dc.mons)
        return model_view_gime(self.view, v, flip)


# (step N7c2) the event panels' NPC pictures (src/EOV5.C DrawCharPortrait, ovl5:00A1): each panel mode's cells of the
# OUTTAKE sheet (gOuttakeCellRects, ds:7B2B: column, line, columns, lines), each drawn at (x, y) less its height and half
# its width (DrawSheetCell ovl5:0000), clipped to the view (region 5); picture 2 + 6 + n is mode 2's with the pool's
# character n chosen (ResurrectPicker): cell 3 to the left, the character's two cells beside it (the function's three
# tables, ds:7B77, 7B7D, 7B83: six entries, the pool's first six; QUIRK ovl5:00A1, a later one reads past them, and none
# of the dungeon's bones are theirs). Each picture in the level the scripts open it on
NPC_MODES = ((4, ((2, 0x58, 0x68),)), (5, ((0, 0x58, 0x68),)), (5, ((3, 0x58, 0x68),)), (7, ((7, 0x58, 0x68),)),
             (10, ((6, 0x58, 0x68),)), (12, ((0x12, 0x58, 0x58),)), (6, ((0x11, 0x58, 0x68),)),
             (10, ((4, 0x58, 0x68),)))


def npc_pictures():
    """the pictures: (level, [(cell, x, y)]), modes 0 to 7 then mode 2 with each of the pool's first six"""
    import nslots
    dg = nslots.dg()
    a, b, yoff = dg[0x7B77:0x7B7D], dg[0x7B7D:0x7B83], dg[0x7B83:0x7B89]
    return list(NPC_MODES) + [(5, ((3, 0x3C, 0x68), (a[n], 0x74, 0x68), (b[n], 0x74, yoff[n]))) for n in range(6)]


def npc_rows(cells, view) -> bytes:
    """a picture as the panels draw it (src/rules/pblit.asm): for each line with anything drawn its line, its first
    byte (of 160) and the count of bytes, then (mask, pixels) pairs in the level's dither; a line of FFh ends it"""
    import nslots
    dg = nslots.dg()
    rects = dg[0x7B2B:0x7B2B + 76]
    page, _ = wwfmt.unpack(nslots.find("OUTTAKE.CPS", Level(1)))
    canvas = [None] * (176 * 120)
    for cell, x, y in cells:
        cx, cy, cw, ch = rects[4 * cell:4 * cell + 4]
        sh = nslots.Shape(page, cx, cy, cw, ch)
        x0, y0 = x - cw * 4, y - ch
        for r in range(sh.h):
            for c in range(sh.w):
                v = sh.px[r * sh.w + c]
                if v is not None and 0 <= x0 + c < 176 and 0 <= y0 + r < 120:
                    canvas[(y0 + r) * 176 + x0 + c] = v
    out = bytearray()
    for y in range(120):
        pairs = []
        for k in range(88):
            v = m = 0
            for h, x in ((4, 2 * k), (0, 2 * k + 1)):
                i = canvas[y * 176 + x]
                if i is None:
                    m |= 15 << h
                else:
                    v |= view[(y & 1) * 2 + (x & 1)][i] << h
            pairs.append((m, v))
        drawn = [k for k, (m, _) in enumerate(pairs) if m != 0xFF]
        if drawn:
            out += bytes([y, drawn[0], drawn[-1] - drawn[0] + 1])
            for m, v in pairs[drawn[0]:drawn[-1] + 1]:
                out += bytes([m, v])
    return bytes(out + b"\xFF")


# (step N7c3) PARTY.BIN, the card's sixteenth file: for each of the six places, the play screen under its block (64 by 50
# at x 184 or 256, lines 2, 54 or 106: src/kern/ui.asm umember), as the baked screen has it (PLAYFLD in the interface's
# solid colours there, the same on every level), 32 bytes a line, four sectors a place; then from sector 24 every face a
# member can have in the portraits' shape format (tools/nui.py shape_bytes), three sectors each: OUTTAKE's nine (row
# A0h: portraitIndex -1 to -9, AddPartyMember ovl5:070E) then CHARGENA's sixty (portraitIndex 0 to 59: column
# (i % 10) * 4, line (i / 10) * 32, LoadGame ovl3:15B9)
BLOCK_X, BLOCK_Y = (184, 256), (2, 54, 106)
N_FACES_OUT, N_FACES_GEN = 9, 60


def party_bin(screen: bytes, lv) -> bytes:
    import nui
    out = bytearray()
    for who in range(6):
        x, y = BLOCK_X[who & 1], BLOCK_Y[who >> 1]
        rows = b"".join(screen[(y + r) * 160 + x // 2:(y + r) * 160 + x // 2 + 32] for r in range(50))
        out += rows.ljust(4 * 512, b"\0")
    sheets = (nui.picture("OUTTAKE", lv), nui.picture("CHARGENA", lv))
    faces = [nui.RleShape(sheets[0], k * 4, 0xA0, 4, 0x20) for k in range(N_FACES_OUT)]
    faces += [nui.RleShape(sheets[1], (p % 10) * 4, (p // 10) * 32, 4, 0x20) for p in range(N_FACES_GEN)]
    for f in faces:
        out += nui.shape_bytes(f).ljust(3 * 512, b"\0")
    return bytes(out)


# (step N7c4) the portals' animation (src/EOV5.C TileAnimation, ovl5:1204) on each level whose scripts open it (CallOverlayOp
# 8, then LOAD LEVEL): its 26 pictures in the level's dither, as panels.c portal draws them: PORTALA's five blocks (column
# 0Fh, line 12h n, 0Fh by 12h, at (1Ch, 9)), five strips (column 3n, line 0, 3 by 4Bh, at (22h, 1Ch)), five more (line
# 50h, at (78h, 1Ch)) and the frame's first state (column 1Eh, 8 by 4Dh, at (38h, 1Bh)), masked; PORTALB's ten frames
# (column (n % 5) * 8, line (n / 5) * 4Dh, 8 by 4Dh, CopyRegion to (38h, 1Bh)), opaque
PORTAL_LEVELS = (2, 4, 5, 6, 7, 8, 9, 10, 11, 12)


def picture_rows(items, view, opaque=False) -> bytes:
    """pictures as panels.c draws them (pblit.asm): for each line with anything drawn its line, its first byte and the
    count of bytes, then (mask, pixels) pairs in the level's dither; opaque, the count with 80h and the pixels alone; a
    line of FFh ends it. items: (pixels or None, width, height, x, y), drawn in turn, clipped to the view"""
    canvas = [None] * (176 * 120)
    for px, w, h, x0, y0 in items:
        for r in range(h):
            for c in range(w):
                v = px[r * w + c]
                if v is not None and 0 <= x0 + c < 176 and 0 <= y0 + r < 120:
                    canvas[(y0 + r) * 176 + x0 + c] = v
    out = bytearray()
    for y in range(120):
        pairs = []
        for k in range(88):
            v = m = 0
            for h, x in ((4, 2 * k), (0, 2 * k + 1)):
                i = canvas[y * 176 + x]
                if i is None:
                    m |= 15 << h
                else:
                    v |= view[(y & 1) * 2 + (x & 1)][i] << h
            pairs.append((m, v))
        drawn = [k for k, (m, _) in enumerate(pairs) if m != 0xFF]
        if not drawn:
            continue
        run = pairs[drawn[0]:drawn[-1] + 1]
        if opaque:
            if any(m for m, _ in run):
                raise SystemExit("nbake: an opaque picture's line %d has a hole" % y)
            out += bytes([y, drawn[0], 0x80 | len(run)]) + bytes(v for _, v in run)
        else:
            out += bytes([y, drawn[0], len(run)])
            for m, v in run:
                out += bytes([m, v])
    return bytes(out + b"\xFF")


def portal_block(view) -> bytes:
    """a level's portal pictures: a sector of 26 words, each picture's first sector (from the block's), then the
    pictures, each from a sector of its own: the blocks 0 to 4, the first strips, the second, the frame's first state,
    the ten frames"""
    import nslots
    a, _ = wwfmt.unpack(nslots.find("PORTALA.CPS", Level(1)))
    b, _ = wwfmt.unpack(nslots.find("PORTALB.CPS", Level(1)))

    def shape(page, col, y, cols, rows, x0, y0):
        sh = nslots.Shape(page, col, y, cols, rows)
        return (sh.px, sh.w, sh.h, x0, y0)

    pics = [picture_rows([shape(a, 0x0F, k * 0x12, 0x0F, 0x12, 0x1C, 9)], view) for k in range(5)]
    pics += [picture_rows([shape(a, k * 3, 0, 3, 0x4B, 0x22, 0x1C)], view) for k in range(5)]
    pics += [picture_rows([shape(a, k * 3, 0x50, 3, 0x4B, 0x78, 0x1C)], view) for k in range(5)]
    pics.append(picture_rows([shape(a, 0x1E, 0, 8, 0x4D, 0x38, 0x1B)], view))
    for k in range(10):
        col, y = (k % 5) * 8, (k // 5) * 0x4D
        px = [b[(y + r) * 320 + col * 8 + c] for r in range(0x4D) for c in range(64)]
        pics.append(picture_rows([(px, 64, 0x4D, 0x38, 0x1B)], view, opaque=True))
    head = bytearray(512)                      # (each picture from a sector of its own: its sector, a word)
    body = bytearray()
    for k, p in enumerate(pics):
        struct.pack_into("<H", head, 2 * k, 1 + len(body) // 512)
        body += p.ljust((len(p) + 511) // 512 * 512, b"\0")
    return bytes(head + body)


# (step N7c4b) the ending (src/EOV5.C EndingAnimation, ovl5:17C8: CallOverlayOp 9, on level 12) in level 12's dither,
# as src/rules/ending.c draws it: XDEATH1's six frames (column (n % 3) * 0Dh, line (n / 3) * 58h, 0Dh by 58h, CopyRegion
# to (4, 0Ah) in columns), opaque; XDEATH2's four (column (n % 2) * 0Eh, line (n / 2) * 58h, 0Eh by 58h:
# GetSpriteCellRle's, colour 0 not drawn) at (20h, 0Ah), each over the screen as it is; then the slide's nineteen steps:
# XDEATH3's cell (column 16h, line 0, 10h by 5Fh) at (18h, n * 5 - 5Ah), region 5 from line 8 (gRegions[5].top), over
# the view the frames left (gSaveRectFromPage, gRestoreRectToPage): each line it covers, or covered the step before, put
# back from the hidden screen (pblit.asm r_restore_row) where the cell is not wholly drawn, then the cell's bytes
ENDING_LEVEL = 12
SLIDE_X, SLIDE_TOP, SLIDE_STEPS = 0x18, 8, 0x13


def slide_rows(cell, y0, prev) -> bytes:
    """a slide step's lines: for each line the cell covers (from y0, clipped to lines SLIDE_TOP to 119) or covered the
    step before (prev: those lines), the bytes not wholly the cell's put back (line with 80h, first byte, count), then
    its wholly drawn bytes (opaque) and its others (masked) in the level's dither"""
    view, (px, w, h) = cell
    out = bytearray()
    lines = [y for y in range(max(y0, SLIDE_TOP), min(y0 + h, 120))]
    b0 = SLIDE_X // 2
    for y in sorted(set(prev) - set(lines)):
        out += bytes([0x80 | y, b0, w // 2])
    for y in lines:
        r = y - y0
        kinds = []
        for k in range(w // 2):
            a, b = px[r * w + 2 * k], px[r * w + 2 * k + 1]
            kinds.append("O" if a is not None and b is not None else "T" if a is None and b is None else "M")

        def runs(want):
            k = 0
            while k < len(kinds):
                if kinds[k] in want:
                    j = k
                    while j < len(kinds) and kinds[j] in want:
                        j += 1
                    yield k, j
                    k = j
                else:
                    k += 1
        for k, j in runs("MT"):
            out += bytes([0x80 | y, b0 + k, j - k])
        for want, opaque in (("O", True), ("M", False)):
            for k, j in runs(want):
                body = bytearray()
                for q in range(k, j):
                    v = m = 0
                    for hh, c in ((4, 2 * q), (0, 2 * q + 1)):
                        i = px[r * w + c]
                        x = SLIDE_X + c
                        if i is None:
                            m |= 15 << hh
                        else:
                            v |= view[(y & 1) * 2 + (x & 1)][i] << hh
                    body += bytes([v]) if opaque else bytes([m, v])
                out += bytes([y, b0 + k, (0x80 if opaque else 0) | (j - k)]) + body
    return bytes(out + b"\xFF"), lines


def ending_block(view) -> bytes:
    """the ending's pictures: a sector of 29 words, each picture's first sector (from the block's), then the pictures,
    each from a sector of its own: the six frames, the four sprites, the slide's nineteen steps"""
    import nslots
    import nui
    pages = [wwfmt.unpack(nslots.find("XDEATH%d.CPS" % k, Level(ENDING_LEVEL)))[0] for k in (1, 2, 3)]
    pics = []
    for k in range(6):
        col, y = (k % 3) * 0x0D, (k // 3) * 0x58
        px = [pages[0][(y + r) * 320 + col * 8 + c] for r in range(0x58) for c in range(0x0D * 8)]
        pics.append(picture_rows([(px, 0x0D * 8, 0x58, 4 * 8, 0x0A)], view, opaque=True))
    for k in range(4):
        sh = nui.RleShape(pages[1], (k % 2) * 0x0E, (k // 2) * 0x58, 0x0E, 0x58)
        pics.append(picture_rows([(sh.px, sh.w, sh.h, 0x20, 0x0A)], view))
    sh = nui.RleShape(pages[2], 0x16, 0, 0x10, 0x5F)
    prev = []
    for k in range(SLIDE_STEPS):
        rows, prev = slide_rows((view, (sh.px, sh.w, sh.h)), k * 5 - 0x5A, prev)
        pics.append(rows)
    head = bytearray(512)
    body = bytearray()
    for k, p in enumerate(pics):
        struct.pack_into("<H", head, 2 * k, 1 + len(body) // 512)
        body += p.ljust((len(p) + 511) // 512 * 512, b"\0")
    return bytes(head + body)


def bake_level(n: int):
    """level n's pack (image()) and its symbols; a stop is returned as its message (a SystemExit in a pool's
    worker would hang the pool)"""
    try:
        b = Baked(n)
        out, phys, sym = b.pack()
        npcs = {k: npc_rows(cells, b.view) for k, (lvn, cells) in enumerate(npc_pictures()) if lvn == n}
        if n in PORTAL_LEVELS:
            npcs["portal"] = portal_block(b.view)
        if n == ENDING_LEVEL:
            npcs["ending"] = ending_block(b.view)
    except SystemExit as e:
        return None, str(e), None
    return image(out, phys) + b.tail, sym, npcs


def sound_head(path: Path) -> bytes:
    """(step N8a) SOUND.BIN's bytes from SND_ROOM to SND_READ in the page (src/kern/sndp.asm, at $6000 + SND_ROOM)"""
    b = path.read_bytes()
    i, img = 0, bytearray(PAGE)
    while b[i] == 0:
        n, at = int.from_bytes(b[i + 1:i + 3], "big"), int.from_bytes(b[i + 3:i + 5], "big")
        img[at - 0x6000:at - 0x6000 + n] = b[i + 5:i + 5 + n]
        i += 5 + n
    return bytes(img[SND_ROOM:SND_READ])


def cmd_levels(a) -> int:
    """LEVELS.PAK: an index sector (for level n, at byte 2n, the sector its pack starts at, big-endian,
    from the file's first), then the twelve packs; every level's symbols must be level 1's (the engine
    is assembled with one level.inc)"""
    from multiprocessing import Pool
    with Pool() as pool:
        res = pool.map(bake_level, range(1, 13))
    for pack, sym, _ in res:
        if pack is None:
            raise SystemExit(sym)
    # (step N7c2) NPCS.BIN, beside it: a word a picture (its rows' offset in the file), then each picture's rows
    npcs = {k: v for _, _, d in res for k, v in d.items() if k not in ("portal", "ending")}
    # (step N7c4) the portals: a sector of each level's first sector (a word, at 2n, from that sector; 0 none) and from byte
    # 64 gPortalAnimScript, TileAnimation's pairs; then each portal level's block (portal_block) from a sector of its own
    phead, pbody = bytearray(512), bytearray()
    import nslots
    phead[64:64 + 126] = nslots.dg()[0x7C32:0x7C32 + 126]       # gPortalAnimScript (ds:7C32), from byte 64
    for n, (_, _, d) in enumerate(res, 1):
        if "portal" in d:
            struct.pack_into("<H", phead, 2 * n, 1 + len(pbody) // 512)
            pbody += d["portal"].ljust((len(d["portal"]) + 511) // 512 * 512, b"\0")
    n_pics = len(npc_pictures())
    blob = bytearray(2 * n_pics + 4)
    for k in range(n_pics):
        struct.pack_into("<H", blob, 2 * k, len(blob))
        blob += npcs[k]
    if len(blob) > 0xFFFF:
        raise SystemExit("nbake: NPCS.BIN is %d bytes, more than a word reaches" % len(blob))
    # (the card's directory holds sixteen files: the portals follow the NPCs' pictures, from the sector the header's
    # last word names; a level's first sector is counted from there)
    first = (len(blob) + 511) // 512
    struct.pack_into("<H", blob, 2 * n_pics, first)
    # (step N7c4b) then the ending's block (ending_block), from the sector the header's word after that names
    ending = next(d["ending"] for _, _, d in res if "ending" in d)
    struct.pack_into("<H", blob, 2 * n_pics + 2, first + (len(phead) + len(pbody)) // 512)
    (Path(a.out).parent / "NPCS.BIN").write_bytes(bytes(blob).ljust(first * 512, b"\0") + bytes(phead + pbody) + ending)
    print("nbake: the ending's pictures, %d KB, in NPCS.BIN from sector %d"
          % (len(ending) // 1024, first + (len(phead) + len(pbody)) // 512))
    print("nbake: the portals' pictures, %d levels, %d KB, in NPCS.BIN from sector %d"
          % (sum(1 for _, _, d in res if "portal" in d), len(pbody) // 1024, first))
    index, body = bytearray(512), bytearray()
    snd = sound_head(Path(a.out).parent / "SOUND.BIN")
    for n, (pack, sym, _) in enumerate(res, 1):
        if sym != res[0][1]:
            raise SystemExit("nbake: level %d's tables are not where level 1's are" % n)
        if SND_PAGE in pack[1:1 + pack[0]]:     # (step N8a) the player's first bytes in the sector loadlvl reads
            o = 512 + pack[1:1 + pack[0]].index(SND_PAGE) * PAGE
            pack = pack[:o + SND_ROOM] + snd + pack[o + SND_READ:]
        struct.pack_into(">H", index, 2 * n, 1 + len(body) // 512)
        body += pack
    Path(a.out).write_bytes(bytes(index) + bytes(body))
    print("nbake: LEVELS.PAK, 12 levels, %d KB (%s)" % ((512 + len(body)) // 1024,
          ", ".join("%d: %d KB" % (n, len(p) // 1024) for n, (p, _, _) in enumerate(res, 1))))
    print("nbake: NPCS.BIN, %d pictures, %d bytes before the portals" % (n_pics, len(blob)))
    return 0


def cmd_level(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    b = Baked(a.n)
    lv = b.lv
    if npal.check_guard(b.screen):
        raise SystemExit("nbake: the guard lines use colours other than the shared ones")
    level, pimg, sym, nlists = b.image()
    blocks, phys = [], []           # the screens and the interface: the program reads level 1 from LEVELS.PAK
    scr = b.screen.ljust(4 * PAGE, b"\0")
    for base in PHYS_SCR:
        for k in range(4):
            blocks.append(scr[k * PAGE:(k + 1) * PAGE])
            phys.append(base + k)
    import nui
    # (no party: an empty save. The faces' storages hold none until the rules read them from the card)
    ui, usym = nui.ui_bake(lv, bytes(0x10000), b.top, b.bottom, b.view, playfield_page(),
                           b.screen)
    for k, pg in ui:
        blocks.append(pg)
        phys.append(k)
    for k in START_RULES + [SND_PAGE]:   # the rules' banks and (step N8a) the sound's player's, empty: tools/bank.py
        blocks.append(bytes(PAGE))       # writes them (tools/nrules.py map; src/kern/sndp.asm)
        phys.append(k)
    (out / "START.IMG").write_bytes(image(blocks, phys))
    (out / "PARTY.BIN").write_bytes(party_bin(b.screen, lv))      # (step N7c3)
    with open(out / "ui.inc", "w") as f:
        f.write("* the interface's symbols, from tools/nui.py ui_bake (do not edit)\n")
        for k, v in usym.items():
            f.write("%-15s EQU     $%04X\n" % (k, v & 0xFFFF))
    (out / "level.bin").write_bytes(level)
    (out / "screen.bin").write_bytes(b.screen)
    with open(out / "level.inc", "w") as f:
        f.write("* level %d's symbols, from tools/nbake.py (do not edit)\n" % lv.n)
        for k, v in sym.items():
            f.write("%-15s EQU     $%04X\n" % (k, v & 0xFFFF))
    stats = {"level": lv.n, "wall_set": lv.vset, "vcn_blocks": lv.nblocks, "native_blocks": len(b.nat.data),
             "native_bytes": 32 * len(b.nat.data), "pages": b.nat_pages,
             "sprites": len(b.decor.sp.data), "sprite_pages": len(b.decor.sp.pages), "draw_lists": len(b.decor.lists),
             "piece_lists": nlists, "window_bytes": len(pimg), "window_pages": win_pages(pimg), "level_bytes": sym["L_END"] - LEVEL_BASE,
             "pack_pages": len(b.pack()[1]), "item_pictures": len(b.decor.pics),
             "palette_top": [hex(v) for v in b.top], "palette_bottom": [hex(v) for v in b.bottom]}
    (out / "stats.json").write_text(json.dumps(stats, indent=1) + "\n")
    print(json.dumps(stats))
    if a.png:
        shot = bytearray(b.screen)
        g = b.native_gime(b.cell, b.dir)
        for y in range(120):
            shot[y * 160:y * 160 + 88] = g[y * 88:(y + 1) * 88]
        npal.gime_png(bytes(shot), b.top, b.bottom, out / "start.png")
    return 0


def _check_part(args):
    n, part = args
    b = Baked(n)
    bad = []
    for cell in range(part, 1024, 8):
        for d in range(4):
            if b.native_gime(cell, d) != b.model_gime(cell, d):
                bad.append((cell, d))
    return bad, len(b.nat.data), len(b.decor.sp.data)


def cmd_check(a) -> int:
    """every cell and facing of the level: the native view (walls, then the slots' sprites) against the
    model's (walls, decorations, doors, items, monsters), through the dither, pixel for pixel"""
    from multiprocessing import Pool
    with Pool(8) as pool:
        res = pool.map(_check_part, [(a.n, k) for k in range(8)])
    bad = sorted(x for r in res for x in r[0])
    for cell, d in bad[:5]:
        print("nbake check: cell %d facing %d: the native view differs from the model" % (cell, d))
    print("nbake check: level %d, %d views (1,024 cells by 4 facings, walls and decorations): %d differ; "
          "%d native blocks, %d sprites" % (a.n, 4096, len(bad), res[0][1], res[0][2]))
    return 1 if bad else 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("level")
    s.add_argument("n", type=int)
    s.add_argument("out")
    s.add_argument("--png", action="store_true")
    s = sub.add_parser("check")
    s.add_argument("n", type=int)
    s = sub.add_parser("levels")
    s.add_argument("out")
    a = p.parse_args(argv[1:])
    return {"level": cmd_level, "check": cmd_check, "levels": cmd_levels}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
