/* names.c: an item's name (step N5b2, bank 2, with the names: gnames.c). DrawItemName (0BD2:05B5, src/E0BD2.C)
   writes it into a buffer, which its callers print (SetMouseItem: "<name> taken."). */
#include "rules.h"

/* the ring, potion and wand names' places in g_skip (ds:37B4, ds:37E1, ds:3837) */
#define SKIP_RINGS 0
#define SKIP_POTIONS 0x2D
#define SKIP_WANDS 0x83

static u8 cat(char *d, u8 n, const u8 *s)
{
    while (*s != 0 && n < 59) {
        d[n++] = (char)*s++;
    }
    d[n] = 0;
    return n;
}

static const u8 s_empty[] = "";

static const u8 *item_name(s8 k)
{
    if (k < 0 || (u8)k >= g_nnames) {
        return s_empty;                         /* the PC reads outside its table here; no item has such a name */
    }
    return g_names + g_names_at[(u8)k];
}

/* SkipStrings (0D1C:07A7) from a table's start in g_skip: past `count` 0-ended strings. Past the bytes kept (the
   wands' table ends them) the PC reads on into other data; here the last string stays */
static const u8 *skip(u16 at, s8 count)
{
    const u8 *p;

    p = g_skip + at;
    while (count > 0) {
        while (*p != 0) {
            p++;
        }
        if (p + 1 >= g_skip + G_NSKIP) {
            break;
        }
        p++;
        count--;
    }
    return p;
}

static const u8 *spell(u8 k)
{
    if (k >= G_NSPELLS) {
        return s_empty;                         /* the PC reads past its two tables here */
    }
    return g_spells + g_spells_at[k];
}

static const u8 s_cursed[] = "Cursed ";
static const u8 s_plus[] = " +";
static const u8 s_sp[] = " ";
static const u8 s_of[] = " of ";
static const u8 s_mage[] = "Mage Scroll";
static const u8 s_cleric[] = "Cleric Scroll";
static const u8 s_ring[] = "Ring";
static const u8 s_potion[] = "Potion";
static const u8 s_wand[] = "Wand";

/* DrawItemName: item's name into buf (60 bytes), its type's kind (the type's byte 14, low 7 bits) given by the
   caller, which keeps the types (bank 1). An identified item (flags bit 6) with no second name of its own is named
   by its kind: a weapon or armour (0 to 3) by its first name and its value ("%s +%d", "Cursed %s %d", or the first
   name for 0), a scroll, a ring, a potion or a wand ("<kind> of <the value's name>"), others by the first name; an
   identified one with a second name by that; any other by its first name */
void r_item_name(s16 item, u8 cls, char *buf)
{
    struct ItemRecord *rec;
    const u8 *first;
    const u8 *second;
    const u8 *str1;
    const u8 *str2;
    s8 m0B;
    u8 n;

    rec = &G->items[item];
    first = item_name(rec->nameIndex);
    second = item_name(rec->identifiedNameIndex);
    m0B = rec->value;
    str1 = 0;
    str2 = 0;
    n = 0;
    buf[0] = 0;
    if ((rec->flags & 0x40) && second[0] == 0) {
        if (cls < 4) {
            if (m0B != 0) {
                if (m0B < 0) {
                    n = cat(buf, n, s_cursed);
                    n = cat(buf, n, first);
                    n = cat(buf, n, s_sp);
                } else {
                    n = cat(buf, n, first);
                    n = cat(buf, n, s_plus);
                }
                n += k_num(buf + n, m0B);
            } else {
                n = cat(buf, n, first);
            }
        } else if (cls == 9) {
            str1 = s_mage;
            str2 = spell((u8)m0B);
        } else if (cls == 10) {
            str1 = s_cleric;
            str2 = spell((u8)(26 + m0B));
        } else if (cls == 16) {
            str1 = s_ring;
            str2 = skip(SKIP_RINGS, m0B);
        } else if (cls == 14) {
            str1 = s_potion;
            str2 = skip(SKIP_POTIONS, m0B);
        } else if (cls == 18) {
            str1 = s_wand;
            str2 = skip(SKIP_WANDS, m0B);
        } else {
            n = cat(buf, n, first);
        }
        if (str2 != 0) {
            n = cat(buf, n, str1);
            n = cat(buf, n, s_of);
            n = cat(buf, n, str2);
        }
    } else if (rec->flags & 0x40) {
        n = cat(buf, n, second);
    } else {
        n = cat(buf, n, first);
    }
}

/* (step N5f) a spell's name as the spell panel shows it (gNameTable: the mage's 0 to 25, the cleric's 26 to 50) */
/* (step N5g) a spell's name as the spell panel shows it, copied (a bank that calls this one cannot read its constants
   through a pointer: bank 2 is not mapped once the call returns) */
void r_spell_copy(u8 k, char *buf)
{
    const u8 *s;
    u8 n;

    s = spell(k);
    for (n = 0; s != 0 && s[n] != 0 && n < 30; n++) {
        buf[n] = (char)s[n];
    }
    buf[n] = 0;
}
