/* rules.h: the native rules (step N5, docs/PLAN.md 4.5), compiled by CMOC for the CoCo and by the host's
   compiler for level D's runs beside the decomp's port. Every width is explicit (no plain int whose width
   matters), so both builds compute the same values. Two writing rules keep clear of CMOC's two traps
   (bakeoff/probes.c): every loop and if body is braced, and a byte is cast to u16 before it is shifted.
   The banks (tools/nrules.py BANKS): a file's code is in one bank; a call may go to any bank (tools/nrules.py
   makes a call into another switched bank a far call), but nothing else may name another switched bank's
   code or constants (no function pointers across banks). No variable is initialised: nothing runs CMOC's
   start-up, and the state pages are cleared at boot. */
#ifndef RULES_H
#define RULES_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef short s16;
#ifdef RULES_HOST
typedef unsigned int u32;
typedef int s32;
#else
typedef unsigned long u32;
typedef long s32;
#endif

#include "state.h"

/* dice.c (the common bank) */
extern u32 r_seed;
void r_srand(u16 hi, u16 lo);
s16 r_rand(void);
s16 r_roll(s8 count, s8 sides, s8 bonus);
u16 r_range(u16 lo, u16 hi);
u16 r_selftest(u16 *out, u8 n);

/* party.c (bank 1) */
u8 r_member_is(s8 who, u8 mask);
u8 r_stray(s8 who, u8 field);
void r_heal(u8 who, s16 amount);
u16 r_ptest(u16 *out);

/* items.c (bank 1) */
s8 r_class_allowed(u8 who, s16 item);
s8 r_can_use_hand(u8 who, u8 flag);
s16 r_scan_list(s16 head, s16 target, s16 type, u8 count);
void r_armour_class(u8 who);
void r_swap_item(u8 who, u8 row);
u8 r_use_slot(u8 who, u8 slot);
u8 r_apply_item(u8 who, u8 slot);
void r_click_hand(u8 slot, u8 y, u8 button);
u16 r_type_mask(s16 item);
u16 r_slot_mask(u8 row);

/* inv.c (bank 2): the inventory's places, the item lists, the eat box */
void r_insert_list(s16 *head, s16 key, s16 item, s8 tag);
s16 r_copy_item(s16 item);
void r_lost_item(u8 who);
s16 r_remove_list(s16 *head, s8 key, s16 target);
void r_click_slot(u8 slot);
void r_eat(void);
u8 r_can_place(s16 item, u8 who, u8 row);

/* (step N9b) mapkey.c (bank 10), cursor.c (bank 8): the keyboard mode's keys; swap.c (bank 2): the members'
   places changed */
extern u8 r_pick_pos;
extern s16 r_pick_first;
void r_map_key(u8 key);
void r_cursor(u8 dir);
void r_swap(u8 slot);

/* the game's data the rules read (tools/nrules.py gdata writes gdata.c from the game's files, bank 1): the item
   types (ITEMTYPE.DAT), gClassBaseBits (ds:1231) */
extern const u8 g_item_types[][16];
extern const u8 g_ntypes;
extern const s8 g_class_bits[15];
/* and (step N5b3) gDexArmourAdjust (ds:349E, 32 words: the table's 25 and what follows), gClassSlotBaseClass
   (ds:35D4), gArmourSlots (ds:553E), gSlotItemMask (ds:1C8D), gHandSplitY (ds:36B0), gPotionFeelings (ds:3893,
   the potions' words, 0-ended) */
extern const s16 g_dex_ac[32];
extern const s8 g_class_slots[60];
extern const s8 g_armour_slots[5];
extern const u16 g_slot_mask[35];
extern const s16 g_hand_split[6];
extern const u8 g_feelings[];

/* names.c (bank 2), and the names it reads (gnames.c, written by tools/nrules.py gdata): the item names, the mage
   and cleric spells' (26 and 25 in one list), the bytes of the ring, potion and wand names (ds:37B4 to ds:3875) */
void r_item_name(s16 item, u8 cls, char *buf);
#define G_NSPELLS 51
#define G_NSKIP 193
extern const u8 g_names[];
extern const u16 g_names_at[];
extern const u8 g_nnames;
extern const u8 g_spells[];
extern const u16 g_spells_at[G_NSPELLS];
extern const u8 g_skip[G_NSKIP];

/* party.c (bank 1): the carried item. r_textwin is the text window DrawText writes in (SetTextWindow: 7 the message
   window, from the map screen's entry) */
extern u8 r_textwin;
s16 r_get_item(void);
void r_set_item(s16 n);
void r_set_mouse_item(s16 item);
void r_enter(void);

/* floor.c (bank 3): the current level's cells' item lists, the view's lists, the floor's press; and the game's data
   it reads (gfloor.c, written by tools/nrules.py gdata): gIconPictureIndex (ds:181F, 100 bytes: its 90 and what
   follows), gItemJitter (ds:6FAE). POST_SIZE: the buffer of the lists k_items copies; I_LISTS_SIZE: the window's
   room for them (tools/nbake.py); I_PICS: the window's picture entries (glevel.h, from the baker's level.inc) */
