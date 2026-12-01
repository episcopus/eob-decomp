/* combat.c: the party's blows and what they do (step N5e, bank 6): UseItem (0DE8:0763) for the items used by hand
   (kinds 1 to 3: a melee weapon, a thrown one, a launcher), ApplyItemAttack (0DE8:0359) with FindMeleeTarget
   (08E6:15B4), RollToHit (0DE8:0007), RollAttackDamage (0DE8:011A), IsWeaponDamageHalved (0D1C:0BEB) and
   MonsterResistsMagic (0D1C:0BAB); a monster hurt (DamageMonster 08E6:0FBE, its flash FlashMonsterHit 08E6:0DCA),
   killed (KillMonster 08E6:0EC3: its drops on the floor, the experience), the experience shared (AddPartyExperience
   0DE8:0C2B, AddExperience 0DE8:0B45) and a level gained (LevelUpSlot 0DE8:0C82, RollHitPoints 0A72:01AE). The hand's
   label (the damage, MISS, HACK, CAN'T REACH, NO AMMO) is lastAction, which the party's block shows, and its rest the
   member's timers (kinds 0 to 5, clock.c). The game's data it reads: gcombat.c (tools/nrules.py gdata). */
#include "rules.h"

s8 r_cur_member;                                /* gCurMember (ds:DCFA): the spells' member, EndInvisibility's */
static s8 hit_target;                           /* gHpMaxOrAttackTarget (ds:DCA4) */

#define IT(type, off) (r_ctype(type)[off])
#define MTC(i, off) (g_cmtypes[(u8)r_mons[i].typeIndex][off])

/* an item type's record (the spell-made types 33h to 38h: the state's gSpellItemTypes, step N5f) */
const u8 *r_ctype(s8 type)
{
    if (type >= 0x33 && type <= 0x38) {
        return G->spellItemTypes[(u8)(type - 0x33)];
    }
    return g_ctypes[(u8)type];
}

/* the item's type's use kind (+0E, its low seven bits) */
static u8 kind_of(s16 item)
{
    return IT(G->items[item].type, 14) & 0x7F;
}

/* GetStrengthToHitBonus (0A72:00CF) and GetStrengthDamageBonus (0A72:0128): by the score, or by the 18/xx
   percentile's steps (the fifth step's value is the byte after the four: the score table's first) */
static s8 str_bonus(u8 who, u8 dmg)
{
    struct CharRec *rec;
    s8 value;
    u8 i;

    rec = &G->chars[who];
    value = dmg ? g_str_dmg[(u8)rec->strength] : g_str_hit[(u8)rec->strength];
    if (rec->strengthPct != 0) {
        for (i = 0; i < 5; i++) {
            if (rec->strengthPct >= g_str_steps[i]) {   /* (ds:3430 and ds:3453: the same five steps) */
                value = dmg ? g_str_dmg_pct[i] : g_str_hit_pct[i];
            }
        }
    }
    return value;
}

/* GetHitTarget (0A72:0522): 20 less the progress of the member's first class (its combat group's rate) less the
   monster's armour class */
static s8 hit_target_of(u8 who, s8 cls_byte)
{
    s8 num, cls;

    num = (s8)(G->chars[who].levels[0] - 1);
    cls = g_combat_group[(u8)G->chars[who].classIndex];
    return (s8)(20 - num / g_levels_per_step[(u8)cls] * g_gain_per_step[(u8)cls] - cls_byte);
}

/* RollToHit (0DE8:0007): the weapon's +N (types 1 to 3 only) and strength (melee) or dexterity, against GetHitTarget;
   1d20, plus one for Bless or Prayer and one for Aid, kept in 1 to 20. The monster is marked attacked either way */
u8 r_roll_to_hit(u8 who, u8 obj, s16 slot, u8 use_strength)
{
    s16 bonus, to_hit, roll;
    s8 type;

    type = slot != 0 ? G->items[slot].type : 0;
    bonus = (type >= 1 && type <= 3) ? G->items[slot].value : 0;
    if (use_strength) {
        bonus += str_bonus(who, 0);
    } else {
        bonus += g_dex_missile[(u8)G->chars[who].dexterity];
    }
    r_mons[obj].flags |= 1;
    to_hit = hit_target_of(who, (s8)MTC(obj, 0)) - bonus;
    roll = r_roll(1, 20, 0);
    if ((u8)G->hdr.spellFlags & 0x30) {
        roll++;
    }
    if (G->chars[who].effectFlags & 0x40) {
        roll++;
    }
    roll = roll < 20 ? roll : 20;
    roll = roll > 1 ? roll : 1;
    return (u8)(roll >= to_hit);
}

