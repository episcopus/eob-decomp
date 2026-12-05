/* chargen2.c: character creation's second half (step N7d2b, bank 16, docs/PLAN.md 4.7 N7d): from CreateCharacter
   (ovl0:23EC) after the alignment, RollCharacterStats (ovl0:1BF2) with RollAbilityScore (ovl0:1177) and
   BuildAbilityLimits (ovl0:1EA9), ReviewRolledStats (ovl0:0DDC), PickPortrait (ovl0:0A5E) with FindFreePortrait
   (ovl0:0D5B), ModifyCharacterStats (ovl0:1ADD) with EditStatField (ovl0:135D), DrawCharPanel (ovl0:065B), the name
   (EditTextField 082C:000B, DrawCharName ovl0:05BA, DrawPanelRow ovl0:11BA). The keys and (step N7d4) the pointer, as
   the PC with a mouse; a node's key, or a press in its box, gives 8000h plus its number (chargen.c c_key). The member's face is its
   portraitIndex (the game draws it from the card, src/rules/faces.c): CHARGEN.DAT's shapes from FACE0 here. Strings
   from bank 14 by number (start.h); text from the state is copied to TV before it is drawn (the screen is mapped where
   the state is while bank 14 draws) */
#include "rules.h"
#include "start.h"

extern const s8 g_race_bonus[];                 /* gchargen2.c */
extern const u8 g_start_lv[];
extern const s16 g_race_min[];
extern const s16 g_race_max[];
extern const s16 g_class_min[];
extern const s8 g_cgroup[];
extern const u8 g_crowdefs[];
extern const u8 g_kascii[];

void c_rest(void);

/* RollAbilityScore (ovl0:1177): four d6, the lowest dropped */
static s16 c_score(void)
{
    s16 sum, roll, low;
    u8 i;

    low = 10;
    sum = 0;
    for (i = 0; i < 4; i++) {
        roll = r_roll(1, 6, 0);
        sum += roll;
        if (roll < low) {
            low = roll;
        }
    }
    return (s16)(s8)(sum - low);
}

/* RollCharacterStats (ovl0:1BF2) for member `who` with BuildAbilityLimits (ovl0:1EA9) for `member` (the PC's
   gChargenMember: the same) into stmin and stmax (gStatMin, gStatMax: six words each) */
void r_roll_stats(u8 who, u8 member, s16 *stmin, s16 *stmax)
{
    struct CharRec *r = &G->chars[who];
    s16 scores[6];
    u8 i, cls, race;

    cls = (u8)r->classIndex;
    for (i = 0; i < 3; i++) {
        r->levels[i] = (s8)g_start_lv[cls * 4 + i];
        r->experience[i] = 5000 / g_start_lv[cls * 4 + 3];
    }
    race = (u8)(G->chars[member].race >> 1);
    cls = (u8)G->chars[member].classIndex;
    for (i = 0; i < 6; i++) {
        if (g_class_min[cls * 6 + i] > g_race_min[race * 6 + i]) {
            stmin[i] = g_class_min[cls * 6 + i];
        } else {
            stmin[i] = g_race_min[race * 6 + i];
        }
        stmax[i] = g_race_max[race * 6 + i];
        if (g_cgroup[cls]) {
            stmax[0] = 0x12;
        }
    }
    race = (u8)(r->race >> 1);
    for (i = 0; i < 6; i++) {
        scores[i] = c_score() + g_race_bonus[race * 6 + i];
        if (scores[i] < stmin[i]) {
            scores[i] = stmin[i];
        }
        if (i == 0 && scores[0] == 0x12) {
            scores[0] |= (s16)((u16)r_roll(1, 100, 0) << 8);
        }
        if (scores[i] > stmax[i]) {
            scores[i] = stmax[i];
        }
    }
    r->strength = r->baseStrength = (s8)(scores[0] & 0xFF);
    r->strengthPct = r->baseStrengthPct = (s8)(((u16)scores[0] & 0xFF00) >> 8);
    r->intelligence = r->m12 = (s8)scores[1];
    r->wisdom = r->m14 = (s8)scores[2];
    r->dexterity = r->m16 = (s8)scores[3];
    r->constitution = r->m18 = (s8)scores[4];
    r->charisma = r->m1A = (s8)scores[5];
    r->armorClass = (s8)(r_ac_base((s8)scores[3]) + 10);
    r->hp = r->maxHp = (s8)r_hp(0, (u8)r->classIndex, (u8)r->constitution, (u8)r->levels[0], (u8)r->levels[1],
                                (u8)r->levels[2]);
}

