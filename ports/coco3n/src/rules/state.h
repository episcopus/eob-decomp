/* state.h: the game state (step N5a, docs/PLAN.md 4.5), two physical blocks at $A000 to $DFFF while the rules run
   (src/rules/rules.inc PHYS_STATE, ST_BASE), cleared at boot. The records are the decomp's (src/EOB.H, whitepaper
   5.11.1), field for field and at the same offsets, and the blocks are in EOBDATA.SAV's order without LEVELS.TMP:
   the six characters, the 64-byte header, the 500 items, the three options, the six spell items' types. A field
   of two or four bytes is the CoCo's order (big-endian) on the CoCo and the host's in the host build, so a save
   from the PC is read field by field (N7). */
#ifndef STATE_H
#define STATE_H

#ifdef RULES_HOST
#pragma pack(push, 1)
#endif

/* the 243-byte character records (gChars, ds:F580) */
struct CharRec {
    s8 index;                   /* +00 */
    u8 status;                  /* +01: bit 0 alive, 1 poisoned, 2 paralysed */
    char name[11];              /* +02 */
    s8 strength;                /* +0D */
    s8 baseStrength;            /* +0E */
    s8 strengthPct;             /* +0F */
    s8 baseStrengthPct;         /* +10 */
    s8 intelligence;            /* +11 */
    s8 m12;                     /* +12 */
    s8 wisdom;                  /* +13 */
    s8 m14;                     /* +14 */
    s8 dexterity;               /* +15 */
    s8 m16;                     /* +16 */
    s8 constitution;            /* +17 */
    s8 m18;                     /* +18 */
    s8 charisma;                /* +19 */
    s8 m1A;                     /* +1A */
    s8 hp;                      /* +1B */
    s8 maxHp;                   /* +1C */
    s8 armorClass;              /* +1D */
    s8 m1E;                     /* +1E: bit n, hand n busy */
    s8 race;                    /* +1F */
    s8 classIndex;              /* +20 */
    s8 alignment;               /* +21 */
    s8 portraitIndex;           /* +22 */
    u8 food;                    /* +23 */
    s8 levels[3];               /* +24 */
    u32 experience[3];          /* +27 */
    u8 portrait[4];             /* +33: the PC's far pointer to the picture; not used here */
    s8 mageSpells[30];          /* +37 */
    s8 clericSpells[30];        /* +55 */
    s32 spellBook;              /* +73 */
    s16 items[27];              /* +77 */
    u32 timers[10];             /* +AD */
    s8 mD5[10];                 /* +D5 */
    s8 mDF;                     /* +DF */
    s8 mE0;                     /* +E0 */
    s8 padE1;                   /* +E1 */
    s8 mE2;                     /* +E2 */
    s32 effectFlags;            /* +E3 */
    s8 lastDamage;              /* +E7 */
    s8 lastAction[11];          /* +E8 */
};

/* the 14-byte item records (gItems, ds:8DD0) */
struct ItemRecord {
    s8 nameIndex;               /* +0 */
    s8 identifiedNameIndex;     /* +1 */
    u8 flags;                   /* +2 */
    s8 icon;                    /* +3 */
    s8 type;                    /* +4 */
    s8 cellPos;                 /* +5 */
    s16 key;                    /* +6: -2 a free record */
    s16 prevLink;               /* +8 */
    s16 nextLink;               /* +A */
    s8 level;                   /* +C */
    s8 value;                   /* +D */
};

/* the header (ds:FBC8 to ds:FC07) */
struct GameHdr {
    s16 curLevel;               /* +00: gCurLevel, 1 to 12 */
    s16 partyCell;              /* +02: gPartyCell */
    s16 partyDir;               /* +04: gPartyDir */
    s16 mouseItem;              /* +06: gMouseItem */
    u16 savedLevels;            /* +08: gSavedLevels */
    u16 spellFlags;             /* +0A: the party's spell flags */
    u32 levelFlags[12];         /* +0C: gLevelFlags, indexed by gCurLevel (level 12's are gameFlags) */
    u32 gameFlags;              /* +3C: gGameFlags */
};

struct GameState {
    struct CharRec chars[6];    /* $A000 */
    struct GameHdr hdr;         /* $A5B2 */
    struct ItemRecord items[500]; /* $A5F2 */
    u8 options[3];              /* $C14A: gTunesOn, gSoundOn, gBarGraphsOn */
    u8 spellItemTypes[6][16];   /* $C14D */
};

/* (step N5d) the 28-byte monster records (gMonsters, ds:8A82, 30 of them: src/E08E6.C struct Monster). The current
   level's are in its tables (L_MONS, the kernel draws them); the saved game's, of its level, follow the state in
   SAVE.DAT (ST_MONS: LEVELS.TMP's slot of that level, when gSavedLevels has it; tools/nsave.py) */
struct Monster {
    s8 typeIndex;               /* +00: a row of gMonsterTypes (ds:1A3B) */
    s8 updateGroup;             /* +01: the update group: the level file's speed class * 2 + the slot's parity */
    s16 cell;                   /* +02: its cell (0: none, or dead) */
    s8 cellPos;                 /* +04: 0 to 3 a quarter of the cell, 4 the centre */
    s8 orient;                  /* +05: its facing, 0 to 3 */
    s8 animPhase;               /* +06: the walk phase */
    s8 altShapes;               /* +07: drawn from the level's second kind */
    s8 mode;                    /* +08: 0 hunts, 1 to 3 walk, 4 stands, 5 and 6 follow a wall, 7 and 10 wait, 8
                                   sleeps with its group, 9 is never alerted */
    s8 state;                   /* +09: StepMonsterAlongWall's memory */
    u8 attackFrame;             /* +0A: 0FEh then 0FFh during a swing */
    s8 timer;                   /* +0B: modes 7 and 10 */
    s16 maxHp;                  /* +0C */
    s16 hp;                     /* +0E: 0 or less: dead */
    s16 targetCell;             /* +10 */
    s16 dropItem1;              /* +12 */
    s16 dropItem2;              /* +14 */
    u8 flags;                   /* +16: 1 attacked, 2 hit flash, 4 swing phase, 8 fleeing, 10h turn undead tried */
    u8 drawOffset;              /* +17: x in the high nibble, y in the low */
    s8 actionDelay;             /* +18 */
    s8 actionsLeft;             /* +19: -1 unlimited */
    u8 pad1A[2];                /* +1A */
};

#ifdef RULES_HOST
#pragma pack(pop)
extern struct GameState g_state;
#define G (&g_state)
#else
#define G ((struct GameState *)0xA000)
#define ST_MONS ((struct Monster *)0xC1B0)
#endif

/* the sizes the decomp's records have (a negative array if not) */
typedef char state_check_char[sizeof(struct CharRec) == 243 ? 1 : -1];
typedef char state_check_item[sizeof(struct ItemRecord) == 14 ? 1 : -1];
typedef char state_check_hdr[sizeof(struct GameHdr) == 64 ? 1 : -1];
typedef char state_check_all[sizeof(struct GameState) == 0x21AD ? 1 : -1];  /* to $C1AC, then ST_MONS, below R_BSS */
typedef char state_check_mon[sizeof(struct Monster) == 28 ? 1 : -1];

#endif
