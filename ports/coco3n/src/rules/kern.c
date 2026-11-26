/* kern.c: the kernel's services the rules call that are plain C (step N5a; the common bank). What the kernel
   shows of the state is filled by src/rules/sync.c (bank 1). */
#include "rules.h"

/* v (-999 to 999) in decimal at d, 0-ended; the number of digits and sign written */
u8 k_num(char *d, s16 v)
{
    char t[4];
    u8 n, k;
    u16 u;

    n = 0;
    if (v < 0) {
        d[n++] = '-';
        v = -v;
    }
    u = (u16)v;
    k = 0;
    do {
        t[k++] = (char)('0' + (u8)(u % 10));
        u /= 10;
    } while (u != 0 && k < 4);
    while (k != 0) {
        d[n++] = t[--k];
    }
    d[n] = 0;
    return n;
}
