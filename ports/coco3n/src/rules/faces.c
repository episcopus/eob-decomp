/* faces.c: the party's faces and its emptied places (step N7c3, bank 10, docs/PLAN.md 4.7). Each place has a
   portrait storage (the first four in the interface's page U_FACEBK at U_FACE0 to U_FACE3, the fifth and sixth in banks 4 and 3: face4.c,
   face5.c) that U_PORTS points the kernel at; r_ports says whose face (portraitIndex) each holds. As k_member fills a
   live member's record, the member's face is read into its place's storage from the card when it holds another
   (PARTY.BIN, tools/nbake.py party_bin: AddPartyMember's cut from OUTTAKE, LoadGame's from CHARGENA or OUTTAKE): a
   member who joins, one moved by a drop, a game loaded. And as it empties a place's record, the play screen under
   the block is put back on both screens (the PC reloads PLAYFLD after a drop or a panel, and RedrawMember draws
   nothing for a member who is not there), once, unless the inventory is up (its close puts the play screen back).
   The host build draws nothing */
#include "rules.h"

u8 r_ports[6];                                  /* the portraitIndex each place's storage holds (7Fh: none) */
u8 r_bgdone[6];                                 /* the place shows the play screen (no block) */

#ifndef RULES_HOST
#define BUF ((u8 *)0x0400)
#define F_PARTY 15                              /* PARTY.BIN, the card's sixteenth file */
#define FACES 24                                /* its faces' first sector: OUTTAKE's nine, then CHARGENA's */

static const u8 block_y[3] = {2, 54, 106};      /* (src/kern/ui.asm mblocky; x 184 or 256) */
static const u16 face_at[4] = {U_FACE0, U_FACE1, U_FACE2, U_FACE3};   /* (tools/nui.py: around the effects' code) */

static u32 party_lba(void)
{
    u8 *e;

    k_rsec(BUF, 1);
    e = BUF + F_PARTY * 32 + 13;
    return ((u32)e[0] << 16) | ((u16)e[1] << 8) | e[2];
}
#endif

/* the member's face (its portraitIndex) into its place's storage, from the card; for the fifth and sixth places, their
   entries in U_PORTS (block, the address as the kernel maps a shape's page, at $4000) written then: until a face is in
   one, its entry stays 0 (no shape), since an empty storage would read as a shape of no width */
static void load_face(u8 who)
{
#ifndef RULES_HOST
    u32 at;
    u16 off, k;
    u8 blk, s, e[3];
    s8 idx;

    idx = G->chars[who].portraitIndex;
    k = idx < 0 ? (u16)(-(idx + 1)) : (u16)(9 + idx);
    if (k >= 9 + 60) {                          /* (no such face on the card: OUTTAKE's nine, CHARGENA's sixty) */
        return;
    }
    at = party_lba() + FACES + 3 * k;
    if (who < 4) {
        blk = U_FACEBK;
        off = (u16)(face_at[who] - 0x4000);
    } else if (who == 4) {
        blk = 0x1B;
        off = (u16)(r_face4_at() - 0x6000);
    } else {
        blk = 0x1C;
        off = (u16)(r_face5_at() - 0x6000);
    }
    for (s = 0; s < 3; s++) {
        k_rsec(BUF, at + s);
        k_pcopy(blk, (u16)(off + (u16)s * 512), BUF, s < 2 ? 512 : 2);
    }
    if (who >= 4) {
        e[0] = blk;
        e[1] = (u8)((off + 0x4000) >> 8);
        e[2] = (u8)(off + 0x4000);
        k_pcopy(PHYS_UI, (u16)(U_PORTS - 0x2000 + 3 * who), e, 3);
    }
    r_ports[who] = (u8)idx;
#else
    r_ports[who] = (u8)G->chars[who].portraitIndex;
#endif
}

void r_member_art(u8 who)
{
#ifndef RULES_HOST
    struct CharRec *rec;
    u32 at;
    u16 o;
    u8 s, r, y;

    rec = &G->chars[who];
    if (rec->status & 1) {
        r_bgdone[who] = 0;
        if ((s8)r_ports[who] != rec->portraitIndex) {
            load_face(who);
        }
    } else if (!r_bgdone[who] && *K_IMODE == 0) {
        at = party_lba() + 4 * (u16)who;
        k_pointer_off();
        for (s = 0; s < 4; s++) {
            k_rsec(BUF, at + s);
            for (r = 0; r < 16 && s * 16 + r < 50; r++) {
                y = (u8)(block_y[who >> 1] + s * 16 + r);
                o = (u16)y * 160 + 92 + (u16)(who & 1) * 36;   /* (x 184 or 256: CMOC types "? 128 : 92" as a
                                                                   signed char, 128 becoming -128) */
                k_pcopy((u8)(0x30 + (o >> 13)), o & 0x1FFF, BUF + r * 32, 32);
                k_pcopy((u8)(0x34 + (o >> 13)), o & 0x1FFF, BUF + r * 32, 32);
            }
        }
        k_pointer_on();
        r_bgdone[who] = 1;
    }
#else
    (void)who;
#endif
}

/* (at the boot: src/rules/enter.c) what the storages hold: the four the baker put there (the fixture's party: g_ports),
   none in the others; then every member's face read in where it is not there, alive or not (LoadGame ovl3:15B9 cuts
   each member's portrait); every place showing the play screen until a block is drawn */
void r_party_boot(void)
{
    u8 k;

    for (k = 0; k < 6; k++) {
        r_ports[k] = k < 4 ? (u8)g_ports[k] : 0x7F;
        r_bgdone[k] = 1;
    }
    for (k = 0; k < 6; k++) {
        if ((s8)r_ports[k] != G->chars[k].portraitIndex) {
            load_face(k);
        }
    }
}
