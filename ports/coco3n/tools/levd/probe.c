/* probe.c: level D's probe (docs/PLAN.md 5, step N5a), linked into a copy of the decomp's port (port/, translated
   from src/ by tools/port/tc2c.py) by tools/nlevd.py. The functions the native rules have are renamed REAL_ in
   copies of their generated units, so every call of them, from any unit (the defining one too) and through the
   port's table of code addresses, comes here first: the game state the function reads before the call, its
   arguments, its answer and the state after go to a file of records, and the call goes on unchanged. The probe
   only reads the arena, so the port plays as before (nlevd.py run plays the goldens on it and on the port as built,
   and expects the same replay from both).

   The records, one a line, the game state in the native rules' order (src/rules/state.h, EOBDATA.SAV's blocks less
   LEVELS.TMP), multi-byte fields as the PC has them (little-endian, as the host build reads them):
     D seed count sides bonus answer seed'       RollDice (082C:0458): rand's 32-bit state (ds:8784) before, after
     M who mask answer CHAR                      MemberIs (0D1C:0670): the member's 243-byte record (ds:F580)
     H who amount redraws STATE STATE'           HealCharacter (0DE8:0ADB): the 8,621 bytes of the state before and
                                                 after, and how many times it had RedrawMember (1547:0991) run
     C who item answer CHAR ITEM                 ItemClassAllowed (0BD2:11FD): the member's record, the item's (14
                                                 bytes, gItems ds:8DD0)
     U who flag answer CHAR ITEM0 ITEM1          CanUseHand (0D1C:07DB): the member's record, its hands' items'
     S head target type count answer ITEMS       ScanListItem (0BD2:0385): the list's first item (the word at the
                                                 far pointer it is given), all 500 item records
     P item region off flags after hx hy ITEM TEXT  SetMouseItem (07A9:010C): gTextRegion (ds:811F), gMouseDisabled
                                                 (ds:814A), gPartySpellFlags (ds:FBD2), the item's record before;
                                                 gMouseItem after (ds:FBCE), the pointer's hot spot (ds:8158,
                                                 ds:815A) and what DrawText printed meanwhile (hex, - none)
     X f who arg panel region off seed seed' STATE STATE' TEXT  a rule that changes the state (step N5b3): f is S
                                                 SwapSelectedItem
                                                 (0BD2:0C8E), A ComputeArmourClass (0DE8:0D5E), E ApplyItemEffect
                                                 (0BD2:0D2D), U UseItemSlot (0BD2:1001), I UseSelectedItem
                                                 (0BD2:0BA0, who gInventoryMember), F EatFood (0ACD:07E0), (step
                                                 N7d3) r RollCharacterStats (ovl0:1BF2), q GiveStartingEquipment
                                                 (ovl0:26C6), b GiveStartingSpellBooks (ovl0:280D) or z SetBaseStats
                                                 (ovl0:284A); arg
                                                 the row or slot (0
                                                 for A); gPanelMode (ds:FB44), gTextRegion, gMouseDisabled; rand's
                                                 state before and after; the whole game state before and after; what
                                                 DrawText printed (- none)
     Q slot cell dir front wall flags h0 h1 h0' h1' region seed seed' STATE STATE' TEXT
                                                 ClickFloorItem (0ACD:0644, step N5b6): its slot (the action's
                                                 +38h), gPartyCell and gPartyDir, gViewFrontSide (ds:A9C6), the
                                                 wall the cell ahead shows it (gMaze) and its gWallTypeFlags; the
                                                 heads of the party's cell and the cell ahead (gMazeItems, ds:B899
                                                 + 9 a cell) before and after
     R level HEADS STATE STATE' HEADS'           RebuildItemList (ovl3:0951): gCurLevel, the 1024 heads before
                                                 and after, the state before and after
     T f who a b c d e panel region sel seed seed' TICKS EFX EFX' STATE STATE' TEXT ARG
                                                 the clock's rules (step N5c): f is C RunCharEffects(who) (1414:07CA),
                                                 F DecayMemberState (1414:0C82), V AdvanceCharTimers (ovl3:12F1), D
                                                 DamageCharacter(who, a) (0DE8:09B9), Z ApplyStatusEffect(who, mask a,
                                                 attack b, count c, kind d, skip e) (0DE8:101A; ARG its text, in hex) or
                                                 G ApplyCharEffect(who, interval a, kind b, first_empty c) (1414:05ED);
                                                 gPanelMode, gTextRegion, gInventoryMember (ds:A99A); rand's state;
                                                 gGameTicks (ds:8492, hex) and gEffects' 16 entries (ds:5BA8, bytes 4 to
                                                 15 of each: period, expiry, argument, its byte, armed) before and
                                                 after; the state; what DrawText printed (- none); ARG - but for Z
     W f a b c d e g h i j k l cell dir panel region sel seed seed' vd vd' cnt cnt' VCELL MAZE FLAGS MONS STATE
       TICKS EFX MONS' STATE' EFX' TEXT
                                                 the monsters' rules (step N5d): f is U UpdateMonsters(a) (08E6:0CC8),
                                                 A AlertNearbyMonsters (08E6:0150), I InitMonster(a to l) (08E6:131D),
                                                 O RandomiseMonsterOffsets (1414:0CE7), (step N5e) B UseItem(who,
                                                 slot, field) (0DE8:0763), F MoveDDEffects (1414:0285), D
                                                 UpdateDDEffects (1414:0D63); L LoadLevel's (ovl3:0A7C)
                                                 monsters' periods (a the level; written at its end, EFX before the
                                                 call); gPartyCell, gPartyDir, gPanelMode, gTextRegion,
                                                 gInventoryMember; rand's state; gViewDirty (ds:DF4C) before and after;
                                                 the cells whose monster count (gMaze +4) is not the records' before
                                                 and after; gViewCellIds' 15 words (ds:A9C8); the maze's four walls a
                                                 cell (gMaze, 4096 bytes), gWallTypeFlags (ds:194B, 256), gMonsters
                                                 (ds:8A82, 840), the state, the clock; MAZE, FLAGS, MONS and STATE are
                                                 = when they are the last W record's (of this file), MONS', STATE' and
                                                 EFX' = when they are this record's before; then (step N5e) FL HEADS
                                                 MAZE' FL' HEADS' cm: gProjectiles (ds:DD2C, 180 bytes) and the cells'
                                                 item lists (gMazeItems, 1024 words) before (= the last W record's),
                                                 the maze, the flights and the lists after (= this record's before),
                                                 gCurMember (ds:DCFA), gGameTicks after (hex)
   (step N5g) W's f may also be K SelectPartyMember(message; a[10] its answer), M SpellSlotScreen(who, pray), R
   CampLoop (a[10] its answer) or Q SortSpellSlots(who); those records end with CS CS' IN mouse: eov1's globals ds:FD9A
   to ds:FE2D before and after, the input the call read (DispatchKeyWait's answers and the pointer, ReadKey's; runs
   of the same counted) and gMouseDisabled (ds:814A).
   (step N9b) W's f may also be k HandleMapKey(a[0] the key; a[1] to a[4] gCursorSlot ds:F51A, gPickViewPos ds:EFB2,
   gPickFirstItem ds:F3BA and gInventoryMember before, a[5] to a[7] the first three after) (0ACD:0D9D), m
   PickOrSwapMember(a[0] the slot) (0ACD:0264) or n CancelMemberSwap (0393), with a[1] gFlag (ds:F3B9: the spell panel
   up) before, a[2] gMovingMember (ds:FB34) before and after (a[3]), a[4] gInventoryMember before.
     O off cursor                                before a record: gMouseDisabled and gCursorSlot as they were before its
                                                 call, when they are not the last O line's (0 and 0 at first)
   Since step N5c the X records end with the clock as T has it, and the ticks after the call: TICKS EFX EFX' TICKS'
   (FlashPartyMembers takes 16 ticks of the PC's clock inside ApplyItemEffect).
     N name calls kept                           at the end: the calls of each, and how many were written
   M, C, U and S keep one record a distinct call (the same arguments, answer and bytes).
   LEVD_OUT names the directory; each process writes <pid>.levd there. Without it the probe writes nothing. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "tcport.h"
#include "tclib.h"
#include "ported.h"

s16 REAL_RollDice(s8 count, s8 sides, s8 bonus);
s16 REAL_MemberIs(s16 who, s16 mask);
void REAL_HealCharacter(s16 who, s16 amount);
void REAL_RedrawMember(s16 who);
s16 REAL_ItemClassAllowed(s16 who, s16 item);
s16 REAL_CanUseHand(s16 who, s16 flag);
s16 REAL_ScanListItem(farptr head, s16 target, s16 type, s16 count);
void REAL_SetMouseItem(s16 item);
void REAL_DrawText(farptr text);
void REAL_SwapSelectedItem(s16 who, s16 row);
void REAL_ComputeArmourClass(s16 who);
void REAL_RollCharacterStats(s16 who);
void REAL_GiveStartingEquipment(void);
void REAL_GiveStartingSpellBooks(void);
void REAL_SetBaseStats(void);
void REAL_ApplyItemEffect(s16 who, s16 slot);
void REAL_UseItemSlot(s16 who, s16 slot);
void REAL_UseSelectedItem(s16 slot);
void REAL_EatFood(s16 index);
s16 REAL_ClickFloorItem(farptr action);
void REAL_RebuildItemList(void);
void REAL_RunCharEffects(s16 who);
void REAL_DecayMemberState(void);
void REAL_AdvanceCharTimers(void);
void REAL_DamageCharacter(s16 who, s16 amount);
void REAL_ApplyStatusEffect(s16 who, s16 mask, farptr text, s16 attack, s16 count, s16 value, s16 skip);
void REAL_ApplyCharEffect(s8 who, s32 interval, s8 value, s8 first_empty);
void REAL_UpdateMonsters(s16 kind);
void REAL_AlertNearbyMonsters(void);
void REAL_InitMonster(s16 index, s16 kind, s16 id, s16 frame, s16 orient, s16 b0, s16 m07, s16 type, s16 timer,
                      s16 m12, s16 m14);
void REAL_RandomiseMonsterOffsets(void);
void REAL_UseItem(s16 who, s16 slot, s16 field);
void REAL_MoveDDEffects(s16 unused);
void REAL_UpdateDDEffects(void);
void REAL_CastSpell(s16 action, s16 kind);
s16 REAL_CastSpellOnTarget(farptr rec);
void REAL_TurnUndead(void);
void REAL_UseWandItem(s16 who, s16 slot);
s16 REAL_SelectPartyMember(s16 message);
void REAL_SpellSlotScreen(s16 who, s16 pray);
void REAL_ScribeScrolls(void);
s16 REAL_CampLoop(void);
void REAL_SortSpellSlots(s16 who);
s16 REAL_DispatchKeyWait(farptr head);
s16 REAL_ReadKey(void);
s16 REAL_WaitKeyEvent(void);
void REAL_RunCellScript(s16 cell, s16 mode);
void REAL_MoveParty(s16 cell);
void REAL_TickLevelScriptTimer(void);
void REAL_StepDoor(s16 who);
void REAL_CharOverlay(s16 mode);
void REAL_LoadLevelState(s16 action);
void REAL_SaveLevelState(s16 level);
void REAL_LoadLevel(s16 level);
void REAL_PlaySound(s16 sound);
void REAL_PlaySoundAtCell(s16 sound, s16 cell);
s16 REAL_DispatchWallHandler(s16 id, s16 slot);
s16 REAL_SaveGame(void);
void REAL_AgeCharTimers(void);
s16 REAL_LoadGame(void);
void REAL_DropCharacter(s16 who);
void REAL_HandleMapKey(s16 key);
s16 REAL_PickOrSwapMember(farptr action);
s16 REAL_CancelMemberSwap(farptr action);
void HandleMapKey(s16 key);
s16 PickOrSwapMember(farptr action);
s16 CancelMemberSwap(farptr action);
s16 SaveGame(void);
s16 LoadGame(void);
void DropCharacter(s16 who);
void LoadLevel(s16 level);
void SaveLevelState(s16 level);
void ResetLevel(void);

#define RAND_SEED 0x8784u           /* port/runtime/tcdos.c, Borland's rand state */
#define STATE_SIZE 0x21AD
#define CAP_D 200000L               /* records kept of each function in one process */
#define CAP_M 20000L
#define CAP_H 2000L
#define CAP_X 20000L                /* C, U and S: distinct records */

