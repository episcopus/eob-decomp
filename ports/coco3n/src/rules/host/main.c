/* main.c: the rules' host build (step N5a, tools/nrules.py), the native rules compiled by the host's compiler
   for level D (docs/PLAN.md 5), beside the decomp's port.
     rules-host dice STATE N   the words r_selftest writes from the state (hex), then the state's high word
     rules-host ref COUNT      r_roll against the decomp's RollDice (082C:0458, src/E082C.C) on COUNT states:
                               every die of 1 to 127 sides from each, the sums compared; "ref: N rolls, M differ"
     rules-host ptest STATE P [SAVE]
                               r_ptest (src/rules/party.c) from the random state and the kernel's party table P (196
                               bytes, hex), on the game state of SAVE (a file, tools/nsave.py host): the six hit
                               points, the state's high word, then the message k_msg printed and the table after, in
                               hex
     rules-host sync STATE     r_sync (src/rules/sync.c) on the state (a file, the PC's order: tools/nsave.py host):
                               the kernel's party table, inventories and character information after, in hex
     rules-host names STATE    r_item_name (src/rules/names.c) of items 1 to 499 of the state, a line each
     rules-host mtest STATE SAVE LEVEL DIRCELL VCELLS
                               r_mtest (src/rules/monst.c, step N5d) on SAVE's game, LEVEL's maze and flags (4096 and
                               256 bytes: tools/nrules.py mtest), the party at DIRCELL (facing << 12 | cell),
                               the view's 15 cells VCELLS (hex words, a space between)
     rules-host ttest STATE SAVE
                               r_ttest (src/rules/clock.c, step N5c) from the random state on the game state of SAVE
                               (tools/nsave.py host): its 82 words, the state's high word, then what it printed
     rules-host levd FILE...   level D: the calls tools/levd/probe.c recorded in the decomp's port, made again on
                               the states they had (tools/nlevd.py) */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../rules.h"

/* what the CoCo keeps elsewhere: the game state's pages, the kernel's party table, its flag and its message */
struct GameState g_state;
u8 k_party[196];
u8 k_inv_t[192];
u8 k_info_t[156];
u8 k_uidirty;
u8 k_icur, k_iold;
u8 k_imode, k_uimask, k_sel, k_dir, k_level, k_viewdirty;
u16 k_cell;
u8 k_maze[4096], k_flags[256];
static u8 k_posted[POST_SIZE];
/* (step N5c) the kernel's clock (src/rules/kern.c r_clock), and whether the game ended (k_end: on the CoCo it does
   not come back) */
u32 k_ticks;
u16 k_frames, k_step;
u8 k_clk;
static int k_ended;

void k_end(void)
{
    k_ended++;
}

/* FlashPartyMembers: the PC's took 16 ticks of its clock; the host's takes the clock to where the record says the
   call ended (an X record's TICKS'), as the potion's timer is armed after it */
static u32 lv_ticks_after;

void k_flash(s8 who)
{
    (void)who;
    k_ticks = lv_ticks_after;
}

/* (step N5f) the spells' drawing and interface: counted */
static long k_bursts, k_draws, k_uis;
void k_burst(u8 mode)
{
    (void)mode;
    k_bursts++;
}

void k_spell_draw(u8 what)
{
    (void)what;
    k_draws++;
}

u8 k_smode;

void k_spell_ui(u8 what)
{
    k_uis++;
    if (what == 1) {
        r_spell_close();
    } else if (what == 5) {
        k_smode = 5;
    } else {
        k_smode = r_sp_open;
    }
}

void k_spell_panel(const u8 *buf)
{
    (void)buf;
}

void k_spell_unpanel(void)
{
}

/* (step N5e) r_now: the clock as it is now, inside a rule that took time (src/rules/kern.c); the host's: where the
   record says the call ended */
void r_now(void)
{
    k_ticks = lv_ticks_after;
}

/* (step N6d) the sounds the port played in the record's call, and the clock after each (Z records): a sound of the
   rules' takes the next of its number, else the clock at the call's end */
static int snd_n, snd_k, snd_s[64], snd_kind[64], snd_cell[64];
static u32 snd_t[64];

/* (step N8a) the songs the rules asked the player for (sound.c k_snd), for level D: in order, the driver sound and its
   distance */
int h_snd_n;
u8 h_snd_s[64], h_snd_d[64];

void h_snd(u8 song, u8 dist)
{
    if (h_snd_n < 64) {
        h_snd_s[h_snd_n] = song;
        h_snd_d[h_snd_n++] = dist;
    }
}

/* (step N8a) the rules' calls of PlaySound (kind 0) and PlaySoundAtCell (1), with the cell, in the record's run: they
   must be the PC's (its Z records), in order */
static int hc_n, hc_kind[64], hc_sound[64], hc_cell[64];

void h_call(u8 kind, u8 sound, s16 cell)
{
    if (hc_n < 64) {
        hc_kind[hc_n] = kind;
        hc_sound[hc_n] = sound;
        hc_cell[hc_n++] = cell;
    }
}

static int snd_same(char *what, size_t n, char f)
{
    int i;

    for (i = 0; i < hc_n || i < snd_n; i++) {
        if (i >= hc_n || i >= snd_n || hc_kind[i] != snd_kind[i] || hc_sound[i] != snd_s[i] || hc_cell[i] != snd_cell[i]) {
            snprintf(what, n, "W %c: sound call %d: %s %d at %d, the port's %s %d at %d", f, i,
                     i < hc_n ? (hc_kind[i] ? "AtCell" : "PlaySound") : "none", i < hc_n ? hc_sound[i] : -1,
                     i < hc_n ? hc_cell[i] : -1, i < snd_n ? (snd_kind[i] ? "AtCell" : "PlaySound") : "none",
                     i < snd_n ? snd_s[i] : -1, i < snd_n ? snd_cell[i] : -1);
            return 0;
        }
    }
    return 1;
}

void r_sound_now(u8 sound)
{
    int k = snd_k;

    while (k < snd_n && snd_s[k] != sound) {
        k++;
    }
    if (k < snd_n) {                            /* (step N8a: the clock only from the PC's sound of that number; a
                                                   check that is not level D's, the clock test, has none) */
        k_ticks = snd_t[k];
        snd_k = k + 1;
    }
}

/* (step N7a) the clock as the port's AgeCharTimers and AdvanceCharTimers started in the record's call (G records: the
   PC's clock runs while its files are read and written), in turn; else the clock at the call's end */
static int dk_n, dk_k;
static u32 dk_t[8];

void r_disk_now(void)
{
    k_ticks = dk_k < dk_n ? dk_t[dk_k++] : lv_ticks_after;
}

/* (step N5d) the level's monsters, the view's cells, the level file's records and speeds; the views the rules drew
   (DrawViewFrame from a monster's swing or its ranged attack) and the frames they waited */
s16 k_vcell[18];
static long k_views, k_waits;

void k_view_now(void)
{
    k_views++;
    k_viewdirty = 0;
}

void k_view(u8 frames)
{
    (void)frames;
    k_view_now();
    r_play_def(0);                              /* (step N8a) DrawViewFrame's PlaySoundDefault(0) */
}

void k_wait(u8 frames)
{
    (void)frames;
    k_waits++;
}

void k_items(const u8 *lists)
{
    memcpy(k_posted, lists, sizeof k_posted);
}
static char k_msgbuf[8192];
/* the two bytes MemberIs reads of a member outside the party (src/rules/party.c r_stray): the port's, from the
   record level D is making again */
static u8 lv_stray[0x1C];

u8 r_stray(s8 who, u8 field)
{
    (void)who;
    return lv_stray[field];
}

/* the messages printed since k_msgbuf was last cleared, one after the other, as the window shows them */
void k_msg(const char *s)
{
    size_t n = strlen(k_msgbuf);

    strncpy(k_msgbuf + n, s, sizeof k_msgbuf - 1 - n);
    k_msgbuf[sizeof k_msgbuf - 1] = 0;
}

/* (step N5g) the camp's drawing (none here) and its input: the PC's, recorded with the call (tools/levd/probe.c: K<key>,
   <x>,<y> for DispatchKeyWait, R<key> for ReadKey, *n a run of n), given back one call at a time. Past the record's end
   (the native read more than the PC did) an Exit, so the screen ends; in_bad says why it differs */
u8 k_camp(const u8 *blk)
{
    (void)blk;
    return 0;
}

void k_blocks(void)
{
}

static const char *in_s;
static char in_kind;
static int in_key, in_x, in_y, in_cx, in_cy, in_bad;
static long in_left;

static void in_start(const char *s)
{
    in_s = strcmp(s, "-") ? s : "";
    in_left = 0;
    in_bad = 0;
}

static int in_next(char want)
{
    int n = 0;

    if (in_left == 0) {
        if (*in_s == '/') {
            in_s++;
        }
        in_kind = *in_s;
        if (in_kind == 'K' && sscanf(in_s + 1, "%x,%d,%d*%ld%n", (unsigned *)&in_key, &in_x, &in_y, &in_left, &n) == 4) {
            in_s += 1 + n;
        } else if (in_kind == 'R' && sscanf(in_s + 1, "%x*%ld%n", (unsigned *)&in_key, &in_left, &n) == 2) {
            in_s += 1 + n;
        } else if (in_kind == 'E' && sscanf(in_s + 1, "%x,%d,%d,%d,%d*%ld%n", (unsigned *)&in_key, &in_x, &in_y, &in_cx,
                                            &in_cy, &in_left, &n) == 6) {
            in_s += 1 + n;                      /* (step N7c1) WaitKeyEvent's: the key, the pointer, the press's place */
        } else {
            in_bad = in_bad ? in_bad : 1;
            return 0;
        }
    }
    if (in_kind != want) {
        in_bad = in_bad ? in_bad : 2;
    }
    in_left--;
    return 1;
}

s16 r_key(u8 menu)
{
    if (!in_next('K')) {
        return (s16)(menu == 3 ? 0x8012 : (menu == 4 ? 0x801A : 0x8022));
    }
    r_cx = (s16)in_x;
    r_cy = (s16)in_y;
    return (s16)in_key;
}

u8 r_readkey(void)
{
    if (!in_next('R')) {
        return 1;
    }
    return in_key != 0;
}

void r_wait1(void)
{
}

/* (step N7c1) WaitKeyEvent in a panel (panels.c): the PC's recorded key, with gCursorX, gCursorY, gClickX, gClickY as
   it came; past the record's input, a confirm key (2Bh), which ends any panel's menu and box */
s16 r_pkey(void)
{
    if (!in_next('E')) {
        return 0x2B;
    }
    r_pcx = (s16)in_x;
    r_pcy = (s16)in_y;
    r_pclx = (s16)in_cx;
    r_pcly = (s16)in_cy;
    return (s16)in_key;
}

/* the pointer's icon k_pointer was last given, and how many times it was */
static int k_icon = -1, k_npointer;

void k_pointer(u8 icon)
{
    k_icon = icon;
    k_npointer++;
}

