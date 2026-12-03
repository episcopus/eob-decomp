#!/usr/bin/env python3
"""n1check.py: MAME's snapshots of step N1 against the baker's screens (scripts/n1.sh check).

  n1check.py SHOTS_DIR

SHOTS_DIR/shots.txt (lua/n1.lua) names each snapshot with the party's cell and facing as the program
had them. The expected screen is the baker's: the play screen through the level's palette set, and
the view from the native map of that cell and facing (tools/nbake.py, whose `check` proves that map
draws the model's view, and whose model tools/viewref.py proves against the host port). A snapshot is
640 by 239, the 320 by 200 picture from line 22 with each pixel doubled (ports/coco3/tools/viewcheck.py).
Every pixel of every snapshot must be the expected one. The party's moves are checked as well: each
cell and facing must be what the decomp's rule gives for the key from the one before (a POKE shot
is a cell and facing the harness set, to see the view at places the walk does not reach).
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nbake as nb  # noqa: E402
import npal  # noqa: E402
import nslots  # noqa: E402
from gime import GAMUT  # noqa: E402
from PIL import Image  # noqa: E402

TOP = 22
# (step N6) a level script's effect the model does not draw, on a step of the walk: (level, cell) and what it is. Only a
# difference inside the view there is put down to it, and it is reported apart, never as the same
# (step N6c) the stairs (lua/n1.lua N1_STAIRS, last in the session): on level 1 at cell 753 facing east, UP onto the stairs
# (754: its script, at 02CFh, LOAD LEVEL to level 2, cell 755, facing east), F1 twice, UP onto level 2's stairs up (754,
# facing west: its script, at 03F7h, to level 1, cell 753, facing west); the places each key leaves the party in. Level
# 1 comes back as it was left (LEVELS.TMP), not as its file has it; each shot's view is compared
STAIRS = ("1:753:1:UP,F1,F1,UP", ((2, 755, 1), (2, 755, 0), (2, 755, 3), (1, 753, 3)))
# (step N7b) lua/n1.lua's N1_SCRIBE: member 0's two hands made scrolls of spells 1 and 2 (Armor, Burning Hands), which
# member 3's book (the fixture's 26Ch) lacks
SCRIBE = "0:0:1 0:1:2"
# (step N7c4) the portal the main session opens (lua/n1.lua N1_PORTAL: level, the cell before it, the facing, the stone's
# type and value): level 2's (cell 39's south face, wall type 68; its script at 1B3Eh: a stone of type 37 value 7 held,
# CallOverlayOp 8, then LOAD LEVEL 7, cell 910, facing 3)
PORTAL = "2:71:0:37:7"
# (step N7c4b) the ending (lua/n1.lua N1_ENDING, last in the main session: level, cell, facing, monster, its cell, the
# game flags ORed): level 12's cell 540 (its script at 0765h, on entering: a monster on cell 572, SET FLAG game 12,
# CallOverlayOp 9), monster 0 put on 572; the flags of the eleven other Beholder Bonuses (1 to 11), so WinnerPanel
# shows the password
ENDING = "12:540:2:0:572:0ffe"
# (step N7c1) the event panels the main session opens (lua/n1.lua N1_PANELS: level, the panel's cell, the facing, the
# keys): level 4's injured dwarf (TemplePanel: Talk, then the confirm keys: Tend his wounds, yes, Taghor joins);
# level 5's Armun (GiveItemPanel: Hear proposal, Help him, yes, Dohrum joins; the script asks the party to face 1)
PANELS = "4:432:0:66,2B 5:335:1:"
SCRIPT_DRAWN = {
    (9, 445): "the thieves' hall trap: level 9's script at 1011h (cell 445, on entering) throws a dart from cell 413",
    (5, 335): "Armun's panel (GiveItemPanel's QueueItem: six rations and the medallion on the party's cell), which the "
              "model's floor, the save's, lacks (step N7c3)",
}
MSG_LINES, MSG_BYTES = range(176, 200), 144     # the message window and its frame: x 0 to 287 (nui.MSG_AREA)


def expect_move(lv, cell, d, key, mons=()):
    """the party after a key (src/kern/n1.asm's act, which is the PC's MoveForward and the others over StepIfOpen):
    the level, the cell, the facing; `mons` the level's monster records (step N5d: a cell with one refuses it)"""
    if key == "SPACE":                  # (step N6d: ActivateWallAhead, the rules': the party stays)
        return lv.n, cell, d
    if key in ("N", "P"):
        n = lv.n % 12 + 1 if key == "N" else (lv.n + 10) % 12 + 1
        c, dd = nb.start_cell(nb.Level(n))
        return n, c, dd
    return (lv.n,) + _move(lv, cell, d, key, mons)


def _move(lv, cell, d, key, mons=()):
    if key not in ("F1", "F2", "UP", "DOWN", "LEFT", "RIGHT"):
        return cell, d
    if key == "F1":
        return cell, (d + 3) & 3
    if key == "F2":
        return cell, (d + 1) & 3
    h = (d + {"UP": 0, "DOWN": 2, "LEFT": 3, "RIGHT": 1}[key]) & 3
    t = (cell + nb.DIR_CELL_OFFSET[h]) & 0x3FF
    if lv.flags[lv.side(t, (h + 2) & 3)] & 1 and not any(struct.unpack_from("<h", r, 2)[0] == t for r in mons):
        return t, d
    return cell, d


def ui_screen(b, d, game=None) -> bytes:
    """the play screen as the program draws it around the view (step N4a): the model's party blocks
    (tools/nui.py, the fixture save's party, or `game`) and DrawCompass for facing d, through the colour
    rule (npal.convert_ui: INVENT's panel art and the solid colours by solid_slot's two rules, the shapes by
    picture_slot)"""
    import nui
    page, kind = nui.party_page(b.lv, SAVE, facing=d, game=game)
    return npal.convert_ui(page, kind, b.lv.cols, b.top, b.bottom, b.view)