extern s16 r_heads[1024];
void r_post(void);
void r_level(u8 n);
void r_click_floor(u8 slot);
extern const s8 g_icon_pic[100];
extern const s16 g_jitter[8];
#define POST_SIZE 1536
#define I_LISTS_SIZE 3072
#ifdef RULES_HOST
#define I_PICS 0x7000
#else
#include "glevel.h"
#endif

/* sync.c (bank 1): the kernel's tables from the state. k_member fills a member's record of the party table and asks
   for its block (uimask); k_inv its inventory (and, for the inventory's member, the right part drawn again while it is
   up), k_info its character information; r_redraw all three, RedrawMember (1547:0991); r_sync all of them for every
   member, and the blocks drawn again as at a level change */
void k_member(u8 who);
void k_inv(u8 who);
void k_info(u8 who);
void r_redraw(u8 who);
void r_sync(void);

/* clock.c (bank 3, step N5c): the game clock and the timed effects. r_fx is gEffects (ds:5BA8: period, expiry, the
   handler's argument and byte, armed), its handlers by their place; r_due the earliest expiry armed (the loop runs
   r_effects only once the clock has passed it). The ticks are the kernel's (K_TICKS, kept by kern.c r_clock) */
struct REffect {
    u32 period;
    u32 expiry;
    s16 arg;
    s8 sub;
    u8 active;
};
extern struct REffect r_fx[16];
extern u32 r_due;
void r_fx_init(void);
void r_arm(u8 idx, u8 active);
void r_effects(void);
void r_char_effect(u8 who, u32 interval, s8 value, u8 first_empty);
void r_char_effects(u8 who);
u32 r_soonest(struct CharRec *rec);
void r_rearm(void);
void r_clear_slot(u8 who, s8 value);
void r_clear_poison(u8 who);
void r_decay(void);
void r_damage(u8 who, s16 amount);
void r_status_effect(u8 who, u8 mask, u8 text, s8 attack, u8 count, s8 value, u8 skip_if_set);  /* text 0 poisoned, 1 paralyzed */
void r_advance_timers(void);
u16 r_ttest(u16 *out);
/* a member's name, then s: the PC's sprintf("%s...") as two k_msg calls (the common bank's), so that s is read where
   the caller's bank is mapped. (r_name_msg, a far call into bank 3, read there the string another bank passed: the
   garbled "has gained a level" after the host's second play) */
void k_name(u8 who);                            /* (kern.c, the common bank) member who's name by k_msg */
#define K_NAME_MSG(who, s) do { k_name((u8)(who)); k_msg(s); } while (0)

/* items.c (bank 1, step N5c): RollMemberSave (0D1C:059B) and the saving throws' tables (gdata.c: the four tables
   ds:337A to ds:3406 as one, where gSaveTables' far pointers point in it, gSaveMaxLevel, gSaveLevelStep,
   gSaveRowLength, gConSaveBonus ds:54F6) */
u8 r_member_save(u8 who, s8 attack);
extern const s8 g_saves[140];
extern const u8 g_save_at[6];
extern const s8 g_save_max[6];
extern const s8 g_save_step[6];
extern const s8 g_save_row[6];
extern const s8 g_con_save[20];

/* monst.c (bank 4, step N5d): the monsters (src/E08E6.C). r_mons (K_MONS): the current level's 30 records (gMonsters);
   r_mpost writes the view's copy the kernel draws from (L_MONS); r_party_cell: gPartyCell as they see it. The game's
   data they read (gmons.c): gMonsterTypes (ds:1A3B, 22 rows of 27 bytes), gDirectionFromMask (ds:7FBC). mlevel.c
   (bank 5) and glevels.c: the twelve level files' 30 records of 14 bytes (the PC's order) and speed pairs (group,
   ticks, 0FFh-ended) */
extern const u8 g_mtypes[22][27];
extern const u8 g_dir_mask[16];
extern const u8 g_minit[12][420];
extern const u8 g_mspeed[12][16];
extern struct Monster r_mons[30];
#define K_MONS r_mons
extern s16 r_party_cell;
extern const s8 g_mpos[8];
void r_mpost(void);
s16 r_step_cell(s16 cell, u8 dir);
u8 r_count(s16 cell);
u8 r_in_view(s16 cell);
u8 r_distance(s16 a, s16 b);
u8 r_direction(s16 p, s16 c);
void r_alert_all(void);
void r_move_to(struct Monster *obj, s16 id, s8 orient);
void r_update_monsters(s8 kind);
void r_monster_offsets(void);
void r_init_monster(u8 index, s8 kind, s16 id, s8 frame, s8 orient, s8 b0, s8 m07, s8 type, s8 timer, s16 m12,
                    s16 m14);
void r_mlevel(u8 n, u8 saved);
void k_mread(u8 *buf);
void r_monster_spell(struct Monster *obj, s8 mode);
void r_monster_throw(struct Monster *obj);
extern u8 r_defer;
void r_kill_monster(struct Monster *obj);
void r_damage_monster(u8 index, s16 damage);

