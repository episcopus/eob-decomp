/* sort.c: the spell slots sorted (step N5g; out of the common bank, campc.c, into bank 4 in step N9b) */
#include "rules.h"

/* SortSpellSlots (0EF3:000E): the ten rows of six from the mage's slots (the cleric's are the last five) each bubble
   sorted: the ready spells first, then the spent (a negative), then the empty */
static s16 weight(s8 v)
{
    if (v == 0) {
        return 0x50;
    }
    if (v < 0) {
        return (s16)(-v + 0x28);
    }
    return v;
}

void r_sort_spells(u8 who)
{
    s8 *row, t;
    u8 i, j, swapped;

    row = G->chars[who].mageSpells;
    for (i = 0; i < 10; i++) {
        do {
            swapped = 0;
            for (j = 0; j < 5; j++) {
                if (weight(row[j]) > weight(row[j + 1])) {
                    t = row[j];
                    row[j] = row[j + 1];
                    row[j + 1] = t;
                    swapped = 1;
                }
            }
        } while (swapped);
        row += 6;
    }
}
