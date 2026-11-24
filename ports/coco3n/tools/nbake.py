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
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools" / "re"))
sys.path.insert(0, str(REPO / "ports" / "coco3" / "tools"))
import wwfmt  # noqa: E402
import palset  # noqa: E402
from gime import gime_rgb, vga_rgb  # noqa: E402
sys.path.insert(0, str(HERE))
import npal  # noqa: E402

EOB = str(REPO / "eob")

# ---- the decomp's tables (src/D07C8.C), as the program's data image has them
WALL_VMP_SET = [0, 1, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 5] + [0] * 45   # ds:1879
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
                kind, vset, _rec, _hnd, flags = self.inf[p:p + 5]
                self.vmp_set[kind] = vset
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


class Overlays:
    """overlay blocks (step N2): what DrawViewSlots draws over an 8 by 8 block of the walls, as the GIME
    shows it, with a mask: 32 bytes of pixels (0 where the screen shows through), then 32 of mask (F
    where the screen shows through, 0 where the overlay is drawn); each stored once"""

    def __init__(self, view_tables):
        self.view = view_tables
        self.index = {}
        self.data = []

    def block(self, px) -> int:
        b = bytearray(64)
        for r in range(8):
            for k in range(4):
                v = m = 0
                for h, c in ((4, 2 * k), (0, 2 * k + 1)):
                    i = px[r * 8 + c]
                    if i is None:
                        m |= 15 << h
                    else:
                        v |= self.view[(r & 1) * 2 + (c & 1)][i] << h
                b[r * 4 + k], b[32 + r * 4 + k] = v, m
        g = bytes(b)
        if g not in self.index:
            self.index[g] = len(self.data)
            self.data.append(g)
        return self.index[g]


def apply_overlay(gime88: bytearray, ov: bytes, pos: int):
    """an overlay block onto a view in the GIME's form (88 bytes a line), at map position pos"""
    by, bx = divmod(pos, 22)
    for r in range(8):
        for k in range(4):
            o = (by * 8 + r) * 88 + bx * 4 + k
            gime88[o] = (gime88[o] & ov[32 + r * 4 + k]) | ov[r * 4 + k]


class Sprites:
    """masked sprites (steps N2c, N3): a shape as the GIME shows it at a line parity, mirrored or not: a
    header of its width in bytes and its height, then each line as its first byte with anything drawn, the
    count of bytes to its last, and those bytes as pairs (mask, pixels); a line with nothing drawn is 0, 0.
    Each stored once, never across an 8 KB page"""

    def __init__(self, view_tables):
        self.view = view_tables
        self.index = {}
        self.data = []          # (bytes, page, offset)
        self.pages = [bytearray()]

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
        if len(self.pages[-1]) + len(b) > PAGE:
            self.pages.append(bytearray())
        self.data.append((bytes(b), len(self.pages) - 1, len(self.pages[-1])))
        self.pages[-1] += b
        self.index[key] = len(self.data) - 1
        return self.index[key]


def blit_sprite(g: bytearray, spr: bytes, x: int, y: int, clip):
    """the program's sprite draw (src/kern/n1.asm spr) on a view in the GIME's form: the sprite at pixel x
    (even), line y, inside columns [clip[0], clip[1]) (of 8 pixels) and lines [clip[2], clip[3])"""
    wb, h = spr[0], spr[1]
    xb = x >> 1
    ca, cb = max(clip[0] * 4, xb), min(clip[1] * 4, xb + wb)
    ra, rb = max(clip[2], y, 0), min(clip[3], y + h, 120)
    if cb <= ca or rb <= ra:
        return
    lo, hi = ca - xb, cb - xb             # the clip's columns, in the sprite's bytes
    p = 2
    for r in range(y, rb):
        left, n = spr[p], spr[p + 1]
        if r >= ra:
            c0, c1 = max(left, lo), min(left + n, hi)
            src = p + 2 + (c0 - left) * 2
            for c in range(c0, c1):
                o = r * 88 + xb + c
                g[o] = (g[o] & spr[src]) | spr[src + 1]
                src += 2
        p += 2 + 2 * n