/* combat.c (bank 6, step N5e): the party's blows (src/E0DE8.C), and gcombat.c (tools/nrules.py gdata): copies of the
   item types and the monster types (other banks' constants may not be named), gTargetPosOrder (ds:329B), the strength
   bonuses (ds:3430 to ds:3474: hit, its percentile steps and values, damage, its values; each read past its end as
   the PC does), gDexMissileBonus (ds:3474, words), gClassCombatGroup (ds:116E), gHitGainPerStep and gHitLevelsPerStep
   (ds:3610, ds:3614), the hit dice by class (ds:174B, ds:175A, ds:1769) and the constitution's bonus (ds:1778),
   gClassSlotCount (ds:115F), gClassSlotBaseClass (ds:35D4), the experience tables (ds:34D0 to ds:35BC as one, where
   gExpTables' far pointers point: g_exp_at), gWallHandlerIndex (ds:1905) */
extern s8 r_cur_member;
void r_use_item(u8 who, u8 slot, s16 field);
u8 r_roll_to_hit(u8 who, u8 obj, s16 slot, u8 use_strength);
const u8 *r_ctype(s8 type);
s16 r_attack_damage(s8 who, s8 obj, s16 slot, s8 type, u8 use_strength);
void r_party_xp(s16 amount);
s16 r_type_xp(s8 type);
s16 r_throw_item(u8 who, u8 slot, s16 field);
s16 r_shoot_item(u8 who, s16 field);
extern const u8 g_ctypes[][16];
extern const u8 g_cmtypes[22][27];
extern const s8 g_target_pos[32];
extern const s8 g_str_steps[5];
extern const s8 g_str_hit_pct[5];
extern const s8 g_str_hit[26];
extern const s8 g_str_dmg_pct[5];
extern const s8 g_str_dmg[26];
extern const s16 g_dex_missile[26];
extern const s8 g_combat_group[16];
extern const s8 g_gain_per_step[4];
extern const s8 g_levels_per_step[4];
extern const s8 g_hit_die[3][16];
extern const s8 g_con_hp[25];
extern const s8 g_class_count[16];
extern const s8 g_cclass_slots[60];
extern const s32 g_exp[59];
extern const u8 g_exp_at[6];
extern const u8 g_wall_handler[256];
extern const s8 g_view_rel[16];
extern const s8 g_view_to_cell[16];
extern const u8 g_next_pos[16];
extern const s8 g_cicon_pic[100];
extern const s8 g_ammo[8];

/* flight.c (bank 6, step N5e): the ten records in flight (gProjectiles, ds:DD2C: struct Projectile, 18 bytes; fn, the
   PC's far callback of a spell's record, is N5f's) */
#ifdef RULES_HOST
#pragma pack(push, 1)
#endif
struct Flight {
    s8 active;                  /* +00: 0 free, 1 an item, 2 a spell */
    s8 pad01;
    s16 m02;                    /* +02: 1 while in the cell it left */
    s16 cell;                   /* +04 */
    s8 m06;                     /* +06: its quarter */
    s8 dir;                     /* +07: its heading */
    s16 item;                   /* +08 */
    s8 m0A;                     /* +0A: the item's type (a shot arrow: the launcher's) */
    s8 m0B;                     /* +0B: the thrower (-1 a monster) */
    u8 m0C;                     /* +0C: flags */
    u8 m0D;                     /* +0D: steps left */
    u32 fn;                     /* +0E */
};
#ifdef RULES_HOST
#pragma pack(pop)
#endif
extern struct Flight r_flights[10];
u8 r_add_flight(s8 who, s16 item, s16 cell, s8 kind, s8 page, s8 type);
void r_move_flights(void);
void r_update_flights(void);

/* spells.c (bank 7, step N5f: block 3Ch, read from the card as bank 6) and gspell.c (tools/nrules.py gdata): gSpells'
   flag bytes (+04, +12h) and its far pointers (apply, ddFn, remove: their offsets in 0EF3 pick the handler), each
   spell's name's place in the mage and cleric lists (names.c), gEffectModes (ds:56E7), gInFrontRank (ds:5717: and the
   bytes after, which members 4 and 5 read), gNeighbourCellDeltas (ds:5733), gConeOfColdCells' seven deltas a facing
   (ds:5763), gProjectileHitOrder (ds:32C3), gNearPosPair (ds:32BB), gTurnUndeadTable (ds:3618), gWandSpells (ds:38FA),
   and copies of the item types, the monster types, gClassSlotBaseClass, gViewRelativePos and gViewToCellPos */
