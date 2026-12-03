/* savef.c: the saved game's files (step N7a, out of save.c in step N9b; bank 13, docs/PLAN.md 4.7): SaveGame
   (ovl3:1368) and LoadGame's file half (ovl3:15B9), with AgeCharTimers (ovl3:123D) and AdvanceCharTimers (clock.c).
   The bank is PANELS.BIN's second 8 KB, the ending's, read into $3E (k_camp op 26) by the callers: the camp (camp.c,
   which then reads its own overlay back: op 23) and the boot (enter.c). Nothing here may post the floor's lists,
   whose pictures go to $3E. The PC keeps one saved game, EOBDATA.SAV: the state's blocks and LEVELS.TMP's image. The
   CoCo keeps it in two of the card's files: SAVE.DAT, the state as the boot reads it (19 sectors from ST_BASE:
   src/kern/fx.asm mlsave), and SAVELV.DAT, the twelve levels' slots as LEVELS.TMP has them (ten sectors a level: the
   maze, then the monsters: src/kern/menu.asm mlvl). LEVELS.TMP is the game's working copy; a save copies it to
   SAVELV.DAT, a load (and the boot, r_levels_from_save) copies it back, as the PC's LoadGame writes LEVELS.TMP from
   the save. The sectors go through the card driver (src/kern/ide.asm card_read, card_write) and, for the copy, the
   kernel's sector buffer (src/kern/n1.asm BUF, $0400: the level loader's and the slot pass's, neither of which runs
   while the camp is up or at the boot's end). The host build's card is main.c's (k_rsec, k_wsec: the same files, by
   number) */
#include "rules.h"
#ifdef RULES_HOST
#include <string.h>
#endif

#define F_SAVE 3                                /* the card's files (scripts/n1.sh: tools/card.py's order) */
#define F_LEVELS 8
#define F_SAVELV 10
#define N_STATE 19                              /* SAVE.DAT's sectors: ST_BASE to R_BSS (src/rules/rules.inc) */
#define N_LEVELS 120

#ifdef RULES_HOST
extern u8 k_card_buf[512];
static u8 img[N_STATE * 512];                   /* SAVE.DAT's sectors: the state, then what follows it in the CoCo's */
#define BUF k_card_buf                          /* pages (the host's are its own) */
#define STATE img
/* the host's card: a file's sector n is (file << 16) + n */
static u32 lba(u8 file)
{
    return (u32)file << 16;
}
#else
#define BUF ((u8 *)0x0400)
#define STATE ((u8 *)0xA000)
/* a file's first sector, from the card's directory (sector 1: 32 bytes a file, its first sector's low three bytes at
   +13) */
static u32 lba(u8 file)
{
    u8 *e;

    if (k_rsec(BUF, 1) != 0) {
        return 0;
    }
    e = BUF + (u16)file * 32 + 13;
    return ((u32)e[0] << 16) | ((u16)e[1] << 8) | e[2];
}
#endif

/* (step N7d1) SAVE.DAT there: its directory entry's flag (tools/card.py: byte 22, bit 0), set by a save (`set`); a card
   with no saved game has the file's room but not the flag, and the loads refuse it as the PC's LoadGame does a missing
   EOBDATA.SAV. 1 there (the host build's card always has it) */
static u8 save_there(u8 set)
{
#ifdef RULES_HOST
    (void)set;
    return 1;
#else
    u8 *f;

    if (k_rsec(BUF, 1) != 0) {
        return 0;
    }
    f = BUF + F_SAVE * 32 + 22;
    if (set && !(*f & 1)) {
        *f |= 1;
        return (u8)(k_wsec(BUF, 1) == 0);
    }
    return (u8)(*f & 1);
#endif
}

/* n sectors of the state, written (or read) from sector 0 of SAVE.DAT; 1 done */
static u8 state_io(u8 write)
{
    u32 at;
    u8 k, r;

    at = lba(F_SAVE);
    if (at == 0) {
        return 0;
    }
#ifdef RULES_HOST
    memcpy(img, G, sizeof(struct GameState));
#endif
    for (k = 0; k < N_STATE; k++) {
        r = write ? k_wsec(STATE + (u16)k * 512, at + k) : k_rsec(STATE + (u16)k * 512, at + k);
        if (r != 0) {
            return 0;
        }
    }
#ifdef RULES_HOST
    memcpy(G, img, sizeof(struct GameState));
#endif
    return 1;
}

