/* clock.c: the clock and the timed effects (step N5c, bank 3). The PC's world runs on gGameTicks (18.2 a second,
   whitepaper 3.6.2) and a table of 16 timed effects, gEffects (ds:5BA8, src/E1414.C), that RunEffects (1414:04E7)
   walks on every pass of the map loop: an armed effect whose expiry has passed runs its handler and, still armed, is
   due again a period later. The members' own timers (ten deadlines each, CharRec +AD, and their kinds, +D5) are run
   by effects 6 to 11, RunCharEffects (1414:07CA); effect 14, DecayMemberState (1414:0C82), takes a point of food a
   minute. Here: the table and its runner, the members' timers (ApplyCharEffect 1414:05ED, SetCharEffectSlot 1414:0770,
   RearmCharEffects 1414:0B2E, ClearCharEffectSlot 1414:0C2D, AdvanceCharTimers ovl3:12F1), the food, and what the
   timers do: DamageCharacter (0DE8:09B9) with CheckPartyWiped (0DE8:093B), ApplyStatusEffect (0DE8:101A),
   ClearPoisonEffect (0EF3:1CE8). (Step N5d) The monsters' (2 to 5 and 15: src/rules/monst.c). The other handlers are
   later steps' and do nothing yet: the flights (1, N5e), the selected member's blink (0) and the moving door (12, N6), the animated walls
   (13, N6); a spell's end (a negative kind) is spells.c's ExpireSpellEffect (step N5f). The kernel counts the ticks
   (kern.c r_clock); the loop has the rules run r_effects only once the clock has passed r_due. */
#include "rules.h"

struct REffect r_fx[16];
u32 r_due;

