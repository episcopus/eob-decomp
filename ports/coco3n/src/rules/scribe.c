/* scribe.c: the camp menu's Scribe Scrolls (step N7b, bank 10, docs/PLAN.md 4.7): ScribeScrolls (ovl1:1691), a mage
   copying the spells of the party's scrolls into the spell book. Its screen is menu 6 (BuildMenuButtons: its Exit,
   button 34, and its list's area, 35, which is not drawn), the spells' names at x 8, line 32h + 9 a row, one lit in
   colour 6; it draws through the kernel (kern.c c_build, c_text: the PC's page 0 is the screen on view) and reads
   the input through r_key (camp.c's notes). The names are gMageSpellNames' (gwall.c g_mnames: QUIRK ovl1:1691, a
   scroll of spell 26 to 32 reads past the table, into gClericSpellNames) */
#include "rules.h"

#define SHOWN 0

static const u8 *mname(u8 k)
{
    return g_mnames + g_mnames_at[k];
}

/* ScribeScrolls (ovl1:1691): each spell's scroll (item type 22h, value the spell) the first member carries (scroll[i],
   its place plus one, owner[i] the member); none: "You don't have any scrolls to be scribed." The mage
   (SelectPartyMember 31h); its candidates, the scrolls whose spell its book lacks, at most six: none, "You don't have
   any scrolls that this Mage needs." QUIRK ovl1:1691: the search for them stops at the sixth, so a scroll past it of
   a spell the book has is not struck off, and comes into the list as others are scribed. Then the list: the pointer
   over it lights a row, the cursor keys (60h, 62h) step the lit row (wrapping), a press on it (8024h; below the last
   row, nothing) or a confirm key (2Bh, 3Dh, 61h) scribes the lit row's: its bit in the book, the scroll gone from its
   owner's place, its record's key -1, the owner's block drawn again, the list built again. Esc (6Eh) or Exit (8023h)
   leaves, and so does an empty list */
void r_scribe(void)
{
    s8 scroll[32];
    u8 owner[32];
    u8 rows[6];
    s8 member, selected, cur;
    u8 i, m, n, rebuild, count;
    s16 key, item;

    count = 0;
    for (i = 0; i < 32; i++) {
        scroll[i] = 0;
        owner[i] = 0;
        for (m = 0; m < 6; m++) {
            scroll[i] = (s8)(r_find_carried(m, 0x22, (s8)(i + 1)) + 1);
            if (scroll[i] > 0) {
                owner[i] = m;
                count++;
                break;
            }
        }
    }
    if (count == 0) {
        r_box(0x32);
        return;
    }
    member = r_select_member(0x31);
    if (member == -1) {
        return;
    }
    n = 0;
    for (i = 0; i < 32; i++) {
        if (scroll[i] != 0) {
            if (G->chars[(u8)member].spellBook & ((u32)1 << i)) {
                scroll[i] = 0;
            } else {
                rows[n++] = (u8)(i + 1);
            }
        }
        if (n >= 6) {
            break;
        }
    }
    if (n == 0) {
        r_box(0x33);
        return;
    }
    rebuild = 1;
    selected = -1;
    cur = 0;
    while (n != 0) {
        if (rebuild) {
            n = 0;
            for (i = 0; i < 32; i++) {
                if (scroll[i] != 0) {
                    rows[n++] = (u8)(i + 1);
                }
                if (n >= 6) {
                    break;
                }
            }
            if (n == 0) {
                break;
            }
            r_build(6, 0x30);
            for (i = 0; i < n; i++) {
                c_text(SHOWN, 1, 0x0F, 0, 8, (u8)(i * 9 + 0x32), mname(rows[i]));
            }
            selected = -1;
            cur = 0;
            rebuild = 0;
        }
        if (selected != cur) {
            if (selected >= 0) {
                c_text(SHOWN, 0, 0x0F, 0, 8, (u8)(selected * 9 + 0x32), mname(rows[(u8)selected]));
            }
            selected = cur;
            c_text(SHOWN, 0, 6, 0, 8, (u8)(selected * 9 + 0x32), mname(rows[(u8)selected]));
        }
        key = r_key(6);
        if (key == 0) {
            if (8 <= r_cx && r_cx <= 0xB0 && 0x32 <= r_cy && r_cy <= (s16)(n * 9 + 0x31)) {
                cur = (s8)((r_cy - 0x32) / 9);
            }
        }
        if (key == 0x6E || key == (s16)0x8023) {
            n = 0;
        } else if (key == (s16)0x8024 || key == 0x2B || key == 0x3D || key == 0x61) {
            if (key == (s16)0x8024) {
                cur = (s8)((r_cy - 0x32) / 9);
                if (cur >= (s8)n) {
                    cur = selected;
                    continue;
                }
            }
            i = (u8)(rows[(u8)cur] - 1);
            m = owner[i];
            item = G->chars[m].items[(u8)(scroll[i] - 1)];
            G->chars[(u8)member].spellBook |= (u32)1 << i;
            G->chars[m].items[(u8)(scroll[i] - 1)] = 0;
            scroll[i] = 0;
            G->items[item].key = -1;
            rebuild = 1;
            r_redraw(m);
            n--;
        } else if (key == 0x60) {
            cur = (s8)((cur + n - 1) % n);
        } else if (key == 0x62) {
            cur = (s8)((cur + 1) % n);
        }
    }
}