static int unhex(const char *h, u8 *out, int n)
{
    int k;
    unsigned v;

    if ((int)strlen(h) != 2 * n) {
        return 0;
    }
    for (k = 0; k < n; k++) {
        if (sscanf(h + 2 * k, "%2x", &v) != 1) {
            return 0;
        }
        out[k] = (u8)v;
    }
    return 1;
}

/* the decomp's RollDice, as src/E082C.C has it, with rand (0000:55B7) on a state of its own; int is the PC's 16
   bits where it matters (the sum), long its 32 */
static u32 ref_seed;

static s16 ref_rand(void)
{
    ref_seed = ref_seed * 0x015A4E35u + 1;
    return (s16)((ref_seed >> 16) & 0x7FFF);
}

static s16 ref_roll(s8 count, s8 sides, s8 bonus)
{
    s16 sum = 0, i, roll;

    if (sides > 0 && count > 0) {
        for (i = 0; i < count; i++) {
            roll = (s16)((s32)ref_rand() * sides / 32767) + 1;
            if (roll > sides) {
                roll -= sides;
            }
            sum += roll;
        }
    }
    return (s16)(sum + bonus);
}

/* level D (tools/nlevd.py): the calls the probe recorded in the decomp's port (tools/levd/probe.c), each made
   again here on the state it had, the answers and the states after compared. One line of counts for each kind,
   "levd KIND same differ", then a line for each of the first differences, "x FILE:LINE KIND what" */
#define LV_KINDS "DMHCUSPXQRTWZ"
#define LV_N 13
static long lv_same[LV_N], lv_bad[LV_N], lv_strays, lv_skipped;
static int lv_shown;

static void lv_differ(const char *file, long line, int kind, const char *what)
{
    lv_bad[kind]++;
    if (lv_shown++ < 20) {
        printf("x %s:%ld %c %s\n", file, line, LV_KINDS[kind], what);
    }
}

static int lv_state(const char *h, u8 *st)
{
    return unhex(h, st, (int)sizeof(struct GameState));
}

/* (step N5c) the clock a record carries: gGameTicks (hex), then gEffects' 16 entries before and after the call, of
   each its bytes 4 to 15 (period, expiry, the handler's argument, its byte, armed; the PC's order) */
static u8 lv_efx_after[192];

static u32 le32(const u8 *p)
{
    return (u32)p[0] | (u32)p[1] << 8 | (u32)p[2] << 16 | (u32)p[3] << 24;
}

static int lv_clock(const char *ticks, const char *efx, const char *efx2)
{
    u8 b[192];
    unsigned t;
    int i;

    if (sscanf(ticks, "%x", &t) != 1 || !unhex(efx, b, 192) || !unhex(efx2, lv_efx_after, 192)) {
        return 0;
    }
    k_ticks = (u32)t;
    lv_ticks_after = (u32)t;
    for (i = 0; i < 16; i++) {
        r_fx[i].period = le32(b + 12 * i);
        r_fx[i].expiry = le32(b + 12 * i + 4);
        r_fx[i].arg = (s16)(b[12 * i + 8] | b[12 * i + 9] << 8);
        r_fx[i].sub = (s8)b[12 * i + 10];
        r_fx[i].active = b[12 * i + 11];
    }
    r_due = 0;
    return 1;
}

static int lv_clock_same(char *what, size_t n, const char *name)
{
    int i;
    const u8 *p;

    for (i = 0; i < 16; i++) {
        p = lv_efx_after + 12 * i;
        if (r_fx[i].period != le32(p) || r_fx[i].expiry != le32(p + 4) || r_fx[i].arg != (s16)(p[8] | p[9] << 8)
            || r_fx[i].sub != (s8)p[10] || r_fx[i].active != p[11]) {
            snprintf(what, n, "%s: effect %d period %u expiry %u armed %d, the port's %u %u %d", name, i,
                     (unsigned)r_fx[i].period, (unsigned)r_fx[i].expiry, r_fx[i].active, (unsigned)le32(p),
                     (unsigned)le32(p + 4), p[11]);
            return 0;
        }
    }
    return 1;
}

static void lv_differ(const char *file, long line, int kind, const char *what);
static int lv_state(const char *h, u8 *st);
static char *lv_next(char *s);

/* T f who a b c d e panel region sel seed seed' TICKS EFX EFX' STATE STATE' TEXT ARG (step N5c, tools/levd/probe.c):
   f C RunCharEffects(who), F DecayMemberState, V AdvanceCharTimers, D DamageCharacter(who, a), Z
   ApplyStatusEffect(who, mask a, attack b, count c, kind d, skip e; its text ARG), G ApplyCharEffect(who, interval
   a, kind b, first_empty c) */
static void lv_timed(const char *file, long line, char *s, u8 *after)
{
    char f, what[240];
    int who, b, c, d, e, panel, region, sel, n, k;
    long a;
    unsigned seed, seed2;
    char *tk, *e1, *e2, *st, *st2, *tx, *arg;
    static u8 msg[600], text[64];
    struct CharRec *rec;

    if (sscanf(s, "T %c %d %ld %d %d %d %d %d %d %d %x %x %n", &f, &who, &a, &b, &c, &d, &e, &panel, &region, &sel,
               &seed, &seed2, &n) != 12 || who < 0 || who > 5) {
        lv_differ(file, line, 10, "unreadable, or a member outside 0 to 5");
        return;
    }
    tk = s + n;
    e1 = lv_next(tk);
    e2 = lv_next(e1);
    st = lv_next(e2);
    st2 = lv_next(st);
    tx = lv_next(st2);
    arg = lv_next(tx);
    if (arg == 0 || !lv_clock(tk, e1, e2) || !lv_state(st, (u8 *)&g_state) || !lv_state(st2, after)) {
        lv_differ(file, line, 10, "unreadable");
        return;
    }
    n = strcmp(tx, "-") ? (int)strlen(tx) / 2 : 0;
    if (n >= (int)sizeof msg || (n > 0 && !unhex(tx, msg, n))) {
        lv_differ(file, line, 10, "unreadable text");
        return;
    }
    msg[n] = 0;
    n = strcmp(arg, "-") ? (int)strlen(arg) / 2 : 0;
    if (n >= (int)sizeof text || (n > 0 && !unhex(arg, text, n))) {
        lv_differ(file, line, 10, "unreadable argument");
        return;
    }
    text[n] = 0;
    k_imode = (u8)panel;
    k_sel = (u8)sel;
    r_textwin = region == 7 ? 7 : 0;
    k_msgbuf[0] = 0;
    k_uimask = 0;
    k_ended = 0;
    r_srand((u16)(seed >> 16), (u16)seed);
    if (f == 'C') {
        r_char_effects((u8)who);
    } else if (f == 'F') {
        r_decay();
    } else if (f == 'V') {
        r_advance_timers();
    } else if (f == 'D') {
        r_damage((u8)who, (s16)a);
    } else if (f == 'Z') {
        r_status_effect((u8)who, (u8)a, (u8)(strcmp((const char *)text, "paralyzed") == 0), (s8)b, (u8)c, (s8)d,
                        (u8)e);                 /* (the text by its number: 0 "poisoned", 1 "paralyzed") */
    } else if (f == 'G') {
        r_char_effect((u8)who, (u32)a, (s8)b, (u8)c);
    } else {
        lv_differ(file, line, 10, "an unknown rule");
        return;
    }
    for (k = 0; k < (int)sizeof(struct GameState); k++) {
        if (((u8 *)&g_state)[k] != after[k]) {
            snprintf(what, sizeof what, "T %c(%d,%ld): the state's byte %04x is %02x, the port's %02x", f, who, a, k,
                     ((u8 *)&g_state)[k], after[k]);
            lv_differ(file, line, 10, what);
            return;
        }
    }
    if (r_seed != (u32)seed2) {
        snprintf(what, sizeof what, "T %c(%d,%ld): rand's state after %08x, the port's %08x", f, who, a,
                 (unsigned)r_seed, seed2);
        lv_differ(file, line, 10, what);
        return;
    }
    if (strcmp(k_msgbuf, (char *)msg)) {
        snprintf(what, sizeof what, "T %c(%d,%ld): printed \"%.60s\", the port \"%.60s\"", f, who, a, k_msgbuf,
                 (char *)msg);
        lv_differ(file, line, 10, what);
        return;
    }
    if (!lv_clock_same(what, sizeof what, "T")) {
        lv_differ(file, line, 10, what);
        return;
    }
    lv_same[10]++;
}

/* (step N5d) W f a b c d e g h i j k l cell dir panel region sel seed seed' vd vd' cnt cnt' VCELL MAZE FLAGS MONS
   STATE TICKS EFX MONS' STATE' EFX' TEXT (tools/levd/probe.c): f U UpdateMonsters(a), A AlertNearbyMonsters, I
   InitMonster(a to l), O RandomiseMonsterOffsets. MAZE, FLAGS, MONS and STATE are = for the last W record's of the
   file (w_*), MONS' and STATE' = for this record's before. Not compared: an update of a group with a ranged attacker
   hunting (its spells and missiles: N5e, N5f) */
static u8 w_maze[4096], w_flags[256], w_mons[840], w_state[sizeof(struct GameState)], w_fl[180], w_heads[2048];
static const char *w_file;
static unsigned w_t2;
static int sg1[12], sg2[12];

/* (step N5f) the spells' globals (tools/levd/probe.c spell_globals) in, and out to compare */
static void sg_set(const int *g)
{
    r_cur_spell = (s16)(s8)g[0];
    r_panel_member = (s8)g[1];
    r_item_cast_hand = (s8)g[2];
    r_caster_pos = (s8)g[3];
    r_cleric_mode = (s8)g[4];
    r_sp_level = (s8)g[5];
    r_sp_slot = (s8)g[6];
    r_expiring = (s8)g[7];
    r_cur_member = (s8)g[10];
    r_defer = (u8)g[11];
    spells_saved((s8)g[8], (s8)g[9]);
}

static int sg_same(const int *g, char *what, size_t n)
{
    int now[12];
    s8 sm, sc;

    spells_saved_get(&sm, &sc);
    now[0] = (s8)r_cur_spell, now[1] = r_panel_member, now[2] = r_item_cast_hand, now[3] = r_caster_pos;
    now[4] = r_cleric_mode, now[5] = r_sp_level, now[6] = r_sp_slot, now[7] = r_expiring, now[8] = sm, now[9] = sc;
    now[10] = r_cur_member, now[11] = r_defer;
    for (int k = 0; k < 12; k++) {
        if (now[k] != g[k] && !(k >= 8 && k <= 9)) {
            snprintf(what, n, "the spells' global %d is %d, the port's %d", k, now[k], g[k]);
            return 0;
        }
    }
    return 1;
}

static int w_field(const char *h, u8 *last, int n)
{
    if (!strcmp(h, "=")) {
        return 1;
    }
    return unhex(h, last, n);
}

/* (step N6a) the levels' INFs (I records) and the scripts' globals (tools/levd/probe.c script_globals: 14 values,
   gScriptStack's ten offsets, gEvalStack's 30 words) */