/* where state.h's blocks are in DGROUP: gChars, the header gCurLevel to gGameFlags, gItems, the three options
   (gTunesOn, gSoundOn, gBarGraphsOn: one byte each in the save) and gSpellItemTypes (src/EOV3.C LoadGame) */
static const struct { u16 off, size; } BLOCKS[] = {
    {0xF580, 1458}, {0xFBC8, 64}, {0x8DD0, 7000}, {0x80E8, 1}, {0x80E6, 1}, {0xF43C, 1}, {0xAD20, 96}};

static FILE *out;
static int opened;
#define NFN 11
static long calls[NFN], kept[NFN];
static long redraws;

static void at_end(void)
{
    static const char *names[NFN] = {"RollDice", "MemberIs", "HealCharacter", "ItemClassAllowed", "CanUseHand",
                                     "ScanListItem", "SetMouseItem", "state rules", "clock rules", "monster rules",
                                     "script rules"};
    int k;

    if (out == 0) {
        return;
    }
    for (k = 0; k < NFN; k++) {
        fprintf(out, "N %s %ld %ld\n", names[k], calls[k], kept[k]);
    }
    fclose(out);
    out = 0;
}

static FILE *file(void)
{
    char path[1024];
    const char *dir;

    if (!opened) {
        opened = 1;
        dir = getenv("LEVD_OUT");
        if (dir != 0 && *dir != 0) {
            snprintf(path, sizeof path, "%s/%d.levd", dir, (int)getpid());
            out = fopen(path, "w");
            if (out != 0) {
                atexit(at_end);
            }
        }
    }
    return out;
}

/* the arena read directly, not through tc_ld_u8, so the probe's reads are never the game's accesses (the replay's
   clock counts reads of what a handler wrote, port/include/tcport.h tc_ld_byte) */
static u8 peek(farptr p)
{
    return tc_mem[TC_LINEAR(p)];
}

static u32 peek32(farptr p)
{
    return (u32)peek(p) | (u32)peek(tc_fp_add(p, 1)) << 8 | (u32)peek(tc_fp_add(p, 2)) << 16 |
           (u32)peek(tc_fp_add(p, 3)) << 24;
}

static void hex(FILE *f, farptr p, unsigned n)
{
    unsigned k;

    for (k = 0; k < n; k++) {
        fprintf(f, "%02x", peek(tc_fp_add(p, (u16)k)));
    }
}

static void state(FILE *f)
{
    unsigned k;

    fputc(' ', f);
    for (k = 0; k < sizeof BLOCKS / sizeof BLOCKS[0]; k++) {
        hex(f, TC_MKFP(tc_ds, BLOCKS[k].off), BLOCKS[k].size);
    }
}

/* MemberIs is asked the same of the same record many times a frame: one record for each distinct call */
#define SEEN 65536
static u64 seen[SEEN];

static int fresh(u64 h)
{
    u32 k;

    if (h == 0) {
        h = 1;
    }
    k = (u32)(h % SEEN);
    while (seen[k] != 0) {
        if (seen[k] == h) {
            return 0;
        }
        k = (k + 1) % SEEN;
    }
    seen[k] = h;
    return 1;
}

s16 RollDice(s8 count, s8 sides, s8 bonus)
{
    FILE *f = file();
    u32 before = peek32(TC_MKFP(tc_ds, RAND_SEED));
    s16 r = REAL_RollDice(count, sides, bonus);

    calls[0]++;
    if (f != 0 && kept[0] < CAP_D) {
        kept[0]++;
        fprintf(f, "D %08x %d %d %d %d %08x\n", (unsigned)before, count, sides, bonus, r,
                (unsigned)peek32(TC_MKFP(tc_ds, RAND_SEED)));
    }
    return r;
}

s16 MemberIs(s16 who, s16 mask)
{
    FILE *f = file();
    s16 r = REAL_MemberIs(who, mask);
    farptr rec = TC_MKFP(tc_ds, (u16)(0xF580u + (u16)who * 243u));
    u64 h = 1469598103934665603ULL;
    unsigned k;

    calls[1]++;
    if (f != 0 && kept[1] < CAP_M) {
        h = (h ^ (u16)who) * 1099511628211ULL;
        h = (h ^ (u16)mask) * 1099511628211ULL;
        h = (h ^ (u16)r) * 1099511628211ULL;
        for (k = 0; k < 243; k++) {
            h = (h ^ peek(tc_fp_add(rec, (u16)k))) * 1099511628211ULL;
        }
        if (fresh(h)) {
            kept[1]++;
            fprintf(f, "M %d %d %d ", who, mask, r);
            hex(f, rec, 243);
            fputc('\n', f);
        }
    }
    return r;
}

void RedrawMember(s16 who)
{
    redraws++;
    REAL_RedrawMember(who);
}

void HealCharacter(s16 who, s16 amount)
{
    FILE *f = file();
    char *before = 0;
    size_t n = 0;
    FILE *mem;
    long r0 = redraws;

    calls[2]++;
    if (f == 0 || kept[2] >= CAP_H) {
        REAL_HealCharacter(who, amount);
        return;
    }
    mem = open_memstream(&before, &n);
    state(mem);
    fclose(mem);
    REAL_HealCharacter(who, amount);
    kept[2]++;
    fprintf(f, "H %d %d %ld%s", who, amount, redraws - r0, before);
    state(f);
    fputc('\n', f);
    free(before);
}

/* the hash of a record's bytes, FNV-1a, for one record a distinct call */
static u64 mix(u64 h, u32 v)
{
    return (h ^ v) * 1099511628211ULL;
}

static u64 mixmem(u64 h, farptr p, unsigned n)
{
    unsigned k;

    for (k = 0; k < n; k++) {
        h = mix(h, peek(tc_fp_add(p, (u16)k)));
    }
    return h;
}

#define CHARP(who) TC_MKFP(tc_ds, (u16)(0xF580u + (u16)(who) * 243u))
#define ITEMP(i) TC_MKFP(tc_ds, (u16)(0x8DD0u + (u16)(i) * 14u))

s16 ItemClassAllowed(s16 who, s16 item)
{
    FILE *f = file();
    s16 r = REAL_ItemClassAllowed(who, item);
    u64 h;

    calls[3]++;
    if (f != 0 && kept[3] < CAP_X) {
        h = mix(mix(mix(mix(1469598103934665603ULL, 'C'), (u16)who), (u16)item), (u16)r);
        h = mixmem(mixmem(h, CHARP(who), 243), ITEMP(item), 14);
        if (fresh(h)) {
            kept[3]++;
            fprintf(f, "C %d %d %d ", who, item, r);
            hex(f, CHARP(who), 243);
            fputc(' ', f);
            hex(f, ITEMP(item), 14);
            fputc(' ', f);
            hex(f, TC_MKFP(tc_ds, 0xAD20), 96);   /* (step N5f) gSpellItemTypes: the spell-made types */
            fputc('\n', f);
        }
    }
    return r;
}

s16 CanUseHand(s16 who, s16 flag)
{
    FILE *f = file();
    s16 r = REAL_CanUseHand(who, flag);
    s16 i0 = (s16)(peek(tc_fp_add(CHARP(who), 0x77)) | peek(tc_fp_add(CHARP(who), 0x78)) << 8);
    s16 i1 = (s16)(peek(tc_fp_add(CHARP(who), 0x79)) | peek(tc_fp_add(CHARP(who), 0x7A)) << 8);
    u64 h;

    calls[4]++;
    if (f != 0 && kept[4] < CAP_X) {
        h = mix(mix(mix(mix(1469598103934665603ULL, 'U'), (u16)who), (u16)flag), (u16)r);
        h = mixmem(mixmem(mixmem(h, CHARP(who), 243), ITEMP(i0), 14), ITEMP(i1), 14);
        if (fresh(h)) {
            kept[4]++;
            fprintf(f, "U %d %d %d ", who, flag, r);
            hex(f, CHARP(who), 243);
            fputc(' ', f);
            hex(f, ITEMP(i0), 14);
            fputc(' ', f);
            hex(f, ITEMP(i1), 14);
            fputc(' ', f);
            hex(f, TC_MKFP(tc_ds, 0xAD20), 96);
            fputc('\n', f);
        }
    }
    return r;
}

s16 ScanListItem(farptr head, s16 target, s16 type, s16 count)
{
    FILE *f = file();
    s16 first = (s16)(peek(head) | peek(tc_fp_add(head, 1)) << 8);
    s16 r = REAL_ScanListItem(head, target, type, count);
    u64 h;

    calls[5]++;
    if (f != 0 && kept[5] < CAP_X) {
        h = mix(mix(mix(mix(mix(mix(1469598103934665603ULL, 'S'), (u16)first), (u16)target), (u16)type),
                    (u16)count), (u16)r);
        h = mixmem(h, ITEMP(0), 7000);
        if (fresh(h)) {
            kept[5]++;
            fprintf(f, "S %d %d %d %d %d ", first, target, type, count, r);
            hex(f, ITEMP(0), 7000);
            fputc('\n', f);
        }
    }
    return r;
}

