/* rules.h: the compiler bake-off's corpus (step N5.0, docs/PLAN.md 4.5): types and state shaped as the native
   rules will keep them. Every width is explicit, so the host build (clang) and the 6809 builds compute the same
   values: no plain int whose width matters, no signed overflow, products and sums cast back to their width. */
#ifndef RULES_H
#define RULES_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef short s16;
#ifdef BAKE_HOST
typedef unsigned int u32;
typedef int s32;
#else
typedef unsigned long u32;
typedef long s32;
#endif

#define N_MEMBERS 6
#define N_PLACES 27
#define N_ITEMS 200
#define N_TYPES 16
#define N_MONSTERS 30
#define N_MTYPES 8
#define N_TIMERS 16
#define MAZE_CELLS 1024

/* a party member (whitepaper 5.1: the 243-byte record, the fields the rules use) */
struct Member {
    u8 status;                  /* bit 0 present, 1 poisoned, 2 paralysed */
    char name[11];
    s16 hp, max_hp;
    u8 str, str_pct, intel, wis, dex, con, cha;
    s8 ac;
    u8 race, cls, align;
    u8 levels[3];
    u32 exp[3];
    u8 food;
    u16 effect_flags;
    u16 items[N_PLACES];        /* item indices, 0 none; 16 the quiver's list head */
    s8 mage[30], cleric[30];    /* spell slots: 5 levels of 6 */
};

/* an item record (14 bytes on the PC: ITEM.DAT) */
struct Item {
    u8 name, unid_name;
    u8 flags;
    u8 icon;
    u8 type;
    s8 value;
    u16 cell;
    u8 place;
    u8 level;
    u16 next, prev;             /* the circular list a place or a cell holds */
};

/* an item type (ITEMTYPE.DAT's 16 bytes) */
struct ItemType {
    u8 slots, class_bits;
    u8 hands, kind;
    u8 m07, m08, m09, m0a, m0b; /* the dice against small and large, the bonus */
    u8 m0e;
};

struct Monster {
    u8 type;
    u8 flags;
    u16 cell;
    u8 pos, dir;
    s16 hp;
    u8 mode;
    u8 pause;
};

struct MonsterType {
    u8 hit_target;              /* m00 */
    u8 ac_class;
    u8 m0e;                     /* bit 0 large */
    u8 hd;
    u8 speed;
};

struct Timer {
    u8 kind;
    u8 who;
    u16 left;
    s16 arg;
};

extern struct Member party[N_MEMBERS];
extern struct Item items[N_ITEMS];
extern struct ItemType item_types[N_TYPES];
extern struct Monster monsters[N_MONSTERS];
extern struct MonsterType monster_types[N_MTYPES];
extern struct Timer timers[N_TIMERS];
extern u8 maze[MAZE_CELLS * 4];
extern u8 wall_flags[64];
extern u8 class_slot_count[16];
extern s8 class_slots[16 * 3];
extern u16 party_cell;
extern u8 party_spell_flags;
extern u32 seed;

u16 nop_fn(u16 x);
s16 brand(void);
s16 roll_dice(s8 count, s8 sides, s8 bonus);
u8 roll_to_hit(u8 who, u8 obj, u16 slot, u8 use_str);
s16 roll_damage(u8 who, u8 obj, u16 slot, u8 use_str);
s16 scan_list(u16 head, s16 type, s16 count);
s16 find_carried(u8 who, u8 type, s8 value);
void sort_slots(u8 who);
u8 add_experience(u8 who, u16 amount);
u32 threshold(u8 cls, u8 slot, u8 level);
s16 step_if_open(u16 cell, u8 dir);
u16 tick_timers(u16 elapsed);
u16 run_script(const u8 *pc, u8 steps);
u8 monster_step(u8 m);

#endif
