/* spellhit.c: the spells' monsters (step N5f, bank 8: block 3Dh, read from the card): the missiles' records and their
   hits (StartCellEffect 0EF3:097B, DamageTargetCell 0EF3:0A3F, the Hit handlers by gSpells' ddFn), the bursts'
   randomness (AnimateEffect 0EF3:00CD, AnimateParticleBurst 0EF3:2A53), the touches (CastMeleeEffect 0EF3:0E1B), the
   cells ahead (DamageNearRowMonsters 08E6:16D6, FinishDeferredHits 08E6:0E48), Fear, Cone of Cold, TurnUndead
   (0D1C:0A43) and the wands (UseWandItem 0BD2:0EE8). spells.c (bank 7) casts; what it needs of the monsters is here,
   with gspell2.c's tables (tools/nrules.py gdata) */
#include "rules.h"

static const char s_disint[] = " has been disintegrated!\r";
static const char s_death[] = "The party has been hit by a death spell!\r";
static const char s_missed[] = " missed the monster.\r";
static const char s_front[] = " must be in the front ranks to hit!\r";
static const char s_noeffect_dot[] = "no effect.\r";
static const char s_turn_pre[] = "\x06\x06";
static const char s_turn[] = " uses the power to turn undead!\x06\x0f\r";

static void say(u8 who, const char *s)
{
    r_name_msg(who, s);
}

/* GetTurnUndeadTarget (0A72:0597): gTurnUndeadTable by the type's row and the turner's level, the column at most 14
   (QUIRK 0A72:0597: 14 reads the next row's first byte) */
static s8 turn_target(s8 col, s8 row)
{
    if (col > 14) {
        col = 14;
    }
    return g_turn[(u8)row * 14 + (u8)col];
}

/* the monsters a missile reaches (ListMonstersAtCell 08E6:17FD): every one in the cell (all), the nearest to the
   quarter (FindMonsterNearPos 08E6:1775, by gProjectileHitOrder), or the first at the quarter or in the centre */
static void list_at(s8 *list, s16 key, s8 field, s8 flags, u8 all, u8 near)
{
    u8 i, slot, best_slot;
    s8 best;
    struct Monster *obj;
    const s8 *row;

    if (all) {
        for (i = 0; i < 30; i++) {
            if (r_mons[i].cell == key) {
                *list++ = (s8)i;
            }
        }
    } else if (near) {
        best = -1;
        best_slot = 5;
        for (i = 0; i < 30; i++) {
            obj = &r_mons[i];
            row = g_hit_order + (u8)flags * 16 + (u8)field * 4;
            if (obj->cell == key) {
                if (obj->cellPos == field) {
                    best = (s8)i;
                    break;
                }
                for (slot = 0; slot < 4; slot++) {
                    if (obj->cellPos == row[slot] && slot < best_slot) {
                        best_slot = slot;
                        best = (s8)i;
                    }
                }
            }
        }
        *list++ = best;
    } else {
        for (i = 0; i < 30; i++) {
            obj = &r_mons[i];
            if (obj->cell == key && (obj->cellPos == field || obj->cellPos == 4)) {
                *list++ = (s8)i;
                break;
            }
        }
    }
    *list = -1;
}

/* MonsterResistsMagic (0D1C:0BAB) */
static u8 resists(u8 i)
{
    return (u8)(r_roll(1, 100, 0) < g_smtypes[(u8)r_mons[i].typeIndex][0x1A]);
}

/* HalveSaveDamageA (0DE8:0F98): RollMemberSave's 0 or 1 as the threshold of a d20: always halved. QUIRK */
static s16 halve_a(u8 who, s16 value)
{
    u8 chance;

    chance = r_member_save(who, 4);
    if (r_roll(1, 20, 0) >= chance) {
        value >>= 1;
    }
    return value;
}