def bake_decor(lv: Level, view_tables):
    """what DrawViewSlots draws over the walls (tools/nslots.py) as overlay lists: for each slot, face
    (0 the slot's first decorated face, B; 1 its second, A; 2 its door) and wall type, the (map position,
    overlay block) pairs of the blocks the decorations' chain or the door's leaf draw on, as
    DrawSlotDecorations and DrawSlotDoor draw them over the whole view with their own clips; the
    program keeps those whose column is in the slot's span (ComputeViewSpan), which is in whole blocks.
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
    ov = Overlays(view_tables)
    sp = Sprites(view_tables)
    lists = {}

    def bake(key, draws):
        cv = [None] * (176 * 120)
        for d in draws:
            nslots.draw_shape(cv, d[0], d[1], d[2], d[4] if len(d) > 4 else (0, 22), d[3])
        ent = []
        for pos in range(330):
            by, bx = divmod(pos, 22)
            px = [cv[(by * 8 + r) * 176 + bx * 8 + c] for r in range(8) for c in range(8)]
            if any(v is not None for v in px):
                ent.append((pos, ov.block(px)))
        if ent:
            lists[key] = ent

    for slot in range(18):
        for fi, face in enumerate((2 * slot + 1, 2 * slot)):
            if t.faces[face] is None:
                continue
            for k in deco:
                draws = nslots.face_draws(lv, dec, k, slot, face, 0)
                if draws:
                    bake((slot, fi, dk[k]), draws)
        if slot < 15:
            for k in door:
                cmds = []
                for sh, x, y, fl, clip in nslots.door_draws(lv, doors, dec, k, slot):
                    x &= -2
                    cmds.append((sp.sprite(sh, fl, y & 1), x, y, clip))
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
    # the monsters (DrawSlotMonsters): each kind's shapes at the sizes and mirrors the frame tables may ask for
    # (shapes 1 to 4 at all three distances, 5 and 6, the attack frames, at the nearest only), dithered from
    # their own top line as the items
    mons = nslots.Monsters(lv, nslots.Monsters.from_inf(lv))
    neg = {abs(v) for v in t.mon_frames + t.mon_mirror if v < 0}
    msp = {}
    for kind in (0, 1):
        if mons.loaded[kind * 0x12] is None:
            continue
        for shp in range(1, 7):
            for steps in ((0, 1, 2) if shp <= 4 else (0,)):
                sh = mons.shape(kind * 0x12 + shp, steps)
                for fl in ((False, True) if shp in neg else (False,)):
                    msp[kind, shp, steps, fl] = sp.sprite(sh, fl, 0)
    return dec, dk, ov, lists, doors, sp, items, pics, mons, msp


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
    shared = npal.shared_colours(play, lv.cols)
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
    out = bytearray(88 * 120)
    for y in range(120):
        for x in range(0, 176, 2):
            fy = (y & 1) ^ (flip[y * 176 + x] if flip else 0)
            fz = (y & 1) ^ (flip[y * 176 + x + 1] if flip else 0)
            hi = view_tables[fy * 2][v[y * 176 + x]]
            lo = view_tables[fz * 2 + 1][v[y * 176 + x + 1]]
            out[y * 88 + x // 2] = (hi << 4) | lo
    return bytes(out)


# ---- the CoCo's images

PAGE = 8192
BLOCKS_PER_PAGE = PAGE // 32
LEVEL_BASE = 0x2000          # the level's tables in the CPU map (slots 1 and 2), src/kern/n1.asm
LEVEL_SIZE = 0x4000
PIECE_BASE = 0x6000          # the piece runs and the overlay lists, mapped into slots 3 to 6 while the map is built
PIECE_SIZE = 0x8000
PHYS_BLOCKS = 0x00           # the native blocks' first physical block
# the physical blocks a level's blocks, overlays and sprites may take, in order: below the tables, between
# the overlay lists and the screens, and the six that boot1 runs in (free once the program runs; START.IMG
# has only the screens, the program reads level 1 itself)
FREE_PAGES = list(range(0x00, 0x20)) + list(range(0x2A, 0x30)) + list(range(0x39, 0x3F))
PHYS_LEVEL = 0x20            # the level's tables, two blocks
PHYS_PIECES = 0x22           # the piece runs, four blocks
PHYS_LISTS = 0x26            # the overlay lists, four blocks, mapped at PIECE_BASE in their turn
NPIECES = PIECE_SIZE // PAGE
BWIN_BASE = 0x6000           # the block window, where the program reads native and overlay blocks and sprites
OV_PER_PAGE = PAGE // 64     # an overlay block: 32 bytes of pixels, then 32 of mask (F: the screen's nibble kept)
DK_MAX = 63                  # decorated wall types and doors a level may have (L_DEC's rows)
NFACE = 3                    # a slot's overlay lists: its first face (B), its second (A), its door
SIDE_DP = {"front": 0x83, "right": 0x84, "left": 0x85}   # src/kern/n1.asm's front, right, left
PHYS_SCR = (0x30, 0x34)      # the two screens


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


def level_image(lv: Level, bg, pieces, start_cell: int, start_dir: int, top: list[int], bottom: list[int],
                decor=None, nat_pages: int = 0):
    """the 16 KB the program maps at $2000 (tables) and the 32 KB of piece runs and overlay lists it maps at
    $6000 while it builds the map; and the assembler's symbols"""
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
    put("L_VMPSET", bytes(lv.vmp_set))
    put("L_FLAGS", bytes(lv.flags))
    put("L_VIEWOFF", bytes(v & 0xFF for v in VIEW_CELL_OFFSETS))
    put("L_DIROFF", struct.pack(">4h", *DIR_CELL_OFFSET))
    put("L_PALTOP", bytes(top))           # the level's 16 above the split (tools/npal.py)
    put("L_PALBOT", bytes(bottom))        # the interface's 16 below it
    put("L_BG0", b"".join(struct.pack(">H", blk_id(n)) for n in bg[0]))
    put("L_BG1", b"".join(struct.pack(">H", blk_id(n)) for n in bg[1]))
    # per parity, per op, per wall set 0..7, a word: the runs' address in the piece window (0: nothing)
    put("L_PIECES0", bytes(2 * NOPS * 8))
    put("L_PIECES1", bytes(2 * NOPS * 8))
    lists = {}
    for p in (0, 1):
        for op in range(NOPS):
            for vs in range(1, 7):
                lst = pieces[p][op][vs]
                if not lst:
                    continue
                key = tuple(lst)
                if key not in lists:
                    lists[key] = PIECE_BASE + len(pimg)
                    pimg += runs(lst)
                o = sym["L_PIECES%d" % p] - LEVEL_BASE + 2 * (op * 8 + vs)
                struct.pack_into(">H", img, o, lists[key])
    # the decorations (step N2): each wall type's row in L_DEC0 and L_DEC1 (0: none), each face's side (the
    # direct page byte that holds it, 0: none), the draw order, ComputeViewSpan's two tables; L_DECn is per
    # parity, per slot and face, per row, a word: the overlay list's address in the window (0: nothing);
    # a list is entries of the block's column, its address in the screen window ($8000), the overlay
    # block (page, slot of 64 bytes), and $FF
    import nslots
    t = nslots.tables()
    dk = decor[1] if decor else {}
    mrecs = decor[8].recs if decor else [bytes(28)] * 30
    put("L_MONS", b"".join(bytes([r[0], r[7]]) + r[2:4][::-1] + bytes([r[4], r[5], r[6], r[10], r[0x17], 0])
                           for r in mrecs))      # 30 monsters: type, alt, cell (big-endian), place, facing, phase, attack, offset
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
    # the items (step N2e), first in the list window: each cell's item list (a word: its address, 0 none);
    # per facing, slot and place in the cell (0 to 3, 4 a niche) the size and the place DrawSlotItems gives
    # (frame, -1 none; x; y; 1 when the item is clipped to gItemClipSlot's span and raised 4 in front of a
    # door); gItemClipSlot; then each picture's four sprites (physical block, address, width in bytes,
    # height) and the lists: the count, then per item its place, x and y jitter, its picture's entry
    sym["I_CELLS"] = PIECE_BASE
    sym["I_POS"] = PIECE_BASE + 2048
    sym["I_CLIP"] = PIECE_BASE + 2048 + 4 * 18 * 5 * 5
    limg += bytes(2048)
    if decor:
        t = nslots.tables()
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
    # kind, shape, steps and mirror the sprite (physical block, address, width in bytes, height; 0 none)
    msym = PIECE_BASE + len(limg)
    sym["M_FRAMES"] = msym
    t = nslots.tables()
    limg += bytes(v & 0xFF for v in t.mon_frames + t.mon_mirror)
    sym["M_ORDER"] = PIECE_BASE + len(limg)
    limg += bytes(t.mon_order)
    sym["M_REL"] = PIECE_BASE + len(limg)
    limg += bytes(v & 0xFF for v in t.rel_pos)
    sym["M_POS"] = PIECE_BASE + len(limg)
    for k in range(90):
        limg += struct.pack(">hB", t.posx[k] + 0x58, (t.posy[k] + 0x7F) & 0xFF)
    sym["M_SHRINK"] = PIECE_BASE + len(limg)
    limg += bytes(t.mon_shrink[t.slot_row[slot]] & 0xFF for slot in range(18))
    sym["M_YADJ"] = PIECE_BASE + len(limg)
    limg += bytes(v & 0xFF for v in t.mon_yadj)
    sym["M_TYPE"] = PIECE_BASE + len(limg)
    limg += bytes((2 if ty[0x0E] & 2 else 0) | (1 if ty[0x15] == 1 else 0) for ty in t.mon_types)
    sym["M_SPR"] = PIECE_BASE + len(limg)
    mtab = bytearray(2 * 6 * 3 * 2 * 5)
    if decor:
        ov_pages = (len(decor[2].data) + OV_PER_PAGE - 1) // OV_PER_PAGE
        for (kind, shp, steps, fl), n in decor[9].items():
            b, page, off = decor[5].data[n]
            struct.pack_into(">BHBB", mtab, ((((kind * 6 + shp - 1) * 3 + steps) * 2) + fl) * 5,
                             FREE_PAGES[nat_pages + ov_pages + page], BWIN_BASE + off, b[0], b[1])
    limg += mtab
    if decor:
        items, pics, sp = decor[6], decor[7], decor[5]
        ov_pages = (len(decor[2].data) + OV_PER_PAGE - 1) // OV_PER_PAGE
        picaddr = {}
        for p, ids in sorted(pics.items()):
            picaddr[p] = PIECE_BASE + len(limg)
            for n in ids:
                b, page, off = sp.data[n]
                limg += struct.pack(">BHBB", FREE_PAGES[nat_pages + ov_pages + page], BWIN_BASE + off, b[0], b[1])
        for cell, fields in sorted(items.cells.items()):
            struct.pack_into(">H", limg, 2 * cell, PIECE_BASE + len(limg))
            limg += bytes([len(fields)])
            for f in fields:
                icon, pos = items.recs[f]
                limg += struct.pack(">BbbH", pos & 0xFF, t.jitter[f & 7] * 2, t.jitter[(f >> 1) & 7],
                                    picaddr[t.pic_index[icon]])
    if decor:
        olists = {}
        ov_pages = (len(decor[2].data) + OV_PER_PAGE - 1) // OV_PER_PAGE
        for (slot, fi, k), ent in sorted(decor[3].items()):
            key = tuple(ent)
            if fi == 2 and key not in olists:
                # a door: the count, then for each draw its sprite (physical block, address in the window),
                # x, y (signed words) and the clip (columns x0, x1, lines y0, y1)
                olists[key] = PIECE_BASE + len(limg)
                limg += bytes([len(ent)])
                for n, x, y, clip in ent:
                    _, page, off = decor[5].data[n]
                    limg += struct.pack(">BHhhBBBB", FREE_PAGES[nat_pages + ov_pages + page], BWIN_BASE + off,
                                        x, y, *clip)
            if key not in olists:
                olists[key] = PIECE_BASE + len(limg)
                for pos, n in ent:
                    by, bx = divmod(pos, 22)
                    page, sl = divmod(n, OV_PER_PAGE)
                    limg += struct.pack(">BHBB", bx, 0x8000 + by * 1280 + bx * 4, FREE_PAGES[nat_pages + page], sl)
                limg += b"\xff"
            o = sym["L_DEC"] - LEVEL_BASE + 2 * ((slot * NFACE + fi) * (DK_MAX + 1) + k)
            struct.pack_into(">H", img, o, olists[key])
    sym["L_END"] = LEVEL_BASE + at
    sym["NOPS"] = NOPS
    sym["DK_ROW"] = DK_MAX + 1
    sym["NFACE"] = NFACE
    sym["PHYS_PIECES"] = PHYS_PIECES
    sym["PHYS_LISTS"] = PHYS_LISTS
    sym["PHYS_LEVEL"] = PHYS_LEVEL
    sym["PHYS_SCRA"], sym["PHYS_SCRB"] = PHYS_SCR
    sym["NSHARED"] = npal.NSHARED
    if at > LEVEL_SIZE:
        raise SystemExit("nbake: the level's tables are %d bytes, more than %d" % (at, LEVEL_SIZE))
    if len(pimg) > PIECE_SIZE:
        raise SystemExit("nbake: the piece runs are %d bytes, more than %d" % (len(pimg), PIECE_SIZE))
    if len(limg) > PIECE_SIZE:
        raise SystemExit("nbake: the overlay lists are %d bytes, more than %d" % (len(limg), PIECE_SIZE))
    return bytes(img), bytes(pimg).ljust(PIECE_SIZE, b"\0") + bytes(limg).ljust(PIECE_SIZE, b"\0"), sym, len(lists)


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