/* the table as the PC's data has it (period, expiry, argument, armed); its byte (sub) 0 */
static const u16 fx_period[16] = {9, 3, 20, 20, 20, 20, 50, 50, 50, 50, 50, 50, 5, 10, 1080, 25};
static const u8 fx_expiry[16] = {0, 0, 0, 7, 14, 14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
static const u8 fx_arg[16] = {0, 0, 0, 1, 2, 3, 0, 1, 2, 3, 4, 5, 0, 0, 0, 0};
static const u8 fx_active[16] = {0, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1};

static void fx_due(void)
{
    u8 i;

    r_due = 0xFFFFFFFFUL;
    for (i = 0; i < 16; i++) {
        if (r_fx[i].active != 0 && r_fx[i].expiry < r_due) {
            r_due = r_fx[i].expiry;
        }
    }
}

void r_fx_init(void)
{
    u8 i;
    struct REffect *e;

    for (i = 0; i < 16; i++) {
        e = &r_fx[i];
        e->period = fx_period[i];
        e->expiry = fx_expiry[i];
        e->arg = fx_arg[i];
        e->sub = 0;
        e->active = fx_active[i];
    }
    fx_due();
}

/* ArmEffect (1414:05A4): effect `idx` armed (or not) and due a period from now */
void r_arm(u8 idx, u8 active)
{
    struct REffect *e;

    e = &r_fx[idx];
    e->active = active;
    e->expiry = *K_TICKS + e->period;
    if (active != 0 && e->expiry < r_due) {
        r_due = e->expiry;
    }
}

static void run(u8 i, s16 arg)
{
    if (i >= 6 && i <= 11) {
        r_char_effects((u8)arg);
    } else if (i == 14) {
        r_decay();
    } else if (i >= 2 && i <= 5) {
        r_update_monsters((s8)arg);             /* UpdateMonsterGroup (1414:05DF), step N5d */
    } else if (i == 15) {
        r_monster_offsets();
    } else if (i == 1) {
        r_move_flights();                       /* MoveDDEffects (step N5e) */
    } else if (i == 12) {
        r_step_door(arg);                       /* StepDoor (step N6) */
    }
}

/* RunEffects: every armed effect whose expiry is before the clock runs, and is due again a period from now when
   its handler left it armed (from now, not from its expiry: a late effect does not run twice). The level's timer
   that follows (TickLevelScriptTimer) counts steps: N6's */
void r_effects(void)
{
    u8 i;
    u32 now;
    struct REffect *e;

    now = *K_TICKS;
    for (i = 0; i < 16; i++) {
        e = &r_fx[i];
        if (e->active != 0 && e->expiry < now) {
            run(i, e->arg);
            if (e->active != 0) {
                e->expiry = now + e->period;
            }
        }
    }
    fx_due();
}

/* the member's name (11 bytes, to the first 0) and a message after it */
void r_name_msg(u8 who, const char *s)
{
    char buf[12];
    u8 n;

    for (n = 0; n < 11 && G->chars[who].name[n] != 0; n++) {
        buf[n] = G->chars[who].name[n];
    }
    buf[n] = 0;
    k_msg(buf);
    k_msg(s);
}

/* ApplyCharEffect: a timer of kind `value` for the member, `interval` ticks from now, and its effect (6 + who) due
   by then. With the effect not armed: its period the interval, the timer in place 0, the effect armed. Else the
   effect's expiry pulled back to the timer's if later, and the timer in the first free place, or (first_empty) in
   the place already holding the kind, else the first free one. QUIRK 1414:0755: with first_empty, ten places
   taken and none of the kind, the place is -1, so the PC writes the time over the two words before the timers
   (CharRec +A9, the last two places of the inventory) and the kind over timers[9]'s top byte: the same here */
void r_char_effect(u8 who, u32 interval, s8 value, u8 first_empty)
{
    struct REffect *e;
    struct CharRec *rec;
    u32 time;
    u8 idx, i, found;
    s8 slot;

    idx = (u8)(who + 6);
    time = *K_TICKS + interval;
    e = &r_fx[idx];
    rec = &G->chars[who];
    if (e->active == 0) {
        e->period = interval;
        rec->timers[0] = time;
        rec->mD5[0] = value;
        r_arm(idx, 1);
        return;
    }
    if (e->expiry > time) {
        e->expiry = time;
    }
    if (time < r_due) {
        r_due = time;
    }
    if (first_empty == 0) {
        for (i = 0; i < 10; i++) {
            if (rec->timers[i] == 0) {
                rec->timers[i] = time;
                rec->mD5[i] = value;
                break;
            }
        }
        return;
    }
    found = 0;
    slot = -1;
    for (i = 0; i < 10 && found == 0; i++) {
        if (slot == -1 && rec->timers[i] == 0) {
            slot = (s8)i;
        }
        if (found == 0 && rec->mD5[i] == value) {
            slot = (s8)i;
            found = 1;
        }
    }
    if (slot == -1) {
        rec->items[25] = (s16)(u16)time;
        rec->items[26] = (s16)(u16)(time >> 16);
        rec->timers[9] = (rec->timers[9] & 0x00FFFFFFUL) | ((u32)(u8)value << 24);
        return;
    }
    rec->timers[(u8)slot] = time;
    rec->mD5[(u8)slot] = value;
}

/* SetCharEffectSlot: a hand ready again (modes 0 and 2 flip its bit of m1E), its result's label cleared (0 to 2),
   the member drawn again */
static void slot_effect(u8 who, u8 mode, u8 slot)
{
    struct CharRec *rec;

    if (mode > 2) {
        return;
    }
    rec = &G->chars[who];
    if (mode != 1) {
        rec->m1E = (s8)(rec->m1E ^ (s8)(1 << slot));
    }
    rec->lastAction[slot] = 0;
    r_redraw(who);
}

static const char s_strength[] = " no longer has giant strength.\r";
static const char s_poison[] = " feels the effects of poison!\r";
static const char s_paralysis[] = " is no longer paralyzed!\r";

/* the smallest timer the member has (0 none) */
static u32 soonest(struct CharRec *rec)
{
    u32 min;
    u8 i;

    min = 0xFFFFFFFFUL;
    for (i = 0; i < 10; i++) {
        if (rec->timers[i] < min && rec->timers[i] != 0) {
            min = rec->timers[i];
        }
    }
    return min;
}

/* RunCharEffects: each of the member's timers whose time has come, emptied and done by its kind: 0 and 1 a hand
   ready, 2 and 3 the hand's label cleared and its rest (36 ticks, 18 with haste: effect flag 8) begun, 4 and 5 the
   rest over, 6 the damage shown cleared, 7 giant strength over, 8 poison (5 points unless slowed, effect flag 80h,
   then again in 30 s; or over once cured), 9 paralysis over; a negative kind is a spell's end (r_expire_spell). Then the
   effect's period to the soonest timer left, or the effect disarmed */
void r_char_effects(u8 who)
{
    struct CharRec *rec;
    u32 now, min, value;
    u8 i;
    s8 type;

    rec = &G->chars[who];
    for (i = 0; i < 10; i++) {
        now = *K_TICKS;
        if (rec->timers[i] == 0 || rec->timers[i] > now) {
            continue;
        }
        rec->timers[i] = 0;
        type = rec->mD5[i];
        if (type < 0) {
            r_expire_spell((s8)-type, who);     /* ExpireSpellEffect (step N5f) */
            continue;
        }
        if (type == 0 || type == 1) {
            slot_effect(who, 0, (u8)type);
        } else if (type == 2 || type == 3) {
            slot_effect(who, 1, (u8)(type - 2));
            value = 0x24;
            if (rec->effectFlags & 8) {
                value >>= 1;
            }
            r_char_effect(who, value, (s8)(type + 2), 1);
        } else if (type == 4 || type == 5) {
            slot_effect(who, 2, (u8)(type - 4));
        } else if (type == 6) {
            rec->lastDamage = 0;
            r_redraw(who);
        } else if (type == 7) {
            r_name_msg(who, s_strength);
            rec->strength = rec->baseStrength;
            rec->strengthPct = rec->baseStrengthPct;
            k_info(who);
            if (*K_IMODE == 2) {
                r_redraw(who);
            }
        } else if (type == 8) {
            if (rec->status & 2) {
                if ((rec->effectFlags & 0x80) == 0) {
                    r_damage(who, 5);
                    r_name_msg(who, s_poison);
                }
                r_char_effect(who, 0x222, 8, 1);
            } else {
                rec->status &= (u8)~2;
                r_redraw(who);
            }
        } else if (type == 9) {
            if (rec->status & 4) {
                r_name_msg(who, s_paralysis);
                rec->status &= (u8)~4;
                r_redraw(who);
            }
        }
    }
    min = soonest(rec);
    if (min != 0xFFFFFFFFUL) {
        r_fx[who + 6].period = min - *K_TICKS;
    } else {
        r_fx[who + 6].period = min;
        r_arm((u8)(who + 6), 0);
    }
}

/* RearmCharEffects: each member's effect due at its soonest timer, or disarmed */
void r_rearm(void)
{
    u8 who;
    u32 min;
    struct REffect *e;

    for (who = 0; who < 6; who++) {
        if (!r_member_is((s8)who, 1)) {
            continue;
        }
        min = soonest(&G->chars[who]);
        e = &r_fx[who + 6];
        if (min != 0xFFFFFFFFUL) {
            e->period = min - *K_TICKS;
            r_arm((u8)(who + 6), 1);
        } else {
            e->period = min;
            r_arm((u8)(who + 6), 0);
        }
    }
}

/* ClearCharEffectSlot: the member's timers of kind `value` emptied, the effects armed again */
void r_clear_slot(u8 who, s8 value)
{
    struct CharRec *rec;
    u8 i;

    rec = &G->chars[who];
    for (i = 0; i < 10; i++) {
        if (rec->mD5[i] == value) {
            rec->mD5[i] = 0;
            rec->timers[i] = 0;
        }
    }
    r_rearm();
}

/* ClearPoisonEffect (the potion of cure poison; N5f's Neutralize Poison): not poisoned, not slowed, Slow Poison's
   timer (the spell -22h) emptied, the member drawn again. The poison's own timer stays: when it comes it finds the
   member cured and only draws it again (r_char_effects, kind 8) */
void r_clear_poison(u8 who)
{
    G->chars[who].status &= (u8)~2;
    G->chars[who].effectFlags &= ~0x80L;
    r_clear_slot(who, -0x22);
    r_redraw(who);
}

/* AdvanceCharTimers (LoadGame): a saved game keeps each timer as the ticks left; the clock added back, the effects
   armed. The kernel's clock starts at 1 at boot (r_enter), so a timer the save had due at once runs at the first
   pass, as after the PC's load */
void r_advance_timers(void)
{
    u8 who, j;
    struct CharRec *rec;

    for (who = 0; who < 6; who++) {
        rec = &G->chars[who];
        if (!r_member_is((s8)who, 1)) {
            continue;
        }
        for (j = 0; j < 10; j++) {
            if (rec->timers[j] != 0) {
                rec->timers[j] += *K_TICKS;
            }
        }
    }
    r_rearm();
}

/* DecayMemberState (effect 14, every 1,081 ticks): a point of food from each member with food, alive and above -10
   hit points; the food bar drawn again (DrawMemberFood: the inventory's, k_inv). QUIRK 1414:0C96: the PC skips a
   member for whom IsWearingRing(who, 2) is below 0, which it never is (it answers 1 or 0), so the ring of
   sustenance does nothing: the test is left out */
void r_decay(void)
{
    u8 who;
    struct CharRec *rec;

    for (who = 0; who < 6; who++) {
        rec = &G->chars[who];
        if (rec->food == 0 || (rec->status & 1) == 0 || rec->hp <= -10) {
            continue;
        }
        rec->food--;
        k_inv(who);
    }
}

static const char s_wiped[] = "All of your party has been defeated.  The minions of evil will be able to carry out "
                              "their plans unhindered!\r";

/* CheckPartyWiped: with no member alive and above 0 hit points, the end. The PC clears the lower part of the screen,
   prints the message there, waits for a key and returns to DOS; here the message goes to the message window and,
   after a key, the program starts again from the saved game (k_end) */
static void wiped(void)
{
    u8 n, alive;

    alive = 0;
    for (n = 0; n < 6; n++) {
        alive += r_member_is((s8)n, 5);
    }
    if (alive != 0) {
        return;
    }
    k_msg(s_wiped);
    k_end();
}

/* DamageCharacter: `amount` from a member alive and above -10: Aid's points (mE2) first lose it (QUIRK 0DE8:09FD:
   the PC's test that should keep them at 0 is a pointer's and never true), the hit points lose it and the amount is
   shown (lastDamage); at -10 the member is dead (hit points -10, no Aid, not invisible, only the alive bit kept).
   Armor's points (mDF) lose it too, and the armour class is made again when they run out (EndArmor). The block
   drawn again (with the inventory up the PC draws only the portrait, DrawMemberPortrait: here the party's table
   only, for the inventory's next drawing); the end when the party is gone; the damage cleared in 18 ticks (kind 6).
   The sounds (15h, 16h) are N8's */
void r_damage(u8 who, s16 amount)
{
    struct CharRec *rec;

    if (!r_member_is((s8)who, 3)) {
        return;
    }
    rec = &G->chars[who];
    if (rec->mE2 != 0) {
        rec->mE2 = (s8)(rec->mE2 - amount);
    }
    rec->hp = (s8)(rec->hp - amount);
    rec->lastDamage = (s8)amount;
    if (rec->hp <= -10) {
        rec->hp = -10;
        rec->mE2 = 0;
        rec->effectFlags &= ~4L;
        rec->status &= 1;
    }
    if (rec->mDF > 0) {
        rec->mDF = (s8)(rec->mDF - amount);
        if (rec->mDF <= 0) {
            rec->mDF = 0;
            r_armour_class((u8)rec->index);
        }
    }
    if (*K_IMODE == 0) {
        r_redraw(who);
    } else {
        k_member(who);
    }
    if (rec->hp <= -10) {
        wiped();
    }
    r_char_effect(who, 0x12, 6, 1);
}

static const char s_is[] = " is ";
static const char s_bang[] = "!\r";

/* ApplyStatusEffect: status bit `mask` (2 poisoned, 4 paralysed) for the member unless it is set already
   (skip_if_set) or its saving throw of kind `attack` succeeds; then its timer (kind `value`, `count` times 30 s)
   and "<name> is <text>!". The block is not drawn here: the PC's callers draw it */
void r_status_effect(u8 who, u8 mask, const char *text, s8 attack, u8 count, s8 value, u8 skip_if_set)
{
    struct CharRec *rec;

    rec = &G->chars[who];
    if ((rec->status & mask) != 0 && skip_if_set != 0) {
        return;
    }
    if (r_member_save(who, attack)) {
        return;
    }
    rec->status |= mask;
    r_char_effect(who, (u32)count * 0x222, value, 1);
    r_name_msg(who, s_is);
    k_msg(text);
    k_msg(s_bang);
}

/* the check of scripts/n1.sh (H_RUL 130, lua/n1.lua N1_TIMED): the clock and the timers on the party the save
   gave, from the random state the harness set. The clock set to 5000; member 0 given giant strength for 3 times 546
   ticks (ApplyItemEffect's case 1), member 1 poisoned (case 4: ApplyStatusEffect with its saving throw) and member 2
   poisoned and slowed (effect flag 80h), member 3 damaged by 3; then the clock forward in steps of 200 ticks to
   6800, the effects run at each (r_effects), member 1 cured at 6000 (ClearPoisonEffect). Into out, after each step
   (10 of them): each member's hit points, status, strength and food (two words); then the effects' table's armed
   bits and member 0's soonest timer's ticks left. The random state's high word returned; the host build does the
   same (tools/nrules.py check). The four members' fields the check reads or changes are set first (alive, 30 hit
   points, strength 16, food 50, no timers or effects), so the run before it does not matter; their names, classes,
   levels, races and constitutions are the save's */
static const char s_poisoned[] = "poisoned";

u16 r_ttest(u16 *out)
{
    u8 step, who, k;
    struct CharRec *rec;
    u16 bits;

    for (who = 0; who < 4; who++) {
        rec = &G->chars[who];
        rec->status = 1;
        rec->hp = 30;
        rec->maxHp = 30;
        rec->strength = 16;
        rec->baseStrength = 16;
        rec->strengthPct = 0;
        rec->baseStrengthPct = 0;
        rec->food = 50;
        rec->effectFlags = 0;
        rec->mDF = 0;
        rec->mE2 = 0;
        rec->lastDamage = 0;
        for (k = 0; k < 10; k++) {
            rec->timers[k] = 0;
            rec->mD5[k] = 0;
        }
    }
    *K_TICKS = 5000;
    r_fx_init();
    r_rearm();
    G->chars[0].strength = 0x16;
    G->chars[0].strengthPct = 0;
    r_char_effect(0, 3 * 0x222UL, 7, 1);
    r_status_effect(1, 2, s_poisoned, 0, 1, 8, 1);
    r_status_effect(2, 2, s_poisoned, 0, 1, 8, 1);
    G->chars[2].effectFlags |= 0x80;
    r_damage(3, 3);
    k = 0;
    for (step = 0; step < 10; step++) {
        *K_TICKS += 200;
        if (*K_TICKS == 6000) {
            r_clear_poison(1);
        }
        r_effects();
        for (who = 0; who < 4; who++) {
            rec = &G->chars[who];
            out[k++] = (u16)(((u16)(u8)rec->hp << 8) | rec->status);
            out[k++] = (u16)(((u16)(u8)rec->strength << 8) | rec->food);
        }
    }
    bits = 0;
    for (who = 0; who < 16; who++) {
        if (r_fx[who].active != 0) {
            bits |= (u16)(1 << who);
        }
    }
    out[k++] = bits;
    out[k++] = (u16)(soonest(&G->chars[0]) - *K_TICKS);
    return (u16)(r_seed >> 16);
}
