/* driver.c: the bake-off's driver (step N5.0): the state filled from a fixed seed, each routine run a fixed number of
   times between two writes of the marker (lua/bakeoff.lua times them in MAME), its results folded into a checksum
   that every compiler must reproduce (the host build prints them). Kernel 0 is the baseline. */
#include "rules.h"

u32 probe_shift(u32 t, u8 n);
unsigned short probe_promote(const u8 *p);

#ifdef BAKE_HOST
#include <stdio.h>
static u16 results_host[16];
#define RESULTS results_host
#define MARK(v) ((void)0)
#ifdef BAKE_TRACE
#define TRACE(i, v) printf("T %u %u\n", (unsigned)(i), (unsigned)(v))
#else
#define TRACE(i, v) ((void)0)
#endif
#else
#define RESULTS ((volatile u16 *)0x0E00)
#define MARK(v) (*(volatile u8 *)0x0DF0 = (u8)(v))
#define DONE() (*(volatile u8 *)0x0DF1 = 0xA5)
#ifdef BAKE_TRACE
#define TRACE(i, v) (((volatile u8 *)0x7000)[i] = (u8)(v))
#else
#define TRACE(i, v) ((void)0)
#endif
#endif

static const u8 script[] = {
    3, 0xEA, 0x01,              /* the party at 490? */
    5, 4,                       /* no: skip the wall */
    1, 0xCA, 0x01, 2, 9,        /* a wall set */
    2, 0xCA, 0x01, 2, 9,        /* and tested */
    4, 0x10,                    /* a flag */
    9, 7,                       /* random */
    6, 1,                       /* damage */
    7, 5,                       /* items */
    8, 0xEA, 0x01,              /* teleport */
    12,                         /* a no-op */
    0
};

static u16 fold(u16 c, u16 v)
{
    return (u16)((u16)(c << 1) + v) ^ (u16)(c >> 15);
}

static void zero(void *p, u16 n)
{
    u8 *b = (u8 *)p;

    while (n--)
        *b++ = 0;
}

/* the state from a fixed seed; every variable cleared first (the loader of lua/bakeoff.lua writes the image and
   nothing else, as the CoCo's loader will) */
static void init(void)
{
    u16 i, j;
    struct Member *m;

    zero(party, sizeof party);
    zero(items, sizeof items);
    zero(item_types, sizeof item_types);
    zero(monsters, sizeof monsters);
    zero(monster_types, sizeof monster_types);
    zero(timers, sizeof timers);
    seed = 0x12345678UL;
    for (i = 0; i < MAZE_CELLS * 4; i++)
        maze[i] = (u8)(brand() & 63);
    for (i = 0; i < 64; i++)
        wall_flags[i] = (u8)((i & 3) == 0 ? 1 : (brand() & 1));
    for (i = 0; i < N_ITEMS; i++) {
        items[i].type = (u8)(brand() % N_TYPES);
        items[i].value = (s8)((brand() & 7) - 3);
        items[i].next = (u16)((i & ~7) | ((i + 1) & 7));      /* lists of eight, circular */
    }
    for (i = 0; i < N_TYPES; i++) {
        item_types[i].m07 = (u8)(1 + (brand() & 1));
        item_types[i].m08 = (u8)(4 + (brand() & 7));
        item_types[i].m09 = (u8)(brand() & 1);
        item_types[i].m0a = (u8)(1 + (brand() & 1));
        item_types[i].m0b = (u8)(6 + (brand() & 7));
    }
    for (i = 0; i < N_MTYPES; i++) {
        monster_types[i].hit_target = (u8)(10 + (brand() & 7));
        monster_types[i].m0e = (u8)(brand() & 1);
        monster_types[i].speed = (u8)(brand() & 7);
    }
    for (i = 0; i < N_MONSTERS; i++) {
        monsters[i].type = (u8)(brand() % N_MTYPES);
        monsters[i].cell = (u16)(brand() & (MAZE_CELLS - 1));
        monsters[i].pause = 0;
    }
    for (i = 0; i < 16; i++) {
        class_slot_count[i] = (u8)(1 + i % 3);
        for (j = 0; j < 3; j++)
            class_slots[i * 3 + j] = (s8)(j < class_slot_count[i] ? i : -1);
    }
    for (i = 0; i < N_MEMBERS; i++) {
        m = &party[i];
        m->status = 1;
        m->hp = m->max_hp = (s16)(20 + (brand() & 15));
        m->str = (u8)(8 + (brand() % 11));
        m->str_pct = (u8)(brand() % 100);
        m->dex = (u8)(8 + (brand() % 11));
        m->cls = (u8)(brand() & 15);
        m->levels[0] = m->levels[1] = m->levels[2] = 1;
        m->exp[0] = m->exp[1] = m->exp[2] = 0;
        m->food = 100;
        for (j = 0; j < N_PLACES; j++)
            m->items[j] = (u16)((brand() & 1) ? brand() % N_ITEMS : 0);
        for (j = 0; j < 30; j++) {
            m->mage[j] = (s8)((brand() % 7) - 3);
            m->cleric[j] = (s8)((brand() % 7) - 3);
        }
    }
    for (i = 0; i < N_TIMERS; i++) {
        timers[i].kind = (u8)(brand() % 7);
        timers[i].who = (u8)i;
        timers[i].left = (u16)(brand() & 127);
        timers[i].arg = (s16)(brand() & 31);
    }
    party_cell = 490;
    party_spell_flags = 0;
}

