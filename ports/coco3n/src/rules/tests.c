/* tests.c: the harness's checks (step N7c0, bank 11): out of the banks the game needs (the dice's from the common bank,
   the party's and the clock's from bank 3, the monsters' from bank 4, the save's from bank 10), into the rules' bank
   11, the card's twelfth file TESTS.BIN, which src/rules/kern.c r_test reads into $3E (the floor pictures' cache, as
   the camp's bank 5) before it calls r_htest. The harness asks for a check only from the kernel's main loop (n1.asm
   rtest), never while the camp's code is in $3E. The checks that draw the view (r_ftest, r_btest, r_xtest: the view's
   pictures come into $3E) stay in their banks. The scripts' check (stest.c) is in this bank too: it draws nothing */
#include "rules.h"

/* r_test's checks that are here (lua/n1.lua, H_RUL): (step N7a) 136 a save's state; (step N7b) 137 member buf[0]'s
   place buf[1]: its item a scroll (22h) of spell buf[2] (lua/n1.lua N1_SCRIBE); 138 the six spell books, then member
   0's two hands; 143 the spell panel's rows; (step N7c1) 139 the game flags, the members' status and names; (step N7c4) 141 an item record
   made; (step N7c4b) 142 a monster moved, game flags set; else the random state from buf's first two words, then 130 the clock, 131 the monsters, 135 the
   scripts (stest.c), 128 and the others with 80h the party, 1 to 127 that many rolls of the dice */
u16 r_htest(u8 code, u16 *buf)
{
#ifndef RULES_HOST
    struct ItemRecord *rec;
    u8 i;
    u16 k;

    if (code == 136) {
        return r_gtest(buf);
    }
    if (code == 137) {
        rec = &G->items[G->chars[(u8)buf[0]].items[(u8)buf[1]]];
        rec->type = 0x22;
        rec->value = (s8)buf[2];
        k_inv((u8)buf[0]);
        return 0;
    }
    if (code == 143) {                          /* the spell panel's rows (spellui.c r_spell_rows) for member buf[0]'s
                                                   book (buf[1] 1 the cleric's), level buf[2]: the book's six values,
                                                   then the rows (lua/n1.lua N1_SCRIBE, tools/nrules.py sprows); buf[3]
                                                   1, the book's slots spells 1 to 6 meanwhile */
        s8 *bk, keep[6];
        u8 fill;

        fill = (u8)buf[3];                      /* 1: the slots spells 1 to 6 for the rows, the book given back */
        r_panel_member = (s8)buf[0];
        r_cleric_mode = (s8)buf[1];
        r_sp_level = (s8)buf[2];
        r_sp_slot = 0;
        bk = (r_cleric_mode ? G->chars[(u8)r_panel_member].clericSpells
                            : G->chars[(u8)r_panel_member].mageSpells) + r_sp_level * 6;
        for (i = 0; i < 6; i++) {
            keep[i] = bk[i];
            if (fill) {
                bk[i] = (s8)(i + 1);
            }
            ((u8 *)buf)[i] = (u8)bk[i];
        }
        r_spell_rows((u8 *)buf + 6);
        for (i = 0; i < 6; i++) {
            bk[i] = keep[i];
        }
        return 0;
    }
    if (code == 141) {                          /* (step N7c4) a free item record made one of type buf[0] and value
                                                   buf[1] (a portal's stone, lua/n1.lua N1_PORTAL); buf[0] its index */
        for (k = 1; k < 500; k++) {
            if (G->items[k].key == -1) {
                G->items[k].type = (s8)buf[0];
                G->items[k].value = (s8)buf[1];
                G->items[k].key = 0;
                buf[0] = k;
                return 0;
            }
        }
        return 0;
    }
    if (code == 142) {                          /* (step N7c4b) monster buf[0] put on cell buf[1], the game flags
                                                   ORed with buf[2], buf[3] (lua/n1.lua N1_ENDING) */
        r_mons[(u8)buf[0]].cell = (s16)buf[1];
        G->hdr.gameFlags |= ((u32)buf[2] << 16) | buf[3];
        return 0;
    }
    if (code == 139) {                          /* (step N7c1) gGameFlags, then each member's status and its name's
                                                   first four letters (lua/n1.lua N1_PANELS) */
        buf[0] = (u16)(G->hdr.gameFlags >> 16);
        buf[1] = (u16)G->hdr.gameFlags;
        for (i = 0; i < 6; i++) {
            buf[2 + 3 * i] = G->chars[i].status;
            buf[3 + 3 * i] = ((u16)(u8)G->chars[i].name[0] << 8) | (u8)G->chars[i].name[1];
            buf[4 + 3 * i] = ((u16)(u8)G->chars[i].name[2] << 8) | (u8)G->chars[i].name[3];
        }
        return 0;
    }
    if (code == 138) {
        for (i = 0; i < 6; i++) {
            buf[2 * i] = (u16)((u32)G->chars[i].spellBook >> 16);
            buf[2 * i + 1] = (u16)G->chars[i].spellBook;
        }
        buf[12] = (u16)G->chars[0].items[0];
        buf[13] = (u16)G->chars[0].items[1];
        return 0;
    }
#endif
    r_srand(buf[0], buf[1]);
    if (code == 130) {
        return r_ttest(buf);
    }
    if (code == 131) {
        return r_mtest(buf);
    }
    if (code == 135) {
        return r_stest(buf);
    }
    if (code & 0x80) {
        return r_ptest(buf);
    }
    return r_selftest(buf, code);
}

