/* script.c: the level scripts (step N6a): src/E122E.C's driver RunCellScript (122E:1DA8) and its 26 opcodes
   (whitepaper 5.5), the party's move that runs the cells' scripts (MoveParty 122E:0001), the doors they open and close
   (OpenDoor 0154, CloseDoor 01D9, ToggleDoor 0271, and the door's step, effect 12: StepDoor 1414:03B4), and the level's
   timer (TickLevelScriptTimer 08E6:1410). A script is bytes of the level's unpacked INF file (gLevelInf: r_inf here),
   at the offset the INF's trigger table gives its cell (LoadLevel ovl3:0A7C ORs each entry's event mask into the
   cell's byte +4 and puts the offset at +7; here the table is searched instead, the same answer: the masks of every
   entry of the cell ORed, the last one's offset). Words in the INF are little-endian, read a byte at a time.

   Not yet: LOAD LEVEL (ECh, a level change: step N6b) and the overlay's panels (E6h, CharOverlay: N7) stop the
   script here and are counted (r_sfar), so level D leaves their records out; PLAY SOUND (F6h) is sound's (N8) */
#include "rules.h"

const u8 *r_inf;                                /* gLevelInf (ds:8DCA) */
s16 r_eval[30];                                 /* gEvalStack (ds:A95C, to ds:A998) */
s16 r_etop;                                     /* gEvalTop (ds:A9EE) */
u8 r_sdone;                                     /* gScriptDone (ds:A9EC) */
u16 r_sstack[10];                               /* gScriptStack (ds:F444): offsets in r_inf, not far pointers */
s16 r_sdepth;                                   /* gScriptStackDepth (ds:F50E) */
s16 r_scell;                                    /* gScriptCell (ds:B800) */
s16 r_strig;                                    /* gScriptTrigger (ds:FB36) */
u8 r_unread;                                    /* gUnreadScriptFlag (ds:FB76) */
s16 r_steps;                                    /* gStepCount (ds:F540) */
u8 r_tmode;                                     /* gLevelTimerMode (ds:F51B) */
u16 r_tperiod, r_tsteps;                        /* gLevelTimerPeriod (ds:F510), gLevelTimerSteps (ds:FB32) */
u32 r_deadline;                                 /* gDeadline (ds:F512) */
u8 r_attr1 = 0x0F, r_attr2 = 0x0C;              /* gTextAttr1, gTextAttr2 (ds:811D, ds:811B) */
u8 r_sfar;                                      /* (a level change or an overlay's panel reached: not done here) */

#ifdef RULES_HOST
long r_opcount[26], r_excount[39];              /* (level D's coverage: each opcode run; each expression byte: a
                                                   literal, then DAh to FFh) */
#endif

static const u8 launch_pos[8] = {2, 3, 0, 2, 1, 0, 3, 1};      /* gLaunchPositions (ds:5A40) */

static u16 w16(u16 at)
{
    return (u16)(r_inf[at] | (u16)r_inf[at + 1] << 8);
}

#define MAZE(c, s) (K_MAZE[(u16)(c) * 4 + (s)])

/* gLevelFlags[gCurLevel]: level 12's are gGameFlags (the word after the table) */
static u32 *level_flags(void)
{
    return (u32 *)((u8 *)G->hdr.levelFlags + (u16)G->hdr.curLevel * 4);
}

/* the party's facing, as the kernel and the state keep it */
static void set_dir(u8 d)
{
    *K_DIR = d;
    G->hdr.partyDir = d;
}

/* ArmEffectWith (1414:055B) for the door's effect, 12 */
static void arm_door(s16 cell, s8 sub)
{
    struct REffect *e;

    e = &r_fx[12];
    e->active = 1;
    e->expiry = *K_TICKS + e->period;
    e->arg = cell;
    e->sub = sub;
    if (e->expiry < r_due) {
        r_due = e->expiry;
    }
}

/* the side of a door's cell its door is on: 0 when side 0's kind is a door (gWallTypeFlags bit 3), else 1 */
static u8 door_side(s16 cell)
{
    return (K_FLAGS[MAZE(cell, 0)] & 8) ? 0 : 1;
}

