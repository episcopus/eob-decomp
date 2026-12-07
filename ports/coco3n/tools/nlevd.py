#!/usr/bin/env python3
"""nlevd.py: level D (docs/PLAN.md 5): the native rules' host build beside the decomp's port, on the goldens and the
playtests, the state compared at checkpoints. A checkpoint is a call of a function the native rules have: the probe
(tools/levd/probe.c), linked into a copy of the decomp's port, writes down the game state that function reads, its
arguments, its answer and the state after; the host build (src/rules/host/main.c levd) makes the same call on the
same state and compares the answer, the state after (all 8,621 bytes of src/rules/state.h for a function that writes
it) and what it asked of the kernel. The set of functions grows with the rules (PROBES).

  nlevd.py build      the probed port, build/levd/eob-port-probe: the decomp's port built as `make port` builds it
                      (port/port.mk, from the repository's root), the units that define a probed function compiled
                      again from copies with it renamed REAL_, and the probe linked in
  nlevd.py run        the probed port on the goldens (tools/port/replay.py: each replay the same as the port's as
                      built, checkpoint for checkpoint, so the probe changed nothing), on the playtests
                      (tools/port/playtest.py's scripts and MONKEY random runs) and on level D's own scenes (scenes():
                      edited saves, as tools/hostshots.py makes them); the records in build/levd/runs/<session>/
  nlevd.py check      the records made again on the host build: a table by session, and the first differences
  nlevd.py all        build, run, check
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent            # ports/coco3n
REPO = ROOT.parent.parent                                  # the decomp's checkout
sys.path.insert(0, str(REPO / "tools"))
OUT = ROOT / "build" / "levd"
EXE = OUT / "eob-port-probe"
RUNS = OUT / "runs"
PROBE = ROOT / "tools" / "levd" / "probe.c"
PY = REPO / ".venv" / "bin" / "python"
# the decomp's functions the probe takes: name, its unit in build/port/gen, the definition's line there. The native
# rules' functions: RollDice (src/rules/dice.c r_roll), MemberIs and HealCharacter (party.c); RedrawMember only
# counted, for what HealCharacter asks of the kernel (k_member)
PROBES = (
    ("RollDice", "E082C", "s16 RollDice(s8 count, s8 sides, s8 bonus)"),
    ("MemberIs", "E0D1C", "s16 MemberIs(s16 who, s16 mask)"),
    ("HealCharacter", "E0DE8", "void HealCharacter(s16 who, s16 amount)"),
    ("RedrawMember", "E1547", "void RedrawMember(s16 who)"),
    ("ItemClassAllowed", "E0BD2", "s16 ItemClassAllowed(s16 who, s16 item)"),
    ("CanUseHand", "E0D1C", "s16 CanUseHand(s16 who, s16 flag)"),
    ("ScanListItem", "E0BD2", "s16 ScanListItem(farptr head, s16 target, s16 type, s16 count)"),
    ("SetMouseItem", "E07A9", "void SetMouseItem(s16 item)"),
    ("DrawText", "E1DE7", "void DrawText(farptr text)"),
    ("SwapSelectedItem", "E0BD2", "void SwapSelectedItem(s16 who, s16 row)"),
    ("ApplyItemEffect", "E0BD2", "void ApplyItemEffect(s16 who, s16 slot)"),
    ("UseItemSlot", "E0BD2", "void UseItemSlot(s16 who, s16 slot)"),
    ("ComputeArmourClass", "E0DE8", "void ComputeArmourClass(s16 who)"),
    ("UseSelectedItem", "E0BD2", "void UseSelectedItem(s16 slot)"),
    ("EatFood", "E0ACD", "void EatFood(s16 index)"),
    ("ClickFloorItem", "E0ACD", "s16 ClickFloorItem(farptr action)"),
    ("RebuildItemList", "EOV3", "void RebuildItemList(void)"),
    # the clock (step N5c)
    ("RunCharEffects", "E1414", "void RunCharEffects(s16 who)"),
    ("DecayMemberState", "E1414", "void DecayMemberState(void)"),
    ("ApplyCharEffect", "E1414", "void ApplyCharEffect(s8 who, s32 interval, s8 value, s8 firstEmpty)"),
    ("AdvanceCharTimers", "EOV3", "void AdvanceCharTimers(void)"),
    ("DamageCharacter", "E0DE8", "void DamageCharacter(s16 who, s16 amount)"),
    ("ApplyStatusEffect", "E0DE8",
     "void ApplyStatusEffect(s16 who, s16 mask, farptr text, s16 attack, s16 count, s16 value, s16 skipIfSet)"),
    # the monsters (step N5d)
    ("UpdateMonsters", "E08E6", "void UpdateMonsters(s16 kind)"),
    ("AlertNearbyMonsters", "E08E6", "void AlertNearbyMonsters(void)"),
    ("InitMonster", "E08E6",
     "void InitMonster(s16 index, s16 kind, s16 id, s16 frame, s16 orient, s16 b0, s16 m07, s16 type, s16 timer, "
     "s16 m12, s16 m14)"),
    ("RandomiseMonsterOffsets", "E1414", "void RandomiseMonsterOffsets(void)"),
    # the party's blows and the flights (step N5e)
    ("UseItem", "E0DE8", "void UseItem(s16 who, s16 slot, s16 field)"),
    ("MoveDDEffects", "E1414", "void MoveDDEffects(s16 unused)"),
    ("UpdateDDEffects", "E1414", "void UpdateDDEffects(void)"),
    # the spells (step N5f)
    ("CastSpell", "E0EF3", "void CastSpell(s16 action, s16 kind)"),
    ("CastSpellOnTarget", "E0EF3", "s16 CastSpellOnTarget(farptr rec)"),
    ("TurnUndead", "E0D1C", "void TurnUndead(void)"),
    ("UseWandItem", "E0BD2", "void UseWandItem(s16 who, s16 slot)"),
    # the camp's screens (step N5g), and the input they read
    ("SelectPartyMember", "EOV1", "s16 SelectPartyMember(s16 message)"),
    ("SpellSlotScreen", "EOV1", "void SpellSlotScreen(s16 who, s16 pray)"),
    ("CampLoop", "EOV6", "s16 CampLoop(void)"),
    ("SortSpellSlots", "E0EF3", "void SortSpellSlots(s16 who)"),
    ("DispatchKeyWait", "E16A5", "s16 DispatchKeyWait(farptr head)"),
    ("ReadKey", "port/asm/E1AAD", "/*@ 1AAD:038E */ s16 ReadKey(void)"),
    ("WaitKeyEvent", "port/asm/E1AAD", "/*@ 1AAD:05D3 */ s16 WaitKeyEvent(void)"),   # (step N7c1) the panels' input
    ("SetTextWindow", "E1DE7", "void SetTextWindow(s16 region)"),     # (step N7c1) the clock as a panel starts
    ("RemovePartyMember", "E0D1C", "void RemovePartyMember(s16 who)"),   # and as it rearms the effects
    ("ClearCharEffectSlot", "E1414", "void ClearCharEffectSlot(s16 who, s16 value)"),
    # the level scripts (step N6a)
    ("RunCellScript", "E122E", "void RunCellScript(s16 cell, s16 mode)"),
    ("MoveParty", "E122E", "void MoveParty(s16 cell)"),
    ("TickLevelScriptTimer", "E08E6", "void TickLevelScriptTimer(void)"),
    ("StepDoor", "E1414", "void StepDoor(s16 who)"),
    ("CharOverlay", "EOV5", "void CharOverlay(s16 mode)"),
    # the levels' state (step N6c)
    ("LoadLevelState", "EOV3", "void LoadLevelState(s16 action)"),
    ("SaveLevelState", "EOV3", "void SaveLevelState(s16 level)"),
    # character creation's rules (step N7d3)
    ("RollCharacterStats", "EOV0", "void RollCharacterStats(s16 who)"),
    ("GiveStartingEquipment", "EOV0", "void GiveStartingEquipment(void)"),
    ("GiveStartingSpellBooks", "EOV0", "void GiveStartingSpellBooks(void)"),
    ("SetBaseStats", "EOV0", "void SetBaseStats(void)"),
    ("LoadLevel", "EOV3", "void LoadLevel(s16 level)"),
    # the walls' handlers (step N6d)
    ("DispatchWallHandler", "E122E", "s16 DispatchWallHandler(s16 id, s16 slot)"),
    ("PlaySound", "E177D", "void PlaySound(s16 sound)"),
    ("PlaySoundAtCell", "E177D", "void PlaySoundAtCell(s16 sound, s16 cell)"),
    # the camp's Game Options (step N7a)
    ("SaveGame", "EOV3", "s16 SaveGame(void)"),
    ("LoadGame", "EOV3", "s16 LoadGame(void)"),
    ("DropCharacter", "EOV1", "void DropCharacter(s16 who)"),
    ("AgeCharTimers", "EOV3", "void AgeCharTimers(void)"),
    ("ScribeScrolls", "EOV1", "void ScribeScrolls(void)"),
    # the keyboard mode, the members changing places (step N9b)
    ("HandleMapKey", "E0ACD", "void HandleMapKey(s16 key)"),
    ("PickOrSwapMember", "E0ACD", "s16 PickOrSwapMember(farptr action)"),
    ("CancelMemberSwap", "E0ACD", "s16 CancelMemberSwap(farptr action)"),
)
# faults of the decomp's port that level D's copy corrects, until the decomp's own fix: (unit, the generated text,
# what replaces it, why); a patch that finds nothing stops the build (fixed in the decomp: drop it). None now. The
# first, DrawItemName's unrelocated 1F28:0000 (the port printed "taken." with no name), was fixed in the decomp
# (unit e0bd2, merged 2026-11-26: playbook 80, note 5). (Step N7c1) The second: overlay 5's scroll hook
PATCHES = (
    # (step N7c1) the event panels' scroll hook: overlay 5 sets gScrollHook (ds:8117) to its MessagePanel through the
    # stub, 02D0:00AC as the overlay's code has it (02D0h is TLINK's segment-table index times 8, which the overlay
    # loader relocates to the stub segment, 211E). The port keeps the literal, so a panel whose text fills window 9
    # stops it ("no C function at 02D0:00AC"); the port registers MessagePanel at the stub, 211E:00AC load-relative
    ("EOV5", "tc_st_s16(TC_MKFP(tc_ds, 0x8119), ((s16)720));",
     "tc_st_s16(TC_MKFP(tc_ds, 0x8119), (s16)(tc_load_seg + 0x211E));",
     "the panels' scroll hook's segment, 02D0h (the overlay's segment-table index), relocated to the stub's"),
)
# level D's own scenes (scenes()): an edited copy of the fixture save (as tools/hostshots.py makes them) and the
# clicks on it. "heal": members 0 to 3 at 10 of 24, 27 of 28, 5 of 17 and 18 of 18 hit points, a potion in each hand (the
# fixture's item 95, type 39, value 2: healing, 2d4+2; member 2's first value 3, extra healing, 3d8+3), each drunk by
# a right click on its hand (the fight playtest's places): HealCharacter below the maximum and held at it
CHAR, ITEM, ITEMS = 243, 14, 0x5F2
POTION = 95
HEAL = {0: (10, (2, 2)), 1: (27, (2, 2)), 2: (5, (3, 2)), 3: (18, (2, 2))}
HANDS = {0: ((225, 22), (225, 36)), 1: ((290, 22), (290, 36)), 2: ((225, 70), (225, 84)), 3: ((290, 70), (290, 84))}
MONKEY = 8                       # random runs of the playtest's monkey, half from the save and half from a new party
CFLAGS = ["-std=gnu99", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-value", "-Wno-parentheses-equality",
          "-Iport/include", "-Ibuild/port/gen"]          # port/port.mk CFLAGS, from the repository's root


def make(*targets) -> None:
    subprocess.run(["make", "--no-print-directory", "-f", "port/port.mk", "PY=%s" % PY] + list(targets), cwd=REPO,
                   check=True)


def core_objects() -> list[str]:
    """port.mk's CORE_O, as make computes it (make 3.81 has no --eval: a makefile that includes it)"""
    OUT.mkdir(parents=True, exist_ok=True)
    mk = OUT / "objects.mk"
    mk.write_text("include port/port.mk\nlevd-objects:\n\t@echo $(CORE_O)\n")
    r = subprocess.run(["make", "--no-print-directory", "-f", str(mk), "PY=%s" % PY, "levd-objects"], cwd=REPO,
                       check=True, capture_output=True, text=True)
    return r.stdout.split()