/* HalveSaveDamageB (0DE8:0FCA): the monster's saving throw (its hit dice in the fighter's table, kind 4) */
static s16 halve_b(u8 i, s16 value)
{
    s8 chance;

    chance = r_save_target(0, (s8)g_smtypes[(u8)r_mons[i].typeIndex][2], 4);
    if (r_roll(1, 20, 0) >= chance) {
        value >>= 1;
    }
    return value;
}

/* RollMonsterToHit (08E6:106B) of monster 0 on a member: the spells' missiles on the party roll with the first
   record's type */
static u8 monster_hits(u8 who)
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
    need = (s16)((s8)g_smtypes[(u8)r_mons[0].typeIndex][1] - G->chars[who].armorClass);
    return (u8)(roll >= need || roll == 20);
}

static void animate(struct Flight *rec);

/* DamageTargetCell (0EF3:0A3F): a spell's record hits its cell: the monsters it reaches (its flags: 10h not a
   member's, 1 the nearest, 2 all, 4 an attack roll, 8 a save for half), each its dice times n; or the party's cell
   (a monster's: all members, or the one at its quarter, Shield turning it away). An effect drawn when it hits
   (flag 40h: AnimateEffect, N5f's drawing); Lightning Bolt's (mode 5) goes on through */
static u8 damage_cell(struct Flight *rec, s8 count, s8 sides, s8 bonus, s16 n)
{
    s8 buffer[6];
    s8 *list;
    s8 dmg, idx;
    u8 i, hit, f;

    f = rec->m0C;
    hit = 0;
    if (n <= 0) {
        n = 1;
    }
    if (r_count(rec->cell) != 0 && (rec->m0B >= 0 || (f & 0x10))) {
        list_at(buffer, rec->cell, rec->m06, rec->dir, (u8)(f & 2), (u8)(f & 1));
        for (list = buffer; *list != -1; list++) {
            dmg = (s8)(r_roll(count, sides, bonus) * n);
            if (r_roll_to_hit((u8)rec->m0B, (u8)*list, 0, 0) || !(f & 4)) {
                if (f & 8) {
                    dmg = (s8)halve_b((u8)*list, dmg);
                }
                hit = 1;
                if (!resists((u8)*list)) {
                    r_damage_monster((u8)*list, dmg);
                }
            }
        }
    } else if (rec->cell == r_party_cell && (rec->m0B < 0 || (f & 0x10))) {
        if (f & 2) {
            for (i = 0; i < 6; i++) {
                if ((G->chars[i].status & 1) == 0) {
                    continue;
                }
                if (monster_hits(i) || !(f & 4)) {
                    dmg = (s8)(r_roll(count, sides, bonus) * n);
                    if (f & 8) {
                        dmg = (s8)halve_a(i, dmg);
                    }
                    hit = 1;
                    r_damage(i, dmg);
                }
            }
        } else {
            idx = g_s_view_rel[(*K_DIR & 3) * 4 + (rec->m06 & 3)];
            if (idx > 2 && (r_member_is(5, 1) || r_member_is(6, 1)) && r_roll(1, 2, -1)) {
                i = (u8)(idx + 2);
            } else {
                i = (u8)idx;
            }
            if (rec->item != 0 || (G->chars[i].effectFlags & 2) == 0) {
                if ((G->chars[i].status & 1) && (monster_hits(i) || !(f & 4))) {
                    dmg = (s8)(r_roll(count, sides, bonus) * n);
                    if (f & 8) {
                        dmg = (s8)halve_a(i, dmg);
                    }
                    hit = 1;
                    r_damage(i, dmg);
                }
            } else {
                hit = 1;
            }
        }
    }
    if (hit && (rec->m0C & 0x40)) {
        animate(rec);
    } else if (rec->item == 5) {
        hit = 0;
    }
    return hit;
}

/* AnimateParticleBurst's (0EF3:2A53) randomness: each particle's two speeds and its frame step (RandomRange); the
   burst itself is drawn in N5f's drawing step */
