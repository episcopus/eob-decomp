/* spells.c: the spells (step N5f, bank 7): src/E0EF3.C's casting path and its 49 spells (whitepaper 5.8). CastSpell
   (0EF3:2676) pays for a spell (a slot of the member's book spent, or a scroll or wand used: UseItemRow) and casts it,
   or asks for its target (CastSpellOnTarget 0EF3:08CF); the spell's apply handler does the rest: a timed effect on
   the member or the party (ApplyTimedCharEffect 0EF3:0302, ended by its remove handler through ExpireSpellEffect
   0EF3:0D78, from the member's timers: RunCharEffects' negative kinds), a weapon made in a free hand
   (CreateItemType 0EF3:035A, CreateItemRecord 0EF3:0418), a missile (StartCellEffect 0EF3:097B: a record in flight in
   state 2 whose hit handler, gSpells' ddFn, runs where it hits: DamageTargetCell 0EF3:0A3F and the Hit handlers), a
   touch (CastMeleeEffect 0EF3:0E1B), the cells ahead (Burning Hands, Cone of Cold: DamageNearRowMonsters 08E6:16D6 and
   FinishDeferredHits 08E6:0E48), healing, fear and holding. TurnUndead (0D1C:0A43) runs on every pass. The monsters'
   own spells start the same records (LaunchMonsterSpell). The handlers are the PC's far pointers in gSpells; here a
   switch on each one's offset in 0EF3 (gspell.c keeps the PC's pointers, so a record in flight is the PC's byte for
   byte). Not here: the spell panel, the target's prompt and the screens that draw (N5f's interface step), and what the
   PC draws while a spell works (the flashes, the bursts, the cone, the flames of Burning Hands: k_ calls that draw
   nothing yet); sounds (N8). */
#include "rules.h"

s16 r_cur_spell;                                /* gCurrentSpell */
s8 r_panel_member;                              /* gPanelMember */
s8 r_item_cast_hand;                            /* gItemCastHand: 0, or the hand of a scroll's or wand's cast + 1 */
s8 r_caster_pos;                                /* gCasterSubPos */
s8 r_cleric_mode;                               /* gClericSpellMode */
s8 r_expiring;                                  /* gExpiringMember */
s8 r_sp_level, r_sp_slot;                       /* gSpellPanelLevel, gSpellPanelSlot */
static s8 saved_member, saved_cleric;           /* gSavedPanelMember, gSavedClericMode */

static const char s_disint[] = " has been disintegrated!\r";
static const char s_death[] = "The party has been hit by a death spell!\r";
static const char s_missed[] = " missed the monster.\r";
static const char s_front[] = " must be in the front ranks to hit!\r";
static const char s_high_ac[] = " already has a high base armor class.\r";
static const char s_dispel_pre[] = "All spells on ";
static const char s_dispelled[] = " are dispelled.\r";
static const char s_blessed[] = "The party is already blessed!\r";
static const char s_aid_fails[] = "The aid spell fails!\r";
static const char s_noeffect_dot[] = "no effect.\r";
static const char s_noeffect[] = "no effect\r";
static const char s_apos[] = "'s ";
static const char s_expires[] = " spell expires.\r";
static const char s_ok[] = "ok\r";
static const char s_target_ok[] = "\rok\r";
static const char s_aborted[] = "\rSpell aborted.\r";
static const char s_free_hand[] = "You must have a free hand for this spell.\r";
static const char s_two_active[] = "You can't have two of this spell type active.\r";
static const char s_casts[] = " casts ";
static const char s_dot[] = ".\r";
static const char s_which[] = "Cast spell on which character? ";
static const char s_turn_pre[] = "\x06\x06";
static const char s_turn[] = " uses the power to turn undead!\x06\x0f\r";

/* a spell's name (gSpells' far pointer: its string, gspell.c), 0-ended */
static void spell_name(s8 spell, char *buf)
{
    const u8 *p;
    u8 n;

    p = g_sname + g_sname_at[(u8)spell < 53 ? (u8)spell : 0];
    for (n = 0; n < 39 && p[n] != 0; n++) {
        buf[n] = (char)p[n];
    }
    buf[n] = 0;
}


