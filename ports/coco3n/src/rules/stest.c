/* stest.c: the harness's check of the level scripts (step N6, out of script.c into bank 10 in step N6d, bank 11 since
   step N7c0: tests.c) */
#include "rules.h"

/* (step N6) the harness's check of the scripts (H_RUL 135: lua/n1.lua N1_STEST; tools/nrules.py stest against the host
   build's rules-host stest): on the level on view, with the clock stopped, the level entered again (r_level: its
   monsters from its file, its timer and triggers), the clock at 5000, the effects as at a start and nothing in flight;
   the INF read in order (the scripts' jumps read it out of order), its timer and trigger table; then, twice over,
   every trigger in each
   mode its mask has and in 40h, the members alive with 100 hit points before each, the party put on the cell for 1 and
   2 (level D's scene; LOAD LEVEL left out), then cell 0's script and the timer, then (step N6c) LoadLevelOp's trip to
   the next level and back. Out, words: the INF, the timer, the table, the scripts run,
   then sums of the maze, the monsters, the items, the flags and the carried item, the members (hit points, status,
   experience, items), the lists, the flights, the scripts' globals, and the party's cell. A sum weighs each byte by its four-byte group, so a word or a long reads the
   same in either byte order (by groups of 4 from the area's start, or of 2 for an array of words at an odd place). The clock is
   left at 0, so no effect falls due between two checks */
static u16 dsum(const void *v, u16 n, u8 sh)
{
    const u8 *p;
    u16 s, k;

    p = (const u8 *)v;
    s = 0;
    for (k = 0; k < n; k++) {
        s += (u16)p[k] * ((k >> sh) + 1);
    }
    return s;
}

static void heal_all(void)
{
    struct CharRec *c;

    for (c = G->chars; c != G->chars + 6; c++) {
        if (c->status & 1) {
            c->hp = 100;
            c->maxHp = 100;
        }
    }
}

static const u8 test_modes[6] = {1, 2, 4, 8, 0x10, 0x40};

u16 r_stest(u16 *out)
{
    const u8 *t, *e;
    u16 k, n, s;
    u8 j, b;
    s16 cell;
    struct CharRec *c;

    *K_TICKS = 5000;
    r_stest_on = 1;
    r_level((u8)G->hdr.curLevel);
    r_fx_init();
    r_zero((u8 *)r_flights, sizeof r_flights);
    s = 0;
    for (k = 0; k < 7500; k++) {
        s += (u16)r_ib(k) * ((k >> 2) + 1);
    }
    out[0] = s;
    out[1] = r_tmode + 3 * r_tperiod + 5 * r_tsteps;   /* (the timer, from the INF's header) */
#ifdef RULES_HOST
    t = r_inf + (u16)(r_ib(0) | (u16)r_ib(1) << 8);
#else
    t = r_trig;
#endif
    n = (u16)(t[0] | (u16)t[1] << 8);
    out[2] = dsum(t, 2 + 5 * n, 2);
    out[3] = 0;
    for (j = 0; j < 12; j++) {
        b = test_modes[j < 6 ? j : j - 6];
        for (k = 0, e = t + 2; k < n; k++, e += 5) {
            if ((((e[2] & 0xF8) >> 3) | 0x40) & b) {
                cell = (s16)(e[0] | (u16)e[1] << 8);
                heal_all();
                if (b <= 2) {
                    r_party_cell = cell;
                    *K_CELL = (u16)cell;
                    G->hdr.partyCell = cell;
                }
                out[3] += r_script(cell, b);
                r_sfar = 0;
            }
        }
    }
    heal_all();
    out[3] += r_script(0, 0x20);
    r_steps = 1000;
    r_level_timer();
    j = (u8)G->hdr.curLevel;                    /* (step N6c) a trip to the next level and back: its state saved, */
    r_load_level(j == 12 ? 1 : j + 1, r_party_cell, 0xFF);    /* the pack loaded, the state read back */
    r_load_level(j, r_party_cell, 0xFF);
    r_stest_on = 0;
    out[4] = dsum(K_MAZE, 4096, 2);
    out[5] = dsum(r_mons, 840, 2);
    out[6] = dsum(G->items, sizeof G->items, 2);
    out[7] = dsum(G->hdr.levelFlags, 52, 2) + (u16)G->hdr.mouseItem;  /* (and gameFlags after them) */
    s = 0;
    for (c = G->chars; c != G->chars + 6; c++) {      /* (by each field's group: the items at an odd place) */
        s += c->hp + 3 * c->status + dsum(c->experience, 12, 2) + dsum(c->items, 54, 1);
    }
    out[8] = s;
    out[9] = dsum(r_heads, 2048, 1);
    out[10] = 0;
    for (j = 0; j < 10; j++) {
        out[10] += dsum(&r_flights[j], 14, 2) * (j + 1);   /* (not +0Eh, the PC's far pointer: N5f's callback) */
    }
    out[11] = (u16)(r_etop + 3 * r_sdepth + 5 * r_steps + 7 * r_scell + 11 * r_strig) + dsum(r_sstack, 20, 1)
              + dsum(r_eval, 60, 1);
    out[12] = (u16)r_party_cell;
    *K_TICKS = 0;
    return (u16)(r_seed >> 16);                 /* (the random state's high word, as the other checks') */
}