/* DrawText's text while a probed rule runs (the rules nest: each record takes what was printed since it began) */
static int in_smi;
static char smi_text[8000];               /* (8000: the rest's messages, step N5g) */
static unsigned smi_n;

void DrawText(farptr text)
{
    unsigned k;
    u8 c;

    if (in_smi) {
        for (k = 0; (c = peek(tc_fp_add(text, (u16)k))) != 0 && smi_n < sizeof smi_text - 1; k++) {
            smi_text[smi_n++] = (char)c;
        }
    }
    REAL_DrawText(text);
}

static s16 peek16(u16 off)
{
    return (s16)(peek(TC_MKFP(tc_ds, off)) | peek(TC_MKFP(tc_ds, (u16)(off + 1u))) << 8);
}

/* (step N9b) the mouse off and the hand cursor, as they were before the record's call */
static int o_off, o_cur;

static void o_line(FILE *f, int off, int cur)
{
    if (off != o_off || cur != o_cur) {
        o_off = off;
        o_cur = cur;
        fprintf(f, "O %d %d\n", off, cur);
    }
}

#define CURSOR ((s8)peek(TC_MKFP(tc_ds, 0xF51A)))

void SetMouseItem(s16 item)
{
    FILE *f = file();
    s16 region = peek16(0x811F), off = peek16(0x814A);
    u8 flags = peek(TC_MKFP(tc_ds, 0xFBD2));
    static u8 rec[14];
    unsigned k;

    for (k = 0; k < 14; k++) {
        rec[k] = peek(tc_fp_add(ITEMP(item), (u16)k));
    }
    unsigned start = smi_n;
    in_smi++;
    REAL_SetMouseItem(item);
    in_smi--;
    calls[6]++;
    if (f != 0 && kept[6] < CAP_X) {
        kept[6]++;
        o_line(f, peek16(0x814A), CURSOR);
        fprintf(f, "P %d %d %d %d %d %d %d ", item, region, off, flags, peek16(0xFBCE), peek16(0x8158), peek16(0x815A));
        for (k = 0; k < 14; k++) {
            fprintf(f, "%02x", rec[k]);
        }
        fputc(' ', f);
        if (smi_n == start) {
            fputc('-', f);
        }
        for (k = start; k < smi_n; k++) {
            fprintf(f, "%02x", (u8)smi_text[k]);
        }
        fputc('\n', f);
    }
    if (in_smi == 0) {
        smi_n = 0;
    }
}

/* (step N5c) gGameTicks and gEffects' 16 entries (bytes 4 to 15 of each), as a record's fields */
static void efx(FILE *f)
{
    unsigned i;

    fputc(' ', f);
    for (i = 0; i < 16; i++) {
        hex(f, TC_MKFP(tc_ds, (u16)(0x5BA8u + 16u * i + 4u)), 12);
    }
}

static char *t_before(void)
{
    char *b = 0;
    size_t n = 0;
    FILE *mem = open_memstream(&b, &n);

    fprintf(mem, " %08x", (unsigned)peek32(TC_MKFP(tc_ds, 0x8492)));
    efx(mem);
    fclose(mem);
    return b;
}

/* a rule that changes the state: the state before (the caller's buffer), the call, the record */
static char *x_before(void)
{
    char *b = 0;
    size_t n = 0;
    FILE *mem = open_memstream(&b, &n);

    state(mem);
    fclose(mem);
    return b;
}

static void x_record(char f_, s16 who, s16 arg, char *before, char *clock, unsigned start, u32 seed)
{
    FILE *f = file();
    unsigned k;

    if (f != 0 && kept[7] < CAP_H) {
        kept[7]++;
        o_line(f, peek16(0x814A), CURSOR);
        fprintf(f, "X %c %d %d %d %d %d %08x %08x%s", f_, who, arg, (s8)peek(TC_MKFP(tc_ds, 0xFB44)), peek16(0x811F),
                peek16(0x814A), (unsigned)seed, (unsigned)peek32(TC_MKFP(tc_ds, RAND_SEED)), before);
        state(f);
        fputc(' ', f);
        if (smi_n == start) {
            fputc('-', f);
        }
        for (k = start; k < smi_n; k++) {
            fprintf(f, "%02x", (u8)smi_text[k]);
        }
        fputs(clock, f);
        efx(f);
        fprintf(f, " %08x", (unsigned)peek32(TC_MKFP(tc_ds, 0x8492)));
        fputc('\n', f);
    }
    free(before);
    free(clock);
    if (in_smi == 0) {
        smi_n = 0;
    }
}

#define X_PROBE(F, CALL, WHO, ARG) do { \
        char *before_ = file() != 0 && kept[7] < CAP_H ? x_before() : 0; \
        char *clock_ = before_ != 0 ? t_before() : 0; \
        unsigned start_ = smi_n; \
        u32 seed_ = peek32(TC_MKFP(tc_ds, RAND_SEED)); \
        calls[7]++; \
        in_smi++; \
        CALL; \
        in_smi--; \
        if (before_ != 0) { \
            x_record(F, WHO, ARG, before_, clock_, start_, seed_); \
        } \
    } while (0)

void SwapSelectedItem(s16 who, s16 row) { X_PROBE('S', REAL_SwapSelectedItem(who, row), who, row); }
void ComputeArmourClass(s16 who) { X_PROBE('A', REAL_ComputeArmourClass(who), who, 0); }
void ApplyItemEffect(s16 who, s16 slot) { X_PROBE('E', REAL_ApplyItemEffect(who, slot), who, slot); }
void UseItemSlot(s16 who, s16 slot) { X_PROBE('U', REAL_UseItemSlot(who, slot), who, slot); }
/* (step N5b4) UseSelectedItem's member is gInventoryMember (ds:A99A), recorded as `who`; EatFood's its argument */
void UseSelectedItem(s16 slot) { X_PROBE('I', REAL_UseSelectedItem(slot), (s8)peek(TC_MKFP(tc_ds, 0xA99A)), slot); }
void EatFood(s16 index) { X_PROBE('F', REAL_EatFood(index), index, 0); }
/* (step N7d3) character creation's rules: r RollCharacterStats(who) (ovl0:1BF2), q GiveStartingEquipment (ovl0:26C6),
   b GiveStartingSpellBooks (ovl0:280D), z SetBaseStats (ovl0:284A) */
void RollCharacterStats(s16 who) { X_PROBE('r', REAL_RollCharacterStats(who), who, 0); }
void GiveStartingEquipment(void) { X_PROBE('q', REAL_GiveStartingEquipment(), 0, 0); }
void GiveStartingSpellBooks(void) { X_PROBE('b', REAL_GiveStartingSpellBooks(), 0, 0); }
void SetBaseStats(void) { X_PROBE('z', REAL_SetBaseStats(), 0, 0); }

/* ---- the floor (step N5b6) */
#define HEAD(c) peek16((u16)(0xB899u + (u16)(c) * 9u))
static const s8 STEP[4] = {-32, 1, 32, -1};

s16 ClickFloorItem(farptr action)
{
    FILE *f = file();
    s16 slot = (s16)(peek(tc_fp_add(action, 0x38)) | peek(tc_fp_add(action, 0x39)) << 8);
    s16 cell = peek16(0xFBCA), dir = peek16(0xFBCC) & 3;
    s16 ahead = (s16)((cell + STEP[dir]) & 1023);
    s8 front = (s8)peek(TC_MKFP(tc_ds, 0xA9C6));
    u8 wall = peek(TC_MKFP(tc_ds, (u16)(0xB894u + (u16)ahead * 9u + (u16)front)));
    u8 flags = peek(TC_MKFP(tc_ds, (u16)(0x194Bu + wall)));
    s16 h0 = HEAD(cell), h1 = HEAD(ahead), r;
    char *before = f != 0 && kept[7] < CAP_H ? x_before() : 0;
    unsigned start = smi_n, k;
    u32 seed = peek32(TC_MKFP(tc_ds, RAND_SEED));

    calls[7]++;
    in_smi++;
    r = REAL_ClickFloorItem(action);
    in_smi--;
    if (before != 0) {
        kept[7]++;
        o_line(f, peek16(0x814A), CURSOR);
        fprintf(f, "Q %d %d %d %d %d %d %d %d %d %d %d %08x %08x%s", slot, cell, dir, front, wall, flags, h0, h1,
                HEAD(cell), HEAD(ahead), peek16(0x811F), (unsigned)seed, (unsigned)peek32(TC_MKFP(tc_ds, RAND_SEED)),
                before);
        state(f);
        fputc(' ', f);
        if (smi_n == start) {
            fputc('-', f);
        }
        for (k = start; k < smi_n; k++) {
            fprintf(f, "%02x", (u8)smi_text[k]);
        }
        fputc('\n', f);
        free(before);
    }
    if (in_smi == 0) {
        smi_n = 0;
    }
    return r;
}

static void heads(FILE *f)
{
    unsigned c;

    fputc(' ', f);
    for (c = 0; c < 1024; c++) {
        fprintf(f, "%04x", (u16)HEAD(c));
    }
}

void RebuildItemList(void)
{
    FILE *f = file();
    char *before = f != 0 && kept[7] < CAP_H ? x_before() : 0;
    char *hb = 0;
    size_t n = 0;
    FILE *mem;

    if (before != 0) {
        mem = open_memstream(&hb, &n);
        heads(mem);
        fclose(mem);
    }
    calls[7]++;
    REAL_RebuildItemList();
    if (before != 0) {
        kept[7]++;
        fprintf(f, "R %d%s%s", peek16(0xFBC8), hb, before);
        state(f);
        heads(f);
        fputc('\n', f);
        free(before);
        free(hb);
    }
}

/* ---- the clock (step N5c): T records */
static void t_record(char f_, s16 who, s32 a, s16 b, s16 c, s16 d, s16 e, char *before, char *clock, unsigned start,
                     u32 seed, farptr text)
{
    FILE *f = file();
    unsigned k;
    u8 ch;

    if (f != 0 && kept[8] < CAP_H) {
        kept[8]++;
        o_line(f, peek16(0x814A), CURSOR);
        fprintf(f, "T %c %d %ld %d %d %d %d %d %d %d %08x %08x%s", f_, who, (long)a, b, c, d, e,
                (s8)peek(TC_MKFP(tc_ds, 0xFB44)), peek16(0x811F), (s8)peek(TC_MKFP(tc_ds, 0xA99A)), (unsigned)seed,
                (unsigned)peek32(TC_MKFP(tc_ds, RAND_SEED)), clock);
        efx(f);
        fputs(before, f);
        state(f);
        fputc(' ', f);
        if (smi_n == start) {
            fputc('-', f);
        }
        for (k = start; k < smi_n; k++) {
            fprintf(f, "%02x", (u8)smi_text[k]);
        }
        fputc(' ', f);
        if (f_ != 'Z') {
            fputc('-', f);
        } else {
            for (k = 0; k < 60 && (ch = peek(tc_fp_add(text, (u16)k))) != 0; k++) {
                fprintf(f, "%02x", ch);
            }
        }
        fputc('\n', f);
    }
    free(before);
    free(clock);
    if (in_smi == 0) {
        smi_n = 0;
    }
}

