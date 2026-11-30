/* flight.c: things in flight (step N5e, bank 6): the ten records of gProjectiles (ds:DD2C, struct Projectile) and what
   moves them (whitepaper 5.4.5, 5.7.5). A thrown or shot item: AddDDEffect (0BD2:07DE) puts it in its cell's list
   with the tag `quarter | 4`; effect 1 of the clock (MoveDDEffects 1414:0285, every 4 ticks) moves each record half a
   cell (gNextPosByDir), through a wall's side only when it lets it (StepDDEffect 1414:003E), and tests the quarter
   entered (TestDDEffect 1414:0172): the monsters there are attacked (TryRecordAttack 0DE8:02D4), the party's cell
   hit (RunRecordAttack 0DE8:01FF, a monster's missile); a hit, a wall or the end of its range puts the item down
   (ClearDDEffect 1414:020F). UpdateDDEffects (1414:0D63) tests every record where it is: after the monsters' turns
   and the party's step. The hands' uses: UseCarriedItem (0DE8:0537, a dagger or a dart thrown, the hand refilled from
   the belt: MoveCarriedItem 0DE8:0474) and UseItemByKind (0DE8:05BB, a bow's arrow or a sling's rock found and shot).
   Not here: a spell's record (state 2, its callback, N5f); sounds (N8). The cells' scripts (step N6) and the walls'
   handlers (N6d) a flight raises run. */
#include "rules.h"

struct Flight r_flights[10];

#define IT(type, off) (r_ctype(type)[off])

/* IsKind2Or3 (0DE8:01D7) */
static u8 kind23(s8 type)
{
    u8 k;

    k = IT(type, 14) & 0x7F;
    return (u8)(k == 2 || k == 3);
}

/* AddDDEffect (0BD2:07DE): a free record (0 none) for `item` from `cell`, at quarter `kind`, heading `page` */
u8 r_add_flight(s8 who, s16 item, s16 cell, s8 kind, s8 page, s8 type)
{
    struct Flight *rec;
    u8 i;

    for (i = 0; i < 10; i++) {
        if (r_flights[i].active == 0) {
            break;
        }
    }
    if (i == 10) {
        return 0;
    }
    rec = &r_flights[i];
    r_insert_list(&r_heads[(u16)cell & 1023], cell, item, (s8)(kind | 4));
    rec->active = 1;
    rec->m0C = 0;
    rec->dir = page;
    rec->m0D = 12;
    rec->cell = cell;
    rec->m06 = kind;
    rec->item = item;
    rec->m0A = type;
    rec->m0B = who;
    rec->m02 = 1;
    rec->fn = 0;
    r_play(type != 7 ? 0x0B : 0x1A);
    r_post();
    return 1;
}

/* RunRecordAttack (0DE8:01FF): a missile in the party's cell hits the member at its quarter (or, with a fifth or
   sixth member, on a 1d2 the one behind) */
static u8 hit_party(struct Flight *rec)
{
    s16 slot, damage;
    s8 base, hit;

    slot = rec->item;
    base = g_view_rel[(*K_DIR & 3) * 4 + (G->items[slot].cellPos & 3)];
    damage = kind23(rec->m0A) ? r_attack_damage(-1, -1, slot, rec->m0A, 0) : 1;
    if ((r_member_is(5, 1) || r_member_is(6, 1)) && r_roll(1, 2, -1)) {
        hit = (s8)(base + 2);
    } else {
        hit = base;
    }
    if (r_member_is(hit, 1)) {
        r_damage((u8)hit, damage);
        return 1;
    }
    return 0;
}

/* TryRecordAttack (0DE8:02D4): the thrower's to-hit (none for a monster's), the damage, the monster hurt */
static u8 hit_monster(struct Flight *rec, u8 idx)
{
    s16 damage;

    if (rec->m0B != -1 && !r_roll_to_hit((u8)rec->m0B, idx, rec->item, 0)) {
        return 0;
    }
    damage = kind23(rec->m0A) ? r_attack_damage(rec->m0B, (s8)idx, rec->item, rec->m0A, 0) : 1;
    r_damage_monster(idx, damage);
    return 1;
}

/* TestDDEffect (1414:0172): nothing while still in the cell it left; a monster at the quarter or in the centre of a
   cell with monsters attacked, else the party's cell hit */