#define SX_N 54
static u8 lv_infs[13][8720];                    /* (step N6d: the INF, then its walls' table from 7500) */
static int lv_inf_have[13];

/* (step N6c) the levels' state the host build keeps (LEVELS.TMP: each level's walls and monsters, as UnpackLevelState
   leaves them), from level D's L records (the slot the port read) or its own saves, or a save's (stest); the twelve
   levels as their files have them (the maze, the wall types' flags, the INF: tools/nlevd.py's levels.bin), for a
   pack loaded (k_lstate 22); a V record: the state the port saved, which the host build's save must equal */
static u8 hs_maze[13][4096], hs_mons[13][840];
static u8 hl_maze[13][4096], hl_flags[13][256];
static int hl_have, hs_want;
static long hs_ticks = -1;                      /* a Y record: the clock as the port's LoadLevel started */
static u8 hs_vmaze[4096], hs_vmons[840];
static char hs_bad[200];

/* (step N7a) the host build's card for save.c's k_rsec and k_wsec (a file's sector n is (file << 16) + n): SAVE.DAT,
   the state's 19 sectors (hc_save); LEVELS.TMP, ten sectors a level as the card has them (8 of the maze, 2 of the
   monsters: hs_maze, hs_mons); SAVELV.DAT the same (hsv_). An F record is the PC's EOBDATA.SAV (hf_file): the one a
   LoadGame reads (the host's card made from it), or a SaveGame wrote (the host's must equal it) */
u8 k_card_buf[512];
u8 k_quit;
static u8 hc_save[19 * 512];
static u8 hsv_maze[13][4096], hsv_mons[13][840];
static u8 hf_file[0x814D];
static int hf_have;

static u8 *hc_sector(u32 lba, int *n)
{
    unsigned file = (unsigned)(lba >> 16), s = (unsigned)(lba & 0xFFFF), lv = s / 10 + 1, k = s % 10;

    *n = 512;
    if (file == 3) {
        return s < 19 ? hc_save + s * 512 : 0;
    }
    if ((file != 8 && file != 10) || lv > 12) {
        return 0;
    }
    if (k < 8) {
        return (file == 8 ? hs_maze[lv] : hsv_maze[lv]) + k * 512;
    }
    *n = k == 8 ? 512 : 840 - 512;
    return (file == 8 ? hs_mons[lv] : hsv_mons[lv]) + (k - 8) * 512;
}

u8 k_rsec(u8 *buf, u32 lba)
{
    int n;
    u8 *at = hc_sector(lba, &n);

    if (at == 0) {
        return 1;
    }
    memset(buf, 0, 512);
    memcpy(buf, at, (size_t)n);
    return 0;
}

u8 k_wsec(const u8 *buf, u32 lba)
{
    int n;
    u8 *at = hc_sector(lba, &n);

    if (at == 0) {
        return 1;
    }
    memcpy(at, buf, (size_t)n);
    return 0;
}

/* LCW (Westwood's format 80, tools/re/wwfmt.py lcw), as the PC's Unpack4 reads a level's packed walls */
static int hf_lcw(const u8 *src, int room, u8 *out, int size)
{
    int i = 0, o = 0, n, at, k;
    u8 c;

    while (o < size) {
        if (i >= room) {
            return 0;
        }
        c = src[i++];
        if (c < 0x80) {
            n = ((c >> 4) & 7) + 3;
            at = o - (((c & 0x0F) << 8) | src[i++]);
        } else if (c < 0xC0) {
            n = c & 0x3F;
            if (n == 0) {
                break;
            }
            for (k = 0; k < n && o < size; k++) {
                out[o++] = src[i++];
            }
            continue;
        } else if (c < 0xFE) {
            n = (c & 0x3F) + 3;
            at = src[i] | src[i + 1] << 8;
            i += 2;
        } else if (c == 0xFE) {
            n = src[i] | src[i + 1] << 8;
            for (k = 0; k < n && o < size; k++) {
                out[o++] = src[i + 2];
            }
            i += 3;
            continue;
        } else {
            n = src[i] | src[i + 1] << 8;
            at = src[i + 2] | src[i + 3] << 8;
            i += 4;
        }
        if (at < 0) {
            return 0;
        }
        for (k = 0; k < n && o < size; k++) {
            out[o++] = out[at + k];
        }
    }
    return o == size;
}

/* the F record's blocks: the state as SAVE.DAT holds it (the blocks less LEVELS.TMP's image), and level lv's slot (1:
   gSavedLevels has it, unpacked) */
static void hf_state(u8 *st)
{
    memcpy(st, hf_file, 0x214A);
    memcpy(st + 0x214A, hf_file + 0x80EA, 0x63);
}

static int hf_level(int lv, u8 *maze, u8 *mons)
{
    unsigned saved = hf_file[0x5B2 + 8] | hf_file[0x5B2 + 9] << 8;
    const u8 *at = hf_file + 0x214A + (lv - 1) * 0x7F8;

    memset(maze, 0, 4096);
    memset(mons, 0, 840);
    if (!(saved & (1u << (lv - 1)))) {
        return 0;
    }
    if (!hf_lcw(at, 1200, maze, 4096)) {
        return -1;
    }
    memcpy(mons, at + 1200, 840);
    return 1;
}

static int hl_load(const char *path)
{
    FILE *f = fopen(path, "rb");
    int lv;

    if (f == 0) {
        return 0;
    }
    for (lv = 1; lv <= 12; lv++) {
        if (fread(hl_maze[lv], 1, 4096, f) != 4096 || fread(hl_flags[lv], 1, 256, f) != 256
            || fread(lv_infs[lv], 1, 8720, f) != 8720) {
            fclose(f);
            return 0;
        }
        lv_inf_have[lv] = 1;
    }
    fclose(f);
    hl_have = 1;
    return 1;
}

void k_lstate(u8 op, u8 level)
{
    int k;

    if (level < 1 || level > 12) {
        return;
    }
    if (op == 20) {
        if (hs_want == level) {
            for (k = 0; k < 4096 && hs_vmaze[k] == k_maze[k]; k++) {
            }
            if (k < 4096) {
                snprintf(hs_bad, sizeof hs_bad, "SaveLevelState(%d): the maze's byte %d is %02x, the port's %02x",
                         level, k, k_maze[k], hs_vmaze[k]);
            }
            for (k = 0; k < 840 && hs_vmons[k] == ((u8 *)r_mons)[k]; k++) {
            }
            if (k < 840 && hs_bad[0] == 0) {
                snprintf(hs_bad, sizeof hs_bad, "SaveLevelState(%d): monster %d's byte %02x is %02x, the port's %02x",
                         level, k / 28, k % 28, ((u8 *)r_mons)[k], hs_vmons[k]);
            }
            hs_want = 0;
        }
        memcpy(hs_maze[level], k_maze, 4096);
        memcpy(hs_mons[level], r_mons, 840);
    } else if (op == 21) {
        memcpy(k_maze, hs_maze[level], 4096);
        memcpy(r_mons, hs_mons[level], 840);
    } else if (op == 22) {
        if (hl_have) {
            memcpy(k_maze, hl_maze[level], 4096);
            memcpy(k_flags, hl_flags[level], 256);
        }
        r_inf = lv_inf_have[level] ? lv_infs[level] : 0;
        k_level = level;
        if (hs_ticks >= 0) {
            k_ticks = (u32)hs_ticks;
            hs_ticks = -1;
        }
    }
}

static int sx_read(const char *t, long *v)
{
    char *e;
    int k;

    for (k = 0; k < SX_N; k++) {
        v[k] = strtol(t, &e, k == 11 ? 16 : 10);
        if (e == t) {
            return 0;
        }
        t = *e == ',' ? e + 1 : e;
    }
    return 1;
}

static void sx_set(const long *v)
{
    int k;

    r_etop = (s16)v[0];
    r_sdone = (u8)v[1];
    r_sdepth = (s16)v[2];
    r_scell = (s16)v[3];
    r_strig = (s16)v[4];
    r_unread = (u8)v[5];
    r_wtrig = (u8)v[6];
    r_steps = (s16)v[7];
    r_tmode = (u8)v[8];
    r_tperiod = (u16)v[9];
    r_tsteps = (u16)v[10];
    r_deadline = (u32)v[11];
    r_attr1 = (u8)v[12];
    r_attr2 = (u8)v[13];
    for (k = 0; k < 10; k++) {
        r_sstack[k] = (u16)v[14 + k];
    }
    for (k = 0; k < 30; k++) {
        r_eval[k] = (s16)v[24 + k];
    }
}

static int sx_same(const long *v, char f, char *what, size_t n, int attrs)
{
    long now[SX_N];
    int k;

    memset(now, 0, sizeof now);
    now[0] = r_etop, now[1] = r_sdone, now[2] = r_sdepth, now[3] = r_scell, now[4] = r_strig, now[5] = r_unread;
    now[6] = r_wtrig, now[7] = r_steps, now[8] = r_tmode, now[9] = r_tperiod, now[10] = r_tsteps;
    now[11] = (long)r_deadline, now[12] = r_attr1, now[13] = r_attr2;
    if (!attrs) {                               /* (the PC's message code changes gTextAttr1 and 2 while it runs: the
                                                   kernel's here) */
        now[12] = v[12], now[13] = v[13];
    }
    for (k = 0; k < 10; k++) {
        now[14 + k] = r_sstack[k];
    }
    for (k = 0; k < 30; k++) {
        now[24 + k] = r_eval[k];
    }
    for (k = 0; k < SX_N; k++) {
        if ((k == 11 ? (long)(u32)now[k] != (long)(u32)v[k] : (k >= 14 && k < 24 ? (u16)now[k] != (u16)v[k]
                                                                                : k == 12 || k == 13
                                                                                ? (u8)now[k] != (u8)v[k]
                                                                                : now[k] != v[k]))) {
            snprintf(what, n, "W %c: the scripts' global %d is %ld, the port's %ld", f, k, now[k], v[k]);
            return 0;
        }
    }
    return 1;
}

