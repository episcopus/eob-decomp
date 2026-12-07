/* probes.c: compiler bugs the bake-off found (step N5.0), each a function whose right answer the host gives.
   bakeoff.py checks each compiler on them besides the corpus. */
typedef unsigned char u8;
typedef unsigned long u32;

/* CMOC 0.1.100 (found 2026-11-25): a compound shift of a 32-bit value as the unbraced body of a for, while or if
   is compiled as a shift of its first (high) word only: LDD ,X / LSLB / ROLA / STD ,X. Braced, or written
   t = t << 1, it calls leftShiftDWord. probe_shift(2000, 3) is 16000 (3E80h); CMOC gives 2000 */
u32 probe_shift(u32 t, u8 n)
{
    u8 i;

    for (i = 0; i < n; i++)
        t <<= 1;
    return t;
}

/* CMOC 0.1.100 (found 2026-11-25): an unsigned char shifted left by 8 is not promoted to int first (C's integer
   promotion), so the bits shifted out are lost: it warns "shift always gives zero". probe_promote of { EAh, 01h } is
   1EAh (490); CMOC gives EAh. With (u16)p[1] << 8 it is right */
unsigned short probe_promote(const u8 *p)
{
    return (unsigned short)(p[0] | (p[1] << 8));
}