static u8 test_flight(struct Flight *rec, s16 index, s8 sel)
{
    u8 i;
    struct Monster *obj;

    if (rec->m02 != 0) {
        return 0;
    }
    if (rec->active == 2) {
        return r_spell_hit(rec);                /* its spell's ddFn (step N5f) */
    }
    if (r_count(index) != 0) {
        for (i = 0; i < 30; i++) {
            obj = &r_mons[i];
            if (obj->cell == index && (obj->cellPos == sel || obj->cellPos == 4)) {
                if (hit_monster(rec, i)) {
                    return 1;
                }
            }
        }
        return 0;
    }
    if (index == r_party_cell) {
        return hit_party(rec);
    }
    return 0;
}

/* ClearDDEffect (1414:020F): an item put down where it is (its tag less the flying bit; the cell's script, mode 4,
   step N6) and the record freed */
static void clear_flight(struct Flight *rec)
{
    if (rec->active == 1) {
        G->items[rec->item].cellPos &= 3;
        r_script(rec->cell, 4);
        r_play_def(0x12);
        r_post();
    }
    rec->active = 0;
    rec->m0D = 0;
    rec->dir = 0;
    rec->cell = 0;
    rec->m0B = 0;
    rec->m0A = 0;
    rec->item = 0;
}

/* StepDDEffect (1414:003E): the side of the target cell facing back lets an item through with flag bit 0, while it
   is still in its launch cell, or with bit 1 when it is small (its picture 0Fh or more); a spell with bit 0 or inside
   its cell. Refused: the wall's handler (DispatchWallHandler, wall.c: gWallTrigger 10h an item, 1 a spell) */
static u8 step_flight(struct Flight *rec, s16 target, s8 sel)
{
    s8 bits;
    s16 item;
    u8 small;

    bits = (s8)K_FLAGS[K_MAZE[(u16)target * 4 + ((rec->dir ^ 2) & 3)]];
    if (rec->active == 1) {
        item = rec->item;
        small = (u8)(g_cicon_pic[(u8)G->items[item].icon] >= 0x0F);
        if ((bits & 1) || rec->m02 != 0 || ((bits & 2) && small)) {
            r_remove_list(&r_heads[(u16)rec->cell & 1023], 0, item);
            r_insert_list(&r_heads[(u16)target & 1023], target, item, (s8)(sel | 4));
            rec->cell = target;
            rec->m06 = sel;
            rec->m0D--;
            return 1;
        }
        r_wtrig = 0x10;
    } else {
        if ((bits & 1) || rec->cell == target) {
            rec->cell = target;
            rec->m06 = sel;
            if (rec->m0D != 0xFF) {
                rec->m0D--;
            }
            return 1;
        }
        r_wtrig = 1;
    }
    r_wall(target, (u8)rec->dir);               /* (step N6d) the wall's handler: DispatchWallHandler */
    return 0;
}

/* MoveDDEffects (1414:0285, effect 1): each record half a cell on; a record with no steps left, stopped or that hit
   something ends; the view drawn again */
void r_move_flights(void)
{
    struct Flight *rec;
    s16 value;
    s8 sel;
    u8 i, high, clear_it, any;

    any = 0;
    for (i = 0; i < 10; i++) {
        rec = &r_flights[i];
        if (rec->active == 0) {
            continue;
        }
        any = 1;
        clear_it = (u8)(rec->m0D == 0);
        sel = (s8)g_next_pos[(rec->dir & 3) * 4 + (rec->m06 & 3)];
        high = (u8)(sel & 0x80);
        if (high) {
            sel &= 3;
            value = r_step_cell(rec->cell, (u8)rec->dir);
            rec->m02 = 0;
        } else {
            value = rec->cell;
        }
        if (step_flight(rec, value, sel)) {
            if (high) {
                r_script(value, 0x10);          /* (step N6) a cell entered: its script */
            }
            if (test_flight(rec, value, sel)) {
                clear_it = 1;
            }
        } else {
            if (rec->m0C & 0x20) {              /* a spell's that bursts at the wall (step N5f) */
                if (!test_flight(rec, rec->cell, rec->m06)) {
                    r_spell_burst(rec);         /* AnimateEffect */
                }
            }
            clear_it = 1;
        }
        if (clear_it) {
            clear_flight(rec);
        }
        *K_VIEWDIRTY = 1;
    }
    if (any) {
        r_post();
    }
}

