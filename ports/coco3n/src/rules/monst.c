/* monst.c: the monsters (step N5d, bank 4): src/E08E6.C, the 30 records of the current level (gMonsters, ds:8A82;
   here the level's tables, K_MONS, where the kernel draws them from) and their turns. Effects 2 to 5 of the clock run
   UpdateMonsters (08E6:0CC8) for the update groups 0 to 3 at the periods the level file gives; effect 15 moves their
   draw offsets (RandomiseMonsterOffsets 1414:0CE7). A monster notices the party (AlertMonsterToParty), hunts it
   (UpdateHuntingMonster: a ranged attack, a melee swing, a step toward the party), walks, follows a wall, stands,
   sleeps or waits by its mode (whitepaper 5.6). Its swing on the party (ResolveMonsterMelee) hits a member through
   RollMonsterToHit, DamageCharacter, ApplyStatusEffect and ReportLostItem. The PC counts the monsters of a cell in
   its maze (gMaze +4, bits 0 to 2; MoveMonsterToCell keeps it); here the count is taken from the records
   (r_count), which level D checks is the PC's count on every cell. The kernel draws them, and refuses the party a
   cell that holds one, from the view's records the rules write in the level's tables (r_mpost, L_MONS). Not here yet: the ranged attacks' spells and
   missiles (StartCellEffect, AddDDEffect: N5e and N5f; the monster's turn is spent as on the PC), the party's blows
   and a monster's death (N5e), the level's timer and the scripts' monsters (N6), sounds (N8). */
#include "rules.h"

/* the unit's data (ds:31F2 to ds:337A), and gDirCellOffset (ds:1790), gNearSideByDir (ds:1991), gDirectionFromMask
   (ds:7FBC, the direction helper's) */
static const s8 front_left[4] = {0, 1, 3, 2};
static const s8 pos_search[8] = {0, 1, 2, 3, 0, 2, 1, 3};
static const s8 dir_right[8] = {7, -6, 5, -4, 3, -2, 1, 0};
static const s8 dir_left[8] = {-7, 6, -5, 4, -3, 2, -1, 0};
static const s8 seq_modes[9] = {0, 0, 0, 0, 0, 2, 2, 5, 6};
static const s8 boss_modes[3] = {2, 10, 11};
/* gTurnForMode5To6 (ds:3234) and gTurnForMode1To3 (ds:3237) as one: modes 1 to 3 read the second at 1 to 3, modes 5
   and 6 the first at 5 and 6, past its three bytes, so in the second's (-1 and 1) */
static const s8 turns[7] = {98, 98, 31, 98, 2, -1, 1};
static const s8 front_pos[16] = {1, 1, 0, 0, 0, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0};
static const s8 attack_side[16] = {2, 3, 0, 1, 1, 2, 3, 0, 0, 1, 2, 3, 3, 0, 1, 2};
static const s8 attack_order[48] = {
    1, 0, 3, 2, 5, 4, 0, 1, 2, 3, 4, 5, 5, 3, 1, 4, 2, 0, 1, 3, 5, 0, 2, 4, 4, 5, 2, 3, 0, 1, 5, 4,
    3, 2, 1, 0, 0, 2, 4, 1, 3, 5, 4, 2, 0, 5, 3, 1
};
static const s8 right_side[16] = {0, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0};
static const s8 dir_off[4] = {-32, 1, 32, -1};
const s8 g_mpos[8] = {2, 3, 0, 2, 0, 1, 1, 3};   /* gNearPosPair (ds:32BB): the two near quarters by the facing */
static const s8 near_side[4] = {2, 3, 0, 1};

static u8 search_left;                          /* gDirSearchLeftFirst */
struct Monster r_mons[30];                      /* gMonsters */
s16 r_party_cell;                               /* gPartyCell as the monsters see it (MoveParty's first alerts) */

/* the type's byte at `off` (gMonsterTypes, 27 bytes a row: gdata.c) */
#define MT(obj, off) (g_mtypes[(u8)(obj)->typeIndex][off])

/* StepCell (0D1C:00DA) */
s16 r_step_cell(s16 cell, u8 dir)
{
    return (cell + dir_off[dir & 3]) & 0x3FF;
}

/* the cell's side's flags (gWallTypeFlags of the maze's byte; the PC's maze is 9 bytes a cell, its walls first) */
static s8 wall_flags(s16 cell, u8 side)
{
    return (s8)K_FLAGS[K_MAZE[(u16)cell * 4 + side]];
}

/* the number of monsters in the cell (gMaze +4, bits 0 to 2) */
u8 r_count(s16 cell)
{
    u8 i, n;

    n = 0;
    for (i = 0; i < 30; i++) {
        if (K_MONS[i].cell == cell) {
            n++;
        }
    }
    return n & 7;
}