def cmd_build() -> int:
    make("build/port/eob-port-headless")
    objs = core_objects()
    gen = OUT / "gen"
    gen.mkdir(parents=True, exist_ok=True)
    replaced = []
    texts = {}                                  # a unit's text, with every probed function of it renamed
    for name, unit, line in PROBES:
        src = REPO / (unit + ".c") if "/" in unit else REPO / "build" / "port" / "gen" / (unit + ".c")
        text = texts.get(unit) or src.read_text()
        n = len(re.findall(r"^%s$" % re.escape(line), text, re.M))
        if n != 1:
            print("nlevd: %s: %d definitions of %s, 1 expected (did tc2c change?)" % (src.relative_to(REPO), n, name))
            return 1
        texts[unit] = re.sub(r"^%s$" % re.escape(line), line.replace(name + "(", "REAL_" + name + "(", 1), text,
                             flags=re.M)
        replaced.append(unit)
    for unit, old, fixed, why in PATCHES:
        text = texts.get(unit) or (REPO / "build" / "port" / "gen" / (unit + ".c")).read_text()
        n = text.count(old)
        if n == 0:
            print("nlevd: %s: the patch \"%s\" finds nothing (fixed in the decomp? then drop it)" % (unit, why))
            return 1
        texts[unit] = text.replace(old, fixed)
        replaced.append(unit)
        print("nlevd: %s patched %d times: %s" % (unit, n, why))
    for unit, text in texts.items():
        dst = gen / (Path(unit).name + ".c")
        if not dst.exists() or dst.read_text() != text:
            dst.write_text(text)
    keep = [o for o in objs if not any(o.endswith(("/%s.o" % u) if "/" in u else ("/gen/%s.o" % u)) for u in replaced)]
    if len(keep) != len(objs) - len(set(replaced)):
        print("nlevd: the port's objects have no %s" % ", ".join(replaced))
        return 1
    new = []
    for c in sorted(set(gen / (Path(u).name + ".c") for u in replaced)) + [PROBE]:
        o = OUT / "obj" / (c.stem + ".o")
        o.parent.mkdir(parents=True, exist_ok=True)
        extra = ["-Wno-unused-parameter", "-Iport/asm"] if c != PROBE else []
        subprocess.run(["cc"] + CFLAGS + extra + ["-c", "-o", str(o), str(c)], cwd=REPO, check=True)
        new.append(str(o))
    subprocess.run(["cc", "-o", str(EXE)] + keep + new + ["build/port/obj/port/platform/null.o",
                                                          "build/port/obj/port/platform/files.o"], cwd=REPO, check=True)
    print("nlevd: %s, the decomp's port with %s probed" % (EXE.relative_to(ROOT), ", ".join(p[0] for p in PROBES)))
    return 0


