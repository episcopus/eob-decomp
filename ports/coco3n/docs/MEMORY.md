# The native CoCo 3 port: the memory plan

2026-11-24, after N3. The 3D view is complete, and the CoCo's memory is close to full with it. This plan
measures where memory goes now, what the remaining steps (N4 interface, N5 rules, N6 scripts, N7 saves,
N8 sound and the intro) need, what can be freed and at what cost, and proposes the map that carries the
port to the end. It asks the host four questions (section 6). The unit everywhere is the GIME's 8 KB page; the
CoCo 3 with 512 KB has 64 of them.

## 1. Today

### Physical memory (64 pages)

| Pages | What | Notes |
|---|---|---|
| $00 to $1F, $2A to $2F, $39 to $3E (44) | the level's wall blocks, decoration overlay blocks, sprites (doors, items, monsters) | filled from `LEVELS.PAK` on a level change |
| $20, $21 | the level's tables (maze, wall types, palettes, the view's tables, monster records) | 15.0 KB of 16 |
| $22 to $25 | the walls' piece runs | 13 to 19 KB |
| $26 to $29 | the overlay lists and the items' and monsters' tables | 14 to 20 KB |
| $30 to $37 | the two screens (double buffered) | 32 KB each |
| $38 | the CPU's $0000 to $1FFF: direct page, stack, the frame's draw list, the view's map, the program's variables | |
| $3F | the CPU's $E000 to $FDFF: the program (6.1 KB of 7.5), the constant page, the vectors | |

Per level, measured (`nbake.py`; KB):

| Level | walls | decorations (blocks) | monsters (of it mirrored copies) | doors and items | block pages | pack pages |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 78 | 66 | 47 (20) | 15 | 28 | 36 |
| 2 | 78 | 72 | 81 (35) | 24 | 35 | 43 |
| 3 | 78 | 71 | 98 (42) | 30 | 38 | 46 |
| 4 | 93 | 96 | 62 (26) | 22 | 38 | 46 |
| 5 | 93 | 48 | 87 (38) | 21 | 34 | 41 |
| 6 | 93 | 92 | 82 (35) | 20 | 39 | 47 |
| 7 | 73 | 52 | 77 (33) | 23 | 32 | 40 |
| 8 | 73 | 55 | 109 (47) | 23 | 40 | 48 |
| 9 | 73 | 55 | 114 (51) | 23 | 38 | 46 |
| 10 | 94 | 57 | 87 (37) | 23 | 36 | 43 |
| 11 | 94 | 54 | 95 (40) | 29 | 38 | 45 |
| 12 | 73 | 53 | 116 (50) | 13 | 37 | 43 |

So on the fullest level (8): 48 pages for the level, 8 for the screens, 2 for the program: 58 of 64. Six pages
are left for everything still to come. That is the problem this plan solves.

## 2. What is still to come

| Need | Size | Evidence and reasoning |
|---|---|---|
| The rules' code that runs every turn: movement, monsters, combat, spells, items, the level scripts | 60 to 80 KB (8 to 10 pages) | the decomp's resident C is 76.5 KB of x86 (`re/units.toml`: 123.8 KB of C units, less the six C overlays' 47.3 KB), of which the drawing, file and driver code is replaced by the engine; the rules proper are 40 to 50 KB of x86, and CMOC's 6809 code runs about 1.5 times x86's size for code written for the 6809 (the translated port's 2.1 was the arena's accessors) [I] |
| The rules' code used rarely: character creation, camp and its menus, the level change, load and save, the event panels | about 60 KB on the card; a 16 KB area in memory (2 pages) | the PC game's own overlays 0, 1, 3, 5, 6 (39 KB of x86, `re/units.toml`); the PC held them in an 11.4 KB pool and read each from disk when needed (whitepaper, the overlay manager) |
| Game state: six characters (1.5 KB), 500 items (7 KB), the monsters, flags, the level-state buffer | 16 KB (2 pages) | whitepaper 5.11.1 |
| The other levels' changes (the PC's `LEVELS.TMP`) | 0 in memory | 2 KB a level, written to the card at a level change as the PC writes the file |
| The interface's art for the whole game: the font, the text (`TEXT.DAT` 16 KB, item names 3.4 KB), the inventory and sheet backgrounds below the split | 24 KB (3 pages) | the game's files |
| The interface's art in the level's colours (above the split): 88 item icons, six portraits, the inventory's top | 16 KB (2 pages), in the pack | `ITEMICN` 88 icons of 16 by 16, portraits 32 by 32 (whitepaper 5.13.9) |
| Sound: the driver and its data | 8 KB (1 page) | `../coco3/docs/SOUND-STUDY.md` |
| The intro and the ending | 0 resident | cold: they run when no level is shown, in the level's pages, read from the card |

About 18 pages in all, against the 6 that are left: the level's view has to shrink by about 12 pages.

## 3. What can be freed, measured