static void burst_rand(u8 count, u16 spread, u16 divisor)
{
    u8 i;

    for (i = 0; i < count; i++) {
        r_range(0, spread);
        r_range(0, spread);
        r_range((u16)(0x400 / divisor), (u16)(0x800 / divisor));
    }
}

/* AnimateEffect (0EF3:00CD): a missile's burst where it hit, when its cell is one of the view's 18 (gViewCellIds;
   not slot 15, the party's left) and its span is not empty (assumed: a missile's cell is seen), by the cell's row:
   three rows of 35 particles, the nearest (the party's own cell among them) 50 */
static void animate(struct Flight *rec)
{
    u8 slot, row;

    for (slot = 0; slot < 18; slot++) {
        if (r_view_cell(slot) == rec->cell) {
            break;
        }
    }
    if (slot >= 18 || slot == 15) {
        return;
    }
    rec->active = 0;
    k_view(0);
    r_now();                                    /* (the PC's clock runs through that frame; the burst stops it) */
    rec->active = 2;
    row = (u8)g_slot_row[slot];
    if (row < 3) {
        burst_rand(0x23, 0x93, 0x14);
    } else if (row == 3) {
        burst_rand(0x32, 0x1CC, 0x14);
    }
    k_burst((u8)rec->item);
}

/* the hold spells' hit (HitHoldPerson 0EF3:1530, HitHoldMonster 0EF3:1A30): the cell's monsters the type allows
   (+0Fh bit 0 or 1) and magic lets through wait 15 updates (mode 10) */
static u8 hold(struct Flight *rec, u8 bit)
{
    s8 buffer[6];
    s8 *list;
    u8 found;
    struct Monster *obj;

    found = 0;
    list_at(buffer, rec->cell, rec->m06, rec->dir, 1, 1);
    for (list = buffer; *list != -1; list++) {
        if (resists((u8)*list) == 0) {
            obj = &r_mons[(u8)*list];
            found = 1;
            if (g_smtypes[(u8)obj->typeIndex][0x0F] & bit) {
                obj->mode = 10;
                obj->timer = 15;
            }
        }
    }
    return found;
}

/* a spell's record in flight hits (TestDDEffect's rec->fn: gSpells' ddFn by its offset in 0EF3) */
u8 r_spell_hit(struct Flight *rec)
{
    u8 found, i;
    s16 cell, who;
    u8 tries, count;

    switch ((u16)rec->fn) {
    case 0x10F2:                                /* HitMagicMissile */
        return damage_cell(rec, 1, 4, 1, (r_caster_level(rec->m0B) - 1) >> 1);
    case 0x12E3:                                /* HitAcidArrow */
        return damage_cell(rec, 2, 4, 0, r_caster_level(rec->m0B) / 3);
    case 0x141E:                                /* HitFireball */
    case 0x162A:                                /* HitLightningBolt */
        return damage_cell(rec, 1, 6, 0, r_caster_level(rec->m0B));
    case 0x146B:                                /* HitFlameArrow */
        return damage_cell(rec, 5, 6, 0, r_caster_level(rec->m0B));
    case 0x1530:                                /* HitHoldPerson */
        return hold(rec, 1);
    case 0x1A30:                                /* HitHoldMonster */
        return hold(rec, 2);
    case 0x17D8:                                /* HitIceStorm: the cell, then its four neighbours */
        found = damage_cell(rec, 1, 6, 0, r_caster_level(rec->m0B));
        if (found) {
            for (i = 0; i < 4; i++) {
                cell = rec->cell;
                rec->cell = (s16)((rec->cell + g_neighbour[i]) & 0x3FF);
                damage_cell(rec, 1, 6, 0, r_caster_level(rec->m0B));
                rec->cell = cell;
            }
        }
        return found;
    case 0x2032:                                /* HitFlameStrike */
        return damage_cell(rec, 6, 8, 0, 0);
    case 0x208A:                                /* RunMelee0: 12 to the cell (a monster's), its answer not kept */
        damage_cell(rec, 0, 0, 12, 1);
        return 0;
    case 0x20A8:                                /* DamageOneMember: the disintegrate (QUIRK: no save holds) */
        if (rec->cell == r_party_cell) {
            who = r_roll(1, 6, 0);
            for (tries = 0; tries < 6; tries++) {
                if (r_member_is((s8)who, 3) && halve_a((u8)who, 1) == 0) {
                    r_damage((u8)who, 100);
                    say((u8)who, s_disint);
                    break;
                }
                who++;
                if (who >= 6) {
                    who = 0;
                }
            }
            return 1;
        }
        return 0;
    case 0x2145:                                /* DamageParty: the death spell */
        if (rec->cell == r_party_cell) {
            k_msg(s_death);
            count = (u8)r_roll(1, 4, 0);
            for (i = 0; i < 6; i++) {
                if (r_member_is((s8)i, 3) && G->chars[i].levels[0] < 8) {
                    r_damage(i, 100);
                    count--;
                }
                if (count == 0) {
                    break;
                }
            }
            return 1;
        }
        return 0;
    }
    return 0;
}