/* (step N5g) the same for the other banks (rest.c's messages) */
void r_sname(s8 spell, char *buf)
{
    spell_name(spell, buf);
}

#define CUR (&G->chars[(u8)r_cur_member])
#define SPELL_OFF(t, s) (g_spell_##t[(u8)(s)])


/* FindClassSlot (0A72:007B) */
s8 r_class_slot(s8 base, s8 cls)
{
    u8 i;

    for (i = 0; i < 3; i++) {
        if (g_sclass_slots[(u8)cls * 4 + i] == base) {
            return (s8)i;
        }
    }
    return -1;
}

/* GetCasterLevel (0EF3:0498): the mage level; 9 from an item; a monster's 5 above level 7, else 9; 1 with no mage */
s8 r_caster_level(s8 who)
{
    s8 slot;

    if (r_item_cast_hand != 0) {
        return 9;
    }
    if (who == -1) {
        return G->hdr.curLevel < 7 ? 5 : 9;
    }
    slot = r_class_slot(1, G->chars[(u8)who].classIndex);
    return slot > -1 ? G->chars[(u8)who].levels[(u8)slot] : 1;
}

/* GetClassSlot24Value (0EF3:04F7): the cleric level, or a paladin's less 8 */
s8 r_cleric_level(s8 who)
{
    s8 slot;

    if (r_item_cast_hand != 0) {
        return 9;
    }
    if (who == -1) {
        return G->hdr.curLevel < 7 ? 5 : 9;
    }
    slot = r_class_slot(2, G->chars[(u8)who].classIndex);
    if (slot > -1) {
        return G->chars[(u8)who].levels[(u8)slot];
    }
    slot = r_class_slot(4, G->chars[(u8)who].classIndex);
    if (slot > -1) {
        return G->chars[(u8)who].levels[(u8)slot] > 8 ? (s8)(G->chars[(u8)who].levels[(u8)slot] - 8) : 1;
    }
    return 1;
}

/* (the host's level D sets and reads the saved member and mode) */
void spells_saved(s8 member, s8 cleric)
{
    saved_member = member;
    saved_cleric = cleric;
}

void spells_saved_get(s8 *member, s8 *cleric)
{
    *member = saved_member;
    *cleric = saved_cleric;
}

/* the member's name, then a message (sprintf "%s...") */
static void say(u8 who, const char *s)
{
    r_name_msg(who, s);
}

/* ApplyTimedCharEffect (0EF3:0302): the current member's timer of the spell (its kind negated), (count + extra) *
   span ticks */
static void timed(u8 count, u32 span, u8 extra)
{
    r_char_effect((u8)r_cur_member, (u32)count * span + (u32)extra * span, (s8)-r_cur_spell, 1);
}

/* CreateItemType (0EF3:035A): the first free spell-made type (its byte +4 0E2h), filled; its index */
static s8 create_type(u8 a00, u8 a02, s8 type, s8 m05, s8 m0a, s8 m0b, s8 m0c, s16 a0e)
{
    u8 i, *rec;

    for (i = 0; i < 6; i++) {
        if (G->spellItemTypes[i][4] == 0xE2) {
            break;
        }
    }
    rec = G->spellItemTypes[i < 6 ? i : 5];     /* (none free: the PC's walk ends on the last, 38h) */
    rec[0] = a00;
    rec[1] = 0;
    rec[6] = 0;
    rec[2] = a02;
    rec[3] = 0;
    rec[4] = (u8)type;
    rec[5] = (u8)m05;
    rec[10] = (u8)m0a;
    rec[7] = (u8)m0a;
    rec[11] = (u8)m0b;
    rec[8] = (u8)m0b;
    rec[12] = (u8)m0c;
    rec[9] = (u8)m0c;
    rec[14] = (u8)a0e;
    rec[15] = (u8)((u16)a0e >> 8);
    return (s8)(0x33 + (i < 6 ? i : 5));
}