def fresh(d: Path) -> Path:
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    return d


def heal_save(base: bytes, heal: dict = HEAL) -> bytes:
    import struct

    s = bytearray(base)
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    tmpl = s[ITEMS + ITEM * POTION:ITEMS + ITEM * (POTION + 1)]
    for who, (hp, values) in heal.items():
        s[CHAR * who + 0x1B] = hp
        for hand, value in enumerate(values):
            i = free.pop(0)
            r = bytearray(tmpl)
            r[13] = value
            struct.pack_into("<hhh", r, 6, 0, i, i)           # carried, a list of one
            s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
            struct.pack_into("<h", s, CHAR * who + 0x77 + 2 * hand, i)
    return bytes(s)


# "use" (step N5b3): copies of items of each kind UseItemSlot treats in the party's hands, each right-clicked: leather
# armour (worn), lock picks (not used this way), rations (eaten only with the mouse off), a key, a gem, a ring, a
# potion of giant strength (a timed effect: N5c), a stone medallion
USE = {0: (1, 6), 1: (10, 17), 2: (19, 23), 3: (18, 62)}


def use_save(base: bytes) -> bytes:
    import struct

    s = bytearray(base)
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    for who, tmpls in USE.items():
        for hand, t in enumerate(tmpls):
            i = free.pop(0)
            r = bytearray(s[ITEMS + ITEM * t:ITEMS + ITEM * (t + 1)])
            struct.pack_into("<hhh", r, 6, 0, i, i)
            s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
            struct.pack_into("<h", s, CHAR * who + 0x77 + 2 * hand, i)
    return bytes(s)


def eat_save(base: bytes) -> bytes:
    """the fixture save, member 0's food at 50, a copy of item 10 (iron rations) carried on the pointer"""
    import struct

    s = bytearray(base)
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    i = free[0]
    r = bytearray(s[ITEMS + ITEM * 10:ITEMS + ITEM * 11])
    struct.pack_into("<hhh", r, 6, 0, 0, 0)
    s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
    struct.pack_into("<h", s, 0x5B2 + 6, i)
    s[0x23] = 50
    return bytes(s)


# "timed" (step N5c): potions of the timed effects in the hands (copies of item 95 with another value: 1 giant
# strength, 4 poison, 8 cure poison, 3 extra healing), drunk over five minutes of the game's time: members 0 to 3 drink
# the first hand's (giant strength, then three poisons, each with a saving throw), the poison works for 35 s, member 1
# is cured (its second hand), 30 s more, member 2 drinks extra healing and member 3 giant strength, then 250 s: the
# poison's ticks every 30 s (the dead among them), both strengths' ends, the food's points
TIMED = {0: (24, (1, 4)), 1: (28, (4, 8)), 2: (17, (4, 3)), 3: (18, (4, 1))}


def timed_clicks() -> str:
    rc = lambda who, hand: "rclick %d %d\nwait 1500\n" % HANDS[who][hand]      # noqa: E731
    return (rc(0, 0) + rc(0, 1) + rc(1, 0) + rc(2, 0) + rc(3, 0) + "shot drunk changed\n"
            + "wait 35000\nshot poison changed\n" + rc(1, 1) + "wait 30000\nshot cured changed\n"
            + rc(2, 1) + rc(3, 1) + "wait 250000\nshot after changed\n")


# "monsters" (step N5d): the party (its four first members at 100 hit points) at cell 490 facing east with monsters
# of several types round it (the saved level's records: hostshots.py's form), hunting from each side (a rust monster
# that eats metal, a spider that poisons, a mantis that paralyses, a skeleton that swings again after moving, a
# kobold), others walking, following each wall, standing, asleep and waiting; a minute of their turns
MONSTERS = (
    # type, alt, cell, place, facing, mode, timer
    (18, 0, 489, 4, 1, 0, 0), (6, 1, 458, 4, 2, 0, 0), (10, 0, 522, 4, 0, 0, 0), (2, 0, 491, 2, 3, 0, 0),
    (0, 0, 491, 0, 3, 0, 0), (0, 0, 493, 4, 3, 1, 0), (1, 1, 494, 4, 3, 5, 0), (0, 0, 459, 4, 2, 6, 0),
    (1, 1, 495, 4, 3, 8, 0), (0, 0, 523, 4, 0, 7, 5), (0, 0, 457, 4, 1, 4, 0), (0, 0, 427, 4, 2, 3, 0),
)


