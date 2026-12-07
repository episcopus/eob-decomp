/* rules.c: the bake-off's routines (step N5.0, docs/PLAN.md 4.5), each written from a rule of the decomp
   (src/, the address cited) in the style the native rules will use. They are a measure, not the game: the tables
   are made up, the shapes (lists, tables, switches, 8, 16 and 32-bit arithmetic) are the rules'. */
#include "rules.h"
#ifdef BAKE_TRACE
#ifdef BAKE_HOST
#include <stdio.h>
#define TRACE3(a, b, c) printf("U %02x%02x%02x\n", (u8)(a), (u8)(b), (u8)(c))
#else
static u8 *trace_p = (u8 *)0x7100;
#define TRACE3(a, b, c) (trace_p[0] = (u8)(a), trace_p[1] = (u8)(b), trace_p[2] = (u8)(c), trace_p += 3)
#endif
#endif

struct Member party[N_MEMBERS];
struct Item items[N_ITEMS];
struct ItemType item_types[N_TYPES];
struct Monster monsters[N_MONSTERS];
struct MonsterType monster_types[N_MTYPES];
struct Timer timers[N_TIMERS];
u8 maze[MAZE_CELLS * 4];
u8 wall_flags[64];
u8 class_slot_count[16];
s8 class_slots[16 * 3];
u16 party_cell;
u8 party_spell_flags;
u32 seed;

static const s8 str_hit[26] = { -5, -3, -3, -2, -2, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 4 };
static const s8 str_dmg[26] = { -4, -2, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 3, 3, 4, 5, 6, 7, 8 };
static const s16 dir_step[4] = { -32, 1, 32, -1 };

/* the baseline: a call that does nothing, whose cost is taken off the others' (the driver's loop and fold) */
u16 nop_fn(u16 x)
{
    return x;
}

/* Borland C++'s rand (the game's): a 32-bit multiply, the high word's 15 bits */
s16 brand(void)
{
    seed = seed * 0x015A4E35UL + 1;
    return (s16)((seed >> 16) & 0x7FFF);
}

/* RollDice (082C:0458): count dice of `sides`, each rand() scaled into 1..sides */
s16 roll_dice(s8 count, s8 sides, s8 bonus)
{
    s16 sum = 0;
    s8 i;
    s16 roll;

    if (sides > 0 && count > 0) {
        for (i = 0; i < count; i++) {
            roll = (s16)((s32)brand() * sides / 32767) + 1;
            if (roll > sides)
                roll -= sides;
            sum += roll;
        }
    }
    return sum + bonus;
}

static s8 hit_bonus(u8 who, u8 use_str)
{
    struct Member *m = &party[who];

    if (use_str)
        return str_hit[m->str > 25 ? 25 : m->str] + (m->str == 18 && m->str_pct > 90 ? 1 : 0);
    return m->dex > 15 ? (s8)(m->dex - 15) : 0;
}

/* RollToHit (0DE8:0007): the weapon's bonus, the stat's, a d20 against the monster's target */
u8 roll_to_hit(u8 who, u8 obj, u16 slot, u8 use_str)
{
    s8 bonus = 0;
    s16 target, roll;
    u8 type = slot ? items[slot].type : 0;

    if (type >= 1 && type <= 3)
        bonus = items[slot].value;
    bonus += hit_bonus(who, use_str);
    monsters[obj].flags |= 1;
    target = (s16)(monster_types[monsters[obj].type].hit_target - party[who].levels[0] / 2) - bonus;
    roll = roll_dice(1, 20, 0);
    if (party_spell_flags & 0x30)
        roll++;
    if (party[who].effect_flags & 0x40)
        roll++;
    if (roll > 20)
        roll = 20;
    if (roll < 1)
        roll = 1;
    return roll >= target;
}

/* RollAttackDamage (0DE8:011A): the strength bonus, the weapon's dice against small or large, its value */
s16 roll_damage(u8 who, u8 obj, u16 slot, u8 use_str)
{
    s16 total = use_str ? str_dmg[party[who].str > 25 ? 25 : party[who].str] : 0;
    struct ItemType *t;

    if (slot) {
        t = &item_types[items[slot].type & (N_TYPES - 1)];
        if (monster_types[monsters[obj].type].m0e & 1)
            total += roll_dice((s8)t->m0a, (s8)t->m0b, (s8)t->m09);
        else
            total += roll_dice((s8)t->m07, (s8)t->m08, (s8)t->m09);
        total += items[slot].value;
    } else
        total += roll_dice(1, 2, 0);
    return total < 0 ? 0 : total;
}