/* RollAttackDamage (0DE8:011A): strength's bonus (melee, a member), the weapon's dice (the large set against a type
   with flag bit 0: none has it) and +N, or 1d2 bare-handed; never below 0 */
s16 r_attack_damage(s8 who, s8 obj, s16 slot, s8 type, u8 use_strength)
{
    s16 total;

    total = (use_strength && who != -1) ? str_bonus((u8)who, 1) : 0;
    if (slot != 0) {
        if (obj != -1 && (MTC(obj, 0x0E) & 1)) {
            total += r_roll((s8)IT(type, 10), (s8)IT(type, 11), (s8)IT(type, 9));
        } else {
            total += r_roll((s8)IT(type, 7), (s8)IT(type, 8), (s8)IT(type, 9));
        }
        total += G->items[slot].value;
    } else {
        total += r_roll(1, 2, 0);
    }
    return total < 0 ? 0 : total;
}

/* FindMeleeTarget (08E6:15B4): the monster in the cell's centre, else the first of four places in the near half
   first, the member's side first (gTargetPosOrder); -1 none */
s8 r_melee_target(u8 who, s16 cell)
{
    s8 list[6];
    u8 i;
    const s8 *row;

    for (i = 0; i < 6; i++) {
        list[i] = -1;
    }
    for (i = 0; i < 30; i++) {
        if (r_mons[i].cell == cell) {
            list[(u8)r_mons[i].cellPos] = (s8)i;
        }
    }
    if (list[4] != -1) {
        return list[4];
    }
    row = g_target_pos + (*K_DIR & 3) * 8 + (who & 1) * 4;
    for (i = 0; i < 4; i++) {
        if (list[(u8)row[i]] != -1) {
            return list[(u8)row[i]];
        }
    }
    return -1;
}

/* ApplyItemAttack (0DE8:0359): -3 for a member past the front rank; nothing in the cell ahead: a wall whose handler is
   0FFh is hacked (its two sides' bytes raised, -2), else -1; a miss -1 (a weapon made by a spell, types 34h to 38h,
   also by the monster's magic resistance); else the damage, halved for an edged weapon on a skeleton */
static s16 melee(u8 who, s16 slot)
{
    s16 row, damage;
    s8 target, type;
    u8 front, *w;

    if (who > 1) {
        return -3;
    }
    row = r_step_cell((s16)*K_CELL, (u8)(*K_DIR & 3));
    target = r_melee_target(who, row);
    if (target == -1) {
        front = (u8)((*K_DIR + 2) & 3);
        w = &K_MAZE[(u16)row * 4];
        if (g_wall_handler[w[front]] == 0xFF) {
            w[front]++;
            w[front ^ 2]++;
            *K_VIEWDIRTY = 1;
            return -2;
        }
        return -1;
    }
    if (r_roll_to_hit(who, (u8)target, slot, 1) == 0) {
        return -1;
    }
    type = G->items[slot].type;
    if (type > 0x33 && type < 0x39 && r_roll(1, 100, 0) < MTC(target, 0x1A)) {
        return -1;
    }
    hit_target = target;
    damage = r_attack_damage((s8)who, target, slot, type, 1);
    if ((MTC(target, 0x0E) & 4) && (IT(type, 5) & 4) == 0) {
        damage >>= 1;
    }
    return damage;
}

/* UseItem (0DE8:0763): a hand's item used (kind 1 a blow; 2 and 3, thrown and shot: the flights, flight.c); a hit
   heals a wielder of a draining weapon (flag 8), uses up an item with flag 10h, hurts the monster; the hand busy,
   its label the result, its rest armed (18 ticks; then 36, or 18 hasted, before it may act again) */
void r_use_item(u8 who, u8 slot, s16 field)
{
    s16 result;
    s8 type;

    type = field != 0 ? G->items[field].type : 0;
    result = 0;
    if (G->chars[who].effectFlags & 4) {
        G->chars[who].effectFlags &= ~4L;        /* EndInvisibility (0EF3:12A1) */
        r_redraw((u8)r_cur_member);
    }
    switch (IT(type, 14) & 0x7F) {
    case 1:
        result = melee(who, field);
        if (result == 0) {
            result = -1;
        }
        r_play(0x20);
        break;
    case 2:
        result = r_throw_item(who, slot, field);
        break;
    case 3:
        result = r_shoot_item(who, field);
        r_redraw(who);
        break;
    }
    if (result > 0) {
        if (G->items[field].flags & 8) {
            if (G->chars[who].hp + result >= 0x80) {
                G->chars[who].hp = 0x7F;
            } else {
                G->chars[who].hp += (s8)result;
            }
            r_redraw(who);
        }
        if (G->items[field].flags & 0x10) {
            G->chars[who].items[slot] = 0;
        }
        r_damage_monster((u8)hit_target, result);
    }
    G->chars[who].m1E ^= (s8)(1 << slot);
    G->chars[who].lastAction[slot] = (s8)result;
    r_redraw(who);
    r_now();                                    /* (the time the blow took: its flash, the member's block) */
    if (result < -2) {
        r_char_effect(who, 0x12, (s8)slot, 1);
    } else {
        r_char_effect(who, 0x12, (s8)(slot + 2), 1);
    }
}

