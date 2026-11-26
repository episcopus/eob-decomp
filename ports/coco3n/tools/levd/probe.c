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
#define NFN 7
static long calls[NFN], kept[NFN];
static long redraws;

static void at_end(void)
{
    static const char *names[NFN] = {"RollDice", "MemberIs", "HealCharacter", "ItemClassAllowed", "CanUseHand",
                                     "ScanListItem", "SetMouseItem"};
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

/* DrawText's text while SetMouseItem runs */
static int in_smi;
static char smi_text[256];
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
    in_smi = 1;
    smi_n = 0;
    REAL_SetMouseItem(item);
    in_smi = 0;
    calls[6]++;
    if (f != 0 && kept[6] < CAP_X) {
        kept[6]++;
        fprintf(f, "P %d %d %d %d %d %d %d ", item, region, off, flags, peek16(0xFBCE), peek16(0x8158), peek16(0x815A));
        for (k = 0; k < 14; k++) {
            fprintf(f, "%02x", rec[k]);
        }
        fputc(' ', f);
        if (smi_n == 0) {
            fputc('-', f);
        }
        for (k = 0; k < smi_n; k++) {
            fprintf(f, "%02x", (u8)smi_text[k]);
        }
        fputc('\n', f);
    }
}