#ifndef RULES_HOST
#define KEY_ASC_BS 0x08                         /* EditTextField's (src/E082C.C) */
#define KEY_ASC_CR 0x0D
#define KEY_ASC_ESC 0x1B
#define KEY_ASC_DEL 0x7E
#define KEY_ASC_LEFT 0xB5
#define KEY_ASC_RIGHT 0xB3

static const u8 box_x[4] = {16, 80, 16, 80};    /* gChargenBoxX, gChargenBoxY (ds:5E54, 5E5C) */
static const u8 box_y[4] = {63, 63, 127, 127};
static const u8 name_x[4] = {2, 66, 2, 66};     /* gNamePosX, gNamePosY (ds:5E44, 5E4C) */
static const u8 name_y[4] = {107, 107, 171, 171};

/* the end of the string at d: v in decimal */
static char *c_num(char *d, s16 v)
{
    char t[6];
    u8 n;

    while (*d != 0) {
        d++;
    }
    if (v < 0) {
        *d++ = '-';
        v = (s16)-v;
    }
    n = 0;
    do {
        t[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v != 0);
    while (n != 0) {
        *d++ = t[--n];
    }
    *d = 0;
    return d;
}

static void c_cat(char *d, const char *s)
{
    while (*d != 0) {
        d++;
    }
    while ((*d++ = *s++) != 0) {
    }
}

static u8 c_len(const char *s)
{
    u8 n;

    for (n = 0; s[n] != 0; n++) {
    }
    return n;
}

/* FormatStrengthPercent (0A72:0468) after d: "%d/%02d" (a percentile of 100 written 0), else "%d" */
static void c_strength(char *d, s8 score, s8 pct)
{
    c_num(d, score);
    if (pct > 0) {
        if (pct == 100) {
            pct = 0;
        }
        c_cat(d, "/");
        if (pct < 10) {
            c_cat(d, "0");
        }
        c_num(d, pct);
    }
}

/* DrawCharPanel (ovl0:065B): the panel's background to page 2's right half, the member's face (but in mode 4), the
   name, race and class centred, the abilities' labels and values, the armour class and hit points, the levels; the
   mode's icons there (mode 2 of DrawPanelIcon); then to page 0 */
void c_panel_page(u8 who, u8 mode)
{
    struct CharRec *r = &G->chars[who];
    char *b = TV->line;
    u8 k;

    t_copy(2, 0, 0, 2, 0x14, 0, 0x14, 0x80);
    TV->dpage = 2;
    if (mode != 4) {
        t_shape((u8)(FACE0 + r->portraitIndex), 0xE0, 2);
    }
    b[0] = 0;
    c_cat(b, r->name);
    t_shadow(b, 0xA0 + (0x14 - (s16)c_len(b)) * 4, 0x23, 0xF);
    k = (u8)(TS_RACES + r->race);
    t_shadowk(k, 0xA0 + (0x14 - (s16)t_lenk(k)) * 4, 0x2D, 0xF);
    k = (u8)(TS_CLASSES + r->classIndex);
    t_shadowk(k, 0xA0 + (0x14 - (s16)t_lenk(k)) * 4, 0x36, 0xF);
    for (k = 8; k < 0x0E; k++) {
        t_shadowk((u8)(TS_ABBREVS + k - 8), 0xA3, (u8)(k * 8), 0xF);
    }
    t_shadowk(TS_ACHPLVL, 0xF8, 0x40, 0xF);
    b[0] = 0;
    c_strength(b, r->strength, r->strengthPct);
    c_cat(b, "\r");
    c_num(b, r->intelligence);
    c_cat(b, "\r");
    c_num(b, r->wisdom);
    c_cat(b, "\r");
    c_num(b, r->dexterity);
    c_cat(b, "\r");
    c_num(b, r->constitution);
    c_cat(b, "\r");
    c_num(b, r->charisma);
    t_shadow(b, 0xC0, 0x40, 0xF);
    b[0] = 0;
    c_num(b, r->armorClass);
    c_cat(b, "\r");
    c_num(b, r->maxHp);
    t_shadow(b, 0x118, 0x40, 0xF);
    b[0] = 0;
    c_num(b, r->levels[0]);
    if (r->levels[1] > 0 || r->levels[2] > 0) {
        c_cat(b, "/");
        c_num(b, r->levels[1]);
    }
    if (r->levels[2] > 0) {
        c_cat(b, "/");
        c_num(b, r->levels[2]);
    }
    t_shadow(b, 0x118, 0x50, 0xF);
    if (mode == 1) {
        c_icon2(4);
        c_icon2(7);
        c_icon2(8);
        c_icon2(6);
    } else if (mode == 2) {
        c_icon2(0x10);
        c_icon2(9);
    } else if (mode == 3) {
        c_icon2(0x0A);
        c_icon2(0x0B);
        c_icon2(9);
    }
    t_copy(2, 0x14, 0, 0, 0x12, 0x40, 0x14, 0x80);
    TV->dpage = 0;
}

/* FindFreePortrait (ovl0:0D5B): from `start`, by `delta`, the first face no named member of the four holds, a
   female's from 1Ah on, a male's up to 1Ch */
static s8 c_free(s16 start, u8 female, s8 delta)
{
    s16 slot;
    u8 found, i;

    slot = start;
    if (slot < 0) {
        slot = 0x2B;
    }
    slot %= 0x2C;
    do {
        found = 0;
        for (i = 0; i < 4; i++) {
            if (G->chars[i].name[0] && CV->faces[i] == slot) {
                found = 1;
            }
        }
        if (female && slot < 0x1A) {
            found = 1;
        }
        if (!female && slot > 0x1C) {
            found = 1;
        }
        if (found) {
            slot += delta;
            if (slot < 0) {
                slot = 0x2B;
            }
            slot %= 0x2C;
        }
    } while (found);
    return (s8)slot;
}

/* PickPortrait (ovl0:0A5E): four free faces at (B0h + 20h i, 42h). (Step N7d4) With the mouse on: no frame; LEFT and
   RIGHT (or the arrows' nodes) turn the faces by one, a press on a face takes it, ENTER takes the second (pos's first
   value). (Step N9b) With it off a frame round face pos, which LEFT and RIGHT move, the faces turned past the ends */
static void c_portrait(void)
{
    u8 m = (u8)CV->member;
    s8 taken[4];
    s8 slot, prev, pos, cur;
    u16 key;
    u8 i;

    t_flush();
    slot = (s8)(CV->female ? 0x1A : 0);
    c_panel_page(m, 4);
    c_icon(0x0C, 0);
    c_icon(0x0D, 0);
    c_row_list(-1);
    slot = c_free(slot, CV->female, 1);
    cur = -1;
    pos = 1;
    while (cur == -1) {
        prev = slot;
        for (i = 0; i < 4; i++) {
            taken[i] = slot;
            t_shape((u8)(FACE0 + slot), (s16)i * 0x20 + 0xB0, 0x42);
            slot = c_free(slot + 1, CV->female, 1);
        }
        slot = prev;
        do {
            c_animate();
            key = c_key(0x15, 6);
            if (r_mouse_off) {
                c_row_list((s8)(pos + 10));
            }
            switch (key) {
            case 0x8003:
            case 0x8004:
            case 0x8005:
            case 0x8006:
                pos = (s8)(key - 3);
                key = 3;
                break;
            case KEY_CONFIRM:
            case KEY_CONFIRM3:
                key = 3;
                break;
            case KEY_LEFT:
            case 0x8001:
                c_flash(0x0C);
                key = 1;
                break;
            case KEY_RIGHT:
            case 0x8002:
                c_flash(0x0D);
                key = 2;
                break;
            default:
                key = (key & 0x8000) ? (key & 0xFF) : 0;
                break;
            }
        } while (key == 0);
        if (r_mouse_off) {
            c_row_list(-1);
        }
        if (key == 1) {
            if (pos == 0 || !r_mouse_off) {
                slot = c_free(slot - 1, CV->female, -1);
            } else {
                pos--;
            }
        } else if (key == 2) {
            if (pos == 3 || !r_mouse_off) {
                slot = c_free(slot + 1, CV->female, 1);
            } else {
                pos++;
            }
        } else if (key == 3) {
            cur = pos;
        }
    }
    c_row_list(-1);
    c_animate();
    CV->faces[m] = taken[(u8)cur];
    G->chars[m].portraitIndex = taken[(u8)cur];
    c_panel_page(m, 1);
}

/* EditStatField (ovl0:135D): field `index` (0 the strength and its percentile, 1 to 5 the other abilities, 6 the hit
   points) of the member edited in place: its value in colour 6 at the node's place, RIGHT (or '=', 6Ah, the node)
   up and LEFT (or '-', 69h, the node) down within the limits, UP and DOWN to the field before or after, the confirm
   keys (61h, BREAK, the node) leaving. The field to go to, -2 to leave */
static s16 c_edit(u8 index)
{
    struct CharRec *r = &G->chars[(u8)CV->member];
    const u8 *d = g_crowdefs + (0x1F + index) * 5;
    s8 *value, *percent;
    s16 amount, count, move, nx, old;
    u8 ny, nh, flag;
    u16 key;
    char *b = TV->line;

    value = index == 0 ? &r->strength : index == 1 ? &r->intelligence : index == 2 ? &r->wisdom
            : index == 3 ? &r->dexterity : index == 4 ? &r->constitution : index == 5 ? &r->charisma : &r->hp;
    percent = &r->strengthPct;
    nx = (s16)d[0] << 3;
    ny = d[1];
    nh = d[3];
    c_panel_page((u8)CV->member, 3);
    t_flush();
    b[0] = 0;
    if (index == 0) {
        c_strength(b, *value, *percent);
    } else {
        c_num(b, *value);
    }
    t_copy(2, (u8)(((nx + 0x20) >> 3) - 0x12), (u8)(ny - 0x40), 0, (u8)((nx + 0x20) >> 3), ny, 5, nh);
    t_shadow(b, nx + 0x20, ny, 6);
    flag = 0;
    count = index == 0 ? *percent : 0;
    move = index;
    if (index == 6) {
        CV->stmax[6] = r_hp(1, (u8)r->classIndex, (u8)r->constitution, (u8)r->levels[0], (u8)r->levels[1],
                            (u8)r->levels[2]);
        CV->stmin[6] = r_hp(2, (u8)r->classIndex, (u8)r->constitution, (u8)r->levels[0], (u8)r->levels[1],
                            (u8)r->levels[2]);
    }
    while (!flag) {
        amount = *value;
        c_animate();
        key = c_key(0x1F, 10);
        if (r_mouse_off && key == KEY_CONFIRM) {
            key = KEY_BREAK;                    /* (step N9c) ENTER as OK, with the mouse off */
        }
        switch (key) {
        case KEY_UP:
            move = (s16)((move - 1) % 7);
            flag = 1;
            break;
        case KEY_DOWN:
            move = (s16)((move + 1) % 7);
            flag = 1;
            break;
        case 0x0D:
        case KEY_RIGHT:
        case 0x6A:
        case 0x8008:
            c_flash(0x0A);
            amount++;
            break;
        case 0x0C:
        case KEY_LEFT:
        case 0x69:
        case 0x8009:
            c_flash(0x0B);
            amount--;
            break;
        case KEY_CONFIRM3:
        case KEY_BREAK:
        case 0x800A:
            c_flash(9);
            flag = 1;
            key = 0xFFFF;
            break;
        default:
            if (key & 0x8000) {
                key = (u16)((key & 0xFF) - 1);
                if (key != index) {
                    move = (s16)key;
                    flag = 1;
                }
            }
            break;
        }
        if (amount != *value) {
            if (index == 0) {
                while (amount > 0x12) {
                    amount--;
                    count++;
                }
                while (count > 0 && amount < 0x12) {
                    amount++;
                    count--;
                }
                amount = CV->stmin[0] < amount ? amount : CV->stmin[0];
                amount = (CV->stmax[0] & 0xFF) > amount ? amount : (CV->stmax[0] & 0xFF);
                *value = (s8)amount;
                if (amount < 0x12 || CV->stmax[0] < 0x13) {
                    count = 0;
                }
                if (count > 0x64) {
                    count = 0x64;
                }
                *percent = (s8)count;
            } else {
                amount = CV->stmin[index] < amount ? amount : CV->stmin[index];
                amount = CV->stmax[index] > amount ? amount : CV->stmax[index];
                *value = (s8)amount;
            }
            if (index == 6) {
                r->maxHp = (s8)amount;
            }
            b[0] = 0;
            if (index == 0) {
                c_strength(b, *value, *percent);
            } else {
                c_num(b, *value);
            }
            t_copy(2, (u8)(((nx + 0x20) >> 3) - 0x12), (u8)(ny - 0x40), 0, (u8)((nx + 0x20) >> 3), ny, 5, nh);
            t_shadow(b, nx + 0x20, ny, 6);
            if (index == 4) {
                old = r->hp;
                CV->stmax[6] = r_hp(1, (u8)r->classIndex, (u8)r->constitution, (u8)r->levels[0], (u8)r->levels[1],
                                    (u8)r->levels[2]);
                CV->stmin[6] = r_hp(2, (u8)r->classIndex, (u8)r->constitution, (u8)r->levels[0], (u8)r->levels[1],
                                    (u8)r->levels[2]);
                r->hp = r->maxHp = (s8)(r->hp < CV->stmin[6] ? CV->stmin[6] : r->hp);
                r->hp = r->maxHp = (s8)(r->hp > CV->stmax[6] ? CV->stmax[6] : r->hp);
                if (r->hp != old) {
                    b[0] = 0;
                    c_num(b, r->hp);
                    t_copy(2, 0x0F, 0x48, 0, 0x21, 0x88, 5, 8);
                    t_shadow(b, 0x108, 0x88, 0xF);
                }
            }
            if (index == 3) {
                old = r->armorClass;
                r->armorClass = (s8)(r_ac_base((s8)amount) + 10);
                if (r->armorClass != old) {
                    b[0] = 0;
                    c_num(b, r->armorClass);
                    t_copy(2, 0x0F, 0x40, 0, 0x21, 0x80, 5, 8);
                    t_shadow(b, 0x108, 0x80, 0xF);
                }
            }
            flag = 0;
        } else if (flag) {
            if (key == 0xFFFF) {
                move = -2;                      /* (the value's last draw is at x (node x + 20h) * 8: past the screen,
                                                   so nothing: QUIRK ovl0:135D) */
            }
        }
    }
    return move;
}

/* ModifyCharacterStats (ovl0:1ADD) */
static void c_modify(void)
{
    s16 i;

    i = 0;
    t_flush();
    c_panel_page((u8)CV->member, 3);
    while (i >= 0 && i <= 6) {
        i = c_edit((u8)i);
        c_panel_page((u8)CV->member, 3);
        if (i == -2) {
            break;
        }
        if (i < 0) {
            i = 6;
        }
        i %= 7;
    }
    c_panel_page((u8)CV->member, 1);
}

/* (step N9c) the CoCo's, with the mouse off: the PC finds a button only by its letter (or the pointer), which nothing
   on the screen shows. A white frame round button icon `icon`, on its node's box (row definition `row`: x in columns,
   y, width, height), drawn again on each pass (what draws the page draws the icons without it); 0 none. The icon it
   leaves drawn again without it */
void c_bframe(u8 icon, u8 row)
{
    const u8 *b;

    if (CV->bframe != icon && CV->bframe != 0) {
        c_icon(CV->bframe, 0);
    }
    CV->bframe = icon;
    if (icon != 0) {
        b = g_crowdefs + row * 5;
        t_rect((s16)b[0] << 3, b[1], ((s16)b[0] << 3) + b[2] - 1, (u8)(b[1] + b[3] - 1), 0xF);
    }
}

/* (step N9c) with the mouse off, RunCharacterPanel's (`view` 0) and ViewCharacter's (1) keys (chargen.c): DOWN from a
   lower box takes the frame to PLAY (the four made), or to DELETE; LEFT and RIGHT then between DELETE and OK, UP back
   to the boxes, ENTER the framed one's key (8005h PLAY, 8007h DELETE, 8006h OK); any other key but an arrow the frame
   off first. The key the screen is to take (0 one taken here) */
u16 c_nav(u8 view, u16 key)
{
    u8 b, i, n;

    if (!r_mouse_off) {
        return key;
    }
    b = CV->bpos;
    if (key != 0) {
        n = 0;
        for (i = 0; i < 4; i++) {
            if (G->chars[i].name[0]) {
                n++;
            }
        }
        if (b) {
            if (key == KEY_CONFIRM) {
                key = view ? (b == 1 ? 0x8007 : 0x8006) : 0x8005;
            } else if (key == KEY_UP) {
                b = 0;
                key = 0;
            } else if (key == KEY_LEFT || key == KEY_RIGHT || key == KEY_DOWN) {
                if (view && key != KEY_DOWN) {
                    b ^= 3;
                }
                key = 0;
            }
        } else if (key == KEY_DOWN && (CV->member & 2) && (view || n == 4)) {
            b = 1;
            key = 0;
        }
        if (key != 0 && key != KEY_LEFT && key != KEY_RIGHT && key != KEY_UP && key != KEY_DOWN) {
            b = 0;
        }
        CV->bpos = b;
    }
    if (b == 0) {
        c_bframe(0, 0);
    } else if (!view) {
        c_bframe(0x0F, 4);                      /* PLAY */
    } else {
        c_bframe(b == 1 ? 0x10 : 9, b == 1 ? 6 : 5);    /* DELETE, OK */
    }
    return key;
}

static const u8 review_icons[4] = {4, 7, 8, 6};     /* REROLL, MODIFY, FACES, KEEP: the nodes' order (rows 1Bh to 1Eh) */

/* ReviewRolledStats (ovl0:0DDC): PickPortrait, then R (Reroll), M (Modify), F (Faces), K or 61h (Keep). (Step N9c)
   With the mouse off the frame on one of the four (REROLL first), which the arrows move, ENTER pressing it; a letter
   takes the frame to its button */
static void c_review(void)
{
    u16 key;
    u8 pos;

    c_portrait();
    c_panel_page((u8)CV->member, 1);
    t_flush();
    pos = 0;
    for (;;) {
        c_animate();
        if (r_mouse_off) {
            c_bframe(review_icons[pos], (u8)(0x1B + pos));
        }
        key = c_key(0x1B, 4);
        if (r_mouse_off) {
            if (key == KEY_LEFT || key == KEY_RIGHT) {
                pos ^= 1;
            } else if (key == KEY_UP || key == KEY_DOWN) {
                pos ^= 2;
            } else if (key == KEY_CONFIRM) {
                key = (u16)(0x8001 + pos);
            }
            if (key & 0x8000) {
                pos = (u8)((key & 0xF) - 1);
                c_bframe(0, 0);
            }
        }
        if (key == 0x8001) {
            c_flash(4);
            c_animate();
            r_roll_stats((u8)CV->member, (u8)CV->member, CV->stmin, CV->stmax);
            c_panel_page((u8)CV->member, 1);
        } else if (key == 0x8002) {
            c_flash(7);
            c_modify();
            c_panel_page((u8)CV->member, 1);
        } else if (key == 0x8003) {
            c_flash(8);
            c_portrait();
            c_panel_page((u8)CV->member, 1);
        } else if (key == KEY_CONFIRM3 || key == 0x8004) {
            c_flash(6);
            c_row_list((s8)(CV->member + 6));
            c_row_list(-1);
            return;
        }
    }
}

/* EditTextField (082C:000B) at (x columns, y) for the member's name, `maxlen` its last index: the letters, digits and
   signs inserted at the cursor (upper case; not a space first), LEFT (BACKSPACE) the one before it, SHIFT LEFT and
   RIGHT moving it, ENTER ending, BREAK abandoning (-1); the cursor a character in colour `colour` on `cattr`. The
   field's line saved to page 2 at (0, BFh) first and put back before each draw. The name's length */
static s8 c_edit_text(char *text, u8 x, u8 y, u8 maxlen, u8 colour, u8 attr, u8 cattr)
{
    char cc[2];
    u8 cur, len, i;
    u16 key, last;
    u8 on;

    len = c_len(text);
    if (len > maxlen) {
        len = maxlen;
        text[maxlen] = 0;
    }
    cur = len;
    if (cur >= maxlen) {
        cur--;
    }
    t_copy(0, (u8)(x - 1), y, 2, 0, 0xBF, (u8)(maxlen + 2), 9);
    TV->back = attr;
    t_shadow(text, (s16)x * 8, y, colour);
    cc[0] = cur < len ? text[cur] : ' ';
    cc[1] = 0;
    TV->back = cattr;
    t_shadow(cc, (s16)(x + cur) * 8, y, colour);
    TV->back = 0;
    on = 1;
    last = TV->ticks;
    for (;;) {
        do {
            key = c_key(0, 0);
            if (key == 0 && (u16)(last + 2) <= TV->ticks) {
                last = TV->ticks;
                if (on) {
                    c_pzone((s16)(x + cur) * 8, y, (s16)(x + cur) * 8 + 8, (u8)(y + 8));    /* (step N7d4) */
                    TV->back = cattr;
                    t_shadow(cc, (s16)(x + cur) * 8, y, colour);
                    TV->back = 0;
                    on = 0;
                } else {
                    on = 1;
                }
            }
        } while (key == 0);
        key = (key & 0x100) && (u8)key == KEY_LEFT ? KEY_ASC_LEFT : g_kascii[key & 0x7F];
        if (key >= 0x20 && key < KEY_ASC_DEL) {
            if (cur == 0 && key == ' ') {
                goto redraw;
            }
            if (key >= 'a' && key <= 'z') {
                key -= 0x20;
            }
            if (cur < len) {
                for (i = (u8)(maxlen - 1); cur <= i; i--) {
                    text[i + 1] = text[i];
                    if (i == 0) {
                        break;
                    }
                }
                text[cur] = (char)key;
                cur++;
                if (len == maxlen) {
                    text[maxlen] = 0;
                }
            } else {
                if (cur == maxlen) {
                    cur--;
                    len--;
                }
                text[cur] = (char)key;
                cur++;
                text[cur] = 0;
            }
            if (++len > maxlen) {
                len = maxlen;
            }
            if (cur > maxlen - 1) {
                cur = (u8)(maxlen - 1);
            }
            goto redraw;
        }
        if (key == KEY_ASC_BS) {
            if (cur < len) {
                if (cur > 0) {
                    for (i = cur; i < maxlen; i++) {
                        text[i - 1] = text[i];
                    }
                    cur--;
                    text[--len] = 0;
                } else {
                    goto redraw;
                }
            } else {
                if (len > 0) {
                    text[--len] = 0;
                    cur--;
                } else {
                    goto redraw;
                }
            }
        } else if (key == KEY_ASC_LEFT) {
            if (cur > 0) {
                cur--;
            }
        } else if (key == KEY_ASC_RIGHT) {
            if (cur < len && cur < maxlen - 1) {
                cur++;
            }
        }
    redraw:
        t_copy(2, 0, 0xBF, 0, (u8)(x - 1), y, (u8)(maxlen + 2), 9);
        TV->back = attr;
        t_shadow(text, (s16)x * 8, y, colour);
        cc[0] = cur < len ? text[cur] : ' ';
        TV->back = cattr;
        t_shadow(cc, (s16)(x + cur) * 8, y, colour);
        TV->back = 0;
        if (key == KEY_ASC_CR || key == KEY_ASC_ESC) {
            break;
        }
    }
    return key == KEY_ASC_ESC ? -1 : (s8)len;
}

/* DrawCharName (ovl0:05BA): the name's place blanked in 0Ch (gStrBlankName, 0Ch on 0Ch), the name centred over it in
   `colour` (`len` its length), in the 6 by 6 font */
void c_name(u8 who, s8 len, u8 colour)
{
    char *name = TV->word;
    u8 i;

    for (i = 0; i < 11; i++) {
        name[i] = G->chars[who].name[i];
        if (name[i] == 0) {
            break;
        }
    }
    TV->font = 1;
    TV->back = 0x0C;
    t_textk(TS_BLANK, name_x[who], name_y[who], 0x0C);
    TV->back = 0;
    t_text(name, name_x[who] + ((0x3C - 6 * (s16)len) >> 1), name_y[who], colour);
    TV->font = 0;
}

/* the rest of CreateCharacter (ovl0:23EC) after the alignment: the stats rolled, ReviewRolledStats, then until the
   name is not empty: DrawPanelRow (the face in the box), DrawCharPanel, "Name:", EditTextField, DrawCharName */
void c_rest(void)
{
    u8 m = (u8)CV->member;
    char *name = TV->word;
    s8 len;
    u8 i;

    r_roll_stats(m, m, CV->stmin, CV->stmax);
    c_review();
    G->chars[m].name[0] = 0;
    do {
        c_row_list(-1);
        t_shape((u8)(FACE0 + G->chars[m].portraitIndex), box_x[m], (u8)(box_y[m] + 1));
        c_panel_page(m, 0);
        t_shadowk(TS_NAME, 0x95, 0x64, 9);
        name[0] = 0;
        for (i = 0; i < 11 && G->chars[m].name[i] != 0; i++) {
            name[i] = G->chars[m].name[i];
            name[i + 1] = 0;
        }
        len = c_edit_text(name, 0x18, 0x64, 0x0A, 0x0F, 0, 8);
        for (i = 0; i < 11; i++) {
            G->chars[m].name[i] = name[i];
            if (name[i] == 0) {
                break;
            }
        }
        c_name(m, len, 2);
    } while (G->chars[m].name[0] == 0);
}
#else
void c_rest(void)
{
}
#endif