def pack_blocks(blocks: list[bytes], level: bytes, pieces: bytes, overlays: list[bytes] = (), sprites=None):
    """a level's pack as 8 KB blocks and the physical block each goes to: the native blocks, the
    overlay blocks after them, the tables, the piece runs and overlay lists"""
    out = []
    data = b"".join(blocks)
    for k in range(0, len(data), PAGE):
        out.append(data[k:k + PAGE].ljust(PAGE, b"\0"))
    data = b"".join(overlays)
    for k in range(0, len(data), PAGE):
        out.append(data[k:k + PAGE].ljust(PAGE, b"\0"))
    for pg in (sprites.pages if sprites and sprites.data else ()):
        out.append(bytes(pg).ljust(PAGE, b"\0"))
    if len(out) > len(FREE_PAGES):
        raise SystemExit("nbake: the blocks need %d pages, more than %d" % (len(out), len(FREE_PAGES)))
    phys = FREE_PAGES[:len(out)]
    for k in range(2):
        out.append(level[k * PAGE:(k + 1) * PAGE])
        phys.append(PHYS_LEVEL + k)
    for k in range(2 * NPIECES):           # the piece runs, then the overlay lists (an empty page is not read)
        pg = pieces[k * PAGE:(k + 1) * PAGE]
        if pg.strip(b"\0"):
            out.append(pg)
            phys.append(PHYS_PIECES + k)
    return out, phys