def monsters_save(base: bytes) -> bytes:
    import struct

    s = bytearray(base)
    struct.pack_into("<hhh", s, 0x5B2, 1, 490, 1)
    for who in range(4):
        s[CHAR * who + 0x1B] = s[CHAR * who + 0x1C] = 100
    o = 0x214A + 1200
    for i, (t, alt, cell, pos, orient, mode, timer) in enumerate(MONSTERS, start=1):
        r = bytearray(28)
        r[0], r[1] = t, (i & 1) + 2 * (i % 3 == 0)
        struct.pack_into("<h", r, 2, cell)
        r[4], r[5], r[7], r[8], r[11] = pos, orient, alt, mode, timer
        struct.pack_into("<hhh", r, 12, 30, 30, 490)
        s[o + 28 * i:o + 28 * (i + 1)] = r
    return bytes(s)


# "melee" (step N5e): the party at cell 490 facing east, its four first members at 100 hit points, kobolds and a leech
# in the cells ahead (a few hit points, one carrying a dagger to drop); member 0 a point of experience short of his
# next level and a bow (its arrows in the quiver), member 2 daggers on the belt and a sling with rocks; each
# hand right-clicked in turn, rounds apart: blows, misses, throws, shots, kills, drops, experience, a level
def melee_save(base: bytes) -> bytes:
    import struct

    sys.path.insert(0, str(ROOT / "tools"))
    import nslots
    dg = nslots.dg()
    s = bytearray(base)
    struct.pack_into("<hhh", s, 0x5B2, 1, 490, 1)
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]

    def copy(t, key=0):
        i = free.pop(0)
        r = bytearray(s[ITEMS + ITEM * t:ITEMS + ITEM * (t + 1)])
        struct.pack_into("<hhh", r, 6, key, i, i)
        r[12] = 0xFF
        s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
        return i

    def put(who, slot, i):
        struct.pack_into("<h", s, CHAR * who + 0x77 + 2 * slot, i)

    for who in range(4):
        s[CHAR * who + 0x1B] = s[CHAR * who + 0x1C] = 100
    cls = s[0x20]                                       # member 0: a point short of his first class's next level
    base_cls = struct.unpack_from("<b", dg, 0x35D4 + cls * 4)[0]
    off = struct.unpack_from("<H", dg, 0x35BC + 4 * base_cls)[0]
    need = struct.unpack_from("<l", dg, off + 4 * s[0x24])[0]
    struct.pack_into("<L", s, 0x27, need - 1)
    put(0, 1, struct.unpack_from("<h", s, 0x77)[0])     # the sword to the second hand, a bow in the first (a
    put(0, 0, copy(85))                                 # launcher is used from the first hand only: CanUseHand)
    arrows = [copy(73) for _ in range(3)]               # its arrows: a list of three in the quiver
    for k, a in enumerate(arrows):
        struct.pack_into("<hh", s, ITEMS + ITEM * a + 8, arrows[k - 1], arrows[(k + 1) % 3])
    put(0, 16, arrows[0])
    put(2, 1, copy(4))                                  # daggers, two more on the belt
    put(2, 22, copy(4))
    put(2, 23, copy(4))
    put(2, 0, copy(92))                                 # a sling and two rocks
    put(2, 5, copy(53))
    put(2, 6, copy(53))
    o = 0x214A + 1200
    mons = ((0, 491, 0, 3, 0, 6, 0), (0, 491, 2, 3, 0, 6, 4), (0, 492, 4, 3, 4, 6, 0), (1, 493, 4, 3, 4, 12, 0))
    for i in range(1, 30):
        s[o + 28 * i:o + 28 * (i + 1)] = bytes(28)
    for i, (t, cell, pos, orient, mode, hp, drop) in enumerate(mons, start=1):
        r = bytearray(28)
        r[0], r[1] = t, i & 1
        struct.pack_into("<h", r, 2, cell)
        r[4], r[5], r[7], r[8] = pos, orient, t, mode
        struct.pack_into("<hhhhh", r, 12, hp, hp, 490, 0, drop)
        s[o + 28 * i:o + 28 * (i + 1)] = r
    return bytes(s)


def melee_clicks() -> str:
    rc = lambda who, hand: "rclick %d %d\nwait 400\n" % HANDS[who][hand]      # noqa: E731
    one = rc(0, 0) + rc(0, 1) + rc(1, 0) + rc(2, 0) + rc(2, 1) + rc(3, 0) + "wait 3500\n"
    return one * 6 + "shot after changed\n" + "wait 8000\nshot later\n"


# "spells-N" (step N5f): spells cast from scrolls (UseItemSlot's kinds 9 and 10: StartItemCast, CastSpell), member 3
# (a mage) a mage scroll in each hand, members 1 and 2 (clerics) a cleric scroll in each; kobolds and a leech ahead,
# as in "melee"; each hand right-clicked in turn, a spell on a member then aimed at member 0's portrait
# (CastSpellOnTarget); the last scene a wand of each kind
MAGE = (1, 4, 6, 7, 8, 10, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24, 25, 2, 3)
CLERIC = (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22, 23, 24)
TARGET = {1, 8, 12, 22, 27, 30, 31, 34, 36, 40, 42, 45, 48, 49}
FACE0 = (195, 30)


def spell_scenes() -> list[tuple[str, list]]:
    """the scenes: each a list of (member, hand, item template, value, spell's number)"""
    out = []
    m, c = list(MAGE), list(CLERIC)
    k = 0
    while m or c:
        hands = []
        for hand in range(2):
            if m:
                v = m.pop(0)
                hands.append((3, hand, 70, v, v))
        for who in (1, 2):
            for hand in range(2):
                if c:
                    v = c.pop(0)
                    hands.append((who, hand, 81, v, v + 25))
        out.append(("spells-%d" % k, hands))
        k += 1
    out.append(("spells-wand", [(3, 0, 21, 1, 0), (3, 1, 21, 2, 0), (1, 0, 21, 3, 0), (1, 1, 21, 4, 0),
                                (2, 0, 21, 5, 0), (2, 1, 21, 6, 0)]))
    return out