extern s16 r_cur_spell;
extern s8 r_panel_member, r_item_cast_hand, r_caster_pos, r_cleric_mode, r_expiring, r_sp_level, r_sp_slot;
s8 r_caster_level(s8 who);
s8 r_cleric_level(s8 who);
u8 r_spell_hit(struct Flight *rec);
void r_start_effect(s8 who, u8 mode, s16 cell, s8 m06, s8 m07);
void r_spell_remove(s8 spell, struct CharRec *rec);
void r_expire_spell(s8 spell, u8 who);
void r_cast_spell(s16 action, u8 kind);
void r_cast_on_target(s8 who);
void r_item_cast(s8 who, s16 action, u8 kind);
void r_turn_undead(void);
void r_use_wand(u8 who, u8 slot);
void r_spell_burst(struct Flight *rec);
s8 r_class_slot(s8 base, s8 cls);
void r_sp_fear(void);
void r_sp_cone(s8 level);
void r_sp_touch(s8 count, s8 sides, s8 bonus);
void r_sp_near_row(s16 key, s8 count, s8 sides, s8 bonus, u8 flag);
void spells_saved(s8 member, s8 cleric);
void spells_saved_get(s8 *member, s8 *cleric);
extern const u8 g_spell_flags[53];
extern const u8 g_spell_m12[53];
extern const u8 g_spell_sound[53];             /* (step N8a) gSpells' +11h: the spell's sound */
extern const u16 g_spell_apply[53];
extern const u32 g_spell_dd[53];
extern const u16 g_spell_remove[53];
extern const u8 g_sname[];
extern const u16 g_sname_at[53];
extern const s8 g_emodes[12][4];
extern const s8 g_front_rank[10];
extern const s8 g_neighbour[4];
extern const s8 g_cone[28];
extern const s8 g_hit_order[64];
extern const s8 g_near_pair[8];
extern const s8 g_turn[150];
extern const s8 g_wand_spells[7];
extern const u8 g_smtypes[22][27];
extern const s8 g_sclass_slots[60];
extern const s8 g_s_view_rel[16];
extern const s8 g_s_view_to_cell[16];
extern const s8 g_slot_row[18];
/* and their helpers in other banks */
s16 r_ac_base(s8 dex);
s16 r_hp(u8 kind, u8 cls, u8 con, u8 a, u8 b, u8 c);         /* (combat.c, bank 6: step N7d2b) */
/* (step N7d3) character creation's rules, level D's too: chargen.c (bank 15), chargen2.c (bank 16) */
void r_give_start(void);
void r_give_books(void);
void r_base_stats(void);
void r_roll_stats(u8 who, u8 member, s16 *stmin, s16 *stmax);
s8 r_save_target(u8 index, s8 limit, s8 offset);
u8 r_holds_symbol(u8 who);
void r_use_item_row(u8 who, u8 slot);
s8 r_melee_target(u8 who, s16 cell);
void r_make_flee(struct Monster *obj);
/* what the spells draw (N5f's drawing step; nothing yet): k_burst, a missile's burst (AnimateEffect, its mode);
   k_spell_draw: 1 Burning Hands' flames, 2 the view's red flash (FlashViewDamage), 3 the cone of cold; k_spell_ui:
   the interface's nodes after a cast (0 the panel mode's, 1 the spell panel closed, 5 the portraits: the target) */
/* (step N5f) the spell panel (spellui.c, bank 2): k_spell_panel draws what post() gives (the kernel's menu page:
   spanel), k_spell_unpanel puts back what was under it (sclose); K_SMODE the kernel's nodes (0 the panel mode's, 1
   the panel's before them, 5 the target's prompt) */
extern u8 r_sp_open;
void r_open_spell_panel(u8 who, u8 flag);
void r_spell_level(u8 n);
void r_spell_list(u8 key, u8 button);
void r_spell_close(void);
void r_spell_rows(u8 *buf);
void k_spell_panel(const u8 *buf);
void k_spell_unpanel(void);
#ifdef RULES_HOST
extern u8 k_smode;
#define K_SMODE (&k_smode)
#else
#define K_SMODE ((u8 *)0x1EFD)
#endif
void k_burst(u8 mode);
void k_spell_draw(u8 what);
void k_spell_ui(u8 what);
u16 r_mtest(u16 *out);
void r_sname(s8 spell, char *buf);
void r_spell_copy(u8 k, char *buf);

/* (step N5g) the camp's screens: camp.c (bank 2: the camp menu's entry r_camp, SelectPartyMember, AskYesNo,
   ShowMessageBox, DrawRowList, SortSpellSlots), slots.c (bank 5: SpellSlotScreen, BuildSpellSlots, SpendSpellSlot)
   and rest.c (bank 3: CampLoop). r_cs is eov1's globals ds:FD9A to ds:FE2D in the PC's order, so that every index the
   PC computes past one of them lands where it does there: gSpellLevels (32 bytes), gLevelSpellLists (five lists of
   9: a count, then the spells), gSpellsTakenByTab (10; gSpellsTakenByLevel is the byte before), gSpellCopyPairs (two
   counters a spell: all the copies, the ready ones; gSpellCopies is two bytes before, gSpellCopiesReady one), then
   gNeedsRest (a word, the PC's order) */