/* StartCellEffect (0EF3:097B): a free record in flight for effect mode `mode` (gEffectModes: its spell, steps,
   flags, shape) from `cell`, quarter m06, heading m07 */
void r_start_effect(s8 who, u8 mode, s16 cell, s8 m06, s8 m07)
{
    u8 i;
    struct Flight *rec;

    for (i = 0; i < 10; i++) {
        if (r_flights[i].active == 0) {
            break;
        }
    }
    if (i == 10) {
        return;
    }
    rec = &r_flights[i];
    rec->active = 2;
    rec->m02 = 1;
    rec->m0C = (u8)g_emodes[mode][2];
    rec->dir = m07;
    rec->m0D = (u8)g_emodes[mode][1];
    rec->cell = cell;
    rec->m06 = m06;
    rec->item = mode;
    rec->m0A = g_emodes[mode][3];
    rec->m0B = who;
    rec->fn = g_spell_dd[(u8)g_emodes[mode][0]];
    *K_VIEWDIRTY = 1;
}

/* LaunchMonsterSpell (08E6:073F) */
void r_monster_spell(struct Monster *obj, s8 mode)
{
    r_start_effect(-1, (u8)mode, obj->cell, obj->cellPos, obj->orient);
}

/* CastMeleeEffect (0EF3:0E1B): a touch on the monster ahead: the front rank only (members 4 and 5 read past the
   four bytes, as front), an attack roll, the dice, magic resistance */
void r_sp_touch(s8 count, s8 sides, s8 bonus)
{
    s8 obj;
    s16 dmg;

    if (g_front_rank[(u8)r_panel_member] != 0) {
        obj = r_melee_target((u8)r_panel_member, r_step_cell(r_party_cell, (u8)(*K_DIR & 3)));
        if (obj != -1) {
            if (!r_roll_to_hit((u8)r_panel_member, (u8)obj, 0, 1)) {
                return;
            }
            dmg = r_roll(count, sides, bonus);
            if (!resists((u8)obj)) {
                r_damage_monster((u8)obj, dmg);
            }
        } else {
            say((u8)r_panel_member, s_missed);
        }
    } else {
        say((u8)r_panel_member, s_front);
    }
}

/* DamageMonsterWithSave (08E6:1634) and DamageNearRowMonsters (08E6:16D6), FinishDeferredHits (08E6:0E48): the
   cell's centre and near quarters hurt together, their flashes and deaths after */
static void finish_deferred(void)
{
    u8 i, any;

    k_view(0);
    any = 0;
    for (i = 0; i < 30; i++) {
        if (r_mons[i].flags & 2) {
            r_mons[i].flags &= ~2;
            any = 1;
            if (r_mons[i].hp <= 0) {
                r_kill_monster(&r_mons[i]);
            }
        }
    }
    *K_VIEWDIRTY = any;
    r_defer = 0;
    r_mpost();
}

