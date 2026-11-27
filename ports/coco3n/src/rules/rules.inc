* rules.inc: the rules as the kernel and their own assembly see them (step N5a, docs/PLAN.md 4.5; src/kern/n1.asm
* rcall and kserv, src/rules/rcom.asm). tools/nbake.py reads the PHYS_ lines, tools/nrules.py the R_ entries.
*
* The CPU's map while the rules run (rcall):
*   $2000-$5FFF  the level's tables (PHYS_LEVEL): the maze and the monsters are the rules' data too
*   $6000-$7FFF  a switched bank (R_CUR): PHYS_RB1 on entry, another through farcall
*   $8000-$9FFF  the common bank (PHYS_RCOM): the kernel's entries (R_), farcall, the stubs, CMOC's runtime, the
*                C every bank calls (the dice)
*   $A000-$DFFF  the game state (PHYS_STATE, two blocks, cleared at boot): src/rules/state.h
PHYS_RCOM       EQU     $1F             the common bank's physical block
PHYS_RB1        EQU     $1E             the first switched bank's
PHYS_RB2        EQU     $1D             the second's (the names, step N5b2)
PHYS_RB3        EQU     $1C             the third's (the floor, step N5b6)
PHYS_RB4        EQU     $1B             the fourth's (the monsters, step N5d)
PHYS_RB5        EQU     $27             the fifth's (the level files' monsters, step N5d)
PHYS_RB6        EQU     $3B             the sixth's (the party's blows, step N5e: the overlay area's first block)
PHYS_RB7        EQU     $3C             the seventh's (the spells, step N5f: the overlay area's second block)
PHYS_RB8        EQU     $3D             the eighth's (the spells' monsters, step N5f: the sound page's until N8)
PHYS_STATE      EQU     $39             the game state's first block (and $3A)
RCOM_BASE       EQU     $8000
RB_BASE         EQU     $6000
* the kernel's entries, the common bank's head (tools/nrules.py ENTRIES writes it in this order: LBRA each)
R_SRAND         EQU     $8000           r_srand(hi, lo): the random state (src/rules/dice.c)
R_RAND          EQU     $8003           r_rand(): the next random number, 0 to 32767
R_ROLL          EQU     $8006           r_roll(count, sides, bonus): RollDice (082C:0458)
R_SELFTEST      EQU     $8009           r_selftest(out, n): the harness's check of the dice (lua/n1.lua)
R_PTEST         EQU     $800C           r_ptest(out): the harness's check of the party (src/rules/party.c)
R_SYNC          EQU     $800F           r_sync(): the kernel's party, inventory and information tables from the state
R_ENTER         EQU     $8012           r_enter(): the map screen entered after a saved game is read (EnterMapScreen)
R_SET_MOUSE_ITEM EQU    $8015           r_set_mouse_item(item): SetMouseItem (07A9:010C)
R_CLICK_HAND    EQU     $8018           r_click_hand(slot, y, button): ClickHandSlot (0ACD:0415)
R_CLICK_SLOT    EQU     $801B           r_click_slot(slot): ClickInventorySlot (0ACD:01C0)
R_EAT           EQU     $801E           r_eat(): FeedInventoryMember (0ACD:08D1)
R_PRESS         EQU     $8021           r_press(kind, slot, y, button): a press n1.asm's loop hands the rules
R_TEST          EQU     $8024           r_test(code, buffer): the harness's checks (H_RUL)
R_LEVEL         EQU     $8027           r_level(n): a level entered: its cells' lists, the view's (src/rules/floor.c)
R_BOOT          EQU     $802A           r_boot(): the last of the kernel's boot (src/rules/rcom.asm, step N5e)
R_CAMP          EQU     $802D           r_camp(button): the camp menu's buttons that are the rules' (src/rules/camp.c, step N5g)
* the game state's blocks (src/rules/state.h struct GameState), then the rules' own
ST_BASE         EQU     $A000           the characters, the header, the items, the options, the spell items
ST_MONS         EQU     $C1B0           the saved game's monsters of its level (step N5d: 840 bytes, state.h)
R_BSS           EQU     $C600           the C's variables (src/rules/*.c), to R_BSS_END
R_BSS_END       EQU     $DF00
R_BSTK          EQU     $DF00           farcall's stack: three bytes a call (the caller's bank, its return), to R_CUR
R_CUR           EQU     $DFF0           the switched bank in slot 3
R_BSP           EQU     $DFF2           farcall's stack pointer (word)
* in the kernel's RAM, always mapped
K_PALT          EQU     $00C4           the kernel's palettes' copies (src/kern/n1.asm palt, palb: the direct page)
K_PALB          EQU     $00D4
K_MBUF          EQU     $1FC0           a message from the rules (k_msg), 0-ended, to $1FFF
K_TICKS         EQU     $1EF6           the game clock (step N5c): gGameTicks, 4 bytes (src/rules/kern.c r_clock)
K_CLK           EQU     $1EFA           bit 0 the clock stopped (the harness's), bit 1 the frames since the last pass not counted
K_STEP          EQU     $1EFB           word: ticks the harness adds at the next pass
K_PARTY         EQU     $1700           the kernel's party table (src/kern/ui.asm PARTY): 32 bytes a member
K_INV           EQU     $1910           its inventories (src/kern/inv.inc INV), 32 bytes a member
K_INFO          EQU     $1F00           its character information (INFO), 26 bytes a member
K_UIDIRTY       EQU     $10F0           2: the party blocks drawn again (src/kern/n1.asm uidirty)
K_VDIRTY        EQU     $10F3           1: the view drawn again (gViewDirty; src/rules/floor.c)