/* StepDoor: the moving door one kind on, both its sides; at its end the effect disarmed. Its sounds are N8's */
void r_step_door(s16 cell)
{
    s8 sel;
    u8 slot, bits;

    sel = r_fx[12].sub;
    slot = door_side(cell);
    bits = K_FLAGS[MAZE(cell, slot)];
    if ((sel == -1 && (bits & 0x20)) || (sel == 1 && (bits & 0x10))) {
        r_arm(12, 0);
        return;
    }
    MAZE(cell, slot) += (u8)sel;
    MAZE(cell, slot + 2) += (u8)sel;
    r_now();                                    /* (its sound, N8's: the clock runs meanwhile) */
    r_in_view(cell);
}

void r_open_door(s16 cell)
{
    if (r_fx[12].active != 0) {
        if (r_fx[12].arg == cell) {
            r_fx[12].sub = 1;
        }
        return;
    }
    if (K_FLAGS[MAZE(cell, door_side(cell))] & 1) {
        return;
    }
    arm_door(cell, 1);
    r_step_door(cell);
    arm_door(cell, 1);
}

void r_close_door(s16 cell)
{
    if (r_count(cell) != 0) {
        return;
    }
    if (r_fx[12].active != 0) {
        if (r_fx[12].arg == cell) {
            r_fx[12].sub = -1;
        }
        return;
    }
    if ((K_FLAGS[MAZE(cell, door_side(cell))] & 1) == 0) {
        return;
    }
    arm_door(cell, -1);
    r_step_door(cell);
    arm_door(cell, -1);
}

/* ToggleDoor: side -1 the door's own; an open door shut unless a monster (an odd count) stands in it */
void r_toggle_door(s16 cell, s8 slot)
{
    s8 step;

    if (r_fx[12].active != 0) {
        if (r_fx[12].arg == cell) {
            r_fx[12].sub = (s8)-r_fx[12].sub;
        }
        return;
    }
    if (slot == -1) {
        slot = (s8)door_side(cell);
    }
    step = (K_FLAGS[MAZE(cell, slot)] & 1) ? -1 : 1;
    if (step == -1 && (r_count(cell) & 1)) {
        return;
    }
    arm_door(cell, step);
    r_step_door(cell);
    arm_door(cell, step);
}

/* MoveParty: the party to `cell`, the old cell's script run for leaving (2) and the new one's for entering (1), the
   monsters alerted round both, a step counted, the view to draw again, a line of the messages, the flights moved */
void r_move_party(s16 cell)
{
    s16 old;

    r_alert_all();
    old = r_party_cell;
    r_party_cell = cell;
    *K_CELL = (u16)cell;
    G->hdr.partyCell = cell;
    r_script(old, 2);
    r_script(cell, 1);
    r_alert_all();
    r_steps++;
    *K_VIEWDIRTY = 1;
    k_msg("\r");
    r_update_flights();
}

/* SpawnMonster (08E6:1505): into the first free record (hit points 0 or less), unless the cell has a monster */
static void spawn(s8 kind, s16 id, s8 frame, s8 orient, s8 b0, s8 m07, s8 type, s8 timer, s16 m12, s16 m14)
{
    u8 i;

    if (r_count(id) != 0) {
        return;
    }
    for (i = 0; i < 30; i++) {
        if (r_mons[i].hp <= 0) {
            r_init_monster(i, kind, id, frame, orient, b0, m07, type, timer, m12, m14);
            return;
        }
    }
}

/* DrainListItem (0BD2:04AA): the cell's items of `type` (-1 all) freed, the others put back in their order */
static void drain(s16 cell, s8 type)
{
    s16 item, start, saved;
    u8 first;

    item = r_heads[cell];
    if (item == 0) {
        return;
    }
    r_heads[cell] = 0;
    first = 1;
    start = item;
    while (item != start || first) {
        saved = item;
        item = G->items[saved].nextLink;
        G->items[saved].nextLink = 0;
        G->items[saved].prevLink = 0;
        if (G->items[saved].type == type || type == -1) {
            G->items[saved].key = -1;
            G->items[saved].level = 0;
        } else {
            r_insert_list(&r_heads[cell], cell, saved, G->items[saved].cellPos);
        }
        first = 0;
    }
}

/* IdentifyListItems (0BD2:040E) */
static void identify_list(s16 item)
{
    s16 start;
    u8 first;

    if (item == 0) {
        return;
    }
    first = 1;
    start = item;
    while (item != start || first) {
        G->items[item].flags |= 0x40;
        first = 0;
        item = G->items[item].nextLink;
    }
}