/* IsCellInView (0D1C:0006): the cell one of the view's first 15 (gViewCellIds: the kernel's), the view to be drawn
   again then */
u8 r_in_view(s16 cell)
{
    u8 i;

    for (i = 0; i < 15; i++) {
        if (r_view_cell(i) == cell) {
            *K_VIEWDIRTY = 1;
            return 1;
        }
    }
    return 0;
}

/* Distance (17A6:0F61): the larger of the two deltas plus half the smaller, the bytes as the assembly has them */
u8 r_distance(s16 a, s16 b)
{
    s8 dx, dy, t;

    dy = (s8)(((u16)b << 3 >> 8) - ((u16)a << 3 >> 8));
    if (dy < 0) {
        dy = (s8)-dy;
    }
    dx = (s8)((b & 0x1F) - (a & 0x1F));
    if (dx < 0) {
        dx = (s8)-dx;
    }
    if (!(dx < dy)) {
        t = dx;
        dx = dy;
        dy = t;
    }
    return (u8)(((u8)dx >> 1) + (u8)dy);
}

/* DirectionFromPoints (17A6:0314): the direction 0 to 7 from cell `p` to cell `c` (0FFh: the same cell), from the
   mask of four comparisons through gDirectionFromMask */
u8 r_direction(s16 p, s16 c)
{
    s16 dy, dx, ady, adx;
    u8 m;

    dy = (s16)((p >> 5) - (c >> 5));
    dx = (s16)((c & 0x1F) - (p & 0x1F));
    ady = dy < 0 ? -dy : dy;
    adx = dx < 0 ? -dx : dx;
    m = 0;
    if (!(dy * 2 < adx)) {
        m |= 8;
    }
    if (!(-dy * 2 < adx)) {
        m |= 4;
    }
    if (!(dx * 2 < ady)) {
        m |= 2;
    }
    if (!(-dx * 2 < ady)) {
        m |= 1;
    }
    return g_dir_mask[m];
}

/* (step N5f) MakeMonsterFlee (08E6:000B): not in modes 7, 8 or 10: hunting, facing away from the party, fleeing */
void r_make_flee(struct Monster *obj)
{
    if (obj->mode == 7 || obj->mode == 8 || obj->mode == 10) {
        return;
    }
    obj->mode = 0;
    obj->orient = (s8)((r_direction(obj->cell, r_party_cell) ^ 4) >> 1);
    obj->flags |= 8;
}

/* AlertMode8Monsters (08E6:0055): the sleeping group woken to hunt the party; the last one woken, of type 7 or 12,
   sets game flag 18 or 27. Both callers have found a sleeping one first */
static void alert_sleepers(void)
{
    struct Monster *obj, *last;
    u8 i;

    last = K_MONS;
    for (i = 0; i < 30; i++) {
        obj = &K_MONS[i];
        if (obj->mode == 8) {
            obj->mode = 0;
            obj->targetCell = r_party_cell;
            last = obj;
        }
    }
    if (last->typeIndex == 7) {
        G->hdr.gameFlags |= 0x40000UL;
    }
    if (last->typeIndex == 12) {
        G->hdr.gameFlags |= 0x8000000UL;
    }
}

/* AlertMonsterToParty (08E6:00C3): a monster under 4 away hunts the party unless it is behind it (the three
   directions at its back) and 2 or more away; not in modes 7 to 10, nor dead */
static void alert(struct Monster *obj)
{
    s16 first, dir;

    if (obj->mode == 7 || obj->mode == 8 || obj->mode == 9 || obj->mode == 10 || obj->hp <= 0) {
        return;
    }
    first = r_distance(obj->cell, r_party_cell);
    if (first >= 4) {
        return;
    }
    dir = (s16)r_direction(obj->cell, r_party_cell) - obj->orient * 2 - 3;
    if (dir < 0) {
        dir += 8;
    }
    if (dir <= 2 && first >= 2) {
        return;
    }
    obj->mode = 0;
    obj->targetCell = r_party_cell;
}

/* AlertNearbyMonsters (08E6:0150) */
void r_alert_all(void)
{
    u8 i;

    for (i = 0; i < 30; i++) {
        alert(&K_MONS[i]);
    }
}

/* BuildCellPosMask (08E6:017E): the quarters taken in the cell, -2 full, -1 a large monster there; a monster in
   the centre moved to its front left quarter first */
static s8 pos_mask(s16 id)
{
    u8 count, i;
    s8 bits;
    struct Monster *obj;

    count = r_count(id);
    if (count == 4) {
        return -2;
    }
    bits = 0;
    for (i = 0; i < 30; i++) {
        obj = &K_MONS[i];
        if (obj->cell == id) {
            if (MT(obj, 0x15) != 0) {
                return -1;
            }
            if (obj->cellPos == 4) {
                obj->cellPos = front_left[obj->orient & 3];
            }
            bits |= (s8)(1 << obj->cellPos);
            if (--count == 0) {
                break;
            }
        }
    }
    return bits;
}

