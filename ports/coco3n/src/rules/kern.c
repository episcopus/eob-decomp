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

/* the kernel's two dispatching entries (src/kern/n1.asm), so its resident program stays small. r_press: a press
   n1.asm's loop hands the rules (ptr.asm pdisp's kinds: 10 a hand, ClickHandSlot; 11 a place of the inventory,
   ClickInventorySlot; 12 the eat box, FeedInventoryMember; 13 the floor, ClickFloorItem). r_test: the harness's checks (lua/n1.lua, H_RUL): 129
   SetMouseItem of the buffer's first word; else the random state from its first two words, then 1 to 127 rolls of
   r_selftest's dice or (128) r_ptest's party into the buffer; the random state's high word returned */
void r_press(u8 kind, u8 slot, u8 y, u8 button)
{
    if (kind == 10) {
        r_click_hand(slot, y, button);
    } else if (kind == 11) {
        r_click_slot(slot);
    } else if (kind == 12) {
        r_eat();
    } else if (kind == 13) {
        r_click_floor(slot);
    }
}

u16 r_test(u8 code, u16 *buf)
{
    if (code == 129) {
        r_set_mouse_item((s16)buf[0]);
        return 0;
    }
    r_srand(buf[0], buf[1]);
    if (code & 0x80) {
        return r_ptest(buf);
    }
    return r_selftest(buf, code);
}