#define CS_LEVELS 0x00
#define CS_LISTS 0x20
#define CS_TAKEN 0x4D
#define CS_PAIRS 0x52
#define CS_REST 0x92
#define CS_SIZE 0x94
#define CAMP_FILL 0x84                          /* gPanelFillColour (SetUiPalette) */
extern u8 r_cs[CS_SIZE];
extern u8 r_marked;
/* gMouseDisabled (ds:814A), step N9b: the kernel's, in its RAM (src/kern/ptr.asm K_MOFF), so that the pointer stays off
   the screen too; 0 or 1 */
#ifdef RULES_HOST
extern u8 r_mouse_off;
#else
#define r_mouse_off (*(u8 *)0x1FAE)
#endif
extern s16 r_cx, r_cy;
extern const u8 g_camp_msg[];
extern const u16 g_camp_at[60];
extern const s8 g_cbits[15];
extern const s16 g_bx[19];                /* (menus 3 to 6's buttons, 17 to 35: step N7b) */
extern const u8 g_bk[19];                 /* (step N5b7) the buttons' keys' low bytes */
extern const s16 g_bw[19];
extern const u8 g_by[19];
extern const u8 g_bh[19];
extern const u8 g_bf[19];
extern const s16 g_frame[24];
extern const s8 g_frame_col[32];
extern const s8 g_stab[284];
u8 r_camp(u8 button);
s8 r_select_member(u8 message);
u8 r_ask(u8 message);
void r_box(u8 message);
void r_msg_text(u8 page, u8 colour, s16 x, u8 y, u8 message);
void r_build(u8 menu, u8 message);
void r_row_list(s8 index);
void r_sort_spells(u8 who);
s8 r_find_carried(u8 who, s8 type, s8 value);
u8 r_wearing(u8 who, s8 value);
void r_spell_screen(s8 who, u8 pray);
u8 r_rest(void);
/* the input, as DispatchKeyWait answers it for one of menus 3 to 5 (the key, or 8000h and the node's key for a left
   press on a node; r_cx, r_cy the pointer then), ReadKey (nonzero: a press waits) and WaitFrames(1): the kernel's on
   the CoCo (camp.c), the PC's recorded calls in the host build (level D) */
s16 r_key(u8 menu);
u8 r_readkey(void);
void r_wait1(void);
/* the kernel's services for them (src/kern/menu.asm mserv, through rcom.asm k_camp; kern.c packs each): page 0 the
   screen on view, 2 the hidden one (the PC's pages 0 and 2); colours are VGA's */
u8 k_camp(const u8 *blk);
void k_blocks(void);
void k_panel(void);

/* (step N5h) fly.c (bank 3) and gfly.c (tools/nrules.py gdata): the things in flight posted for the view (r_fpost),
   DrawSlotProjectiles' tables (gProjectileDrawOrder, gViewRelativePos, gProjectileX, gProjectileY, gViewSlotRow,
   gProjectileFrame, gProjectileFixX, gProjectileFlip, gItemThrownShape, gCellSize2, the view's cells' offsets ds:199D)
   and the low
   RAM the kernel's slot pass reads (rules.inc F_); k_fx: the effects' kernel page (src/kern/fx.asm fxserv) */
#define FLY_THROWN 38
void r_fpost(void);
u8 r_flying(void);
u16 r_ftest(u8 *buf);
u16 r_btest(u8 *buf);
void k_fx(u8 *blk);
extern const s8 g_fly_order[20], g_fly_rel[16], g_fly_y[16], g_fly_row[18], g_fly_frame[72], g_fly_fixx[4];
extern const s8 g_fly_flip[16], g_fly_thrown[90];
extern const u8 g_fly_x[72], g_fly_size[8];
extern const s8 g_fly_vcell[72];
/* (step N5h) burst.c (the common bank) and gburst.c: the spells' particles (r_animate: AnimateEffect's burst, r_burst:
   AnimateParticleBurst; r_cone: AnimateConeOfCold), drawn by the kernel (k_fx's ops 8 and 9); the hidden view
   cleared, the mask (the slots from a place in the draw order drawn on it), the pointer off and on */
void r_animate(u8 slot, u8 row, u8 mode);
void r_cone(void);
/* (step N5h) flash.c (bank 8): FlashPartyMembers, FlashViewDamage, Burning Hands' flames; their tables (gburst.c) */
void r_flash(s8 who);
void r_flash_view(void);
void r_flames(void);
u16 r_xtest(u8 *buf);
/* (step N5b7) keys.c (bank 8) and gkeys.c: a key through the nodes (r_keypress); the kernel's key (src/kern/inv.asm
   pkey: the PC's key number, 0 none) */