static void near_row(s16 key, s8 count, s8 sides, s8 bonus, u8 flag)
{
    s8 list[6];
    u8 i, k;
    const s8 *row;
    s16 roll;
    s8 save;

    for (i = 0; i < 6; i++) {
        list[i] = -1;
    }
    for (i = 0; i < 30; i++) {
        if (r_mons[i].cell == key) {
            list[(u8)r_mons[i].cellPos] = (s8)i;
        }
    }
    r_defer = 1;
    row = g_near_pair + (*K_DIR & 3) * 2;
    for (k = 0; k < 3; k++) {
        i = (u8)(k == 0 ? list[4] : list[(u8)row[k - 1]]);
        if ((s8)i == -1) {
            continue;
        }
        roll = r_roll(count, sides, bonus);
        if (flag != 0) {
            save = r_save_target(0, (s8)g_smtypes[(u8)r_mons[i].typeIndex][2], 4);
            if (r_roll(1, 20, 0) >= save) {
                roll = flag == 1 ? roll >> 1 : 0;
            }
        }
        if (resists(i) == 0) {
            r_damage_monster(i, roll);
        }
    }
    finish_deferred();
}

/* TurnUndead (0D1C:0A43), on every pass: on levels 2 and 7, the party's best turner (FindBestUndeadTurner
   0D1C:0903: able, a holy symbol in hand, the cleric level or a paladin's less 2) tries each undead monster in the
   cell ahead once (TryTurnMonster 0D1C:09CB: GetTurnUndeadTarget, one d20 for the cell; 0 turns, -1 destroys) */
void r_turn_undead(void)
{
    s16 key;
    s8 list[6];
    s8 roll, value, best_val, member, slot, lv;
    u8 i, turned;
    struct Monster *obj;
    struct CharRec *rec;

    if (G->hdr.curLevel != 2 && G->hdr.curLevel != 7) {
        return;
    }
    turned = 0;
    key = r_step_cell(r_party_cell, (u8)(*K_DIR & 3));
    if (r_count(key) == 0) {
        return;
    }
    best_val = 0;
    member = 0;
    for (i = 0; i < 6; i++) {
        rec = &G->chars[i];
        if (!r_member_is((s8)i, 0x0D) || !r_holds_symbol(i)) {
            continue;
        }
        slot = r_class_slot(2, rec->classIndex);
        if (slot != -1) {
            if (rec->levels[(u8)slot] > best_val) {
                best_val = rec->levels[(u8)slot];
                member = (s8)i;
            }
        } else {
            slot = r_class_slot(4, rec->classIndex);
            if (slot == -1) {
                continue;
            }
            lv = (s8)(rec->levels[(u8)slot] - 2);
            if (lv > best_val) {
                best_val = lv;
                member = (s8)i;
            }
        }
    }
    if (((u16)(u8)member << 8) + (u16)(u8)best_val == 0) {
        return;
    }
    list_at(list, key, 4, 4, 1, 1);
    roll = (s8)r_roll(1, 20, 0);
    for (i = 0; i < 5; i++) {
        if (list[i] == -1) {
            break;
        }
        obj = &r_mons[(u8)list[i]];
        if ((g_smtypes[(u8)obj->typeIndex][0x0F] & 4) && !(obj->flags & 0x10)) {
            r_defer = 1;
            obj->flags |= 0x10;
            value = turn_target(best_val, (s8)g_smtypes[(u8)obj->typeIndex][0x19]);
            if (value != -1) {
                if (roll >= value) {
                    obj->flags |= 8;
                    obj->orient = (s8)((r_direction(obj->cell, r_party_cell) ^ 4) >> 1);
                    turned = 1;
                }
            } else {
                r_damage_monster((u8)list[i], 100);
                turned = 1;
            }
        }
    }
    if (turned) {
        k_msg(s_turn_pre);
        r_name_msg((u8)member, s_turn);
        k_spell_draw(2);                        /* (FlashViewDamage) */
        finish_deferred();
    }
    r_defer = 0;
}