def spells_save(base: bytes, hands) -> bytes:
    import struct

    s = bytearray(melee_save(base))
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    for who, hand, t, value, _ in hands:
        i = free.pop(0)
        r = bytearray(s[ITEMS + ITEM * t:ITEMS + ITEM * (t + 1)])
        struct.pack_into("<hhh", r, 6, 0, i, i)
        r[12] = 0xFF
        r[13] = value
        if t == 21:
            r[2] = (r[2] & 0xC0) | 3                    # a wand: three charges
        s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
        struct.pack_into("<h", s, CHAR * who + 0x77 + 2 * hand, i)
    return bytes(s)


def spells_clicks(hands) -> str:
    out = ""
    for who, hand, t, value, spell in hands:
        out += "rclick %d %d\nwait 1500\n" % HANDS[who][hand]
        if spell in TARGET:
            out += "click %d %d\nwait 1500\n" % FACE0
        out += "wait 2000\n"
    return out + "shot after\n"


# (step N5g) the camp's scenes: the camp opened (its icon), its buttons, the member picker's blocks, the spell screen's
# tabs, rows, Clear and Exit, and the yes and no of AskYesNo (tools/nui.py's places)
CAMP = (300, 185)
C_REST, C_MEM, C_PRAY, C_EXIT = (60, 27), (60, 44), (60, 61), (148, 129)
C_SCRIBE = (60, 78)                             # (step N7b)
BLOCK = {0: (210, 25), 1: (280, 25), 2: (210, 75), 3: (280, 75)}
TAB = {k: (20 + 32 * k, 25) for k in range(5)}
CLEAR, S_EXIT, YES, NO = (30, 132), (148, 132), (32, 64), (144, 64)


def row(r: int) -> tuple:
    return (40, 54 + 9 * r)


def clicks(*places, wait=1500) -> str:
    return "".join("click %d %d\nwait %d\n" % (x, y, wait) for x, y in places)


def camp_save(base: bytes, kind: str) -> bytes:
    """the camp's scenes' saves: "camp-mage" the fixture; "camp-cleric" members 0, 2 and 3 wounded (10 of 24, 5 of
    17, 9 of 18 hit points); "camp-poison" member 2 poisoned, 1 wounded, 3 starving; "camp-none" member 1 a paladin of
    level 3, member 2's spell book another item; "camp-dead" the mages dead and the clerics starving"""
    s = bytearray(base)
    if kind == "camp-cleric":
        for who, hp in ((0, 10), (2, 5), (3, 9)):
            s[CHAR * who + 0x1B] = hp
    elif kind == "camp-poison":
        s[CHAR * 2 + 1] |= 2
        s[CHAR * 1 + 0x1B] = 12
        s[CHAR * 3 + 0x23] = 0
    elif kind == "camp-none":
        s[CHAR * 1 + 0x20] = 2
        s[CHAR * 1 + 0x24] = 3
        book = s[CHAR * 2 + 0x77 + 2] | s[CHAR * 2 + 0x77 + 3] << 8
        s[ITEMS + ITEM * book + 4] = 28
    elif kind == "camp-scribe":                 # (step N7b) nine scrolls (type 22h) in members 0's and 1's places
        import struct
        book = struct.unpack_from("<l", s, CHAR * 3 + 0x73)[0] | 1 << 13      # (member 3 knows Fireball too, so
        struct.pack_into("<l", s, CHAR * 3 + 0x73, book)                       # a known spell's scroll comes after
        new = [k for k in range(1, 26) if not book & (1 << (k - 1))]
        old = [k for k in range(1, 26) if book & (1 << (k - 1)) and k > new[5]]
        vals = new[:6] + old[:1] + [27] + new[6:7]
        for item, v in zip((356, 357, 358, 359, 361, 362, 363, 364, 360), vals):
            s[ITEMS + ITEM * item + 4] = 0x22
            s[ITEMS + ITEM * item + 0x0D] = v
    elif kind == "camp-dead":
        for who in (2, 3):
            s[CHAR * who + 0x1B] = 0
        for who in (0, 1):
            s[CHAR * who + 0x23] = 0
    return bytes(s)


def camp_clicks(kind: str) -> str:
    if kind == "camp-mage":
        return (clicks(CAMP, C_MEM, BLOCK[3]) + clicks(row(0), row(1), row(0), TAB[1], row(0), TAB[2], TAB[4], TAB[0],
                                                       CLEAR, row(2), row(3), (40, 110), S_EXIT)
                + clicks(C_MEM, BLOCK[2]) + clicks(row(0), row(0), row(3), S_EXIT)
                + clicks(C_EXIT, wait=4000) + clicks(CAMP, C_REST, wait=2000) + "wait 20000\n"
                + clicks(C_EXIT) + "shot after changed\n")
    if kind == "camp-cleric":
        return (clicks(CAMP, C_PRAY, BLOCK[0]) + clicks(row(1), row(1), row(1), row(0), row(2), TAB[1], TAB[0], S_EXIT)
                + clicks(C_PRAY, BLOCK[1]) + clicks(row(1), row(1), row(1), row(1), S_EXIT)
                + clicks(C_REST, YES, wait=2000) + "wait 30000\n" + clicks(C_EXIT) + "shot after changed\n")
    if kind == "camp-poison":
        return (clicks(CAMP, C_REST, NO, C_REST, YES, wait=2000) + clicks(NO, wait=2000) + clicks(YES, wait=2000)
                + "wait 20000\n" + clicks(NO, wait=3000) + clicks(C_EXIT) + "shot after changed\n")
    if kind == "camp-scribe":
        # (step N7b) Scribe Scrolls: member 3's list (rows pressed, one below them: spells 2, 1, 9, 5), member 2's
        # (8, and below), member 3's again (11, 12, 27: Fireball's scroll struck off now), "none this Mage needs"
        # (member 3: Fireball known), member 2 scribes Fireball, "no scrolls"
        return (clicks(CAMP, C_SCRIBE, BLOCK[3]) + clicks(row(1), row(0), (40, 115), row(2), row(0), S_EXIT)
                + clicks(C_SCRIBE, BLOCK[2]) + clicks(row(0), row(5), S_EXIT)
                + clicks(C_SCRIBE, BLOCK[3]) + clicks(row(0), row(0), row(0))
                + clicks(C_SCRIBE, BLOCK[3], wait=3000) + clicks(C_SCRIBE, BLOCK[2]) + clicks(row(0))
                + clicks(C_SCRIBE, wait=3000) + clicks(C_EXIT, wait=3000) + "shot after changed\n")
    if kind == "camp-none":
        return (clicks(CAMP, C_MEM, BLOCK[2], wait=2000) + "wait 3000\n" + clicks(C_PRAY, BLOCK[1], wait=2000)
                + "wait 3000\n" + clicks(C_EXIT) + "shot after changed\n")
    return (clicks(CAMP, C_MEM, wait=2000) + "wait 3000\n" + clicks(C_PRAY, wait=2000) + "wait 3000\n"
            + clicks(C_EXIT) + "shot after changed\n")


