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
     N name calls kept                           at the end: the calls of each, and how many were written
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

#define RAND_SEED 0x8784u           /* port/runtime/tcdos.c, Borland's rand state */
#define STATE_SIZE 0x21AD
#define CAP_D 200000L               /* records kept of each function in one process */
#define CAP_M 20000L
#define CAP_H 2000L

/* where state.h's blocks are in DGROUP: gChars, the header gCurLevel to gGameFlags, gItems, the three options
   (gTunesOn, gSoundOn, gBarGraphsOn: one byte each in the save) and gSpellItemTypes (src/EOV3.C LoadGame) */
static const struct { u16 off, size; } BLOCKS[] = {
    {0xF580, 1458}, {0xFBC8, 64}, {0x8DD0, 7000}, {0x80E8, 1}, {0x80E6, 1}, {0xF43C, 1}, {0xAD20, 96}};

static FILE *out;
static int opened;
static long calls[3], kept[3];
static long redraws;

static void at_end(void)
{
    static const char *names[3] = {"RollDice", "MemberIs", "HealCharacter"};
    int k;

    if (out == 0) {
        return;
    }
    for (k = 0; k < 3; k++) {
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