/* ScanListItem (0BD2:0385): along a circular list from `head`, the items of `type` (-1 any), the count-th's
   index, or the number found */
s16 scan_list(u16 head, s16 type, s16 count)
{
    u16 i = head;
    s16 n = 0;

    if (!i)
        return 0;
    do {
        if (type < 0 || items[i].type == (u8)type) {
            n++;
            if (n == count)
                return (s16)i;
        }
        i = items[i].next;
    } while (i != head && i);
    return n;
}

/* FindCarriedSlot (0D1C:00F1): the first of a member's places holding an item of `type` (and `value`, -1 any),
   searching the quiver's list too; -1 none */
s16 find_carried(u8 who, u8 type, s8 value)
{
    struct Member *m = &party[who];
    u8 p;
    u16 it;

    for (p = 0; p < N_PLACES; p++) {
        it = m->items[p];
        if (!it)
            continue;
        if (p == 16) {
            if (scan_list(it, type, 1) > 0)
                return p;
            continue;
        }
        if (items[it].type == type && (value < 0 || items[it].value == value))
            return p;
    }
    return -1;
}

static void sort_row(s8 *r)
{
    u8 i, j;
    s8 a, b, t;
    u8 swapped;

    for (i = 0; i < 5; i++) {
        swapped = 0;
        for (j = 0; j < 5 - i; j++) {
            a = r[j];
            b = r[j + 1];
            /* the ready spells first by number, then the chosen ones, then the empty */
            if ((a == 0 && b != 0) || (a < 0 && b > 0) || (a > 0 && b > 0 && a > b) || (a < 0 && b < 0 && a < b)) {
                t = r[j];
                r[j] = r[j + 1];
                r[j + 1] = t;
                swapped = 1;
            }
        }
        if (!swapped)
            break;
    }
}

/* SortSpellSlots (0EF3:000E): each row of six, of both books */
void sort_slots(u8 who)
{
    u8 row;

    for (row = 0; row < 5; row++) {
        sort_row(&party[who].mage[row * 6]);
        sort_row(&party[who].cleric[row * 6]);
    }
}

u32 threshold(u8 cls, u8 slot, u8 level)
{
    u32 t = 2000;
    u8 i;

    if (level > 11)
        return 0xFFFFFFFFUL;
    for (i = 1; i < level; i++) {
        t <<= 1;                /* braced: CMOC 0.1.100 shifts only the high word of an unbraced one (probes.c) */
    }
    return t + (u32)cls * 150 + (u32)slot * 75;
}

/* AddExperience (0DE8:0B45): the share of each class slot, a level when its threshold is passed (32 bits) */
u8 add_experience(u8 who, u16 amount)
{
    struct Member *m = &party[who];
    u8 cls = m->cls & 15;
    u8 i, ups = 0;
    u32 t;

    amount /= class_slot_count[cls];
    for (i = 0; i < 3; i++) {
        if (class_slots[cls * 3 + i] < 0)
            continue;
        m->exp[i] += amount;
        t = threshold(cls, i, (u8)(m->levels[i] + 1));
        if (t != 0xFFFFFFFFUL && m->exp[i] > t) {
            m->levels[i]++;
            m->hp = (s16)(m->hp + roll_dice(1, 8, 0));
            m->max_hp = (s16)(m->max_hp + 4);
            ups++;
        }
    }
    return ups;
}

/* StepIfOpen (0D1C:0080): the cell ahead when the side facing the mover lets it through, else -1 */
s16 step_if_open(u16 cell, u8 dir)
{
    u16 t = (u16)(cell + dir_step[dir & 3]) & (MAZE_CELLS - 1);
    u8 side = (u8)((dir + 2) & 3);
    u8 w = maze[t * 4 + side];

    if (wall_flags[w & 63] & 1)
        return (s16)t;
    return -1;
}

/* the timed effects' tick (whitepaper 3.6: 16 timers): each running one counted down by `elapsed`, its effect
   when it runs out; the sum of what fired */
