/* mlevel.c: a level's monsters as its file has them (step N5d, bank 5). The twelve levels' records (written by
   tools/nrules.py from the LEVELn.INF files) are read from the card at the level's entry since step N5g (k_mread:
   LEVMON.BIN, a sector a level: the 30 records, then the speed pairs), which left bank 5 room for the camp's screens;
   the host build reads them from glevels.c. LoadLevel (ovl3:0A7C): the update groups' periods
   from the file's pairs (group, ticks: effects 2g + 2 and 2g + 3), their first expiries (the odd groups' half a
   period), then the 30 records: the saved game's when the level is its (`saved`: LoadLevelState's, ST_MONS) or the
   file's through InitMonster. A level left and entered again gets its file's monsters anew: the levels' state
   (LEVELS.TMP: their walls and monsters) is N6's */
#include "rules.h"

u8 r_mons_saved;                                /* the level entered is the saved game's: its monsters ST_MONS */

#ifndef RULES_HOST
#define lv r_sec                                /* (step N6) the card's sector buffer, shared with the scripts' INF */
#endif

void r_mlevel(u8 n, u8 saved)
{
    const u8 *p, *recs;
    u8 i, k;
    s8 idx;
    struct REffect *e;

    if (n < 1 || n > 12) {
        return;
    }
#ifdef RULES_HOST
    p = g_mspeed[n - 1];
    recs = g_minit[n - 1];
#else
    lv[0] = n;
    k_mread(lv);
    r_sec_level = 0;
    p = lv + 420;
    recs = lv;
#endif
    while ((idx = (s8)*p++) != -1) {
        idx = (s8)(idx << 1);
        r_fx[(u8)idx + 2].period = *p;
        r_fx[(u8)idx + 3].period = *p;
        p++;
    }
    for (i = 0; i < 4; i++) {
        e = &r_fx[i + 2];
        e->expiry = *K_TICKS + ((i & 1) ? (e->period >> 1) : e->period);
    }
    if (saved) {
#ifndef RULES_HOST
        r_copy((u8 *)r_mons, (const u8 *)ST_MONS, 840);
#endif
        r_mpost();
        return;
    }
    r_zero((u8 *)r_mons, 840);
    p = recs;
    for (k = 0; k < 30; k++, p += 14) {
        r_init_monster(p[0], (s8)p[1], (s16)((u16)p[3] << 8 | p[2]), (s8)p[4], (s8)p[5], (s8)p[6], (s8)p[7],
                       (s8)p[8], (s8)p[9], (s16)((u16)p[11] << 8 | p[10]), (s16)((u16)p[13] << 8 | p[12]));
    }
    r_mpost();
}