#define T_PROBE(F, CALL, WHO, A, B, C, D, E, TEXT) do { \
        char *before_ = file() != 0 && kept[8] < CAP_H ? x_before() : 0; \
        char *clock_ = before_ != 0 ? t_before() : 0; \
        unsigned start_ = smi_n; \
        u32 seed_ = peek32(TC_MKFP(tc_ds, RAND_SEED)); \
        calls[8]++; \
        in_smi++; \
        CALL; \
        in_smi--; \
        if (before_ != 0) { \
            t_record(F, WHO, A, B, C, D, E, before_, clock_, start_, seed_, TEXT); \
        } \
    } while (0)

void RunCharEffects(s16 who) { T_PROBE('C', REAL_RunCharEffects(who), who, 0, 0, 0, 0, 0, TC_MKFP(0, 0)); }
void DecayMemberState(void) { T_PROBE('F', REAL_DecayMemberState(), 0, 0, 0, 0, 0, 0, TC_MKFP(0, 0)); }
static void clock_pend(void);
void AdvanceCharTimers(void) { clock_pend(); T_PROBE('V', REAL_AdvanceCharTimers(), 0, 0, 0, 0, 0, 0, TC_MKFP(0, 0)); }
void DamageCharacter(s16 who, s16 amount)
{
    T_PROBE('D', REAL_DamageCharacter(who, amount), who, amount, 0, 0, 0, 0, TC_MKFP(0, 0));
}
void ApplyStatusEffect(s16 who, s16 mask, farptr text, s16 attack, s16 count, s16 value, s16 skip)
{
    T_PROBE('Z', REAL_ApplyStatusEffect(who, mask, text, attack, count, value, skip), who, mask, attack, count, value,
            skip, text);
}
void ApplyCharEffect(s8 who, s32 interval, s8 value, s8 first_empty)
{
    T_PROBE('G', REAL_ApplyCharEffect(who, interval, value, first_empty), who, interval, value, first_empty, 0, 0,
            TC_MKFP(0, 0));
}

/* ---- the monsters (step N5d): W records */
static u8 w_maze[4096], w_flags[256], w_mons[840], w_state[STATE_SIZE], w_fl[180], w_heads[2048];
static int w_have, w_have2;

static void grab(u8 *b, u16 off, unsigned n)
{
    unsigned k;

    for (k = 0; k < n; k++) {
        b[k] = peek(TC_MKFP(tc_ds, (u16)(off + k)));
    }
}

static void grab_maze(u8 *b)
{
    unsigned c, s;

    for (c = 0; c < 1024; c++) {
        for (s = 0; s < 4; s++) {
            b[c * 4 + s] = peek(TC_MKFP(tc_ds, (u16)(0xB894u + c * 9u + s)));
        }
    }
}

static void grab_heads(u8 *b)
{
    unsigned c;

    for (c = 0; c < 1024; c++) {
        b[2 * c] = peek(TC_MKFP(tc_ds, (u16)(0xB899u + c * 9u)));
        b[2 * c + 1] = peek(TC_MKFP(tc_ds, (u16)(0xB89Au + c * 9u)));
    }
}

static void grab_state(u8 *b)
{
    unsigned k, at = 0;

    for (k = 0; k < sizeof BLOCKS / sizeof BLOCKS[0]; k++) {
        grab(b + at, BLOCKS[k].off, BLOCKS[k].size);
        at += BLOCKS[k].size;
    }
}

static void put_hex(FILE *f, const u8 *b, unsigned n)
{
    unsigned k;

    fputc(' ', f);
    for (k = 0; k < n; k++) {
        fprintf(f, "%02x", b[k]);
    }
}

/* a field: = when it is `last` (then kept), else in hex and kept as `last` */
static void field(FILE *f, const u8 *b, u8 *last, unsigned n, int have)
{
    if (have && memcmp(b, last, n) == 0) {
        fputs(" =", f);
        return;
    }
    memcpy(last, b, n);
    put_hex(f, b, n);
}

/* the cells (1 to 1023) whose count in the maze (+4, bits 0 to 2) is not the number of records in them */
static int counts(void)
{
    int c, i, n, bad = 0;

    for (c = 1; c < 1024; c++) {
        n = 0;
        for (i = 0; i < 30; i++) {
            if ((s16)(peek(TC_MKFP(tc_ds, (u16)(0x8A82u + 28u * i + 2u)))
                      | peek(TC_MKFP(tc_ds, (u16)(0x8A82u + 28u * i + 3u))) << 8) == c) {
                n++;
            }
        }
        if ((peek(TC_MKFP(tc_ds, (u16)(0xB894u + (u16)c * 9u + 4u))) & 7) != (n & 7)) {
            bad++;
        }
    }
    return bad;
}

/* (step N5f) the spells' globals: gCurrentSpell (ds:EFB8), gPanelMember (DF52), gItemCastHand (8DCE), gCasterSubPos
   (F3B8), gClericSpellMode (F43D), gSpellPanelLevel (DDE2), gSpellPanelSlot (A9C5), gExpiringMember (A999),
   gSavedPanelMember (FC74), gSavedClericMode (FC76), gCurMember (DCFA), gDeferMonsterHits (F518) */
static void spell_globals(char *b, size_t n)
{
    snprintf(b, n, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", (s8)peek(TC_MKFP(tc_ds, 0xEFB8)),
             (s8)peek(TC_MKFP(tc_ds, 0xDF52)), peek16(0x8DCE), (s8)peek(TC_MKFP(tc_ds, 0xF3B8)),
             (s8)peek(TC_MKFP(tc_ds, 0xF43D)), (s8)peek(TC_MKFP(tc_ds, 0xDDE2)), (s8)peek(TC_MKFP(tc_ds, 0xA9C5)),
             (s8)peek(TC_MKFP(tc_ds, 0xA999)), peek16(0xFC74), peek16(0xFC76), (s8)peek(TC_MKFP(tc_ds, 0xDCFA)),
             peek16(0xF518));
}

/* (step N5g) the input a camp screen read: DispatchKeyWait's answers with the pointer (gCursorX ds:8138, gCursorY
   ds:813A) as K<key>,<x>,<y>, ReadKey's as R<key>, each run of the same written once with its count (*n), '/' between */
static int in_camp;
static char in_buf[1 << 20];
static size_t in_n;
static char in_last[48];
static long in_cnt;

static size_t in_from;                          /* (step N7b) where the record being written starts in in_buf */

static void in_flush(void)
{
    if (in_cnt != 0 && in_n + 64 < sizeof in_buf) {
        in_n += (size_t)snprintf(in_buf + in_n, sizeof in_buf - in_n, "%s%s*%ld", in_n ? "/" : "", in_last, in_cnt);
    }
    in_cnt = 0;
}

static void in_add(const char *tok)
{
    if (in_cnt != 0 && strcmp(tok, in_last) == 0) {
        in_cnt++;
        return;
    }
    in_flush();
    snprintf(in_last, sizeof in_last, "%s", tok);
    in_cnt = 1;
}

struct wbefore {
    char *pend;                                 /* (step N6c) the V and Y lines made inside the call, written before
                                                   its W line; npend their length */
    size_t npend;
    u8 maze[4096], flags[256], mons[840], state[STATE_SIZE], fl[180], heads[2048];
    char sg[96];
    u8 cs[0x94];
    char *clock;
    u32 seed;
    int vd, cnt;
    int off, cur;                               /* (step N9b) gMouseDisabled, gCursorSlot */
    unsigned start;
    int k;                                      /* (step N6a) its count: kept[9], or kept[10] for the scripts' */
    char sx[640];                               /* (step N6a) the scripts' globals before */
};

static void script_globals(char *b, size_t n);
static void inf_dump(void);

/* (step N6c) the recorded calls open, innermost last: a V or a Y line belongs to each */
#define W_OPEN_MAX 32
static struct wbefore *w_open[W_OPEN_MAX];
static int w_nopen;

static void w_pend(const char *line, size_t n)
{
    int i;
    struct wbefore *w;

    for (i = 0; i < w_nopen && i < W_OPEN_MAX; i++) {
        w = w_open[i];
        w->pend = realloc(w->pend, w->npend + n);
        memcpy(w->pend + w->npend, line, n);
        w->npend += n;
    }
}

static struct wbefore *w_take_k(int k)
{
    struct wbefore *w;

    if (file() == 0 || kept[k] >= (k == 10 ? CAP_X : CAP_H)) {
        return 0;
    }
    inf_dump();                                 /* (step N6) the level's INF before any record of it */
    w = malloc(sizeof *w);
    w->k = k;
    w->pend = 0;
    w->npend = 0;
    if (w_nopen < W_OPEN_MAX) {
        w_open[w_nopen] = w;
    }
    w_nopen++;
    script_globals(w->sx, sizeof w->sx);
    grab_maze(w->maze);
    grab(w->flags, 0x194B, 256);
    grab(w->mons, 0x8A82, 840);
    grab_state(w->state);
    grab(w->fl, 0xDD2C, 180);
    grab_heads(w->heads);
    w->clock = t_before();
    w->seed = peek32(TC_MKFP(tc_ds, RAND_SEED));
    w->vd = peek(TC_MKFP(tc_ds, 0xDF4C));
    w->off = peek16(0x814A);
    w->cur = CURSOR;
    w->cnt = counts();
    w->start = smi_n;
    spell_globals(w->sg, sizeof w->sg);
    grab(w->cs, 0xFD9A, 0x94);
    return w;
}

#define w_take() w_take_k(9)