def image(out, phys) -> bytes:
    """boot1's format (src/boot/boot1.asm), and the engine's for a level pack (src/kern/n1.asm,
    loadlvl): a header sector (the count, each block's physical block), then 16 sectors a block"""
    hdr = bytes([len(phys)] + phys).ljust(512, b"\0")
    return hdr + b"".join(out)


def start_image(blocks: list[bytes], level: bytes, pieces: bytes, screen: bytes) -> bytes:
    """START.IMG for boot1: level 1's pack and the play screen in both screens"""
    out, phys = pack_blocks(blocks, level, pieces)
    scr = screen.ljust(4 * PAGE, b"\0")
    for base in PHYS_SCR:
        for k in range(4):
            out.append(scr[k * PAGE:(k + 1) * PAGE])
            phys.append(base + k)
    return image(out, phys)


class Baked:
    """a level as the baker makes it: palettes, native blocks, the walls' tables, the decorations'
    overlays, the play screen; and the two renderings the proofs compare"""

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

    def image(self):
        level, pimg, sym, nlists = level_image(self.lv, self.bg, self.pieces, self.cell, self.dir, self.top,
                                               self.bottom, self.decor, self.nat_pages)
        return level, pimg, sym, nlists

    def pack(self):
        level, pimg, sym, _ = self.image()
        out, phys = pack_blocks(self.nat.data, level, pimg, self.decor[2].data, self.decor[5])
        return out, phys, sym

    def native_gime(self, cell: int, d: int) -> bytes:
        """the view as the CoCo draws it: the native map's blocks, then each slot's overlay lists in draw
        order, the entries in the slot's span"""
        import nslots
        lv, t = self.lv, nslots.tables()
        g = bytearray(native_view_gime(self.nat, native_map(lv, self.bg, self.pieces, cell, d)))
        _, dk, ov, lists, _, sp, items, pics, mons, msp = self.decor
        cells = nslots.view_cells(cell, d)
        sides = {"front": (d + 2) & 3, "right": (d + 1) & 3, "left": (d + 3) & 3}
        for slot in t.draw_order:
            left, right = nslots.span(lv, cells, sides["front"], slot)
            if right < left:
                continue
            for fi, side in enumerate((t.faces[2 * slot + 1], t.faces[2 * slot], "front")):
                if side is None:
                    continue
                k = dk.get(lv.side(cells[slot], sides[side]))
                if fi == 2 and cells[slot] in items.cells:
                    for sh, x, y, c, f in nslots.item_draws(lv, items, cells, d, slot, (left, right),
                                                            lambda s_: nslots.span(lv, cells, sides["front"], s_)):
                        n = pics[nslots.tables().pic_index[items.recs[f][0]]][items.pictures[
                            nslots.tables().pic_index[items.recs[f][0]]].index(sh)]
                        blit_sprite(g, sp.data[n][0], x & -2, y, (c[0], c[1], 0, 120))
                if fi == 2:
                    for n, x, y, clip in (lists.get((slot, fi, k), ()) if slot < 15 else ()):
                        blit_sprite(g, sp.data[n][0], x, y, (max(clip[0], left), min(clip[1], right), clip[2], clip[3]))
                    if slot < 15 and mons.count(cells[slot]) & 7:
                        for sh, x, y, fl in nslots.monster_draws(lv, mons, cells, d, slot):
                            n = msp[next(key for key in msp if mons.shape(key[0] * 0x12 + key[1], key[2]) is sh
                                          and key[3] == fl)]
                            blit_sprite(g, sp.data[n][0], x & -2, y, (left, right, 0, 120))
                    continue
                for pos, n in lists.get((slot, fi, k), ()):
                    if left <= pos % 22 < right:
                        apply_overlay(g, ov.data[n], pos)
        return bytes(g)

    def model_gime(self, cell: int, d: int) -> bytes:
        """the decomp's view (the walls, then DrawViewSlots' decorations) through the level's dither"""
        import nslots
        v = model_view(self.lv, model_map(self.lv, cell, d))
        flip = [0] * (176 * 120)
        nslots.model_slots(self.lv, self.decor[0], cell, d, v, doors=self.decor[4], items=self.decor[6], flip=flip,
                           mons=self.decor[8])
        return model_view_gime(self.view, v, flip)


