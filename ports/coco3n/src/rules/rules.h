/* rules.h: the native rules (step N5, docs/PLAN.md 4.5), compiled by CMOC for the CoCo and by the host's
   compiler for level D's runs beside the decomp's port. Every width is explicit (no plain int whose width
   matters), so both builds compute the same values. Two writing rules keep clear of CMOC's two traps
   (bakeoff/probes.c): every loop and if body is braced, and a byte is cast to u16 before it is shifted. */
#ifndef RULES_H
#define RULES_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef short s16;
#ifdef RULES_HOST
typedef unsigned int u32;
typedef int s32;
#else
typedef unsigned long u32;
typedef long s32;
#endif

/* dice.c */
extern u32 r_seed;
void r_srand(u16 hi, u16 lo);
s16 r_rand(void);
s16 r_roll(s8 count, s8 sides, s8 bonus);
u16 r_selftest(u16 *out, u8 n);

#endif
