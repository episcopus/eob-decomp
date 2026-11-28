/* script.c: the level scripts (step N6a): src/E122E.C's driver RunCellScript (122E:1DA8) and its 26 opcodes
   (whitepaper 5.5), the party's move that runs the cells' scripts (MoveParty 122E:0001), the doors they open and close
   (OpenDoor 0154, CloseDoor 01D9, ToggleDoor 0271, and the door's step, effect 12: StepDoor 1414:03B4), and the level's
   timer (TickLevelScriptTimer 08E6:1410). A script is bytes of the level's unpacked INF file (gLevelInf: r_inf here),
   at the offset the INF's trigger table gives its cell (LoadLevel ovl3:0A7C ORs each entry's event mask into the
   cell's byte +4 and puts the offset at +7; here the table is searched instead, the same answer: the masks of every
   entry of the cell ORed, the last one's offset). Words in the INF are little-endian, read a byte at a time.

   Not yet: the overlay's panels (E6h, CharOverlay: N7) stop the script here and are counted (r_sfar), so level D
   leaves their records out; PLAY SOUND (F6h) is sound's (N8). LOAD LEVEL (ECh) since step N6c */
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
#ifdef RULES_HOST
u8 r_attr1 = 0x0F, r_attr2 = 0x0C;              /* gTextAttr1, gTextAttr2 (ds:811D, ds:811B) */
#else
#define r_attr1 0x0F                            /* (the CoCo's rules have no initialised variables: the PC's two keep */
#define r_attr2 0x0C                            /* these values but while its message code runs, src/E1C0E.C) */
#endif
u8 r_sfar;                                      /* (a level change or an overlay's panel reached: not done here) */

#ifdef RULES_HOST
long r_opcount[26], r_excount[39];              /* (level D's coverage: each opcode run; each expression byte: a
                                                   literal, then DAh to FFh) */
#endif

static char r_stext[96];
static u8 r_stest_on;                           /* (r_stest runs: LOAD LEVEL makes its own trip) */                        /* (a ShowText's text, out of the INF) */

static const u8 launch_pos[8] = {2, 3, 0, 2, 1, 0, 3, 1};      /* gLaunchPositions (ds:5A40) */

#ifdef RULES_HOST
#define IB(at) r_inf[at]
#else
/* (step N6) the INF on the card: LEVMON.BIN's sectors after the twelve levels' monsters, 18 a level, each holding 436
   of its bytes (k_mread's sector: tools/nrules.py levmon); the one last read kept in r_sec, which the level's
   monsters are read through too (mlevel.c, which then clears r_sec_level) */
u8 r_sec[436];
u8 r_sec_level;                                 /* the level whose INF r_sec holds a part of (0: none) */
static u16 ibase;                               /* and the INF's offset of its first byte */

static u8 ib(u16 at)
{
    u8 k;

    if (r_sec_level != (u8)G->hdr.curLevel || (u16)(at - ibase) >= 436) {
        k = (u8)(at / 436);
        ibase = (u16)k * 436;
        r_sec_level = (u8)G->hdr.curLevel;
        r_sec[0] = (u8)(13 + (r_sec_level - 1) * 18 + k);
        k_mread(r_sec);
    }
    return r_sec[at - ibase];
}
#define IB(at) ib(at)
#endif

static u16 w16(u16 at)
{
    return (u16)(IB(at) | (u16)IB(at + 1) << 8);
}

/* the place in the INF a script reads next (each RunCellScript's own: r_script keeps the caller's), a byte and a word
   read from it */
static u16 ip;

static u8 nb(void)
{
    return IB(ip++);
}