static void lv_monsters(const char *file, long line, char *s)
{
    char f, what[240];
    int a[11], cell, dir, panel, region, sel, vd, vd2, cnt, cnt2, n, k, i;

    hc_n = 0;                                   /* (step N8a) the sounds of this record's run */
    unsigned seed, seed2;
    char *vc, *mz, *fl, *mo, *st, *tk, *e1, *mo2, *st2, *e2, *tx, *ff, *hd, *mz2, *ff2, *hd2, *cm;
    static u8 cs1[CS_SIZE], cs2[CS_SIZE];
    char *inp = 0;
    int mouse = 0, ans = 0;
    int kx = 11;                                /* (step N6a) the scripts' records are kind Z */
    int sx_ok;
    long sx1[SX_N], sx2[SX_N];
    static u8 msg[8192], mons2[840], st_after[sizeof(struct GameState)], maze2[4096], fl2[180], heads2[2048];
    struct Monster *obj;

    if (w_file != file) {
        w_file = file;
        memset(w_maze, 0, sizeof w_maze);
    }
    if (s[1] == ' ' && strchr("SPTEH", s[2]) && s[2] != 0) {
        kx = 12;
    }
    {                                           /* (step N6) every record ends with the scripts' globals before and
                                                   after: cut off here, so the rest reads as before */
        char *b2 = strrchr(s, ' '), *b1;

        if (b2 != 0) {
            *b2 = 0;
        }
        b1 = b2 ? strrchr(s, ' ') : 0;
        if (b1 == 0 || !sx_read(b1 + 1, sx1) || !sx_read(b2 + 1, sx2)) {
            lv_differ(file, line, kx, "unreadable scripts' globals");
            return;
        }
        *b1 = 0;
    }
    if (sscanf(s, "W %c %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %x %x %d %d %d %d %n", &f, &a[0], &a[1],
               &a[2], &a[3], &a[4], &a[5], &a[6], &a[7], &a[8], &a[9], &a[10], &cell, &dir, &panel, &region, &sel,
               &seed, &seed2, &vd, &vd2, &cnt, &cnt2, &n) != 23) {
        lv_differ(file, line, kx, "unreadable");
        return;
    }
    vc = s + n;
    mz = lv_next(vc);
    fl = lv_next(mz);
    mo = lv_next(fl);
    st = lv_next(mo);
    tk = lv_next(st);
    e1 = lv_next(tk);
    mo2 = lv_next(e1);
    st2 = lv_next(mo2);
    e2 = lv_next(st2);
    tx = lv_next(e2);
    ff = lv_next(tx);
    hd = lv_next(ff);
    mz2 = lv_next(hd);
    ff2 = lv_next(mz2);
    hd2 = lv_next(ff2);
    cm = lv_next(hd2);
    {
        char *ta = lv_next(cm);
        char *g1 = lv_next(ta), *g2 = lv_next(g1);

        if (ta == 0 || sscanf(ta, "%x", &w_t2) != 1 || g2 == 0
            || sscanf(g1, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &sg1[0], &sg1[1], &sg1[2], &sg1[3], &sg1[4], &sg1[5],
                      &sg1[6], &sg1[7], &sg1[8], &sg1[9], &sg1[10], &sg1[11]) != 12
            || sscanf(g2, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &sg2[0], &sg2[1], &sg2[2], &sg2[3], &sg2[4], &sg2[5],
                      &sg2[6], &sg2[7], &sg2[8], &sg2[9], &sg2[10], &sg2[11]) != 12) {
            lv_differ(file, line, kx, "no TICKS' or spells' globals");
            return;
        }
    }
    if (strchr("KMRQVp", f)) {                 /* (step N5g) the camp's globals before and after, the input, the mouse */
        char *g2 = cm + strlen(cm) + 1;        /* (past TICKS' and the spells' globals before, cut above) */

        g2 += strlen(g2) + 1;
        g2 += strlen(g2) + 1;
        char *c1 = g2 ? lv_next(g2) : 0, *c2 = c1 ? lv_next(c1) : 0, *ip = c2 ? lv_next(c2) : 0;
        char *mo_ = ip ? lv_next(ip) : 0;

        if (mo_ == 0 || !unhex(c1, cs1, CS_SIZE) || !unhex(c2, cs2, CS_SIZE)) {
            lv_differ(file, line, kx, "unreadable camp fields");
            return;
        }
        inp = ip;
        mouse = atoi(mo_);
    }
    if (cm == 0 || !w_field(ff, w_fl, 180) || !w_field(hd, w_heads, 2048)) {
        lv_differ(file, line, kx, "unreadable flights or lists");
        return;
    }
    if (tx == 0 || strlen(vc) != 72 || !w_field(mz, w_maze, 4096) || !w_field(fl, w_flags, 256)
        || !w_field(mo, w_mons, 840) || !w_field(st, w_state, (int)sizeof w_state) || !lv_clock(tk, e1, e2)) {
        lv_differ(file, line, kx, "unreadable fields");
        return;
    }
    memcpy(mons2, w_mons, 840);
    memcpy(st_after, w_state, sizeof st_after);
    memcpy(maze2, w_maze, 4096);
    memcpy(fl2, w_fl, 180);
    memcpy(heads2, w_heads, 2048);
    if ((strcmp(mz2, "=") && !unhex(mz2, maze2, 4096)) || (strcmp(ff2, "=") && !unhex(ff2, fl2, 180))
        || (strcmp(hd2, "=") && !unhex(hd2, heads2, 2048))) {
        lv_differ(file, line, kx, "unreadable MAZE', FL' or HEADS'");
        return;
    }
    if (strcmp(mo2, "=") && !unhex(mo2, mons2, 840)) {
        lv_differ(file, line, kx, "unreadable MONS'");
        return;
    }
    if (strcmp(st2, "=") && !unhex(st2, st_after, (int)sizeof st_after)) {
        lv_differ(file, line, kx, "unreadable STATE'");
        return;
    }
    n = strcmp(tx, "-") ? (int)strlen(tx) / 2 : 0;
    if (n >= (int)sizeof msg || (n > 0 && !unhex(tx, msg, n))) {
        lv_differ(file, line, kx, "unreadable text");
        return;
    }
    msg[n] = 0;
    if (cnt != 0 || cnt2 != 0) {
        snprintf(what, sizeof what, "W %c: the PC's maze counts the monsters of %d cells otherwise than its records "
                 "(%d after)", f, cnt, cnt2);
        lv_differ(file, line, kx, what);
        return;
    }
    /* the call made on the record's before (the clock's end: r_now) */
    lv_ticks_after = (u32)w_t2;
    memcpy(&g_state, w_state, sizeof g_state);
    memcpy(r_mons, w_mons, 840);
    memcpy(k_maze, w_maze, 4096);
    memcpy(k_flags, w_flags, 256);
    memcpy(r_flights, w_fl, 180);
    memcpy(r_heads, w_heads, 2048);
    r_cur_member = (s8)atoi(cm);
    sg_set(sg1);
    for (i = 0; i < 18; i++) {
        unsigned v;

        sscanf(vc + 4 * i, "%4x", &v);
        k_vcell[i] = (s16)v;
    }
    /* the next record's = are this one's after */
    memcpy(w_mons, mons2, 840);
    memcpy(w_state, st_after, sizeof w_state);
    memcpy(w_maze, maze2, 4096);
    memcpy(w_fl, fl2, 180);
    memcpy(w_heads, heads2, 2048);
    sx_ok = sx1[0] >= 0 && sx1[0] <= 30 && sx1[2] >= 0 && sx1[2] <= 10;
    if (kx != 12) {                             /* (step N6) every record: the level's INF and the scripts' globals as
                                                   the port had them (the floor's and the flights' rules run scripts) */
        int lv = G->hdr.curLevel;

        r_inf = lv >= 1 && lv <= 12 && lv_inf_have[lv] ? lv_infs[lv] : 0;
        if (sx_ok) {
            sx_set(sx1);
        }
        r_sfar = 0;
    }

    if (f == 'U') {
        for (i = 0; i < 30; i++) {
            obj = &r_mons[i];
            if (obj->updateGroup == a[0] && obj->hp > 0 && obj->mode == 0 && (g_mtypes[(u8)obj->typeIndex][0x0E] & 0x40)
                && obj->actionsLeft != 0) {
                lv_skipped++;           /* a ranged attacker hunting: its spells and missiles are N5e's and N5f's */
                return;
            }
        }
    }
    k_cell = (u16)cell;
    k_dir = (u8)dir;
    r_party_cell = (s16)cell;
    k_imode = (u8)panel;
    k_sel = (u8)sel;
    r_textwin = region == 7 ? 7 : 0;
    k_viewdirty = (u8)vd;
    k_msgbuf[0] = 0;
    k_uimask = 0;
    k_ended = 0;
    r_srand((u16)(seed >> 16), (u16)seed);
    if (f == 'U') {
        r_quiet = (u8)a[1];                     /* (step N8a) gQuietMonsterUpdate as the PC had it */
        r_update_monsters((s8)a[0]);
        r_quiet = 0;
    } else if (f == 'A') {
        r_alert_all();
    } else if (f == 'I') {
        r_init_monster((u8)a[0], (s8)a[1], (s16)a[2], (s8)a[3], (s8)a[4], (s8)a[5], (s8)a[6], (s8)a[7], (s8)a[8],
                       (s16)a[9], (s16)a[10]);
    } else if (f == 'O') {
        r_monster_offsets();
    } else if (f == 'B') {
        r_use_item((u8)a[0], (u8)a[1], (s16)a[2]);
    } else if (f == 'F') {
        r_move_flights();
    } else if (f == 'D') {
        r_update_flights();
    } else if (f == 'C') {
        r_cast_spell((s16)a[0], (u8)a[1]);
    } else if (f == 'G') {
        r_cast_on_target((s8)a[0]);
    } else if (f == 'N') {
        r_turn_undead();
    } else if (f == 'W') {
        r_use_wand((u8)a[0], (u8)a[1]);
    } else if (kx == 12) {                      /* (step N6a) the scripts: the party's place from the state before */
        int lv = G->hdr.curLevel;

        if (lv < 1 || lv > 12 || !lv_inf_have[lv]) {
            lv_differ(file, line, kx, "no INF for the level");
            return;
        }
        if (sx1[0] < 0 || sx1[0] > 30 || sx1[2] < 0 || sx1[2] > 10) {
            lv_skipped++;                       /* (the PC's stacks past the native's) */
            return;
        }
        r_inf = lv_infs[lv];
        sx_set(sx1);
        k_cell = (u16)G->hdr.partyCell;
        r_party_cell = G->hdr.partyCell;
        k_dir = (u8)G->hdr.partyDir;
        k_level = (u8)lv;
        r_sfar = 0;
        if (f == 'S') {
            r_script((s16)a[0], (u8)a[1]);
        } else if (f == 'P') {
            r_move_party((s16)a[0]);
        } else if (f == 'T') {
            r_level_timer();
        } else if (f == 'H') {                  /* (step N6d) DispatchWallHandler, its press and pointer */
            r_wclick_x = (s16)a[2];
            r_wclick_y = (s16)a[3];
            r_wmouse_x = (s16)a[4];
            r_wmouse_y = (s16)a[5];
            if (r_wall((s16)a[0], (u8)a[1]) != (u8)a[6]) {
                snprintf(what, sizeof what, "W H(%d, %d): the answer differs from the port's %d", a[0], a[1], a[6]);
                lv_differ(file, line, kx, what);
                return;
            }
        } else {
            r_step_door((s16)a[0]);
        }
        if (r_sfar) {
            lv_skipped++;                       /* an overlay's panel (N7) reached */
            return;
        }
        if (!sx_same(sx2, f, what, sizeof what, 1)) {
            lv_differ(file, line, kx, what);
            return;
        }
        if (k_cell != (u16)cell || k_dir != (u8)dir) {
            snprintf(what, sizeof what, "W %c(%d): the party at %d facing %d after, the port's %d facing %d", f, a[0],
                     k_cell, k_dir, cell, dir);
            lv_differ(file, line, kx, what);
            return;
        }
    } else if (strchr("JLX", f)) {              /* (step N7a) SaveGame, LoadGame, DropCharacter (save.c) */
        u8 st[sizeof(struct GameState)], mz[4096], mo[840];
        int lv, r;

        k_party[193] = G->options[2];           /* (the options the kernel keeps, as the PC's globals before) */
        k_party[195] = (u8)((G->options[0] != 0 ? 1 : 0) | (G->options[1] != 0 ? 2 : 0));
        k_quit = 0;
        if (f != 'X' && !hf_have) {
            lv_differ(file, line, kx, "no saved game (F record) with the record");
            return;
        }
        if (f == 'L') {                         /* the host's card from the PC's file */
            hf_state(hc_save);
            for (lv = 1; lv <= 12; lv++) {
                if (hf_level(lv, hsv_maze[lv], hsv_mons[lv]) < 0) {
                    lv_differ(file, line, kx, "the saved game's level does not unpack");
                    return;
                }
            }
            ans = a[0] == -1 ? r_load_file() : r_load_game();
        } else if (f == 'J') {
            ans = r_save_game();
        } else {
            r_drop((s8)a[0]);
        }
        if (f != 'X' && ans != a[10]) {
            snprintf(what, sizeof what, "W %c: answered %d, the port %d", f, ans, a[10]);
            lv_differ(file, line, kx, what);
            return;
        }
        if (f == 'J') {                         /* what the host wrote, against the PC's file */
            hf_state(st);
            for (k = 0; k < (int)sizeof st; k++) {
                if (hc_save[k] != st[k]) {
                    snprintf(what, sizeof what, "W J: the saved state's byte %04x is %02x, the PC's %02x", k,
                             hc_save[k], st[k]);
                    lv_differ(file, line, kx, what);
                    return;
                }
            }
            for (lv = 1; lv <= 12; lv++) {
                r = hf_level(lv, mz, mo);
                if (r < 0 || (r > 0 && (memcmp(mz, hsv_maze[lv], 4096) || memcmp(mo, hsv_mons[lv], 840)))) {
                    snprintf(what, sizeof what, "W J: the saved level %d differs from the PC's", lv);
                    lv_differ(file, line, kx, what);
                    return;
                }
            }
        }
        if (k_cell != (u16)cell || k_dir != (u8)dir || k_sel != (u8)sel) {
            snprintf(what, sizeof what, "W %c: the party at %d facing %d, member %d selected, the port's %d, %d, %d",
                     f, k_cell, k_dir, k_sel, cell, dir, sel);
            lv_differ(file, line, kx, what);
            return;
        }
        hf_have = 0;
    } else if (f == 'k') {                      /* (step N9b) HandleMapKey */
        k_icur = (u8)a[1];
        r_pick_pos = (u8)a[2];
        r_pick_first = (s16)a[3];
        k_sel = (u8)a[4];
        r_map_key((u8)a[0]);
        if (k_icur != (u8)a[5] || r_pick_pos != (u8)a[6] || r_pick_first != (s16)a[7] || k_sel != (u8)sel) {
            snprintf(what, sizeof what, "k(%d): the cursor at %d, gPickViewPos %d, gPickFirstItem %d, member %d after; the port's "
                     "%d, %d, %d, %d", a[0], k_icur, r_pick_pos, r_pick_first, k_sel, a[5], a[6], a[7], sel);
            lv_differ(file, line, kx, what);
            return;
        }
    } else if (f == 'm' || f == 'n') {          /* PickOrSwapMember, CancelMemberSwap */
        r_sp_open = (u8)a[1];
        k_party[194] = (u8)a[2];
        k_sel = (u8)a[4];
        r_swap(f == 'm' ? (u8)a[0] : 0xFF);
        if (k_party[194] != (u8)a[3] || k_sel != (u8)sel || k_smode != (a[3] == -1 ? 0 : 4)) {
            snprintf(what, sizeof what, "%c(%d): member %d being moved, %d selected, the nodes' mode %d after; the port's %d, "
                     "%d", f, a[0], (s8)k_party[194], k_sel, k_smode, a[3], sel);
            lv_differ(file, line, kx, what);
            return;
        }
        k_smode = 0;
        k_party[194] = 0xFF;
        r_sp_open = 0;
    } else if (strchr("KMRQVp", f)) {
        memcpy(r_cs, cs1, CS_SIZE);
        r_mouse_off = (u8)mouse;
        in_start(inp);
        if (f == 'p') {                         /* (step N7c1) CharOverlay: a panel, with window 9's cursor before */
            r_w9col = (u8)a[1];
            r_w9row = (u8)a[2];
            r_w9a1 = (u8)a[3];
            r_disk_now();                       /* (the clock as it took window 9, after its files: a G record) */
            r_panel((u8)a[0]);
        } else if (f == 'K') {
            ans = r_select_member((u8)a[0]);
        } else if (f == 'M') {
            r_spell_screen((s8)a[0], (u8)a[1]);
        } else if (f == 'R') {
            ans = r_rest();
        } else if (f == 'V') {                  /* (step N7b) ScribeScrolls */
            r_scribe();
        } else {
            r_sort_spells((u8)a[0]);
        }
        if (in_bad == 0 && (in_left != 0 || *in_s != 0)) {
            in_bad = 3;
        }
        if (in_bad) {
            snprintf(what, sizeof what, "%c(%d): the input read otherwise than the PC's (%s)", f, a[0],
                     in_bad == 1 ? "more of it" : in_bad == 2 ? "a key where a ReadKey was, or the other way" : "less");
            lv_differ(file, line, kx, what);
            return;
        }
        if (f == 'p' && (r_w9col != (u8)a[4] || r_w9row != (u8)a[5] || r_w9a1 != (u8)a[6])) {
            snprintf(what, sizeof what, "p(%d): window 9's cursor after at %d, %d (colour %d), the port's %d, %d (%d)",
                     a[0], r_w9col, r_w9row, r_w9a1, a[4], a[5], a[6]);
            lv_differ(file, line, kx, what);
            return;
        }
        if ((f == 'K' || f == 'R') && ans != a[10]) {
            snprintf(what, sizeof what, "%c(%d): answered %d, the port %d", f, a[0], ans, a[10]);
            lv_differ(file, line, kx, what);
            return;
        }
        for (k = 0; k < CS_SIZE; k++) {
            if (r_cs[k] != cs2[k]) {
                snprintf(what, sizeof what, "%c(%d): the camp's global ds:%04X is %02x, the port's %02x", f, a[0],
                         0xFD9A + k, r_cs[k], cs2[k]);
                lv_differ(file, line, kx, what);
                return;
            }
        }
        if (f == 'p') {                         /* (step N7c1) the PC's clock runs while a panel reads its files and
                                                   waits for the player: as given, as its input is */
            k_ticks = (u32)w_t2;
        }
        if (k_ticks != (u32)w_t2) {
            snprintf(what, sizeof what, "%c(%d): the clock after %08x, the port's %08x", f, a[0], (unsigned)k_ticks,
                     w_t2);
            lv_differ(file, line, kx, what);
            return;
        }
    } else {
        lv_differ(file, line, kx, "an unknown rule");
        return;
    }
    if (hs_bad[0] || hs_want) {                 /* (step N6c) a level's state saved otherwise, or not at all */
        if (hs_bad[0] == 0) {
            snprintf(hs_bad, sizeof hs_bad, "the port saved level %d's state, the host build did not", hs_want);
        }
        lv_differ(file, line, kx, hs_bad);
        hs_bad[0] = 0;
        hs_want = 0;
        hs_ticks = -1;
        return;
    }
    hs_ticks = -1;
    if (kx != 12 && sx_ok) {                    /* (step N6) a script the rule ran */
        if (r_sfar) {
            lv_skipped++;
            return;
        }
        if (!sx_same(sx2, f, what, sizeof what, 0)) {
            lv_differ(file, line, kx, what);
            return;
        }
    }
    for (k = 0; k < 840; k++) {
        if (((u8 *)r_mons)[k] != mons2[k]) {
            snprintf(what, sizeof what, "W %c(%d): monster %d's byte %02x is %02x, the port's %02x", f, a[0], k / 28,
                     k % 28, ((u8 *)r_mons)[k], mons2[k]);
            lv_differ(file, line, kx, what);
            return;
        }
    }
    for (k = 0; k < (int)sizeof(struct GameState); k++) {
        if (((u8 *)&g_state)[k] != st_after[k]) {
            snprintf(what, sizeof what, "W %c(%d): the state's byte %04x is %02x, the port's %02x", f, a[0], k,
                     ((u8 *)&g_state)[k], st_after[k]);
            lv_differ(file, line, kx, what);
            return;
        }
    }
    if (r_seed != (u32)seed2) {
        snprintf(what, sizeof what, "W %c(%d): rand's state after %08x, the port's %08x", f, a[0], (unsigned)r_seed,
                 seed2);
        lv_differ(file, line, kx, what);
        return;
    }
    if (strcmp(k_msgbuf, (char *)msg)) {
        size_t at = 0;

        while (k_msgbuf[at] != 0 && k_msgbuf[at] == (char)msg[at]) {
            at++;
        }
        at = at > 20 ? at - 20 : 0;
        snprintf(what, sizeof what, "W %c(%d): printed \"%.60s\", the port \"%.60s\" (from byte %u)", f, a[0],
                 k_msgbuf + at, (char *)msg + at, (unsigned)at);
        lv_differ(file, line, kx, what);
        return;
    }
    if (memcmp(k_maze, maze2, 4096)) {
        snprintf(what, sizeof what, "W %c(%d): the maze differs from the port's", f, a[0]);
        lv_differ(file, line, kx, what);
        return;
    }
    for (k = 0; k < 180; k++) {
        if (((u8 *)r_flights)[k] != fl2[k]) {
            snprintf(what, sizeof what, "W %c(%d): flight %d's byte %02x is %02x, the port's %02x", f, a[0], k / 18,
                     k % 18, ((u8 *)r_flights)[k], fl2[k]);
            lv_differ(file, line, kx, what);
            return;
        }
    }
    for (k = 0; k < 1024; k++) {
        if ((u16)r_heads[k] != (u16)(heads2[2 * k] | heads2[2 * k + 1] << 8)) {
            snprintf(what, sizeof what, "W %c(%d): cell %d's list starts at %d, the port's at %d", f, a[0], k,
                     r_heads[k], (s16)(heads2[2 * k] | heads2[2 * k + 1] << 8));
            lv_differ(file, line, kx, what);
            return;
        }
    }
    if (k_viewdirty != (u8)vd2) {
        snprintf(what, sizeof what, "W %c(%d): gViewDirty after %d, the port's %d", f, a[0], k_viewdirty, vd2);
        lv_differ(file, line, kx, what);
        return;
    }
    if (!lv_clock_same(what, sizeof what, "W")) {
        lv_differ(file, line, kx, what);
        return;
    }
    if (!sg_same(sg2, what, sizeof what)) {
        lv_differ(file, line, kx, what);
        return;
    }
    lv_same[kx]++;
    if (!snd_same(what, sizeof what, f)) {      /* (step N8a) the sounds, a kind of their own */
        lv_differ(file, line, 12, what);
        return;
    }
    lv_same[12]++;
}