void r_keypress(u16 key);
extern const u8 g_k1b[], g_k2b[], g_k3b[], g_ksp[], g_k4[], g_k5[];
#define K_KEY ((u16 *)0x1FA9)
#define K_KBHEAD ((u8 *)0x0FF7)                 /* (after the host's play of 1.1.0) the keyboard's queue (src/kern/inv.inc kb_q): */
#define K_KBTAIL ((u8 *)0x0FF8)                 /* irq's next entry, pkey's; FlushKeyBuffer empties it */
#define K_FLUSH() (*K_KBTAIL = *K_KBHEAD, *K_KEY = 0)
#define K_BLOCKED ((u8 *)0x1FAD)                /* (step N8a) a move blocked (n1.asm: MoveBlocked's sound) */
extern const u8 g_fl_pass[8], g_fl_fmask[4], g_fl_shift[4], g_fl_delta[8], g_fl_bx[6], g_fl_by[6], g_fl2_pass[44];
extern const u8 g_fl2_shift[16], g_fl2_x[16], g_fl2_y[16], g_bh_x[6], g_bh_y[6];
extern const s8 g_bh_shape[6];
void r_burst(u8 scale, s16 spread, u8 count, s16 divisor, u8 falloff, const s8 *table, s16 ox, s16 oy);
extern const s16 g_posx[18];
extern const s8 g_depth_first[4], g_mode_ramp[9], g_cone_cols[8], g_anim0[13], g_anim1[10], g_anim2[11];
void k_clrview(void);
void k_mask(u8 start);
void k_pointer_off(void);
void k_pointer_on(void);
/* (step N6a) script.c: the level scripts (RunCellScript and its opcodes, MoveParty, the doors and effect 12's step,
   TickLevelScriptTimer), on r_inf, the level's unpacked INF */
extern const u8 *r_inf;
extern s16 r_eval[30], r_etop, r_sdepth, r_scell, r_strig, r_steps;
extern u16 r_sstack[10], r_tperiod, r_tsteps;
extern u8 r_sdone, r_unread, r_tmode, r_attr1, r_attr2, r_sfar;
extern u32 r_deadline;
u8 r_script(s16 cell, u8 mode);
void r_move_party(s16 cell);
void r_step_door(s16 cell);
void r_open_door(s16 cell);
void r_close_door(s16 cell);
void r_toggle_door(s16 cell, s8 slot);
void r_script_level(void);
u8 r_ib(u16 at);
extern u8 r_stest_on;
void r_load_level(u8 n, s16 cell, u8 dir);
u8 r_cell_mask(s16 cell);
extern u8 r_wtrig;
extern s16 r_wclick_x, r_wclick_y, r_wmouse_x, r_wmouse_y;
u8 r_wall(s16 cell, u8 slot);
void r_click_view(u8 button);
void r_activate_wall(void);
#ifdef RULES_HOST
void r_sound_now(u8 sound);                     /* (step N6d) the clock after the PC's next sound of that number (level D) */
#else
#define r_sound_now(sound) r_now()
#endif
/* (step N8a) sound.c (the common bank): PlaySound, PlaySoundAtCell, PlaySoundDefault (src/E177D.C) on the speaker card;
   k_snd asks the kernel's player for a driver sound at a distance (the host build: h_snd records it, level D) */
extern u8 r_snd_cur, r_snd_att, r_quiet;
extern u32 r_amb_tick;                          /* gNextRandomSoundTick (ds:FC5A): RunMapLoop's sound near the party */
void k_snd(u8 song, u8 dist);
void r_play(u8 sound);
void r_play_at(u8 sound, s16 cell);
void r_play_def(u8 sound);
#ifdef RULES_HOST
void h_snd(u8 song, u8 dist);
void h_call(u8 kind, u8 sound, s16 cell);
#endif
extern const s16 g_force_roll[36];
extern const s8 g_w_view_to_cell[16];
/* (step N7a) savef.c (bank 13), save.c (bank 3), drop.c (bank 4): the camp's Game Options; the card's
   sectors (src/kern/ide.asm card_read, card_write: 0, or the card's status) */
void r_reset_level(void);
u8 r_save_game(void);
u8 r_load_game(void);
u8 r_save_file(void);
u8 r_load_file(void);
#ifdef RULES_HOST
void r_disk_now(void);                          /* (step N7a) the clock after the PC's files: the next G record's */
#else
#define r_disk_now() r_now()
#endif
void r_drop(s8 who);
void r_quit(void);
void r_levels_from_save(void);
u16 r_gtest(u16 *out);
void r_scribe(void);                            /* (step N7b) scribe.c, bank 10 */
extern const u8 g_mnames[];
extern const u16 g_mnames_at[33];
u8 k_rsec(u8 *buf, u32 lba);
u8 k_wsec(const u8 *buf, u32 lba);
#ifdef RULES_HOST
extern u8 k_quit;                               /* (the host build's: Quit Game reached) */
#endif
void k_lstate(u8 op, u8 level);
u16 r_stest(u16 *out);
#ifndef RULES_HOST
extern u8 r_sec[436];
extern u8 r_trig[524];
extern u8 r_sec_level;
#endif
void r_kernel_move(s16 cell);
s8 r_class_bits(u8 cls);
s8 r_icon_pic(u8 icon);
void r_level_timer(void);
#define K_FXC ((u8 *)L_FXC)
#ifndef RULES_HOST
#define F_ANY ((u8 *)0x0100)
#define F_CELL ((u16 *)0x0101)
#define F_DIR ((u8 *)0x0103)
#define F_N ((u8 *)0x0104)
#define F_LIST ((u8 *)0x0105)
#define F_SNAP ((u8 *)0x0158)
#define F_EVICT ((u8 *)0x015A)
#define F_PAUSE ((u8 *)0x0159)
#endif
void c_build(u8 menu, u8 colour, const u8 *head);
void c_node(u8 button, u8 mode, u8 page);
void c_text(u8 page, u8 shadow, u8 colour, u8 back, s16 x, u8 y, const u8 *s);
void c_fill(u8 page, u8 colour, s16 x1, u8 y1, s16 x2, u8 y2);
void c_copy(u8 dir, u8 col, u8 y, u8 cols, u8 h);
void c_frame(u8 page, u8 x, u8 y, u8 w, u8 h, u8 first, u8 second);
void c_disable(u8 who);
void c_box(u8 colour, s16 x1, s16 y1, s16 x2, s16 y2);
u8 c_input(u8 wait);
void c_msgclear(void);