/* the twelve slots copied, LEVELS.TMP to SAVELV.DAT (to_save) or back; 1 done */
static u8 copy_levels(u8 to_save)
{
    u32 from, to;
    u8 k;

    from = lba(F_LEVELS);
    to = lba(F_SAVELV);
    if (from == 0 || to == 0) {
        return 0;
    }
    if (!to_save) {
        from = to;
        to = lba(F_LEVELS);
    }
    for (k = 0; k < N_LEVELS; k++) {
        if (k_rsec(BUF, from + k) != 0 || k_wsec(BUF, to + k) != 0) {
            return 0;
        }
    }
    return 1;
}

/* AgeCharTimers (ovl3:123D): each member's ten timers as the ticks left (a timer due: 1) */
static void age_timers(void)
{
    u8 i, j;
    u32 t, *tm;

    t = *K_TICKS;
    for (i = 0; i < 6; i++) {
        if (!r_member_is((s8)i, 1)) {
            continue;
        }
        for (j = 0; j < 10; j++) {
            tm = &G->chars[i].timers[j];
            if (*tm > t) {
                *tm -= t;
            } else if (*tm != 0) {
                *tm = 1;
            }
        }
    }
}

/* the options the kernel keeps (the party table's P_BARS and P_PREFS, which the camp's Preferences toggle) into the
   state's (gTunesOn, gSoundOn, gBarGraphsOn); r_sync takes them back */
static void options(void)
{
    u8 *p;

    p = K_PARTY + 192;
    G->options[0] = (u8)(p[3] & 1);
    G->options[1] = (u8)((p[3] >> 1) & 1);
    G->options[2] = p[1];
}

/* SaveGame (ovl3:1368): ResetLevel, the level's state into its slot and its bit in gSavedLevels, the timers aged, the
   state written, the timers back (AdvanceCharTimers: the effects rearmed), LEVELS.TMP's slots into the save. 1: every
   sector written (the PC's message 0Eh), else 0 (0Fh) */
u8 r_save_file(void)
{
    u8 ok, lv;

    lv = (u8)G->hdr.curLevel;
    G->hdr.partyCell = (s16)*K_CELL;            /* the party's place as the kernel has it (its turns are its own; */
    G->hdr.partyDir = (s16)*K_DIR;              /* on the PC these are the header's own words) */
    r_reset_level();
    k_lstate(20, lv);
    G->hdr.savedLevels |= (u16)(1 << (lv - 1));
    options();
    r_disk_now();                               /* (the clock as the PC's runs on while its files are written) */
    age_timers();
    ok = state_io(1);
    r_disk_now();
    r_advance_timers();
    if (ok) {
        ok = copy_levels(1);
    }
    if (ok) {
        ok = save_there(1);
    }
    return ok;
}

/* the boot's (src/rules/rcom.asm r_boot): the saved levels back in LEVELS.TMP, as the PC's load from the title writes
   it, so a game played and not saved starts again from its save */
void r_levels_from_save(void)
{
    copy_levels(0);
}

/* LoadGame (ovl3:15B9), its files, in its order: ResetLevel; the state read (the members' picture pointers kept: the
   PC's are its own memory's); the timers from the clock (AdvanceCharTimers); SAVELV.DAT into LEVELS.TMP. The rest, with
   the level, is camp.c's load_game. 1 read, else 0 (the PC's message 10h; a card fault after the state's first sector
   leaves it partly read) */
u8 r_load_file(void)
{
    u8 keep[24];
    u8 i, k;

    if (lba(F_SAVE) == 0 || !save_there(0)) {
        return 0;
    }
    r_reset_level();
    for (i = 0; i < 6; i++) {
        for (k = 0; k < 4; k++) {
            keep[i * 4 + k] = G->chars[i].portrait[k];
        }
    }
    if (!state_io(0)) {
        return 0;
    }
    for (i = 0; i < 6; i++) {
        for (k = 0; k < 4; k++) {
            G->chars[i].portrait[k] = keep[i * 4 + k];
        }
    }
    r_disk_now();
    r_advance_timers();
    return copy_levels(0);
}