static void w_record(struct wbefore *w, char f_, const s16 *a)
{
    FILE *f = file();
    u8 mons[840], st[STATE_SIZE];
    unsigned k;
    int i;

    if (w == 0) {
        return;
    }
    w_nopen--;
    if (w->pend != 0) {
        fwrite(w->pend, 1, w->npend, f);
        free(w->pend);
    }
    kept[w->k]++;
    o_line(f, w->off, w->cur);
    fprintf(f, "W %c", f_);
    for (i = 0; i < 11; i++) {
        fprintf(f, " %d", a[i]);
    }
    fprintf(f, " %d %d %d %d %d %08x %08x %d %d %d %d", peek16(0xFBCA), peek16(0xFBCC), (s8)peek(TC_MKFP(tc_ds, 0xFB44)),
            peek16(0x811F), (s8)peek(TC_MKFP(tc_ds, 0xA99A)), (unsigned)w->seed,
            (unsigned)peek32(TC_MKFP(tc_ds, RAND_SEED)), w->vd, peek(TC_MKFP(tc_ds, 0xDF4C)), w->cnt, counts());
    fputc(' ', f);
    for (i = 0; i < 18; i++) {                 /* (the 15 IsCellInView reads, and the party's row: AnimateEffect) */
        fprintf(f, "%04x", (u16)peek16((u16)(0xA9C8u + 2u * (u16)i)));
    }
    field(f, w->maze, w_maze, 4096, w_have);
    field(f, w->flags, w_flags, 256, w_have);
    field(f, w->mons, w_mons, 840, w_have);
    field(f, w->state, w_state, STATE_SIZE, w_have);
    w_have = 1;
    fputs(w->clock, f);
    grab(mons, 0x8A82, 840);
    grab_state(st);
    if (memcmp(mons, w->mons, 840) == 0) {
        fputs(" =", f);
    } else {
        put_hex(f, mons, 840);
        memcpy(w_mons, mons, 840);
    }
    if (memcmp(st, w->state, STATE_SIZE) == 0) {
        fputs(" =", f);
    } else {
        put_hex(f, st, STATE_SIZE);
        memcpy(w_state, st, STATE_SIZE);
    }
    efx(f);
    fputc(' ', f);
    if (smi_n == w->start) {
        fputc('-', f);
    }
    for (k = w->start; k < smi_n; k++) {
        fprintf(f, "%02x", (u8)smi_text[k]);
    }
    /* (step N5e) the flights and the cells' item lists before (= the last W record's after), the maze, the flights
       and the lists after (= this record's before), gCurMember */
    field(f, w->fl, w_fl, 180, w_have2);
    field(f, w->heads, w_heads, 2048, w_have2);
    w_have2 = 1;
    {
        u8 mz[4096], fl[180], hd[2048];

        grab_maze(mz);
        grab(fl, 0xDD2C, 180);
        grab_heads(hd);
        if (memcmp(mz, w->maze, 4096) == 0) {
            fputs(" =", f);
        } else {
            put_hex(f, mz, 4096);
            memcpy(w_maze, mz, 4096);
        }
        if (memcmp(fl, w->fl, 180) == 0) {
            fputs(" =", f);
        } else {
            put_hex(f, fl, 180);
            memcpy(w_fl, fl, 180);
        }
        if (memcmp(hd, w->heads, 2048) == 0) {
            fputs(" =", f);
        } else {
            put_hex(f, hd, 2048);
            memcpy(w_heads, hd, 2048);
        }
    }
    fprintf(f, " %d %08x", (s8)peek(TC_MKFP(tc_ds, 0xDCFA)), (unsigned)peek32(TC_MKFP(tc_ds, 0x8492)));
    {
        char sg[96];

        spell_globals(sg, sizeof sg);
        fprintf(f, " %s %s", w->sg, sg);
    }
    if (strchr("KMRQVp", f_)) {                /* (step N5g) the camp's globals before and after, the input, the mouse */
        u8 cs[0x94];

        put_hex(f, w->cs, 0x94);
        grab(cs, 0xFD9A, 0x94);
        put_hex(f, cs, 0x94);
        fprintf(f, " %s %d", in_n > in_from ? in_buf + in_from + (in_from != 0 && in_buf[in_from] == '/') : "-",
                peek16(0x814A));
    }
    {                                           /* (step N6a) the scripts' globals before and after: every kind's
                                                   since N6, as the floor's and the flights' rules run scripts too */
        char sx[640];

        script_globals(sx, sizeof sx);
        fprintf(f, " %s %s", w->sx, sx);
    }
    fputc('\n', f);
    free(w->clock);
    free(w);
    if (in_smi == 0) {
        smi_n = 0;
    }
}

#define W_PROBE(F, CALL, A) do { \
        struct wbefore *w_ = w_take(); \
        calls[9]++; \
        in_smi++; \
        CALL; \
        in_smi--; \
        w_record(w_, F, A); \
    } while (0)

void UpdateMonsters(s16 kind)
{
    s16 a[11] = {0};

    a[0] = kind;
    a[1] = peek(TC_MKFP(tc_ds, 0xF442));        /* (step N8a) gQuietMonsterUpdate: AreMonstersNear's, no moves' sounds */
    W_PROBE('U', REAL_UpdateMonsters(kind), a);
}

void AlertNearbyMonsters(void)
{
    s16 a[11] = {0};

    W_PROBE('A', REAL_AlertNearbyMonsters(), a);
}

void InitMonster(s16 index, s16 kind, s16 id, s16 frame, s16 orient, s16 b0, s16 m07, s16 type, s16 timer, s16 m12,
                 s16 m14)
{
    s16 a[11];

    a[0] = index, a[1] = kind, a[2] = id, a[3] = frame, a[4] = orient, a[5] = b0, a[6] = m07, a[7] = type;
    a[8] = timer, a[9] = m12, a[10] = m14;
    W_PROBE('I', REAL_InitMonster(index, kind, id, frame, orient, b0, m07, type, timer, m12, m14), a);
}

void RandomiseMonsterOffsets(void)
{
    s16 a[11] = {0};

    W_PROBE('O', REAL_RandomiseMonsterOffsets(), a);
}

void UseItem(s16 who, s16 slot, s16 field)
{
    s16 a[11] = {0};

    a[0] = who, a[1] = slot, a[2] = field;
    W_PROBE('B', REAL_UseItem(who, slot, field), a);
}

void MoveDDEffects(s16 unused)
{
    s16 a[11] = {0};

    W_PROBE('F', REAL_MoveDDEffects(unused), a);
}

void UpdateDDEffects(void)
{
    s16 a[11] = {0};

    W_PROBE('D', REAL_UpdateDDEffects(), a);
}

void CastSpell(s16 action, s16 kind)
{
    s16 a[11] = {0};

    a[0] = action, a[1] = kind;
    W_PROBE('C', REAL_CastSpell(action, kind), a);
}

s16 CastSpellOnTarget(farptr rec)
{
    s16 a[11] = {0};
    s16 r;

    a[0] = (s8)peek(tc_fp_add(rec, 0x38));
    W_PROBE('G', r = REAL_CastSpellOnTarget(rec), a);
    return r;
}

void TurnUndead(void)
{
    s16 a[11] = {0};

    W_PROBE('N', REAL_TurnUndead(), a);
}

void UseWandItem(s16 who, s16 slot)
{
    s16 a[11] = {0};

    a[0] = who, a[1] = slot;
    W_PROBE('W', REAL_UseWandItem(who, slot), a);
}

/* (step N5g) the camp's screens: K SelectPartyMember(a message; a[10] its answer), M SpellSlotScreen(a who, b pray), R
   CampLoop (a[10] its answer), Q SortSpellSlots(a who), (step N7b) V ScribeScrolls; the input they read recorded
   meanwhile. (Step N7b) They nest (ScribeScrolls calls SelectPartyMember): each record has the input read in its own
   call, from in_from on, the outer one the inner one's too */
#define C_PROBE(F, CALL, A) do { \
        struct wbefore *w_ = w_take(); \
        int outer_ = in_camp; \
        size_t from_; \
        calls[9]++; \
        in_smi++; \
        if (outer_) { \
            in_flush(); \
        } else { \
            in_n = 0; \
            in_cnt = 0; \
        } \
        from_ = in_n; \
        in_camp = 1; \
        CALL; \
        in_flush(); \
        in_camp = outer_; \
        in_smi--; \
        in_from = from_; \
        w_record(w_, F, A); \
        in_from = 0; \
    } while (0)

s16 DispatchKeyWait(farptr head)
{
    s16 k = REAL_DispatchKeyWait(head);
    char t[48];

    if (in_camp) {
        snprintf(t, sizeof t, "K%x,%d,%d", (u16)k, peek16(0x8138), peek16(0x813A));
        in_add(t);
    }
    return k;
}

s16 ReadKey(void)
{
    s16 k = REAL_ReadKey();
    char t[48];

    if (in_camp) {
        snprintf(t, sizeof t, "R%x", (u16)k);
        in_add(t);
    }
    return k;
}

/* (step N7c1) WaitKeyEvent in a panel: the key with the pointer and the press's place (gCursorX ds:8138, gCursorY
   ds:813A, gClickX ds:8140, gClickY ds:8142) as E<key>,<x>,<y>,<cx>,<cy>; in the panels scene (pan_on) the key is the
   scene's next (the places poked first), a confirm key (2Bh) once they are used up */
static int pan_on, in_panel;                    /* (in_panel: a p record's call runs) */
static const s16 *pan_keys;

static void poke16(u16 off, s16 v);

s16 WaitKeyEvent(void)
{
    s16 k;
    char t[64];

    if (pan_on) {
        k = 0x2B;
        if (pan_keys != 0 && pan_keys[0] != 0) {
            k = pan_keys[0];
            poke16(0x8138, pan_keys[1]);
            poke16(0x813A, pan_keys[2]);
            poke16(0x8140, pan_keys[3]);
            poke16(0x8142, pan_keys[4]);
            pan_keys += 5;
        }
    } else {
        k = REAL_WaitKeyEvent();
    }
    if (in_camp && in_panel) {
        snprintf(t, sizeof t, "E%x,%d,%d,%d,%d", (u16)k, peek16(0x8138), peek16(0x813A), peek16(0x8140),
                 peek16(0x8142));
        in_add(t);
    }
    return k;
}

void ScribeScrolls(void)
{
    s16 a[11] = {0};

    C_PROBE('V', REAL_ScribeScrolls(), a);
}

s16 SelectPartyMember(s16 message)
{
    s16 a[11] = {0};

    a[0] = message;
    C_PROBE('K', a[10] = REAL_SelectPartyMember(message), a);
    return a[10];
}

void SpellSlotScreen(s16 who, s16 pray)
{
    s16 a[11] = {0};

    a[0] = who, a[1] = pray;
    C_PROBE('M', REAL_SpellSlotScreen(who, pray), a);
}

s16 CampLoop(void)
{
    s16 a[11] = {0};

    C_PROBE('R', a[10] = REAL_CampLoop(), a);
    return a[10];
}

void SortSpellSlots(s16 who)
{
    s16 a[11] = {0};

    a[0] = who;
    C_PROBE('Q', REAL_SortSpellSlots(who), a);
}