/* kern.c and rcom.asm (the common bank): the kernel's services. k_msg prints a message (0-ended, at most 63
   bytes) in the message window on both screens (src/kern/ui.asm umsg, through src/kern/n1.asm kserv); k_pointer makes
   the pointer an item's icon (gItemIcons[icon], hot spot (8, 8)), or the arrow for 0 (src/kern/n1.asm kptr) */
void r_press(u8 kind, u8 slot, u8 y, u8 button);
void r_clock(void);
void k_end(void);
void k_flash(s8 who);
void r_now(void);
u16 r_test(u8 code, u16 *buf);
u16 r_htest(u8 code, u16 *buf);
/* (step N7c1) panels.c (bank 12, read into $3E as a panel opens): CharOverlay's modes 0 to 7; window 9's cursor and
   colour kept between panels (set at the boot); WaitKeyEvent (the CoCo's; the host build's the PC's, recorded), the
   pointer and the press's place at the last key; gpanel.c's tables (tools/nrules.py gpanel) */
void r_panel(u8 mode);
void r_portal(void);                            /* (step N7c4) TileAnimation */
extern u8 r_w9col, r_w9row, r_w9a1;
s16 r_pkey(void);
extern s16 r_pcx, r_pcy, r_pclx, r_pcly;
extern const u8 g_pstr[];
extern const u16 g_pstr_at[];
extern const u8 g_pmenu[];
extern const u8 g_prow_x[11];
extern const s8 g_prow_y[11];
extern const s8 g_pvtc[16];
extern const u8 g_pbones[];
extern const u8 g_pntypes;
#ifdef RULES_HOST
extern const u8 g_pdat[];
#endif
/* (step N7c4b) ending.c (bank 13, PANELS.BIN's second 8 KB, read into $3E): EndingAnimation and WinnerPanel, each then
   ShutdownGame (r_quit); gending.c's strings (tools/nrules.py gending) */
void r_ending(void);
void r_winner(void);
void r_read_item(u8 msg);
extern const u8 g_estr[];
extern const u8 g_estr_at[];
void r_remove_member(u8 who);
void r_put_floor(s16 item);
void r_push_item(s16 cell, s16 item, s8 at);
/* (step N7c3) faces.c (bank 10): the faces' storages and the emptied places; face4.c (bank 4) and face5.c (bank 3):
   the fifth and sixth places' storages; k_pcopy (rcom.asm): bytes into a physical block */
void r_member_art(u8 who);
void r_party_boot(void);
extern u8 r_ports[6], r_bgdone[6];
u16 r_face4_at(void);
u16 r_face5_at(void);
void k_pcopy(u8 block, u16 off, const u8 *src, u16 n);                 /* (step N7c0) the harness's checks in bank 11 (tests.c) */
extern u8 r_tovl, r_tpost;                      /* a check of bank 11 running; a post due (kern.c r_test) */
void k_msg(const char *s);
void k_pointer(u8 icon);
void k_items(const u8 *lists);
u8 k_num(char *d, s16 v);
/* (step N5d) k_view: the view drawn now (src/kern/n1.asm draw, through kserv), once `frames` frames have passed since
   the last one it drew (DrawViewFrame's wait for gFrameWaitTicks); k_wait: that wait alone. r_copy and r_zero: bytes */
void k_view(u8 frames);
void k_view_now(void);
void k_wait(u8 frames);
void r_copy(u8 *d, const u8 *s, u16 n);
void r_zero(u8 *d, u16 n);

/* the kernel's tables: the party (src/kern/ui.asm PARTY), 32 bytes a member and the party's flags at 192; the
   inventories (src/kern/inv.inc INV), 32 bytes a member; the character information (INFO), 26 */