/* the token after s's first space, s cut there (0 when there is none) */
static char *lv_next(char *s)
{
    char *p = s != 0 ? strchr(s, ' ') : 0;

    if (p == 0) {
        return 0;
    }
    *p = 0;
    return p + 1;
}

static void lv_line(const char *file, long line, char *s)
{
    char what[240];
    static u8 after[sizeof(struct GameState)];
    static const char *o_file;
    static int o_off, o_cur;                    /* (step N9b) the last O line's, as the records' calls start */

    if (o_file != file) {
        o_file = file;
        o_off = o_cur = 0;
    }
    if (s[0] == 'O') {
        if (sscanf(s, "O %d %d", &o_off, &o_cur) != 2) {
            lv_differ(file, line, 7, "an unreadable O line");
        }
        return;
    }
    r_mouse_off = (u8)o_off;
    k_icur = (u8)o_cur;
    if (s[0] == 'D') {
        unsigned seed, seed2;
        int c, n, b, a;
        s16 got;

        if (sscanf(s, "D %x %d %d %d %d %x", &seed, &c, &n, &b, &a, &seed2) != 6) {
            lv_differ(file, line, 0, "unreadable");
            return;
        }
        r_srand((u16)(seed >> 16), (u16)seed);
        got = r_roll((s8)c, (s8)n, (s8)b);
        if (got != (s16)a || r_seed != (u32)seed2) {
            snprintf(what, sizeof what, "RollDice(%d,%d,%d) from %08x: %d %08x, the port's %d %08x", c, n, b, seed,
                     got, (unsigned)r_seed, a, seed2);
            lv_differ(file, line, 0, what);
            return;
        }
        lv_same[0]++;
    } else if (s[0] == 'M') {
        int who, mask, a, off;
        u8 got;
        static u8 rec243[sizeof(struct CharRec)];

        if (sscanf(s, "M %d %d %d %n", &who, &mask, &a, &off) != 3 || who < -1 || who > 6 || mask < 0 || mask > 255) {
            lv_differ(file, line, 1, "unreadable, or arguments outside the native rules' types");
            return;
        }
        memset(&g_state, 0, sizeof g_state);
        if (!unhex(s + off, who >= 0 && who < 6 ? (u8 *)&G->chars[who] : rec243, (int)sizeof(struct CharRec))) {
            lv_differ(file, line, 1, "unreadable record");
            return;
        }
        if (who < 0 || who > 5) {
            memcpy(lv_stray, rec243, sizeof lv_stray);
            lv_strays++;
        }
        got = r_member_is((s8)who, (u8)mask);
        if (got != a) {
            snprintf(what, sizeof what, "MemberIs(%d,%d): %d, the port's %d", who, mask, got, a);
            lv_differ(file, line, 1, what);
            return;
        }
        lv_same[1]++;
    } else if (s[0] == 'H') {
        int who, amount, redraws, off, k;
        char *sp;
        struct CharRec *rec;
        u8 *p;

        if (sscanf(s, "H %d %d %d %n", &who, &amount, &redraws, &off) != 3 || who < 0 || who > 5) {
            lv_differ(file, line, 2, "unreadable, or a member outside 0 to 5");
            return;
        }
        sp = strchr(s + off, ' ');
        if (sp == 0) {
            lv_differ(file, line, 2, "unreadable");
            return;
        }
        *sp = 0;
        if (!lv_state(s + off, (u8 *)&g_state) || !lv_state(sp + 1, after)) {
            lv_differ(file, line, 2, "unreadable state");
            return;
        }
        memset(k_party, 0, sizeof k_party);
        k_uimask = 0;
        r_heal((u8)who, (s16)amount);
        for (k = 0; k < (int)sizeof after; k++) {
            if (((u8 *)&g_state)[k] != after[k]) {
                snprintf(what, sizeof what, "HealCharacter(%d,%d): the state's byte %04x is %02x, the port's %02x", who,
                         amount, k, ((u8 *)&g_state)[k], after[k]);
                lv_differ(file, line, 2, what);
                return;
            }
        }
        if (((k_uimask >> who) & 1) != (redraws != 0)) {
            snprintf(what, sizeof what, "HealCharacter(%d,%d): block asked for %d, the port's RedrawMember %d times",
                     who, amount, (k_uimask >> who) & 1, redraws);
            lv_differ(file, line, 2, what);
            return;
        }
        rec = &G->chars[who];
        p = k_party + who * 32;
        if (((k_uimask >> who) & 1) && (p[K_P_STATUS] != rec->status || (s8)p[K_P_HP] != rec->hp || (s8)p[K_P_MAXHP] != rec->maxHp)) {
            snprintf(what, sizeof what, "HealCharacter(%d,%d): the kernel's table not the state's", who, amount);
            lv_differ(file, line, 2, what);
            return;
        }
        lv_same[2]++;
    } else if (s[0] == 'C' || s[0] == 'U') {
        int kind = s[0] == 'C' ? 3 : 4;
        int who, arg, a, off;
        s16 i0, i1;
        s8 got;
        char *p1, *p2;
        static u8 rec[sizeof(struct ItemRecord)];

        if (sscanf(s + 1, " %d %d %d %n", &who, &arg, &a, &off) != 3 || who < 0 || who > 5) {
            lv_differ(file, line, kind, "unreadable, or a member outside 0 to 5");
            return;
        }
        memset(&g_state, 0, sizeof g_state);
        p1 = strchr(s + 1 + off, ' ');
        if (p1 == 0) {
            lv_differ(file, line, kind, "unreadable");
            return;
        }
        *p1++ = 0;
        if (!unhex(s + 1 + off, (u8 *)&G->chars[who], (int)sizeof(struct CharRec))) {
            lv_differ(file, line, kind, "unreadable record");
            return;
        }
        {
            char *sp = strrchr(p1, ' ');        /* (step N5f) gSpellItemTypes, the last field */

            if (sp != 0 && strlen(sp + 1) == 192) {
                unhex(sp + 1, (u8 *)G->spellItemTypes, 96);
                *sp = 0;
            }
        }
        if (kind == 3) {
            if (arg < 0 || arg >= 500 || !unhex(p1, (u8 *)&G->items[arg], (int)sizeof(struct ItemRecord))) {
                lv_differ(file, line, kind, "an item outside 0 to 499, or an unreadable record");
                return;
            }
            got = r_class_allowed((u8)who, (s16)arg);
        } else {
            i0 = G->chars[who].items[0];
            i1 = G->chars[who].items[1];
            p2 = strchr(p1, ' ');
            if (p2 == 0 || i0 < 0 || i0 >= 500 || i1 < 0 || i1 >= 500 || arg < 0 || arg > 1) {
                lv_differ(file, line, kind, "unreadable, or items or a hand outside the native rules' range");
                return;
            }
            *p2++ = 0;
            if (!unhex(p1, rec, (int)sizeof rec)) {
                lv_differ(file, line, kind, "unreadable record");
                return;
            }
            memcpy(&G->items[i0], rec, sizeof rec);
            if (!unhex(p2, rec, (int)sizeof rec)) {
                lv_differ(file, line, kind, "unreadable record");
                return;
            }
            memcpy(&G->items[i1], rec, sizeof rec);
            got = r_can_use_hand((u8)who, (u8)arg);
        }
        if (got != a) {
            snprintf(what, sizeof what, "%s(%d,%d): %d, the port's %d", kind == 3 ? "ItemClassAllowed" : "CanUseHand",
                     who, arg, got, a);
            lv_differ(file, line, kind, what);
            return;
        }
        lv_same[kind]++;
    } else if (s[0] == 'P') {
        int item, region, off, flags, after, hx, hy, n, k;
        char rec[29], text[520];
        u8 msg[260];

        if (sscanf(s, "P %d %d %d %d %d %d %d %28s %519s", &item, &region, &off, &flags, &after, &hx, &hy, rec, text)
            != 9 || item < 0 || item >= 500) {
            lv_differ(file, line, 6, "unreadable, or an item outside 0 to 499");
            return;
        }
        memset(&g_state, 0, sizeof g_state);
        if (!unhex(rec, (u8 *)&G->items[item], (int)sizeof(struct ItemRecord))) {
            lv_differ(file, line, 6, "unreadable record");
            return;
        }
        if (((G->items[item].flags & 0x80) && (flags & 1))) {
            lv_skipped++;               /* the remapped icon (N5f): not compared yet */
            return;
        }
        n = strcmp(text, "-") ? (int)strlen(text) / 2 : 0;
        if (n > 0 && !unhex(text, msg, n)) {
            lv_differ(file, line, 6, "unreadable text");
            return;
        }
        msg[n] = 0;
        G->hdr.mouseItem = (s16)(off != 0 ? after : item + 1);   /* (step N9b: the mouse off, it stays as it was) */
        r_textwin = region == 7 ? 7 : 0;
        k_msgbuf[0] = 0;
        k_icon = -1;
        r_set_mouse_item((s16)item);
        k = k_icon > 0 ? 8 : 0;
        if (off != 0) {                         /* (step N9b: the mouse off, the pointer's shape left as it was: the
                                                   hot spot not this call's) */
            k = hx;
        }
        if (G->hdr.mouseItem != after || strcmp(k_msgbuf, (char *)msg) || hx != k || hy != k) {
            snprintf(what, sizeof what, "SetMouseItem(%d): carried %d, hot spot %d, text \"%.40s\"; the port's %d, (%d, %d),"
                     " \"%.40s\"", item, G->hdr.mouseItem, k, k_msgbuf, after, hx, hy, (char *)msg);
            lv_differ(file, line, 6, what);
            return;
        }
        lv_same[6]++;
    } else if (s[0] == 'X') {
        char f;
        int who, arg, panel, region, off, n, k;
        unsigned seed, seed2;
        char *b, *a, *t, *c1, *c2, *c3, *c4;
        unsigned t2;
        static u8 msg[600];

        if (sscanf(s, "X %c %d %d %d %d %d %x %x %n", &f, &who, &arg, &panel, &region, &off, &seed, &seed2, &n) != 8
            || who < 0 || who > 5
            || arg < 0 || arg > 26) {
            lv_differ(file, line, 7, "unreadable, or a member or place outside the native rules' range");
            return;
        }
        b = s + n;
        a = strchr(b, ' ');
        t = a ? strchr(a + 1, ' ') : 0;
        if (t == 0) {
            lv_differ(file, line, 7, "unreadable");
            return;
        }
        *a++ = 0;
        *t++ = 0;
        c1 = lv_next(t);
        c2 = lv_next(c1);
        c3 = lv_next(c2);
        c4 = lv_next(c3);
        if (c4 == 0 || !lv_clock(c1, c2, c3) || sscanf(c4, "%x", &t2) != 1) {
            lv_differ(file, line, 7, "unreadable clock");
            return;
        }
        lv_ticks_after = (u32)t2;
        if (!lv_state(b, (u8 *)&g_state) || !lv_state(a, after)) {
            lv_differ(file, line, 7, "unreadable state");
            return;
        }
        n = strcmp(t, "-") ? (int)strlen(t) / 2 : 0;
        if (n >= (int)sizeof msg || (n > 0 && !unhex(t, msg, n))) {
            lv_differ(file, line, 7, "unreadable text");
            return;
        }
        msg[n] = 0;
        k_imode = (u8)panel;
        r_srand((u16)(seed >> 16), (u16)seed);
        r_textwin = region == 7 ? 7 : 0;
        k_msgbuf[0] = 0;
        k_uimask = 0;
        if (f == 'S') {
            r_swap_item((u8)who, (u8)arg);
        } else if (f == 'A') {
            r_armour_class((u8)who);
        } else if (f == 'E') {
            r_apply_item((u8)who, (u8)arg);
        } else if (f == 'I') {
            k_sel = (u8)who;
            r_click_slot((u8)arg);
        } else if (f == 'F') {
            k_sel = (u8)who;
            r_eat();
        } else if (f == 'r') {                  /* (step N7d3) character creation's rules */
            s16 lo[7], hi[7];

            r_roll_stats((u8)who, (u8)who, lo, hi);
        } else if (f == 'q') {
            r_give_start();
        } else if (f == 'b') {
            r_give_books();
        } else if (f == 'z') {
            r_base_stats();
        } else if (f == 'U') {
            {
                s16 it = G->chars[who].items[arg];
                u8 cls = g_item_types[(u8)G->items[it].type][14] & 0x7F;

                if ((cls >= 1 && cls <= 3) || cls == 9 || cls == 10 || cls == 18) {
                    lv_skipped++;       /* a blow, a throw, a shot (UseItem's W record compares it, step N5e); a
                                           scroll's or wand's spell (CastSpell's and UseWandItem's, step N5f) */
                    return;
                }
            }
            if (r_use_slot((u8)who, (u8)arg)) {
                lv_skipped++;           /* an attack, a spell, a cast, a wand, a panel: later steps */
                return;
            }
        } else {
            lv_differ(file, line, 7, "an unknown rule");
            return;
        }
        for (k = 0; k < (int)sizeof after; k++) {
            if (((u8 *)&g_state)[k] != after[k]) {
                snprintf(what, sizeof what, "%c(%d,%d): the state's byte %04x is %02x, the port's %02x", f, who, arg, k,
                         ((u8 *)&g_state)[k], after[k]);
                lv_differ(file, line, 7, what);
                return;
            }
        }
        if (r_seed != (u32)seed2) {
            snprintf(what, sizeof what, "%c(%d,%d): rand's state after %08x, the port's %08x", f, who, arg,
                     (unsigned)r_seed, seed2);
            lv_differ(file, line, 7, what);
            return;
        }
        if (strcmp(k_msgbuf, (char *)msg)) {
            snprintf(what, sizeof what, "%c(%d,%d): printed \"%.60s\", the port \"%.60s\"", f, who, arg, k_msgbuf,
                     (char *)msg);
            lv_differ(file, line, 7, what);
            return;
        }
        if (!lv_clock_same(what, sizeof what, "X")) {
            lv_differ(file, line, 7, what);
            return;
        }
        lv_same[7]++;
    } else if (s[0] == 'T') {
        lv_timed(file, line, s, after);
    } else if (s[0] == 'W') {
        lv_monsters(file, line, s);
        snd_n = snd_k = 0;
        dk_n = dk_k = 0;
    } else if (s[0] == 'G') {                   /* (step N7a) the clock as the port aged or advanced the timers */
        unsigned long t;

        if (sscanf(s, "G %lu", &t) == 1 && dk_n < 8) {
            dk_t[dk_n++] = (u32)t;
        }
    } else if (s[0] == 'Z') {                   /* (step N6d) a sound the port played, the clock after it */
        unsigned long t;
        int so;

        int kd = 0, ce = 0;

        if (sscanf(s, "Z %d %lu %d %d", &so, &t, &kd, &ce) >= 2 && snd_n < 64) {
            snd_s[snd_n] = so;
            snd_kind[snd_n] = kd;
            snd_cell[snd_n] = ce;
            snd_t[snd_n++] = (u32)t;
        }
    } else if (s[0] == 'Y') {                   /* (step N6c) the clock as the port's LoadLevel started */
        int lv;

        if (sscanf(s, "Y %d %ld", &lv, &hs_ticks) != 2) {
            lv_differ(file, line, 12, "an unreadable LoadLevel");
        }
    } else if (s[0] == 'F') {                   /* (step N7a) the PC's saved game */
        hf_have = unhex(s + 2, hf_file, (int)sizeof hf_file);
        if (!hf_have) {
            lv_differ(file, line, 11, "an unreadable saved game");
        }
    } else if (s[0] == 'L' || s[0] == 'V') {    /* (step N6c) a level's state: read by the port, or saved by it */
        int lv, n;
        char *m;

        if (sscanf(s + 1, " %d %n", &lv, &n) != 1 || lv < 1 || lv > 12 || (m = strchr(s + 1 + n, ' ')) == 0
            || (*m = 0, !unhex(s + 1 + n, s[0] == 'L' ? hs_maze[lv] : hs_vmaze, 4096))
            || !unhex(m + 1, s[0] == 'L' ? hs_mons[lv] : hs_vmons, 840)) {
            lv_differ(file, line, 12, "an unreadable level's state");
            return;
        }
        if (s[0] == 'V') {
            hs_want = lv;
        }
    } else if (s[0] == 'I') {                   /* (step N6a) a level's INF */
        int lv, n;

        if (sscanf(s, "I %d %n", &lv, &n) != 1 || lv < 1 || lv > 12 || !unhex(s + n, lv_infs[lv], 7500)) {
            lv_differ(file, line, 12, "unreadable INF");
            return;
        }
        lv_inf_have[lv] = 1;
    } else if (s[0] == 'Q') {
        int slot, cell, dir, front, wall, flags, h0, h1, a0, a1, region, n, ahead, k;
        unsigned seed, seed2;
        char *b, *a, *t;
        static u8 msg[600];
        static const s8 step[4] = {-32, 1, 32, -1};

        if (sscanf(s, "Q %d %d %d %d %d %d %d %d %d %d %d %x %x %n", &slot, &cell, &dir, &front, &wall, &flags, &h0,
                   &h1, &a0, &a1, &region, &seed, &seed2, &n) != 13 || slot < 0 || slot > 3) {
            lv_differ(file, line, 8, "unreadable, or a slot outside 0 to 3");
            return;
        }
        if (front != ((dir + 2) & 3)) {
            snprintf(what, sizeof what, "ClickFloorItem: gViewFrontSide %d, not the side the party faces (%d)", front,
                     (dir + 2) & 3);
            lv_differ(file, line, 8, what);
            return;
        }
        b = s + n;
        a = strchr(b, ' ');
        t = a ? strchr(a + 1, ' ') : 0;
        if (t == 0) {
            lv_differ(file, line, 8, "unreadable");
            return;
        }
        *a++ = 0;
        *t++ = 0;
        if (!lv_state(b, (u8 *)&g_state) || !lv_state(a, after)) {
            lv_differ(file, line, 8, "unreadable state");
            return;
        }
        n = strcmp(t, "-") ? (int)strlen(t) / 2 : 0;
        if (n >= (int)sizeof msg || (n > 0 && !unhex(t, msg, n))) {
            lv_differ(file, line, 8, "unreadable text");
            return;
        }
        msg[n] = 0;
        ahead = (cell + step[dir & 3]) & 1023;
        memset(r_heads, 0, sizeof r_heads);
        r_heads[cell & 1023] = (s16)h0;
        r_heads[ahead] = (s16)h1;
        memset(k_maze, 0, sizeof k_maze);
        memset(k_flags, 0, sizeof k_flags);
        k_maze[ahead * 4 + ((dir + 2) & 3)] = (u8)wall;
        k_flags[(u8)wall] = (u8)flags;
        k_cell = (u16)cell;
        k_dir = (u8)dir;
        r_srand((u16)(seed >> 16), (u16)seed);
        r_textwin = region == 7 ? 7 : 0;
        k_msgbuf[0] = 0;
        r_click_floor((u8)slot);
        for (k = 0; k < (int)sizeof after; k++) {
            if (((u8 *)&g_state)[k] != after[k]) {
                snprintf(what, sizeof what, "ClickFloorItem(%d): the state's byte %04x is %02x, the port's %02x", slot, k,
                         ((u8 *)&g_state)[k], after[k]);
                lv_differ(file, line, 8, what);
                return;
            }
        }
        if (r_heads[cell & 1023] != a0 || r_heads[ahead] != a1 || strcmp(k_msgbuf, (char *)msg) || r_seed != seed2) {
            snprintf(what, sizeof what, "ClickFloorItem(%d): heads %d %d, the port's %d %d; printed \"%.40s\", the "
                     "port \"%.40s\"", slot, r_heads[cell & 1023], r_heads[ahead], a0, a1, k_msgbuf, (char *)msg);
            lv_differ(file, line, 8, what);
            return;
        }
        lv_same[8]++;
    } else if (s[0] == 'R') {
        int level, n, k;
        unsigned v;
        char *hb, *b, *a, *ha;

        if (sscanf(s, "R %d %n", &level, &n) != 1) {
            lv_differ(file, line, 9, "unreadable");
            return;
        }
        hb = s + n;
        b = strchr(hb, ' ');
        a = b ? strchr(b + 1, ' ') : 0;
        ha = a ? strchr(a + 1, ' ') : 0;
        if (ha == 0) {
            lv_differ(file, line, 9, "unreadable");
            return;
        }
        *b++ = 0;
        *a++ = 0;
        *ha++ = 0;
        for (k = 0; k < 1024; k++) {
            if (sscanf(hb + 4 * k, "%4x", &v) != 1 || v != 0) {
                lv_differ(file, line, 9, "RebuildItemList: a head not 0 before it (the level's maze had lists)");
                return;
            }
        }
        if (!lv_state(b, (u8 *)&g_state) || !lv_state(a, after)) {
            lv_differ(file, line, 9, "unreadable state");
            return;
        }
        r_level((u8)level);
        for (k = 0; k < (int)sizeof after; k++) {
            if (((u8 *)&g_state)[k] != after[k]) {
                snprintf(what, sizeof what, "RebuildItemList(%d): the state's byte %04x is %02x, the port's %02x", level,
                         k, ((u8 *)&g_state)[k], after[k]);
                lv_differ(file, line, 9, what);
                return;
            }
        }
        for (k = 0; k < 1024; k++) {
            if (sscanf(ha + 4 * k, "%4x", &v) != 1 || (u16)r_heads[k] != (u16)v) {
                snprintf(what, sizeof what, "RebuildItemList(%d): cell %d's head %d, the port's %d", level, k,
                         r_heads[k], (s16)v);
                lv_differ(file, line, 9, what);
                return;
            }
        }
        lv_same[9]++;
    } else if (s[0] == 'S') {
        int head, target, type, count, a, off;
        s16 got;

        if (sscanf(s, "S %d %d %d %d %d %n", &head, &target, &type, &count, &a, &off) != 5 || count < 0 ||
            count > 255 || head < 0 || head >= 500) {
            lv_differ(file, line, 5, "unreadable, or arguments outside the native rules' types");
            return;
        }
        memset(&g_state, 0, sizeof g_state);
        if (!unhex(s + off, (u8 *)G->items, (int)sizeof G->items)) {
            lv_differ(file, line, 5, "unreadable items");
            return;
        }
        got = r_scan_list((s16)head, (s16)target, (s16)type, (u8)count);
        if (got != a) {
            snprintf(what, sizeof what, "ScanListItem(%d,%d,%d,%d): %d, the port's %d", head, target, type, count,
                     got, a);
            lv_differ(file, line, 5, what);
            return;
        }
        lv_same[5]++;
    }
}