u16 tick_timers(u16 elapsed)
{
    u8 i;
    u16 fired = 0;
    struct Timer *t;
    struct Member *m;

    for (i = 0; i < N_TIMERS; i++) {
        t = &timers[i];
        if (!t->kind)
            continue;
        if (t->left > elapsed) {
            t->left -= elapsed;
            continue;
        }
        m = &party[t->who % N_MEMBERS];
        switch (t->kind) {
        case 1:                         /* food */
            if (m->food)
                m->food--;
            t->left = 1080;
            break;
        case 2:                         /* poison */
            if (m->status & 2)
                m->hp = (s16)(m->hp - 1);
            t->left = 60;
            break;
        case 3:                         /* a spell's end */
            m->effect_flags &= (u16)~(1u << (t->arg & 15));
            t->kind = 0;
            break;
        case 4:                         /* a monster group's turn */
            monsters[t->arg % N_MONSTERS].pause = 0;
            t->left = (u16)(15 + (brand() & 15));
            break;
        case 5:                         /* regeneration */
            if (m->hp < m->max_hp)
                m->hp++;
            t->left = 300;
            break;
        default:
            t->kind = 0;
            break;
        }
        fired = (u16)(fired + i + 1);
    }
    return fired;
}

/* a level script's loop (whitepaper 5.6: Westwood's bytecode): opcodes with their operands; the value of the
   last condition */
u16 run_script(const u8 *pc, u8 steps)
{
    u16 acc = 0;
    u16 cell;
    u8 op;

    while (steps--) {
        op = *pc++;
        switch (op & 15) {
        case 0:                         /* end */
            return acc;
        case 1:                         /* set a wall: cell, side, type */
            cell = (u16)((pc[0] | ((u16)pc[1] << 8)) & (MAZE_CELLS - 1));
            maze[cell * 4 + (pc[2] & 3)] = pc[3];
            pc += 4;
            break;
        case 2:                         /* test a wall */
            cell = (u16)((pc[0] | ((u16)pc[1] << 8)) & (MAZE_CELLS - 1));
            acc = maze[cell * 4 + (pc[2] & 3)] == pc[3];
            pc += 4;
            break;
        case 3:                         /* the party's cell is */
            acc = party_cell == (u16)(pc[0] | ((u16)pc[1] << 8));
            pc += 2;
            break;
        case 4:                         /* a flag */
            party_spell_flags ^= pc[0];
            pc++;
            break;
        case 5:                         /* jump when false */
            if (!acc)
                pc += (s8)pc[0];
            pc++;
            break;
        case 6:                         /* damage the party */
            {
                u8 w;
                for (w = 0; w < N_MEMBERS; w++)
                    if (party[w].status & 1)
                        party[w].hp = (s16)(party[w].hp - roll_dice((s8)(pc[0] & 3), 6, 0));
            }
            pc++;
            break;
        case 7:                         /* an item at a cell: count them */
            acc = (u16)scan_list((u16)(pc[0] % N_ITEMS), -1, 0);
            pc++;
            break;
        case 8:                         /* teleport */
            party_cell = (u16)((pc[0] | ((u16)pc[1] << 8)) & (MAZE_CELLS - 1));
            pc += 2;
            break;
        case 9:                         /* random below */
            acc = (u16)(brand() % (pc[0] + 1));
            pc++;
            break;
        default:                        /* a no-op */
            break;
        }
    }
    return acc;
}

/* a monster's step (the movement of whitepaper 5.7, simplified): toward the party by the larger axis, the other
   if that side is shut, turning to face the way it went */
u8 monster_step(u8 i)
{
    struct Monster *m = &monsters[i];
    s16 dx = (s16)(party_cell & 31) - (s16)(m->cell & 31);
    s16 dy = (s16)(party_cell >> 5) - (s16)(m->cell >> 5);
    u8 d1, d2;
    s16 t;

    if (m->pause) {
        m->pause--;
        return 0;
    }
    if (dx == 0 && dy == 0)
        return 0;
    if ((dx < 0 ? -dx : dx) >= (dy < 0 ? -dy : dy)) {
        d1 = dx > 0 ? 1 : 3;
        d2 = dy > 0 ? 2 : 0;
    } else {
        d1 = dy > 0 ? 2 : 0;
        d2 = dx > 0 ? 1 : 3;
    }
    t = step_if_open(m->cell, d1);
    if (t < 0) {
        t = step_if_open(m->cell, d2);
        d1 = d2;
    }
    if (t < 0) {
        m->pause = (u8)(monster_types[m->type & 7].speed & 3);
        return 0;
    }
    m->cell = (u16)t;
    m->dir = d1;
    return 1;
}