def bake_level(n: int):
    """level n's pack (image()) and its symbols; a stop is returned as its message (a SystemExit in a pool's
    worker would hang the pool)"""
    try:
        out, phys, sym = Baked(n).pack()
    except SystemExit as e:
        return None, str(e)
    return image(out, phys), sym


def cmd_levels(a) -> int:
    """LEVELS.PAK: an index sector (for level n, at byte 2n, the sector its pack starts at, big-endian,
    from the file's first), then the twelve packs; every level's symbols must be level 1's (the engine
    is assembled with one level.inc)"""
    from multiprocessing import Pool
    with Pool() as pool:
        res = pool.map(bake_level, range(1, 13))
    for pack, sym in res:
        if pack is None:
            raise SystemExit(sym)
    index, body = bytearray(512), bytearray()
    for n, (pack, sym) in enumerate(res, 1):
        if sym != res[0][1]:
            raise SystemExit("nbake: level %d's tables are not where level 1's are" % n)
        struct.pack_into(">H", index, 2 * n, 1 + len(body) // 512)
        body += pack
    Path(a.out).write_bytes(bytes(index) + bytes(body))
    print("nbake: LEVELS.PAK, 12 levels, %d KB (%s)" % ((512 + len(body)) // 1024,
          ", ".join("%d: %d KB" % (n, len(p) // 1024) for n, (p, _) in enumerate(res, 1))))
    return 0


def cmd_level(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    b = Baked(a.n)
    lv = b.lv
    if npal.check_guard(b.screen):
        raise SystemExit("nbake: the guard lines use colours other than the shared ones")
    level, pimg, sym, nlists = b.image()
    blocks, phys = [], []           # the screens only: the program reads level 1 from LEVELS.PAK
    scr = b.screen.ljust(4 * PAGE, b"\0")
    for base in PHYS_SCR:
        for k in range(4):
            blocks.append(scr[k * PAGE:(k + 1) * PAGE])
            phys.append(base + k)
    (out / "START.IMG").write_bytes(image(blocks, phys))
    (out / "level.bin").write_bytes(level)
    (out / "screen.bin").write_bytes(b.screen)
    (out / "compass.bin").write_bytes(compass_bin(playfield_page(), lv.cols, b.top, b.bottom, b.view))
    with open(out / "level.inc", "w") as f:
        f.write("* level %d's symbols, from tools/nbake.py (do not edit)\n" % lv.n)
        for k, v in sym.items():
            f.write("%-15s EQU     $%04X\n" % (k, v & 0xFFFF))
    stats = {"level": lv.n, "wall_set": lv.vset, "vcn_blocks": lv.nblocks, "native_blocks": len(b.nat.data),
             "native_bytes": 32 * len(b.nat.data), "pages": b.nat_pages,
             "overlay_blocks": len(b.decor[2].data), "overlay_lists": len(b.decor[3]),
             "piece_lists": nlists, "window_bytes": len(pimg.rstrip(b"\0")), "level_bytes": sym["L_END"] - LEVEL_BASE,
             "pack_pages": len(b.pack()[1]), "item_pictures": len(b.decor[7]),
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
    return bad, len(b.nat.data), len(b.decor[2].data)


def cmd_check(a) -> int:
    """every cell and facing of the level: the native view (walls and overlays) against the model's (walls
    and decorations), through the dither, pixel for pixel"""
    from multiprocessing import Pool
    with Pool(8) as pool:
        res = pool.map(_check_part, [(a.n, k) for k in range(8)])
    bad = sorted(x for r in res for x in r[0])
    for cell, d in bad[:5]:
        print("nbake check: cell %d facing %d: the native view differs from the model" % (cell, d))
    print("nbake check: level %d, %d views (1,024 cells by 4 facings, walls and decorations): %d differ; "
          "%d native blocks, %d overlay blocks" % (a.n, 4096, len(bad), res[0][1], res[0][2]))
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