static int levd(int n, char **files)
{
    char *s = 0;
    size_t cap = 0;
    ssize_t len;
    long line;
    int k;
    FILE *f;

    if (getenv("LEVD_LEVELS") && !hl_load(getenv("LEVD_LEVELS"))) {
        printf("x levels.bin:0 D unreadable levels\n");
    }
    for (k = 0; k < n; k++) {
        f = fopen(files[k], "r");
        if (f == 0) {
            printf("x %s:0 D unreadable file\n", files[k]);
            lv_bad[0]++;
            continue;
        }
        line = 0;
        while ((len = getline(&s, &cap, f)) > 0) {
            line++;
            if (s[len - 1] == '\n') {
                s[len - 1] = 0;
            }
            lv_line(files[k], line, s);
        }
        fclose(f);
    }
    free(s);
    for (k = 0; k < LV_N; k++) {
        printf("levd %c %ld %ld\n", LV_KINDS[k], lv_same[k], lv_bad[k]);
        lv_bad[0] += k ? lv_bad[k] : 0;
    }
    {
        extern long r_opcount[26], r_excount[39];

        printf("levd ops");
        for (k = 0; k < 26; k++) {
            printf(" %ld", r_opcount[k]);
        }
        printf("\nlevd exprs");
        for (k = 0; k < 39; k++) {
            printf(" %ld", r_excount[k]);
        }
        printf("\n");
    }
    printf("levd strays %ld\n", lv_strays);
    printf("levd skipped %ld\n", lv_skipped);
    return lv_bad[0] != 0;
}

