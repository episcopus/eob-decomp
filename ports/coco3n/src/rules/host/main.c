/* main.c: the rules' host build (step N5a, tools/nrules.py), the native rules compiled by the host's compiler
   for level D (docs/PLAN.md 5), beside the decomp's port.
     rules-host dice STATE N   the words r_selftest writes from the state (hex), then the state's high word
     rules-host ref COUNT      r_roll against the decomp's RollDice (082C:0458, src/E082C.C) on COUNT states:
                               every die of 1 to 127 sides from each, the sums compared; "ref: N rolls, M differ"
     rules-host ptest STATE P  r_ptest (src/rules/party.c) from the state and the kernel's party table P (196 bytes,
                               hex): the six hit points, the state's high word, then the message k_msg printed and
                               the table after, in hex */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../rules.h"

/* what the CoCo keeps elsewhere: the game state's pages, the kernel's party table, its flag and its message */
struct GameState g_state;
u8 k_party[196];
u8 k_uidirty;
static char k_msgbuf[64];

void k_msg(const char *s)
{
    strncpy(k_msgbuf, s, 63);
    k_msgbuf[63] = 0;
}

static int unhex(const char *h, u8 *out, int n)
{
    int k;
    unsigned v;

    if ((int)strlen(h) != 2 * n) {
        return 0;
    }
    for (k = 0; k < n; k++) {
        if (sscanf(h + 2 * k, "%2x", &v) != 1) {
            return 0;
        }
        out[k] = (u8)v;
    }
    return 1;
}

/* the decomp's RollDice, as src/E082C.C has it, with rand (0000:55B7) on a state of its own; int is the PC's 16
   bits where it matters (the sum), long its 32 */
static u32 ref_seed;

static s16 ref_rand(void)
{
    ref_seed = ref_seed * 0x015A4E35u + 1;
    return (s16)((ref_seed >> 16) & 0x7FFF);
}

static s16 ref_roll(s8 count, s8 sides, s8 bonus)
{
    s16 sum = 0, i, roll;

    if (sides > 0 && count > 0) {
        for (i = 0; i < count; i++) {
            roll = (s16)((s32)ref_rand() * sides / 32767) + 1;
            if (roll > sides) {
                roll -= sides;
            }
            sum += roll;
        }
    }
    return (s16)(sum + bonus);
}

int main(int argc, char **argv)
{
    if (argc == 4 && !strcmp(argv[1], "dice")) {
        u16 out[128];
        u32 s = (u32)strtoul(argv[2], 0, 16);
        int n = atoi(argv[3]), k;
        u16 hi;

        if (n < 1 || n > 127) {
            return 2;
        }
        r_srand((u16)(s >> 16), (u16)s);
        hi = r_selftest(out, (u8)n);
        for (k = 0; k < n; k++) {
            printf("%04x ", out[k]);
        }
        printf("%04x\n", hi);
        return 0;
    }
    if (argc == 4 && !strcmp(argv[1], "ptest")) {
        u16 out[6];
        u32 s = (u32)strtoul(argv[2], 0, 16);
        u16 hi;
        int k;

        if (!unhex(argv[3], k_party, sizeof k_party)) {
            return 2;
        }
        r_srand((u16)(s >> 16), (u16)s);
        hi = r_ptest(out);
        for (k = 0; k < 6; k++) {
            printf("%04x ", out[k]);
        }
        printf("%04x ", hi);
        for (k = 0; k_msgbuf[k]; k++) {
            printf("%02x", (u8)k_msgbuf[k]);
        }
        printf(" ");
        for (k = 0; k < (int)sizeof k_party; k++) {
            printf("%02x", k_party[k]);
        }
        printf("\n");
        return 0;
    }
    if (argc == 3 && !strcmp(argv[1], "ref")) {
        long count = atol(argv[2]), t, rolls = 0, bad = 0;
        u32 st = 1;
        int sides;

        for (t = 0; t < count; t++) {
            st = st * 1103515245u + 12345u;
            for (sides = 1; sides < 128; sides++) {
                s8 cnt = (s8)(1 + (st >> 8) % 4), bonus = (s8)(st >> 16);
                s16 a, b;

                r_srand((u16)(st >> 16), (u16)st);
                ref_seed = st;
                a = r_roll(cnt, (s8)sides, bonus);
                b = ref_roll(cnt, (s8)sides, bonus);
                rolls++;
                bad += a != b || r_seed != ref_seed;
            }
        }
        printf("ref: %ld rolls, %ld differ\n", rolls, bad);
        return bad != 0;
    }
    fprintf(stderr, "rules-host dice STATE N | ref COUNT | ptest STATE PARTY\n");
    return 2;
}