| Change | Saves (pages, on the fullest level) | Costs | Measured |
|---|---|---|---|
| A. **Decorations as sprites**: each decoration shape stored once (by mirror and line parity) and drawn by `spr` with the slot's span, instead of pre-composed 8 by 8 overlay blocks at every place | 3 to 6 | none worth counting: a decoration is drawn with the same masked byte loop either way; the lists shrink too (a draw command instead of a block per 8 by 8) | decorations take 24 to 50 KB as sprites, against 48 to 96 KB as blocks |
| B. **Monsters mirrored as they are drawn**: `spr` writes a line right to left through a 256-byte nibble-swap table, instead of storing a mirrored copy | 3 to 6 | about 6 cycles more a byte for mirrored monsters only | the mirrored copies are 20 to 51 KB a level |
| C. **One window for the piece runs and the lists** (8 pages allocated now for at most 39 KB) | 2 to 3 | none | pieces 13 to 19 KB, lists 14 to 20 KB |
| D. **The interface's level art shared**: icons and portraits above the split drawn from the five shared colours plus the level's, converted per level on the card and read with the level | 0 (it is in the 2 pages above) | none | |

With A, B and C a level takes at most 34 pages (level 3: walls 78 KB, decorations 46, monsters 56, doors and items 30,
then tables 2 pages and windows 5): 14 pages fewer on the fullest level than now.

Not proposed: the walls' blocks (10 to 12 pages) could lose their mirrored and composed copies and be mirrored
and composed while drawn, but they are the redraw's whole speed (a block copy is 255 cycles); and dropping
the double buffer would save 4 pages and bring back the tearing the translated port has.

## 4. The proposed map

### Physical (64 pages, 512 KB)