/* FindFreeCellPos (08E6:0218): a free quarter, searched by the facing's row (the facing XOR the row's byte) */
static s8 free_pos(struct Monster *obj, s16 id)
{
    s8 bits, bit;
    u8 i;
    const s8 *row;

    if (MT(obj, 0x15) != 0) {
        return -1;
    }
    bits = pos_mask(id);
    if (bits < 0) {
        return -1;
    }
    row = pos_search + (obj->orient & 1) * 4;
    for (i = 0; i < 4; i++) {
        bit = (s8)(obj->orient ^ row[i]);
        if (!(bits & (1 << bit))) {
            return bit;
        }
    }
    return -1;
}

/* MoveMonsterToCell (08E6:0297): its cell (-1: kept; the counts follow the records here) and facing (-1: kept),
   the cells told to IsCellInView */
void r_move_to(struct Monster *obj, s16 id, s8 orient)
{
    if (id != -1) {
        r_in_view(obj->cell);
        obj->cell = id;
    }
    if (orient != -1) {
        obj->orient = orient;
        id = obj->cell;
    }
    r_in_view(id);
}

/* TryMoveMonster (08E6:0309): into cell `id` facing `orient`, or only turned (`id` its own cell or -1). Refused: a
   side facing back with no monster's way (flag bit 2), the party's cell, a full cell. The type's sound: N8 */
static u8 try_move(struct Monster *obj, s16 id, s8 orient)
{
    s8 frame;
    s16 old;

    old = obj->cell;
    if (obj->cell != id && id != -1) {
        if (orient == -1) {
            orient = obj->orient;
        }
        if ((wall_flags(id, (u8)(orient ^ 2)) & 4) == 0) {
            return 0;
        }
        if (id == r_party_cell) {
            return 0;
        }
        if (r_count(id) != 0 && id != 0) {
            frame = free_pos(obj, id);
            if (frame == -1) {
                return 0;
            }
            obj->cellPos = frame;
        }
        r_move_to(obj, id, orient);
        orient = -1;
    }
    if (orient != -1) {
        obj->orient = orient;
    }
    r_in_view(old);
    return 1;
}

/* ChasePartyIfAttacked (08E6:03FE) */
static void chase_if_attacked(struct Monster *obj)
{
    if ((obj->flags & 1) && obj->mode != 10) {
        if (obj->mode == 8) {
            alert_sleepers();
        } else {
            obj->mode = 0;
            obj->targetCell = r_party_cell;
        }
    }
}

/* StepMonsterToward (08E6:0430): next to the party (one step in a straight direction) it turns a quarter toward
   it; else the eight headings from the one toward the target (away while fleeing), the first a step can take.
   QUIRK 08E6:04E5: facing the party already, it turns to its facing times two, mod 4. QUIRK: the direction helper's
   "none" is 0FFh, never -1, so a monster on its target searches with 0FFh */
static void step_toward(struct Monster *obj, s16 value)
{
    s16 target, handle, id;
    s8 i;
    u8 diff, dir;
    const s8 *table;

    if (obj->state > 6) {
        obj->state = 0;
        search_left ^= 1;
    }
    table = search_left != 0 ? dir_left : dir_right;
    dir = (u8)(obj->orient * 2);
    id = obj->cell;
    target = r_direction(id, value);
    if (obj->flags & 8) {
        target ^= 4;
    }
    diff = (u8)((target - dir) & 7);
    if (!(target & 1) && id + dir_off[(target >> 1) & 3] == r_party_cell) {
        if (diff != 0 && diff < 5) {
            dir = (u8)(obj->orient + 1);
        } else if (diff != 0) {
            dir = (u8)(obj->orient - 1);
        }
        dir &= 3;
        try_move(obj, -1, (s8)dir);
        return;
    }
    if (diff != 0) {
        if (target & 1) {
            if (diff < 5) {
                dir++;
            } else {
                dir--;
            }
        } else {
            if (diff < 5) {
                dir += 2;
            } else {
                dir -= 2;
            }
        }
        dir &= 7;
    }
    for (i = 7; i > -1; i--) {
        dir = (u8)((dir + table[i]) & 7);
        handle = (dir & 1) ? 0 : r_step_cell(id, (u8)(dir >> 1));
        if (handle != 0 && try_move(obj, handle, (s8)(dir >> 1)) != 0) {
            return;
        }
    }
}

