/* rest.c: Rest Party (step N5g, bank 3), src/EOV6.C: CampLoop (ovl6:0000) and its helpers FindMostWoundedMember
   (ovl6:07E2), ShowHoursRested (ovl6:0858), AreMonstersNear (ovl6:09D2), HasSpellsToRegain (ovl6:0A92); its box,
   ShowCampMessage (ovl6:0B9B), is ShowMessageBox's copy (camp.c r_box). Six passes an hour: each member's counter
   steps and a spent spell is gained or memorized once it has run long enough; the healers (with the party's yes) cast
   their healing on the most wounded; each hour the clock moves 7FF8h ticks, the poisoned lose 10 hit points; every
   eight a paladin's spell 18h comes back, the fed gain a hit point and the starving lose one every day. Rest ends
   when nothing is left to regain or heal, at a press, or when monsters come near */
#include "rules.h"

#define SHOWN 0
#define HIDDEN 2

static const char s_near[] = "\rYou can't rest here, monsters are near.";
static const char s_gained[] = " gained ";
static const char s_memorized[] = " memorized ";
static const char s_heals[] = " casts healing on ";
static const char s_dot[] = ".\r";
static const u8 s_hours[] = "Hours rested: ";

/* FindMostWoundedMember: the member below its maximum with the fewest hit points (plus one), 0 none */
static s8 most_wounded(void)
{
    s8 found;
    s16 lowest;
    u8 m;

    found = -1;
    lowest = 0x384;
    for (m = 0; m < 6; m++) {
        if (r_member_is((s8)m, 3) && G->chars[m].hp < G->chars[m].maxHp && G->chars[m].hp < lowest) {
            found = (s8)m;
            lowest = G->chars[m].hp;
        }
    }
    return (s8)(found + 1);
}

/* ShowHoursRested: with `draw`, window 10 cleared and framed on the screen on view, copied to the hidden one, the
   title (2Ah) on it; then "Hours rested: %-4d" on the hidden screen, on the fill, copied to the one on view */
static void hours_panel(s16 hours, u8 draw)
{
    char buf[24];
    u8 n;

    if (draw) {
        c_fill(SHOWN, CAMP_FILL, 0, 0, 175, 143);
        c_frame(SHOWN, 0, 0, 176, 144, 0, 0);
        c_copy(1, 0, 0, 22, 144);
        r_msg_text(SHOWN, 9, 8, 5, 0x2A);
    }
    r_copy((u8 *)buf, s_hours, 14);
    n = (u8)(14 + k_num(buf + 14, hours));
    while (n < 18) {
        buf[n++] = ' ';
    }
    buf[n] = 0;
    c_text(HIDDEN, 1, 0x0F, CAMP_FILL, 8, 0x14, (const u8 *)buf);
    c_copy(0, 1, 0x14, 0x12, 8);
    k_wait(10);
}

/* AreMonstersNear: objects 0 and 1 updated (quietly: no moves' sounds), then one within a step of the party */
static u8 near(void)
{
    u8 i;

    r_quiet = 1;                                /* gQuietMonsterUpdate */
    r_update_monsters(0);
    r_update_monsters(1);
    r_quiet = 0;
    for (i = 0; i < 30; i++) {
        if (r_distance(r_party_cell, r_mons[i].cell) < 2) {
            k_msg(s_near);
            return 1;
        }
    }
    return 0;
}

/* HasSpellsToRegain: a member with hit points and food who has a spent spell: a cleric's (or a class whose slot 4 test
   is not 0: QUIRK ovl6:0AD9, FindClassSlot(4) != 0, so every class but one with a paladin's first slot), a mage's with
   its spell book */
static u8 to_regain(void)
{
    u8 m, i;
    struct CharRec *rec;

    for (m = 0; m < 6; m++) {
        rec = &G->chars[m];
        if (rec->hp <= 0) {
            continue;
        }
        if (rec->food == 0) {
            continue;
        }
        if (r_class_slot(2, rec->classIndex) != -1 || r_class_slot(4, rec->classIndex) != 0) {
            for (i = 0; i < 30; i++) {
                if (rec->clericSpells[i] < 0) {
                    return 1;
                }
            }
        }
        if (r_class_slot(1, rec->classIndex) == -1) {
            continue;
        }
        if (r_find_carried(m, 0x1D, -1) == -1) {
            continue;
        }
        for (i = 0; i < 30; i++) {
            if (rec->mageSpells[i] < 0) {
                return 1;
            }
        }
    }
    return 0;
}