/* (step N6a) the level scripts (src/E122E.C): S RunCellScript(a cell, b mode) (122E:1DA8), P MoveParty(a cell)
   (122E:0001), T TickLevelScriptTimer (08E6:1410), E StepDoor(a cell) (1414:03B4), as W records that end with the
   scripts' globals before and after (SX SX', script_globals). Before the first of them on a level, an I record: I
   level INF, the 7,500 bytes at gLevelInf (ds:8DCA), the level's unpacked INF the scripts are read from */
static int inf_level = -1;

static farptr far_at(u16 off)
{
    u32 v = peek32(TC_MKFP(tc_ds, off));

    return TC_MKFP((u16)(v >> 16), (u16)v);
}

/* gEvalTop (ds:A9EE), gScriptDone (A9EC), gScriptStackDepth (F50E), gScriptCell (B800), gScriptTrigger (FB36),
   gUnreadScriptFlag (FB76), gWallTrigger (EFD2), gStepCount (F540), gLevelTimerMode (F51B), gLevelTimerPeriod (F510),
   gLevelTimerSteps (FB32), gDeadline (F512, hex), gTextAttr1 (811D), gTextAttr2 (811B); then gScriptStack's ten far
   pointers as offsets from gLevelInf (F444); then gEvalStack's 30 words (A95C), comma-separated */
static void script_globals(char *b, size_t n)
{
    size_t at;
    long base;
    int i;

    at = (size_t)snprintf(b, n, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%x,%d,%d", peek16(0xA9EE), peek(TC_MKFP(tc_ds, 0xA9EC)),
                          peek16(0xF50E), peek16(0xB800), peek16(0xFB36), peek(TC_MKFP(tc_ds, 0xFB76)), peek16(0xEFD2),
                          peek16(0xF540), peek(TC_MKFP(tc_ds, 0xF51B)), peek16(0xF510), peek16(0xFB32),
                          (unsigned)peek32(TC_MKFP(tc_ds, 0xF512)), peek16(0x811D), peek16(0x811B));
    base = (long)TC_LINEAR(far_at(0x8DCA));
    for (i = 0; i < 10 && at < n; i++) {
        at += (size_t)snprintf(b + at, n - at, ",%ld", (long)TC_LINEAR(far_at((u16)(0xF444 + 4 * i))) - base);
    }
    for (i = 0; i < 30 && at < n; i++) {
        at += (size_t)snprintf(b + at, n - at, ",%d", peek16((u16)(0xA95C + 2 * i)));
    }
}

static void inf_dump(void)
{
    FILE *f = file();
    int lv = peek16(0xFBC8);

    if (f == 0 || lv == inf_level || lv < 1 || lv > 12) {
        return;
    }
    inf_level = lv;
    fprintf(f, "I %d ", lv);
    hex(f, far_at(0x8DCA), 7500);
    fputc('\n', f);
}

#define S_PROBE(F, CALL, A) do { \
        struct wbefore *w_; \
        inf_dump(); \
        w_ = w_take_k(10); \
        calls[10]++; \
        in_smi++; \
        CALL; \
        in_smi--; \
        w_record(w_, F, A); \
    } while (0)

void RunCellScript(s16 cell, s16 mode)
{
    s16 a[11] = {0};

    a[0] = cell, a[1] = mode;
    S_PROBE('S', REAL_RunCellScript(cell, mode), a);
}

/* (step N6d) H DispatchWallHandler (122E:0896): the cell, the mover's side, the last press (gClickX, gClickY: ds:8140,
   8142), the pointer where it was last drawn (gDrawnX, gDrawnY: ds:815C, 815E, IsMouseInRect's), its answer;
   gWallTrigger is the scripts' globals' seventh */
s16 DispatchWallHandler(s16 id, s16 slot)
{
    s16 a[11] = {0};

    a[0] = id, a[1] = slot, a[2] = peek16(0x8140), a[3] = peek16(0x8142), a[4] = peek16(0x815C), a[5] = peek16(0x815E);
    S_PROBE('H', a[6] = REAL_DispatchWallHandler(id, slot), a);
    return a[6];
}

/* (step N6a) level D's scene "triggers" (LEVD_TRIGGERS set): at the party's first move, every level loaded in turn
   (as LoadLevelOp does: ResetLevel, SaveLevelState, LoadLevel) and every entry of its trigger table run, twice, in
   each mode its mask lets through (1, 2, 4, 8, 10h) and in 40h, the party put on the cell for 1 and 2, then cell 0's
   script in 20h and the level's timer made due; the level loaded again whenever a script left it. The scripts are
   recorded as any are (S, P, T, E records). Meanwhile CharOverlay (the event panels, which wait for the player: N7)
   does nothing; a record that reaches one is not compared */
static int trig_on, trig_done;

static void poke16(u16 off, s16 v)
{
    tc_mem[TC_LINEAR(TC_MKFP(tc_ds, off))] = (u8)v;
    tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(off + 1)))] = (u8)((u16)v >> 8);
}

static u16 inf16(u16 at)
{
    farptr inf = far_at(0x8DCA);

    return (u16)(peek(tc_fp_add(inf, at)) | peek(tc_fp_add(inf, (u16)(at + 1))) << 8);
}

/* the members of the party there alive at 100 hit points, so no trap ends the game (gChars +1 status, +1B hp, +1C
   the maximum: CheckPartyWiped) */
static void heal_all(void)
{
    int w;
    u16 rec;

    for (w = 0; w < 6; w++) {
        rec = (u16)(0xF580 + 243 * w);
        if (peek(TC_MKFP(tc_ds, (u16)(rec + 1))) & 1) {
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(rec + 0x1B)))] = 100;
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(rec + 0x1C)))] = 100;
        }
    }
}

static void trig_load(int lv)
{
    ResetLevel();
    SaveLevelState(peek16(0xFBC8));
    LoadLevel((s16)lv);
}

static void triggers(void)
{
    static const u8 modes[6] = {1, 2, 4, 8, 0x10, 0x40};
    int lv, pass, e, n, m;
    u16 at, cell;
    u8 mask;

    trig_on = 1;
    for (lv = 1; lv <= 12; lv++) {
        trig_load(lv);
        for (pass = 0; pass < 2; pass++) {
            at = inf16(0);
            n = inf16(at);
            for (e = 0; e < n; e++) {
                for (m = 0; m < 6; m++) {
                    if (peek16(0xFBC8) != lv) {
                        trig_load(lv);
                    }
                    at = inf16(0);
                    cell = inf16((u16)(at + 2 + 5 * e));
                    mask = peek(tc_fp_add(far_at(0x8DCA), (u16)(at + 4 + 5 * e)));
                    if ((modes[m] & (((mask & 0xF8) >> 3) | 0xE0)) == 0) {
                        continue;
                    }
                    if (modes[m] <= 2) {
                        poke16(0xFBCA, (s16)cell);
                    }
                    heal_all();
                    RunCellScript((s16)cell, modes[m]);
                }
            }
            if (peek16(0xFBC8) != lv) {
                trig_load(lv);
            }
            RunCellScript(0, 0x20);
            poke16(0xF540, 1000);
            TickLevelScriptTimer();
        }
    }
    trig_on = 0;
}

/* (step N6d) level D's scene "walls" (LEVD_WALLS, the CoCo's baked walls: tools/nlevd.py walltabs): at the party's
   first move, every level loaded in turn and, from every cell facing every wall whose type has a handler, a press at
   the centre of each of the type's rectangles and one beside them (ClickWallAhead: gClickX, gClickY and the pointer
   there), then ActivateWallAhead; the members kept alive, the level loaded again whenever a handler's script left
   it. DispatchWallHandler is recorded as any call is (H records) */
static int walls_done;
static int saves_done;                          /* (step N7a, saves below) */
static void saves(void);
static int panels_done;                         /* (step N7c1, panels below) */
static void panels(void);
static int keys_done;                           /* (step N9b, keys below) */
static void keys(void);
void ActivateWallAhead(void);
void ClickWallAhead(s16 entry);

static void press_wall(s16 x, s16 y)
{
    heal_all();
    poke16(0x8140, x);
    poke16(0x8142, y);
    poke16(0x815C, x);
    poke16(0x815E, y);
    ClickWallAhead(0);
}

static void walls(void)
{
    static u8 tab[12][1024];
    static const s16 step[4] = {-32, 1, 32, -1};
    FILE *f = fopen(getenv("LEVD_WALLS"), "rb");
    int lv, d, i, n, p;
    u16 cell, dc;
    u8 k, h;

    if (f == 0 || fread(tab, 1, sizeof tab, f) != sizeof tab) {
        return;
    }
    fclose(f);
    trig_on = 1;
    for (lv = 1; lv <= 12; lv++) {
        trig_load(lv);
        for (cell = 0; cell < 1024; cell++) {
            for (d = 0; d < 4; d++) {
                if (peek16(0xFBC8) != lv) {
                    trig_load(lv);
                }
                dc = (u16)((cell + step[d]) & 0x3FF);
                k = peek(TC_MKFP(tc_ds, (u16)(0xB894u + dc * 9u + (d ^ 2))));
                h = tab[lv - 1][k];
                if (h == 0 || (s8)h < 1) {
                    continue;
                }
                poke16(0xFBCA, (s16)cell);
                poke16(0xFBCC, (s16)d);
                poke16(0xEF9E, (s16)(0xB894u + dc * 9u));   /* gViewCellAhead and gViewFrontSide, as the view's */
                poke16(0xEFA0, (s16)tc_ds);                 /* drawing leaves them (DoorButtonAction reads them) */
                tc_mem[TC_LINEAR(TC_MKFP(tc_ds, 0xA9C6))] = (u8)((d + 2) & 3);
                for (p = 256; tab[lv - 1][p] != 0 || tab[lv - 1][p + 1] != 0; p += 2 + 4 * n) {
                    n = tab[lv - 1][p + 1];
                    if (tab[lv - 1][p] != k) {
                        continue;
                    }
                    for (i = 0; i < n; i++) {
                        u8 *r = &tab[lv - 1][p + 2 + 4 * i];
                        press_wall((s16)((r[0] + r[2]) / 2), (s16)((r[1] + r[3]) / 2));
                    }
                }
                if (h == 5 || h == 6) {
                    press_wall(88, 52);
                }
                press_wall(2, 2);
                heal_all();
                ActivateWallAhead();
            }
        }
    }
    trig_on = 0;
}