/* CreateItemRecord (0EF3:0418): the first free of items 0Bh to 10h (key -2), filled; its index */
static s16 create_item(u8 flags, s8 icon, s8 value, s8 type)
{
    s16 index;
    struct ItemRecord *rec;

    for (index = 0x0B; index < 0x11; index++) {
        if (G->items[index].key == -2) {
            break;
        }
    }
    rec = &G->items[index];
    rec->flags = (u8)(flags + 0x20);
    rec->icon = icon;
    rec->type = type;
    rec->value = value;
    rec->prevLink = rec->nextLink = 0;
    rec->nameIndex = rec->identifiedNameIndex = 0;
    rec->key = 0;
    G->items[0].type = 0;                       /* gItemZeroTag (ds:8DD5): item 0's type */
    return index;
}

/* a weapon made in the current member's free hand (the first, or the second if the first is taken) */
static void make_weapon(s8 m0a, s8 m0b, s8 m0c, u8 flags, s8 icon)
{
    u8 index;
    s8 type;

    index = (u8)(CUR->items[1] == 0);
    type = create_type(0, 0, 0, 0x0F, m0a, m0b, m0c, 1);
    CUR->items[index] = create_item(flags, icon, 0, type);
    r_redraw((u8)r_panel_member);
}

/* DiscardEquippedItems (0EF3:1233): the first hand holding a spell's weapon (items 0Bh to 11h) freed */
static void discard_weapon(struct CharRec *rec)
{
    u8 i;
    s16 item;

    for (i = 0; i < 2; i++) {
        item = rec->items[i];
        if (item >= 0x0B && item <= 0x11) {
            G->items[item].key = -2;            /* FreeItemRecord (0EF3:03D8) */
            G->items[item].level = -1;
            if (G->items[item].type >= 0x33 && G->items[item].type <= 0x38) {
                G->spellItemTypes[(u8)(G->items[item].type - 0x33)][4] = 0xE2;
            }
            rec->items[i] = 0;
            break;
        }
    }
    r_redraw((u8)r_expiring);
}

/* RedrawCharacters: every member's block */
static void redraw_all(void)
{
    u8 i;

    for (i = 0; i < 6; i++) {
        r_redraw(i);
    }
}














/* the current member's missile of mode `mode` */
static void missile(u8 mode)
{
    r_start_effect(r_panel_member, mode, r_party_cell, r_caster_pos, (s8)(*K_DIR & 3));
}