/* the IF's postfix expression (EvaluateScriptExpr 122E:147F) from `at`, to its EEh; its answer */
static s16 expr(u16 *at)
{
    u16 p, cell;
    u8 op, t, i, yes;
    s16 lhs, rhs, v;
    struct CharRec *rec;

    p = *at;
    while ((op = r_inf[p++]) != 0xEE) {
#ifdef RULES_HOST
        if (op < 0x80 || op >= 0xDA) {
            r_excount[op < 0x80 ? 0 : op - 0xDA + 1]++;
        }
#endif
        if (op < 0x80) {
            r_eval[r_etop++] = op;
            continue;
        }
        v = 0;
        switch (op) {
        case 0xE0:
            v = r_strig;
            break;
        case 0xED:
            v = (s16)*K_DIR;
            break;
        case 0xF7:
            v = (s8)MAZE(w16(p), 0);
            p += 2;
            break;
        case 0xF5:
            t = r_inf[p++];
            cell = w16(p);
            p += 2;
            v = r_scan_list(r_heads[cell], -1, (s8)t, 1);
            break;
        case 0xF3:
            v = r_count(w16(p)) & 1;
            p += 2;
            break;
        case 0xF2:
            cell = w16(p + 2);
            v = r_scan_list(r_heads[cell], (s16)w16(p), -1, 0);
            p += 4;
            break;
        case 0xF1:
            v = r_party_cell == (s16)w16(p);
            p += 2;
            break;
        case 0xF0:
            v = (G->hdr.gameFlags & (1UL << r_inf[p++])) != 0;
            break;
        case 0xEF:
            v = (*level_flags() & (1UL << r_inf[p++])) != 0;
            break;
        case 0xE7:
            lhs = r_get_item();
            t = r_inf[p++];
            v = t == 0xE1 ? G->items[lhs].type : (t == 0xF5 ? lhs : G->items[lhs].value);
            break;
        case 0xE9:
            t = r_inf[p++];
            v = (s8)MAZE(w16(p), t);
            p += 2;
            break;
        case 0xDD:
        case 0xDC:
            t = r_inf[p++];
            yes = 0;
            for (i = 0; i < 6; i++) {
                rec = &G->chars[i];
                if ((rec->status & 1) && (op == 0xDD ? (u8)(rec->race >> 1) == t
                                                     : (g_class_bits[(u8)rec->classIndex] & t) != 0)) {
                    yes = 1;
                    break;
                }
            }
            v = yes;
            break;
        case 0xDB:
            v = r_roll((s8)r_inf[p], (s8)r_inf[p + 1], (s8)r_inf[p + 2]);
            p += 3;
            break;
        case 0xDA:
            yes = 0;
            for (i = 0; i < 6; i++) {
                if ((G->chars[i].status & 1) && (G->chars[i].effectFlags & 4) == 0) {
                    yes = 1;
                    break;
                }
            }
            v = !yes;
            break;
        default:
            if (op >= 0xF8) {                   /* the binary operators: the right operand on top */
                rhs = r_eval[--r_etop];
                lhs = r_eval[--r_etop];
                switch (op) {
                case 0xFF:
                    v = lhs == rhs;
                    break;
                case 0xFE:
                    v = lhs != rhs;
                    break;
                case 0xFD:
                    v = lhs < rhs;
                    break;
                case 0xFC:
                    v = lhs <= rhs;
                    break;
                case 0xFB:
                    v = lhs > rhs;
                    break;
                case 0xFA:
                    v = lhs >= rhs;
                    break;
                case 0xF9:
                    v = lhs != 0 && rhs != 0;
                    break;
                default:
                    v = lhs != 0 || rhs != 0;
                    break;
                }
                break;
            }
            continue;                           /* a byte the table has not: nothing */
        }
        r_eval[r_etop++] = v;
    }
    *at = p;
    return r_eval[--r_etop];
}

/* MoveCarriedItemOp (122E:0E9B): a small item (its picture's size 15 or more) of the member (-1 a random one, the
   next living from there) from a random place on, into the cell's list, unless the member's inventory is up */