static u16 nw(void)
{
    u16 v;

    v = nb();
    return v | (u16)nb() << 8;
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

/* (step N6c) the kernel's part of a level change (src/kern/menu.asm mlvl, through k_camp): 20 the level's state to
   LEVELS.TMP on the card, 21 back from it (the walls into the level's maze, the monsters into r_mons), 22 the level's
   pack loaded. The host build's: src/rules/host/main.c */
#ifndef RULES_HOST
static u8 lvb[4];

void k_lstate(u8 op, u8 level)
{
    lvb[0] = op;
    lvb[1] = level;
    lvb[2] = (u8)((u16)r_mons >> 8);
    lvb[3] = (u8)(u16)r_mons;
    k_camp(lvb);
}

#define K_IREQ ((u8 *)0x19D1)                   /* (keys.c's: the right part drawn again) */
#define K_ICUR ((u8 *)0x19D3)
#endif

/* ResetLevel (ovl3:19F7): the monsters' swings stopped, the things in flight dropped where they are, the moving door
   stepped to its end */
static void reset_level(void)
{
    u8 i, slot;
    s8 sel;
    s16 cell;
    struct Flight *fl;

    for (i = 0; i < 30; i++) {
        r_mons[i].attackFrame = 0;
    }
    for (i = 0; i < 10; i++) {
        fl = &r_flights[i];
        if (fl->active == 1) {
            G->items[fl->item].cellPos &= 3;
            fl->active = 0;
        }
        if (fl->active == 2) {
            fl->active = 0;
        }
    }
    if (r_fx[12].active != 0) {
        cell = r_fx[12].arg;
        sel = r_fx[12].sub;
        slot = door_side(cell);
        while ((K_FLAGS[MAZE(cell, slot)] & 0x30) == 0) {
            MAZE(cell, slot) += (u8)sel;
            MAZE(cell, slot + 2) += (u8)sel;
        }
        r_fx[12].active = 0;
    }
}

/* LoadLevelOp (122E:1AAB): the inventory or the spell panel put away, the party's cell and facing set, the level
   reset and its state saved (SaveLevelState ovl3:11AF: gSavedLevels), level `n` loaded (LoadLevel ovl3:0A7C: the
   pack the kernel's, r_level the rules'), MoveParty to the cell there, and the script ended */
static void load_level(u8 n, s16 cell, u8 dir)
{
#ifndef RULES_HOST
    if (*K_IMODE != 0) {                        /* RestorePortraitPanel */
        *K_IMODE = 0;
        *K_ICUR = 0;
        *K_IREQ = 1;
    }
    if (*K_SMODE == 1) {                        /* RedrawPartyPanel */
        r_spell_close();
    }
#endif
    G->hdr.partyCell = cell;
    r_party_cell = cell;
    *K_CELL = (u16)cell;
    if (dir != 0xFF) {
        set_dir(dir);
    }
    reset_level();
    k_lstate(20, (u8)G->hdr.curLevel);
    G->hdr.savedLevels |= (u16)(1 << (G->hdr.curLevel - 1));
    k_lstate(22, n);
    r_level(n);
    r_move_party(cell);
    r_sdone = 1;
}

/* LoadLevel's (ovl3:0A7C) rules, level `n` entered once its pack is in (k_lstate 22; the kernel's for N, P and the
   boot): the level and the clock (stopped meanwhile), the party's place; a level gSavedLevels has, its walls and
   monsters from LEVELS.TMP (LoadMaze's LoadLevelState ovl3:1147, step N6c), else the file's monsters (mlevel.c); its
   timer and triggers; the cells' lists made again from the item records (RebuildItemList: each item of the level on
   a cell, in item order) and the view's (floor.c r_post, step N5b6). Out of floor.c into bank 9 since step N6c */
void r_level(u8 n)
{
    u16 k;
    u8 saved;
    struct ItemRecord *rec;

    G->hdr.curLevel = n;
    *K_CLK |= 2;                                /* the load's time not the game's (LoadLevel stops the clock) */
    r_party_cell = (s16)*K_CELL;
    saved = (u8)((G->hdr.savedLevels >> (n - 1)) & 1);
    if (saved) {
        k_lstate(21, n);
    }
    r_mlevel(n, saved);
    r_script_level();
    for (k = 0; k < 1024; k++) {
        r_heads[k] = 0;
    }
    for (k = 0; k < 500; k++) {
        rec = &G->items[k];
        if (rec->level == (s8)n && rec->key > 0) {
            r_insert_list(&r_heads[rec->key & 1023], rec->key, (s16)k, rec->cellPos);
        }
    }
    r_post();
    *K_VIEWDIRTY = 0;                           /* (the kernel draws the level's first view after this) */
}

/* MoveParty: the party to `cell`, the old cell's script run for leaving (2) and the new one's for entering (1), the
   monsters alerted round both, a step counted, the view to draw again, a line of the messages, the flights moved */
static u8 move(s16 cell)
{
    s16 old;
    u8 ran;

    r_alert_all();
    old = r_party_cell;
    r_party_cell = cell;
    *K_CELL = (u16)cell;
    G->hdr.partyCell = cell;
    ran = r_script(old, 2);
    ran |= r_script(cell, 1);
    r_alert_all();
    r_steps++;
    return ran;
}

void r_move_party(s16 cell)
{
    move(cell);
    *K_VIEWDIRTY = 1;
    k_msg("\r");
    r_update_flights();
}

/* (step N6) the kernel's step (src/kern/n1.asm step: StepIfOpen, MoveParty's new line, the view drawn): the rest of
   MoveParty, the view drawn again only when a script ran */
void r_kernel_move(s16 cell)
{
    if (move(cell)) {
        *K_VIEWDIRTY = 1;
    }
    r_update_flights();
}

/* SpawnMonsterOp (122E:0B8D): a byte not read, then the ten fields; SpawnMonster (08E6:1505) into the first free
   record (hit points 0 or less), unless the cell has a monster */
static void spawn(void)
{
    s8 kind, frame, orient, b0, m07, type, timer;
    s16 id, m12, m14;
    u8 i;

    nb();
    kind = (s8)nb();
    id = (s16)nw();
    frame = (s8)nb();
    orient = (s8)nb();
    b0 = (s8)nb();
    m07 = (s8)nb();
    type = (s8)nb();
    timer = (s8)nb();
    m12 = (s16)nw();
    m14 = (s16)nw();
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

/* the IF's postfix expression (EvaluateScriptExpr 122E:147F) from ip, to its EEh; its answer */
static s16 expr(void)
{
    u8 op, t, i, yes;
    s16 lhs, rhs, v;
    struct CharRec *rec;

    while ((op = nb()) != 0xEE) {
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
            v = (s8)MAZE(nw(), 0);
            break;
        case 0xF5:
            t = nb();
            v = r_scan_list(r_heads[nw()], -1, (s8)t, 1);
            break;
        case 0xF3:
            v = r_count((s16)nw()) & 1;
            break;
        case 0xF2:
            lhs = (s16)nw();
            v = r_scan_list(r_heads[nw()], lhs, -1, 0);
            break;
        case 0xF1:
            v = r_party_cell == (s16)nw();
            break;
        case 0xF0:
            v = (G->hdr.gameFlags & (1UL << nb())) != 0;
            break;
        case 0xEF:
            v = (*level_flags() & (1UL << nb())) != 0;
            break;
        case 0xE7:
            lhs = r_get_item();
            t = nb();
            v = t == 0xE1 ? G->items[lhs].type : (t == 0xF5 ? lhs : G->items[lhs].value);
            break;
        case 0xE9:
            t = nb();
            v = (s8)MAZE(nw(), t);
            break;
        case 0xDD:
        case 0xDC:
            t = nb();
            yes = 0;
            for (i = 0; i < 6; i++) {
                rec = &G->chars[i];
                if ((rec->status & 1) && (op == 0xDD ? (u8)(rec->race >> 1) == t
                                                     : ((u8)r_class_bits((u8)rec->classIndex) & t) != 0)) {
                    yes = 1;
                    break;
                }
            }
            v = yes;
            break;
        case 0xDB:
            t = nb();
            i = nb();
            yes = nb();
            v = r_roll((s8)t, (s8)i, (s8)yes);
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
            if (item != 0 && r_icon_pic((u8)G->items[item].icon) >= 0x0F) {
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

/* one opcode, its operands from ip (past its byte), ip left at the next */
static void op(u8 o)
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
        t = nb();
        if (t == 0xF7) {
            cell = (s16)nw();
            a = nb();
            for (i = 0; i < 4; i++) {
                MAZE(cell, i) = a;
            }
        } else if (t == 0xE9) {
            cell = (s16)nw();
            a = nb();
            MAZE(cell, a) = nb();
        } else if (t == 0xED) {
            set_dir(nb());
        }
        break;
    case 0xFE:                                  /* ToggleWallTypeOp */
        t = nb();
        if (t == 0xF7) {
            cell = (s16)nw();
            a = nb();
            b = nb();
            if (MAZE(cell, 0) == a) {
                a = b;
            }
            for (i = 0; i < 4; i++) {
                MAZE(cell, i) = a;
            }
        } else if (t == 0xEA) {
            r_toggle_door((s16)nw(), -1);
        }
        break;
    case 0xFD:
        r_open_door((s16)nw());
        break;
    case 0xFC:
        r_close_door((s16)nw());
        break;
    case 0xFB:                                  /* SpawnMonsterOp */
        spawn();
        break;
    case 0xFA:                                  /* TeleportOp */
        t = nb();
        src = 0;
        if (t != 0xF1) {
            src = (s16)nw();
        }
        cell = (s16)nw();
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
        s = (s8)nb();
        cell = (s16)nw();
        steal(s, cell, (s8)nb());
        break;
    case 0xF8:                                  /* ShowTextOp: the text in its two colours, then theirs again */
        for (n = 0; (r_stext[n] = (char)nb()) != 0; n++) {
            if (n == (s16)sizeof r_stext - 1) { /* (the INFs' longest is 81) */
                r_stext[n] = 0;
                while (nb() != 0) {
                }
                break;
            }
        }
        buf[0] = 6;
        buf[1] = (char)nb();
        buf[2] = 2;
        buf[3] = (char)nb();
        buf[4] = 0;
        k_msg(buf);
        k_msg(r_stext);
        buf[1] = (char)r_attr1;
        buf[3] = (char)r_attr2;
        k_msg(buf);
        k_msg("\r");
        break;
    case 0xF7:                                  /* SetFlagOp */
        t = nb();
        if (t == 0xEF) {
            *level_flags() |= 1UL << nb();
        } else if (t == 0xF0) {
            G->hdr.gameFlags |= 1UL << nb();
        } else if (t == 0xF3) {
            a = nb();
            b = nb();
            if (a < 30) {
                obj = &r_mons[a];
                obj->flags |= (u8)(1 << b);
                obj->mode = 0;
            } else if (a == 30) {               /* QUIRK (level 3's 03B6h): record 30 is past gMonsters, at gLevelInf
                                                   (ds:8DCA): its mode (+08) is item 0's flags, its flags (+16h) item
                                                   1's (gItems, ds:8DD0) */
                G->items[0].flags = 0;
                G->items[1].flags |= (u8)(1 << b);
            }
        } else if (t == 0xE4) {
            r_unread = 1;
        }
        break;
    case 0xF6:                                  /* PlaySoundOp: the sound is N8's; the clock runs meanwhile */
        ip += 3;
        r_now();
        break;
    case 0xF5:                                  /* ClearFlagOp */
        t = nb();
        a = nb();
        if (t == 0xEF) {
            *level_flags() &= ~(1UL << a);
        } else if (t == 0xF0) {
            G->hdr.gameFlags &= ~(1UL << a);
        }
        break;
    case 0xF4:                                  /* HealPartyMember */
        s = (s8)nb();
        a = nb();
        if (s == -1) {
            for (i = 0; i < 6; i++) {
                r_heal(i, (s8)a);
            }
        } else {
            r_heal((u8)s, (s8)a);
        }
        break;
    case 0xF3:                                  /* DamagePartyMember (QUIRK 122E:12CE: one member takes the count) */
        s = (s8)nb();
        a = nb();
        b = nb();
        t = nb();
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
        ip = nw();
        break;
    case 0xF1:                                  /* ScriptStop */
        r_sdone = 1;
        break;
    case 0xF0:                                  /* PopScriptPointer */
        if (r_sdepth != 0) {
            ip = r_sstack[--r_sdepth];
        }
        break;
    case 0xEF:                                  /* PushScriptPointer */
        if (r_sdepth < 10) {
            r_sstack[r_sdepth++] = ip + 2;
            ip = nw();
        } else {
            ip += 2;
        }
        break;
    case 0xEE:                                  /* EvaluateScriptExpr: the IF */
        if (expr() != 0) {
            ip += 2;
        } else {
            ip = nw();
        }
        break;
    case 0xED:                                  /* DrainItemOp */
        t = nb();
        if (t == 0xFF) {
            item = r_get_item();                /* TakeItemFromSlot(0, -1): the pointer's item freed */
            G->items[item].key = -1;
            r_set_mouse_item(0);
        } else {
            drain((s16)nw(), t == 0xFE ? -1 : (s8)t);
        }
        break;
    case 0xEC:                                  /* LoadLevelOp (step N6c): a byte not read, the level, the cell, the
                                                   facing (0FFh: kept) */
        nb();
        a = nb();
        cell = (s16)nw();
        t = nb();
        if (r_stest_on) {                       /* (the harness's check: its own trip, r_stest) */
            r_sfar = 1;
            r_sdone = 1;
            break;
        }
        load_level(a, cell, t);
        break;
    case 0xE6:                                  /* CallOverlayOp: the event panels are N7's; 10, the manual's word
                                                   (FindWordPanel ovl2:09ED, on level 1's stairs), is not asked on the
                                                   CoCo: its pick is drawn, as if answered */
        if (nb() == 10) {
            r_roll(1, 0x1E, -1);
            break;
        }
        r_sfar = 1;
        r_sdone = 1;
        break;
    case 0xEB:                                  /* AddExperienceOp */
        if (nb() == 0xE2) {
            r_party_xp((s16)nw());
        }
        break;
    case 0xEA:                                  /* CreateItemOp */
        item = r_copy_item((s16)nw());
        cell = (s16)nw();
        t = nb();
        if (item != 0) {
            if (cell == -1 && G->hdr.mouseItem == 0) {
                r_set_mouse_item(item);
            } else if (cell >= 0) {             /* (with an item held, the PC puts it in the list before the
                                                   maze's, ds:B890: none of the INFs asks it) */
                r_insert_list(&r_heads[cell], cell, item, (s8)t);
            }
        }
        break;
    case 0xE9:                                  /* LaunchProjectileOp: a spell (DFh) or a copy of an item */
        t = nb();
        a = nb();
        nb();
        cell = (s16)nw();
        b = nb();
        i = nb();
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
        t = nb();
        a = nb();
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
        cell = (s16)nw();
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
}

#ifndef RULES_HOST
u8 r_trig[524];                                 /* (step N6) the level's trigger table, out of its INF at its entry */
#endif

/* the level entered (r_level): LoadLevel's (ovl3:0A7C) part of it here: the level's timer from its INF's header (the
   mode at 2Ah, the period and the steps after it: gLevelTimerMode, gLevelTimerPeriod, gLevelTimerSteps), its deadline
   and the step count; and (the CoCo) the trigger table copied out of the card's INF (the largest, level 5's, is 522
   bytes) */
void r_script_level(void)
{
#ifdef RULES_HOST
    if (r_inf == 0) {                           /* (level D's records of a level whose INF it has not) */
        return;
    }
#endif
    r_tmode = IB(0x2A);
    r_tperiod = w16(0x2B);
    r_tsteps = w16(0x2D);
    r_deadline = *K_TICKS + r_tperiod;
    r_steps = 0;
#ifndef RULES_HOST
    {
    u16 t, n, k;

    t = w16(0);
    n = 2 + 5 * w16(t);
    if (n > sizeof r_trig) {
        n = 2;
        r_trig[0] = r_trig[1] = 0;
    }
    for (k = 0; k < n; k++) {
        r_trig[k] = IB(t + k);
    }
    }
#endif
}

/* RunCellScript: the cell's script, if it has one and listens for `mode` (its mask's bits 3 to 7 shifted down, with
   20h, 40h and 80h always), run to its END; 1 when it ran */
u8 r_script(s16 cell, u8 mode)
{
    u16 n, p, off;
    u8 mask, o;
    const u8 *t;

    off = 0;
    mask = 0;
#ifdef RULES_HOST
    if (r_inf == 0) {                           /* (level D: a record of a level whose INF it has not) */
        return 0;
    }
    t = r_inf + w16(0);
#else
    t = r_trig;
#endif
    n = (u16)(t[0] | (u16)t[1] << 8);
    for (t += 2; n != 0; n--, t += 5) {
        if ((s16)(t[0] | (u16)t[1] << 8) == cell) {
            mask |= t[2];
            off = (u16)(t[3] | (u16)t[4] << 8);
        }
    }
    if (off == 0 || (mode & (u8)(((mask & 0xF8) >> 3) | 0xE0)) == 0) {
        return 0;
    }
    r_unread = 0;
    r_scell = cell;
    r_strig = mode;
    r_sdone = 0;
    p = ip;                                     /* (a script run by one: the caller's place kept) */
    ip = off;
    do {
        o = nb();
        if (o >= 0xE6) {
            op(o);
        }
    } while (!r_sdone);
    ip = p;
    return 1;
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

/* (step N6) the harness's check of the scripts (H_RUL 135: lua/n1.lua N1_STEST; tools/nrules.py stest against the host
   build's rules-host stest): on the level on view, with the clock stopped, the level entered again (r_level: its
   monsters from its file, its timer and triggers), the clock at 5000, the effects as at a start and nothing in flight;
   the INF read in order (the scripts' jumps read it out of order), its timer and trigger table; then, twice over,
   every trigger in each
   mode its mask has and in 40h, the members alive with 100 hit points before each, the party put on the cell for 1 and
   2 (level D's scene; LOAD LEVEL left out), then cell 0's script and the timer, then (step N6c) LoadLevelOp's trip to
   the next level and back. Out, words: the INF, the timer, the table, the scripts run,
   then sums of the maze, the monsters, the items, the flags and the carried item, the members (hit points, status,
   experience, items), the lists, the flights, the scripts' globals, and the party's cell. A sum weighs each byte by its four-byte group, so a word or a long reads the
   same in either byte order (by groups of 4 from the area's start, or of 2 for an array of words at an odd place). The clock is
   left at 0, so no effect falls due between two checks */
static u16 dsum(const void *v, u16 n, u8 sh)
{
    const u8 *p;
    u16 s, k;

    p = (const u8 *)v;
    s = 0;
    for (k = 0; k < n; k++) {
        s += (u16)p[k] * ((k >> sh) + 1);
    }
    return s;
}

static void heal_all(void)
{
    struct CharRec *c;

    for (c = G->chars; c != G->chars + 6; c++) {
        if (c->status & 1) {
            c->hp = 100;
            c->maxHp = 100;
        }
    }
}

static const u8 test_modes[6] = {1, 2, 4, 8, 0x10, 0x40};

u16 r_stest(u16 *out)
{
    const u8 *t, *e;
    u16 k, n, s;
    u8 j, b;
    s16 cell;
    struct CharRec *c;

    *K_TICKS = 5000;
    r_stest_on = 1;
    r_level((u8)G->hdr.curLevel);
    r_fx_init();
    r_zero((u8 *)r_flights, sizeof r_flights);
    s = 0;
    for (k = 0; k < 7500; k++) {
        s += (u16)IB(k) * ((k >> 2) + 1);
    }
    out[0] = s;
    out[1] = r_tmode + 3 * r_tperiod + 5 * r_tsteps;   /* (the timer, from the INF's header) */
#ifdef RULES_HOST
    t = r_inf + w16(0);
#else
    t = r_trig;
#endif
    n = (u16)(t[0] | (u16)t[1] << 8);
    out[2] = dsum(t, 2 + 5 * n, 2);
    out[3] = 0;
    for (j = 0; j < 12; j++) {
        b = test_modes[j < 6 ? j : j - 6];
        for (k = 0, e = t + 2; k < n; k++, e += 5) {
            if ((((e[2] & 0xF8) >> 3) | 0x40) & b) {
                cell = (s16)(e[0] | (u16)e[1] << 8);
                heal_all();
                if (b <= 2) {
                    r_party_cell = cell;
                    *K_CELL = (u16)cell;
                    G->hdr.partyCell = cell;
                }
                out[3] += r_script(cell, b);
                r_sfar = 0;
            }
        }
    }
    heal_all();
    out[3] += r_script(0, 0x20);
    r_steps = 1000;
    r_level_timer();
    j = (u8)G->hdr.curLevel;                    /* (step N6c) a trip to the next level and back: its state saved, */
    load_level(j == 12 ? 1 : j + 1, r_party_cell, 0xFF);    /* the pack loaded, the state read back */
    load_level(j, r_party_cell, 0xFF);
    r_stest_on = 0;
    out[4] = dsum(K_MAZE, 4096, 2);
    out[5] = dsum(r_mons, 840, 2);
    out[6] = dsum(G->items, sizeof G->items, 2);
    out[7] = dsum(G->hdr.levelFlags, 52, 2) + (u16)G->hdr.mouseItem;  /* (and gameFlags after them) */
    s = 0;
    for (c = G->chars; c != G->chars + 6; c++) {      /* (by each field's group: the items at an odd place) */
        s += c->hp + 3 * c->status + dsum(c->experience, 12, 2) + dsum(c->items, 54, 1);
    }
    out[8] = s;
    out[9] = dsum(r_heads, 2048, 1);
    out[10] = 0;
    for (j = 0; j < 10; j++) {
        out[10] += dsum(&r_flights[j], 14, 2) * (j + 1);   /* (not +0Eh, the PC's far pointer: N5f's callback) */
    }
    out[11] = (u16)(r_etop + 3 * r_sdepth + 5 * r_steps + 7 * r_scell + 11 * r_strig) + dsum(r_sstack, 20, 1)
              + dsum(r_eval, 60, 1);
    out[12] = (u16)r_party_cell;
    *K_TICKS = 0;
    return (u16)(r_seed >> 16);                 /* (the random state's high word, as the other checks') */
}