void MoveParty(s16 cell)
{
    s16 a[11] = {0};

    if (!trig_done && getenv("LEVD_TRIGGERS") != 0) {
        trig_done = 1;
        triggers();
    }
    if (!walls_done && getenv("LEVD_WALLS") != 0) {
        walls_done = 1;
        walls();
    }
    if (!saves_done && getenv("LEVD_SAVES") != 0) {
        saves_done = 1;
        saves();
    }
    if (!panels_done && getenv("LEVD_PANELS") != 0) {
        panels_done = 1;
        panels();
    }
    if (!keys_done && getenv("LEVD_KEYS") != 0) {
        keys_done = 1;
        keys();
    }
    a[0] = cell;
    S_PROBE('P', REAL_MoveParty(cell), a);
}

/* (step N7c1) the panels (modes 0 to 7) as p records, a C record (with its input): a[0] the mode, a[1] to a[3] text
   window 9's cursor (column, row) and text colour before (gRegions[9] +0Ch, +0Eh, +08h: ds:00FF), a[4] to a[6] after.
   In the triggers scene a panel is not run (it waits for the player): 10 and 8 make their random draws (FindWordPanel's
   pick; the portals' animation's ShuffleGrid, ovl5:1E1B: 90h columns, then 68h rows) */
void CharOverlay(s16 mode)
{
    s16 a[11] = {0};
    int k;

    if (trig_on) {
        if (mode == 10) {                       /* (step N6c) FindWordPanel answered: its pick drawn (ovl2:09ED) */
            RollDice(1, 0x1e, -1);
        } else if (mode == 8) {
            for (k = 0; k < 0x90; k++) {
                RandomRange(0, 0x8F);
            }
            for (k = 0; k < 0x68; k++) {
                RandomRange(0, 0x67);
            }
        }
        return;
    }
    if (mode < 0 || mode > 7) {
        REAL_CharOverlay(mode);
        return;
    }
    a[0] = mode;
    a[1] = peek16(0x00FF + 0x0C);
    a[2] = peek16(0x00FF + 0x0E);
    a[3] = peek16(0x00FF + 0x08);
    C_PROBE('p', in_panel = 1; REAL_CharOverlay(mode); in_panel = 0; a[4] = peek16(0x00FF + 0x0C);
            a[5] = peek16(0x00FF + 0x0E); a[6] = peek16(0x00FF + 0x08), a);
}

void TickLevelScriptTimer(void)
{
    s16 a[11] = {0};

    S_PROBE('T', REAL_TickLevelScriptTimer(), a);
}

void StepDoor(s16 who)
{
    s16 a[11] = {0};

    a[0] = who;
    S_PROBE('E', REAL_StepDoor(who), a);
}

/* (step N6c) the levels' state (LEVELS.TMP, src/EOV3.C): L the slot LoadLevelState (ovl3:1147) read, as gMaze's walls
   and gMonsters hold it after, written at once (the host build keeps the slots, src/rules/host/main.c k_lstate); V the
   state SaveLevelState (ovl3:11AF) is about to pack and write, before the W line of every recorded call open then (w_pend):
   "L level WALLS MONSTERS" */
static void level_state(char k, s16 level)
{
    FILE *f = file();
    u8 m[4096], mo[840];
    static char line[2 * (4096 + 840) + 32];
    size_t n;
    unsigned i;

    if (f == 0) {
        return;
    }
    grab_maze(m);
    grab(mo, 0x8A82, 840);
    n = (size_t)sprintf(line, "%c %d ", k, level);
    for (i = 0; i < 4096; i++) {
        n += (size_t)sprintf(line + n, "%02x", m[i]);
    }
    line[n++] = ' ';
    for (i = 0; i < 840; i++) {
        n += (size_t)sprintf(line + n, "%02x", mo[i]);
    }
    line[n++] = '\n';
    if (k == 'V' && w_nopen == 0) {             /* (step N7a) a state saved outside every recorded call (the saves
                                                   scene's level change): the slot as it now is, an L line */
        line[0] = 'L';
        k = 'L';
    }
    if (k == 'L') {
        fwrite(line, 1, n, f);
    } else {
        w_pend(line, n);
    }
}

void LoadLevelState(s16 action)
{
    REAL_LoadLevelState(action);
    level_state('L', action);
}

void SaveLevelState(s16 level)
{
    level_state('V', level);
    REAL_SaveLevelState(level);
}

/* (step N6c) LoadLevel (ovl3:0A7C): "Y level TICKS" as it starts, the clock it sets the level's timer and the monster
   groups' expiries from (the host build's k_lstate 22 takes it) */
void LoadLevel(s16 level)
{
    FILE *f = file();

    char line[40];

    if (f != 0) {
        w_pend(line, (size_t)sprintf(line, "Y %d %lu\n", level, (unsigned long)peek32(TC_MKFP(tc_ds, 0x8492))));
    }
    REAL_LoadLevel(level);
}

/* (step N6d) every sound the game plays, and the clock after it (the clock runs while the driver works): "Z sound
   TICKS", before the W line of every recorded call open then (the host build's r_sound_now) */
static void sound_rec(s16 sound, int kind, s16 cell)
{
    char line[48];

    if (file() != 0) {
        w_pend(line, (size_t)sprintf(line, "Z %d %lu %d %d\n", sound, (unsigned long)peek32(TC_MKFP(tc_ds, 0x8492)),
                                     kind, cell));
    }
}

/* (step N8a) and which: 0 PlaySound, 1 PlaySoundAtCell (PlaySoundDefault's too, at gPartyCell), and its cell: "Z sound
   TICKS kind cell", the calls the host build's rules make compared with them (src/rules/sound.c) */
void PlaySound(s16 sound)
{
    REAL_PlaySound(sound);
    sound_rec(sound, 0, 0);
}

void PlaySoundAtCell(s16 sound, s16 cell)
{
    REAL_PlaySoundAtCell(sound, cell);
    sound_rec(sound, 1, cell);
}

/* (step N7a) the camp's Game Options: W records J SaveGame (ovl3:1368) and L LoadGame (ovl3:15B9, a[0] gGameLoadState
   before, ds:A998: -1 the title's load, which loads no level), a[10] the answer, and X DropCharacter (ovl1:0000), a[0]
   the member. The saved game (EOBDATA.SAV as the port finds it: the run's saved games first, then the game's) as an F
   line, "F HEX": after SaveGame wrote it, before LoadGame reads it, before the W line (w_pend). And the clock as
   AgeCharTimers (ovl3:123D) and AdvanceCharTimers start, "G TICKS" (the PC's clock runs while its files are read and
   written: the host build's r_disk_now takes them in turn) */
static void clock_pend(void)
{
    char line[40];

    if (file() != 0) {
        w_pend(line, (size_t)sprintf(line, "G %lu\n", (unsigned long)peek32(TC_MKFP(tc_ds, 0x8492))));
    }
}

void AgeCharTimers(void)
{
    clock_pend();
    REAL_AgeCharTimers();
}

/* (step N7c1) the clock as a panel takes text window 9 (CharOverlay: after it read OUTTAKE and TEXT.DAT), a G line,
   which the host build's p record starts the panel at */
void REAL_SetTextWindow(s16 region);
void REAL_RemovePartyMember(s16 who);
void REAL_ClearCharEffectSlot(s16 who, s16 value);

/* and as a panel's RemovePartyMember (ChooseChar) and ClearCharEffectSlot (HealLoop) start: both rearm the members'
   effects, at a clock the panel's drawing and waiting moved */
void RemovePartyMember(s16 who)
{
    if (in_panel) {
        clock_pend();
    }
    REAL_RemovePartyMember(who);
}

void ClearCharEffectSlot(s16 who, s16 value)
{
    if (in_panel) {
        clock_pend();
    }
    REAL_ClearCharEffectSlot(who, value);
}

void SetTextWindow(s16 region)
{
    if (in_panel && region == 9) {
        clock_pend();
    }
    REAL_SetTextWindow(region);
}

#include <stdint.h>
int platform_file_read(const char *name, uint8_t *buf, uint32_t size);

static void save_file(void)
{
    static char line[2 * 0x814D + 8];
    static u8 b[0x814D];
    size_t n, i;

    if (file() == 0 || platform_file_read("EOBDATA.SAV", b, sizeof b) != 0) {
        return;
    }
    n = (size_t)sprintf(line, "F ");
    for (i = 0; i < sizeof b; i++) {
        n += (size_t)sprintf(line + n, "%02x", b[i]);
    }
    line[n++] = '\n';
    w_pend(line, n);
}

s16 SaveGame(void)
{
    s16 a[11] = {0};

    W_PROBE('J', (a[10] = REAL_SaveGame(), save_file()), a);
    return a[10];
}

s16 LoadGame(void)
{
    s16 a[11] = {0};

    a[0] = (s8)peek(TC_MKFP(tc_ds, 0xA998));
    W_PROBE('L', (save_file(), a[10] = REAL_LoadGame()), a);
    return a[10];
}

void DropCharacter(s16 who)
{
    s16 a[11] = {0};

    a[0] = who;
    W_PROBE('X', REAL_DropCharacter(who), a);
}

/* (step N7a) level D's scene "saves" (LEVD_SAVES set): at the party's first move, the members'
   timers set about the clock (one ahead, one due, one at 1), SaveGame; the party sent to level 3 (ResetLevel,
   SaveLevelState, LoadLevel, as LoadLevelOp does), a member wounded, SaveGame there, LoadGame; a party of six (members 2
   and 3 copied to 4 and 5, member 0's items given to 4), DropCharacter of a front member (its items dropped, 5 moved
   into its place), of the reserve (with its items), of none and of an empty slot; SaveGame, LoadGame */

static void poke32(u16 off, u32 v)
{
    poke16(off, (s16)(u16)v);
    poke16((u16)(off + 2), (s16)(u16)(v >> 16));
}

static void saves(void)
{
    u32 t = peek32(TC_MKFP(tc_ds, 0x8492));
    u16 r0 = 0xF580, r;
    int w, k;

    poke32((u16)(r0 + 0xAD), t + 500);
    poke32((u16)(r0 + 0xAD + 4), t > 3 ? t - 3 : 0);
    poke32((u16)(r0 + 243 + 0xAD + 8), 1);
    SaveGame();
    trig_load(3);
    tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r0 + 0x1B)))] -= 3;
    SaveGame();
    LoadGame();
    for (w = 4; w < 6; w++) {
        r = (u16)(r0 + 243 * w);
        for (k = 0; k < 243; k++) {
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r + k)))] = peek(TC_MKFP(tc_ds, (u16)(r0 + 243 * (w - 2) + k)));
        }
        for (k = 0; k < 54; k++) {              /* member 0's 27 places to 4; 5 empty-handed */
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r + 0x77 + k)))] =
                w == 4 ? peek(TC_MKFP(tc_ds, (u16)(r0 + 0x77 + k))) : 0;
            if (w == 4) {
                tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r0 + 0x77 + k)))] = 0;
            }
        }
    }
    DropCharacter(1);
    DropCharacter(4);
    DropCharacter(-1);
    DropCharacter(5);
    SaveGame();
    LoadGame();
}