int main(int argc, char **argv)
{
    if (argc == 4 && !strcmp(argv[1], "dice")) {
        u16 out[128];
        u32 s = (u32)strtoul(argv[2], 0, 16);
        int n = atoi(argv[3]), k;
        u16 hi;

        if (n < 1 || n > 127) {
            return 2;
        }
        r_srand((u16)(s >> 16), (u16)s);
        hi = r_selftest(out, (u8)n);
        for (k = 0; k < n; k++) {
            printf("%04x ", out[k]);
        }
        printf("%04x\n", hi);
        return 0;
    }
    if ((argc == 4 || argc == 5) && !strcmp(argv[1], "ptest")) {
        u16 out[6];
        u32 s = (u32)strtoul(argv[2], 0, 16);
        u16 hi;
        int k;

        if (!unhex(argv[3], k_party, sizeof k_party)) {
            return 2;
        }
        if (argc == 5) {
            FILE *f = fopen(argv[4], "rb");

            if (f == 0 || fread(&g_state, 1, sizeof g_state, f) != sizeof g_state) {
                return 2;
            }
            fclose(f);
        }
        r_srand((u16)(s >> 16), (u16)s);
        hi = r_ptest(out);
        for (k = 0; k < 6; k++) {
            printf("%04x ", out[k]);
        }
        printf("%04x ", hi);
        for (k = 0; k_msgbuf[k]; k++) {
            printf("%02x", (u8)k_msgbuf[k]);
        }
        printf(" ");
        for (k = 0; k < (int)sizeof k_party; k++) {
            printf("%02x", k_party[k]);
        }
        printf("\n");
        return 0;
    }
    if (argc == 3 && !strcmp(argv[1], "ref")) {
        long count = atol(argv[2]), t, rolls = 0, bad = 0;
        u32 st = 1;
        int sides;

        for (t = 0; t < count; t++) {
            st = st * 1103515245u + 12345u;
            for (sides = 1; sides < 128; sides++) {
                s8 cnt = (s8)(1 + (st >> 8) % 4), bonus = (s8)(st >> 16);
                s16 a, b;

                r_srand((u16)(st >> 16), (u16)st);
                ref_seed = st;
                a = r_roll(cnt, (s8)sides, bonus);
                b = ref_roll(cnt, (s8)sides, bonus);
                rolls++;
                bad += a != b || r_seed != ref_seed;
            }
        }
        printf("ref: %ld rolls, %ld differ\n", rolls, bad);
        return bad != 0;
    }
    if (argc == 3 && !strcmp(argv[1], "names")) {
        FILE *f = fopen(argv[2], "rb");
        char buf[64];
        int k;

        if (f == 0 || fread(&g_state, 1, sizeof g_state, f) != sizeof g_state) {
            return 2;
        }
        fclose(f);
        for (k = 1; k < 500; k++) {
            r_item_name((s16)k, g_item_types[(u8)G->items[k].type][14] & 0x7F, buf);
            printf("%d %s\n", k, buf);
        }
        return 0;
    }
    if (argc == 3 && !strcmp(argv[1], "sync")) {
        FILE *f = fopen(argv[2], "rb");
        int k;

        if (f == 0 || fread(&g_state, 1, sizeof g_state, f) != sizeof g_state) {
            return 2;
        }
        fclose(f);
        r_sync();
        for (k = 0; k < (int)sizeof k_party; k++) {
            printf("%02x", k_party[k]);
        }
        printf(" ");
        for (k = 0; k < (int)sizeof k_inv_t; k++) {
            printf("%02x", k_inv_t[k]);
        }
        printf(" ");
        for (k = 0; k < (int)sizeof k_info_t; k++) {
            printf("%02x", k_info_t[k]);
        }
        printf("\n");
        return 0;
    }
    if (argc == 4 && !strcmp(argv[1], "ttest")) {
        u16 out[128];
        u32 st = (u32)strtoul(argv[2], 0, 16);
        u16 hi;
        int k;
        FILE *f = fopen(argv[3], "rb");

        if (f == 0 || fread(&g_state, 1, sizeof g_state, f) != sizeof g_state) {
            return 2;
        }
        fclose(f);
        r_srand((u16)(st >> 16), (u16)st);
        hi = r_ttest(out);
        for (k = 0; k < 82; k++) {
            printf("%04x ", out[k]);
        }
        printf("%04x ", hi);
        for (k = 0; k_msgbuf[k]; k++) {
            printf("%02x", (u8)k_msgbuf[k]);
        }
        printf("\n");
        return 0;
    }
    if (argc == 7 && !strcmp(argv[1], "mtest")) {
        u16 out[128];
        u32 st = (u32)strtoul(argv[2], 0, 16);
        u16 hi;
        int k;
        FILE *f = fopen(argv[3], "rb");
        FILE *g = fopen(argv[4], "rb");
        const char *vc = argv[6];

        if (f == 0 || fread(&g_state, 1, sizeof g_state, f) != sizeof g_state || g == 0
            || fread(k_maze, 1, 4096, g) != 4096 || fread(k_flags, 1, 256, g) != 256) {
            return 2;
        }
        fclose(f);
        fclose(g);
        k_cell = (u16)strtoul(argv[5], 0, 10);
        k_dir = (u8)(k_cell >> 12);
        k_cell &= 0x3FF;
        for (k = 0; k < 15; k++) {
            k_vcell[k] = (s16)strtoul(vc + 5 * k, 0, 16);
        }
        if (getenv("LEVD_LEVELS") && hl_load(getenv("LEVD_LEVELS"))) {    /* (step N6d: the walls' handlers a */
            r_inf = lv_infs[G->hdr.curLevel >= 1 && G->hdr.curLevel <= 12 ? G->hdr.curLevel : 1];   /* missile meets) */
        }
        r_srand((u16)(st >> 16), (u16)st);
        hi = r_mtest(out);
        for (k = 0; k < 115; k++) {
            printf("%04x ", out[k]);
        }
        printf("%04x ", hi);
        for (k = 0; k_msgbuf[k]; k++) {
            printf("%02x", (u8)k_msgbuf[k]);
        }
        printf(" %ld %ld\n", k_views, k_waits);
        return 0;
    }
    if (argc == 7 && !strcmp(argv[1], "stest")) {   /* (step N6) STATE SAVE LVTAB SLOTS LEVELS: r_stest on each level */
        u16 out[128];
        u32 st = (u32)strtoul(argv[2], 0, 16);
        u16 hi;
        int k, lv;
        FILE *f = fopen(argv[3], "rb");
        FILE *g = fopen(argv[5], "rb");
        FILE *h = fopen(argv[6], "rb");
        u8 dc[2], slot[5120];

        if (f == 0 || fread(&g_state, 1, sizeof g_state, f) != sizeof g_state || g == 0 || h == 0
            || !hl_load(argv[4])) {
            return 2;
        }
        fclose(f);
        for (lv = 1; lv <= 12; lv++) {          /* (step N6c) the save's LEVELS.TMP, the PC's order */
            if (fread(slot, 1, 5120, g) != 5120) {
                return 2;
            }
            memcpy(hs_maze[lv], slot, 4096);
            memcpy(hs_mons[lv], slot + 4096, 840);
        }
        fclose(g);
        for (lv = 1; lv <= 12; lv++) {
            if (fread(k_maze, 1, 4096, h) != 4096 || fread(k_flags, 1, 256, h) != 256 || fread(dc, 1, 2, h) != 2) {
                return 2;
            }
            r_inf = lv_infs[lv];
            k_cell = (u16)((dc[0] << 8 | dc[1]) & 0x3FF);
            k_dir = (u8)(dc[0] >> 4);
            k_level = (u8)lv;
            G->hdr.curLevel = (s16)lv;
            lv_ticks_after = 5000;
            r_srand((u16)(st >> 16), (u16)st);
            hi = r_stest(out);
            printf("%d", lv);
            for (k = 0; k < 13; k++) {
                printf(" %04x", out[k]);
            }
            printf(" %04x\n", hi);
        }
        fclose(h);
        return 0;
    }
    if (argc >= 3 && !strcmp(argv[1], "levd")) {
        return levd(argc - 2, argv + 2);
    }
    fprintf(stderr, "rules-host dice STATE N | ref COUNT | ptest STATE PARTY | sync STATE | names STATE | ttest STATE SAVE"
                    " | levd FILE...\n");
    return 2;
}