/* "<name><what><spell's name>.\r" (gSpells' names: a cleric's spell n is gClericSpells[n], gSpells[25 + n]) */
static void tell(u8 who, const char *what, s8 spell)
{
    char buf[64];
    u8 n;

    for (n = 0; n < 11 && G->chars[who].name[n] != 0; n++) {
        buf[n] = G->chars[who].name[n];
    }
    buf[n] = 0;
    k_msg(buf);
    k_msg(what);
    r_sname(spell, buf);
    k_msg(buf);
    k_msg(s_dot);
    k_wait(5);
}

/* memchr on a member's first six cleric slots */
static s8 *find6(s8 *p, s8 v)
{
    u8 k;

    for (k = 0; k < 6; k++) {
        if (p[k] == v) {
            return p + k;
        }
    }
    return 0;
}

static u8 has(const s8 *p, s8 v)
{
    u8 k;

    for (k = 0; k < 30; k++) {
        if (p[k] == v) {
            return 1;
        }
    }
    return 0;
}

/* a spent spell of `slots` gained (its sign turned) once the member's counter has run past the slot's level */
static u8 regain(u8 i, s8 *slots, u8 *counter, const char *what, s8 base)
{
    u8 member;

    for (member = 0; member < 30; member++) {
        if ((u8)(member / 6 + '0') >= *counter) {
            break;
        }
        if (*slots < 0) {
            *slots = (s8)-*slots;
            *counter = 0x30;
            tell(i, what, (s8)(base + *slots));
            return 1;
        }
        slots++;
    }
    return 0;
}

/* CampLoop: 1 when monsters are near at the start (the camp left); else `result`, the last AreMonstersNear's answer.
   QUIRK ovl6:07C9, 07D9: on the paths that end without the key test (the starving party stops, the injured not
   healed, a press) the PC returns and tests what its frame held; the decomp's port, and here, 0 */