/* RepickMonsterCellPos (08E6:058A): alone in its cell the centre, else a free quarter */
static void repick_pos(struct Monster *obj)
{
    s8 id;

    if (r_count(obj->cell) == 1) {
        obj->cellPos = 4;
    } else {
        id = free_pos(obj, obj->cell);
        if (id < 0) {
            return;
        }
        obj->cellPos = id;
    }
    r_in_view(obj->cell);
}

/* IsMonsterAtFront (08E6:103D) */
static u8 at_front(struct Monster *obj)
{
    if (obj->cellPos == 4) {
        return 1;
    }
    return (u8)front_pos[(obj->orient & 3) * 4 + (obj->cellPos & 3)];
}

/* RollMonsterToHit (08E6:106B): 1d20 (a 20 always hits; else Protection from Evil, effect bit 9, costs 2, Prayer,
   the party's spell bit 5, costs 1) against the type's to-hit less the member's armour class */
static u8 roll_to_hit(struct Monster *obj, u8 who)
{
    s16 roll, need;

    roll = r_roll(1, 20, 0);
    if (roll != 20) {
        if (G->chars[who].effectFlags & 0x200) {
            roll -= 2;
        }
        if ((u8)G->hdr.spellFlags & 0x20) {
            roll--;
        }
    }
    need = (s16)((s8)MT(obj, 1) - G->chars[who].armorClass);
    return (u8)(roll >= need || roll == 20);
}

/* TickBandageCountdown (0EF3:18A2): Stoneskin's count (CharRec +E0) down by one, 1 while it held */
static u8 stoneskin(struct CharRec *rec)
{
    if (rec->mE0 != 0) {
        if (--rec->mE0 == 0) {
            rec->mE0 = 0;
        }
        return 1;
    }
    return 0;
}

static const char s_poisoned[] = "poisoned";
static const char s_paralyzed[] = "paralyzed";

/* ResolveMonsterMelee (08E6:10F3): the side of the party it faces, the half by its quarter (the centre rolls), the
   first member of that half alive above -10 (an invisible one only on a 1d20 below 5); each of the type's attacks
   rolled, its dice added on a hit (Stoneskin throws the total away); then the lost item, the damage, poison and
   paralysis by the type's flags */
static void resolve_melee(struct Monster *obj)
{
    s16 total;
    s8 roll;
    u8 i, end, who, attacks, k;
    struct CharRec *member;

    who = (u8)(attack_side[(*K_DIR & 3) * 4 + (obj->orient & 3)] * 12);
    if (obj->cellPos != 4) {
        roll = right_side[(obj->orient & 3) * 4 + (obj->cellPos & 3)];
    } else {
        roll = (s8)r_roll(1, 2, -1);
    }
    if (roll != 0) {
        who += 6;
    }
    end = (u8)(who + 6);
    member = 0;
    for (i = who; i < end; i++) {
        member = &G->chars[(u8)attack_order[i]];
        if ((member->status & 1) && member->hp > -10) {
            if ((member->effectFlags & 4) == 0 || r_roll(1, 20, 0) < 5) {
                who = (u8)attack_order[i];
                break;
            }
        }
    }
    if (i == end) {
        return;
    }
    total = 0;
    attacks = MT(obj, 3);
    for (i = 0; i < attacks; i++) {
        if (!roll_to_hit(obj, who)) {
            continue;
        }
        k = (u8)(4 + 3 * i);
        total += r_roll((s8)MT(obj, k), (s8)MT(obj, k + 1), (s8)MT(obj, k + 2));
        if (stoneskin(member) != 0) {
            total = 0;
        }
    }
    if (total <= 0) {
        return;
    }
    if (MT(obj, 0x0E) & 0x80) {
        r_lost_item(who);
    }
    r_damage(who, total);
    if (MT(obj, 0x0E) & 0x10) {
        r_status_effect(who, 2, s_poisoned, 0, 1, 8, 1);
        G->chars[who].effectFlags &= ~0x80L;
    }
    if (MT(obj, 0x0E) & 0x20) {
        r_status_effect(who, 4, s_paralyzed, 2, 5, 9, 1);
    }
}

/* the swing's frames: the attack frame drawn, the next 8 ticks later (DrawViewFrame with gFrameWaitTicks, ticks of
   the PIT's that always run: 26 frames), the game's clock stopped meanwhile (gTimerEnableFlags bit 1) */
#define SWING_FRAMES 26

/* TryMonsterMelee (08E6:05EA): the cell ahead (-1: worked out) the party's: in the front half of its cell it swings
   every other update (its frames drawn when it is in view), else it takes another quarter. 0: not the party's */
