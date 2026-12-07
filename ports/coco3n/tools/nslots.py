#!/usr/bin/env python3
"""nslots.py: the model of what the 3D view draws over its walls (step N2), the decomp's functions
transcribed as nbake.py's model_map transcribes BuildViewBlockMap.

DrawViewFrame (src/EOV4.C:1304) draws the block map, then DrawViewSlots (ovl4:1E18) walks the 18 view
slots in the order of gViewDrawOrder, farthest first: for each, ComputeViewSpan (ovl4:0097) narrows
region 5 to the 8-pixel columns no nearer wall hides, and when that span is not empty the slot's
decorations, items, door, monsters and missiles are drawn, clipped to it. This module has the span and
the decorations (DrawSlotDecorations, ovl4:1091); the others join it as N2 and N3 add them.

The level's decorations are what LoadLevel (ovl3:0A7C) loads from the level's .INF records, in order: a
0xEC record loads a decoration picture and its .DAT (LoadWallSet, ovl3:004F); a wall type record
(DefineWallType, ovl3:01C8) copies the chain of .DAT records it names into the level's wall records and
cuts each rectangle a record uses out of the picture loaded last, once per rectangle number, into a
4-bit shape (MCGA.OVL GetSpriteCell: the colours in the order met, code 0 the first and every colour past
the sixteenth; DrawShape draws each code's colour and skips colour 0, MCGA.ASM 1CAB, the `xlat` and the
test of the colour, not of the code).

The decomp's tables are read from the data image (build/port/dgroup.bin, `make port-image`, which
proves it equal to EOB.EXE's).
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import nbake as nb  # noqa: E402
import wwfmt  # noqa: E402

# (step N6) a mirrored decoration or door is its unmirrored sprite drawn mirrored (nbake.decor_cmd), so the dither's
# columns run the other way across it, as a mirrored monster's; NSLOTS_DECOR_MIRROR=0 bakes the mirrored copies again
DECOR_MIRROR = os.environ.get("NSLOTS_DECOR_MIRROR", "1") == "1"

DGROUP = REPO / "build" / "port" / "dgroup.bin"
_DG = None


def dg() -> bytes:
    global _DG
    if _DG is None:
        _DG = DGROUP.read_bytes()
    return _DG


def sbytes(off, n):
    return [b - 256 if b > 127 else b for b in dg()[off:off + n]]


def swords(off, n):
    return list(struct.unpack_from("<%dh" % n, dg(), off))


VIEW_RIGHT = 22
ADJUST_SKIP, ADJUST_EMPTY = -40, -41
SIDE_PTR = {0xA9C6: "front", 0xEFB9: "right", 0xEFD0: "left"}   # gViewFrontSide, gViewRightSide, gViewLeftSide


class Tables:
    def __init__(self):
        self.span_wall = sbytes(0x6B82, 324)       # gSpanWallClip
        self.span_door = sbytes(0x6CC6, 648)       # gSpanDoorClip
        self.faces = []                            # gWallFaces: 36 far pointers to the three side bytes, or none
        for i in range(36):
            off, seg = struct.unpack_from("<HH", dg(), 0x7018 + 4 * i)
            self.faces.append(SIDE_PTR[off] if (off or seg) else None)
        self.wall_off = sbytes(0x70A8, 36)         # gWallOffsets
        self.xbias = swords(0x70CC, 18)            # gWallXBias
        self.posx = swords(0x1D61, 18 * 5 * 2)[0::2]   # gViewPosX, interleaved with gViewPosY
        self.draw_order = list(dg()[0x7278:0x7278 + 18])   # gViewDrawOrder
        self.decor_head = sbytes(0x18BF, 70) + [0] * 186   # gWallDecorHead as the program starts (70 wall types)
        # DrawSlotDoor's (ovl4:1411)
        self.slot_row = list(dg()[0x1A09:0x1A09 + 18])     # gViewSlotRow
        self.door_set = sbytes(0x716E, 256)        # gDoorShapeSet (32 entries)
        self.step_base = sbytes(0x714E, 256)       # gDoorStepBase (32 entries)
        self.y13, self.y46, self.y79 = sbytes(0x70F0, 4), sbytes(0x70F4, 4), sbytes(0x70F8, 4)
        self.y1011, self.yb1011, self.y12 = sbytes(0x70FC, 3), sbytes(0x70FF, 3), sbytes(0x7102, 4)
        self.clip_lx = [swords(0x7106 + 4 * k, 1)[0] for k in range(18)]   # gDoorClipLeftX[slot * 2]
        self.clip_rx = [swords(0x7108 + 4 * k, 1)[0] for k in range(18)]   # gDoorClipRightX[slot * 2]
        self.lift, self.lift30 = sbytes(0x718E, 4), sbytes(0x7192, 4)
        self.slide, self.slide30 = sbytes(0x7196, 4), sbytes(0x719A, 4)
        self.split, self.split30 = sbytes(0x719E, 4), sbytes(0x71A2, 4)
        self.clip_y = sbytes(0x6F4E, 31)           # gDoorClipY
        self.clip_top = sbytes(0x6F6D, 13)         # gDoorClipTopRow, indexed by the level 1 to 12 (QUIRK: 12 reads the next)
        self.clip_bottom = sbytes(0x6F79, 13)      # gDoorClipBottomRow
        self.door_rects = list(dg()[0x6840:0x6840 + 96])   # gDoorRects, 12 bytes a style
        self.button_rects = list(dg()[0x68A0:0x68A0 + 96])  # gDoorButtonRects
        self.button_pos = list(dg()[0x6900:0x6900 + 48])   # gDoorButtonPos, 6 bytes a style
        # DrawSlotItems' (ovl4:0AD0) and LoadItemSheets' (ovl2:0171)
        self.posy = swords(0x1D61, 18 * 5 * 2)[1::2]       # gViewPosY
        self.rel_pos = sbytes(0x1A2B, 16)                  # gViewRelativePos
        self.center_x = swords(0x19E5, 18)                 # gViewSlotCenterX
        self.niche_y = swords(0x6FA8, 4)                   # gNicheItemY (3; row 3 reads gItemJitter[0])
        self.scale = sbytes(0x6F98, 16)                    # gItemScaleFrame
        self.clip_slot = sbytes(0x6F86, 18)                # gItemClipSlot
        self.jitter = swords(0x6FAE, 8)                    # gItemJitter
        self.pic_index = sbytes(0x181F, 90)                # gIconPictureIndex
        self.pos_l1 = [swords(0x64F8 + 4 * i, 2) for i in range(15)]   # gCellPosL1 (x column, y)
        self.pos_s1 = [swords(0x6534 + 4 * i, 2) for i in range(30)]   # gCellPosS1
        self.cell_dx = list(dg()[0x65AC:0x65B0])            # gCellDX
        self.size1 = [tuple(dg()[0x65B0 + 2 * j:0x65B2 + 2 * j]) for j in range(4)]   # gCellSize1 (columns, lines)
        self.size2 = [tuple(dg()[0x65B8 + 2 * j:0x65BA + 2 * j]) for j in range(4)]   # gCellSize2
        # DrawSlotMonsters' (ovl4:0D1B) and the monster loaders' (ovl3:0624, 069E, 0718)
        self.mon_rects = [[swords(a + 8 * i, 4) for i in range(6)] for a in (0x6930, 0x69C0, 0x6A50)]
        self.mon_frames = sbytes(0x6FE1, 32)               # gMonsterFrames
        self.mon_mirror = sbytes(0x6FC1, 32)               # gMonsterFramesMirrorStep
        self.mon_order = list(dg()[0x7001:0x7001 + 20])    # gMonsterDrawOrder
        self.mon_shrink = sbytes(0x6FBE, 4)                # gMonsterShrinkSteps (3; row 3 reads the next byte)
        self.mon_yadj = sbytes(0x7015, 3)                  # gMonsterYAdjust
        self.mon_types = [dg()[0x1A3B + 27 * t:0x1A3B + 27 * (t + 1)] for t in range(24)]   # gMonsterTypes (to ds:1CD3)
        # (step N5h) DrawSlotProjectiles' (ovl4:19C4)
        self.fly_order = sbytes(0x7246, 20)                # gProjectileDrawOrder
        self.fly_x = list(dg()[0x71A6:0x71A6 + 72])        # gProjectileX
        self.fly_y = sbytes(0x71EE, 16)                    # gProjectileY
        self.fly_frame = sbytes(0x71FE, 72)                # gProjectileFrame
        self.fly_fixw, self.fly_fixx = sbytes(0x725A, 4), sbytes(0x725E, 4)   # gProjectileFixWidth, gProjectileFixX
        self.fly_flip = sbytes(0x7262, 16)                 # gProjectileFlip
        self.thrown_shape = sbytes(0x1D07, 90)             # gItemThrownShape


T = None


def tables() -> Tables:
    global T
    if T is None:
        T = Tables()
    return T


class Shape:
    """a 4-bit shape as GetSpriteCell cuts it and DrawShape draws it: w by h pixels, None where
    transparent, else the VGA index"""

    def __init__(self, page: bytes, col: int, y: int, cols: int, rows: int):
        self.w, self.h = cols * 8, rows
        codes, table, self.px = {}, [], []
        for r in range(rows):
            for c in range(cols * 8):
                v = page[(y + r) * 320 + col * 8 + c]
                if v not in codes:
                    codes[v] = len(table) if len(table) < 16 else 0
                    if len(table) < 16:
                        table.append(v)
                self.px.append(table[codes[v]] or None)     # DrawShape: the code's colour; colour 0 is not drawn


class RawShape:
    """a 4-bit shape in the driver's own bytes (GetSpriteCell's: 1, rows, columns, rows, 16 colours, two
    pixels a byte), so that BlitSpriteDefault's shrink can be run on it as the game runs it"""

    def __init__(self, raw: bytes):
        self.raw = bytes(raw)
        self.h, cols = raw[1], raw[2]
        self.w = cols * 8
        table = raw[4:20]
        self.px = []
        for r in range(self.h):
            for k in range(cols * 4):
                b = raw[20 + r * cols * 4 + k]
                for code in (b >> 4, b & 15):
                    self.px.append(table[code] or None)

    @staticmethod
    def cut(page: bytes, col: int, y: int, cols: int, rows: int) -> "RawShape":
        """GetSpriteCell (MCGA.OVL 0DD9): codes in the order met, past the sixteenth colour code 0"""
        codes, table, data = {}, [], bytearray()
        for r in range(rows):
            row = []
            for c in range(cols * 8):
                v = page[(y + r) * 320 + col * 8 + c]
                if v not in codes:
                    codes[v] = len(table) if len(table) < 16 else 0
                    if len(table) < 16:
                        table.append(v)
                row.append(codes[v])
            data += bytes((row[i] << 4) | row[i + 1] for i in range(0, len(row), 2))
        return RawShape(bytes([1, rows, cols, rows]) + bytes(table).ljust(16, b"\0") + bytes(data))

    def shrink(self) -> "RawShape":
        """BlitSpriteDefault (17A6:0FFA, port/asm/E17A6.c): two lines of every three, and of every six
        pixels the first, second, fourth and fifth; the header's new size, the colours copied"""
        src = self.raw + bytes(512)             # the routine reads one line past the shape's end
        rows = (src[1] + 1) & 0xFF
        out = bytearray([src[0], (rows << 1) // 3])
        cols = src[2]
        stride = (cols << 1) << 1
        ax = cols << 1
        out.append(ax // 3 + 1 if ax % 3 else ax // 3)
        out.append((rows << 1) // 3)
        out += src[4:20]
        groups, rem = stride // 3, stride % 3
        si = 20

        def row():
            nonlocal si
            for _ in range(groups):
                out.append(src[si])
                b1, b2 = src[si + 1], src[si + 2]
                out.append(((b1 << 4) | (b2 >> 4)) & 0xFF)
                si += 3
            if rem == 1:
                out.append(src[si])
                si += 1
                out.append(0)
            elif rem == 2:
                b0, b1 = src[si], src[si + 1]
                si += 2
                out.append((b0 & 0xF0) | (b1 >> 4))
                out.extend(b"\0\0\0")
        while True:
            row()
            rows -= 1
            if rows == 0:
                break
            row()
            rows -= 1
            if rows == 0:
                break
            si += stride
            rows -= 1
            if rows == 0:
                break
        need = 20 + out[1] * out[2] * 4
        return RawShape(bytes(out[:need]).ljust(need, b"\0"))


class WallRec:
    def __init__(self, raw: bytes):
        self.cells = list(raw[0:10])
        self.next = raw[10]
        self.flags = raw[11]
        self.x = list(struct.unpack_from("<10h", raw, 12))
        self.y = list(struct.unpack_from("<10h", raw, 32))


def find(name: str, lv) -> bytes:
    for pak in ["EOBDATA%d.PAK" % nb.LEVEL_PAK[lv.n]] + ["EOBDATA%d.PAK" % k for k in range(1, 7)]:
        try:
            return wwfmt.find("%s:%s" % (pak, name.upper()), nb.EOB)
        except (Exception, SystemExit):
            continue
    raise SystemExit("nslots: %s is in no PAK" % name)


class Decor:
    """a level's decorations: the wall records, each wall type's chain head (1-based, 0 none), the shapes"""

    def __init__(self, lv):
        inf = lv.inf
        p = 2 + 12 + 0x18 + 4 + 5 + 13 + 13
        while inf[p] != 0xFF:
            p += 2
        p += 1 + 0x1A4
        count = struct.unpack_from("<H", inf, p)[0]
        p += 2
        self.walls: list[WallRec] = []
        self.head = list(tables().decor_head)
        self.shapes: dict[int, Shape] = {}
        page = dat = None
        for _ in range(count):
            op = inf[p]
            p += 1
            if op == 0xEC:
                screen = inf[p:p + 12].split(b"\0")[0].decode()
                file = inf[p + 12:p + 24].split(b"\0")[0].decode()
                page, _ = wwfmt.unpack(find(screen + ".CPS", lv))
                raw = find(file, lv)
                nd = struct.unpack_from("<H", raw, 0)[0]
                recs = [raw[2 + 52 * i:2 + 52 * (i + 1)] for i in range(nd)]
                q = 2 + 52 * nd
                nr = struct.unpack_from("<H", raw, q)[0]
                rects = [struct.unpack_from("<4h", raw, q + 2 + 8 * i) for i in range(nr)]
                dat = (recs, rects)
                p += 0x18
                continue
            kind, _vset, rec, _hnd, _flags = inf[p:p + 5]
            p += 5
            rec = rec - 256 if rec > 127 else rec
            self.head[kind] = len(self.walls) + 1
            if rec == -1:
                self.head[kind] = 0
                continue
            while rec != -1:
                w = WallRec(dat[0][rec])
                for c in w.cells:
                    if c != 0xFF and c not in self.shapes:
                        self.shapes[c] = Shape(page, *dat[1][c])
                self.walls.append(w)
                rec = w.next
                if rec:
                    w.next = len(self.walls) + 1
                else:
                    rec = -1


class Doors:
    """LoadDoorShapes (ovl3:03A2): the level's door styles (the INF's four bytes at 38) cut from DOOR:
    three leaves (one per row of distance) and three buttons with their places, at dstA and dstB"""

    def __init__(self, lv):
        t = tables()
        a, da, b, db = [v - 256 if v > 127 else v for v in lv.inf[38:42]]
        page, _ = wwfmt.unpack(find("DOOR.CPS", lv))
        self.shapes, self.buttons = [None] * 6, [None] * 6
        for src, dst in ((a, da), (b, db)):
            if src == -1:
                continue
            for i in range(3):
                j = src * 12 + i * 4
                self.shapes[dst + i] = Shape(page, *t.door_rects[j:j + 4])
                k = a * 6 + i * 2          # QUIRK ovl3:0597: the second style reads the first's places
                self.buttons[dst + i] = (Shape(page, *t.button_rects[j:j + 4]), t.button_pos[k], t.button_pos[k + 1])


def door_draws(lv, doors: Doors, dec: Decor, kind: int, slot: int, span=(0, 22)):
    """DrawSlotDoor for a door of wall type `kind` in `slot`: the (shape, x, y, flipped, clip) it draws, clip
    being columns [x0, x1) and lines [y0, y1)"""
    t = tables()
    n = lv.n
    idx = t.slot_row[slot]
    col = t.door_set[kind] + 2 - idx
    rec = doors.shapes[col]
    if rec is None:
        return []
    xbase = t.posx[slot * 5 + 4]
    x = xbase + 0x58
    left, right = span
    top, bottom = 0, 120

    def colext():
        return t.clip_y[t.clip_top[n] + idx], t.clip_y[t.clip_bottom[n] + idx]

    if n < 7 or n > 9:
        top, bottom = colext()
    lift = (kind - t.step_base[kind]) if kind < 0x1E else None
    out = []
    button = doors.buttons[col] if dec.head[kind] == -1 else None
    if n in (1, 2, 3, 12):
        y = (t.y12 if n == 12 else t.y13)[idx] - rec.h
        x -= rec.w >> 1
        y -= lift * t.lift[idx] if lift is not None else t.lift30[idx]
        clip = (left, right, top, bottom)
        out.append((rec, x, y, False, clip))
        if button:
            out.append((button[0], button[1] + xbase, button[2], False, clip))
    elif n in (4, 5, 6):
        y = t.y46[idx] - rec.h
        l, r = max(t.clip_lx[slot] >> 3, left), min(t.clip_rx[slot] >> 3, right)
        clip = (l, r, top, bottom)
        shift = -(lift * t.slide[idx]) if lift is not None else -t.slide30[idx]
        shift -= rec.w
        out.append((rec, x + shift, y, False, clip))
        shift += rec.w
        out.append((rec, x - shift, y, True, clip))
        if button:
            out.append((button[0], button[1] + xbase - shift, button[2], False, clip))
    elif n in (7, 8, 9):
        back = doors.shapes[col + 3]
        y = t.y79[idx]
        bx = x - (back.w >> 1)
        x -= rec.w >> 1
        out.append((back, bx, y - back.h, False, (left, right, 0, 120)))
        top, bottom = colext()
        clip = (left, right, top, bottom)
        y = t.y79[idx]
        y -= lift * t.lift[idx] if lift is not None else t.lift30[idx]
        out.append((rec, x, y, False, clip))
        if button:
            out.append((button[0], button[1] + xbase, button[2], False, clip))
    elif n in (10, 11):
        sh = -(lift * t.split[idx]) if lift is not None else -t.split30[idx]
        x -= rec.w >> 1
        clip = (left, right, top, bottom)
        out.append((rec, x, t.y1011[idx] + sh, False, clip))
        sh = (sh >> 2) + (sh >> 3)
        out.append((doors.shapes[col + 3], x, t.yb1011[idx] - sh, False, clip))
        if button:
            out.append((button[0], button[1] + xbase, button[2], False, clip))
    return out


THROWN, FLAMES = 38, 50       # (step N5h) the pictures of the things in flight and of Burning Hands' flames


class Items:
    """the items on a level's floor and their pictures. The records are ITEM.DAT's (a new game) or a save's
    (offset 05F2h, 500 of 14 bytes, whitepaper 5.11.1); RebuildItemList (ovl3:0951) puts each item of the
    level with a positive cell in its cell's ring, in item order (InsertListItem: item 0 never), and
    DrawSlotItems walks a ring from its oldest, so a cell's items draw in item order. The pictures are
    LoadItemSheets': ITEML1's 14 rows and ITEMS1's 23 (rows 15 on of the same table), four sizes each"""

    def __init__(self, lv, save: bytes | None = None):
        t = tables()
        if save:
            raw, n = save[0x05F2:0x05F2 + 7000], 500
        else:
            data = find("ITEM.DAT", lv)
            n = struct.unpack_from("<H", data, 0)[0]
            raw = data[2:2 + 14 * n]
        self.recs = {}
        self.cells: dict[int, list[int]] = {}
        for i in range(1, n):
            r = raw[14 * i:14 * (i + 1)]
            icon, pos = r[3], r[5] - 256 if r[5] > 127 else r[5]
            key, level = struct.unpack_from("<h", r, 6)[0], r[12] - 256 if r[12] > 127 else r[12]
            self.recs[i] = (icon, pos)
            if level == lv.n and key > 0:
                self.cells.setdefault(key, []).append(i)
        self.pictures = {}
        for name, rows, pos, size, base in (("ITEML1", 14, t.pos_l1, t.size1, 0), ("ITEMS1", 23, t.pos_s1, t.size2, 15)):
            page, _ = wwfmt.unpack(find(name + ".CPS", lv))
            for i in range(rows):
                self.pictures[base + i] = [Shape(page, pos[i][0], pos[i][1] + t.cell_dx[j], *size[j]) for j in range(4)]
        # (step N5h) THROWN's twelve rows, cut as ITEMS1's (gThrownIcons), the things in flight: pictures 38 to 49;
        # and its three flames (gFlameShapes, Burning Hands): picture 50, its fourth size the third again
        page, _ = wwfmt.unpack(find("THROWN.CPS", lv))
        for i in range(12):
            self.pictures[THROWN + i] = [Shape(page, t.pos_s1[i][0], t.pos_s1[i][1] + t.cell_dx[j], *t.size2[j])
                                         for j in range(4)]
        fl = [Shape(page, 0x10, y, w, 0x18) for y, w in ((0, 4), (0x18, 4), (0x30, 3))]
        self.pictures[FLAMES] = fl + [fl[2]]


class Floor(Items):
    """a level's floor as the rules keep it (step N5b6, src/rules/floor.c): each cell's items in a circular list of
    the item records, its head per cell, made by RebuildItemList (ovl3:0951: each item of the level on a cell, in
    item order, InsertListItem) and changed by InsertListItem and RemoveListItem (0BD2:01D0, 02B9); `cells` is each
    cell's items as DrawSlotItems (ovl4:0AD0) walks them, from the head's previous item by the next links"""

    def __init__(self, lv, save: bytes | None = None):
        super().__init__(lv, save)
        level_items = self._cells
        self.heads, self.nxt, self.prv, self.pos = {}, {}, {}, {}
        for i in sorted(f for fs in level_items.values() for f in fs):
            key = next(c for c, fs in level_items.items() if i in fs)
            self.insert(key, i, self.recs[i][1])

    def insert(self, cell: int, item: int, tag: int):
        """InsertListItem: the item first in the cell's list, at cell position `tag`"""
        if not item:
            return
        self.pos[item] = tag
        self.recs[item] = (self.recs[item][0], tag)
        head = self.heads.get(cell, 0)
        if not head:
            self.nxt[item] = self.prv[item] = item
        else:
            tail = self.prv[head]
            self.nxt[item], self.prv[item] = self.nxt[tail], tail
            self.nxt[tail] = item
            self.prv[head] = item
        self.heads[cell] = item

    def remove(self, cell: int, key: int) -> int:
        """RemoveListItem with target -1: the first item at cell position `key` from the head, unlinked; 0 none"""
        head = self.heads.get(cell, 0)
        item, first = head, True
        while head and (item != head or first):
            if self.pos[item] == key:
                link, nx = self.prv[item], self.nxt[item]
                self.nxt[link], self.prv[nx] = nx, link
                if self.heads[cell] == item:
                    self.heads[cell] = nx
                if self.heads[cell] == item:
                    self.heads[cell] = 0
                return item
            first, item = False, self.nxt[item]
        return 0

    @property
    def cells(self):
        if not hasattr(self, "heads"):
            return self._cells
        out = {}
        for c, h in self.heads.items():
            if not h:
                continue
            start = item = self.prv[h]
            order = []
            while True:
                order.append(item)
                item = self.nxt[item]
                if item == start:
                    break
            out[c] = order
        return out

    @cells.setter
    def cells(self, v):
        self._cells = v


class Monsters:
    """a level's monsters: the two kinds' shapes (the INF's two loads, LoadLevel: a loader, 0 A, 1 B, 2 C,
    or -1 none, and a 12-byte name, to shapes 0 and 18) and the 30 records (struct Monster, 28 bytes)"""

    def __init__(self, lv, records: list[bytes] | None = None):
        t = tables()
        inf = lv.inf
        p = 2 + 12 + 0x18 + 4 + 5
        self.loaded = [None] * 36
        for dest in (0, 0x12):
            kind = inf[p] - 256 if inf[p] > 127 else inf[p]
            name = inf[p + 1:p + 13].split(b"\0")[0].decode()
            p += 13
            if kind == -1:
                continue
            page, _ = wwfmt.unpack(find((name + "1" if kind == 2 else name) + ".CPS", lv))
            for i, (col, y, cols, rows) in enumerate(t.mon_rects[kind]):
                self.loaded[dest + i] = RawShape.cut(page, col, y, cols, rows)
        self.recs = records or []
        self._sizes = {}

    def shape(self, n: int, steps: int) -> RawShape:
        """gMonsterShapes[n] (= the loaded shape n - 1) shrunk `steps` times"""
        key = (n, steps)
        if key not in self._sizes:
            sh = self.loaded[n - 1]
            for _ in range(steps):
                sh = sh.shrink()
            self._sizes[key] = sh
        return self._sizes[key]

    @staticmethod
    def from_inf(lv) -> list[bytes]:
        """a new level's records: LoadLevel's 30 of 14 bytes after the timers (index, kind, cell, place,
        facing, type, alternate shapes, mode, timer, two drops) through InitMonster (08E6:131D): a record
        with cell 0 stays empty; struct Monster's fields the view reads, the rest 0"""
        inf = lv.inf
        p = 2 + 12 + 0x18 + 4 + 5 + 13 + 13
        while inf[p] != 0xFF:
            p += 2
        p += 1
        recs = [bytes(28)] * 30
        for _ in range(30):
            idx, _kind, cell, pos, orient, typ, alt, mode = struct.unpack_from("<BBhBBBBB", inf, p)
            p += 14
            if cell == 0:
                continue
            r = bytearray(28)
            r[0] = typ
            struct.pack_into("<h", r, 2, cell)
            r[4], r[5], r[7], r[8] = pos, orient, alt, mode
            recs[idx] = bytes(r)
        return recs

    @staticmethod
    def inf_raw(lv):
        """(step N5d) LoadLevel's speed pairs (group, ticks), 0FFh-ended, and its 30 records of 14 bytes as the file
        has them (index, kind, cell, place, facing, type, alternate shapes, mode, timer, two drops)"""
        inf = lv.inf
        p = 2 + 12 + 0x18 + 4 + 5 + 13 + 13
        q = p
        while inf[p] != 0xFF:
            p += 2
        pairs = bytes(inf[q:p + 1])
        p += 1
        return pairs, [bytes(inf[p + 14 * i:p + 14 * (i + 1)]) for i in range(30)]

    def count(self, cell: int) -> int:
        return sum(1 for r in self.recs if struct.unpack_from("<h", r, 2)[0] == cell and cell != 0)


def monster_draws(lv, mons: Monsters, cells, d, slot):
    """DrawSlotMonsters: the (shape, x, y, flipped) it draws for one slot, the far half first"""
    t = tables()
    steps = t.mon_shrink[t.slot_row[slot]]
    arr = [None] * 5
    for r in mons.recs:
        if struct.unpack_from("<h", r, 2)[0] == cells[slot]:
            arr[t.mon_order[d * 5 + r[4]]] = r
    out = []
    for r in arr:
        if r is None:
            continue
        typ = t.mon_types[r[0]]
        table = t.mon_mirror if typ[0x0E] & 2 else t.mon_frames
        sprite = table[(r[6] << 4) + d * 4 + r[5]]
        if steps == 0:
            if r[10] == 0xFE:
                sprite = 5
            elif r[10] == 0xFF:
                sprite = 6
        n = abs(sprite) + (0x12 if r[7] else 0)
        sh = mons.shape(n, steps)
        base = t.rel_pos[d * 4 + r[4]] if r[4] != 4 else 4
        k = slot * 5 + base
        x, y = t.posx[k] + 0x58, t.posy[k] + 0x7F
        if typ[0x15] == 1 and (abs(sprite) == 1 or abs(sprite) > 3):
            y += t.mon_yadj[steps]
        x -= sh.w >> 1
        y -= sh.h
        x += (r[0x17] & 0xF0) >> 4
        y += r[0x17] & 0x0F
        out.append((sh, x, y, sprite < 0))
    return out


class Flight:
    """(step N5h) a thing in flight as DrawSlotProjectiles reads its record (gProjectiles, ds:DD2C: 18 bytes; the rules'
    struct Flight): +00 active (1 an item, 2 a spell), +04 its cell, +06 its quarter, +07 its heading, +08 the item, +0A
    the spell's THROWN row (an item's: its type), +0C its flags"""

    def __init__(self, raw: bytes, big=False):
        e = ">" if big else "<"
        self.active = raw[0]
        self.cell = struct.unpack_from(e + "h", raw, 4)[0]
        self.m06, self.dir = raw[6], raw[7]
        self.item = struct.unpack_from(e + "h", raw, 8)[0]
        self.m0a = raw[10] - 256 if raw[10] > 127 else raw[10]
        self.m0c = raw[12]


def flight_draws(lv, flights, items: Items, cells, d, slot):
    """DrawSlotProjectiles (ovl4:19C4): the (picture, size, x, y, flipped) it draws for one slot, nearer last: each
    record in the slot's cell in the place gProjectileDrawOrder gives its quarter for the facing (a later record over
    an earlier); its picture an item's THROWN row seen from behind or in front (gItemThrownShape), else the item's
    floor picture (flipped when it flies to the party's right), nudged right when that picture is ITEMS1's width; a
    spell's its THROWN row (gProjectileFlip), centred on the slot when its flags have bit 6. Not drawn behind a wall
    with a picture that is not see-through (gWallTypeFlags bit 7). The clip is the view (region 5)"""
    t = tables()
    tile = lv.side(cells[slot], (d + 2) & 3)
    if lv.vmp_set[tile] != 0 and not (lv.flags[tile] & 0x80):
        return []
    arr = [None] * 5
    for f in flights:
        if f.active and f.cell == cells[slot]:
            arr[t.fly_order[d * 5 + (f.m06 & 3)]] = f
    out = []
    for f in arr:
        if f is None:
            continue
        base = t.rel_pos[d * 4 + (f.m06 & 3)]
        x = t.fly_x[slot * 4 + base]
        y = t.fly_y[t.slot_row[slot] * 4 + base]
        k = t.fly_frame[slot * 4 + base]
        if k < 0:
            continue
        if f.active == 1:
            kind = t.pic_index[items.recs[f.item][0]]
            side = 0 if f.dir == d else (1 if f.dir == d ^ 2 else -1)
            if side != -1 and t.thrown_shape[kind + side * 0x2D] != -1:
                p = THROWN + t.thrown_shape[kind + side * 0x2D]
                fl = t.fly_flip[f.dir * 4 + f.m06]
            else:
                p, fl = kind, int(f.dir == ((d + 1) & 3))
            if items.pictures[p][k].w // 8 == t.fly_fixw[k]:
                x += t.fly_fixx[k]
        else:
            p = THROWN + f.m0a
            fl = t.fly_flip[f.dir * 4 + f.m06]
            if f.m0c & 0x40:
                sh = items.pictures[p][k]
                x = t.posx[slot * 5 + 4] + 0x58 - ((sh.w // 8) << 3 >> 1)
                y = 0x2C - (sh.h >> 1)
        out.append((p, k, x, y, bool(fl)))
    return out


def item_draws(lv, items: Items, cells, d, slot, clip, spans):
    """DrawSlotItems: the (shape, x, y, clip, item) it draws for one slot; spans(s) is a slot's span (the
    items in front of a door are clipped to gItemClipSlot's)"""
    t = tables()
    front = (d + 2) & 3
    tile = lv.side(cells[slot], front)
    flags = 0x80 if slot == 0x10 else lv.flags[tile]
    if lv.vmp_set[tile] != 0 and not (flags & 0x80):
        return []
    out = []
    row = t.slot_row[slot]
    for field in items.cells.get(cells[slot], ()):
        icon, pos = items.recs[field]
        is8 = pos == 8
        if not (is8 or pos < 4):
            continue
        sprite = 4 if is8 else t.rel_pos[d * 4 + (pos & 3)]
        k = slot * 5 + sprite
        x = t.posx[k] + 0x58
        if is8:
            x, y, sprite = t.center_x[slot], t.niche_y[row], 0
        else:
            y = t.posy[k] + 0x7C
        frame = t.scale[row * 4 + sprite]
        c = clip
        if (flags & 8) and sprite < 2 and frame != 0:
            ss = t.clip_slot[slot]
            if ss != -1:
                c = spans(ss)
            y -= 4
        if frame >= 0:
            sh = items.pictures[t.pic_index[icon]][frame]
            x -= sh.w >> 1
            x += t.jitter[field & 7] * 2
            y -= sh.h
            y += t.jitter[(field >> 1) & 7]
            out.append((sh, x, y, c, field))
    return out


def view_cells(cell: int, d: int):
    return [(cell + nb.VIEW_CELL_OFFSETS[d * 18 + i]) & 0x3FF for i in range(18)]


def span(lv, cells, front, slot):
    """ComputeViewSpan: the slot's visible columns [left, right)"""
    t = tables()
    left, right = 0, VIEW_RIGHT
    for i in range(18):
        heading = lv.side(cells[i], front)
        if not (lv.flags[heading] & 8):
            adjust = t.span_wall[slot * 18 + i]
            if lv.vmp_set[heading] == 0 or adjust == ADJUST_SKIP:
                continue
            if adjust == ADJUST_EMPTY:
                left, right = VIEW_RIGHT, 0
                break
            if adjust > 0 and right > adjust:
                right = adjust
            if adjust < 0 and -adjust > left:
                left = -adjust
        else:
            j = (slot * 18 + i) * 2
            if t.span_door[j] > left:
                left = t.span_door[j]
            if t.span_door[j + 1] < right:
                right = t.span_door[j + 1]
        if right < left:
            break
    return left, right


def draw_shape(view, shape: Shape, x, y, clip, flipped=False, out=None, flip=None, fv=0):
    """DrawShapeClipped and DrawShapeClippedFlipped into a 176 by 120 view, clipped to columns clip;
    out, when given, collects (x, y, index) of every pixel drawn; flip, when given, takes fv at every
    pixel drawn (the dither's line parity flipped there: a sprite dithered from its own top line)"""
    x &= -2
    x0, x1 = clip[0] * 8, clip[1] * 8
    y0, y1 = (clip[2], clip[3]) if len(clip) == 4 else (0, 120)
    for r in range(shape.h):
        yy = y + r
        if not (y0 <= yy < y1 and 0 <= yy < 120):
            continue
        for c in range(shape.w):
            v = shape.px[r * shape.w + (shape.w - 1 - c if flipped else c)]
            if v is None:
                continue
            xx = x + c
            if x0 <= xx < x1:
                view[yy * 176 + xx] = v
                if flip is not None:
                    flip[yy * 176 + xx] = fv
                if out is not None:
                    out.append((xx, yy, v))


def decorations(lv, dec: Decor, cells, sides, parity, slot):
    """DrawSlotDecorations: the (shape, x, y, flipped) it draws for one slot, in order (face B, then A)"""
    t = tables()
    out = []
    for face in (2 * slot + 1, 2 * slot):
        side = t.faces[face]
        if side is None:
            continue
        out += face_draws(lv, dec, lv.side(cells[slot], sides[side]), slot, face, parity)
    return out


def face_draws(lv, dec: Decor, kind, slot, face, parity):
    """one face of DrawSlotDecorations (face 2 * slot + 1 is its first, B; 2 * slot its second, A) for a wall
    type: the (shape, x, y, flipped) of its chain, in order"""
    t = tables()
    out = []
    if True:
        n = dec.head[kind]
        while n > 0:
            n -= 1
            w = dec.walls[n]
            delta = t.wall_off[face]
            if face == 2 * slot and ((w.flags & 1) or ((w.flags & 2) and parity)):
                delta = -delta
            seg = abs(delta) - 1
            spr = w.cells[seg]
            if spr != 0xFF:
                sh = dec.shapes[spr]
                bias = 0
                if face == 2 * slot:
                    bias = t.posx[slot * 5 + 4] if w.flags & 4 else t.xbias[slot]
                if delta >= 0:
                    x = w.x[seg] + bias
                else:
                    x = 0xB0 - w.x[seg] + bias - sh.w
                out.append((sh, x, w.y[seg], delta < 0))
            n = w.next
    return out


def model_slots(lv, dec: Decor, cell: int, d: int, view: list[int], record=None, doors: Doors | None = None,
                items: Items | None = None, flip=None, mons: Monsters | None = None, flights=()):
    """DrawViewSlots over a view the walls are drawn in (nbake.model_view): the decorations and, with
    doors, the doors' leaves, in place. record(slot, clip, draws), when given, is told each slot drawn"""
    t = tables()
    cells = view_cells(cell, d)
    sides = {"front": (d + 2) & 3, "right": (d + 1) & 3, "left": (d + 3) & 3}
    parity = ((cell >> 5) + (cell & 31) + d) & 1
    for i in range(18):
        slot = t.draw_order[i]
        clip = span(lv, cells, sides["front"], slot)
        if clip[1] < clip[0]:
            continue
        draws = decorations(lv, dec, cells, sides, parity, slot)
        for sh, x, y, fl in draws:
            draw_shape(view, sh, x, y, clip, fl, flip=flip, fv=2 if fl and DECOR_MIRROR else 0)
        if items and cells[slot] in items.cells:
            for sh, x, y, c, _ in item_draws(lv, items, cells, d, slot, clip,
                                             lambda s: span(lv, cells, sides["front"], s)):
                draw_shape(view, sh, x & -2, y, c, flip=flip, fv=y & 1)   # dithered from its own top
        heading = lv.side(cells[slot], sides["front"])
        if doors and slot < 15 and lv.flags[heading] & 8:
            for sh, x, y, fl, dclip in door_draws(lv, doors, dec, heading, slot, clip):
                draw_shape(view, sh, x, y, dclip, fl, flip=flip, fv=2 if fl and DECOR_MIRROR else 0)
        if mons and slot < 15 and mons.count(cells[slot]) & 7:
            for sh, x, y, fl in monster_draws(lv, mons, cells, d, slot):
                # dithered from its own top line; mirrored, drawn from the unmirrored sprite (nbake.blit_sprite), so
                # with the dither's columns the other way round
                draw_shape(view, sh, x & -2, y, clip, fl, flip=flip, fv=(y & 1) | (2 if fl else 0))
        if flights and items:                   # (step N5h) DrawSlotProjectiles: clipped to the view only
            for p, k, x, y, fl in flight_draws(lv, flights, items, cells, d, slot):
                draw_shape(view, items.pictures[p][k], x & -2, y, (0, 22), fl, flip=flip,
                           fv=(y & 1) | (2 if fl else 0))
        if record:
            record(slot, clip, draws)
    return view


def full_view(lv, dec, cell, d, doors=None, items=None, mons=None):
    v = nb.model_view(lv, nb.model_map(lv, cell, d))
    return model_slots(lv, dec, cell, d, v, doors=doors, items=items, mons=mons)


if __name__ == "__main__":
    lv = nb.Level(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    dec = Decor(lv)
    print("nslots: level %d: %d wall records, %d shapes, %d wall types with decorations"
          % (lv.n, len(dec.walls), len(dec.shapes), sum(1 for h in dec.head if h)))
    t = tables()
    print("draw order", t.draw_order)
    print("faces", t.faces)
    print("offsets", t.wall_off)
