/* dice.c: the random numbers and the dice (step N5a, docs/PLAN.md 4.5). The game draws every random number
   from Borland's rand (0000:55B7 in EOB.EXE, the runtime's linear congruence) and rolls through RollDice
   (082C:0458, src/E082C.C), so the native rules draw the same numbers in the same order as the decomp's port,
   which level D compares. */
#include "rules.h"

u32 r_seed;

/* srand: Borland's seed is the 32-bit state, its high word cleared by srand(n); the rules set all of it, so a
   run can start from any state the port reached */
void r_srand(u16 hi, u16 lo)
{
    r_seed = ((u32)hi << 16) | lo;
}

/* rand (0000:55B7): the state times 015A4E35h plus 1, bits 16 to 30 of the result */
s16 r_rand(void)
{
    r_seed = r_seed * 0x015A4E35UL + 1;
    return (s16)((u16)(r_seed >> 16) & 0x7FFF);
}

/* RollDice (082C:0458): count dice of `sides`, each (long)rand() * sides / 32767 + 1, the overflow value
   sides + 1 folded back by -sides; the bonus added to the sum. The quotient is found without a division:
   x = r * sides is below 2^22 (r below 2^15, sides below 2^7), and x = q0 * 32767 + (q0 + low) for q0 = x >> 15
   and low its 15 bits, so x / 32767 is q0, plus 1 when q0 + low reaches 32767 (it is below twice that). The
   product is kept in two 16-bit halves: x = a * 256 + b, a and b each a byte of r times sides. */
s16 r_roll(s8 count, s8 sides, s8 bonus)
{
    s16 sum = 0;
    s8 i;
    u16 r, a, b, q, low;

    if (sides > 0 && count > 0) {
        for (i = 0; i < count; i++) {
            r = (u16)r_rand();
            a = (u16)(u8)(r >> 8) * (u8)sides;
            b = (u16)(u8)r * (u8)sides;
            q = (a + (b >> 8)) >> 7;
            low = ((a << 8) + b) & 0x7FFF;
            if (q + low >= 32767) {
                q++;
            }
            q++;
            if ((s16)q > sides) {
                q -= (u8)sides;
            }
            sum += (s16)q;
        }
    }
    return sum + bonus;
}

/* (step N5f) RandomRange (1AAA:0005): lo to hi by rand's scaling, again while it overshoots (rand 32767) */
u16 r_range(u16 lo, u16 hi)
{
    u16 roll;

    do {
        roll = (u16)((s32)r_rand() * (s32)(hi - lo + 1) / 32767) + lo;
    } while (roll > hi);
    return roll;
}