static void steal(s8 who, s16 cell, s8 tag)
{
    u8 count, idx;
    s16 item;

    if (who == -1) {
        who = (s8)r_roll(1, 6, -1);
    }
    while (G->chars[who].status == 0) {
        if (++who > 5) {
            who = 0;
        }
    }
    if (*K_IMODE != 0 && *K_SEL == (u8)who) {
        return;
    }
    item = 0;
    idx = (u8)r_roll(1, 0x1B, 0);
    for (count = 0; count < 0x1B; count++) {
        if ((*K_IMODE != 0 || idx > 1) && idx != 0x10) {
            item = G->chars[who].items[idx];
            if (item != 0 && g_icon_pic[(u8)G->items[item].icon] >= 0x0F) {
                break;
            }
        }
        if (++idx >= 0x1B) {
            idx = 0;
        }
    }
    if (count < 0x1B && item != 0) {
        G->chars[who].items[idx] = 0;
        r_insert_list(&r_heads[cell], cell, item, tag);
    }
}

/* one opcode at `p` (past its byte): the next opcode's place */
static u16 op(u8 o, u16 p)
{
    u8 t, a, b, i;
    s8 s;
    s16 cell, src, item, n;
    struct Monster *obj;
    struct Flight *fl;
    char buf[5];

#ifdef RULES_HOST
    r_opcount[0xFF - o]++;
#endif
    switch (o) {
    case 0xFF:                                  /* SetWallTypeOp */
        t = r_inf[p++];
        if (t == 0xF7) {
            cell = (s16)w16(p);
            a = r_inf[p + 2];
            p += 3;
            for (i = 0; i < 4; i++) {
                MAZE(cell, i) = a;
            }
        } else if (t == 0xE9) {
            cell = (s16)w16(p);
            MAZE(cell, r_inf[p + 2]) = r_inf[p + 3];
            p += 4;
        } else if (t == 0xED) {
            set_dir(r_inf[p++]);
        }
        break;
    case 0xFE:                                  /* ToggleWallTypeOp */
        t = r_inf[p++];
        if (t == 0xF7) {
            cell = (s16)w16(p);
            a = r_inf[p + 2];
            b = r_inf[p + 3];
            p += 4;
            if (MAZE(cell, 0) == a) {
                a = b;
            }
            for (i = 0; i < 4; i++) {
                MAZE(cell, i) = a;
            }
        } else if (t == 0xEA) {
            r_toggle_door((s16)w16(p), -1);
            p += 2;
        }
        break;
    case 0xFD:
        r_open_door((s16)w16(p));
        p += 2;
        break;
    case 0xFC:
        r_close_door((s16)w16(p));
        p += 2;
        break;
    case 0xFB:                                  /* SpawnMonsterOp: a byte not read, then the ten fields */
        spawn((s8)r_inf[p + 1], (s16)w16(p + 2), (s8)r_inf[p + 4], (s8)r_inf[p + 5], (s8)r_inf[p + 6],
              (s8)r_inf[p + 7], (s8)r_inf[p + 8], (s8)r_inf[p + 9], (s16)w16(p + 10), (s16)w16(p + 12));
        p += 14;
        break;
    case 0xFA:                                  /* TeleportOp */
        t = r_inf[p++];
        src = 0;
        if (t != 0xF1) {
            src = (s16)w16(p);
            p += 2;
        }
        cell = (s16)w16(p);
        p += 2;
        if (t == 0xE8) {
            r_move_party(cell);
        } else if (t == 0xF3) {
            for (i = 0; i < 30; i++) {
                obj = &r_mons[i];
                if (obj->cell == src) {
                    r_move_to(obj, cell, obj->cellPos);
                }
            }
        } else if (t == 0xF5) {
            while ((item = r_scan_list(r_heads[src], -1, -1, 0)) != 0) {
                s = G->items[item].cellPos;
                r_remove_list(&r_heads[src], 0, item);
                r_insert_list(&r_heads[cell], cell, item, s);
            }
            for (i = 0; i < 10; i++) {
                fl = &r_flights[i];
                if (fl->active == 1 && fl->cell == src) {
                    fl->cell = cell;
                }
            }
        }
        *K_VIEWDIRTY = 1;
        break;
    case 0xF9:                                  /* MoveCarriedItemOp */
        steal((s8)r_inf[p], (s16)w16(p + 1), (s8)r_inf[p + 3]);
        p += 4;
        break;
    case 0xF8:                                  /* ShowTextOp: the text in its two colours, then theirs again */
        n = (s16)p;
        while (r_inf[p] != 0) {
            p++;
        }
        p++;
        buf[0] = 6;
        buf[1] = (char)r_inf[p];
        buf[2] = 2;
        buf[3] = (char)r_inf[p + 1];
        buf[4] = 0;
        p += 2;
        k_msg(buf);
        k_msg((const char *)r_inf + n);
        buf[1] = (char)r_attr1;
        buf[3] = (char)r_attr2;
        k_msg(buf);
        k_msg("\r");
        break;
    case 0xF7:                                  /* SetFlagOp */
        t = r_inf[p++];
        if (t == 0xEF) {
            *level_flags() |= 1UL << r_inf[p++];
        } else if (t == 0xF0) {
            G->hdr.gameFlags |= 1UL << r_inf[p++];
        } else if (t == 0xF3) {
            a = r_inf[p];
            if (a < 30) {
                obj = &r_mons[a];
                obj->flags |= (u8)(1 << r_inf[p + 1]);
                obj->mode = 0;
            } else if (a == 30) {               /* QUIRK (level 3's 03B6h): record 30 is past gMonsters, at gLevelInf
                                                   (ds:8DCA): its mode (+08) is item 0's flags, its flags (+16h) item
                                                   1's (gItems, ds:8DD0) */
                G->items[0].flags = 0;
                G->items[1].flags |= (u8)(1 << r_inf[p + 1]);
            }
            p += 2;
        } else if (t == 0xE4) {
            r_unread = 1;
        }
        break;
    case 0xF6:                                  /* PlaySoundOp: the sound is N8's; the clock runs meanwhile */
        p += 3;
        r_now();
        break;
    case 0xF5:                                  /* ClearFlagOp */
        t = r_inf[p];
        a = r_inf[p + 1];
        p += 2;
        if (t == 0xEF) {
            *level_flags() &= ~(1UL << a);
        } else if (t == 0xF0) {
            G->hdr.gameFlags &= ~(1UL << a);
        }
        break;
    case 0xF4:                                  /* HealPartyMember */
        s = (s8)r_inf[p];
        a = r_inf[p + 1];
        p += 2;
        if (s == -1) {
            for (i = 0; i < 6; i++) {
                r_heal(i, (s8)a);
            }
        } else {
            r_heal((u8)s, (s8)a);
        }
        break;
    case 0xF3:                                  /* DamagePartyMember (QUIRK 122E:12CE: one member takes the count) */
        s = (s8)r_inf[p];
        a = r_inf[p + 1];
        b = r_inf[p + 2];
        t = r_inf[p + 3];
        p += 4;
        if (s == -1) {
            for (i = 0; i < 6; i++) {
                n = b != 0 ? r_roll((s8)a, (s8)b, (s8)t) : (s8)a;
                if (!r_wearing(i, 3)) {
                    r_damage(i, n);
                }
            }
        } else {
            if (b != 0) {
                r_roll((s8)a, (s8)b, (s8)t);
            }
            r_damage((u8)s, (s8)a);
        }
        break;
    case 0xF2:                                  /* JumpToScriptOffset */
        p = w16(p);
        break;
    case 0xF1:                                  /* ScriptStop */
        r_sdone = 1;
        break;
    case 0xF0:                                  /* PopScriptPointer */
        if (r_sdepth != 0) {
            p = r_sstack[--r_sdepth];
        }
        break;
    case 0xEF:                                  /* PushScriptPointer */
        if (r_sdepth < 10) {
            r_sstack[r_sdepth++] = p + 2;
            p = w16(p);
        } else {
            p += 2;
        }
        break;
    case 0xEE:                                  /* EvaluateScriptExpr: the IF */
        if (expr(&p) != 0) {
            p += 2;
        } else {
            p = w16(p);
        }
        break;
    case 0xED:                                  /* DrainItemOp */
        t = r_inf[p++];
        if (t == 0xFF) {
            item = r_get_item();                /* TakeItemFromSlot(0, -1): the pointer's item freed */
            G->items[item].key = -1;
            r_set_mouse_item(0);
        } else {
            drain((s16)w16(p), t == 0xFE ? -1 : (s8)t);
            p += 2;
        }
        break;
    case 0xEC:                                  /* LoadLevelOp: step N6b */
    case 0xE6:                                  /* CallOverlayOp: N7 */
        r_sfar = 1;
        r_sdone = 1;
        break;
    case 0xEB:                                  /* AddExperienceOp */
        if (r_inf[p++] == 0xE2) {
            r_party_xp((s16)w16(p));
            p += 2;
        }
        break;
    case 0xEA:                                  /* CreateItemOp */
        item = r_copy_item((s16)w16(p));
        cell = (s16)w16(p + 2);
        if (item != 0) {
            if (cell == -1 && G->hdr.mouseItem == 0) {
                r_set_mouse_item(item);
            } else if (cell >= 0) {             /* (with an item held, the PC puts it in the list before the
                                                   maze's, ds:B890: none of the INFs asks it) */
                r_insert_list(&r_heads[cell], cell, item, (s8)r_inf[p + 4]);
            }
        }
        p += 5;
        break;
    case 0xE9:                                  /* LaunchProjectileOp: a spell (DFh) or a copy of an item */
        t = r_inf[p];
        a = r_inf[p + 1];
        cell = (s16)w16(p + 3);
        b = r_inf[p + 5];
        i = r_inf[p + 6];
        p += 7;
        s = (s8)launch_pos[(u8)(b * 2 + i) & 7];
        if (t != 0xDF) {
            item = r_copy_item((s8)a);
            if (item != 0 && !r_add_flight(-1, item, cell, s, (s8)b, G->items[item].type)) {
                G->items[item].key = -1;
            }
        } else {
            t = (u8)r_cleric_mode;
            r_cleric_mode = 0;
            r_start_effect(-1, a, cell, s, (s8)b);
            r_cleric_mode = (s8)t;
        }
        break;
    case 0xE8:                                  /* TurnOp */
        t = r_inf[p];
        a = r_inf[p + 1];
        p += 2;
        if (t == 0xF1) {
            set_dir((u8)((*K_DIR + a) & 3));
            *K_VIEWDIRTY = 1;
        } else if (t == 0xF5) {
            for (i = 0; i < 10; i++) {
                fl = &r_flights[i];
                if (fl->active != 0 && fl->cell == r_scell) {
                    fl->dir = (s8)((fl->dir + a) & 3);
                }
            }
        }
        break;
    case 0xE7:                                  /* IdentifyItemsOp */
        cell = (s16)w16(p);
        p += 2;
        if (cell == r_party_cell) {
            for (i = 0; i < 6; i++) {
                if (G->chars[i].status & 1) {
                    for (a = 0; a < 0x1B; a++) {
                        item = G->chars[i].items[a];
                        if (item != 0) {
                            G->items[item].flags |= 0x40;
                        }
                    }
                    identify_list(G->chars[i].items[16]);
                }
            }
        }
        identify_list(r_heads[cell]);
        break;
    }
    return p;
}