/* UseWandItem (0BD2:0EE8): a wand's spell (gWandSpells by its value), or value 5's push: the monsters of the cell
   ahead moved one further when that cell is open and empty; value 0 "no apparent magical effect" */
static const char s_wand_none[] = "The wand has no apparent magical effect\r";

void r_use_wand(u8 who, u8 slot)
{
    s8 type;
    s16 x, y;
    u8 i, page;

    type = G->items[G->chars[who].items[slot]].value;
    if (type == 0) {
        k_msg(s_wand_none);
        return;
    }
    if (type != 5) {
        r_item_cast((s8)who, g_wand_spells[(u8)type], slot);
        return;
    }
    page = (u8)(*K_DIR & 3);
    x = r_step_cell(r_party_cell, page);
    y = r_step_cell(x, page);
    k_spell_draw(2);
    if ((K_FLAGS[K_MAZE[(u16)y * 4 + (page ^ 2)]] & 4) && r_count(y) == 0 && r_count(x) != 0) {
        for (i = 0; i < 30; i++) {
            if (r_mons[i].cell == x) {
                r_move_to(&r_mons[i], y, -1);
                *K_VIEWDIRTY = 1;
            }
        }
        r_mpost();
    } else {
        k_msg(s_noeffect_dot);
    }
}

/* MoveDDEffects' burst at a wall (a spell's record with m0C bit 20h, when its test finds nothing there) */
void r_spell_burst(struct Flight *rec)
{
    animate(rec);
}

/* CastFear (0EF3:1702): the view's red flash; the cell ahead's monsters a hold spell could take (+0Fh bits 0 or 1)
   and magic lets through flee when they fail their save */
void r_sp_fear(void)
{
    u8 i;
    s16 cell;
    s8 level;
    struct Monster *obj;

    k_spell_draw(2);
    cell = r_step_cell(r_party_cell, (u8)(*K_DIR & 3));
    for (i = 0; i < 30; i++) {
        obj = &r_mons[i];
        if (obj->cell == cell && (g_smtypes[(u8)obj->typeIndex][0x0F] & 3) != 0 && resists(i) == 0) {
            level = r_save_target(0, (s8)g_smtypes[(u8)obj->typeIndex][2], 4);
            if (r_roll(1, 20, 0) < level) {
                r_make_flee(obj);
            }
        }
    }
}

/* CastConeOfCold (0EF3:18D8): its drawing (and its randomness: AnimateConeOfCold 0EF3:2EBC, each particle's reach,
   frame step and start through RandomRange; its RandomByte is its own generator, ds:8484), then the seven cells of
   the cone, each monster (level)d4 + level, deferred */
void r_sp_cone(s8 level)
{
    s8 buffer[6];
    s8 *list;
    u8 i;
    s16 cell, amount;

    k_spell_draw(3);
    for (i = 0; i < 150; i++) {
        r_range(800, 3200);
        r_range(10, 20);
        r_range(0, 25);
    }
    r_defer = 1;
    for (i = 0; i < 7; i++) {
        cell = (s16)((r_party_cell + g_cone[(*K_DIR & 3) * 7 + i]) & 0x3FF);
        list_at(buffer, cell, 4, (s8)(*K_DIR & 3), 1, 1);
        for (list = buffer; *list != -1; list++) {
            amount = r_roll(level, 4, level);
            if (resists((u8)*list) == 0) {
                r_damage_monster((u8)*list, amount);
            }
        }
    }
    finish_deferred();
}

void r_sp_near_row(s16 key, s8 count, s8 sides, s8 bonus, u8 flag)
{
    near_row(key, count, sides, bonus, flag);
}