static const char s_gained_pre[] = "\x06\x01";        /* the text's colour 1, then 0Fh again after */
static const char s_gained[] = " has gained a level of experience.\x06\x0f\r";

/* RollHitPoints (0A72:01AE, kind 0: the dice), MaxHitPoints (0A72:02B3, 1: each die's most), MinHitPoints (0A72:03A4,
   2: each die's least, at least 1) for a, b and c levels of the class's three slots: the constitution's bonus (at
   most 2 unless the first class's die is d10), shared among a multi-class member's classes. (Step N7d2b: character
   creation's too, from bank 15) */
s16 r_hp(u8 kind, u8 cls, u8 con, u8 a, u8 b, u8 c)
{
    s16 total;
    s8 bonus;

    if (kind == 0) {
        total = r_roll((s8)a, g_hit_die[0][cls], 0) + r_roll((s8)b, g_hit_die[1][cls], 0)
                + r_roll((s8)c, g_hit_die[2][cls], 0);
    } else if (kind == 1) {
        total = (s16)a * g_hit_die[0][cls] + (s16)b * g_hit_die[1][cls] + (s16)c * g_hit_die[2][cls];
    } else {
        total = (s16)a + b + c;
    }
    bonus = g_con_hp[(u8)(con - 1)];
    if (bonus > 2 && g_hit_die[0][cls] < 10) {
        bonus = 2;
    }
    total += bonus * a;
    if (b != 0 && g_hit_die[1][cls] != 0) {
        total += bonus * b;
    }
    if (c != 0 && g_hit_die[2][cls] != 0) {
        total += bonus * c;
    }
    if (g_hit_die[2][cls] != 0) {
        total /= 3;
    } else if (g_hit_die[1][cls] != 0) {
        total /= 2;
    }
    if (kind == 2 && total < 1) {
        total = 1;
    }
    return total;
}

/* LevelUpSlot (0DE8:0C82) */
static void level_up(u8 who, u8 cls, u8 slot)
{
    s16 more;

    G->chars[who].levels[slot]++;
    more = r_hp(0, cls, (u8)G->chars[who].constitution, slot == 0, slot == 1, slot == 2);
    G->chars[who].hp += (s8)more;
    G->chars[who].maxHp += (s8)more;
    r_redraw(who);
    k_msg(s_gained_pre);
    K_NAME_MSG(who, s_gained);
    r_play(0x17);
}

/* AddExperience (0DE8:0B45): the share split among the member's classes; a class whose total passes its next
   level's threshold (GetClassSlotExpThreshold 0A72:04B7) gains one level */
static void add_xp(u8 who, s16 amount)
{
    u8 cls, i;
    s8 base;
    s32 value;

    cls = (u8)G->chars[who].classIndex;
    amount /= g_class_count[cls];
    for (i = 0; i < 3; i++) {
        base = g_cclass_slots[cls * 4 + i];
        if (base == -1) {
            continue;
        }
        G->chars[who].experience[i] += amount;
        value = g_exp[g_exp_at[(u8)base] + (u8)G->chars[who].levels[i]];
        if (value != -1 && G->chars[who].experience[i] > (u32)value) {
            level_up(who, cls, i);
        }
    }
}

/* AddPartyExperience (0DE8:0C2B): shared among the members alive or unconscious */
void r_party_xp(s16 amount)
{
    u8 n, count;

    count = 0;
    for (n = 0; n < 6; n++) {
        if (r_member_is((s8)n, 3)) {
            count++;
        }
    }
    if (count == 0) {
        return;
    }
    amount /= count;
    for (n = 0; n < 6; n++) {
        if (r_member_is((s8)n, 3)) {
            add_xp(n, amount);
        }
    }
}

/* the monster's type's experience (gMonsterTypes +13h, a word) */
s16 r_type_xp(s8 type)
{
    return (s16)((u16)g_cmtypes[(u8)type][0x13] | (u16)g_cmtypes[(u8)type][0x14] << 8);
}