/* the spells' apply handlers (gSpells' apply, by its offset in 0EF3) */
static void apply(void)
{
    u8 i, remaining;
    s16 amount, cell;
    s8 buffer[6];
    s8 *list;
    s8 level;
    struct CharRec *rec;
    struct Monster *obj;

    rec = CUR;
    switch (SPELL_OFF(apply, r_cur_spell)) {
    case 0x0F0B:                                /* CastArmor */
        if (rec->armorClass > r_ac_base(rec->dexterity) + 6) {
            rec->mDF = (s8)(r_caster_level(r_panel_member) + 8);
            r_armour_class((u8)r_cur_member);
        } else {
            say((u8)r_cur_member, s_high_ac);
            r_play(0x4F);                       /* (SayAndPlaySound, 082C:0B8F: the refuse sound) */
        }
        break;
    case 0x0F99:                                /* CastBurningHands */
        k_spell_draw(1);
        r_sp_near_row(r_step_cell(r_party_cell, (u8)(*K_DIR & 3)), 1, 3, (s8)(r_caster_level(r_panel_member) << 1), 1);
        *K_VIEWDIRTY = 1;
        break;
    case 0x1069:                                /* CastDetectMagic */
        G->hdr.spellFlags |= 1;
        r_set_mouse_item(r_get_item());
        redraw_all();
        timed(0, 0x222, 2);
        break;
    case 0x10D2:                                /* CastMagicMissile */
        missile(0);
        break;
    case 0x1122:                                /* CastShield */
        G->chars[(u8)r_panel_member].effectFlags |= 2;
        r_armour_class((u8)r_panel_member);
        timed(0, 0x222, 5);
        break;
    case 0x1197:                                /* CastShockingGrasp */
        make_weapon(1, 8, r_caster_level(r_panel_member), 0x10, 0x52);
        timed(0, 0x222, 1);
        break;
    case 0x127F:                                /* CastInvisibility */
        rec->effectFlags |= 4;
        r_redraw((u8)r_cur_member);
        break;
    case 0x12C2:                                /* CastAcidArrow */
        missile(1);
        break;
    case 0x131A:                                /* CastDispelMagic */
        k_msg(s_dispel_pre);
        say((u8)r_cur_member, s_dispelled);
        r_play(0x4F);
        for (i = 0; i < 10; i++) {
            if (rec->mD5[i] < 0) {
                r_spell_remove((s8)-rec->mD5[i], rec);
                rec->mD5[i] = 0;
                rec->timers[i] = 0;
            }
            if (rec->effectFlags & 4) {
                rec->effectFlags &= ~4L;        /* EndInvisibility */
                r_redraw((u8)r_cur_member);
            }
            if (rec->mDF > 0) {
                r_armour_class((u8)rec->index); /* EndArmor */
            }
        }
        rec->mDF = 0;
        rec->effectFlags = 0;
        r_redraw((u8)rec->index);
        break;
    case 0x13FD:                                /* CastFireball */
        missile(2);
        break;
    case 0x144A:                                /* CastFlameArrow */
        missile(3);
        break;
    case 0x1497:                                /* CastHaste */
        for (i = 0; i < 6; i++) {
            if (G->chars[i].status & 1) {
                G->chars[i].effectFlags |= 8;
                r_cur_member = (s8)i;
                timed(3, 0x222, 1);
            }
        }
        break;
    case 0x150F:                                /* CastHoldPerson */
        missile(4);
        break;
    case 0x15D0:                                /* CastInvisibility10 */
        for (i = 0; i < 6; i++) {
            G->chars[i].effectFlags |= 4;
        }
        redraw_all();
        break;
    case 0x1609:                                /* CastLightningBolt */
        missile(5);
        break;
    case 0x1656:                                /* CastVampiricTouch */
        make_weapon((s8)(r_caster_level(r_panel_member) >> 1), 6, 0, 0x18, 0x53);
        timed(0, 0x222, 1);
        break;
    case 0x1702:                                /* CastFear */
        r_sp_fear();
        break;
    case 0x17B7:                                /* CastIceStorm */
        missile(6);
        break;
    case 0x1865:                                /* CastStoneskin */
        rec->mE0 = (s8)(r_roll(1, 4, 0) + (r_caster_level(r_panel_member) >> 1));
        break;
    case 0x18D8:                                /* CastConeOfCold */
        r_sp_cone(r_caster_level(r_panel_member));
        break;
    case 0x1A0F:                                /* CastHoldMonster */
        missile(7);
        break;
    case 0x1AD0:                                /* CastBless */
        if (((u8)G->hdr.spellFlags & 0x10) == 0) {
            timed(6, 0x222, 0);
            G->hdr.spellFlags |= 0x10;
            redraw_all();
        } else {
            k_msg(s_blessed);
            r_play(0x4F);
        }
        break;
    case 0x1B20:                                /* CastCureLightWounds */
        r_heal((u8)r_cur_member, r_roll(1, 8, 0));
        break;
    case 0x1B43:                                /* CastCauseLightWounds */
        r_sp_touch(1, 8, 0);
        break;
    case 0x1B5A:                                /* CastProtFromEvil */
        rec->effectFlags |= 0x200;
        timed(0, 0x222, 3);
        break;
    case 0x1BA3:                                /* CastAid */
        if (r_member_is(r_cur_member, 3)) {
            rec->effectFlags |= 0x40;
            amount = r_roll(1, 8, 0);
            if (rec->hp < (s8)(rec->hp + amount)) {
                rec->mE2 += (s8)amount;
                rec->hp += (s8)amount;
            }
            timed(1, 0x222, 1);
        } else {
            k_msg(s_aid_fails);
            r_play(0x4F);
        }
        break;
    case 0x1C75:                                /* CastSlowPoison */
        if (G->chars[(u8)r_cur_member].status & 2) {
            rec->effectFlags |= 0x80;
            timed(1, 0x7FF8, (u8)r_cleric_level(r_panel_member));
        } else {
            k_msg(s_noeffect_dot);
        }
        break;
    case 0x1D38:                                /* CastFlameBlade */
        {
            u8 index;
            s8 type;

            index = (u8)(rec->items[1] == 0);
            type = create_type(0, 0, 0, 0x0F, 1, 4, 4, 1);
            rec->items[index] = create_item(0, 0x54, 0, type);
            r_redraw((u8)r_panel_member);
            timed(4, 0x222, (u8)(r_cleric_level(r_panel_member) >> 1));
        }
        break;
    case 0x1DC0:                                /* CastCreateFood */
        for (i = 0; i < 6; i++) {
            G->chars[i].food = 100;
        }
        break;
    case 0x1DDF:                                /* CastMagicalVestment */
        rec->effectFlags |= 0x100;
        r_armour_class((u8)r_panel_member);
        timed(0, 0x222, 5);
        break;
    case 0x1E3E:                                /* CastPrayer */
        G->hdr.spellFlags |= 0x20;
        timed(0, 0x222, 2);
        redraw_all();
        break;
    case 0x1E7E:                                /* CastRemoveParalysis */
        remaining = 4;
        for (i = 0; i < 6; i++) {
            if ((G->chars[i].status & 4) && remaining) {
                G->chars[i].status &= ~4;
                remaining--;
            }
        }
        redraw_all();
        break;
    case 0x1ECC:                                /* CastCureSeriousWounds */
        r_heal((u8)r_cur_member, r_roll(2, 8, 1));
        break;
    case 0x1EF3:                                /* CastCauseSeriousWounds */
        r_sp_touch(2, 8, 1);
        break;
    case 0x1F0B:                                /* CastNeutralizePoison (QUIRK: the whole status byte) */
        if (rec->status != 0) {
            r_clear_poison((u8)r_cur_member);
        } else {
            k_msg(s_noeffect);
            r_play(0x4F);
        }
        break;
    case 0x1F33:                                /* CastProtFromEvil10 */
        for (i = 0; i < 6; i++) {
            G->chars[i].effectFlags |= 0x200;
        }
        timed(0, 0x1554, (u8)r_cleric_level(r_panel_member));
        redraw_all();
        break;
    case 0x1FD2:                                /* CastCureCriticalWounds */
        r_heal((u8)r_cur_member, r_roll(3, 8, 3));
        break;
    case 0x1FF9:                                /* CastCauseCriticalWounds */
        r_sp_touch(3, 8, 3);
        break;
    case 0x2011:                                /* CastFlameStrike */
        missile(8);
        break;
    case 0x2050:                                /* CastRaiseDead: not an elf */
        if (rec->hp == -10 && (rec->race >> 1) != 1) {
            rec->hp = 1;
            r_redraw((u8)r_cur_member);
        } else {
            k_msg(s_noeffect);
            r_play(0x4F);
        }
        break;
    case 0x21BC:                                /* CastLayOnHands */
        r_heal((u8)r_cur_member, (s16)(G->chars[(u8)r_panel_member].levels[0] * 2));
        break;
    }
    /* (0x1315 Stinking Cloud, 0x18D3 Cloudkill, 0x1FC8 Protection from Lightning: nothing) */
}