CAMP_SCENES = ("camp-mage", "camp-cleric", "camp-poison", "camp-none", "camp-dead", "camp-scribe")


def fresh_save(base: bytes) -> bytes:
    """(step N5d) the fixture save with no level saved (gSavedLevels 0): LoadLevel makes level 1's monsters from its
    file (InitMonster), as a new game's"""
    import struct

    s = bytearray(base)
    struct.pack_into("<H", s, 0x5B2 + 8, 0)
    return bytes(s)


def inventory_clicks() -> tuple[str, str]:
    """the inventory scenes' clicks: "inv" (on hostshots.inventory_save, member 0 with all 27 places full, member 2
    a quiver of 2): member 0's inventory opened, each place's item taken and put in the next place (a chain of
    swaps, the refusals among them), the quiver's arrows taken and put back, closed; then member 2's quiver emptied
    one arrow at a time and filled again. "eat": the inventory opened, the rations eaten (the eat box), a place's
    item taken and offered to the eat box ("You may only eat food!"), put back"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nui

    def at(n):
        return "click %d %d\nwait 1200\n" % (n.x + n.w // 2, n.y + n.h // 2)

    nodes = nui.inventory_nodes()
    places = {n.slot: n for n in nodes if n.callback == "slot"}
    eat = next(n for n in nodes if n.callback == "eat")
    face0, face2 = "click 195 30\nwait 1500\n", "click 195 86\nwait 1500\n"
    close = "click 190 15\nwait 1500\n"
    chain = "".join(at(places[k]) + at(places[(k + 1) % 27]) for k in range(27)) + "shot chain changed\n"
    quiver = at(places[16]) * 6 + "shot quiver-%d\n"
    inv = face0 + chain + quiver % 0 + close + face2 + quiver % 2 + close
    eat_s = face0 + at(eat) + "shot eaten changed\n" + at(places[0]) + at(eat) + at(places[0]) + close
    return inv, eat_s


# "floor" (step N5b6): copies of six items on the party's cell and the cell ahead, at each place in the cell
# (RebuildItemList makes their lists when the save is read), then the floor's four nodes clicked in a chain: each
# place's first item taken and put at the next place, twice round
FLOOR_ITEMS = (356, 95, 23, 10, 1, 4)
STEP = (-32, 1, 32, -1)


def floor_save(base: bytes) -> bytes:
    import struct

    s = bytearray(base)
    cell, d = struct.unpack_from("<hh", s, 0x5B2 + 2)
    cells = (cell, (cell + STEP[d & 3]) & 1023)
    free = [i for i in range(1, 500) if struct.unpack_from("<h", s, ITEMS + ITEM * i + 6)[0] == -1]
    for k, t in enumerate(FLOOR_ITEMS):
        i = free.pop(0)
        r = bytearray(s[ITEMS + ITEM * t:ITEMS + ITEM * (t + 1)])
        r[5] = k & 3                                    # the place in the cell
        struct.pack_into("<hhh", r, 6, cells[k // 4 if k < 4 else 1], i, i)
        r[12] = s[0x5B2]                                # the level
        s[ITEMS + ITEM * i:ITEMS + ITEM * (i + 1)] = r
    return bytes(s)


def floor_clicks() -> str:
    sys.path.insert(0, str(ROOT / "tools"))
    import nui

    nodes = sorted((n for n in nui.map_nodes() if n.callback == "floor"), key=lambda n: n.slot)
    at = ["click %d %d\nwait 1200\n" % (n.x + n.w // 2, n.y + n.h // 2) for n in nodes]
    out = ""
    for _ in range(2):
        for k in range(4):
            out += at[k] + at[(k + 1) % 4]
    return out + "shot floor changed\n"


def identified_save(base: bytes) -> bytes:
    """every item identified (flags bit 6) and given a value, as tools/nrules.py names tests the names: -3 to 9 for
    weapons and armour (cursed, plain, "+n"), 0 to 12 for the rest"""
    sys.path.insert(0, str(ROOT / "tools"))
    import nbake as nb
    import nui

    g = nui.Game(nb.Level(1), base)
    s = bytearray(base)
    for i in range(500):
        o = ITEMS + ITEM * i
        s[o + 2] |= 0x40
        cls = g.types[base[o + 4]][14] & 0x7F if base[o + 4] < len(g.types) else 0
        s[o + 13] = (((i % 13) - 3) if cls < 4 else i % 13) & 0xFF
    return bytes(s)


def scenes(replay) -> tuple[list, dict]:
    """level D's scenes as playtest jobs, and their game directories: "heal" (heal_save's potions drunk); "take" and
    "take-ided" (each hand of the fixture's party left-clicked twice: its item taken onto the pointer, SetMouseItem
    with its name and " taken.", and put back; on the fixture save, and with identified_save's names); "use" (USE's
    items right-clicked: UseItemSlot's messages and refusals)"""
    from port import playtest

    saves = OUT / "saves"
    saves.mkdir(parents=True, exist_ok=True)
    base = (REPO / "eob" / "EOBDATA.SAV").read_bytes()
    start = "wait 40000\nkey ENTER\nwait 6000\nshot start\n"
    heal = "".join("rclick %d %d\nwait 1500\nshot m%dh%d changed\n" % (x, y, who, hand)
                   for who in sorted(HANDS) for hand, (x, y) in enumerate(HANDS[who]))
    take = "".join("click %d %d\nwait 1000\nshot m%dh%dt changed\nclick %d %d\nwait 1000\n" % (x, y, who, hand, x, y)
                   for who in sorted(HANDS) for hand, (x, y) in enumerate(HANDS[who]))
    jobs, dirs = [], {}
    import hostshots

    inv, eat = inventory_clicks()
    for name, save, clicks in (("heal", heal_save(base), heal), ("take", base, take),
                               ("take-ided", identified_save(base), take), ("use", use_save(base), heal),
                               ("inv", hostshots.inventory_save(base, 0), inv), ("eat", eat_save(base), eat),
                               ("floor", floor_save(base), floor_clicks()),
                               ("timed", heal_save(base, TIMED), timed_clicks()),
                               ("monsters", monsters_save(base), "wait 30000\nshot half changed\nwait 30000\n"
                                                                 "shot after changed\n"),
                               ("fresh", fresh_save(base), "wait 20000\nshot after\n"),
                               ("melee", melee_save(base), melee_clicks())) + tuple(
                               (name, spells_save(base, hands), spells_clicks(hands)) for name, hands in spell_scenes()) + tuple(
                               (k, camp_save(base, k), camp_clicks(k)) for k in CAMP_SCENES):
        sp = saves / (name + ".SAV")
        sp.write_bytes(save)
        dirs[name] = replay.game_dir(OUT / ("scene-%s-game" % name), sp)
        jobs.append((name, playtest.parse("save %s\n" % name + start + clicks)))
    # (step N6a) "triggers": the fixture's party steps forward, and the probe (LEVD_TRIGGERS: tools/levd/probe.c
    # triggers) runs every level's every trigger then
    sp = saves / "triggers.SAV"
    sp.write_bytes(base)
    dirs["triggers"] = replay.game_dir(OUT / "scene-triggers-game", sp)
    moves = "".join("click %s\nwait 3000\n" % c for c in ("35 134", "35 152", "11 152", "57 152", "11 134", "35 134"))
    jobs.append(("triggers", playtest.parse("save triggers\n" + start + moves + "wait 30000\n")))
    # (step N6d) "walls": the same, the probe (LEVD_WALLS: probe.c walls) pressing every level's every wall that has a
    # handler, at each of its rectangles as the CoCo bakes them (tools/nrules.py walltab) and beside them, and using
    # ActivateWallAhead there
    sp = saves / "walls.SAV"
    sp.write_bytes(base)
    dirs["walls"] = replay.game_dir(OUT / "scene-walls-game", sp)
    jobs.append(("walls", playtest.parse("save walls\n" + start + moves + "wait 30000\n")))
    # (step N7a) "saves": the same, the probe (LEVD_SAVES: probe.c saves) saving, loading and dropping members
    sp = saves / "saves.SAV"
    sp.write_bytes(base)
    dirs["saves"] = replay.game_dir(OUT / "scene-saves-game", sp)
    jobs.append(("saves", playtest.parse("save saves\n" + start + moves + "wait 30000\n")))
    # (step N7c1) "panels": the same, the probe (LEVD_PANELS: probe.c panels) running each event panel with its answers
    sp = saves / "panels.SAV"
    sp.write_bytes(base)
    dirs["panels"] = replay.game_dir(OUT / "scene-panels-game", sp)
    jobs.append(("panels", playtest.parse("save panels\n" + start + moves + "wait 30000\n")))
    # (step N9b) "keys": the same, on the floor scene's save, the probe (LEVD_KEYS: probe.c keys) with the mouse off
    sp = saves / "keys.SAV"
    sp.write_bytes(floor_save(base))
    dirs["keys"] = replay.game_dir(OUT / "scene-keys-game", sp)
    jobs.append(("keys", playtest.parse("save keys\n" + start + moves + "wait 30000\n")))
    return jobs, dirs


def walltabs() -> Path:
    """(step N6d) the twelve levels' walls as the CoCo bakes them (tools/nrules.py walltab), 1,024 bytes a level, for the
    probe's walls scene"""
    import nrules

    f = OUT / "walltabs.bin"
    f.write_bytes(b"".join(nrules.walltab(n).ljust(1024, b"\0") for n in range(1, 13)))
    return f


def quiet(fn, *args):
    """fn's answer and what it printed"""
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = fn(*args)
    return ok, buf.getvalue()


def first(text: str) -> str:
    """the first line of a replay's report that is not a checkpoint the same"""
    for ln in text.splitlines():
        if "the same" not in ln:
            return ln.strip()
    return ""


def cmd_run() -> int:
    from port import replay, playtest
    import concurrent.futures as cf

    bad = []
    goldens = sorted(p.name[:-len(".clock.json")] for p in replay.GOLDEN.glob("*.clock.json")
                     if "port" in __import__("json").loads(p.read_text()))
    stock = str(REPO / "build" / "port" / "eob-port-headless")
    passed = 0
    for name in goldens:
        os.environ.pop("LEVD_OUT", None)
        ok0, text0 = quiet(replay.replay, name, stock)
        os.environ["LEVD_OUT"] = str(fresh(RUNS / ("golden-" + name)))
        ok1, text1 = quiet(replay.replay, name, str(EXE))
        passed += ok1
        same = ok0 == ok1 and text0 == text1
        print("nlevd: golden %-14s %s, %s" % (name, "its checkpoints the oracle's" if ok1 else
                                              "not the oracle's at every checkpoint (%s)" % first(text1),
                                              "the same replay as the port's" if same else "NOT the port's replay"),
              flush=True)
        if not same:
            bad.append("golden " + name)
    os.environ.pop("LEVD_OUT", None)
    jobs = [(n, playtest.parse((playtest.SCRIPTS / (n + ".play")).read_text()))
            for n in sorted(p.stem for p in playtest.SCRIPTS.glob("*.play"))]
    for s in range(MONKEY):
        sv = s % 2 == 0
        jobs.append(("monkey-%d-%s" % (s, "save" if sv else "new"),
                     playtest.parse(playtest.monkey_script(s, sv, 240000)[0])))
    playtest.OUT.mkdir(parents=True, exist_ok=True)
    gamedirs = playtest.gamedirs_for({r.save for _, rs in jobs for r in rs})
    sj, sg = scenes(replay)
    jobs += [("levd-" + n, rs) for n, rs in sj]
    gamedirs.update(sg)
    with cf.ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        futs = {pool.submit(playtest.play, n, rs, EXE, gamedirs, dict({"LEVD_OUT": str(fresh(RUNS / ("play-" + n)))},
                                                                     **({"LEVD_TRIGGERS": "1"} if n == "levd-triggers"
                                                                        else {"LEVD_WALLS": str(walltabs())}
                                                                        if n == "levd-walls"
                                                                        else {"LEVD_SAVES": "1"}
                                                                        if n == "levd-saves"
                                                                        else {"LEVD_PANELS": "1"}
                                                                        if n == "levd-panels"
                                                                        else {"LEVD_KEYS": "1"}
                                                                        if n == "levd-keys" else {}))): n
                for n, rs in jobs}
        for f in cf.as_completed(futs):
            r = f.result()
            print("nlevd: playtest %-24s %s" % (r.name, "ok" if not r.problems else "FAIL"), flush=True)
            if r.problems:
                bad.append("playtest " + r.name)
                for p in r.problems:
                    print("    " + p)
    if bad:
        print("nlevd: the probed port failed: %s" % ", ".join(bad))
        return 1
    print("nlevd: %d goldens played on the probed port as on the port (%d of them the oracle's at every checkpoint), "
          "%d playtests ok" % (len(goldens), passed, len(jobs)))
    return 0


# the record kinds (src/rules/host/main.c levd) and the functions they are
KINDS = (("D", "RollDice"), ("M", "MemberIs"), ("H", "HealCharacter"), ("C", "ItemClassAllowed"),
         ("U", "CanUseHand"), ("S", "ScanListItem"), ("P", "SetMouseItem"), ("X", "state rules"),
         ("Q", "ClickFloorItem"), ("R", "RebuildItemList"), ("T", "clock rules"), ("W", "monster rules"),
         ("Z", "script rules"))


def cmd_check() -> int:
    import nrules

    nrules.cmd_host()
    levels = nrules.lvtab(nrules.HOST.parent / "levels.bin")   # (step N6c) the levels' files, for a level change
    rows, total, bad = [], {k: [0, 0] for k, _ in KINDS}, []
    calls = {}                          # the probe's counts (its N lines)
    strays = skipped = 0
    ops, exprs = [0] * 26, [0] * 39               # (step N6a) the scripts' opcodes run, by FFh - op; expressions' bytes
    for d in sorted(RUNS.iterdir()):
        files = sorted(str(f) for f in d.glob("*.levd"))
        if not files:
            rows.append((d.name, None))
            continue
        for f in files:
            for ln in Path(f).read_text().splitlines():
                if ln.startswith("N "):
                    n, c, _k = ln[2:].rsplit(" ", 2)
                    calls[n] = calls.get(n, 0) + int(c)
        r = subprocess.run([str(nrules.HOST), "levd"] + files, capture_output=True, text=True,
                           env=dict(os.environ, LEVD_LEVELS=str(levels)))
        got = {}
        for ln in r.stdout.splitlines():
            p = ln.split()
            if p[:2] == ["levd", "strays"]:
                strays += int(p[2])
            elif p[:2] == ["levd", "skipped"]:
                skipped += int(p[2])
            elif p[:2] == ["levd", "ops"]:
                ops = [a + int(b) for a, b in zip(ops, p[2:])]
            elif p[:2] == ["levd", "exprs"]:
                exprs = [a + int(b) for a, b in zip(exprs, p[2:])]
            elif p[0] == "levd":
                got[p[1]] = (int(p[2]), int(p[3]))
                total[p[1]][0] += int(p[2])
                total[p[1]][1] += int(p[3])
            elif p[0] == "x":
                bad.append(ln[2:])
        rows.append((d.name, got))
    w = 13
    print("%-24s" % "session" + "".join("%*s" % (w, n[:w - 1]) for _, n in KINDS))
    for name, got in rows:
        if got is None:
            print("%-24s%*s" % (name, w, "no calls"))
            continue
        print("%-24s" % name + "".join("%*s" % (w, "%d/%d" % got.get(k, (0, 0))) for k, _ in KINDS))
    print("%-24s" % "all" + "".join("%*s" % (w, "%d/%d" % tuple(total[k])) for k, _ in KINDS))
    print("(same/differ; the calls made: %s (the state rules', ClickFloorItem's and RebuildItemList's counted together); "
          "MemberIs, ItemClassAllowed, CanUseHand and ScanListItem one record a distinct call, %d of MemberIs's of "
          "members -1 or 6, outside the party; %d calls not compared: a remapped icon (N5f), "
          "uses of later steps: attacks, spells, a spell's end)"
          % (", ".join("%s %d" % (n, c) for n, c in calls.items()), strays, skipped))
    print("(the scripts' opcodes run on the host build, FFh down to E6h: %s; the expressions' bytes, literals then DAh "
          "up to FFh: %s)" % (" ".join(str(v) for v in ops), " ".join(str(v) for v in exprs)))
    for b in bad[:20]:
        print("nlevd: " + b.replace(str(RUNS) + "/", ""))
    nbad = sum(v[1] for v in total.values())
    untested = [n for k, n in KINDS if total[k][0] == 0]
    print("nlevd: %d checkpoints, %d differ from the host build%s"
          % (sum(v[0] + v[1] for v in total.values()), nbad,
             "; never reached: " + ", ".join(untested) if untested else ""))
    return 1 if nbad or untested or not new_game_check() else 0


def new_game_check() -> bool:
    """(step N7d3) the CoCo's new game (tools/nsave.py new, the card's NEW.DAT) against the PC's state as
    GiveStartingEquipment begins (its first X q record): the same but for the members (character creation's) and
    the header's first three words (ResetMapScreen's, later on the PC)"""
    import nsave
    line = None
    for f in sorted(RUNS.glob("*/*.levd")):
        with open(f) as fh:
            line = next((ln for ln in fh if ln.startswith("X q ")), None)
        if line:
            break
    if line is None:
        print("nlevd: no session reaches GiveStartingEquipment (tests/playtest/new-game.play)")
        return False
    pc = bytes.fromhex(line.split()[9])
    new = nsave.new_state()
    diff = [k for k in range(nsave.CHAR * nsave.NCHAR, nsave.SIZE) if pc[k] != new[k]
            and not nsave.CHAR * nsave.NCHAR <= k < nsave.CHAR * nsave.NCHAR + 6]
    head = bytes(new[nsave.CHAR * nsave.NCHAR:nsave.CHAR * nsave.NCHAR + 6])
    print("nlevd: a new game's state (nsave.py new): %s; its header's level, cell and facing %s (ResetMapScreen's)"
          % ("the PC's but for the members" if not diff else "%d bytes differ from the PC's, the first at %04x"
             % (len(diff), diff[0]), head.hex()))
    return not diff and head == bytes.fromhex("0100ea010000")


def main(argv) -> int:
    what = argv[1] if len(argv) > 1 else ""
    sys.path.insert(0, str(ROOT / "tools"))
    if what == "build":
        return cmd_build()
    if what == "run":
        return cmd_run()
    if what == "check":
        return cmd_check()
    if what == "all":
        return cmd_build() or cmd_run() or cmd_check()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