def main(argv) -> int:
    global CARRY_ICON, SAVE
    shots = Path(argv[1])
    if argv[2:3] == ["--save"]:                 # (step N7e) a session from another save (tools/nexit.py's legs)
        SAVE = Path(argv[3]).read_bytes()
    play = nb.playfield_page()
    levels = {}
    bad = moves = scripted = 0
    rows = [ln.split() for ln in (shots / "shots.txt").read_text().splitlines() if ln.strip()]
    if not rows:
        print("n1check: no snapshots")
        return 1
    prev = None
    import nui
    msg = nui.Page(play, nui.KIND_PICTURE)      # the message window (step N4b): the model's, along the session
    tw = nui.TextWindow(msg)
    msg_gime, msg_ver, ver = None, -1, 0
    mazes = {}
    monsters = {}
    screens = {}
    clicker = nui.Game(nb.Level(1), SAVE)       # gInventoryMember, MemberIs
    nui.decay_food(clicker)                   # the first pass's effects (step N5c): the food's first point, as on the PC
    base_bars = clicker.bar_graphs_on
    clicks = 0
    tails = []                                # the frames' tails a close of the inventory left (step N4d)
    stairs_k, by_stairs = 0, set()
    boxes, saved_at = 0, None
    titles = 0
    tmoff = False
    for row in rows:
        name, cell, d, n = row[:4]
        cell, d, n = int(cell), int(d), int(n)
        tsel = next((e[3:] for e in row[4:] if e.startswith("TS=")), None)
        if tsel is not None:                    # (step N7d1) the title, before the first level
            tptr = next((tuple(int(v) for v in e[3:].split(",")) for e in row[4:] if e.startswith("PT=")), None)
            if name.endswith("-M.png"):         # (step N9b) M: the mouse off, or on again
                tmoff = not tmoff
            bad += title_check(shots / name, tsel, None if tmoff else tptr)
            titles += 1
            continue
        if name.endswith("ENDED.png"):          # (step N7c4b) the view after the ending's slide: what the pictures set
            bad += ending_check(shots / name, play)
            continue
        if name.endswith("BOX.png"):            # (step N7a) the yes/no box and the message box: not modelled (looked
            boxes += 1                          # at: the PC's AskYesNo and ShowMessageBox, src/rules/camp.c)
            continue
        if name.endswith(("SAVED.png", "LOADED.png", "QUITNO.png")):    # (step N7a) a load puts the party back
            if name.endswith("SAVED.png"):
                saved_at = (n, cell, d)
            elif (n, cell, d) != saved_at:
                moves += 1
                print("n1check: %s: the party is on level %d at %d facing %d, the save's place %s"
                      % (name, n, cell, d, saved_at))
        stairs = name.endswith("STAIRS.png")
        if name.endswith("WALL.png"):           # (step N6d) the door ahead toggled by its handler (StepDoor: the door
            lvw = levels[n].lv if n in levels else nb.Level(n)    # cell's two faces, from its closed type to + 4)
            dc = nslots.view_cells(cell, d)[13]
            slot = 0 if lvw.flags[lvw.side(dc, 0)] & 8 else 1
            k = lvw.side(dc, slot)
            base = nslots.tables().step_base[k]
            t = base + 4 if k == base else base
            lvw.maze[dc * 4 + slot] = t
            lvw.maze[dc * 4 + slot + 2] = t
            if prev is not None and prev != (n, cell, d):
                moves += 1
                print("n1check: %s: the party is on level %d at %d facing %d, before it %s" % (name, n, cell, d, prev))
        if stairs:
            if (n, cell, d) != STAIRS[1][stairs_k]:
                moves += 1
                print("n1check: %s: the party is on level %d at %d facing %d, the stairs' rule says %d, %d, %d"
                      % (name, n, cell, d, *STAIRS[1][stairs_k]))
            stairs_k += 1
            if prev is not None and prev[0] != n:
                by_stairs.add(prev[0])
        if n not in levels:
            levels[n] = nb.Baked(n, play)
            levels[n].floor = nslots.Floor(levels[n].lv, SAVE)     # the rules' floor (step N5b6)
            mazes[n] = bytes(levels[n].lv.maze)
            monsters[n] = list(levels[n].decor.mons.recs)
        b = levels[n]
        b.flights = ()                        # (step N5h) none in flight but in a FLY shot (Y=)
        if prev is not None and prev[0] != n and not (stairs and n in by_stairs):
            b.lv.maze[:] = mazes[n]           # a level's pack read again: its maze and monsters as the file has them
            b.decor.mons.recs = list(monsters[n])
            b.floor = nslots.Floor(b.lv, SAVE)    # and its floor rebuilt (RebuildItemList: the save's, as the
                                                  # clicks that change it come after the last level change)
        game = None
        ptr = jreq = click = inv = info = sel = camp = burst = brows = flash = kpress = None
        smode = 0
        closed = False
        mode = 1
        for e in row[4:]:
            if e.startswith("G="):            # a CARRY shot: the rules' SetMouseItem (step N5b2): the item's
                import nui                    # name and " taken." printed, the pointer its icon
                it = int(e[2:])
                cg = nui.Game(b.lv, SAVE)
                CARRY_ICON = nui.s8(cg.items[it][3]) if it else 0
                clicker.mouse_item = it               # (the clicks after it carry it: N1_DROPS, step N5b6)
                if it:
                    tw.draw(nui.item_name(cg, it) + b" taken.\r")
                    ver += 1
                continue
            if e.startswith("I="):            # an INV shot: the harness set the inventories and opened member S's
                inv = bytes.fromhex(e[2:])
                continue
            if e.startswith("F="):            # and the character information, and showed page Q
                info = bytes.fromhex(e[2:])
                continue
            if e.startswith("Q="):
                mode = int(e[2:])
                continue
            if e.startswith("S="):
                sel = int(e[2:])
                continue
            if e == "X":                      # an INVX shot: and closed it
                closed = True
                continue
            if e.startswith("A="):            # the pointer, as the program had it (step N4c)
                ptr = tuple(int(v) for v in e[2:].split(","))
                continue
            if e.startswith("J="):            # a CLICK shot: the stick the harness set, and what the program did
                jreq = tuple(int(v) for v in e[2:].split(","))
                continue
            if e.startswith("C="):
                click = e[2:]
                continue
            if e.startswith("KP="):           # (step N5b7) a KEY shot: the CoCo key pressed and its modifiers
                kpress = tuple(int(v) for v in e[3:].split(","))
                continue
            if e.startswith("SM="):           # (lists 2a, 3a) the spell panel's mode the harness set for the click
                smode = int(e[3:])
                continue
            if e.startswith("K="):            # and the camp menu's state after it (step N4f)
                camp = tuple(int(v) for v in e[2:].split(":"))
                continue
            if e.startswith("T="):            # a TEXT shot: the harness had the program print a string
                tw.draw(bytes.fromhex(e[2:]))
                ver += 1
                continue
            if e.startswith("P="):            # a PARTY shot: the harness set the program's party table
                import nui
                game = nui.Game(b.lv, SAVE).from_table(bytes.fromhex(e[2:]))
                continue
            if e.startswith("M="):            # a MONS shot: the harness set the level's monsters
                b.decor.mons.recs = from_engine(bytes.fromhex(e[2:]))
                continue
            if e.startswith("B="):            # (step N5h) a BURST shot: its slot, mode, pass and THROWN row
                burst = tuple(int(v) for v in e[2:].split(","))
                continue
            if e.startswith("X="):            # (step N5h) a FLASH shot: what, the member, the pass, the members, the mode
                flash = tuple(int(v) for v in e[2:].split(","))
                continue
            if e.startswith("R="):            # and its particles' rows before the first pass
                brows = bytes.fromhex(e[2:])
                continue
            if e.startswith("Z="):            # (step N5h) and the rules' post (F_LIST: the low RAM at $0100)
                continue
            if e.startswith("Y="):            # (step N5h) a FLY shot: the rules' things in flight
                y = bytes.fromhex(e[2:])
                b.flights = [nslots.Flight(y[18 * i:18 * (i + 1)], big=True) for i in range(10)]
                continue
            if e.startswith("L="):            # (step N5d) the rules' monsters, as they changed
                b.decor.mons.recs = from_engine(bytes.fromhex(e[2:]))
                continue
            dc, ds, k = (int(v) for v in e.split(":"))   # a DOOR shot: the harness set a wall type in the maze
            b.lv.maze[dc * 4 + ds] = k
        lv, top, bottom = b.lv, b.top, b.bottom
        if click is not None:
            clicks += 1
            bt, csel, called, mode = click.split(":")
            called = [int(v) for v in called.split(".")] if called else []
            plv, pc, pd = prev
            if kpress is None and ptr != nui.stick_pointer(*jreq):
                moves += 1
                print("n1check: %s: the pointer is at %s, the stick %s puts it at %s" % (name, ptr, jreq, nui.stick_pointer(*jreq)))
            was = clicker.panel_mode
            if kpress is not None:              # (step N5b7) a key through the nodes (src/rules/keys.c)
                incamp = clicker.camp is not None
                code = nui.key_code(kpress[0] * 8 + kpress[1], bool(kpress[2] & 1), bool(kpress[2] & 2), camp=incamp)
                want_calls, move = [], None
                if incamp:                      # (the camp's loop: src/kern/menu.asm mkey)
                    if code:
                        nui.camp_pass(clicker, ptr[0], ptr[1], key=code)
                        if clicker.camp is not None:    # (and the loop's next pass: the menu asked for built)
                            nui.camp_pass(clicker, ptr[0], ptr[1])
                elif code:
                    clicker.floor, clicker.lv = levels[plv].floor, levels[plv].lv
                    clicker.cell, clicker.dir = pc, pd
                    want_calls = nui.dispatch_key(nui.screen_nodes(clicker), clicker, code)
                if not incamp and clicker.camp is not None:
                    nui.camp_pass(clicker, ptr[0], ptr[1])
            elif bt == "0" or clicker.camp is not None:     # a move, or the camp menu's loop up (step N4f)
                want_calls, move = [], None
                nui.camp_step(clicker, "move" if bt == "0" else "click", ptr[0], ptr[1], int(bt))
            else:
                if sel is not None:             # (N1_DROPS: the member the harness's checks left selected)
                    clicker.inventory_member = sel
                clicker.floor, clicker.lv, clicker.cell, clicker.dir = levels[plv].floor, levels[plv].lv, pc, pd
                clicker.spell_panel = smode
                if smode == 1 and clicker.panel_mode != 2 and any(m.hit(*ptr) for m in nui.spell_nodes()):
                    raise SystemExit("n1check: %s: a press on the spell panel (the rules', not modelled)" % name)
                want_calls, move = nui.dispatch_click(nui.screen_nodes(clicker), clicker, ptr[0], ptr[1], int(bt),
                                                      nui.wall_ahead_handler(levels[plv].lv, pc, pd))
                if clicker.camp is not None:
                    nui.camp_pass(clicker, ptr[0], ptr[1])
            if was and not clicker.panel_mode:
                tails = clicker.tails
            kc = clicker.camp
            want_camp = (0, 0, 0) if kc is None else (1, kc.cur, 255 if kc.lit is None else kc.lit)
            if camp is not None and (camp[0], camp[1] if camp[0] else 0, camp[2] if camp[0] else 0) != want_camp:
                moves += 1
                print("n1check: %s: the camp is %s, the rule: %s" % (name, camp, want_camp))
            want = expect_move(levels[plv].lv, pc, pd, move, levels[plv].decor.mons.recs) if move else prev
            if (called != want_calls or int(csel) != clicker.inventory_member or want != (n, cell, d)
                    or int(mode) != clicker.panel_mode):
                moves += 1
                print("n1check: %s: button %s at %s called nodes %s, member %s, mode %s, the party %s; the rule: %s, %d, %d, %s"
                      % (name, bt, ptr, called, csel, mode, (n, cell, d), want_calls, clicker.inventory_member,
                         clicker.panel_mode, want))
            if move in ("UP", "DOWN", "LEFT", "RIGHT"):
                tw.draw(nui.WALK_STEP if want[1] != pc else nui.WALK_BLOCKED)
                ver += 1
            for said in clicker.msgs:           # what the rules printed (step N5b3: a hand's item taken; None: the
                if said is None:                # window cleared, step N5g's Rest Party)
                    tw.clear()
                else:
                    tw.draw(said)
                ver += 1
            clicker.msgs.clear()
            CARRY_ICON = nui.s8(clicker.items[clicker.mouse_item][3]) if clicker.mouse_item else 0
        elif prev is not None and not name.endswith(("POKE.png", "DOOR.png", "MONS.png", "PARTY.png", "TEXT.png", "CARRY.png",
                                                       "INV.png", "INVX.png", "MTEST.png", "FLY.png", "BURST.png", "FLASH.png", "KEY.png",
                                                       "STAIRS.png", "WALL.png", "WALLAT.png", "SAVED.png",
                                                       "MOVED.png", "LOADED.png", "QUITNO.png", "SCRIBED.png", "PANELED.png", "PORTALED.png")):
            key = name.split("-", 1)[1][:-4]
            want = expect_move(levels[prev[0]].lv, prev[1], prev[2], key, levels[prev[0]].decor.mons.recs)
            if want != (n, cell, d):
                moves += 1
                print("n1check: %s: the party is on level %d at %d facing %d, the rule says %d, %d, %d"
                      % (name, n, cell, d, *want))
            if key in ("UP", "DOWN", "LEFT", "RIGHT"):   # MoveParty's new line, or MoveBlocked's message
                tw.draw(nui.WALK_STEP if want[1] != prev[1] else nui.WALK_BLOCKED)
                ver += 1
        prev = (n, cell, d)
        if inv is not None:
            game.inv_from_table(inv)
            game.info_from_table(info)
            game.panel_mode, game.inventory_member = mode, sel
        if closed:
            tails = nui.tailed(game)
        if game is None and (clicker.panel_mode or tails or clicker.camp is not None
                             or clicker.bar_graphs_on != base_bars or clicker.dirty or clicker.mouse_disabled
                             or clicker.moving_member != -1 or [m.face for m in clicker.members] != list(range(6))):
            game = clicker                    # the clicks' state: the inventory, the tails, the camp, the bars
        if game is not None:
            game.tails = tails
            g = bytearray(ui_screen(b, d, game))
        else:
            if (n, d) not in screens:        # the play screen, the party's blocks and the compass of the facing
                screens[n, d] = ui_screen(b, d)
            g = bytearray(screens[n, d])
        if msg_ver != ver:
            msg_gime = npal.convert_ui(msg.pix, msg.kind, lv.cols, top, bottom, b.view, lines=MSG_LINES)
            msg_ver = ver
        for y in MSG_LINES:
            g[y * 160:y * 160 + MSG_BYTES] = msg_gime[y * 160:y * 160 + MSG_BYTES]
        v = b.native_gime(cell, d)
        for y in range(120 if game is None or game.camp is None else 0):    # the camp's window covers the view
            g[y * 160:y * 160 + 88] = v[y * 88:(y + 1) * 88]
        if burst is not None:                 # (step N5h) the burst, the pointer off the screen meanwhile
            import nfx
            b.fxc = bytes(top.index(npal.nearest(lv.cols[i], top)) for i in range(16))
            b.burst_row = burst[3]
            if burst[0] == 0xFF:
                nfx.cone_screen(b, g, cell, d, burst[2], brows)
            else:
                nfx.burst_screen(b, g, cell, d, burst[0], burst[1], burst[2], nslots.tables().slot_row[burst[0]],
                                 brows)
            ptr = None
        if flash is not None:                 # (step N5h) a flash or the flames, the pointer off meanwhile
            import nfx
            nfx.flash_screen(b, g, *flash)
            ptr = None
        if ptr is not None and not clicker.mouse_disabled:     # (step N9b: no pointer with the mouse off)
            pointer_over(g, b, *ptr)
        px = Image.open(shots / name).convert("RGB").load()
        diff = 0
        box = [320, 200, -1, -1]
        view_only = name.endswith(("MTEST.png", "FLY.png", "BURST.png", "STAIRS.png", "WALL.png", "WALLAT.png",
                                   "SAVED.png", "MOVED.png", "LOADED.png", "QUITNO.png", "SCRIBED.png",
                                   "PANELED.png", "PORTALED.png"))   # (step N5d) the monsters' check: its view (the party's blocks and the
        for y in range(120 if view_only else 200):  # messages are the clock's and the monsters' checks', not modelled)
            for x in range(176 if view_only else 320):
                b = g[y * 160 + x // 2]
                want = GAMUT[npal.band(y, top, bottom)[(b >> 4) if x % 2 == 0 else (b & 15)]]
                if px[2 * x, TOP + y] != want:
                    diff += 1
                    box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
        why = SCRIPT_DRAWN.get((n, cell)) if diff and box[2] < 176 and box[3] < 120 else None
        if why:
            print("n1check: %-14s level %2d cell %4d: %d pixels in the view are a script's, not modelled: %s"
                  % (name, n, cell, diff, why))
            scripted += 1
            continue
        bad += diff != 0
        if diff and os.environ.get("N1CHECK_DUMP"):          # the expected screen beside the shot, for a look
            npal.gime_png(bytes(g), top, bottom, Path(os.environ["N1CHECK_DUMP"]) / ("want-" + name))
        print("n1check: %-14s level %2d cell %4d (x %2d, y %2d) facing %d: %s" % (
            name, n, cell, cell & 31, cell >> 5, d, "the same" if diff == 0 else "%d pixels differ (x %d to %d, y %d to %d)"
            % (diff, box[0], box[2], box[1], box[3])))
    print("n1check: %d snapshots (%d of the title, %d clicks), %d differ from the baker's screen (%d more a script's "
          "drawing, %d the camp's boxes, not modelled), %d moves or clicks off the rule"
          % (len(rows), titles, clicks, bad, scripted, boxes, moves))
    return 1 if bad or moves else 0


def door_spec(n):
    """a place on level n with a door straight ahead (view slot 13's front side), and its family's five
    states, for lua/n1.lua's N1_DOORS: level:cell:dir:door cell:door side:k1,k2,..."""
    import nslots
    lv = nb.Level(n)
    t = nslots.tables()
    for cell in nb.sample_cells(lv, 400):
        for d in range(4):
            dc = nslots.view_cells(cell, d)[13]
            side = (d + 2) & 3
            k = lv.side(dc, side)
            if k < len(lv.flags) and lv.flags[k] & 8 and 3 <= k <= 22:
                base = t.step_base[k]
                return "%d:%d:%d:%d:%d:%s" % (n, cell, d, dc, side, ",".join(str(base + i) for i in (1, 2, 3, 4, 0)))
    return None


def saves_spec():
    """(step N7a) lua/n1.lua's N1_SAVES and N1_QUIT, "name=jx,jy ...": the stick's readings nearest the centres of the
    camp's icon (camp), Game Options (go), Load Game (load), Save Game (save), Quit Game (quit), the Game Options' Exit
    (oexit), the Camp's Exit (exit), and the yes/no box's Yes and No (yes, no: menu 5, buttons 32 and 33); (step N7b)
    Scribe Scrolls (scribe), member 3's portrait (mage) and the scroll list's first row (row); (step N7c3) Drop
    Character (drop) and member 5's portrait (fifth)"""
    import nui

    def reach(x0, y0, x1, y1):
        best = None
        for jx in range(64):
            for jy in range(64):
                x, y = nui.stick_pointer(jx, jy)
                if x0 <= x < x1 and y0 <= y < y1:
                    dd = (2 * x - x0 - x1) ** 2 + (2 * y - y0 - y1) ** 2
                    if best is None or dd < best[0]:
                        best = (dd, jx, jy)
        return best[1:]

    defs = nui.camp_tables()[1]
    camp = [n for n in nui.map_nodes() if n.callback == "camp"][0]
    out = ["camp=%d,%d" % reach(camp.x, camp.y, camp.x + camp.w, camp.y + camp.h)]
    for name, i in (("go", 5), ("load", 7), ("save", 8), ("quit", 10), ("oexit", 11), ("exit", 6), ("yes", 32),
                    ("no", 33), ("scribe", 3)):
        d = defs[i]
        out.append("%s=%d,%d" % ((name,) + reach(d.x, d.y, d.x + d.w, d.y + d.h)))
    # (step N7b) member 3's block in the member picker (its portrait) and Scribe Scrolls' first row (x 8, line 32h)
    out.append("mage=%d,%d" % reach(264, 65, 296, 90))
    out.append("row=%d,%d" % reach(8, 0x32, 0xB0, 0x3A))
    # (step N7c3) Drop Character (button 9) and member 5's block in the member picker (its portrait)
    d = defs[9]
    out.append("drop=%d,%d" % reach(d.x, d.y, d.x + d.w, d.y + d.h))
    out.append("fifth=%d,%d" % reach(264, 117, 296, 142))
    return " ".join(out)


def ending_model() -> list:
    """(step N7c4b) the view after EndingAnimation's slide as src/rules/ending.c draws it from NPCS.BIN's ending block
    (tools/nbake.py ending_block): 176 by 120 pixels, each a GIME colour index or None where the pictures leave the
    dungeon's view (the frames' sides and the lines above them, which the slide puts back as they were)"""
    blob = (Path(__file__).resolve().parent.parent / "build" / "n1" / "NPCS.BIN").read_bytes()
    first = struct.unpack_from("<H", blob, 30)[0] * 512
    at = [first + 512 * struct.unpack_from("<H", blob, first + 2 * k)[0] for k in range(29)]
    scr = [None] * (176 * 120)
    hidden = None
    for k, p in enumerate(at):
        if k == 10:
            hidden = list(scr)                  # (the view saved to the hidden screen: c_copy)
        while blob[p] != 0xFF:
            y, xb, n = blob[p:p + 3]
            p += 3
            if y & 0x80:
                y &= 0x7F
                for x in range(2 * xb, 2 * (xb + n)):
                    scr[y * 176 + x] = hidden[y * 176 + x]
                continue
            for q in range(n & 0x7F):
                if n & 0x80:
                    m, v = 0, blob[p]
                    p += 1
                else:
                    m, v = blob[p:p + 2]
                    p += 2
                for h, x in ((4, 2 * (xb + q)), (0, 2 * (xb + q) + 1)):
                    if (m >> h) & 15 == 0:
                        scr[y * 176 + x] = (v >> h) & 15
    return scr


def title_check(png: Path, sel: str, ptr=None) -> int:
    """(step N7d1) a title shot (lua/n1.lua: TS= the menu's selected row, or U the message of a load with no saved game;
    (step N7d4) PT= the pointer's place) against tools/nstart.py's model, every pixel: 1 when any differs"""
    import nstart
    g, pal = nstart.menu_gime(0 if sel == "U" else int(sel), unable=sel == "U", ptr=ptr)
    px = Image.open(png).convert("RGB").load()
    diff = 0
    box = [320, 200, -1, -1]
    for y in range(200):
        for x in range(320):
            v = g[y * 160 + x // 2]
            if px[2 * x, TOP + y] != GAMUT[pal[(v >> 4) if x % 2 == 0 else (v & 15)]]:
                diff += 1
                box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
    what = "the message" if sel == "U" else "row %s selected" % sel
    res = "the same" if diff == 0 else "%d pixels differ (x %d to %d, y %d to %d)" % (diff, box[0], box[2], box[1], box[3])
    print("n1check: %-14s the title, %s: %s" % (png.name, what, res))
    return 1 if diff else 0


def ending_check(png: Path, play) -> int:
    """(step N7c4b) an ENDED shot against ending_model, where the model has the pixel: 1 when any differs"""
    b = nb.Baked(nb.ENDING_LEVEL, play)
    want = ending_model()
    px = Image.open(png).convert("RGB").load()
    diff = known = 0
    box = [176, 120, -1, -1]
    for y in range(120):
        for x in range(176):
            c = want[y * 176 + x]
            if c is None:
                continue
            known += 1
            if px[2 * x, TOP + y] != GAMUT[npal.band(y, b.top, b.bottom)[c]]:
                diff += 1
                box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
    print("n1check: %-14s the ending's view after the slide: %s (%d of its pixels the pictures')" % (
        png.name, "the same" if diff == 0 else "%d pixels differ (x %d to %d, y %d to %d)"
        % (diff, box[0], box[2], box[1], box[3]), known))
    return 1 if diff else 0


def portal_spec():
    """(step N7c4) PORTAL and the stick's reading nearest the middle of the portal's wall's rectangle (its type's first,
    as the CoCo bakes them: tools/nrules.py walltab): level:cell:dir:type:value:jx,jy"""
    import nui
    import nrules
    import nslots
    n, cell, d = (int(v) for v in PORTAL.split(":")[:3])
    lv = nb.Level(n)
    k = lv.side(nslots.view_cells(cell, d)[13], (d + 2) & 3)
    wt = nrules.walltab(n)
    p = 256
    while wt[p] or wt[p + 1]:
        if wt[p] == k:
            break
        p += 2 + 4 * wt[p + 1]
    x0, y0, x1, y1 = wt[p + 2:p + 6]
    best = None
    for jx in range(64):
        for jy in range(64):
            x, y = nui.stick_pointer(jx, jy)
            if x0 <= x <= x1 and y0 <= y <= y1:
                dd = (2 * x - x0 - x1) ** 2 + (2 * y - y0 - y1) ** 2
                if best is None or dd < best[0]:
                    best = (dd, jx, jy)
    return "%s:%d,%d" % (PORTAL, best[1], best[2])


def walls_spec():
    """(step N6d) lua/n1.lua's N1_WALLS, "level:cell:dir:jx,jy": a place on level 1 with a closed door ahead whose type
    has a button (gWallHandlerIndex 1, tools/nrules.py walltab), and the stick's reading nearest the button's centre;
    the door is toggled twice there, by SPACE (ActivateWallAhead) and by a press on the button (ClickWallAhead)"""
    import nui
    import nrules
    import nslots
    lv = nb.Level(1)
    t = nslots.tables()
    wt = nrules.walltab(1)
    rects, p = {}, 256
    while wt[p] or wt[p + 1]:
        k, c = wt[p], wt[p + 1]
        rects[k] = wt[p + 2:p + 6]
        p += 2 + 4 * c
    for dc in range(1024):
        for d in range(4):
            cell = (dc - nb.DIR_CELL_OFFSET[d]) & 0x3FF
            k = lv.side(dc, (d + 2) & 3)
            if nslots.view_cells(cell, d)[13] != dc or not lv.flags[lv.side(cell, 0)] & 1:
                continue
            if wt[k] == 1 and k in rects and 3 <= k <= 22 and t.step_base[k] == k:
                x0, y0, x1, y1 = rects[k]
                best = None
                for jx in range(64):
                    for jy in range(64):
                        x, y = nui.stick_pointer(jx, jy)
                        if x0 <= x <= x1 and y0 <= y <= y1:
                            dd = (2 * x - x0 - x1) ** 2 + (2 * y - y0 - y1) ** 2
                            if best is None or dd < best[0]:
                                best = (dd, jx, jy)
                if best:
                    return "1:%d:%d:%d,%d" % (cell, d, best[1], best[2])
    return None


def engine_mons(recs) -> bytes:
    """struct Monster records in L_MONS's form (tools/nbake.py level_image): 10 bytes each"""
    return b"".join(bytes([r[0], r[7]]) + r[2:4][::-1] + bytes([r[4], r[5], r[6], r[10], r[0x17], 0]) for r in recs)


def from_engine(b: bytes):
    out = []
    for i in range(30):
        e = b[10 * i:10 * i + 10]
        r = bytearray(28)
        r[0], r[7], r[2], r[3], r[4], r[5], r[6], r[10], r[0x17] = e[0], e[1], e[3], e[2], e[4], e[5], e[6], e[7], e[8]
        out.append(bytes(r))
    return out


def mon_specs():
    """tools/hostshots.py's scenes for lua/n1.lua's N1_MONS: cell:dir:L_MONS's 300 bytes in hex"""
    import hostshots
    base = (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes()
    out = []
    for name, sc in hostshots.SCENES.items():
        _, recs = hostshots.make_save(base, sc)
        out.append("%d:%d:%s" % (sc[0], sc[1], engine_mons(recs).hex()))
    return " ".join(out)


def party_table(game=None) -> bytearray:
    """the program's party table for the fixture save (tools/nui.py member_record), 196 bytes"""
    import nui
    lv = nb.Level(1)
    save = (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes()
    g = game or nui.Game(lv, save)
    return bytearray(b"".join(nui.member_record(g, w) for w in range(6))
                     + bytes([g.spell_flags, g.bar_graphs_on, g.moving_member & 0xFF, nui.prefs_byte(g)]))


def party_specs():
    """party states for lua/n1.lua's N1_PARTY (the table's 196 bytes in hex), each a branch of RedrawMember
    and what it calls: hit points (wounded, unconscious, dead), poison, the bar graphs, the last damage, each
    action label, a busy hand, the frames (outline, hatch, both), invisibility, gPartySpellFlags,
    "Swapping", empty hands, CanUseHand 0, paralysis, and the third row (across the split)"""
    import nui
    t0 = party_table()
    M = nui.MEMBER

    def st(**kw):
        t = bytearray(t0)
        for (w, off), v in kw.get("f", {}).items():
            if off == 22:
                t[M * w + 22:M * w + 24] = v.to_bytes(2, "big")
            else:
                t[M * w + off] = v & 0xFF
        for k, v in kw.get("g", {}).items():
            t[192 + k] = v & 0xFF
        if kw.get("third"):
            t[4 * M:5 * M] = t[0:M]
            t[5 * M:6 * M] = t[M:2 * M]
            t[4 * M + 26], t[5 * M + 26] = 0, 1
        return t
    hps = {(0, 12): 5, (1, 12): 0, (2, 12): -10, (3, 0): 3}
    out = [
        st(f=hps),
        st(f={**hps, (3, 12): -3}, g={1: 1}),
        st(f={(0, 15): 7, (1, 15): 12, (0, 16): -1, (0, 17): -2, (2, 16): -3, (2, 17): -4, (3, 16): 9, (3, 14): 2}),
        st(f={(0, 22): 0x0002, (1, 22): 0x0008, (2, 22): 0x000A, (3, 22): 0x0004}),
        st(f={(0, 22): 0x0002, (0, 18): 0xFF, (0, 19): 0xFF, (1, 21): 0, (2, 0): 5}, g={0: 0x30, 2: 1}),
        st(third=True, f={(4, 12): 3, (5, 15): 4}),
        st(third=True, f={(4, 12): 3, (5, 16): -3}, g={1: 1}),
    ]
    return " ".join(t.hex() for t in out)


def text_specs():
    """strings for lua/n1.lua's N1_TEXT (hex, 0-ended by the harness), each a branch of DrawText and
    DrawTextLine: word wrap at the window's width, a word wider than the window, the colour codes (02h the
    fill, 06h the text), a column (09h) and a pad to one (13h), a last byte marked by bit 7, text left on the
    line (no 0Dh) and the next string after it, and enough lines to scroll"""
    out = [
        b"The party is hit with a psychic mind blast! The minions of evil will be able to carry out their plans.\r",
        b"\x06\x0eText in colour 14, \x06\x0fin 15, \x02\x04on 4\x02\x0c and back.\r",
        b"ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZ end\r",
        b"Left\x09\x14at twenty\x13\x1epadded to thirty\r",
        b"Not ended",
        b" then more text that has to wrap onto the next line of the window, and thi\xf3 is cut",
        b"\r\r",
    ]
    return " ".join(t.hex() for t in out)


def key_specs():
    """(step N5b7) lua/n1.lua's N1_KEYPRESS, after N1_CLICKS (the map screen up): k:row,col,mods (mods: 1 SHIFT, 2 ALT)
    and c:jx,jy,b. I (the inventory of the member selected), ALT+3 and ALT+2 (F3, F2: members 2 and 1 directly), ALT+6
    (F6: member 5, none: refused), BREAK (Esc: closed); ALT+1 (F1: member 0 selected), SHIFT+ALT+1 and BREAK
    (step N9b, shift F1: member 0 picked up, put back), Q and 1 (no node), C (the camp); in the camp (src/kern/menu.asm
    mkey) DOWN, DOWN, UP (the button lit moved), G (Game Options), DOWN, BREAK (Esc: the Camp's menu again), BREAK (out
    of the camp). (Step N9b) Members 0 and 1 changed over (SHIFT+ALT+1, Q, SHIFT+ALT+5 (none: refused), SHIFT+ALT+2; the
    inventory of the place selected, shut) and back (SHIFT+ALT+2, SHIFT+ALT+1); then no mouse: C, DOWN four times, ENTER
    (Preferences), M ("Mouse is OFF"), BREAK, BREAK; the hand cursor S, Z, Z, W, W, A (right, down to the second hand,
    down to the member below, back up); an item put down (D) and picked up again (G); the inventory (I), its cursor Z, Z
    (the quiver), W, S, S, D (its place empty or kept: nothing but the armour class worked out again), BREAK; the mouse on
    again the same way"""
    import nui

    def key(name):
        return nui.KEY_MAP.index(name) if isinstance(name, int) else name

    i_, q_, c_, one, three, two, six, brk = 9, 17, 3, 33, 35, 34, 38, 50   # the matrix's row * 8 + column
    up, down, g_ = 27, 28, 7
    a_, d_, m_, s_, w_, z_, ent, five = 1, 4, 13, 19, 23, 26, 48, 37
    mouse = [(c_, 0)] + [(down, 0)] * 4 + [(ent, 0), (m_, 0), (brk, 0), (brk, 0)]
    seq = [(i_, 0), (three, 2), (two, 2), (six, 2), (brk, 0), (one, 2), (one, 3), (brk, 0), (q_, 0), (one, 0), (c_, 0),
           (down, 0), (down, 0), (up, 0), (g_, 0), (down, 0), (brk, 0), (brk, 0),
           (one, 3), (q_, 0), (five, 3), (two, 3), (i_, 0), (brk, 0), (two, 3), (one, 3)]
    seq += mouse + [(s_, 0), (z_, 0), (z_, 0), (w_, 0), (w_, 0), (a_, 0), (d_, 0), (g_, 0), (i_, 0), (z_, 0), (z_, 0),
                    (w_, 0), (s_, 0), (s_, 0), (brk, 0)] + mouse
    return " ".join("k:%d,%d,%d" % (k // 8, k % 8, m) for k, m in seq)


def spell_specs():
    """(lists 2a and 3a) lua/n1.lua's N1_SPELLS, after N1_CLICKS (the map screen up): jx,jy,b,s: member 0's face
    (the inventory), the corner (the character information); then with the spell panel's mode set (K_SMODE 1: list
    3a) the information's eat box and its spell menu's first tab, which list 3a leaves out, and its corner back to the
    inventory; then (list 2a) the inventory's eat box with the mode set, and its portrait (closed)"""
    import nui

    def reach(n):
        best = None
        for jx in range(64):
            for jy in range(64):
                x, y = nui.stick_pointer(jx, jy)
                if n.hit(x, y):
                    dd = (2 * x - 2 * n.x - n.w) ** 2 + (2 * y - 2 * n.y - n.h) ** 2
                    if best is None or dd < best[0]:
                        best = (dd, jx, jy)
        return best[1:]

    def b(n):
        return 1 if n.flags & nui.NODE_LEFT_PRESS else 2

    m1, inv, inf = nui.map_nodes(), nui.inventory_nodes(), nui.info_nodes()
    face = next(n for n in m1 if n.callback == "inventory" and n.slot == 0)
    pick = lambda nodes, cb: next(n for n in nodes if n.callback == cb)      # noqa: E731
    seq = [(face, 0), (pick(inv, "info"), 0), (pick(inf, "eat"), 1), (pick(inf, "level"), 1), (pick(inf, "info"), 1),
           (pick(inv, "eat"), 1), (pick(inv, "close"), 0)]
    return " ".join("%d,%d,%d,%d" % (reach(n) + (b(n), s)) for n, s in seq)


def click_specs():
    """the clicks of lua/n1.lua's N1_CLICKS (steps N4c, N4d), as stick readings and a button: jx,jy,b. One inside
    each of the map screen's 38 nodes (the reading whose pointer is nearest the box's centre; the right button
    for the name strips, which take no other), in list 1b's order, so the view's first and the arrows late (they
    move the party), a face's opening the inventory and the portrait's click closing it after; then the
    inventory: opened from the first face, the next member's to the wrap, the previous one's, a click in each of
    list 2b's nodes in its order (the arrows walk with it open), closed. Then the right button on a face and on
    an arrow (the nodes take both), and places where no node is"""
    import nui
    out = []

    def reach(x0, y0, x1, y1):
        best = None
        for jx in range(64):
            for jy in range(64):
                x, y = nui.stick_pointer(jx, jy)
                if x0 <= x < x1 and y0 <= y < y1:
                    dd = (2 * x - x0 - x1) ** 2 + (2 * y - y0 - y1) ** 2
                    if best is None or dd < best[0]:
                        best = (dd, jx, jy)
        return best[1:] if best else None

    g = nui.Game(nb.Level(1), (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes())
    base = nui.Game(nb.Level(1), (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes())
    inv = nui.inventory_nodes()
    unswap = nui.swap_nodes()[6]

    defs = nui.camp_tables()[1]

    def step(box, b):
        r = reach(*box)
        out.append(r + (b,))
        nui.camp_step(g, "move" if b == 0 else "click", *nui.stick_pointer(*r), max(b, 1))

    def btn(i, b=1):                                    # a button of the camp menu (step N4f)
        d = defs[i]
        step((d.x, d.y, d.x + d.w, d.y + d.h), b)

    def click(n, b=None):
        r = reach(n.x, n.y, n.x + n.w, n.y + n.h)
        if r is None:
            return
        b = b or (1 if n.flags & nui.NODE_LEFT_PRESS else 2)
        out.append(r + (b,))
        nui.camp_step(g, "click", *nui.stick_pointer(*r), b)
        if g.camp is not None:
            btn(6)                                      # the camp opened: left by its Exit

    for n in nui.map_nodes():
        click(n)
        if n.callback in ("hand", "floor"):
            click(n)                                    # an item taken, then put back (steps N5b3, N5b6)
        if g.moving_member != -1:
            click(unswap, 2)                            # (step N9b) a member picked up, then put back
        if g.panel_mode:
            click(inv[30])                              # the portrait: closed
    click(nui.map_nodes()[12])                          # the first face: its inventory
    for _ in range(4):
        click(inv[31])                                  # the next member's (four members: back to the first)
    click(inv[32])                                      # the previous one's
    for i, n in enumerate(inv):
        if i not in (30, 31, 32) and n.callback != "camp":
            click(n)
            if n.callback == "slot":
                click(n)                                # a place's item taken, then put back (step N5b4)
    click(inv[30])
    info = nui.info_nodes()                             # the character information (step N4e)
    click(nui.map_nodes()[12])
    click(inv[29])                                      # the corner: the first member's information
    for _ in range(4):
        click(info[16])
    click(info[17])
    for i, n in enumerate(info):
        if n.callback not in ("level", "list", "unpanel", "info", "close", "next", "prev", "camp"):
            click(n)
    click(info[14])                                     # back to the inventory, and to the information again
    click(inv[29])
    click(info[15])                                     # closed from the information
    out.append(reach(256, 10, 289, 43) + (2,))          # the second face, the right button: its inventory
    out.append(reach(181, 3, 213, 35) + (1,))           # closed
    out.append(reach(24, 128, 45, 144) + (2,))          # the forward arrow, the right button
    out += [(32, 19, 1), (62, 54, 1), (20, 61, 2), (0, 0, 1)]   # (160, 59), (310, 168), (100, 190), (0, 0)
    for c in out[-4:]:
        nui.camp_step(g, "click", *nui.stick_pointer(c[0], c[1]), c[2])
    # the camp menu (step N4f): tools/hostshots.py CAMP_TOUR's steps, and what the PC's tour leaves out: a right
    # press on a button and a press on none (the pointer over only), the buttons that do nothing yet, a move
    # without a click outside the window
    camp = [n for n in nui.map_nodes() if n.callback == "camp"][0]
    click(camp)                                         # opened and left at once (click's Exit)
    step((camp.x, camp.y, camp.x + camp.w, camp.y + camp.h), 1)
    btn(3, 0)                                           # over Scribe Scrolls
    step((60, 8, 100, 13), 0)                           # over the header: Scribe stays lit
    btn(0, 2)                                           # Rest Party, the right button: lit only
    step((60, 8, 100, 13), 1)                           # a press on no button
    btn(0)                                              # Rest Party: flashed (step N7's)
    btn(4)                                              # Preferences
    btn(14)                                             # the bar graphs on
    btn(12)                                             # the tunes off
    btn(13)                                             # the sounds off
    step((140, 95, 160, 110), 0)
    step((250, 100, 270, 110), 0)                       # out of the window
    btn(16)                                             # Exit: the Camp
    btn(5)                                              # Game Options
    btn(9, 0)                                           # over Drop Character
    btn(10, 0)                                          # over Quit Game (step N7a: its box is N1_SAVES's)
    btn(11)                                             # Exit: the Camp
    btn(6)                                              # Exit: out
    click(nui.map_nodes()[12])                          # the first face: its inventory
    inv_camp = [n for n in inv if n.callback == "camp"][0]
    step((inv_camp.x, inv_camp.y, inv_camp.x + inv_camp.w, inv_camp.y + inv_camp.h), 1)   # the camp from it
    btn(4)
    btn(14)                                             # the bar graphs off again
    btn(12)                                             # the tunes and the sounds on again
    btn(13)
    btn(16)
    btn(6)
    if g.camp is not None or g.panel_mode or g.bar_graphs_on != base.bar_graphs_on:
        raise SystemExit("n1check: the camp's clicks do not end where they began")
    return " ".join("%d,%d,%d" % c for c in out)


def inv_specs():
    """the inventories and character information of lua/n1.lua's N1_INV (steps N4d, N4e): tools/hostshots.py
    info_save's states (every status line, the food bar's colours, all 27 places, quivers of 12 and 2, three
    classes, long experience, a negative armour class, 18/99), each member's on both pages, with the hit points
    as text and as bars: sel:mode:party table:inventories:information, in hex"""
    import hostshots
    import nui
    lv = nb.Level(1)
    base = (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes()
    out = []
    for bars in (0, 1):
        g = nui.Game(lv, hostshots.info_save(base, bars))
        t = party_table(g).hex()    # (members 4 and 5 are member 3's copies: its portrait, by its index since N7a)
        iv = b"".join(nui.inventory_record(g, w) for w in range(6)).hex()
        fo = b"".join(nui.info_record(g, w) for w in range(6)).hex()
        out += ["%d:%d:%s:%s:%s" % (w, mode, t, iv, fo) for mode in (1, 2) for w in range(6) if g.members[w].status & 1]
    return " ".join(out)


def pointer_over(g: bytearray, b, x: int, y: int):
    """the pointer (tools/nui.py draw_pointer) on the expected screen g, in the GIME's form: its pixels as
    src/kern/ptr.asm draws them (ui.asm ushape, a picture's rule at each pixel's place), clipped by the screen"""
    import nui
    global POINTER, PICS
    if POINTER is None:
        lv = nb.Level(1)
        PICS = nui.Pictures(lv, nui.Game(lv, (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes()))
        POINTER = PICS.pointer
    sh, last = POINTER, 16
    if CARRY_ICON > 0:                        # an item carried (step N5b2): its icon, hot spot (8, 8), and the PC's
        sh, x, y = PICS.items[CARRY_ICON], x - 8, y - 8     # left clip of a 4-bit cell (nui.shape4)
        if x < 0 and x & 1:
            last = -x + 1 + 2 * (((16 + x) >> 1) - 1)
    for r in range(16):
        for c in range(last):
            v = sh.px[r * 16 + c]
            if v is None or not (0 <= x + c < 320 and 0 <= y + r < 200):
                continue
            s = npal.picture_slot(b.lv.cols, b.top, b.bottom, b.view, x + c, y + r, v)
            i = (y + r) * 160 + (x + c) // 2
            g[i] = (g[i] & 0x0F) | (s << 4) if (x + c) % 2 == 0 else (g[i] & 0xF0) | s


SAVE = (nb.REPO / "eob" / "EOBDATA.SAV").read_bytes()   # the saved game on the card (SAVE.DAT)
POINTER = PICS = None
CARRY_ICON = 0                                # the carried item's icon (an I= tag), 0 the arrow


def drop_specs() -> str:
    """lua/n1.lua's N1_DROPS (step N5b6): after the carried items (carry_specs ends carrying CACHED, an item whose
    picture level 1's pack does not hold), clicks on the floor nodes of the party's cell: dropped on the first, taken
    from it, dropped on the second, taken, dropped on the first again"""
    import nui
    fl = [n for n in nui.map_nodes() if n.callback == "floor" and n.slot < 2]
    spots = []
    for n in fl:
        best = None
        for jx in range(64):
            for jy in range(64):
                x, y = nui.stick_pointer(jx, jy)
                if n.hit(x, y):
                    dd = (2 * x - 2 * n.x - n.w) ** 2 + (2 * y - 2 * n.y - n.h) ** 2
                    if best is None or dd < best[0]:
                        best = (dd, jx, jy)
        spots.append(best[1:])
    a, b2 = spots
    return " ".join("%d,%d,1" % s for s in (a, a, b2, b2, a))


def cached_item() -> int:
    """an item of the fixture save whose floor picture level 1's pack does not hold (step N5b6)"""
    lv = nb.Level(1)
    b = nb.Baked(1)
    t = nslots.tables()
    for i in range(1, 500):
        icon = SAVE[0x5F2 + 14 * i + 3]
        p = t.pic_index[icon] if icon < 90 else -1
        if p >= 0 and p not in b.decor.pics and p in b.decor.items.pictures:
            return i
    raise SystemExit("n1check: every picture of the save's items is in level 1's pack")


def carry_specs() -> str:
    """lua/n1.lua's N1_CARRY: items of the fixture save, each carried (SetMouseItem) with the stick then moved, over
    the corners, the edges, the split and the guard lines (x 5 and the corner's x odd below 0: the PC's left clip
    quirk), then nothing carried, then an item whose floor picture level 1's pack lacks, for N1_DROPS: "item,jx,jy
    ..." (the pointer at 5 * jx, 25 * jy / 8)"""
    return " ".join("%d,%d,%d" % s for s in ((356, 1, 0), (18, 0, 10), (23, 30, 19), (372, 35, 38), (359, 20, 39),
                                              (52, 63, 40), (357, 63, 63), (95, 1, 62), (0, 40, 30),
                                              (cached_item(), 40, 30)))


def pokes(lv, k=40):
    """`k` (cell, facing) pairs spread over the level's floor, for lua/n1.lua's N1_POKES"""
    cells = nb.sample_cells(lv, k)
    return " ".join("%d:%d" % (c, i % 4) for i, c in enumerate(cells))


if __name__ == "__main__":
    if sys.argv[1:2] == ["walls"]:
        print(walls_spec())
        sys.exit(0)
    if sys.argv[1:2] == ["saves"]:
        print(saves_spec())
        sys.exit(0)
    if sys.argv[1:2] == ["scribe"]:
        print(SCRIBE)
        sys.exit(0)
    if sys.argv[1:2] == ["panels"]:
        print(PANELS)
        sys.exit(0)
    if sys.argv[1:2] == ["portal"]:
        print(portal_spec())
        sys.exit(0)
    if sys.argv[1:2] == ["ending"]:
        print(ENDING)
        sys.exit(0)
    if sys.argv[1:2] == ["stairs"]:
        print(STAIRS[0])
        sys.exit(0)
    if sys.argv[1:2] == ["pokes"]:
        print(pokes(nb.Level(1), int(sys.argv[2])))
        sys.exit(0)
    if sys.argv[1:2] == ["drops"]:
        print(drop_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["carry"]:
        print(carry_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["party"]:
        print(party_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["text"]:
        print(text_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["inv"]:
        print(inv_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["clicks"]:
        print(click_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["spells"]:
        print(spell_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["keys"]:
        print(key_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["mons"]:
        print(mon_specs())
        sys.exit(0)
    if sys.argv[1:2] == ["doors"]:
        print(" ".join(x for x in (door_spec(int(n)) for n in sys.argv[2:]) if x))
        sys.exit(0)
    sys.exit(main(sys.argv))
