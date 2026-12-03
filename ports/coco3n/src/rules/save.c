/* save.c: the camp's Game Options (step N7a, bank 10, docs/PLAN.md 4.7): SaveGame (ovl3:1368), LoadGame (ovl3:15B9),
   with AgeCharTimers (ovl3:123D) and AdvanceCharTimers (clock.c), DropCharacter (ovl1:0000) with RemovePartyMember
   (0D1C:035A), and Quit Game's ShutdownGame. The PC keeps one saved game, EOBDATA.SAV: the state's blocks and
   LEVELS.TMP's image. The CoCo keeps it in two of the card's files: SAVE.DAT, the state as the boot reads it (19
   sectors from ST_BASE: src/kern/fx.asm mlsave), and SAVELV.DAT, the twelve levels' slots as LEVELS.TMP has them
   (ten sectors a level: the maze, then the monsters: src/kern/menu.asm mlvl). LEVELS.TMP is the game's working copy;
   a save copies it to SAVELV.DAT, a load (and the boot, r_levels_from_save) copies it back, as the PC's LoadGame
   writes LEVELS.TMP from the save. The sectors go through the card driver (src/kern/ide.asm card_read, card_write)
   and, for the copy, the kernel's sector buffer (src/kern/n1.asm BUF, $0400: the level loader's and the slot pass's,
   neither of which runs while the camp is up or at the boot's end). The host build's card is main.c's (k_rsec,
   k_wsec: the same files, by number) */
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
u8 r_save_game(void)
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

/* LoadGame (ovl3:15B9), in its order: ResetLevel; the state read (the members' picture pointers kept: the PC's are
   its own memory's); the timers from the clock (AdvanceCharTimers); SAVELV.DAT into LEVELS.TMP; then, but for the
   title's load (gGameLoadState FFh: step N7d), the level loaded (LoadLevel: its pack, its slot), the kernel's tables
   and options (r_sync), the carried item (SetMouseItem, the mouse on), the view to draw. 1 loaded (the camp left),
   else 0 (the PC's message 10h; a card fault after the state's first sector leaves it partly read) */
u8 r_load_game(u8 title)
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
    if (!copy_levels(0)) {
        return 0;
    }
    if (title) {
        return 1;
    }
    *K_CELL = (u16)G->hdr.partyCell;
    *K_DIR = (u8)G->hdr.partyDir;
    k_lstate(22, (u8)G->hdr.curLevel);
    r_level((u8)G->hdr.curLevel);
    r_sync();
    r_set_mouse_item(G->hdr.mouseItem);
    *K_VIEWDIRTY = 1;
    return 1;
}

/* RemovePartyMember (0D1C:035A): the member's status cleared, its items on the floor of the party's cell (each at a
   quarter of the two in front, RollDice(1, 2, -1)), the quiver's emptied the same way; the inventory's member the
   first if it was this one; the effects rearmed */
void r_remove_member(u8 who)
{
    struct CharRec *rec;
    s16 item, cell;
    u8 i;

    rec = &G->chars[who];
    cell = (s16)*K_CELL;
    rec->status = 0;
    for (i = 0; i < 27; i++) {
        if (i == 16) {
            continue;
        }
        item = rec->items[i];
        if (item != 0) {
            r_insert_list(&r_heads[cell], cell, item, g_w_view_to_cell[(*K_DIR & 3) * 4 + r_roll(1, 2, -1)]);
        }
    }
    while (rec->items[16] != 0) {
        item = r_remove_list(&rec->items[16], 0, -1);
        r_insert_list(&r_heads[cell], cell, item, g_w_view_to_cell[(*K_DIR & 3) * 4 + r_roll(1, 2, -1)]);
    }
    if (*K_SEL == who) {
        *K_SEL = 0;
    }
    r_rearm();
}

/* DropCharacter (ovl1:0000): a member (SelectPartyMember's pick, -1 none) dropped; one of the front four has the
   reserve's record (5's, else 4's) moved into its place; the reserve's block left empty (the PC paints it 0Ch, then
   RunCampMenu reloads PLAYFLD under the blocks: the blocks drawn again here, step N7c the emptied one's picture); the
   first member selected (SelectCharacter(0)); the effects rearmed */
void r_drop(s8 who)
{
    u8 *a, *b;
    u8 slot, t;
    u16 k;

    if (who < 0 || !r_member_is(who, 1)) {
        return;
    }
    r_remove_member((u8)who);
    slot = (u8)who;
    if (who < 4) {
        slot = r_member_is(5, 1) ? 5 : 4;
        a = (u8 *)&G->chars[slot];              /* SwapBlocks (through gScratchBuf) */
        b = (u8 *)&G->chars[(u8)who];
        for (k = 0; k < sizeof(struct CharRec); k++) {
            t = a[k];
            a[k] = b[k];
            b[k] = t;
        }
    }
    k_member(slot);
    k_member((u8)who);
    if (*K_SEL != 0) {                          /* SelectCharacter(0) (0D1C:003F); BuildList1's nodes are the */
        t = *K_SEL;                             /* kernel's, the same for any party */
        *K_SEL = 0;
        k_member(t);
        k_member(0);
    }
    r_rearm();
}

/* ShutdownGame from Quit Game: the CoCo started again (Disk BASIC's cold start). From this bank, below $8000, as the
   ROM mode puts the ROM over $8000 to $FEFF: interrupts off, the MMU's other slots as BASIC has them, the Multi-Pak's
   two selects on slot 4 again (step N7d2: boot1 put the I/O select on the IDE card's slot 1, so Disk BASIC's floppy
   reads went to the card: ?IO ERROR at the next LOADM), $71 cleared (a cold start), the ROM mapped, a 6309 back in the
   6809's mode (k_cpu, boot1.asm: Disk BASIC's NMI handler drops a 6809's frame, poolrad's port's step 8.9h; LDMD #0,
   whose bytes CMOC's assembler is given), through the reset vector. (Step N9a) On a card for HDB-DOS both selects go
   to the SuperIDE's slot instead (scripts/n1.sh card IDE_SLOT=n: MPI_QUIT, as boot1.asm's MPI_RUN), whose ROM is
   HDB-DOS: Quit Game ends at HDB-DOS's OK. (Release 1.0) From a CoCo SDC (SDC_QUIT) the Multi-Pak is left alone, and "EO"
   at $0E10 (a graphics page BASIC's cold start does not clear) tells AUTOEXEC.BAS (tools/sdcimg.py), which the cold
   start runs again, to stop at BASIC's OK instead of starting the game */
#ifndef MPI_QUIT
#define MPI_QUIT 51                             /* $33 */
#endif
void r_quit(void)
{
#ifdef RULES_HOST
    k_quit = 1;
#else
    asm {
        orcc    #$50
        clr     $FF91
        lda     #$38
        sta     $FFA0
        inca
        sta     $FFA1
        inca
        sta     $FFA2
        lda     #$3C
        sta     $FFA4
        inca
        sta     $FFA5
        inca
        sta     $FFA6
        inca
        sta     $FFA7
#ifdef SDC_QUIT
        ldd     #$454F
        std     $0E10
#else
        lda     #MPI_QUIT
        sta     $FF7F
#endif
        clr     $0071
        sta     $FFDE
        tst     $007D
        beq     *+5
        fcb     $11,$3D,$00
        jmp     [$FFFE]
    }
#endif
}