int main(void)
{
    u16 i, c;

#ifdef BAKE_TRACE
    {
        u8 a, b, l;
        u32 t;
        for (a = 0; a < 4; a++)
            for (b = 0; b < 3; b++)
                for (l = 2; l < 4; l++) {
                    t = threshold(a, b, l);
#ifdef BAKE_HOST
                    printf("V %08x\n", (unsigned)t);
#else
                    {
                        static u8 *q = (u8 *)0x7400;
                        q[0] = (u8)(t >> 24); q[1] = (u8)(t >> 16); q[2] = (u8)(t >> 8); q[3] = (u8)t; q += 4;
                    }
#endif
                }
    }
#endif
    init();
    MARK(0); c = 0;
    for (i = 0; i < 200; i++) c = fold(c, nop_fn(i));
    MARK(0x80); RESULTS[0] = c;
    MARK(1); c = 0;
    for (i = 0; i < 200; i++) c = fold(c, (u16)brand());
    MARK(0x81); RESULTS[1] = c;
    MARK(2); c = 0;
    for (i = 0; i < 100; i++) c = fold(c, (u16)roll_dice((s8)(1 + (i & 3)), (s8)(4 + (i & 7)), (s8)(i & 1)));
    MARK(0x82); RESULTS[2] = c;
    MARK(3); c = 0;
    for (i = 0; i < 100; i++) {
        c = fold(c, roll_to_hit((u8)(i % N_MEMBERS), (u8)(i % N_MONSTERS), (u16)(i % N_ITEMS), (u8)(i & 1)));
    }
    MARK(0x83); RESULTS[3] = c;
    MARK(4); c = 0;
    for (i = 0; i < 100; i++) c = fold(c, (u16)roll_damage((u8)(i % N_MEMBERS), (u8)(i % N_MONSTERS), (u16)(i % N_ITEMS), (u8)(i & 1)));
    MARK(0x84); RESULTS[4] = c;
    MARK(5); c = 0;
    for (i = 0; i < 50; i++) c = fold(c, (u16)scan_list((u16)(1 + i), (s16)(i & 1 ? -1 : (s16)(i % N_TYPES)), (s16)(i & 7)));
    MARK(0x85); RESULTS[5] = c;
    MARK(6); c = 0;
    for (i = 0; i < 60; i++) c = fold(c, (u16)find_carried((u8)(i % N_MEMBERS), (u8)(i % N_TYPES), (s8)(i & 1 ? -1 : 0)));
    MARK(0x86); RESULTS[6] = c;
    MARK(7); c = 0;
    for (i = 0; i < 12; i++) {
        sort_slots((u8)(i % N_MEMBERS));
        c = fold(c, (u16)(u8)party[i % N_MEMBERS].mage[(i * 7) % 30]);
        party[i % N_MEMBERS].mage[(i * 5) % 30] = (s8)((i % 7) - 3);
    }
    MARK(0x87); RESULTS[7] = c;
    MARK(8); c = 0;
    for (i = 0; i < 60; i++) c = fold(c, add_experience((u8)(i % N_MEMBERS), (u16)(1000 + i * 37)));
    for (i = 0; i < N_MEMBERS; i++) c = fold(c, (u16)party[i].exp[0]);
    MARK(0x88); RESULTS[8] = c;
    MARK(9); c = 0;
    for (i = 0; i < 200; i++) c = fold(c, (u16)step_if_open((u16)(i * 5), (u8)i));
    MARK(0x89); RESULTS[9] = c;
    MARK(10); c = 0;
    for (i = 0; i < 60; i++) c = fold(c, tick_timers((u16)(i & 31)));
    MARK(0x8A); RESULTS[10] = c;
    MARK(11); c = 0;
    for (i = 0; i < 40; i++) {
        party_cell = (u16)(i & 1 ? 490 : 491);
        c = fold(c, run_script(script, 20));
    }
    MARK(0x8B); RESULTS[11] = c;
    MARK(12); c = 0;
    for (i = 0; i < 150; i++) {
        u8 r = monster_step((u8)(i % N_MONSTERS));
        TRACE(i, (u8)(r | (monsters[i % N_MONSTERS].cell << 1)));
        c = fold(c, r);
    }
    for (i = 0; i < N_MONSTERS; i++) c = fold(c, monsters[i].cell);
    MARK(0x8C); RESULTS[12] = c;
    {                           /* the probes (probes.c): known compiler bugs, not timed */
        static const u8 cell[2] = { 0xEA, 0x01 };
        RESULTS[13] = (u16)probe_shift(2000, 3);
        RESULTS[14] = probe_promote(cell);
    }
#ifdef BAKE_HOST
    for (i = 0; i < 15; i++)
        printf("%u %04x\n", i, RESULTS[i]);
#else
    DONE();
    for (;;)
        ;
#endif
    return 0;
}