| Pages | What |
|---:|---|
| 8 | the two screens |
| 2 | the CPU's fixed pages: $0000 to $1FFF (direct page, stacks, the draw list, the C runtime's globals) and $E000 to $FDFF (the engine's resident part, the bank switch) |
| up to 34 | the level: its blocks and sprites, its tables (2), its windows (up to 5), its interface art in its colours (2) |
| 10 | the rules' hot code, 8 KB banks |
| 2 | the overlay area: the cold code, read from the card when it runs |
| 2 | the game state |
| 3 | the interface's art and text for the whole game |
| 1 | sound |
| 2 | spare |

The worst level leaves 2 pages spare; most levels leave 6 to 14. A level change also rewrites the overlay area's
contents if needed; the intro and the ending use the level's pages.

### The CPU's 64 KB: two modes

The view's drawing needs four 8 KB slots of windows ($6000 to $DFFF) only while it draws. The rules run
the rest of the time, so the same four slots serve them:

| CPU | While the view is drawn | While the rules run |
|---|---|---|
| $0000 to $1FFF | direct page, stack, draw list, map | the same, and the C globals |
| $2000 to $5FFF | the level's tables | the level's tables (the maze and the monsters are the rules' data too) |
| $6000 to $9FFF | the block window, the piece runs and lists, then the hidden screen | two 8 KB code banks |
| $A000 to $DFFF | the hidden screen | the game state and a data window |
| $E000 to $FDFF | the engine | the engine, the bank switch, the C runtime's core |

The renderer is called from the rules; it saves slots 3 to 6, draws, and puts them back (a few dozen cycles).
A call into another bank is a short trampoline in the resident part, as in the translated port but without
the arena or the pager.

## 5. The 2 MB CoCo

A CoCo 3 with 2 MB (an upgrade many owners have; XRoar emulates it) has 256 pages: everything above fits
with room for several levels to stay in memory, so going back to a level just visited takes no read, and the
cold code can stay resident. The proposal is to build for 512 KB, which every CoCo 3 upgraded to 512 KB can run,
and to use the extra memory as a cache when the machine has it (detected at boot).

## 6. Decisions (the host, 2026-11-24)

- **M1.** The target is a CoCo 3 with 512 KB and a 6809: the game must run on it, which is the host's machine.
  Where a machine has more, the game uses it: a 6309 in its native mode (detected at boot; the same code runs
  faster, and the hot loops may have 6309 versions), and 2 MB as the cache of section 5. Neither may be needed.
- **M2.** A, B and C of section 3: done, section 8.
- **M3.** The rules' cold code read from the card into a 16 KB overlay area when it runs: agreed (N5).
- **M4.** The other levels' changes kept on the card, written at each level change: agreed (N6, N7).

## 7. Risks

- The rules' code size is an estimate until N5 writes them; if it is much larger, more of it becomes cold
  code on the card, or the 2 MB cache becomes more than a cache.
- The level's tables are 16,297 bytes of 16,384 since N4a added the level's interface tables (1.25 KB); the
  scripts (N6) need the level's bytecode (2 to 6 KB). `L_DEC` (6.9 KB, read only while the slots are drawn) can
  move into the window to make room. They go in the
  level's windows' pages, read while the rules run, or the tables move to three pages.
- The program has 595 bytes left at $E000 (it ends at $FBAC since N4f). The compass's data moved to the
  interface's pages in N4a, and since N4b the interface's code can be banked: `src/kern/text.asm` and
  `src/kern/ptr.asm` run from the last 2 KB of the interface's data page ($3800 to $3FFF while the interface draws;
  1,735 bytes used since N4f, 313 left); since N4d `src/kern/inv.asm` runs from a page of its own, physical $29
  (the window's eighth, which no level used; the window may now take 7), mapped at $4000 beside it: its code below
  $48C0 since N9b ($4900 before: 1,941 bytes since N4e, 363 left), then its data and 9 of the item icons (5 more in the portraits' page). Both are put there by `tools/bank.py`.
  The interface now takes eight pages ($28 to $2F) and the levels' pool 44: since N4f the camp menu
  (`src/kern/menu.asm`) runs from physical $28, the window's seventh (no level's window takes more than 5, so the
  window may now take 6), also mapped at $4000: its data from $4000, its code at $5400 (1,245 bytes, 1,827 free).
  The portraits' page has 2.8 KB free.
- Since N5a the pages above what the worst level takes are given out (section 9): the levels' pool is 32 pages, and
  levels 3 and 6 need all 32 (27 of blocks and sprites, a window of 5). A level that grows by a page fails the bake
  (`tools/nbake.py level_image`); the reserve is then the spare page, $3E, or the overlay area while no cold code is
  in it. The rules have 6 pages of resident code against section 2's estimate of 8 to 10: what does not fit is cold
  code (M3). The program at $E000 has 421 bytes left (`rcall`, `kserv`, `rmap`).

## 8. M2 done: what A, B and C gave (2026-11-24)

Measured by the baker on every level (`nbake.py`), proven as before: all 4,096 views of each of the twelve levels
equal the model (and planted faults, a mirrored draw drawn unmirrored, the model's dither without its column
flip, a decoration's last draw dropped, are each caught); `scripts/n1.sh check`'s MAME screens all the baker's.

| Level | walls' blocks | sprites | window | tables | the pack, pages | before |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10 | 12 | 4 | 2 | 28 | 36 |
| 2 | 10 | 15 | 4 | 2 | 31 | 43 |
| 3 | 10 | 17 | 5 | 2 | 34 | 46 |
| 4 | 12 | 14 | 4 | 2 | 32 | 46 |
| 5 | 12 | 12 | 4 | 2 | 30 | 41 |
| 6 | 12 | 15 | 4 | 2 | 33 | 47 |
| 7 | 10 | 13 | 5 | 2 | 30 | 40 |
| 8 | 10 | 15 | 5 | 2 | 32 | 48 |
| 9 | 10 | 15 | 5 | 2 | 32 | 46 |
| 10 | 12 | 13 | 5 | 2 | 32 | 43 |
| 11 | 12 | 14 | 5 | 2 | 33 | 45 |
| 12 | 10 | 14 | 4 | 2 | 30 | 43 |

At most 34 pages, as section 3 said. How:

- A. A decoration is a sprite, its shape dithered at its line's parity and stored once for every slot that draws
  it; a slot's list is the decomp's draws as commands (sprite, x, y, clip), the same format as the doors'. The
  program's overlay blocks and their 64-byte blit are gone (the program went from 6.1 to 5.6 KB).
- B. A monster's mirrored frames are its frames drawn mirrored: the command's address has bit 15 set, and `spr`
  draws each line from its last pair to its first, each mask and pixel byte through a 256-byte nibble-swap table
  (`SWAP`, made at start-up). The dither then runs the other way across the shape: the model says so with a
  second bit in its flip map (the column's parity, beside the line's), so the proof stays exact. The cost is 22
  cycles a byte more than the plain blit (49 against 27), for mirrored monsters only.
- C. The draw lists and the piece runs share one window, as many blocks as they need (4 or 5): the lists and
  their fixed tables from `PHYS_WIN`, the piece runs from the block the lists end in (`L_PWIN`). The window's
  blocks a level leaves free go to its sprites.
- And the sprites are packed largest first, each into the first page with room (3 pages fewer on level 3 than
  in the order they were made).

In MAME the redraw is as before, 113.9 ms on average (83 to 167, it was 83 to 183: the walls' blit is the same
and a decoration's sprite draws no more bytes than its blocks did); a level change takes 1.56 s (it was 2.1: a
smaller pack to read), and the first view is shown 7.1 s after the LOADM.

Kept in reserve, not done: decorations and doors drawn mirrored too would save their mirrored copies, 3 to 13
KB a level (up to two pages, the most on the brick levels), at the mirrored blit's cost; and the walls' blocks
unmirrored (section 3), which would slow the redraw itself.

## 9. N5a: the page budget settled (2026-11-26)

Measured on the twelve packs (`LEVELS.PAK`'s headers): a level's blocks and sprites take 22 to 27 pages, 27 on levels
3 and 6 (physical $00 to $1A), and its window 4 or 5 ($22 to $26). The pool's pages above those were never used, so
they are given out (`tools/nbake.py RESERVED`, which no level may take; `LEVELS.PAK` is the same byte for byte):

| Pages | What | Filled by |
|---|---|---|
| $00 to $1A | the level's blocks and sprites (27; levels 3 and 6 fill them) | `LEVELS.PAK` |
| $1B to $1E, $27 | the rules' switched banks, mapped at $6000 (five; $1E is bank 1 since N5a) | START.IMG, as each gets code |
| $1F | the rules' common bank, at $8000 | START.IMG |
| $20, $21 | the level's tables | `LEVELS.PAK` |
| $22 to $26 | the window (up to 5) | `LEVELS.PAK` |
| $28 to $2F | the interface: the camp menu's page, the inventory's, six of art, text and code | START.IMG |
| $30 to $37 | the two screens | START.IMG |
| $38, $3F | the CPU's fixed pages | GAME.BIN |
| $39, $3A | the game state, at $A000 | cleared at boot |
| $3B | the rules' bank 6, the party's blows and things in flight (step N5e; was the overlay area's first page) | from the card after the boot (menu.asm mlsave: RULES3B.BIN) |
| $3C, $3D | the rules' banks 7 and 8, the spells (step N5f; were the overlay area's second page and sound's, N8) | from the card after the boot (RULES3C.BIN, RULES3D.BIN) |
| $3E | the floor pictures' cache: the pictures a level's pack lacks (N5b6, the host's decision 2026-11-26) | from the card when one is on the floor |

boot1 runs in $39 to $3E, so START.IMG cannot carry those; what goes there the program makes or reads itself.

The CPU's map while the rules run (`src/rules/rules.inc`, `src/kern/n1.asm rcall`): the level's tables at $2000 to
$5FFF, a switched bank at $6000, the common bank at $8000, the game state at $A000 to $DFFF. The state's first 8,621
bytes are `EOBDATA.SAV`'s blocks in its order, less `LEVELS.TMP` (`src/rules/state.h`); then the C's variables
($C200 to $DEFF, 7.4 KB) and farcall's stack of banks.

Against section 4's plan, the rules' resident code has 6 pages (48 KB) instead of 10, because the interface took 8
pages instead of 3 (N4: its art, text and banked code, the camp menu and the inventory), and the plan's 2 spare
pages are down to 1. The first two banks' code: 932 bytes in the common bank (the dice, the kernel's stubs, 264 of
CMOC's helpers), 774 in bank 1 (`MemberIs`, `HealCharacter` and the party's check). Where the rules outgrow 48 KB,
the rarely run parts go to the overlay area, as M3 already does for the PC's own overlays.

The spare page went to the floor's items in N5b6 (the host, 2026-11-26): any of the 37 floor pictures can be dropped on
any level, a level's pack holds only its own items' (all 37 at four sizes would be 4.6 pages a level, and levels 3
and 6 have none to spare), so every level's pack ends with all 37 as blobs in its own dither on the card, and the
program reads a picture its pack lacks into $3E the first time it is on the floor (about 1 KB; up to 8 KB of them a
level, the cache emptied at a level change). The pages left with no use: none.

## 10. N5g: room for the camp's screens (2026-11-27)

The camp's spell screens and the rest (step N5g) are 10.6 KB of the rules' code and tables, more than any bank had
free. Bank 5 held the twelve level files' monster records (5.2 KB, `glevels.c`), which the rules read only when a
level is entered: they moved to the card, an eighth file `LEVMON.BIN` (a 512-byte sector a level: its 30 records and
its speed pairs; `tools/nrules.py levmon`), read into the rules' buffer at the level's entry (`k_mread`, the camp
page's `mlrd`, as the level's pack itself is read then). That left bank 5 room for the spell screen and the rest. The
rest of the camp's code went where it fits:

| Bank | Free before | What N5g put there | Free after |
|---|---:|---|---:|
| com ($1F) | 4,706 | the camp's helpers every bank calls (input, FindCarriedSlot, IsWearingRing, SortSpellSlots, DrawRowList), their tables, the drawing's packers (`campc.c`, `gcampc.c`, `kern.c`) | 2,822 |
| b2 ($1D) | 2,572 | AskYesNo, ShowMessageBox, the camp menu's entry, the camp's messages (`camp.c`, `gcamp.c`) | 646 |
| b5 ($27) | 2,533 | the monster records out; SpellSlotScreen with its tables, CampLoop (`slots.c`, `gslots.c`, `rest.c`) | 978 |
| b8 ($3D) | 1,701 | SelectPartyMember (`select.c`) | 778 |

The camp menu's page ($28) has 27 bytes left (its code drew the new screens: windows, CopyRegion, text with line
breaks and a background, the disabled icons, DrawBox, the input, `LEVMON.BIN`'s reader) and the resident program 37.
What is still to come in N5 (the drawing of things in flight, bursts and flashes; keyboard play) and N6 to N8 has
to find room by the same means: data read only at a level's entry or a screen's opening goes to the card, and the
rarely run code to M3's overlay, which now has no page of its own. Bank 3 (1,932 bytes free), bank 1 (695) and bank 4
(512) are what is left.

## 11. N5h: room for the effects (2026-11-27)

The drawing of things in flight, the bursts, the cone, the flashes and the flames needed kernel code next to the screens
and the view's draw lists, and art in the level's colours. No page was free, so:

| Where | What | Room left |
|---|---|---|
| $2F (PHYS_FX), the interface's last shape page | the effects' kernel code at $4900 to $4FFF (`src/kern/fx.asm`), which no shape takes (`tools/nui.py FX_CODE`); with it the card's readers from the camp's page (`mitems`, `mload`, `mlsave`, `mbank`, `mlrd`); the flash frames as shapes | 2 bytes of code |
| $28, the camp's page | the card's readers gone | 525 bytes |
| low RAM $0100 to $015F | the flights' post (`F_LIST`), the effects' bytes (`F_SNAP`, `F_PAUSE`, `F_EVICT`) | 5 bytes |
| low RAM $0160 to $01FF | the low code the slot pass calls (`src/rules/rcom.asm lowc`, copied there at the boot) | about 15 bytes |
| low RAM $0200 to $07DB, $0C00 to $0F83 | the particles' rows, in the draw list's and the view's map's room (free until the next view) | |
| low RAM $0F84 to $0FD2 | the effects' variables (the view's map ends at $0E93) | 45 bytes |
| $3E, the pictures' cache | THROWN's twelve rows and the flames as pictures 38 to 50, read like a floor picture; emptied and read again when one does not fit | |
| the rules | burst.c and gburst.c in the common bank (561 bytes left), fly.c and gfly.c in bank 3 (156), flash.c in bank 8 (814; SelectPartyMember went to bank 5, 61) | |
| the resident program | 3 bytes more (slotsb, bmap), the stubs | 25 bytes |

What was left for N5b7c (built as N9b, section 30), N6 to N8 (after N5b7b, 2026-11-27): 13 bytes resident, 2 in the effects' page, 287 in the
camp's page, 4 in the interface's code page, 215 in the inventory's; the rules' banks 61 to 695 bytes each (about 2.9 KB in all). M3's
overlay (rarely run code read from the card) is still the way to find more.

## 12. N6b: a page for the level scripts (2026-11-28)

The scripts' interpreter needed a bank (6.2 KB of 6809 code) and the INFs a home (up to 7.4 KB a level), with no page
free. the host's choice (2026-11-27): draw the decorations and doors mirrored, as section 8 kept in reserve, and keep the
INFs on the card.

- Mirrored as drawn: a mirrored decoration or door is its unmirrored sprite with the command's MIRROR bit, as a monster's
  since M2 (`tools/nbake.py decor_cmd`). Measured by the baker (bytes of sprites, then pages of blocks and sprites):

| Level | sprites before | after | saved | blocks and sprites, pages |
|---:|---:|---:|---:|---:|
| 1 | 90,674 | 78,162 | 12.5 KB | 22 to 20 |
| 2 | 116,200 | 102,414 | 13.8 KB | 25 to 23 |
| 3 | 136,586 | 124,492 | 12.1 KB | 27 to 26 |
| 4 | 110,604 | 99,620 | 11.0 KB | 26 to 25 |
| 5 | 97,774 | 87,372 | 10.4 KB | 24 to 23 |
| 6 | 119,702 | 109,300 | 10.4 KB | 27 to 26 |
| 7 | 98,520 | 93,500 | 5.0 KB | 23 to 22 |
| 8 | 121,488 | 115,632 | 5.9 KB | 25 |
| 9 | 122,360 | 116,504 | 5.9 KB | 25 |
| 10 | 103,212 | 99,794 | 3.4 KB | 25 |
| 11 | 113,288 | 109,870 | 3.4 KB | 26 |
| 12 | 111,094 | 102,776 | 8.3 KB | 24 to 23 |

  The worst levels (3, 6, 11) take 26 pages, so $1A leaves the pool (`RESERVED`) for the rules' bank 9. Its cost,
  counted by the baker over a quarter of each level's views: the decorations and doors add 15 to 42 mirrored bytes to
  the average view (levels 1, 3, 6, 9), up to about 470 at the 95th percentile and 500 at most, at 22 cycles more a
  byte: under 1 ms on average, about 6 ms for the busiest views, against a redraw of about 114 ms. Dithering the
  decorations from their own top line too (as items) would have saved under 1 KB more a level, none on levels 3 and 6.
- The INFs on the card: `LEVMON.BIN` goes from 12 sectors to 228 (each level's INF in 18 sectors of 436 bytes after
  the monsters), read through `k_mread` (no kernel change); the scripts keep the sector last read in `r_sec`, the
  buffer the level's monsters are read through too. A step onto a scripted cell reads a sector or two (two of the
  card's reads each: the directory, then the sector); the trigger table (up to 522 bytes, `r_trig`) and the timer are
  read once at the level's entry.

| Where | Free after N6b |
|---|---|
| bank 9 ($1A) | 992 bytes (the interpreter and the harness's check, `r_stest`) |
| the common bank | 2 bytes (a far entry costs it a stub: new entries into other banks need room found there first) |
| the rules' variables ($C600 to $DEFF) | 87 bytes (the trigger table 524, the text 96; the sector buffer shared) |
| the resident program | 7 bytes (the rules' pass before a step's draw) |

The common bank is now the tightest: N6c (the level change) will add far entries. CMOC's runtime (1,597 bytes) and the
interface's tables there are the candidates to move.

### N6c: the level change (2026-11-28)

The levels' state is on the card (LEVELS.TMP, 60 KB: twelve slots of ten sectors), written and read through the camp
page's service, which also loads a level's pack for the rules (`menu.asm mlvl`, 191 bytes; the camp page has 96
left). `r_level` moved from bank 3 to bank 9 (bank 3: 263 bytes free; bank 9: 115). Going through `k_camp` cost the
common bank nothing (10 bytes free, as `r_mons_saved` and a far entry went).

## 13. N6d: M3's first overlay (2026-11-28)

No bank had the 1.2 KB the walls' handlers needed, and the common bank (10 bytes free) could not take their far entries.
The coldest code went to the card, as section 6's M3 planned:

- Bank 5 (the camp's SpellSlotScreen, CampLoop, SelectPartyMember: 7.6 KB, called only from the camp) is the card's tenth
  file, RULES3E.BIN, read into $3E as the camp opens (`menu.asm movl`, through `k_camp` op 23: 16 sectors). $3E is the
  floor pictures' cache: the camp hides the view, so the cache is emptied first (its pictures given back to their blobs
  as `fx.asm mevict` does) and F_EVICT has the rules post the floor's lists again on the first pass after the camp.
- Its page, $27, is bank 10: the bursts (1.7 KB, out of the common bank), the walls' handlers, the scripts' check.
- `r_mlevel` (the level's monsters) went to bank 4, beside the monsters.

| Where | Free after N6d |
|---|---|
| the common bank | 1,564 bytes |
| bank 9 (the scripts) | 1,094 |
| bank 10 | 3,722 (less the handlers' growth since) |
| the camp's page ($28) | 1 |
| the resident program | 110 (the kernel's door stepping gone) |

## 14. N7a: the camp's Game Options (2026-11-28; the files moved in N9b, section 30)

- `src/rules/save.c` (Save Game, Load Game, Drop Character, Quit Game, the save's check) is in bank 10: 2.1 KB of code.
  It calls the card driver (`ide.asm card_read`, `card_write`) through two jumps in the common bank (`k_rsec`,
  `k_wsec`) and copies sectors through the kernel's BUF ($0400). Quit runs from the bank at $6000, below the ROM.
- The card's eleventh file, SAVELV.DAT (120 sectors, as LEVELS.TMP): the saved levels. No page of memory.
- The camp's page ($28): its code moved from $5400 down to $5320 (its data ends at $522B, the rules' block and the
  disabled member's icon below the code), 224 bytes more; the Game Options' dispatch took 34 of them.

| Where | Free after N7a |
|---|---|
| the common bank | 1,460 bytes |
| bank 1 | 635 |
| bank 2 (the camp's buttons) | 404 |
| bank 9 (the scripts) | 1,083 |
| bank 10 | 1,648 |
| the camp's page ($28) | 191 |
| the resident program | 110 |

## 15. N7b: Scribe Scrolls (2026-11-28)

- `src/rules/scribe.c` in bank 10 (1.1 KB of code, the 33 names 0.4 KB): bank 10 has 73 bytes left.
- The camp's messages grew by the 13 the Game Options and Scribe Scrolls show (540 bytes, bank 2); the spell panel's
  code (`spellui.c`, 0.7 KB) went from bank 2 to bank 9 to make room.
- The harness's scroll and spell book codes (H_RUL 137, 138) are in the common bank (234 bytes).
- The camp's page: menu 6 baked (37 bytes of data), the code at $5340.

| Where | Free after N7b |
|---|---|
| the common bank | 1,172 bytes |
| bank 2 | 551 |
| bank 9 | 377 |
| bank 10 | 73 |
| the camp's page ($28) | 159 |
| the resident program | 110 |

The banks are nearly full. The harness's own checks (the scripts' check `stest.c`, 1.1 KB in bank 10; the digests in
save.c and kern.c; the other banks' r_*test) take room the game will need for N7c and N7d. The next room is a second
card overlay for them, read into $3E only when the harness asks, as the camp's is (M3).

## 16. N7c0: the harness's checks to the card (2026-11-29)

The harness's checks (4.7 KB of code the game never runs) are the rules' bank 11, the card's twelfth file TESTS.BIN,
read into $3E for each check as the camp's bank 5 is read as the camp opens (`menu.asm movl`, k_camp op 24). The
checks that draw the view stay in their banks, and the floor's post waits while a check runs (docs/PLAN.md 4.7, N7c0).

| Where | Free after N7c0 |
|---|---|
| the common bank | 1,580 bytes |
| bank 1 | 635 |
| bank 2 | 551 |
| bank 3 | 1,418 |
| bank 4 | 1,736 |
| bank 9 | 377 |
| bank 10 | 1,530 |
| bank 11 (the checks, $3E from the card) | 3,484 |
| the camp's page ($28) | 147 |
| the resident program | 110 |

Banks 6, 7 and 8 ($3B to $3D) are unchanged: 233, 228 and 62 bytes.

## 17. N7c1: the event panels (2026-11-29)

The panels' code is bank 12, a third tenant of $3E (PANELS.BIN, read as a panel opens, k_camp op 25); TEXT.DAT and the
pool's characters are PANELS.DAT on the card (37 sectors), read a sector at a time into the kernel's BUF ($0400). While
a panel is up it uses low RAM the view's draw list owns ($0200 to $0380: DrawText's line and word, the resurrection
list's names), free then since no view is drawn.

| Where | Free after N7c1 |
|---|---|
| the common bank | 1,556 bytes |
| bank 3 | 1,403 |
| bank 9 (the scripts) | 265 |
| bank 12 (the panels, $3E from the card) | 1,362 |
| the camp's page ($28) | 56 |
| the rules' variables | 6,390 bytes used at $C600 |

N7c2's NPC pictures cannot share $3E with bank 12 (1.3 KB free there, a picture up to 2.9 KB at 4 bits a pixel):
they are to be drawn before the panel's code is read, or from another page.

## 18. N7c3: the faces' storages (2026-11-29)

No interface page had room for two more portraits (1,026 bytes each; the six shape pages have 63 to 569 bytes free),
so the fifth and sixth places' storages are constants in banks 4 and 3 (`face4.c`, `face5.c`), which the kernel's
`ushape` maps at $4000 as it does any shape's page; the first four stay in page $2F. The faces themselves (69) and the
play screen under each block are on the card (PARTY.BIN). To make room in the rules' variables, the panels' death list
moved to low RAM ($0380, free while a panel is up).

| Where | Free after N7c3 |
|---|---|
| the common bank | 1,478 bytes |
| bank 3 | 364 |
| bank 4 | 700 |
| bank 10 | 618 |
| bank 12 (the panels) | 821 |

## 19. N7c4a: the portals' animation (2026-11-29)

No memory: the portals' pictures (580 KB for ten levels) are on the card in NPCS.BIN and drawn a line at a time from
the card's sector buffer. The card's directory is full (sixteen files), so later data goes into an existing file. Bank
12 (the panels and the portals) has 80 bytes free; the rules' variables 6,380 bytes of the 6,400.

## 20. N7c4b: the ending (2026-11-29)

Bank 13 (the ending, 3,129 bytes) is PANELS.BIN's second 8 KB, read into $3E like bank 12; the text code it shares
with bank 12 is compiled into each (`ptext.h`), its variables once (bss). The line blitters moved to the common bank
(1,298 bytes free there now), which gave bank 12 145 bytes free. The ending's pictures are 107 KB of NPCS.BIN. Low RAM
$02A4 (the panels' names) is `r_restore_row`'s line buffer while the ending runs.


## 21. N7d1: the title (2026-11-30)

The start runs before the first level, so it borrows the level's pool: bank 14 (the title, 4,349 bytes) is read from
TITLE.BIN into physical block $00 by the common bank's `r_title`; the title's screen is blocks $04 to $07 (the GIME
shows it from there); its variables are at $2000, the level's tables' page. All of it is gone when level 1 loads, so it
costs nothing in play. The common bank gave 271 bytes to `r_title` (1,027 free). The card's directory has two sectors
now (32 files; 18 used): TITLE.BIN (17th) and TITLE.DAT (18th: the title's 16 colours and its screen, 32 KB).

## 22. N7d2a: character creation's pickers (2026-11-30)

Bank 15 (chargen.c, 3,367 bytes) is TITLE.BIN's second page, read with bank 14 into $01 at the boot. Bank 14 grew to
5,888 bytes (the start's strings and the shared drawing). While character creation runs it also uses blocks $08 to $0B
(the PC's page 2) and $0C, $0D (its 27 shapes, 12.5 KB), all in the level's pool. The common bank has 907 bytes free
(the far calls' stubs into banks 14 and 15).

## 23. N7d2b: a member made (2026-11-30)

Bank 16 (chargen2.c, 7,191 bytes, 1,001 free) is TITLE.BIN's third page, at $02 during the start. Bank 14 has 1,014
bytes free (the 6 by 6 font and the strings), bank 15 4,298. CHARGEN.DAT's shapes grew to 71 with the 44 faces (about
57 KB, blocks $0C to $13 during character creation). Bank 6 has 105 bytes free: r_hp, which replaced roll_hp, is 128 bytes longer.

## 24. N7d3: the new game (2026-11-30)

Bank 15 grew to 5,372 bytes (ViewCharacter, PLAY and the three rules of the new game), 2,820 free. The card has 20
files; NEW.DAT (19 sectors) is read into the state's pages as character creation opens, over the boot's saved game,
which a new game does not use.

## 25. N8a: the dungeon's sound (2026-11-30)

No page was free, so the sound lives in gaps. The interrupts' code is in the constant page ($FE00 to $FEC7, 38 bytes
free below the vectors' jumps). The player and its songs are at the top of physical block $19, the levels' pool's
last, from $0D44 (`src/kern/sndp.asm`: 4,796 bytes, 140 free): level 11 fills that page to $0D44, the most of any
level; `tools/nbake.py` caps every level's sprites there (SND_ROOM), and the kernel's `loadlvl` reads 7 sectors of the
page, so a pack that fills the page carries the player's first 188 bytes (its code) and they are read again as they
were. START.IMG carries the page. The sound's variables and the FIRQ's two frame lists are the direct page below
ide.asm's ($00 to $77). The rules' front end (`sound.c`, the map and the songs' addresses: 450 bytes) is in bank 1
(190 free); the timer's measure (`rcom.asm calib`, 265 bytes) in the common bank (255 free). MoveBlocked's flag is
low RAM $1FAD.

## 26. N8b: character creation's sound (2026-11-30)

The start's sound takes nothing from the start. The streams (the music 14,951 bytes, the click 35) and the tick's code
(541 bytes at $9B00) fill physical blocks $14 and $15, the levels' pool's, which the start does not use (345 bytes
free); a tick maps them in slots 3 and 4 and gives the slots back. The sample's code (146 bytes) runs from low RAM
$0200 to $03FF, the dungeon's draw list's room (no view while the start runs). Both come from the card's file
`SNDM.BIN` (16 KB: the blocks' image, the low code in its last 512 bytes). The mixer's variables are the direct page
$00 to $36, the dungeon sound's lists' room before the dungeon starts. The FIRQ's jump in the constant page ($FEF4)
points at $0203 while the start runs and at the dungeon's FIRQ after.

## 27. N8c: the intro (2026-11-30)

The intro runs before the title, cold, with the level's pool free, and leaves nothing resident. INTRO.DAT (1,088 KB on
the card) holds the player, the op stream, the sound and 31 pictures. While it runs: the five page sets (four pages
and the spare a load reads into) in blocks $00 to $13, the sound stream in $14 to $16, the player in $18 (at $2000),
the shape arena in $20 to $26 (the shapes alive at once, with their shifted copies, planned on the host to fit), the
op stream in $30 to $37 (the dungeon's two screens, which START.IMG fills at the boot with the interface: the
player reads them back from START.IMG, the card's second file, as it ends). The mixer's sample code is copied to
$0200 as in N8b; its variables are the direct page $00 to $41, the player's hot ones $48 to $4A.

## 28. The start's screen and the 6309 (2026-11-30)

The loading screen lives in block $37 from boot1 to the intro's first picture: the GIME's text (1,920 bytes at its
start) and the bar's state at $0800 of it (src/kern/splash.inc). Nothing else writes $37 then: boot1 no longer reads
START.IMG's screens ($30 to $37) when the card has INTRO.DAT, the intro's op stream fills $30 to $35 (six blocks; the
intro stops the bar if it ever reached $37), and the intro reads $30 to $37 back from START.IMG as it ends. LOADM's
title is BASIC's own text screen at $0400, before boot1 runs. k_cpu, the direct page's $7D (1 a 6309 in its native
mode), is written by boot1 and kept by the kernel's clear ($80 to $FF) and the sound's ($00 to $77). The 6309's
patches (src/boot/p6309.asm, 307 bytes since the kernel's ide_read lost its TFM) live in BOOT.BIN and are written over the 6809's code at the boot: nothing of
the game's memory holds them.

## 29. The AdLib's music: character creation and the intro (2026-12-01)

The start's sound (the default; FM=0 is the Tandy design's, section 26's mixer in its place) is `src/kern/sndf.asm` (docs/PLAN.md 4.8): FMM.BIN (48 KB, as
SNDM.BIN on the card) in physical blocks $14 (the tick's code at $6000 while a tick runs, the low code's image), $15
(the levels' rows, at $8000 while a tick runs) and $16 to $18 and $03 (the base tables and the streams, one at a time in
slot 5), all free while the start runs (its banks $00 to $02, its screen $04 to $07, its pages $08 to $13). The
sample's code (441 bytes, two lists of blocks) at $0200, the voices' tables (9 of 64 bytes) at $0C00 to $0E3F, the dungeon's view's map's
room; its variables the direct page $00 to $18 and the requests' $30 to $37 as before.

The intro (its voices' tables 5 of 128 bytes, $0C00 to $0E7F): the sound's 11 blocks (FM image, 88 KB in INTRO.DAT) in $14 (the tick's code), $15 (the rows),
$16, $17, $28, $29 and $2B to $2F (the data), the interface's eight read back from START.IMG as the intro ends (`rescr`); the
intro's clock is the direct page's $1A.


## 30. N9b: play without a mouse, the members changing places (2026-12-03)

The keyboard mode and the swap are about 1.6 KB of C, found by moving what is rarely run: the saved game's files
(`savef.c`) to bank 13, which the card's PANELS.BIN holds and the camp reads into $3E (as the ending), ShutdownGame to
bank 3, the members dropped (`drop.c`) and the spells' sort (`sort.c`) to bank 4. ShutdownGame must run from a physical
block below $3C: the ROM mode reads the ROM for blocks $3C to $3F, so not from banks 5 to 8 or 11 to 13.

| place | holds | free |
|---|---|---|
| the common bank | | 49 bytes |
| b2 | swap.c | 108 |
| b3 | save.c (ShutdownGame) | 188 |
| b4 | sort.c, drop.c | 47 |
| b8 | cursor.c | 130 |
| b10 | keys.c, mapkey.c | 5 |
| b13 | savef.c (with the ending) | 3,750 |
| the inventory's page, $29 | its code to $48BF, its data from $48C0 (list 4's nodes, I_N4, among it) | 92 bytes of code |
| the constant page | two pieces of ui.asm's data (`mblocky`, `sswap`) | 25 bytes |
| the resident program | | 6 bytes |
| low RAM $1FAE | gMouseDisabled (K_MOFF, p_moff) | |
| low RAM $1FAF | the inventory's cursor's old place (K_IOLD, i_old; $FF none) | |