static u8 try_melee(struct Monster *obj, s16 handle)
{
    u8 found;

    if (handle == -1) {
        handle = r_step_cell(obj->cell, (u8)obj->orient);
    }
    if (handle != r_party_cell) {
        return 0;
    }
    if (at_front(obj) != 0) {
        obj->flags ^= 4;
        if (obj->flags & 4) {
            found = r_in_view(obj->cell);
            if (found != 0) {
                obj->attackFrame = 0xFE;
                r_mpost();
                k_view(0);
                obj->attackFrame = 0xFF;
                r_mpost();
                k_view(SWING_FRAMES);
            }
            resolve_melee(obj);
            if (found != 0) {
                obj->attackFrame = 0;
                obj->animPhase ^= 1;
                *K_VIEWDIRTY = 1;
                k_wait(SWING_FRAMES);
                *K_CLK |= 2;
            }
        }
    } else {
        repick_pos(obj);
    }
    return 1;
}

static const char s_wounds[] = " is hit by a cause serious wounds spell!\r";
static const char s_blast[] = "The party is hit with a psychic mind blast!\r";

/* TryMonsterRangedAttack (08E6:0765): a type with the R flag, actions left and no delay (5 updates after the last),
   the party at most 3 away straight ahead, each cell between open (flag bits 0 or 1) and empty: its action by type,
   then the view drawn (DrawViewFrame), an action spent and the delay. The spells and missiles the actions start
   (types 4, 14, 15, 16, and 21's three spells) are N5e's and N5f's: the turn is spent, nothing flies yet */
static u8 try_ranged(struct Monster *obj)
{
    s16 value;
    s8 roll;
    u8 orient, i;

    if ((MT(obj, 0x0E) & 0x40) == 0 || obj->actionsLeft == 0) {
        return 0;
    }
    if (obj->actionDelay != 0) {
        obj->actionDelay--;
        return 0;
    }
    if (r_distance(obj->cell, r_party_cell) > 3) {
        return 0;
    }
    if (r_direction(obj->cell, r_party_cell) != (u8)(obj->orient * 2)) {
        return 0;
    }
    orient = (u8)obj->orient;
    value = r_step_cell(obj->cell, orient);
    while (value != r_party_cell) {
        if ((wall_flags(value, (u8)(orient ^ 2)) & 3) == 0 || r_count(value) != 0) {
            return 0;
        }
        value = r_step_cell(value, orient);
    }
    switch (obj->typeIndex) {
    case 21:
        roll = (s8)r_roll(1, 4, -1);
        if (roll < 3) {
            r_monster_spell(obj, boss_modes[roll]);
        } else {
            for (i = 0; i < 6; i++) {
                if (r_member_is((s8)i, 3)) {
                    r_name_msg(i, s_wounds);
                    r_damage(i, r_roll(2, 8, 1));
                    break;
                }
            }
        }
        break;
    case 4:
        r_monster_spell(obj, 9);
        break;
    case 14:
        r_monster_spell(obj, seq_modes[(u8)obj->actionsLeft < 9 ? (u8)obj->actionsLeft : 0]);
        break;
    case 15:
        r_monster_throw(obj);
        break;
    case 17:
        k_msg(s_blast);
        for (i = 0; i < 6; i++) {
            if (r_member_is((s8)i, 3)) {
                r_status_effect(i, 4, s_paralyzed, 1, 5, 9, 1);
                r_redraw(i);
            }
        }
        break;
    case 16:
        r_monster_spell(obj, 0);
        break;
    }
    r_mpost();
    k_view(0);
    *K_VIEWDIRTY = 0;
    if (obj->actionsLeft != -1) {
        obj->actionsLeft--;
    }
    obj->actionDelay = 5;
    return 1;
}

/* UpdateHuntingMonster (08E6:0AB8) */
static void hunt(struct Monster *obj)
{
    s16 handle;

    handle = r_step_cell(obj->cell, (u8)obj->orient);
    if (try_ranged(obj) != 0) {
        return;
    }
    if (try_melee(obj, handle) != 0) {
        return;
    }
    obj->attackFrame = 0;
    step_toward(obj, obj->targetCell);
    if (MT(obj, 0x0E) & 8) {
        try_melee(obj, -1);
    }
}

/* StepMonsterOrTurn (08E6:0B34) */
static void step_or_turn(struct Monster *obj, s8 delta)
{
    if (try_move(obj, r_step_cell(obj->cell, (u8)obj->orient), -1) == 0) {
        obj->orient = (s8)((obj->orient + delta) & 3);
        try_move(obj, -1, obj->orient);
    }
}

/* StepMonsterAlongWall (08E6:0B94): along the wall on the `arg` side (-1 left, 1 right) */
static void along_wall(struct Monster *obj, s8 arg)
{
    u8 dir;
    s8 bits;
    s16 cur;

    if (obj->state >= 0) {
        if (obj->state == 0) {
            step_or_turn(obj, (s8)-arg);
        }
        dir = (u8)((obj->orient + arg) & 3);
        cur = r_step_cell(obj->cell, dir);
        bits = (s8)(wall_flags(cur, (u8)near_side[dir]) & 4);
        if (obj->state == 0) {
            if (bits == 0) {
                obj->state = -1;
            }
            return;
        }
        if (bits != 0) {
            try_move(obj, -1, (s8)dir);
            obj->state = -1;
            return;
        }
    }
    if (try_move(obj, r_step_cell(obj->cell, (u8)obj->orient), -1) == 0) {
        try_move(obj, -1, (s8)((obj->orient - arg) & 3));
        obj->state = 0;
    } else {
        obj->state = 1;
    }
}