#define K_P_STATUS 0
#define K_P_NAME 1
#define K_P_HP 12
#define K_P_MAXHP 13
#define K_P_M1E 14
#define K_P_DMG 15
#define K_P_ACT 16
#define K_P_ICON 18
#define K_P_CANUSE 20
#define K_P_EFF 22
#define K_P_MDF 24
#define K_P_ME0 25
#define K_P_PORT 26
#define K_I_FOOD 27
#define K_I_QUIV 28
/* the kernel's gPanelMode (src/kern/inv.inc i_mode: 0 the party blocks, 1 the inventory, 2 the character
   information) and the members whose blocks k_member asks to be drawn again (bit n: member n; src/kern/n1.asm) */
/* (bit 7 of K_UIMASK: the inventory's table changed, k_inv), and the kernel's gInventoryMember (ptr.asm p_sel) */
/* (and, step N5b6, the kernel's party: its cell and facing (src/kern/n1.asm cell, dir) and level; the view to draw
   again (gViewDirty); the level's maze, 4 bytes a cell, and gWallTypeFlags, L_MAZE and L_FLAGS in its tables) */
#ifdef RULES_HOST
extern u8 k_icur, k_iold;
extern u8 k_imode, k_uimask, k_sel, k_dir, k_level, k_viewdirty;
extern u16 k_cell;
extern u8 k_maze[4096], k_flags[256];
#define K_IMODE (&k_imode)
#define K_ICUR (&k_icur)
#define K_IOLD (&k_iold)
#define K_UIMASK (&k_uimask)
#define K_SEL (&k_sel)
#define K_CELL (&k_cell)
#define K_DIR (&k_dir)
#define K_LEVEL (&k_level)
#define K_VIEWDIRTY (&k_viewdirty)
#define K_MAZE k_maze
#define K_FLAGS k_flags
#else
#define K_IMODE ((u8 *)0x19D0)
#define K_IREQ ((u8 *)0x19D1)
#define K_ICUR ((u8 *)0x19D3)                   /* gCursorSlot (inv.inc i_cur) */
#define K_IOLD ((u8 *)0x1FAF)                   /* (step N9b) the cursor's old place, the only change to draw (inv.asm i_old) */
#define K_UIMASK ((u8 *)0x10F1)
#define K_SEL ((u8 *)0x1B08)
#define K_PX ((u16 *)0x1B00)                    /* (step N5g) the pointer: ptr.asm p_x, p_y */
#define K_PY ((u8 *)0x1B02)
#define K_CELL ((u16 *)0x0080)
#define K_DIR ((u8 *)0x0082)
#define K_LEVEL ((u8 *)0x0091)
#define H_PLACE ((u8 *)0x10FC)                 /* (step N6) the harness set the party's place (src/kern/n1.asm) */
#define K_VIEWDIRTY ((u8 *)0x10F3)
#define K_MAZE ((u8 *)L_MAZE)
#define K_FLAGS ((u8 *)L_FLAGS)
#endif
/* (step N5d) the monsters (L_MONS) and the view's cells (src/kern/n1.asm vcell: 18 words, each cell's maze address;
   r_view_cell gives the cell) */
#ifdef RULES_HOST
extern s16 k_vcell[18];
#define r_view_cell(i) (k_vcell[i])
#else
#define K_VCELL ((u16 *)0x00A0)
#define K_SWAP ((u8 *)0x1100)                   /* (step N5e) spr's nibble-swap table, src/kern/n1.asm SWAP */
#define R_BSS_C 0xC600                          /* the rules' variables (rules.inc R_BSS to R_BSS_END) */
#define R_BSS_SIZE 0x1900
#define r_view_cell(i) ((s16)((K_VCELL[i] - (u16)L_MAZE) >> 2))
#endif
#ifdef RULES_HOST
extern u8 k_party[196];
extern u8 k_inv_t[192];
extern u8 k_info_t[156];
extern u8 k_uidirty;
#define K_PARTY k_party
#define K_INV k_inv_t
#define K_INFO k_info_t
#define K_UIDIRTY (&k_uidirty)
#else
#define K_PARTY ((u8 *)0x1700)
#define K_INV ((u8 *)0x1910)
#define K_INFO ((u8 *)0x1F00)
#define K_UIDIRTY ((u8 *)0x10F0)
#endif

/* (step N5c) the clock: the game's ticks (gGameTicks, 18.2 a second: kern.c r_clock counts them from the frames,
   K_FRAMES, the vertical borders irq counts), K_CLK's bit 0 the clock stopped (the harness's, lua/n1.lua), bit 1 the
   frames since the last pass not counted (the camp menu's, a level's load: the PC's clock stops for them), K_STEP
   ticks the harness adds at the next pass */
#ifdef RULES_HOST
extern u32 k_ticks;
extern u16 k_frames, k_step;
extern u8 k_clk;
#define K_TICKS (&k_ticks)
#define K_FRAMES (&k_frames)
#define K_CLK (&k_clk)
#define K_STEP (&k_step)
#else
#define K_TICKS ((u32 *)0x1EF6)
#define K_FRAMES ((u16 *)0x00F6)
#define K_CLK ((u8 *)0x1EFA)
#define K_STEP ((u16 *)0x1EFB)
#endif

#endif
