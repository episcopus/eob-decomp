/* x86runs.c: the long runs of the string instructions (asm/x86.h x86_rep_movsb and the others), once, for every unit that
   uses them: to the nibble screen through its tables (scr4.h) and, on the CoCo (TC_FASTMEM), between pages by blocks
   through a buffer on the stack with the runtime's block moves, not a byte at a time through the accessors. */
#include "tcport.h"
#include "../asm/x86.h"

#ifdef X86_RUNS
#ifdef TC_FASTMEM
void tc_put(farptr dst, const u8 *src, u16 n);
void tc_get(u8 *dst, farptr src, u16 n);
#define MOVE_CH 96u

/* n bytes from ds:si to es:di as a rep movsb makes them, a byte at a time forwards: when the destination is just above
   the source (a back reference of the unpackers) a block is no longer than the distance, so that what a block reads is
   what the ones before it wrote */
static void move(u16 ds, u16 si, u16 es, u16 di, u16 n)
{
    u8 buf[MOVE_CH];
    u32 s = (u32)ds * 16ul + si, d = (u32)es * 16ul + di;
    u16 step = MOVE_CH, m;
    if (d > s && d - s < (u32)step) {
        step = (u16)(d - s);
    }
    while (n != 0) {
        m = n < step ? n : step;
        tc_get(buf, TC_MKFP(ds, si), m);
        tc_put(TC_MKFP(es, di), buf, m);
        si = (u16)(si + m);
        di = (u16)(di + m);
        n = (u16)(n - m);
    }
}

/* n bytes of al at es:di */
static void fill(u16 es, u16 di, u16 n, u8 al)
{
    u8 buf[MOVE_CH];
    u16 k, m;
    for (k = 0; k < MOVE_CH && k < n; k++) {
        buf[k] = al;
    }
    while (n != 0) {
        m = n < MOVE_CH ? n : MOVE_CH;
        tc_put(TC_MKFP(es, di), buf, m);
        di = (u16)(di + m);
        n = (u16)(n - m);
    }
}
#endif

int x86_run_movs(u16 ds, u16 si, u16 es, u16 di, u16 n)
{
    if (n < 4u) {
        return 0;
    }
#ifdef TC_SCREEN4
    if (ds == SCR4_SEG) {
        return 0;
    }
    if (es == SCR4_SEG) {
        if ((u32)di + n <= SCR4_PIXELS) {
            scr4_movs(di, n, ds, si);
            return 1;
        }
        return 0;
    }
#endif
#ifdef TC_FASTMEM
    move(ds, si, es, di, n);
    return 1;
#else
    return 0;
#endif
}

int x86_run_stos(u16 es, u16 di, u16 n, u8 v0, u8 v1)
{
    if (n < 4u) {
        return 0;
    }
#ifdef TC_SCREEN4
    if (es == SCR4_SEG) {
        if ((u32)di + n <= SCR4_PIXELS) {
            scr4_stos(di, n, v0, v1);
            return 1;
        }
        return 0;
    }
#endif
#ifdef TC_FASTMEM
    if (v0 == v1) {
        fill(es, di, n, v0);
        return 1;
    }
#endif
    return 0;
}
#endif