/* UpdateMonsters (08E6:0CC8): every live monster of the group: noticing, chasing when attacked, its mode's move,
   the walk phase flipped (not standing, not mode 7); then UpdateDDEffects (the flights: N5e) */
void r_update_monsters(s8 kind)
{
    struct Monster *obj;
    u8 i;

    for (i = 0; i < 30; i++) {
        obj = &K_MONS[i];
        if (obj->updateGroup != kind || obj->hp <= 0) {
            continue;
        }
        alert(obj);
        if (obj->mode > 0) {
            chase_if_attacked(obj);
        }
        switch (obj->mode) {
        case 0:
            hunt(obj);
            break;
        case 1:
        case 2:
        case 3:
            step_or_turn(obj, turns[(u8)obj->mode + 3]);
            break;
        case 5:
        case 6:
            along_wall(obj, turns[(u8)obj->mode]);
            break;
        case 7:
        case 10:
            if (obj->timer) {
                if (--obj->timer == 0) {
                    obj->mode = 0;
                }
            }
            break;
        }
        if (obj->mode != 4 && obj->mode != 7) {
            obj->animPhase ^= 1;
        }
    }
    r_update_flights();                         /* UpdateDDEffects (step N5e) */
    r_mpost();
}

/* RandomiseMonsterOffsets (1414:0CE7, effect 15): a monster in two a new draw offset */
void r_monster_offsets(void)
{
    struct Monster *obj;
    u8 i;

    for (i = 0; i < 30; i++) {
        obj = &K_MONS[i];
        if (r_roll(1, 2, 0) == 1) {
            obj->drawOffset = (u8)(r_roll(1, 2, 0) << 4);
            obj->drawOffset += (u8)r_roll(1, 2, 0);
            r_in_view(obj->cell);
        }
    }
    r_mpost();
}

/* InitMonster (08E6:131D): a record from the level file's (cell 0: left empty); its hit points rolled, HD d8 (1d4
   for HD 0FFh) */
void r_init_monster(u8 index, s8 kind, s16 id, s8 frame, s8 orient, s8 b0, s8 m07, s8 type, s8 timer, s16 m12,
                    s16 m14)
{
    struct Monster *obj;

    obj = &K_MONS[index];
    r_zero((u8 *)obj, 28);
    if (id == 0) {
        return;
    }
    kind = (s8)(kind << 1);
    if (index & 1) {
        kind++;
    }
    obj->typeIndex = b0;
    obj->actionsLeft = (s8)g_mtypes[(u8)b0][0x18];
    obj->updateGroup = kind;
    obj->cellPos = frame;
    obj->altShapes = m07;
    obj->mode = type;
    obj->timer = timer;
    obj->orient = orient;
    if ((s8)g_mtypes[(u8)b0][2] != -1) {
        obj->hp = r_roll((s8)g_mtypes[(u8)b0][2], 8, 0);
    } else {
        obj->hp = r_roll(1, 4, 0);
    }
    obj->maxHp = obj->hp;
    obj->dropItem1 = m12;
    obj->dropItem2 = m14;
    r_move_to(obj, id, orient);
}

/* the view's records (L_MONS, 10 bytes a monster: src/kern/n1.asm monst and step read them): the type, the second
   kind, the cell (big-endian), the place, the facing, the walk phase, the attack frame, the draw offset; written
   after every change of the records */
void r_mpost(void)
{
#ifndef RULES_HOST
    u8 i;
    u8 *v;
    struct Monster *obj;

    v = (u8 *)L_MONS;
    for (i = 0; i < 30; i++, v += 10) {
        obj = &r_mons[i];
        v[0] = (u8)obj->typeIndex;
        v[1] = (u8)obj->altShapes;
        v[2] = (u8)((u16)obj->cell >> 8);
        v[3] = (u8)obj->cell;
        v[4] = (u8)obj->cellPos;
        v[5] = (u8)obj->orient;
        v[6] = (u8)obj->animPhase;
        v[7] = obj->attackFrame;
        v[8] = obj->drawOffset;
        v[9] = (obj->flags & 2) ? 0x80 : 0;     /* the flash (step N5e: n1.asm spr draws it in colour 15) */
    }
#endif
}