/* RunCellScript: the cell's script, if it has one and listens for `mode` (its mask's bits 3 to 7 shifted down, with
   20h, 40h and 80h always), run to its END */
void r_script(s16 cell, u8 mode)
{
    u16 n, p, at, off;
    u8 mask, o;

    off = 0;
    mask = 0;
    at = w16(0);
    n = w16(at);
    for (at += 2; n != 0; n--, at += 5) {
        if ((s16)w16(at) == cell) {
            mask |= r_inf[at + 2];
            off = w16(at + 3);
        }
    }
    if (off == 0 || (mode & (u8)(((mask & 0xF8) >> 3) | 0xE0)) == 0) {
        return;
    }
    r_unread = 0;
    r_scell = cell;
    r_strig = mode;
    r_sdone = 0;
    p = off;
    do {
        o = r_inf[p++];
        if (o >= 0xE6) {
            p = op(o, p);
        }
    } while (!r_sdone);
}

/* TickLevelScriptTimer: the level's timer (1 by the clock, 2 by the party's steps, 3 either: QUIRK 08E6:1410, mode 3
   fires while the deadline is still ahead) runs cell 0's script (20h); with every monster record but the first
   alive, the first one more than three cells from the party dies */
void r_level_timer(void)
{
    u8 i, any;

    if (r_tmode == 1 && r_deadline < *K_TICKS) {
        goto fire;
    }
    if (r_tmode == 2 && r_steps >= (s16)r_tsteps) {
        goto fire;
    }
    if (r_tmode == 3 && (r_steps >= (s16)r_tsteps || r_deadline >= *K_TICKS)) {
        goto fire;
    }
    return;
fire:
    r_script(0, 0x20);
    any = 0;
    for (i = 1; i < 30; i++) {
        any += r_mons[i].hp <= 0;
    }
    if (any == 0) {
        for (i = 1; i < 30; i++) {
            if (r_distance(r_mons[i].cell, r_party_cell) > 3) {
                r_kill_monster(&r_mons[i]);
                break;
            }
        }
    }
    r_deadline = *K_TICKS + r_tperiod;
    r_steps = 0;
}