u8 r_rest(void)
{
    u8 flag2, flag4, result, flag8, changed, tick, i, member;
    u8 counters[6];
    s8 *slots, found, *p;
    s16 heal, hours;
    struct CharRec *rec;

    flag2 = flag4 = result = 0;
    hours = 0;
    for (i = 0; i < 6; i++) {
        counters[i] = 0;
    }
    if (near()) {
        return 1;
    }
    c_frame(SHOWN, 0, 0, 176, 144, 0, 0);       /* DrawFramedPanel on window 10, BuildMenuButtons' */
    flag8 = 0;
    for (member = 0; member < 6; member++) {
        if (r_member_is((s8)member, 1)) {
            flag8 |= (u8)!r_member_is((s8)member, 0x10);
        }
    }
    if (flag8) {
        if (r_ask(0x3B) == 0) {
            return 0;
        }
    }
    found = most_wounded();
    if (found > 0) {
        for (member = 0; member < 6; member++) {
            rec = &G->chars[member];
            if (r_class_slot(2, rec->classIndex) == -1) {
                continue;
            }
            if (rec->hp <= 0) {
                continue;
            }
            if (rec->name[0] == 0) {
                continue;
            }
            if (rec->food == 0) {
                continue;
            }
            flag2 = r_ask(0x28);
            break;
        }
    }
    c_msgclear();
    found = most_wounded();
    tick = 0;
    hours_panel(hours, 1);
    for (;;) {
        tick++;
        for (i = 0; i < 6; i++) {
            rec = &G->chars[i];
            counters[i]++;
            if (rec->food == 0) {
                continue;
            }
            if (!r_member_is((s8)i, 5)) {
                continue;
            }
            regain(i, rec->clericSpells, &counters[i], s_gained, 25);
            if (r_find_carried(i, 0x1D, -1) == -1) {
                continue;
            }
            regain(i, rec->mageSpells, &counters[i], s_memorized, 0);
        }
        if (flag2 && found) {
            for (i = 0; i < 6; i++) {
                rec = &G->chars[i];
                if (r_class_slot(2, rec->classIndex) != -1) {
                    if (counters[i] >= '0'
                        && (has(rec->clericSpells, -2) || has(rec->clericSpells, -0x0F) || has(rec->clericSpells, -0x14))) {
                        break;
                    }
                    slots = rec->clericSpells;
                    for (member = 0; member < 30; member++) {
                        heal = 0;
                        if (*slots == 2) {
                            heal = r_roll(1, 8, 0);
                            *slots = (s8)-*slots;
                        } else if (*slots == 0x0F) {
                            heal = r_roll(2, 8, 1);
                            *slots = (s8)-*slots;
                        } else if (*slots == 0x14) {
                            heal = r_roll(3, 8, 3);
                            *slots = (s8)-*slots;
                        }
                        slots++;
                        if (heal) {
                            char buf[64];
                            u8 n;
                            struct CharRec *t;

                            counters[i] = 0;
                            found--;
                            t = &G->chars[(u8)found];
                            for (n = 0; n < 11 && rec->name[n] != 0; n++) {
                                buf[n] = rec->name[n];
                            }
                            buf[n] = 0;
                            k_msg(buf);
                            k_msg(s_heals);
                            for (n = 0; n < 11 && t->name[n] != 0; n++) {
                                buf[n] = t->name[n];
                            }
                            buf[n] = 0;
                            k_msg(buf);
                            k_msg(s_dot);
                            k_wait(5);
                            if (t->hp + heal > t->maxHp) {
                                t->hp = t->maxHp;
                            } else {
                                t->hp = (s8)(t->hp + heal);
                            }
                            found++;
                        }
                        if (found == 0) {
                            break;
                        }
                    }
                }
                if (found == 0) {
                    break;
                }
            }
        }
        if (tick == 6) {
            tick = 0;
            hours++;
            *K_TICKS += 0x7FF8L;
            hours_panel(hours, 0);
            for (member = 0; member < 6; member++) {
                if (!r_member_is((s8)member, 1)) {
                    continue;
                }
                if (r_member_is((s8)member, 0x10)) {
                    continue;
                }
                r_damage(member, 10);
                k_blocks();
                k_wait(16);                     /* WaitTicks(5) */
            }
            if (hours % 8 == 0) {
                changed = 0;
                for (member = 0; member < 6; member++) {
                    rec = &G->chars[member];
                    if (rec->classIndex == 2) {
                        p = find6(rec->clericSpells, -0x18);
                        if (p != 0) {
                            *p = 0x18;
                        } else if (find6(rec->clericSpells, 0x18) == 0) {
                            p = find6(rec->clericSpells, 0);
                            if (p != 0) {
                                *p = 0x18;      /* (the PC writes ds:0000 when none is free) */
                            }
                        }
                    }
                    if (!r_member_is((s8)member, 3)) {
                        continue;
                    }
                    if (rec->food != 0) {
                        if (rec->hp < rec->maxHp) {
                            rec->hp++;
                            r_redraw(member);
                            k_blocks();
                        }
                        /* IsWearingRing(member, 2) < 0, which it never is: the PC's food loss of 5 never runs */
                    } else if (hours % 24 == 0 && rec->hp > -10) {
                        r_damage(member, 1);
                        changed = 1;
                        r_redraw(member);
                        k_blocks();
                    }
                }
                if (changed) {
                    if (r_ask(0x2F) == 0) {
                        hours_panel(hours, 1);
                        flag4 = 0;
                        found = 0;
                        goto done;
                    }
                    hours_panel(hours, 1);
                }
                found = most_wounded();
            }
        }
        if (to_regain() == 0 && !flag4 && found) {
            flag4 = r_ask(0x29);
            hours_panel(hours, 1);
            if (!flag4) {
                goto done;
            }
        }
        if (!r_readkey()) {
            result = near();
            if ((to_regain() || ((flag4 || flag2) && found)) && !r_readkey() && result == 0) {
                continue;
            }
        }
done:
        if (!found && !result) {
            r_box(0x2B);
        }
        return result;
    }
}