/* (step N5e) a monster hurt and killed. r_defer is gDeferMonsterHits (ds:F518): the area spells' (N5f), which mark the
   flashes and leave them and the deaths to FinishDeferredHits */
u8 r_defer;

/* FlashMonsterHit (08E6:0DCA): told to IsCellInView; with the view to be drawn (gViewDirty), the view drawn once with
   the monster in colour 15 (its flag 2: the view's record, r_mpost), the clock stopped meanwhile */
static void flash(struct Monster *obj)
{
    r_in_view(obj->cell);
    if (*K_VIEWDIRTY) {
        obj->flags |= 2;
        r_mpost();
        k_view(0);
        obj->flags &= ~2;
        r_mpost();
        *K_CLK |= 2;
        *K_VIEWDIRTY = 1;
    }
}

/* KillMonster (08E6:0EC3): its drops (the first on a 1d2 of 1, the second always) copied and put on its cell, at its
   quarter (the centre's: 1d4 - 1); the type's experience to the party; to cell 0 (its slot free); a sleeping group
   woken. The last monster's death (type 21: the winner's panel, then the program's end) ends the game here as a party
   wiped out does (k_end; the panel is N6's) */
void r_kill_monster(struct Monster *obj)
{
    s8 roll;
    s16 hit;

    roll = obj->cellPos;
    if (roll == 4) {
        roll = (s8)r_roll(1, 4, -1);
    }
    if (obj->dropItem1 != 0 && r_roll(1, 2, 0) == 1) {
        hit = r_copy_item(obj->dropItem1);
        r_insert_list(&r_heads[(u16)obj->cell & 1023], obj->cell, hit, roll);
    }
    if (obj->dropItem2 != 0) {
        hit = r_copy_item(obj->dropItem2);
        r_insert_list(&r_heads[(u16)obj->cell & 1023], obj->cell, hit, roll);
    }
    r_party_xp(r_type_xp(obj->typeIndex));
    r_move_to(obj, 0, -1);
    r_post();
    r_mpost();
    if (obj->typeIndex == 0x15) {
        k_end();
    }
    if (obj->mode == 8) {
        alert_sleepers();
    }
}

/* DamageMonster (08E6:0FBE): the hit points less the damage, no longer fleeing, flashed (or, deferred, marked for
   FinishDeferredHits when in view), marked attacked; dead at 0 or less */
void r_damage_monster(u8 index, s16 damage)
{
    struct Monster *obj;
    u8 id;

    obj = &r_mons[index];
    id = 0;
    obj->hp -= damage;
    obj->flags &= ~8;
    if (r_defer == 0) {
        flash(obj);
    } else {
        id = r_in_view(obj->cell);
        if (id != 0) {
            obj->flags |= 2;
        }
    }
    obj->flags |= 1;
    if (obj->hp <= 0) {
        if (r_defer == 0 || id == 0) {
            r_kill_monster(obj);
        }
    }
    r_mpost();
}

/* the ranged attacks' spells and missiles: LaunchMonsterSpell (08E6:073F, StartCellEffect: N5f) and the drider's
   throw (an item made from template 3Ch, AddDDEffect: N5e; refused, so the item is freed as when the PC's is) */

/* MoveParty's (122E:0001) monsters, once the kernel has moved the party (the pass after): the monsters alerted with
   the party in its old cell, then in its new one (UpdateDDEffects after: N5e) */
void r_party_moved(s16 old)
{
    r_party_cell = old;
    r_alert_all();
    r_party_cell = (s16)*K_CELL;
    r_alert_all();
    r_update_flights();                         /* (step N5e) */
}

/* the harness's check of the monsters (H_RUL 131, lua/n1.lua N1_MTEST; tools/nrules.py mtest): on the level entered
   at boot, the party's four first members reset (alive, 30 hit points, armour class 5, no effects or timers; the last
   two absent; no party spells), the clock at 5000, the level's
   monsters from its file, four of them put near the party (one hunting in the cell ahead facing it, one walking two
   ahead, two following walls beside and behind), then 48 updates of the groups in turn, the offsets every fourth.
   Out: the view's 15 cells (the CoCo's, which the host's run takes as given), then for each monster its cell, its
   place, facing, mode, phase and state in a word, its hit points and flags, then the four members' hit points */