/* the spells' remove handlers (gSpells' remove: a timed spell's end) */
void r_spell_remove(s8 spell, struct CharRec *rec)
{
    u8 i;

    switch (SPELL_OFF(remove, spell)) {
    case 0x0F86:                                /* EndArmor */
        r_armour_class((u8)rec->index);
        break;
    case 0x10AE:                                /* EndDetectMagic */
        G->hdr.spellFlags &= ~1;
        r_set_mouse_item(r_get_item());
        break;
    case 0x1176:                                /* EndShield */
        rec->effectFlags &= ~2L;
        r_armour_class((u8)rec->index);
        break;
    case 0x1233:                                /* DiscardEquippedItems */
        discard_weapon(rec);
        break;
    case 0x12A1:                                /* EndInvisibility */
        rec->effectFlags &= ~4L;
        r_redraw((u8)r_cur_member);
        break;
    case 0x14F9:                                /* EndHaste */
        rec->effectFlags &= ~8L;
        break;
    case 0x16DC:                                /* EndVampiricTouch */
        if (rec->hp > rec->maxHp) {
            rec->hp = rec->maxHp;
        }
        discard_weapon(rec);
        break;
    case 0x1B13:                                /* EndBless */
        G->hdr.spellFlags &= ~0x10;
        break;
    case 0x1B8D:                                /* EndProtFromEvil */
        rec->effectFlags &= ~0x200L;
        break;
    case 0x1C45:                                /* EndAid */
        if (rec->mE2 != 0) {
            rec->hp -= rec->mE2;
            rec->mE2 = 0;
        }
        rec->effectFlags &= ~0x40L;
        break;
    case 0x1CD2:                                /* EndSlowPoison */
        rec->effectFlags &= ~0x80L;
        break;
    case 0x1E1D:                                /* EndMagicalVestment */
        rec->effectFlags &= ~0x100L;
        r_armour_class((u8)r_panel_member);
        break;
    case 0x1E6C:                                /* EndPrayer */
        G->hdr.spellFlags &= ~0x20;
        redraw_all();
        break;
    case 0x1F8F:                                /* EndProtFromEvil10 */
        for (i = 0; i < 6; i++) {
            G->chars[i].effectFlags &= ~0x200L;
        }
        redraw_all();
        break;
    }
}