/* (step N7c1) level D's scene "panels" (LEVD_PANELS set): at the party's first move, each panel (CharOverlay 0 to 7) on
   its level (as LoadLevelOp loads it), the game flags as the story leaves them, each answered by the scene's keys
   (pan_keys: key, gCursorX, gCursorY, gClickX, gClickY; then confirm keys): 0 talked to, tended (Taghor joins), left,
   tended and refused; 1 the proposal heard and helped (the potions, the medallion, Dohrum joins), then the farewell,
   then a type 6 item given up; 2 the cleric's resurrection with a dead member and Tod's bones (six members: one
   dropped), its "come back later", the heal with the list empty; 6; 3 attacked, bribed without and with a kenku egg
   (type 31h); 4 each choice; 7 Keirgar freed (a member dropped), killed, left; 5 each choice. Presses on a MORE box, off
   it and on a menu's row; the pointer over a row */
#define P_CHARS 0xF580
#define P_ITEMS 0x8DD0
#define P_FLAGS 0xFC04

static s16 new_item(s8 type, s8 value)
{
    int i;
    u16 r;

    for (i = 1; i < 500; i++) {
        r = (u16)(P_ITEMS + 14 * i);
        if (peek16((u16)(r + 6)) == -1) {
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r + 4)))] = (u8)type;
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r + 13)))] = (u8)value;
            poke16((u16)(r + 6), 0);
            return (s16)i;
        }
    }
    return 0;
}

static void give(int who, int place, s16 item)
{
    poke16((u16)(P_CHARS + 243 * who + 0x77 + 2 * place), item);
}

static void pan(int lv, int mode, const s16 *keys)
{
    if (peek16(0xFBC8) != lv) {
        trig_load(lv);
    }
    poke16(0x8138, 0);
    poke16(0x813A, 0);
    pan_keys = keys;
    pan_on = 1;
    CharOverlay((s16)mode);
    pan_on = 0;
    pan_keys = 0;
}

static void panels(void)
{
    static const s16 talk[] = {0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0x41, 0, 0, 10, 10, 0x41, 0, 0, 0x12C, 0xC0, 0};
    static const s16 leave[] = {0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0};
    static const s16 refuse[] = {0x2B, 0, 0, 0, 0, 0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0};
    static const s16 next1[] = {0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0};
    static const s16 next2[] = {0x66, 0, 0, 0, 0, 0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0};
    static const s16 click[] = {0x41, 0, 0, 0x90, 145, 0x41, 0, 0, 0x90, 151, 0};
    static const s16 hover[] = {0x62, 0x90, 145, 0, 0, 0x2B, 0x90, 151, 0, 0, 0};
    static const s16 res[] = {0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0x2B, 0, 0, 0, 0, 0x66, 0, 0, 0, 0, 0x2B, 0, 0, 0,
                              0, 0};
    u32 flags;
    int w;
    u16 r;

    flags = peek32(TC_MKFP(tc_ds, P_FLAGS)) & ~0x0FFFE000UL;
    poke32(P_FLAGS, flags);
    pan(4, 0, talk);                            /* talk (presses off and on the MORE box), then tend: Taghor */
    pan(4, 0, leave);
    pan(4, 0, refuse);
    pan(5, 1, 0);                               /* the proposal, help: Dohrum */
    pan(5, 1, 0);                               /* the farewell */
    give(0, 3, new_item(6, 0));                 /* CheckRemove6 */
    pan(5, 1, 0);
    tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(P_CHARS + 243 * 1 + 0x1B)))] = (u8)-10;   /* member 1 dead (-10, alive) */
    give(2, 4, new_item(0x21, 6));              /* Tod's bones */
    pan(5, 2, res);                             /* resurrect: Tod; six members, member 0 dropped */
    pan(5, 2, 0);                               /* "come back later" */
    flags = peek32(TC_MKFP(tc_ds, P_FLAGS)) & ~0x20000UL;
    poke32(P_FLAGS, flags);
    for (w = 0; w < 6; w++) {                   /* wounded, poisoned: the heal */
        r = (u16)(P_CHARS + 243 * w);
        if (peek(TC_MKFP(tc_ds, (u16)(r + 1))) & 1) {
            tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(r + 0x1B)))] = 3;
        }
    }
    tc_mem[TC_LINEAR(TC_MKFP(tc_ds, (u16)(P_CHARS + 243 * 2 + 1)))] |= 2;
    pan(5, 2, 0);
    pan(6, 6, 0);
    pan(7, 3, 0);                               /* attack */
    pan(7, 3, next1);                           /* bribe, no egg */
    give(1, 5, new_item(0x31, 0));
    pan(7, 3, next1);                           /* bribe with the egg */
    pan(10, 4, 0);
    pan(10, 4, next1);
    pan(10, 4, next2);
    pan(10, 7, next2);                          /* leave, then kill, then free (a member dropped) */
    pan(10, 7, next1);
    flags = peek32(TC_MKFP(tc_ds, P_FLAGS)) & ~0x4000000UL;
    poke32(P_FLAGS, flags);
    pan(10, 7, 0);
    pan(12, 5, next1);
    pan(12, 5, 0);
    flags = peek32(TC_MKFP(tc_ds, P_FLAGS)) & ~0x6000UL;  /* the menu's rows pressed and hovered */
    poke32(P_FLAGS, flags);
    pan(4, 0, click);
    pan(4, 0, hover);
}


/* (step N9b) the keyboard mode and the members changing places: HandleMapKey, PickOrSwapMember, CancelMemberSwap */
void HandleMapKey(s16 key)
{
    s16 a[11] = {0};

    if (peek16(0x814A) == 0) {                  /* (the mouse on: it does nothing) */
        REAL_HandleMapKey(key);
        return;
    }
    a[0] = key;
    a[1] = CURSOR, a[2] = peek(TC_MKFP(tc_ds, 0xEFB2)), a[3] = peek16(0xF3BA), a[4] = (s8)peek(TC_MKFP(tc_ds, 0xA99A));
    if (strchr("\x12\x15\x17\x1f\x20\x21\x23\x2e\x34", key) == 0 || key == 0) {
        REAL_HandleMapKey(key);                 /* (not its key) */
        return;
    }
    W_PROBE('k', REAL_HandleMapKey(key);
            a[5] = CURSOR; a[6] = peek(TC_MKFP(tc_ds, 0xEFB2)); a[7] = peek16(0xF3BA), a);
}

#define SWAP_PROBE(F, CALL) do { \
        s16 a[11] = {0}; \
        a[0] = (s16)(peek(tc_fp_add(action, 0x38)) | peek(tc_fp_add(action, 0x39)) << 8); \
        a[1] = peek(TC_MKFP(tc_ds, 0xF3B9)), a[2] = (s8)peek(TC_MKFP(tc_ds, 0xFB34)); \
        a[4] = (s8)peek(TC_MKFP(tc_ds, 0xA99A)); \
        W_PROBE(F, r = CALL; a[3] = (s8)peek(TC_MKFP(tc_ds, 0xFB34)), a); \
    } while (0)

s16 PickOrSwapMember(farptr action)
{
    s16 r;

    SWAP_PROBE('m', REAL_PickOrSwapMember(action));
    return r;
}

s16 CancelMemberSwap(farptr action)
{
    s16 r;

    SWAP_PROBE('n', REAL_CancelMemberSwap(action));
    return r;
}

/* level D's scene "keys" (LEVD_KEYS set): at the party's first move, on the floor scene's save (items on the party's cell
   and the cell ahead), the mouse off: the cursor walked from every place of the inventory each way, and from each
   member's hands on the party screen; then 600 keys of HandleMapKey's drawn from a generator of its own, in panel
   modes 0, 1 and (its keys refused) 2, the party turned now and then (as TurnLeft does: the facing, gPickViewPos), the members kept alive;
   then members picked up, swapped, put back and cancelled, with the spell panel's flag up once */
#define K_ACTION TC_MKFP(tc_ds, 0xF542)         /* gDirectAction, whose +38h is the last word of its 62 bytes */

static void put_byte(u16 off, u8 v)
{
    tc_mem[TC_LINEAR(TC_MKFP(tc_ds, off))] = v;
}

static void swap_to(int slot)
{
    poke16(0xF542 + 0x38, (s16)slot);
    if (slot < 0) {
        CancelMemberSwap(K_ACTION);
    } else {
        PickOrSwapMember(K_ACTION);
    }
}

static void keys(void)
{
    static const u8 k_all[] = {0x12, 0x20, 0x2E, 0x1F, 0x23, 0x23, 0x23, 0x21, 0x15, 0x17, 0x21, 0x23, 0x34};
    static const u8 k_cur[] = {0x12, 0x20, 0x2E, 0x1F};
    static const s8 seq[] = {0, 2, 1, -1, 3, 3, 0, 4, 1, 2, 0, 3, -1, 5, 1, 0};
    u32 g = 12345;
    s16 slot = peek16(0xF542 + 0x38);
    int i, k;

    poke16(0x814A, 1);
    for (i = 0; i < 27; i++) {
        for (k = 0; k < 4; k++) {
            put_byte(0xFB44, 1);
            put_byte(0xF51A, (u8)i);
            HandleMapKey(k_cur[k]);
        }
    }
    put_byte(0xFB44, 0);
    for (i = 0; i < 12; i++) {
        for (k = 0; k < 4; k++) {
            put_byte(0xA99A, (u8)(i >> 1));
            put_byte(0xF51A, (u8)(i & 1));
            HandleMapKey(k_cur[k]);
        }
    }
    put_byte(0xA99A, 0);
    put_byte(0xF51A, 0);
    for (i = 0; i < 600; i++) {
        g = g * 1103515245u + 12345u;
        heal_all();
        if ((g >> 16) % 40 == 0) {
            put_byte(0xFB44, (u8)((g >> 24) % 3));
            if (peek(TC_MKFP(tc_ds, 0xFB44)) == 0) {
                put_byte(0xF51A, 0);
            }
        }
        if ((g >> 16) % 23 == 0) {
            poke16(0xFBCC, (s16)((peek16(0xFBCC) + 1) & 3));
            put_byte(0xEFB2, 0xFF);
        }
        g = g * 1103515245u + 12345u;
        HandleMapKey(k_all[(g >> 16) % sizeof k_all]);
    }
    put_byte(0xFB44, 0);
    put_byte(0xF51A, 0);
    for (i = 0; i < (int)sizeof seq; i++) {
        swap_to(seq[i]);
    }
    poke16(0xF542 + 0x38, slot);
    poke16(0x814A, 0);
}