/* the check of scripts/n1.sh (H_RUL, lua/n1.lua): n rolls of the dice the game uses most, from the state the
   harness set, into out; the state's high word is returned (the host build writes the same words) */
static const u8 kinds[8][3] = {
    { 1, 20, 0 }, { 1, 6, 0 }, { 2, 8, 1 }, { 1, 4, 0xFF }, { 3, 6, 0 }, { 1, 100, 0 }, { 1, 2, 0 }, { 4, 127, 3 }
};

u16 r_selftest(u16 *out, u8 n)
{
    u8 k;
    const u8 *d;

    for (k = 0; k < n; k++) {
        d = kinds[k & 7];
        out[k] = (u16)r_roll((s8)d[0], (s8)d[1], (s8)d[2]);
    }
    return (u16)(r_seed >> 16);
}

/* the check of scripts/n1.sh (H_RUL 128, lua/n1.lua): the party from the kernel's table (each member's status,
   name and maximum hit points), each member wounded by 2d6 and given a potion of healing (UseItem's case 2,
   src/E0BD2.C: HealCharacter(who, RollDice(2, 4, 2))); the six members' hit points into out, and a message of
   the first member's (k_msg); the random state's high word returned. The host build does the same. */
static const char s_has[] = " has ";
static const char s_of[] = " of ";
static const char s_hp[] = " hit points.\r";

static u8 put(char *d, const char *s)
{
    u8 n;

    n = 0;
    while (s[n] != 0) {
        d[n] = s[n];
        n++;
    }
    return n;
}

u16 r_ptest(u16 *out)
{
    struct CharRec *rec;
    const u8 *p;
    u8 who, k;
    char msg[40];

    for (who = 0; who < 6; who++) {
        rec = &G->chars[who];
        p = K_PARTY + (u16)who * 32;
        rec->status = p[K_P_STATUS];
        for (k = 0; k < 11; k++) {
            rec->name[k] = (char)p[K_P_NAME + k];
        }
        rec->maxHp = (s8)p[K_P_MAXHP];
        rec->hp = (s8)(rec->maxHp - r_roll(2, 6, 0));
        r_heal(who, r_roll(2, 4, 2));
        out[who] = (u16)(s16)rec->hp;
    }
    rec = &G->chars[0];
    k = 0;
    while (k < 10 && rec->name[k] != 0) {
        msg[k] = rec->name[k];
        k++;
    }
    k += put(msg + k, s_has);
    k += k_num(msg + k, rec->hp);
    k += put(msg + k, s_of);
    k += k_num(msg + k, rec->maxHp);
    k += put(msg + k, s_hp);
    msg[k] = 0;
    k_msg(msg);
    *K_UIDIRTY = 2;                             /* the blocks drawn again at the next view (src/kern/n1.asm blocks) */
    return (u16)(r_seed >> 16);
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
    r_status_effect(1, 2, 0, 0, 1, 8, 1);
    r_status_effect(2, 2, 0, 0, 1, 8, 1);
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
    out[k++] = (u16)(r_soonest(&G->chars[0]) - *K_TICKS);
    return (u16)(r_seed >> 16);
}

/* gNearPosPair's first of each pair (ds:32BB, monst.c g_mpos: bank 4's, which this bank may not name) */
static const s8 near_pos[4] = {2, 0, 0, 1};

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
    r_init_monster(5, 0, c, near_pos[*K_DIR & 3], (s8)((*K_DIR + 2) & 3), 0, 0, 4, 0, 0, 0);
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

#ifndef RULES_HOST
/* the harness's check of a save (lua/n1.lua N1_SAVES, H_RUL 136; tools/nrules.py saves): sums of the members' records
   less their timers (the clock's, rebased by a load), the header, the items, the options and the spell items' types,
   the level's maze and monsters, each byte k of a block weighted (k >> 2) + 1; the party's cell; its facing and level */
static u16 sum(const u8 *p, u16 n, u16 s, u16 *k)
{
    u16 i;

    for (i = 0; i < n; i++) {
        s += (u16)p[i] * ((*k >> 2) + 1);
        (*k)++;
    }
    return s;
}

u16 r_gtest(u16 *out)
{
    u16 s, k;
    u8 i;

    s = 0;
    k = 0;
    for (i = 0; i < 6; i++) {
        s = sum((u8 *)&G->chars[i], 0xAD, s, &k);
        s = sum((u8 *)&G->chars[i] + 0xD5, sizeof(struct CharRec) - 0xD5, s, &k);
    }
    out[0] = s;
    k = 0;
    out[1] = sum((u8 *)&G->hdr, sizeof G->hdr, 0, &k);
    k = 0;
    out[2] = sum((u8 *)G->items, sizeof G->items, 0, &k);
    k = 0;
    out[3] = sum(G->options, 3 + sizeof G->spellItemTypes, 0, &k);
    k = 0;
    out[4] = sum(K_MAZE, 4096, 0, &k);
    k = 0;
    out[5] = sum((u8 *)r_mons, 840, 0, &k);
    out[6] = *K_CELL;
    out[7] = ((u16)*K_DIR << 8) | *K_LEVEL;
    return 0;
}
#endif