/* ExpireSpellEffect (0EF3:0D78): "<name>'s <spell> spell expires.", its remove handler, the member or all redrawn */
void r_expire_spell(s8 spell, u8 who)
{
    char buf[40];

    r_name_msg(who, s_apos);
    spell_name(spell, buf);
    k_msg(buf);
    k_msg(s_expires);
    r_play(0x4F);
    r_expiring = (s8)who;
    r_spell_remove(spell, &G->chars[who]);
    if (g_spell_flags[(u8)spell] & 7) {
        r_redraw(who);
    } else if (g_spell_flags[(u8)spell] & 8) {
        redraw_all();
    }
}

/* EndItemCast (0EF3:026F): the hand that cast rests, the panel's member and mode back */
static void end_item_cast(void)
{
    r_now();                                    /* (the time the cast took: flashes, Burning Hands' wait) */
    r_item_cast_hand--;
    G->chars[(u8)r_panel_member].m1E ^= (s8)(1 << r_item_cast_hand);
    r_char_effect((u8)r_panel_member, 0x12, (s8)(r_item_cast_hand + 2), 1);
    r_redraw((u8)r_panel_member);
    r_panel_member = saved_member;
    r_cleric_mode = saved_cleric;
    r_item_cast_hand = 0;
    k_spell_ui(0);                              /* (BuildList1..3: the nodes of the panel mode) */
}

/* the cast's tail on a member: the spell's sound, the member or the party flashed, "ok", the handler */
static void cast_tail(void)
{
    r_play(g_spell_sound[(u8)r_cur_spell]);
    if (g_spell_flags[(u8)r_cur_spell] & 6) {
        k_flash(r_cur_member);
        r_now();
    } else if (g_spell_flags[(u8)r_cur_spell] & 8) {
        k_flash(-1);
        r_now();
    }
    k_msg(s_ok);
    apply();
    if (g_spell_flags[(u8)r_cur_spell] & 4) {
        r_redraw((u8)r_cur_member);
    }
}

