/* rules.h: the native rules (step N5, docs/PLAN.md 4.5), compiled by CMOC for the CoCo and by the host's
   compiler for level D's runs beside the decomp's port. Every width is explicit (no plain int whose width
   matters), so both builds compute the same values. Two writing rules keep clear of CMOC's two traps
   (bakeoff/probes.c): every loop and if body is braced, and a byte is cast to u16 before it is shifted.
   The banks (tools/nrules.py BANKS): a file's code is in one bank; a call may go to any bank (tools/nrules.py
   makes a call into another switched bank a far call), but nothing else may name another switched bank's
   code or constants (no function pointers across banks). No variable is initialised: nothing runs CMOC's
   start-up, and the state pages are cleared at boot. */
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

#include "state.h"

/* dice.c (the common bank) */
extern u32 r_seed;
void r_srand(u16 hi, u16 lo);
s16 r_rand(void);
s16 r_roll(s8 count, s8 sides, s8 bonus);
u16 r_selftest(u16 *out, u8 n);

/* party.c (bank 1) */
u8 r_member_is(s8 who, u8 mask);
u8 r_stray(s8 who, u8 field);
void r_heal(u8 who, s16 amount);
u16 r_ptest(u16 *out);

/* kern.c and rcom.asm (the common bank): the kernel's services. k_msg prints a message (0-ended, at most 63
   bytes) in the message window on both screens (src/kern/ui.asm umsg, through src/kern/n1.asm kserv); k_member
   copies a member's status and hit points into the kernel's party table and has the blocks drawn again */
void k_msg(const char *s);
void k_member(u8 who);
u8 k_num(char *d, s16 v);

/* the kernel's party table (src/kern/ui.asm PARTY): 32 bytes a member */
#define K_P_STATUS 0
#define K_P_NAME 1
#define K_P_HP 12
#define K_P_MAXHP 13
#ifdef RULES_HOST
extern u8 k_party[196];
extern u8 k_uidirty;
#define K_PARTY k_party
#define K_UIDIRTY (&k_uidirty)
#else
#define K_PARTY ((u8 *)0x1700)
#define K_UIDIRTY ((u8 *)0x10F0)
#endif

#endif