/* UpdateDDEffects (1414:0D63) */
void r_update_flights(void)
{
    struct Flight *rec;
    u8 i;

    for (i = 0; i < 10; i++) {
        rec = &r_flights[i];
        if (rec->active != 0 && test_flight(rec, rec->cell, rec->m06)) {
            clear_flight(rec);
        }
    }
}

/* MoveCarriedItem (0DE8:0474): the hand refilled from the belt (places 24 to 22), the first item there not of
   `type` (-1: any); with `flag`, from the quiver */
static void refill(u8 who, u8 slot, s8 type, u8 flag)
{
    s8 i;
    s16 item;
    struct CharRec *rec;

    rec = &G->chars[who];
    if (flag != 0 && rec->items[16] != 0) {
        rec->items[slot] = r_remove_list(&rec->items[16], 0, -1);
        return;
    }
    for (i = 24; i >= 22; i--) {
        item = rec->items[(u8)i];
        if (item != 0 && (G->items[item].type != type || type == -1)) {
            rec->items[slot] = item;
            rec->items[(u8)i] = 0;
            break;
        }
    }
}

/* the member's quarter of the party's cell (gViewToCellPos; members 4 and 5 at 2's and 3's) */
static s8 quarter(u8 who)
{
    u8 idx;

    idx = who > 3 ? (u8)(who - 2) : who;
    return g_view_to_cell[(*K_DIR & 3) * 4 + idx];
}

/* UseCarriedItem (0DE8:0537): the hand's item thrown, the hand refilled */
s16 r_throw_item(u8 who, u8 slot, s16 field)
{
    if (r_add_flight((s8)who, field, r_party_cell, quarter(who), (s8)(*K_DIR & 3), G->items[field].type)) {
        r_play(0x0B);
        G->chars[who].items[slot] = 0;
        refill(who, slot, -1, 0);
        *K_VIEWDIRTY = 1;
    }
    return 0;
}

/* UseItemByKind (0DE8:05BB): a launcher's ammunition (gLauncherAmmoType by its type less 7): arrows from the hands,
   then the quiver; another kind from any place; shot with the launcher's type (its dice); -4 none */
s16 r_shoot_item(u8 who, s16 field)
{
    s8 type, kind;
    s16 item;
    u8 i;
    struct CharRec *rec;

    rec = &G->chars[who];
    type = G->items[field].type;
    kind = g_ammo[(u8)(type - 7) & 7];
    item = 0;
    if (kind == 0x10) {
        item = rec->items[0];
        if (item == 0 || G->items[item].type != 0x10) {
            item = 0;
        } else {
            rec->items[0] = 0;
        }
        if (item == 0) {
            item = rec->items[1];
            if (item == 0 || G->items[item].type != 0x10) {
                item = 0;
            } else {
                rec->items[1] = 0;
            }
        }
        if (item == 0 && rec->items[16] != 0) {
            item = r_remove_list(&rec->items[16], 0, -1);
        }
    } else {
        for (i = 0; i < 27; i++) {
            if (G->items[rec->items[i]].type == kind) {
                item = rec->items[i];
                rec->items[i] = 0;
                if (i < 2) {
                    r_redraw(who);
                }
                break;
            }
        }
    }
    if (item != 0) {
        if (r_add_flight((s8)who, item, r_party_cell, quarter(who), (s8)(*K_DIR & 3), type)) {
            r_play(type == 7 ? 0x1A : 0x0B);
            *K_VIEWDIRTY = 1;
        }
        return 0;
    }
    return -4;
}

/* the drider's throw (TryMonsterRangedAttack's type 15): an item made from template 3Ch, thrown from its cell and
   quarter; freed when no record is free */
void r_monster_throw(struct Monster *obj)
{
    s16 item;

    item = r_copy_item(0x3C);
    if (item != 0) {
        if (r_add_flight(-1, item, obj->cell, obj->cellPos, obj->orient, G->items[item].type) == 0) {
            G->items[item].key = -1;
        }
    }
}