/* CastSpell (0EF3:2676): spell `action` (1 to 25 mage, 26 to 49 cleric) cast by the panel's member: an attack
   spell ends its invisibility; a weapon spell needs a free hand and none of a spell's weapons in hand; the slot
   spent (its row shifted, the spell's number negated at its end) or the scroll or wand used (UseItemRow); "<name>
   casts <spell>."; a spell on a member asks which (its next click on a portrait: r_cast_on_target), else the tail */
void r_cast_spell(s16 action, u8 kind)
{
    s8 *row;
    s8 value;
    u8 i;
    struct CharRec *pm;
    char buf[40];

    r_cur_spell = action;
    pm = &G->chars[(u8)r_panel_member];
    if ((g_spell_m12[(u8)action] & 1) && (pm->effectFlags & 4)) {
        pm->effectFlags &= ~4L;
        r_redraw((u8)r_cur_member);
    }
    i = (u8)(r_panel_member > 3 ? r_panel_member - 2 : r_panel_member);
    r_caster_pos = g_s_view_to_cell[(*K_DIR & 3) * 4 + i];
    if (g_spell_flags[(u8)action] & 2) {
        if (pm->items[0] != 0 && pm->items[1] != 0) {
            k_msg(s_free_hand);
            r_play(0x4F);
            return;
        }
        if ((pm->items[0] >= 0x0B && pm->items[0] <= 0x11) || (pm->items[1] >= 0x0B && pm->items[1] <= 0x11)) {
            k_msg(s_two_active);
            r_play(0x4F);
            return;
        }
    }
    if (r_item_cast_hand == 0) {
        row = (r_cleric_mode ? pm->clericSpells : pm->mageSpells) + r_sp_level * 6;
        value = row[(u8)r_sp_slot];
        if (r_sp_slot < 5) {
            for (i = (u8)r_sp_slot; i < 5; i++) {
                row[i] = row[i + 1];
            }
        }
        row[5] = (s8)-value;
    } else {
        r_use_item_row((u8)r_panel_member, kind);
    }
    r_name_msg((u8)r_panel_member, s_casts);
    spell_name((s8)action, buf);
    k_msg(buf);
    k_msg(s_dot);
    if (g_spell_flags[(u8)action] & 1) {
        k_msg(s_which);
        r_play(0x4F);                           /* (PromptSpellTarget: SayAndPlaySound, then the sound again) */
        r_play(0x4F);
        k_spell_ui(5);                          /* (PromptSpellTarget: BuildList5, the portraits' nodes) */
        return;
    }
    r_cur_member = r_panel_member;
    cast_tail();
    if (r_item_cast_hand != 0) {
        end_item_cast();
    } else {
        k_spell_ui(1);                          /* (RedrawPartyPanel: the spell panel closed) */
    }
}

/* CastSpellOnTarget (0EF3:08CF): the member clicked (-1 aborts); a member not alive is refused */
void r_cast_on_target(s8 who)
{
    r_cur_member = who;
    if (who != -1) {
        if ((CUR->status & 1) == 0) {
            return;
        }
        r_name_msg((u8)who, s_target_ok);
        r_play(g_spell_sound[(u8)r_cur_spell]);
        k_flash(who);
        r_now();
        apply();
        r_redraw((u8)who);
    } else {
        k_msg(s_aborted);
        r_play(0x4F);
    }
    if (r_item_cast_hand != 0) {
        end_item_cast();
    } else {
        k_spell_ui(1);
    }
}

/* StartItemCast (0EF3:28ED): a scroll's or wand's spell, cast by the member from the hand */
void r_item_cast(s8 who, s16 action, u8 kind)
{
    saved_member = r_panel_member;
    saved_cleric = r_cleric_mode;
    r_item_cast_hand = (s8)(kind + 1);
    r_panel_member = who;
    r_cleric_mode = (s8)(action > 0x19);
    r_cast_spell(action, kind);
}