u16 r_mtest(u16 *out)
{
    u8 i, k, who;
    s16 c;
    struct CharRec *rec;
    struct Monster *obj;

    for (who = 0; who < 4; who++) {
        rec = &G->chars[who];
        rec->status = 1;
        rec->hp = 30;
        rec->maxHp = 30;
        rec->armorClass = 5;
        rec->effectFlags = 0;
        rec->strength = 16;
        rec->strengthPct = 0;
        rec->mDF = 0;
        rec->mE0 = 0;
        rec->mE2 = 0;
        rec->lastDamage = 0;
        for (k = 0; k < 10; k++) {
            rec->timers[k] = 0;
            rec->mD5[k] = 0;
        }
    }
    for (who = 4; who < 6; who++) {
        G->chars[who].status = 0;
    }
    G->hdr.spellFlags = 0;
    *K_TICKS = 5000;
    r_fx_init();
    k = 0;
    for (i = 0; i < 15; i++) {
        out[k++] = (u16)r_view_cell(i);
    }
    r_party_cell = (s16)*K_CELL;
    r_mlevel((u8)G->hdr.curLevel, 0);
    c = r_party_cell;
    i = (u8)(*K_DIR & 3);
    r_init_monster(0, 0, r_step_cell(c, i), 2, (s8)((i + 2) & 3), 0, 0, 0, 0, 0, 0);
    r_init_monster(1, 0, r_step_cell(r_step_cell(c, i), i), 4, (s8)((i + 2) & 3), 0, 0, 1, 0, 0, 0);
    r_init_monster(2, 1, r_step_cell(c, (u8)(i + 1)), 4, (s8)i, 1, 1, 5, 0, 0, 0);
    r_init_monster(3, 1, r_step_cell(c, (u8)(i + 2)), 4, (s8)((i + 1) & 3), 0, 0, 6, 0, 0, 0);
    for (i = 0; i < 48; i++) {
        *K_TICKS += 7;
        r_update_monsters((s8)(i & 3));
        if ((i & 3) == 3) {
            r_monster_offsets();
        }
    }
    for (i = 0; i < 30; i++) {
        obj = &K_MONS[i];
        out[k++] = (u16)obj->cell;
        out[k++] = (u16)(((u16)(u8)obj->cellPos << 13) | ((u16)(u8)obj->orient << 11) | ((u16)(u8)obj->mode << 7)
                         | ((u16)(u8)obj->animPhase << 6) | ((u16)(u8)(obj->state + 1) & 0x3F));
        out[k++] = (u16)(((u16)(u8)obj->hp << 8) | obj->flags);
    }
    for (who = 0; who < 4; who++) {
        out[k++] = (u16)(((u16)(u8)G->chars[who].hp << 8) | G->chars[who].status);
    }
    /* (step N5e) then the party's blows: a kobold of 5 hit points ahead, in the near quarter on member 0's side;
       member 0 strikes it three times with the fixture's sword (item 356), member 3 throws its dagger (370), its
       flight moved six times; out: the kobold's hit points and flags, member 0's label and level, his first class's
       experience (low word), member 3's item's place and cell, the flights' first record's state and cell */
    c = r_step_cell(r_party_cell, (u8)(*K_DIR & 3));
    r_init_monster(5, 0, c, (s8)g_mpos[(*K_DIR & 3) * 2], (s8)((*K_DIR + 2) & 3), 0, 0, 4, 0, 0, 0);
    r_mons[5].hp = 5;
    G->chars[0].items[0] = 356;                 /* (the fixture's sword and dagger: the clicks before moved hands) */
    G->chars[3].items[0] = 370;
    G->items[370].key = 0;
    for (i = 0; i < 3; i++) {
        r_use_item(0, 0, G->chars[0].items[0]);
    }
    who = 0;
    {
        s16 it = G->chars[3].items[0];

        r_use_item(3, 0, it);
        for (i = 0; i < 6; i++) {
            *K_TICKS += 4;
            r_move_flights();
        }
        out[k++] = (u16)(((u16)(u8)r_mons[5].hp << 8) | r_mons[5].flags);
        out[k++] = (u16)(((u16)(u8)G->chars[0].lastAction[0] << 8) | (u8)G->chars[0].levels[0]);
        out[k++] = (u16)G->chars[0].experience[0];
        out[k++] = it != 0 ? (u16)(((u16)(u8)G->items[it].cellPos << 8) | (u8)G->items[it].key) : 0;
        out[k++] = (u16)(((u16)(u8)r_flights[0].active << 8) | (u8)r_flights[0].m0D);
        out[k++] = (u16)r_flights[0].cell;
        if (it != 0 && G->items[it].key > 0) {  /* (the dagger back in her hand: the screen's model has the save's
                                                   floor) */
            r_remove_list(&r_heads[(u16)G->items[it].key & 1023], 0, it);
            G->items[it].key = 0;
            G->items[it].cellPos = 0;
            G->chars[3].items[0] = it;
            r_post();
        }
    }
    for (i = 0; i < 16; i++) {                 /* (no effect runs after it: the harness's clock is stopped, but this
                                                   one jumped; the screen then stays as the test left it) */
        r_fx[i].expiry = 0xFFFFFFF0UL;
    }
    r_due = 0xFFFFFFF0UL;
    r_mpost();
    return (u16)(r_seed >> 16);
}
