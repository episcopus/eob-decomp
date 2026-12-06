# The native CoCo 3 port: assessment and plan

2026-11-24. `ports/coco3` runs the decompiled game on the CoCo 3 by translating the PC program (its C through
`tc2c --profile coco`, its memory through an arena, its screen through a converter). Thirteen steps made it playable
and then faster: a turn went from 26 to 34 s (C10) to 7.4 to 7.8 s (C13), the load from 790 s to 173 s. the host asked
whether the path has reached diminishing returns and whether the game should instead be rewritten for the CoCo 3, as
the C64 port rewrote it for the C64 (`../coco3/docs/C64-STUDY.md`). This document is the answer, the approach, and the
plan; step N1 (below) is its first piece and its first measurement.

## 1. Assessment: why the translated port stops paying

Each optimisation step since C10 found a real hot spot and removed most of it, and each gave 10 to 30 %:

| Step | What it removed | Turn | Load |
|---|---|---:|---:|
| C10 | the C64 study's A to F: tiles by blocks, baked files, ten code slots | 26/34 s to 11/21 s | 251 to 201 s |
| C11 | dirty bits, shapes by rows, the screen copy in 6809 | to 9/11 s | to 182 s |
| C13 | tiles' and shapes' pixel pairs in 6809, CMOC's multiplies, word copies, the pager's clock | to 7.8/7.4 s | to 173 s |

What is left is not a hot spot; it is the design. The profile of a turn after C13 (`../coco3/docs/PHASE-C13.md`)
spreads over everything the translation carries:

- **The PC's memory model.** Every pixel and every far pointer goes through the arena's accessors (`rt.asm`), the PC's
  1 MB mapped onto 8 KB blocks. The dungeon's heap is 320 KB, so 512 KB cannot hold it and the heap pages to the card
  (C8e); page faults are 13 % of a turn and the redraw's working set does not fit the pool (C13, "Not done").
- **The PC's pixel format.** The game composes the view at 8 bits a pixel on a 64,000-byte page, and the CoCo then
  converts it to the GIME's 4 bits (C6e2, C11). Every pixel is written twice, at twice the size the screen needs.
- **The PC's work done at run time.** The view is rebuilt from `.VMP` words and `.VCN` blocks through two plane tables
  every frame; monsters are scaled every frame; the LCW unpacker and the encoder run on the 6809 (the save takes six
  minutes).
- **The code.** 269 KB of CMOC output (2.1 times the x86) in 27 banks with a 250-cycle trampoline, and a compiler that
  calls a library routine for any constant multiply and miscompiles some byte arithmetic (C6b, C11, C13).

None of these can be optimised away inside the translation, because the translation's whole point is to keep them:
the same C, the same data, the same memory. To reach what the C64 port reaches (a step in 9 frames, 0.18 s, on a
slower CPU) the CoCo port needs about 40 times more, and the curve above flattens long before that.

## 2. Measured: what native buys (step N1)

Step N1 rebuilt only the 3D view's walls and the party's walk on level 1, natively, to measure the difference before
committing to it (`scripts/n1.sh check`, the numbers from headless MAME):

| | `ports/coco3` (C13) | native N1 |
|---|---:|---:|
| a turn or a step, key to new view on screen | 7.4 to 7.8 s | 67 to 83 ms (80 ms on average, vertical-sync wait included) |
| boot to the first view | about 175 s | 6.4 s after `LOADM` (all of level 1's view data read from the card) |
| the view's program | `EOV4.C`, `E17A6`, the drivers, the converter: tens of KB in banks | 1,146 bytes, all of the program |

About a hundred times faster, on the same screens: the native views are the decomp's views, pixel for pixel in the
model, and the same through the GIME's 16 colours (section 5).

## 3. The approach

The C64 port is "a new 6502 engine that keeps Westwood's data" (C64-STUDY.md section 1): what the machine shows and
how the game plays are Westwood's, how it is done is the C64's. The native CoCo port does the same, with the decomp in
place of reverse engineering the PC's behaviour: the decomp's source and whitepaper are the specification of every
rule, table and picture, and its host build is the oracle every native piece is proven against.

### 3.1 Bake everything that does not depend on play

A host tool (`tools/nbake.py`, Python) reads the game's own files in `eob/` and the decomp's tables, and writes what the
CoCo shows in the form the CoCo shows it. Nothing is unpacked, converted, scaled, mirrored or dithered on the 6809.

- Pictures are GIME nibbles (4 bits a pixel, two pixels a byte), already in the colours of the band of lines they
  are shown in (section 4.1: the level's own palette above the split, the interface's below), already dithered where
  dithering is chosen (the 3D view and the marble texture; never the panels), by `tools/npal.py`.
- The 3D view is stored as the C64 stores it, already composed for each place it can appear (section 4).
- Everything else the PC computes from data alone becomes a table: monster pictures at each of their three distances
  and each facing, door leaves at each step of their animation, decorations at each of their ten faces, item pictures
  at each depth.
- A level is a pack on the card: its blocks of memory, written as the CoCo will hold them. Changing level is a read of
  about 150 to 250 KB at the card's 190 KB/s: one to two seconds, against minutes today.

### 3.2 An engine in 6809 assembly

The kernel, the renderer, the blitters, the card, the keyboard, joystick and mouse, the clock and sound are assembly
(LWASM), written for the GIME: the MMU as the bank switch (one store, as the C64's `$DE00`), physical memory as the
store of baked data, a block window to read it in place, two screens flipped at the vertical sync.

### 3.3 The rules: C written for the 6809, proven against the decomp

The rules (party, characters, items, combat, spells, monsters, the level scripts' bytecode, camp, saves) are written
anew from the decomp's C, for the 6809: 8 and 16 bit values, native structures (the maze as `LEVELn.MAZ`'s four bytes
a cell, as the C64 keeps it), no far pointers, no PC memory. Proposed (decision D2 below): in C, compiled by CMOC for
the CoCo and by clang for the host, so that the host build can be run beside the decomp's port and compared, state by
state; and moved to assembly where a measurement says so. They run in 8 KB code banks called by plain MMU stores
(C64-STUDY.md D), with each bank's constants in its own bank (E).

### 3.4 Memory (512 KB)

| Use | Size |
|---|---:|
| two screens, 320 by 200 by 16 colours | 64 KB |
| the level's pack: view blocks and pieces (N1: 80 + 19 KB), decorations, doors, its two or three monster kinds, its tables | 200 to 250 KB |
| art shared by every level: items, portraits, fonts, the panels | about 60 KB |
| code: the engine resident, the rules in banks | about 64 KB |
| game state: the party, 500 items, 12 levels' changes, monsters | about 30 KB (the C64's save is 22 KB) |

About 450 KB in the worst case, with no heap and no swap: what a level does not use stays on the card.

## 4. The renderer (what N1 built)

`BuildViewBlockMap` (src/EOV4.C:468) fills a 22 by 15 map of block words through 25 placements, and `DrawTile`
(E17A6, MCGA branch) draws each word as a block of the `.VCN`, the background's block, or one over the other with
colour 0 transparent. A placement's rectangle always lands on the same positions, and what is under a transparent word
depends only on the floor's parity, so the baker turns each (placement, wall set, parity) into a list of runs of native
block numbers. A native block is the 32 bytes the GIME shows at that place: composed, mirrored and dithered (a block
starts at an even pixel and line, so the 2x2 pattern has the same phase everywhere). Level 1's 1,575 `.VCN` blocks
become 2,510 native blocks (80 KB, ten 8 KB pages); its 199 distinct piece lists take 18.6 KB.

On the CoCo (`src/kern/n1.asm`) a redraw is: copy the parity's 330-entry background, run the decomp's 25 conditions
on the 18 view cells, store each chosen placement's runs, then copy 330 blocks to the hidden screen (the block's page in
the window by one MMU store, eight rows of four bytes), and show it at the next vertical sync. The copy is about 255
cycles a block; nothing else is per pixel.

### 4.1 Colours: a palette per level, and a second palette below the view

the host's decision of 2026-11-24 (section 8, D4): the GIME's 64 colours used as far as they go, a palette chosen for each
level rather than one for the game, the registers rewritten in the middle of the frame so that the interface below the
view has colours of its own and takes none from the view, and the interface panels in solid colours, never dithered.
`tools/npal.py` chooses and applies the colours; `src/kern/n1.asm` (`irq`, `firq`) switches them.

| Slots | Above the split (lines 0 to 119) | Below the split (lines 120 to 199) |
|---|---|---|
| 0 to 5, shared | the same six in both bands and on every level: the panels' three (black, the frames' blue, the lavender), the two that best render the marble, dithered (navy, grey), and since N4d the inventory's light grey (see below) | the same |
| 6 to 15 | the level's ten, chosen for its views (dithered; walls, floor and ceiling, its decorations, doors and monsters) | the interface's ten, one set for the whole game (the interface's colours are the same in every level's `.PAL`): the compass's golds, the buttons' and frames' blues, the text's whites |

The sixth shared colour (the host, 2026-11-25, after N4d: the interface may give way to the view, but must not change
colour at the split, and its background should be a colour the level's view uses, one that sits well with the item
icons and faces). The inventory's panel is light grey on the PC and crosses the split; with five shared colours it was
dark grey above line 120 and light grey below. Light grey (gamut 56) is in the view's palette of all twelve levels
anyway, so sharing it costs no view anything (the view's error is the same to two decimals on every level); sharing
white as well would cost level 3 1.7 % and level 9 0.2 %, so it stays the interface's. The panels' art (INVENT) takes
the shared colours above the split, so it is one colour across it; the text, fills and bars the program draws take,
above the split, the level's colour nearest the one they have below (`npal.solid_slot`), so a hungry member's red bar
and a poisoned member's name stay red or brown where the level's view has such a colour, where the shared rule made
them grey (a poisoned name was nearly invisible). Every colour that crosses the split in a frame or a panel (the
fill, the highlight, the shadow, the bars' empty part, the frames' sides) is in the level's sixteen on every level,
so none of them changes at line 120; white text above the split is light grey on levels 3 and 9, whose views have no
white.

The guard lines' contrast rule (the host, 2026-11-25, after N4e). On lines 120 to 123 only the six shared colours are
safe, and white falls to the panel's own light grey there, so the bottom of the character page's CHARISMA value
vanished. Rather than share white (a view colour less on levels 3 and 9), text on a guard line whose colour falls to
the slot of what it covers (its background, or the pixel under it when it has none) takes the next nearest shared
colour instead (`npal.guard_alt`): lilac for white on the grey panel. The model records what each guard-line text
pixel covers (`nui.glyph`); the CoCo keeps the rule's slot in the high nibble of the guard lines' solid table
(`U_SGRD`) and compares in `utext`. It changes 6 to 9 pixels of each character page and nothing else the checks draw.

- **Panels are solid.** Every interface pixel is the nearest of the colours its place may use: the shared ones above
  the split, the band's sixteen below. Frames, buttons, the compass, the text box, `CAMP` are never dithered.
- **The marble is the one exception, and it is a texture, not a panel.** Its slate blue-greys (VGA 24 to 117) have no
  near colour in the GIME's 64: nearest colours turn it into black with grey streaks (`npal.py show`, variant without
  `MARBLE`). It is dithered from the shared slots only, so it is one texture across the split with no seam. A one-line
  change (`MARBLE = ()`) makes it solid if the host prefers.
- **The split.** The vertical border's IRQ sets the level's ten (eleven before N4d) and starts the GIME's timer
  counting lines; the timer's FIRQ writes the interface's ten (one register fewer than before, under a line) and stops it. The guard lines 120 to 123
  use only the shared slots (the baker checks it), so a line drawn while the registers change shows the same colours
  whichever value a register has: the write needs to land within four lines, not within a horizontal blank. Measured in
  MAME: counts of 179 to 182 lines all give screens identical to the baker's, 176 to 178 and 183 do not; the program
  uses 180, one line from the early edge and two from the late one, to absorb the GIME revisions' reported one-line
  timer difference (to be confirmed in XRoar and on the host's CoCo, N9). The timer's low byte must be written before its
  high byte: writing the high byte restarts the count with both (MAME, found when every other frame lost its split).
- **What the split buys, measured** (`npal.py study 1`, mean CIE76 of each 2x2 neighbourhood seen from afar against
  the VGA): the view 11.20 with one palette for the whole screen (N1's) and 11.20 with the level's eleven plus the
  shared five: the view did not need the interface's colours, and loses nothing. The interface gains: beside the view
  8.58 to 8.05, below it 9.12 to 8.63, with its panels solid (the marble dithered from its two shared colours). With
  the marble solid as well, below the view reads 11.39: the price of `MARBLE = ()`.
- **Later, as the screen fills.** The level's eleven are chosen again with its decorations, doors (N2) and monsters
  (N3) in the samples. Portraits, hands and items in the right-hand panel are drawn from the band they are in: above
  the split from the level's sixteen (baked per level on the card, read with the level: about 3 KB for six portraits),
  below it from the interface's. The pointer and anything that moves across the split uses the shared slots only, or
  is baked for each band (N4). More bands inside the view were measured by the palette study at about 1 %
  (`../coco3/docs/PALETTE-STUDY.md`): the gamut, not the registers, is the limit there, so none is planned.

### 4.2 What is drawn over the walls: overlay blocks (N2b)

After the walls, `DrawViewSlots` (ovl4:1E18) draws each of the 18 view slots, farthest first: its
decorations, items, door leaf, monsters and missiles, each clipped to the slot's span, the 8-pixel columns no
nearer wall hides (`ComputeViewSpan`, ovl4:0097). `tools/nslots.py` transcribes them as the model; the
decorations are done. Because the span is in whole blocks, what a slot draws can be baked per block: for each
slot, face and decorated wall type, the baker renders the decoration chain as `DrawSlotDecorations` does and
keeps each block it touches as an overlay block (32 bytes of pixels and 32 of mask, dithered at its place).
The program computes each slot's span (the decomp's two tables, in the level's tables), keeps the entries of
the slot's lists whose column is in it, and after the walls' blit applies them in order, `(screen AND mask)
OR pixels`. The result is the decomp's view exactly: all 4,096 views of all twelve levels are the model's,
and the model is the host's on every decoration of the door-lever and walk playtests.

Two facts found on the way, now in the model: a shape's transparent colour is VGA colour 0, not its code 0
(`DrawShape` translates a code through the shape's table and skips colour 0; the cutter gives code 0 to the
first colour it meets and to every colour past the sixteenth, which are then drawn in the first colour); and
no decoration record of any level uses the parity flag (bit 1), so the parity's second set of lists is the
first.

| Per level | Brick | Blue | Drow | Green | Xanatha |
|---|---:|---:|---:|---:|---:|
| overlay blocks (64 bytes) | 1,065 to 1,152 | 768 to 1,539 | 832 to 887 | 879 to 919 | 851 |
| the pack (walls, decorations, tables, lists) | about 200 KB | up to 240 KB | about 180 KB | about 190 KB | about 180 KB |

**Doors (N2c) are sprites, not overlay blocks.** Baked as overlay blocks, a door's five states (each shifting
the leaf by a few lines, so almost nothing dedupes) cost up to 115 KB a level and level 2 no longer fitted. A
door is instead drawn at run time from masked sprites: each shape the level's doors use (the three leaves,
back panels and buttons of its one or two styles, `LoadDoorShapes`) stored once, dithered at the line parity
it is drawn at, mirrored where `DrawSlotDoor` mirrors it. For each slot and door type the baker writes
`DrawSlotDoor`'s draws as commands (sprite, x, y, the clip's columns and lines: the decomp's per-level row
clip and, on levels 4 to 6, its column range), the program narrows the columns to the slot's span and draws
them with a clipped masked blit (`spr`), in the same ordered list as the overlays so that `DrawViewSlots`'
order is kept. This is the blitter monsters and items need (N3).

**Items (N2e)** are dynamic, so they are not baked per view: the program walks the cell's list (the baker's
from a new game's `ITEM.DAT` until the rules move items, N5), looks up the item's place and size for the facing,
slot and its place in the cell in a table the baker transcribes from `DrawSlotItems`, and emits a sprite
command. Each picture the level's items use is stored once at its four sizes, dithered from its own top line
(an item's line parity changes with its jitter; the reference rendering does the same), so one copy, not two.

Memory. `START.IMG` now holds only the two screens and the program reads level 1 itself, so a level's
blocks, overlays and sprites may use 44 physical blocks: $00 to $1F, $2A to $2F and $39 to $3E (where boot1
ran).

| Per level, after N2e | pages of 8 KB |
|---|---|
| walls' blocks | 10 to 12 |
| decorations' overlay blocks | 6 to 13 |
| door and item sprites | 2 to 4 |
| of the 44 free | 19 to 31 |
| the pack on the card | 216 to 312 KB |

The redraw averages 101 ms in MAME (80 to 183), a level change 1.58 s. The program, 5 KB with the IDE driver and the
compass's 1.9 KB, now runs at $E000 to $FDFF, where Disk BASIC's copy of the ROM was (7.5 KB).

### 4.3 Monsters (N3)

`DrawSlotMonsters` (ovl4:0D1B) draws, after a slot's door, the monsters standing in its cell: of the 30
records, those in the cell, each in one of five places by its place in the cell and the party's facing, the
far half first. The shape comes from the walk phase, the party's facing and the monster's (a second table
for types that step with a mirrored picture; a negative entry mirrors), the attack frames in the nearest row.
The level loads two kinds, six shapes each, with one of three loaders. Farther away a shape is shrunk once or
twice by `BlitSpriteDefault`, which keeps two lines of three and four pixels of six. The model runs that routine
on the shape's own bytes (`nslots.RawShape.shrink`), quirks included: the line past the shape it reads, the
padding nibbles.

The model is checked against the host port, the decomp's own build, on scenes made for it (`tools/hostshots.py`
edits the fixture save: the party placed, monsters placed and never alerted, a screenshot 0.6 s after the load;
`tools/monref.py`): kobolds and leeches one, two and three cells ahead, in each place and facing, both phases,
both attack frames; every scene the host's to the pixel but for the mouse pointer.

On the CoCo each kind's shapes are sprites at the sizes and mirrors the tables can ask for, dithered from their
own top line, and the program has the tables and the level's 30 records (as `InitMonster` sets them from the level
file; the rules will move them). Sprites are now stored line by line, only each line's drawn span: in full
rectangles the monsters would take 107 to 190 KB a level, in spans 47 to 116 KB. The level's palette counts its
two monster kinds.

| Per level, after N3 | |
|---|---|
| block pages (of 44) | up to 40 (level 8) |
| the pack | 288 to 384 KB |
| the level's tables | 15 KB of 16 |
| the program | 6.1 KB of 7.5 |

The redraw averages 114 ms in MAME (83 to 183), a level change 2.1 s. Memory and the program's room are now the
limits to plan around: the rules (N5) need code banks and state, which do not fit beside a level's view as it
is; section 3.4's budget is replaced by `docs/MEMORY.md` (the memory plan, with four decisions for the host).

After the memory plan (M2, `docs/MEMORY.md` section 8), the decorations are sprites too: the overlay blocks above are
gone, every slot's list is sprite commands, a mirrored monster frame is its frame drawn mirrored, and the piece runs
and the lists share one window. A level takes 28 to 34 pages (it was 36 to 48), the program 5.6 KB.

### 4.4 The interface (N4): the plan

Everything outside the 3D view: the six party blocks, the message window, the pointer and the mouse, the
inventory and character screens, the menus' frames. The decomp draws all of it from a handful of primitives
(filled rectangles, lines, bevelled panels, text in two fixed-width fonts, shapes) at fixed places
(whitepaper 5.10, 5.13), and redraws a piece only when what it shows changes. The CoCo does the same: the
interface is not baked as screens, it is drawn by the program from the game's own shapes and fonts, with the
decomp's routines transcribed (`RedrawMember`, `DrawHandSlot`, `DrawText` and so on), because what it shows
(hit points, items, names, messages) is the rules' state.

Steps, each with its proofs (the model, `tools/nui.py`, against the host port's shots; the CoCo's screens in
MAME against the model through the colour rule below, the harness setting the states to show):

| Step | What |
|---|---|
| N4a | the party blocks on the play screen: names, portraits, hand slots with their icons, hit points, frames, the damage number; from the fixture save's party until the rules (N5) keep it |
| N4b | the message window: the 6 by 6 font, `DrawText`'s word wrap, colours and scrolling, the game's strings |
| N4c | the pointer (a shape over both screens, with what it covers saved), the mouse or joystick, the screen's hit rectangles turned into keys as `DispatchNodeEvent` does |
| N4d | the inventory (`gPanelMode` 1): the panel, the 27 item places, the food bar, the status line; a portrait click opens it |
| N4e | the character information (`gPanelMode` 2) |
| N4f | the menus' frames and buttons (`DrawFramedPanel`), for camp and the others (their contents are N7's) |

Colours. The rule of section 4.1 extended to what the program draws: a solid interface colour (text, fills,
lines, panels, bars) is never dithered, so panels stay clean: the panel art the nearest of the shared colours above
line 124 and of the interface's sixteen below; since N4d the program's own text, fills and bars above the split the
level's colour nearest the one they have below (section 4.1, the sixth shared colour); a picture (a portrait, an item icon) is
dithered at its place on screen through the colours of its line: the level's sixteen above the split, the
shared ones on the guard lines, the interface's sixteen below. The level's palette stays chosen for the view
alone (D4), so a portrait above the split takes no colour from the view; it is drawn with what the view's
colours allow. The third row of party blocks (lines 106 to 155) crosses the split, so its portraits change
palette at line 120 as everything else does.

Data. The pictures are kept as the PC keeps them: a shape is 4-bit codes and its own table of 16 VGA colours
(the cutter's). The program converts while it draws: per shape, its 16 codes to slots at each of the four
dither places of the line's band (64 bytes, made once per draw), then a lookup a pixel. Nothing per level but
the level's dither table (1 KB, kept in RAM from a level change); the shapes, fonts and the interface's tables
are the game's, in pages START.IMG loads once: the 88 item icons (about 13 KB), the portraits (about 16 KB for
`CHARGENA`'s, more for `OUTTAKE`'s faces), the two fonts (2 KB), the interface's other shapes. They take the
physical blocks $2A to $2F, which leave the levels' pool (a level needs at most 34 of the 46 left).

The CPU's map while the interface draws: $2000 the interface's data page, $4000 a shape's page, $6000 to $DFFF
the whole screen drawn on (32 KB). The level's tables are put back after. A change is drawn into both screens,
so that the next flip shows it as well.

**N4a, done (2026-11-24).** The party blocks. The model (`tools/nui.py`: `RedrawMember` case 0 with
`DrawMemberPortrait`, `DrawHandSlot`, `DrawActionLabel`, `CanUseHand`, `DrawMemberHp`, `DrawRatioBar`,
`DrawMemberFrame`, the driver's text and glyph routines) draws the fixture save's party exactly as the host
port's play screen shows it: all six blocks, 0 pixels differ. Facts on the way: `gBarGraphsOn` comes from the
save (byte 80ECh, `LoadGame`), 0 here, so hit points are the text "%3d of %-3d"; the 6 by 6 font's lower case
glyphs are copies of the capitals; portraits are cut by `GetSpriteCellRle`, one byte a pixel with no limit of 16
colours, so the CoCo keeps every shape one byte a pixel (the plan above said 4-bit codes).

On the CoCo (`src/kern/ui.asm`) the blocks are drawn from the party's table (196 bytes in RAM, the rules' until
N5) by the decomp's routines transcribed over five primitives: a solid fill, lines and bevelled panels made of
it, text (two pixels a byte from four precomputed pairs when there is a background), and shapes converted
while drawn, two pixels a byte where both are opaque. A block's background is INVENT's art, already converted,
copied. The interface's six pages hold the guard lines' and the interface's tables, the font, the compass (out
of the program), 88 item icons, the small shapes, the backgrounds and the party's portraits; the level brings
its own dither and solid tables (1.25 KB, copied to RAM at a level change). Proofs: every MAME screen of
`scripts/n1.sh check` now includes the blocks (146 screens, the twelve levels' palettes), and seven party states
written by the harness into the program's table cover every branch (wounded, unconscious, dead, poisoned, the
bar graphs in their three colours, the damage number, the four action labels and a number, a busy hand,
CanUseHand 0, paralysis, the three frames, invisibility, "Swapping", empty hands, the third row across the
split): each the model's from the same table, pixel for pixel.

The blocks above the split are dithered from the level's colours, which are chosen for the view (D4): on a
level whose palette has no skin tones the faces lose theirs (on level 8, the drow levels, they turn yellow).
The panels' solid colours come out the same with the five shared colours or the level's sixteen (they are in
the shared five), so the shared rule stays and the panels are the same on every level. (Since N4d the program's text
and bars above the split take the level's colours: section 4.1.)

Cost: a block takes 125 ms to draw. A level change draws the four on the hidden screen before it is shown and
copies them to the other after (156 lines of 72 bytes): the change takes 2.1 s (1.56 before); a view's redraw
without one is as before (83 ms at the least). The program is 6.5
KB of 7.5; the level's tables 16,297 bytes of 16,384.

Not done in N4a: the states' model is proven against the host only for the fixture's state (the other states
are the decomp's code transcribed, then the CoCo against that); `DrawItemIcon`'s remapped icons
(`gPartySpellFlags` bit 0) and the mouse-less cursor frame (N4c).

**N4b, done (2026-11-25).** The message window. The play screen's messages go to text window 7 (`gRegions[7]`:
x 8 to 279, lines 179 to 196, three lines of the 6 by 6 font, 45 characters a line, colour 0Fh on 0Ch;
`EnterMapScreen` selects it and never clears it). The model (`tools/nui.py` `TextWindow`) transcribes the
text console of `src/E1DE7.C`: `DrawText` (the word wrap, the control codes 0Dh, 02h and 06h for the fill and
the text colour, 09h a column, 13h a pad to a column, bit 7 for the last byte) and `DrawTextLine` (a line at
the cursor, or past the third a scroll: the window copied one font height up, its last line filled, the text
drawn there). Walking prints: every step `MoveParty`'s new line (so the window scrolls as the party walks), a
closed way `MoveBlocked`'s "You can't go that way.". The host port walked the MAME check's 26 keys as clicks on
the arrow buttons (`tools/hostshots.py walk`), and the model's window equals each of its 27 shots
(`nui.py walk`, scrolls included).

On the CoCo (`src/kern/text.asm`) the same two routines draw on both screens through `ui.asm`'s text and fill;
their state (the cursor and the two colours, the line and the word) is in RAM at $1800 to $190F. The code is
the first of the interface's banked code: it is linked at $3800 and lives in the interface's data page
(PHYS_UI, its last 2 KB, mapped whenever the interface draws), moved there from GAME.BIN by `tools/bank.py`,
so the program at $E000 grew 50 bytes for it (the wrapper and the calls). Proofs: every MAME screen now
includes the message window, the model's after the same keys (153 screens); the walk's messages match the
decomp's rule; seven strings the harness has the program print cover the rest (a long message wrapped, the
colour codes, a word wider than the window, a column and a pad, text left on a line and the next string after
it, a last byte marked by bit 7, empty lines). A quirk of the original kept: a word of 46 letters is drawn as
one line 276 pixels wide, so its last letter covers 4 pixels of the window's frame, and a scroll (which copies
the window only) leaves them; no string of the game has such a word.

Cost: a step's scroll takes 33 ms on both screens, a blocked step's message 76 ms (108 when it scrolls). On
the way `ufill`'s inner loop went from about 40 cycles a byte to 14, which took a party block from 130 to 125
ms. The interface's data page has 1.4 KB of code room left; the program 0.9 KB.

Not done in N4b: the windows other than 7 (the menus' and the event panels', N4f and N7); the scroll hook
(`gScrollOn`, overlay 5 only); the strings of the rules (N5), which will use `umsg`.

**N4c, done (2026-11-25).** The pointer and the mouse. The PC's pointer is the game's own (`ShowPointer`,
1BBE:00ED): with nothing carried, `gItemIcons[0]`, 16 by 16, hot spot (0, 0), in four colours (0Ch to 0Fh),
drawn over everything and clipped by the screen. The model (`tools/nui.py` `draw_pointer`) equals the host port's
shots after clicks at seven places where no node is, the screen's right and bottom edges included
(`tools/hostshots.py pointer`, `nui.py pointer`), and the pointer left on the button in each of the walk's 26
shots (`nui.py walk`). A press goes to the screen's nodes (whitepaper 5.10.2): the map screen's list 1b is 38
records of the data image (`gTable1b`, ds:506A), each a box, its flags and a callback (`nui.py map_nodes`), and
`DispatchNodeEvent` offers the press to each node in order whose box holds the point and whose flags take that
button (1100h either, 1000h the right only: every node of list 1b reacts to a press, none to a hold, a release
or a hover); a callback's nonzero result ends the walk (`dispatch_click`). Only two let it go on:
`SelectClickedMember`, which sets `gInventoryMember` when the slot holds a character, and `ClickWallAhead`,
whose result is `DispatchWallHandler`'s, 0 before a wall with no handler; `ClickHandSlot` and `ClickFloorItem`
return 1 and the others their record's key. So a click on a face selects the member, then opens the inventory;
on the view's upper half, the view's callback runs, then the throw's.

On the CoCo (`src/kern/ptr.asm`, banked beside `text.asm`) the mouse is the right joystick port, a joystick or
the Color Mouse, read as the translated port read it (6 bits an axis by the DAC and the comparator, a value
taken when two readings agree): the pointer at x 5 * jx (0 to 315), y 25 * jy / 8 (0 to 196), button 1 the left
button, button 2 the right. The pointer is on the screen on view, with what it covers saved; `draw` puts it on
the screen just drawn before the flip and takes it off the other after, so the screen being drawn never holds
it, and what draws on the screen on view (a message, the blocks' copy after a level change) takes it off first,
as the PC's `LockHidePointer` does. Its four colours are each one slot at every place of the dither in each band,
on every level (the baker checks it), so the picture rule comes to a mask and a pair of colours per screen byte,
cut once for each parity of x, and 25 bytes per band made at a level change. The nodes are the program's copy
of list 1b (`U_NODES`, 342 bytes in the interface's data page). Done so far: the six arrows (they walk and turn
through `act`, with the messages), a member's select, the view's (it goes on; the wall handlers are N6's); the
others end the walk and do nothing yet (the inventory, the hands, the floor spots, the camp, the swap, the
throw: N4d on). The joystick's button 2 holds the keyboard's row 2 low, so P is read only while it is up.

Proofs: every MAME screen (197) now includes the pointer, drawn by the model where the program says it is (the
harness logs it), and is the same to the pixel; 44 clicks by the stick and the buttons (one inside each of the
38 boxes, at the reachable point nearest its centre; the right button on a face and on an arrow; four places
with no node) each call the nodes the decomp's rule calls, select the member it selects and make its move. The
harness now writes the level's tables in memory only while they are mapped, since the program maps its own page
at $2000 for a moment each frame. Cost: 0.6 ms a frame while the pointer is still, 7.8 ms a move, 5.7 ms to put
it on a screen just drawn (1.5 at the edge where it is parked); through `ushape` these were 16 and 12.7. The
banked code is 1,577 bytes of 2,048; the program 6.8 KB (0.8 KB left).

Not done in N4c: the item carried on the pointer (`SetMouseItem`: the item's icon, hot spot (8, 8); its 16
colours need the general rule, N4d with the inventory); the keyboard's hand cursor when there is no mouse
(`gMouseDisabled`); the hold, release and pressed-node modes and the other lists (none of list 1b uses them);
keys matched through the nodes (the keys go straight to `act`, the same commands); a finer pointer through the
Hi-Res Joystick Interface.

**N4d, done (2026-11-25).** The inventory. A click on a face selects the member, then `OpenInventory` (0ACD:0034)
sets `gPanelMode` 1 and draws `RedrawMember` case 1 over the party's area (x 176 to 319, lines 0 to 167): INVENT's
panel, the portrait at (B5h, 3) (dead, or the face and the unconscious one over it), the name in `DrawShadowText`'s
shadowed text, the hit points as text at (FAh, 10h) or a 51 by 5 bar with `gBarGraphsOn`, `DrawMemberFood`'s bar, one
status line (DEAD, UNCONSCIOUS, POISON (SLOW), POISONED, PARALYZED), and `DrawItemRow` for the 27 places
(`gInvSlotX`, `gInvSlotY`, `gInvSlotKind`): an icon in each but the quiver, which shows its count on a fill, a ring 4
pixels up and left; then the quiver's frame and the cursor's place's. The screen's list becomes 2b (`gTable2b`,
ds:51D2, 47 nodes): the members' arrows step through the characters, wrapping; the portrait closes it
(`RestorePortraitPanel`), the 27 places, the eat box and the character information's corner are kept for later
steps; the view, the arrows, the floor, the throw and the camp stay. The model (`tools/nui.py` `redraw_inventory`,
`inventory_nodes`) equals the host port's shots in all 27 of `tools/hostshots.py inventory`: the fixture save opened,
stepped through its four members and back, closed; an edited save with all six members in every status line and
the food bar's three colours, a member with all 27 places full, a quiver of 12 and one of 2; the same with the bar
graphs (`nui.py inventory`). Two facts on the way: the game's food timer (`DecayMemberState`, every 1,080 ticks)
fires once before the first shot, which the proof applies; and closing leaves two lines of each plain frame's sides
below its block (y + 50 and 51), because `RestorePortraitPanel` copies page 2's whole area where `RedrawMember`
copies 50 lines, and nothing takes them off until the inventory opens again (`tailed`).

On the CoCo (`src/kern/inv.asm`) the inventory has a page of its own, physical $29 (the window's eighth, which no
level used: `WIN_MAX` is now 7), mapped at $4000 by `n1.asm`'s `bank` beside the interface's data page: its code
(1,227 bytes), INVENT's panel by the solid rule encoded by lines (runs, literal bytes and copies of the line above:
1,550 bytes for 12 KB), list 2b, the places, the party's inventories (the rules' state until N5: 27 icons, the
food, the quiver's count a member, in RAM at $1910), and 14 of the item icons. The play screen's own pixels of the
area, which closing draws back under the blocks, encode to 4.9 KB (the marble under the third row does not pack)
and sit in the third icons' page, mapped at $2000 while they are read. Shapes map their page at $4000, so the code
there draws them through `ushp`, which maps the inventory's page back. A press of a node sets the new state and
asks the main loop to draw the area again: on the hidden screen (the view does not reach x 176), then copied to the
one on view with the pointer off it, as the PC draws on page 2 and copies; a level change draws the inventory
instead of the blocks while it is up. Proofs: every MAME screen (269) is the model's to the pixel, among them the
inventory after each click and twelve states the harness writes into the party's and the inventories' tables (the
edited save's six members, with the hit points as text and as bars) and the close after them; 103 clicks (each of
list 1b's nodes, a face's opening closed by the portrait, the inventory stepped through and every node of list 2b
clicked, the arrows walking with it open) each call the nodes the decomp's rule calls and leave the member and the
mode it leaves. Cost: opening takes 0.52 to 0.56 s with the fixture's few items, 0.6 to 0.77 s with every place
full; closing 0.79 s with four members, 1.09 s with six (the area, the blocks, the copy). The program ends at $FB3A
(709 bytes left), the interface's first bank 366 bytes free, the inventory's 309 below its data.

Not done in N4d: taking and placing items (`ClickInventorySlot`, `UseSelectedItem`: the item on the pointer, the
rules' checks of where it may go, N5), eating (the eat box), the character information (its corner, N4e), the keys
matched through the nodes (ESC does not close it yet), the keyboard's cursor frame, `DrawItemIcon`'s remapped
icons, and the redraws that the rules ask while it is up (a hit, the food timer).

**N4e, done (2026-11-25).** The character information. The inventory's corner (`ToggleCharacterInfo`, 0ACD:018E)
switches `gPanelMode` between 1 and 2 and the screen's list between 2b and 3b (`gTable3b`, ds:53C6, 32 nodes: the
members' arrows, the corner, the portrait and the eat box as in 2b, and the spell menu's level tabs and rows over the
compass, whose callbacks draw the spell menu and cast: N5's). `RedrawMember` case 2 draws, after the portrait, the
name, the hit points and the food bar, three boxes in the other fill, "CHARACTER INFO" shadowed, the class,
alignment and race names, the six stats (the strength as `FormatStrengthPercent` writes it: 18/02, 18/00 for 100),
the armour class, and each class slot's name, experience and level (the numbers placed by `NumberWidthLong`'s 3
pixels a digit, so they are centred, not right-aligned; a seven-digit experience runs into the slot's name on the PC
as well). The model (`tools/nui.py` `draw_info`, `info_nodes`) equals the host's 33 shots of `tools/hostshots.py info`:
the fixture opened, its information, stepped through the members and back, the inventory again, closed; an edited
save with three-class characters, seven-digit experience, the last race and alignment, a negative armour class,
18/99 and stats of 3 and 25; the same with the bar graphs (`nui.py info`).

On the CoCo `src/kern/inv.asm` draws it from the inventory's page: the names are the data image's tables, the
stats the party's information (26 bytes a member in RAM at $1F00, the rules' until N5), the experience by a 32-bit
decimal routine. The page's code grew to 1,941 bytes, so its data starts at $4900 now (363 bytes free below it); 9 item
icons stay in that page and 5 moved to the portraits' page, which still has 2.8 KB free. Proofs: every MAME screen (306) is the
model's, among them 24 states the harness writes (the edited save's six members on both pages, with the hit points
as text and as bars); 128 clicks, among them the information opened, stepped, each of list 3b's nodes but the spell
menu's, back to the inventory and closed from it, each as the decomp's rule says. Cost: 1.1 to 1.2 s to draw it. The
MAME session now runs 360 emulated seconds.

Not done in N4e: the spell menu's nodes (N5), the keys matched through the nodes.

**N4f, done (2026-11-25).** The camp menu's frames and buttons. The camp icon (list 1b's node 7, and list 2b's)
calls `RunCampMenu` (ovl1:1ACD), which closes the inventory first, saves the option field (the 24 lines under the
view) and loops: `BuildMenuButtons` (ovl1:1153) clears text window 10 (the view and the option field, 176 by 144) in
the panels' fill, frames it (`DrawFramedPanel`, 0D1C:0C21, two bevels), writes the header shadowed in the 8 by 8
font and draws each button of the menu's run of `gButtonDefs` (208E:0000; `gMenus`, ds:628C; the labels in
`gCampStrings`, 2003:0000). Every pass of the loop lights the selectable button under the pointer (`IsPointInRect`,
both edges in), or the menu's first after a change; the one lit before is drawn again plainly, without its shadow
(`DrawListNode`, ovl1:1551, with `second` set, and no fill), so a button once lit keeps a shadow under plain text. A
press on a button flashes it (pressed, 5 frames, lit) and acts. The menus are Camp, Game Options and Preferences;
what acts here is the Exits, the two menus, and the Preferences' tunes, sounds and bar graphs ("%-3s" of ON and
OFF; the bar graphs redraw the blocks). The model (`tools/nui.py` `camp_pass`, `build_menu`, `draw_list_node`)
equals the host's 19 shots of `tools/hostshots.py camp` (the camp opened, the pointer over buttons and over none,
Preferences and its three toggles, Game Options, the Exits, the camp opened from the inventory), every pixel,
the view's included while the camp is up (`nui.py camp`). The host's playtest has no pointer move, so the tour
splices mouse events in (`tour_runs`).

On the CoCo `src/kern/menu.asm` runs the loop from a page of its own, physical $28 (the window's seventh: a level's
window takes at most 5 pages, so `WIN_MAX` is 6), mapped at $4000: its data from $4000 (the font, the 3 menus, 17
buttons with their labels' places and ON and OFF forms, the strings, the option field's save and a copy buffer)
and its code at $5400 (1,245 bytes, 1,827 free), which `tools/bank.py` tells from the inventory's by its address
range. A press goes to the camp while it is up (`ptr.asm` pdisp); a menu is built on the hidden screen and copied to
the one on view; a button is lit, let go or flashed on the screen on view. Leaving puts the option field back on
both screens and draws the view. Proofs: every MAME screen (334) is the model's, and 156 clicks, 28 of them in the
camp (the PC's tour, a right press on a button and a press on none, which only light, the buttons not done yet,
which flash and do nothing, and a move out of the window); the harness can now move the pointer without a press.
Cost: a menu takes 1.05 to 1.2 s to build, a button 55 to 75 ms to light, a flash 0.15 to 0.2 s; the bar graphs
toggled redraw the blocks in 0.75 s more. The MAME session now runs 480 emulated seconds.

Not done in N4f: what Rest, Memorize, Pray, Scribe, Load, Save, Drop and Quit open (N7; the message box and the
yes/no box with them); "Mouse is ON", which leaves for keyboard play (with the keys matched through the nodes:
Esc for the Exit, the cursor keys and the confirm keys in the menus).

Not done in N1, in order of the plan: decorations, doors' leaves, items, monsters, the compass, the pointer (N4c); the other
eleven levels; only changed blocks redrawn; the copy by stack moves (about half the cycles).

### 4.5 The rules (N5): the plan

N5 is the largest step left: the party and its characters, the items (picked up, dropped, swapped, used, eaten),
the clock and its 16 timed effects, the monsters' turns, combat and spells. The decomp's resident C is 76.5 KB of x86,
of which the rules proper are 40 to 50 KB (`docs/MEMORY.md` section 2). Decision D2 says C, proven against the
decomp's port by a host build, and assembly where a profile says so. Memory is what is short: the program at $E000
has 595 bytes left, and the levels' pool leaves about 10 pages beside the worst level against the 15 the rules were
estimated to want (10 of hot code, 2 of cold code read from the card, 2 of state, 1 of sound). How large the rules'
code comes out depends first on the compiler, so N5 starts by choosing it on our own code.

**N5.0, the compiler bake-off** (the host, 2026-11-25). A published comparison of three 6809 C compilers on eleven
small routines (Roger Boesch, "CMOC vs VBCC vs GCC6809", Vector & Vertex, 8 June 2026) found gcc6809's code the
smallest (948 bytes against vbcc's 1,188 and CMOC's 1,333, CMOC 0.1.98 1,214) and the fastest (CMOC took 2.0 to 2.4
times its cycles, vbcc 1.6), CMOC's frame pointer in every function its main cost (`-fomit-frame-pointer`, opt-in since
0.1.82, was not in its table), vbcc's 32-bit multiply three times slower than CMOC's, and gcc6809 the hardest to build
(its libgcc lacked the 32-bit multiply, so one routine did not run). vbcc's author answered that the article used an
old vbcc and not its best options (`-O=-1 -size`, `-O=-1 -speed`); vbcc is free for non-commercial use only. Those
routines are not ours, so the bake-off measures the candidates on code shaped like the rules:

| Part | What |
|---|---|
| B1 | the corpus (`bakeoff/`): a dozen routines written from the decomp's rules in the style N5 will use (8 and 16-bit types, the native structures, no `int` whose width matters): Borland's `rand` (a 32-bit multiply), `RollDice` (082C:0458), `RollToHit` and `RollAttackDamage` (0DE8:0007, 011A), `ScanListItem` (0BD2:0385, an item list), `FindCarriedSlot` (0D1C:00F1), `SortSpellSlots` (0EF3:000E), `AddExperience` (0DE8:0B45, 32-bit), `StepIfOpen` (0D1C:0080, the maze), the timed effects' tick (a table and a switch), a script interpreter's loop (a bytecode and a switch), a monster's step toward the party; a driver runs each on fixed inputs and folds the results into a checksum |
| B2 | the host build (clang on the Mac): the checksums every compiler must reproduce; a wrong one disqualifies that compiler's build until explained |
| B3 | each compiler at its documented size and speed settings, in the build container, its version and flags recorded: CMOC 0.1.100 (with and without `-fomit-frame-pointer`); vbcc's 6809 release 1 preview (20260125; `-O`, `-O=-1 -size`, `-O=-1 -speed`, with and without its configuration's `-short-push`); GCC 16.1.0 with lwtools 4.25's gcc6809lw patch (`-Os`, `-O2`, `-m6309`); JKBert's GCC 16.2.0 port with its binutils (20261124; `-Os`, `-O2`, each also `-m6309`, run on MAME's `coco3h`) |
| B4 | the measures: code bytes of the routines; bytes of everything linked (the runtime helpers each pulls in); cycles of each routine in MAME's CoCo 3 (a raw image written into memory by Lua, interrupts off, timed between two marker writes); whether the checksums match |
| B5 | what the numbers do not show: placing code in sections at fixed addresses (the 8 KB banks), calling and being called by our assembly (registers, what is saved), lwtools' formats or a converter, a 6309 mode, the licence of the compiler and of the runtime linked into the game (the game's source is published) |

The choice weighs size first, then correctness, then speed, then the fit of B5; it goes to the host with the table.
`tools/bakeoff.py` runs it all and writes the table, so that a newer compiler can be measured again later.

Begun 2026-11-25: B1, B2 and B4 are built and CMOC is measured (`build/bakeoff/TABLE.md`). The corpus is clean under
clang's undefined-behaviour sanitizer and gives the same checksums at -O0 and -O3. CMOC 0.1.100: the routines are
3,011 bytes of code at -O2, 2,943 with `-fomit-frame-pointer` (7,411 and 7,309 bytes linked with the driver and the
runtime); every checksum right once two traps were found, each now a probe (`bakeoff/probes.c`) that every
compiler is run on. First, a compound shift of a 32-bit value as the unbraced body of a `for`, `while` or `if` is
compiled as a shift of its high word only (`LDD ,X / LSLB / ROLA / STD ,X`; braced, or `t = t << 1`, it is right):
a code generation bug, at -O0 as at -O2. Second, an `unsigned char` shifted left is not promoted to `int` first, so
`p[0] | (p[1] << 8)` loses its high byte (CMOC warns "shift always gives zero"): a known departure from C. The
harness loads only the image, so the driver clears its variables itself, as the CoCo's loader will need too. Cycles
(MAME, 0.89 MHz): `RollDice` costs about 30,000 a call through its 32-bit division, the largest single cost; N5's
rules should scale dice without one.

Measured 2026-11-26 (`tools/bakeoff.py all`, the table in `build/bakeoff/TABLE.md`). Code is the routines'
code with their constant tables; linked is the whole image (driver, startup, runtime helpers); cycles are the
twelve routines' sum net of the loop, in MAME's CoCo 3 at 0.89 MHz.

| Compiler, setting | Code | Linked | Cycles | Checksums | Probes |
|---|---:|---:|---:|---|---|
| CMOC 0.1.100 `-O2 -fomit-frame-pointer` | 3,011 | 7,309 | 12,196,105 | right | both fail (worked around in the corpus) |
| CMOC 0.1.100 `-O2` | 3,079 | 7,411 | 12,228,714 | right | both fail |
| JKBert GCC 16.2.0 `-Os` | 4,389 | 9,493 | 9,174,804 | right | pass |
| JKBert GCC 16.2.0 `-O2` | 6,197 | 11,434 | 8,896,582 | right | pass |
| JKBert GCC 16.2.0 `-Os -m6309` (6309 only) | 3,469 | 7,255 | 6,688,881 | right with our `__mulsi3` | pass |
| vbcc 6809 preview `-O=-1 -size` | 3,028 | 5,840 | (wrong) | wrong on 10 of 12 | pass |
| GCC 16.1.0 + lwtools patch `-Os` | 2,971 | does not link | | | |

What decided it, compiler by compiler:

- vbcc miscompiles ordinary code at every setting: in the driver's `RollDice` loop it spills D after changing B,
  so `i & 7` is computed from `i & 1`, then pops its own pushed arguments back into D before the call (`puls a,b`).
  Without `-short-push` the same clobber remains. Built natively from the source in its archive, it gives byte for
  byte the same assembly as the release's x86 binary, so it is the compiler, not the emulation. Its manual lists
  "some code generation bugs to be fixed" and "no support for 6309 extensions yet" (`-cpu=6309` is the 6809's code);
  its licence is non-commercial use only. Disqualified until a release passes the corpus.
- GCC 16.1.0 with lwtools' patch compiles the corpus to the smallest code (2,971 bytes at `-Os`; `-m6309` changes
  nothing) but cannot link it: its libgcc has no 16-bit division nor 32-bit multiply or divide (`___mulsi3`,
  `___divsi3`, `_udivhi3`, `_umodhi3`, `_modhi3`, `_ashlhi3`), its `t-m6809` for libgcc leaves out the assembly
  helpers of `gcc/config/m6809/libgcc1.s`, and those take their first argument in X (the old register ABI) while
  this compiler passes every argument on the stack. Making it link is writing its runtime, not measuring it.
- JKBert's port gets every checksum right and fails neither probe, once two gaps were filled, both ours to carry
  in `bakeoff/gccjk/`: it calls `__umodqi3` (a byte `%`) that its libgcc lacks (`start.s` supplies one through
  `__umodhi3`), and its 6309 `__mulsi3` uses MULD, which is signed, as if unsigned, so the product's high word is
  wrong whenever a low half is $8000 or more (150,099 of 200,000 random pairs; `mulsi3-6309.s` adds the two
  corrections and is right on all of them). It keeps a frame pointer in U in every function (`-fomit-frame-pointer`
  changes nothing) and moves bytes through the stack (`lda 5,u / sta ,s / lda 4,u / adda ,s` for `a + b`), so its
  code is 46 % larger than CMOC's on the 6809; it is 25 % faster, and its `-m6309` code is 45 % faster and 15 %
  larger than CMOC's. It is GNU as, ld and ELF: our kernel is lwasm and lwlink, so it would mean a second toolchain
  or the kernel converted. Its libgcc carries GCC's runtime exception; its 6809 assembly files state no licence.
- CMOC is the smallest code that runs right. Its two traps are a code generation bug (a compound 32-bit shift as an
  unbraced loop body shifts the high word only) and a known departure from C (a byte shifted left is not promoted);
  both are probes, both are avoided by two writing rules (every loop and `if` body braced; a byte cast to `u16`
  before a shift). It uses lwasm and lwlink, our formats; it has no section pragma (`#pragma section` and `codeseg`
  are rejected), but it writes assembly, so a rules file goes to a bank by its `code` section being renamed before
  lwasm, as `tools/bank.py` already places our assembly. Its cost is the 32-bit arithmetic: `RollDice` (3.0 of the
  12.2 million cycles) and the script loop (3.2) are its division and modulo; the rules should scale dice and
  pick at random without a 32-bit division, which every compiler pays for. CMOC, runtime library included, is
  GPLv3 with no runtime exception, so the helpers it links would put the game's binary under the GPL; the
  alternative is our own helpers (a multiply, a divide, the shifts), linked instead of its library.

Recommendation (to the host): CMOC 0.1.100 with `-O2 -fomit-frame-pointer`, the two writing rules, the probes kept as a
check on every new CMOC, and the bake-off run again when vbcc or JKBert's port moves (`tools/bakeoff.py all`). Not
done without the host's word: reporting the four faults upstream (CMOC's shift; vbcc's register clobber; JKBert's missing
`__umodqi3` and its signed MULD).

Decided (the host, 2026-11-26): CMOC, with its own runtime library (`libcmoc-crt-void`) linked under the GPLv3, rather
than helpers of our own. What follows from it: a copy of the game's binary that is given out goes with its
corresponding source under the GPLv3's terms. The port's source is already in the public copy (`ports/**`); the
repository has no licence file, so the licence of the port's own files is to be set before a binary is given out
(at the latest N9, real hardware). (Release 1.0: the public copy's LICENSE, MIT, covers the ports' own code; the builds
carry the GPLv3's text and name the source's tag, `tools/pack/LICENSES.txt`.)

**N5a to N5f**. N5a: the chosen compiler set up (banks of 8 KB called by plain MMU stores, the state's
layout, the rules' CPU map of `docs/MEMORY.md` section 4) and level D's tool: the native rules' host build run
beside the decomp's port on the goldens and playtests, state compared at checkpoints; the page budget settled against
the worst level. N5b: the party and items (the inventory's places, the eat box, the hands; picking up and dropping on
the floor). N5c: the clock and the timed effects (food, poison, durations). N5d: the monsters' turns (movement and
attacks). N5e: combat (melee, missiles, thrown items, the damage shown). N5f: spells (slots, the spell menu's nodes,
the effects). Keyboard play (the keys through the nodes, the hand cursor, "Mouse is ON") goes with N5b.

**N5a so far** (2026-11-26). The rules' C is in `src/rules/` (`rules.h`: the types, the two writing rules, the
banks' rule), compiled by CMOC (`--void-target -O2 -fomit-frame-pointer`, to assembly) and linked in one lwlink run
into banks (`tools/nrules.py BANKS`): the common bank, physical $1F at $8000 whenever the rules run, with the kernel's
entries (`src/rules/rules.inc R_`), farcall and the kernel's stubs (`src/rules/rcom.asm`), CMOC's runtime from
`libcmoc-crt-void` (only the helpers the C calls) and the C every bank calls; and the switched banks at $6000, the
first physical $1E. lwlink resolves a name in another bank at the same address without a word, so `nrules.py split`
reads CMOC's assembly: a call into another switched bank becomes a call of its far stub (the bank's head entry and
its block, then farcall, which keeps the caller's bank and return on a stack of its own so the callee finds its
arguments where CMOC puts them), and any other reference across switched banks is refused; every build plants both
faults in a copy, a call into a second switched bank and a constant of it named, and expects the first made far and
the second refused (`nrules.py plant`); `nrules.py map` checks
every bank inside its 8 KB, the variables inside the state's pages and none initialised (no start-up runs CMOC's
`initgl`), and splits the binary by bank for `tools/bank.py`. The kernel calls an entry with `rcall`
(`src/kern/n1.asm`): the rules' map (the level's tables, bank 1, the common bank, the state) and an empty stack of
banks, then a jump; arguments as CMOC takes them (words, the first on top), the answer in D. The C calls the kernel
through `kserv`, which runs a routine of the kernel's and maps the rules' banks back after it: `k_msg` prints in the
message window (umsg); `k_member` copies a member's state into the kernel's party table and has the blocks drawn
again as at a level change.

The game state has two pages, physical $39 and $3A at $A000, cleared at boot (`src/rules/state.h`): the decomp's
records field for field (`src/EOB.H`: the six 243-byte characters, the 64-byte header, the 500 items, the options and
the spell items), in `EOBDATA.SAV`'s order less `LEVELS.TMP`, then the C's variables from $C200 and farcall's stack.
The page budget is settled against the worst level (`docs/MEMORY.md` section 9): levels 3 and 6 fill the pool's pages
$00 to $1A, so $1B to $1F and $27 are the rules' code (six banks), $39 and $3A the state, $3B and $3C the overlay
area, $3D sound, $3E spare (`tools/nbake.py RESERVED`). The files so far: `dice.c` (the common bank): Borland's
`rand` (0000:55B7) and `RollDice` (082C:0458), the quotient by 32767 found without a division (exact on all 4.2
million inputs); `kern.c` (the common bank): `k_member`, `k_num`; `party.c` (bank 1): `MemberIs` (0D1C:0670) and
`HealCharacter` (0DE8:0ADB), the first of N5b's rules. The common bank is 932 bytes (264 of CMOC's helpers), bank 1
856 (with `r_stray`, level D's fix); the program at $E000 has 421 bytes left.

Level D's checks so far: `tools/nrules.py` builds the same C with the host's compiler (`src/rules/host/main.c`, the
state and the kernel's table in host memory) and runs it against the decomp's `RollDice` as `src/E082C.C` has it
(`nrules.py ref`: 2.54 million rolls, every one the same, the random state too). `scripts/n1.sh check` has the CoCo
run the rules (lua/n1.lua `N1_RULES`: the state written at $1A00, the check's number at $10FB, the kernel's loop
calls the entries): five runs of dice, and the party's check (`r_ptest`, through farcall into bank 1: each member
wounded by 2d6 and given a potion of healing, `HealCharacter(who, RollDice(2, 4, 2))` as UseItem's case 2, then a
message through `k_msg`); every word, the message and the kernel's party table after are compared with the host
build's (`nrules.py check`), and the screen after, with the blocks drawn again and the message printed, with the
baker's model (`tools/n1check.py`, a PARTY shot).

Level D's comparison with the decomp's port (`tools/nlevd.py all`, 2026-11-26). A checkpoint is a call of a function
the native rules have. A probe (`tools/levd/probe.c`) is linked into a copy of the decomp's port: the units defining
`RollDice`, `MemberIs`, `HealCharacter` and `RedrawMember` are compiled again from copies of tc2c's output with the
function renamed `REAL_`, so every call, from any unit and through the port's table of code addresses, passes the
probe, which writes down the state the function reads (rand's state; the member's record; for `HealCharacter` all
8,621 bytes of `state.h`'s blocks, read from their DGROUP addresses), the arguments, the answer and the state after,
and how many times `RedrawMember` ran. The host build (`rules-host levd`) makes each call again on its state and
compares the answer, the whole state after, and whether it asked the kernel for the blocks (`k_member`, the kernel's
table then holding the state's status and hit points). The probe reads the arena directly, so the probed port plays
each golden exactly as the port does (five of the seven with clock recordings pass every checkpoint; camp and
load-walk stop where the port does, a known M6 gap). The sessions: the seven goldens the port replays, the 18 playtests, 8 monkey
runs and level D's own scene "heal" (the fixture save with four members wounded or full and a potion of healing or
extra healing in each hand, each drunk). First result: 223,961 checkpoints (223,559 rolls, 394 distinct `MemberIs`
calls, 8 healings, both branches), none different. It found one difference on its first run: the game asks
`MemberIs` of member -1 (no member chosen; 10 calls) and the source has `MemberIs(6, 1)` (whitepaper section 7);
the decomp reads the bytes where that record would be (the script stack's words 37 and 50; `gLevelTimerSteps`'
high byte), where the native's `u8` member read past the state. `r_member_is` now takes a signed member and reads a
stray member's status and hit points through `r_stray` (`src/rules/party.c`): the host build gives it the port's
bytes, the CoCo answers 0 until N6 keeps the script stack and the level's timer, whose bytes it must then give.
As rules are added, each gets its probe (`nlevd.py PROBES`) and, where no session reaches it, a scene.

**N5b, the party and items: the steps** (2026-11-26). What a click on a hand, a place of the inventory, the eat box
or the floor does (list 1b's and 2b's nodes, kept for this step since N4c and N4d), in the decomp's order of
dependence:

| Step | What |
|---|---|
| N5b1 | the state is the truth: the saved game read into the state at boot (`SAVE.DAT`, the PC's `EOBDATA.SAV` imported by `tools/nsave.py`, decision D3), the kernel's party, inventory and information tables filled from it by the rules (`src/rules/sync.c`) instead of the baker; `ItemClassAllowed`, `CanUseHand`, `ScanListItem` |
| N5b2 | the carried item: `gMouseItem` (`SetMouseItem` 07A9:010C, `GetCurrentItem`, `SetCurrentItem`), the pointer drawn as the item's icon (hot spot (8, 8), its colours by the picture rule: N4c's deferred part) |
| N5b3 | the hands: `ClickHandSlot` (0ACD:0415) with `SwapSelectedItem` (take and put, `CanPlaceItemInSlot`, `gSlotItemMask`), `UseItemSlot`'s messages and its potions (`ApplyItemEffect`: `HealCharacter` already); attacking is N5e's, the spell books N5f's |
| N5b4 | the inventory's places: `ClickInventorySlot` (`UseSelectedItem`), the quiver's list (`PushListItem`, `DrainListItem`), the armour class after (`ComputeArmourClass`) |
| N5b5 | the eat box: `EatFood` (0ACD:07E0), the food bar drawn again |
| N5b6 | the floor: `ClickFloorItem` (0ACD:0644) on the cells' item lists (`RemoveListItem`, `InsertListItem`), the view drawing the floor's items from the live lists instead of the baked ones (N2e), the cell scripts' hooks (`RunCellScript`: N6's, a call that does nothing until then); throwing is N5e's |
| N5b7 | keyboard play: the keys through the nodes, the hand cursor (`gMouseDisabled`), "Mouse is ON" |

Each step: the rules in C with their level D probes and, where no session reaches them, a scene; the kernel's part
in assembly; the MAME check's screens against the model.

**N5b1, done (2026-11-26).** The saved game is the native state on the card: `tools/nsave.py import` writes the PC's
blocks less `LEVELS.TMP` with every field of two or four bytes turned big-endian (2,216 of the 8,621 bytes move;
`nsave.py check` reverses it), and `scripts/n1.sh` puts it on the card as `SAVE.DAT`, the directory's fourth entry.
At boot `lsave` (`src/kern/n1.asm`) reads its 17 sectors straight into the state's pages at $A000, which end at
$C200 where the C's variables start; after level 1 is loaded the kernel calls `r_sync`, which fills the party table
(each member's record as `RedrawMember` reads it: the hands' icons, `CanUseHand` for each, the effect flags), the
inventories (the 27 places' icons, the food, the quiver's count by `ScanListItem`) and the character information
from the state. The baker no longer writes those tables (`U_PINIT`, `I_INIT`, `I_INFO` are gone). The item types
(ITEMTYPE.DAT) and `gClassBaseBits` are the game's data, so the build writes them as C from the pinned files
(`nrules.py gdata`, never committed) for both builds. CMOC's optimiser calls `MUL168` (an array of small elements
indexed by a 16-bit value), which its void target's runtime does not define; ours is in `src/rules/rcom.asm` (a
fifth fault to report upstream, with the host's word). Proofs: `nrules.py sync`, `r_sync`'s tables against the baker's
model of them on the fixture save and hostshots' four edited saves (every status, every place full, the quivers,
the bar graphs, three classes, seven-digit experience): 0 of 15 tables differ; the MAME check's 335 screens, now
drawn from the rules' tables, all the baker's; level D's probes of the three item functions: 388 distinct calls of `ItemClassAllowed`, 379 of `CanUseHand` and 7 of `ScanListItem` on the sessions, none different (224,735 checkpoints in all). Bank 1 is 3,351
bytes (979 of them the item types).

**N5b2, done (2026-11-26).** The carried item. The rules have `SetMouseItem` (07A9:010C), `GetCurrentItem` and
`SetCurrentItem` (`src/rules/party.c`; with the mouse on, the keyboard's form is N5b7's): the item is the header's
`mouseItem`; in the message window (`r_textwin` 7, set by `r_enter`, the map screen's entry after a saved game is read,
which also shows the save's carried item without a message, as `EnterMapScreen` does) its name and " taken." are
printed; the pointer becomes its icon through the kernel (`k_pointer`, `src/kern/n1.asm kptr`). `DrawItemName`
(0BD2:05B5) is in the second switched bank, physical $1D, with the names it reads (`src/rules/names.c`, and the
item, spell, ring, potion and wand names generated from the game's files: `nrules.py gdata`), the first real call
from one switched bank into another (`farcall`). On the CoCo the pointer with an item is the icon, hot spot (8, 8):
its cut (now in the resident program, `src/kern/pcut.asm`, which the interface's bank at $3800 had no room for) keeps
each screen byte's two VGA colours, and `ptr.asm pidraw` puts each pixel through its line's dither table at its
place, as `ushape` does, clipped by the screen. The PC draws the icon through the driver's `DrawShape`, whose left
clip of a 4-bit cell has a quirk the model and the CoCo keep: at an odd x below 0 the icon's last two columns are
not drawn (`tools/nui.py shape4`; `port/drivers/mcga_shape.c`, L_1F23).

Proofs. The model against the host: `tools/hostshots.py carry` (saves whose header carries an item of four icons,
the pointer moved to 13 places: the corners, the edges, across the split and the guard lines) and `nui.py carry`:
52 shots, all the same, the quirk included (before it, 6 differed). `DrawItemName`: `nrules.py names`, the C against
the model's transcription (`nui.py item_name`) on all 998 items of the fixture and of it with every item identified
and given values: none differ. The CoCo: `scripts/n1.sh check` has the rules carry eight items, each with the stick
moved (over the top-left corner with the quirk, the edges, the split), then none: 344 screens, all the model's,
messages included. Level D: `SetMouseItem` probed with the text `DrawText` printed meanwhile, the hot spot and the
carried item after, on the sessions and two new scenes ("take": each hand's item taken and put back, on the fixture
and on the identified save). The probe found a fault of the decomp's port, not of the rules: `DrawItemName` names its
table by the literal far pointer 1F28:0000 (`src/E0BD2.C:436`), which EOB.EXE relocates (both segment words are in
its relocation table) and the port did not, so the port printed "taken." with no name. Level D's copy of the port
corrected it at first (`nlevd.py PATCHES`); the decomp then fixed its source (unit e0bd2, merged into main and from
it into this branch, 2026-11-26: `DrawItemName` names `gItemNames`; playbook 80, note 5), so level D compares with the
port as built again: 81 calls of `SetMouseItem` (names, cursed and "+n" ones among them) are all the native rules',
and all 228,116 checkpoints are the same. To try it in a window before the hands take items (N5b3): `make n1-play
CARRY=356` starts with item 356 (a short sword) on the pointer (`tools/nsave.py import --carry`), and `SAVE=` starts
from any PC saved game. The bank sizes: the
common bank 955 bytes, bank 1 3,588, bank 2 3,318 (2,531 of them names); the resident program ends at $FD4C (180
bytes left), the interface's bank at $3800 has 135 bytes free.

**N5b3, done (2026-11-26).** The hands. A press on a member's hands (list 1b's nodes, kind 10) is handed by
`ptr.asm pdisp` to `n1.asm`'s loop (`hand`), which has the rules run `ClickHandSlot` (0ACD:0415, `r_click_hand`:
the hand by the press's height, `gHandSplitY`): the left button `SwapSelectedItem` (0BD2:0C8E: the hand's item and
the carried one exchanged when the hand takes its kind, `gSlotItemMask` against the type's slot mask; then
`ComputeArmourClass`, 0DE8:0D5E, with `GetArmourClassBase`, `FindClassSlot` and `GetClassSlot24Value`); the right
`UseItemSlot` (0BD2:1001): its refusals and its messages ("This item automatically used when worn.", "This item is
not used in this way.", "<name> can not use this item."), and the potions (`ApplyItemEffect`, 0BD2:0D2D, with
`TakeItemFromSlot`: healing, extra healing, food, the plain ones, "<name> feels <...>!"). Left for their steps, doing
nothing until then: attacking (N5e), the spell books, symbols, scrolls and wands (N5f), the potions of timed effects
(giant strength, poison, neutralize: N5c), eating with the mouse off (N5b7), the flash of the member's block and the
sound (N5e, N8). The rules ask for the blocks they change (`k_member` marks the member in `uimask`), and `hand` draws
only those, on both screens; the inventory's and the information's tables follow (`k_inv`, `k_info`). The game's
tables are generated with the others (`gDexArmourAdjust`, `gClassSlotBaseClass`, `gArmourSlots`, `gSlotItemMask`,
`gHandSplitY`, `gPotionFeelings`). Bank 1 is now 6,325 bytes (1,867 free): the next rules start bank 3.

Proofs. The MAME check presses each of list 1b's hand nodes twice (the item taken, then put back, so the state is the
save's again for the checks after) and the model (`tools/nui.py click_hand`, `swap_item`, `armour_class`) follows
every press: 350 screens, 162 clicks, all the model's, the carried icons and the messages among them. The harness
waits for the rules and the blocks (`H_PNL` while `hand` runs; a second press while the first was being handled was
lost before). Level D probes the four rules that change the state (`SwapSelectedItem`, `ComputeArmourClass`,
`ApplyItemEffect`, `UseItemSlot`) with the whole state, rand's state and the text, on the sessions and a new scene
("use": an item of each kind `UseItemSlot` treats in the party's hands, each right-clicked): 116 of their calls are the native rules' (16 more are uses of later steps, not compared), and
all 229,265 checkpoints are the same. A first run differed twice: the records carried the game state but not rand's,
so the host build healed with other dice; they carry it now.

To try it: `make n1-play`, then a left click on a hand takes its item onto the pointer ("Short Sword taken.") and a
second click puts it back; the item can be put in another member's hand where it fits. `make n1-play
SAVE=build/levd/saves/heal.SAV` (the party wounded, potions in their hands: `tools/nlevd.py run` writes it) and a
right click on a hand drinks one.

**N5b4 and N5b5, done (2026-11-26).** The inventory's places and the eat box (list 2b's nodes, kinds 11 and 12,
handed to the rules as the hands are). `ClickInventorySlot` (0ACD:01C0) runs `UseSelectedItem` (0BD2:0BA0) for
`gInventoryMember` (the kernel's `p_sel`): `CanPlaceItemInSlot` (0BD2:0AF2: the armour's place only for armour the
class may wear, never over an item whose flags have 20h, only where the place takes the item's kind: the type's
whole slot mask word here, where `SwapSelectedItem` takes its byte), then the exchange and the armour class; the
quiver (place 16) through the item lists, `InsertListItem` (0BD2:01D0) and `RemoveListItem` (0BD2:02B9), which N5b6's
floor will use too. `FeedInventoryMember` (0ACD:08D1) runs `EatFood` (0ACD:07E0): rations (types 1Fh and 31h) eaten,
the food at most 100, the item freed; the refusals' messages. These rules are bank 2's (`src/rules/inv.c`, beside the
names); the item types are bank 1's data, so bank 1 gives their masks through two small functions. When the rules
change the inventory's table (`k_inv`: bit 7 of `uimask`) while it is up, the kernel draws the inventory again
(`panel`, 0.55 to 0.8 s; drawing only the place changed is left for later). The kernel's two dispatchers moved into C
(`r_press`, `r_test` in `src/rules/kern.c`), because the resident program had grown past $FE00 into the constant
page without a word from the build; `tools/bank.py` now refuses that, and prints the room left: 37 bytes, so new
kernel code goes to a bank from here.

Proofs. The MAME check presses each of list 2b's places twice (taken, put back) and the eat box, the model following
(`nui.py click_slot`, `eat`, `can_place`): 377 screens, 189 clicks, all the model's. Level D probes `UseSelectedItem`
and `EatFood` with the whole state, on two new scenes: "inv" (hostshots' save with every place of member 0 full and
quivers of 12 and 2: each place's item moved to the next, 31 refusals among them, the quivers emptied and filled
again) and "eat" (rations carried and eaten; a sword offered: "You may only eat food!"): 235,493 checkpoints, all the
same. Not reached yet: "can't wear that type of armor" (no scene puts a forbidden armour in place 17).

To try it: `make n1-play`, a click on a face opens the inventory; a click on a place takes its item, another puts it
where it fits. `make n1-play SAVE=build/levd/saves/eat.SAV` starts with rations on the pointer and member 0 hungry:
open the inventory and click the eat box (the mouth).

**N5b6, done (2026-11-26).** The floor. The rules keep the current level's cells as the PC does: each cell's items in
a circular list of the item records, its head per cell (`r_heads`, `src/rules/floor.c`, bank 3), made when a level is
entered by `RebuildItemList` (ovl3:0951: each item of the level on a cell, in item order) and changed by
`InsertListItem` and `RemoveListItem`. `ClickFloorItem` (0ACD:0644; list 1b's floor nodes, kind 13) takes the first
item at the place pressed or puts the carried one there, on the party's cell or the cell ahead when its wall lets the
hand through (`gWallTypeFlags` bits 0, 1, 3 of the side facing the party). The view draws a cell's items as
`DrawSlotItems` (ovl4:0AD0) walks its list, from the head's previous item by the next links (so a fresh list of
items a, b, c draws a, c, b; the baker's lists had item order): after each change the rules write the level's lists
for the draw (`r_post`: each item's place, jitter and picture), and the kernel copies them into the window's fixed
`I_LISTS` (3 KB) and points `I_CELLS` at them (`menu.asm mitems`, in the camp's page). Pictures: the window has a
fixed table of all 38 picture indexes at four sizes (`I_PICS`): those of the level's own items point at its sprite
pages; any other is read from the level's pack, which now ends with all 37 pictures' blobs in its own dither
(`tools/nbake.py item_blobs`, `I_PSRC`), into the cache page $3E (the host's choice: section 9 of `docs/MEMORY.md`) the
first time it is on the floor; a picture that does not fit (8 KB a level) is not drawn. The level's entry (boot,
the N and P keys) has the rules make the lists (`r_level`). The boot's save reader moved to the camp's page too
(`mlsave`): the program at $E000 has 21 bytes left.

Proofs. The MAME check's views are now all drawn from the save's floor through the rules' lists, every level's (the
model: `nslots.Floor`, the rings in Python, and `nbake.native_gime` with any picture): every screen the model's. The
check presses each floor node twice and, after the carried items, drops an item whose picture level 1's pack lacks
(leather armour: read into the cache), takes it and drops it again (N1_DROPS); 387 screens, 198 clicks, all the
model's. Level D probes `ClickFloorItem` (with the two cells' heads, the wall and its flags, `gViewFrontSide`, which
it checks is the side the party faces) and `RebuildItemList` (all 1024 heads after): on the sessions and a "floor"
scene (six items on the party's cell and the cell ahead, the four floor nodes clicked in a chain twice round), 42 and
26 calls, all the native rules'; 237,019 checkpoints in all, none different.

To try it: `make n1-play`, then a left click on the floor in front of the party (the lower part of the view, left
or right) takes an item lying there, another click puts the carried one down; walk a step to see it from the cell
behind.

**N5c, done (2026-11-26).** The clock and the timed effects. The PC's world runs on `gGameTicks`, 18.2 ticks a
second, and the 16 timed effects of `gEffects` (ds:5BA8) that `RunEffects` (1414:04E7) walks on every pass of the map
loop (whitepaper 3.1.2). The rules now have the table and its runner (`r_fx`, `r_effects`, `src/rules/clock.c`, bank
3), with its data as the PC's (periods, first expiries, armed), and the handlers this step owns: the members' timers
(`RunCharEffects` 1414:07CA, all ten kinds: a hand ready again, its rest after an attack, the damage shown cleared,
giant strength's end, poison's ticks of 5 points every 30 s unless slowed, paralysis's end; a spell's end is N5f's),
`ApplyCharEffect` (1414:05ED, its quirk at ten full places kept), `RearmCharEffects`, `ClearCharEffectSlot`,
`AdvanceCharTimers` (at boot, from the save's ticks left), and the food (`DecayMemberState` 1414:0C82, a point a
minute; the ring of sustenance does nothing, as on the PC). What the timers do: `DamageCharacter` (0DE8:09B9, death at
-10, Armor's points, the armour class again, `CheckPartyWiped`), `ApplyStatusEffect` (0DE8:101A, with
`RollMemberSave` 0D1C:059B and the saving throws' tables, generated into bank 1) and `ClearPoisonEffect` (0EF3:1CE8).
The potions of timed effects are drunk now: giant strength, poison, cure poison (`ApplyItemEffect`'s kinds 1, 4, 8).
The other handlers (the flights, the monsters, the blink, the door, the animated walls) are armed with the PC's
periods and do nothing until their steps (N5d, N5e, N6).

The clock. The kernel counts frames (irq, `H_FRAMES`); the rules make ticks of them (`src/rules/kern.c r_clock`):
19,913/65,536 of a tick a frame (59.92 frames a second, the CoCo 3's 228 colour clocks a line and 262 lines, against
the PIT's 18.2065). The ticks are kernel RAM (`K_TICKS` $1EF6) so the harness can read and set them. The PC's clock
stops for the camp menu and a level's load: the camp's exit (`menu.asm`) and `r_level` set `K_CLK` bit 1, and the
frames since the last pass are then not counted; bit 0 stops it (the harness's). The kernel's loop now calls the
rules once a pass (`n1.asm hand`, with no press: kind 0), and the rules run `r_effects` only once the clock has passed
`r_due`, the earliest armed expiry: about four times a second while the later steps' effects (the flights' period of
3 ticks) stay armed, 4 to 5 ms each, so 2 % of the processor. The kernel's `uidirty` is now the level change's alone
(`k_member` asks for its block through `uimask` only), so a pass that changes nothing draws nothing. A party wiped
out ends the game as the PC does, but its message goes to the message window and a key starts the program again from
the saved game (`k_end`, `menu.asm mend`; the PC clears the screen's lower part and returns to DOS). While the
inventory is up, damage refreshes the party's table but not the portrait at once (the PC draws only the portrait
then; the native kernel draws the whole right part or nothing). The program at $E000 has 32 bytes left.

Proofs. Level D probes six more functions, the clock's (`T` records: `gGameTicks` and the whole `gEffects` table
before and after, with the state, rand's state and the text): RunCharEffects, DecayMemberState, AdvanceCharTimers,
DamageCharacter, ApplyStatusEffect and ApplyCharEffect, and every `X` record now carries the clock too. A new scene,
"timed", drinks potions of giant strength, poison, cure poison and extra healing over five minutes of the game's
time. 272 clock records (34 RunCharEffects, 160 DecayMemberState, 29 AdvanceCharTimers, 8 DamageCharacter, 4 ApplyStatusEffect, 37 ApplyCharEffect), and the potions now compared: 251,836 checkpoints in all, none different. The first run found one difference, 16 ticks in the timers of giant strength and cure poison: the PC flashes the member's block (FlashPartyMembers, eight frames of two ticks) before arming them, and its clock runs meanwhile; the rules now call the flash's place (`k_flash`, empty until N5e) and count the clock after it, and the X records carry the ticks after the call, which the host build's flash takes. On the CoCo, the MAME check stops the clock after the first pass (so its screens do not depend on
when they are taken; the model takes the food's first point as the PC's first pass does) and ends with two checks of
the clock: its rate (182 ticks in 10.00 s of the machine's time, the PC's 182.1) and r_ttest (the rules' timers on
four members over 2,000 ticks: giant strength's end, two poisonings with their saving throws, one slowed, a cure,
damage, the food), 83 words the same as the host build's.

To try it: `make n1-play SAVE=build/levd/saves/timed.SAV` (written by `tools/nlevd.py run`): a right click on the
first hand of the first member drinks giant strength (the character information shows strength 22 until it ends, 2.5
to 4 minutes later, "<name> no longer has giant strength."), its second hand a potion of poison ("<name> is
poisoned!", unless the saving throw holds: the name drawn in the poisoned colour, 5 hit points lost every 30 s with
"<name> feels the effects of poison!" and the damage shown for a second); member 1's second hand cures it. The food
bar in the inventory loses a point a minute.

**N5d, done (2026-11-26).** The monsters' turns (`src/rules/monst.c`, bank 4; the level files' records in bank 5,
`src/rules/mlevel.c` and the generated `glevels.c`). The 30 records of the current level are the rules' (`r_mons`, the
PC's `struct Monster` field for field, 840 bytes of their variables); after every change the rules write the view's
copy the kernel draws from (`r_mpost`: L_MONS, the ten bytes a monster N3 drew from), and the kernel's step refuses a
cell that holds one (StepIfOpen's monster count; 18 bytes of the resident program, 14 left). The PC counts a cell's
monsters in its maze (gMaze +4); the rules count the records, and level D checks the two agree on every cell at every
call. Effects 2 to 5 run `UpdateMonsters` (08E6:0CC8) for the four update groups at the periods the level file gives
(LoadLevel's pairs; the odd groups half a period later), effect 15 `RandomiseMonsterOffsets` (1414:0CE7). Transcribed
from `src/E08E6.C`: noticing (`AlertMonsterToParty`, also twice after a step of the party, as `MoveParty` does: the
rules see the kernel's step at the next pass), hunting (`UpdateHuntingMonster`, `StepMonsterToward` with its two
quirks), walking and turning, following a wall (modes 5 and 6 read their turn past `gTurnForMode5To6`, as the PC
does), waiting, the sleeping group (`AlertMode8Monsters` and its two game flags), the quarters of a cell
(`BuildCellPosMask`, `FindFreeCellPos`, `RepickMonsterCellPos`), `InitMonster` (its hit points rolled), and the swing:
`TryMonsterMelee` draws its two attack frames (DrawViewFrame from the rules: `k_view`, the kernel's `draw` through
kserv, 26 frames apart, the PC's 8 ticks of gFrameWaitTicks; the game's clock stopped meanwhile, as the PC's), then
`ResolveMonsterMelee` (the side and half of the party it faces, the first member alive there, an invisible one on a 1d20
under 5, `RollMonsterToHit`, Stoneskin's count, then `ReportLostItem` (0BD2:000E), `DamageCharacter`, poison and
paralysis by the type's flags). `TryMonsterRangedAttack` is whole but for what its actions start: the spells
(`StartCellEffect`, N5f) and the drider's missile (`AddDDEffect`, N5e: its item is freed as when the PC's is refused);
the turn is spent, the delay and the actions counted as on the PC. The saved game's monsters: `tools/nsave.py` puts
the PC save's LEVELS.TMP slot of its level after the state in SAVE.DAT (ST_MONS, 840 bytes; `R_BSS` moved to $C600),
and the rules take them when the save has the level (`gSavedLevels`), as `LoadLevelState` does; a level entered gets its
file's monsters (InitMonster), and one left and entered again too, until N6 keeps the levels' state (the PC restores
it from LEVELS.TMP). The floor's buffer of lists is 1,536 bytes (the most any level needs is 329).

Proofs. Level D probes `UpdateMonsters`, `AlertNearbyMonsters`, `InitMonster` and `RandomiseMonsterOffsets` (`W`
records: the 840 bytes of the records, the maze's walls and gWallTypeFlags, gViewCellIds, the party's cell and facing,
gViewDirty, the state, the clock and the text, before and after; a field the same as the last record's is written
`=`, which keeps the files small). Two scenes: "monsters" (a dozen monster types round the party for a minute: a rust
monster, a spider, a mantis, a skeleton and kobolds hunting from every side, others walking, following each wall,
standing, asleep and waiting: damage, poison, paralysis and lost items among them) and "fresh" (the save with no level
saved, so level 1's monsters come from its file). 6,273 monster records (4,772 updates, 1,311 offsets, 160 alerts,
30 InitMonster), every one the same as the PC's, and none of the PC's maze counts different from the records'; 262,353
checkpoints in all. Not compared: an update of a group with a ranged attacker hunting (none on the sessions' levels).
On the CoCo, the MAME check reads the rules' view records with each shot (the model draws the monsters from them and
checks the party's steps against them) and ends with `r_mtest` (H_RUL 131): on level 1, four monsters put round the
party, 48 updates of the groups and 12 of the offsets, the records and the members' hit points (109 words) the same
as the host build's, and the view after them the same as the model's.

Known departures and limits: a level's monsters are not kept when the party leaves it (N6); the pointer is off the
screen while a member's block is drawn again (about 0.3 s, now that damage redraws blocks often: the kernel hides it
for the whole right part, the PC only where it overlaps); a monster's turn costs 1 to 3 ms, a swing in view about a
second with its two frames (the PC's is as long).

**N5e, the rules done (2026-11-26).** The party's blows (`src/rules/combat.c` and `flight.c`, bank 6: block 3Bh, the
overlay area's first block, which the memory plan kept for cold code, M3; boot1 runs in $39 to $3E, so START.IMG
cannot carry it: the kernel reads it from the card's fifth file, RULES3B.BIN, with the saved game, `menu.asm mlsave`). A hand's item used (UseItemSlot's kinds 1
to 3 now reach `UseItem` 0DE8:0763): a melee blow (`ApplyItemAttack`: the front rank only, CAN'T REACH otherwise,
`FindMeleeTarget`, `RollToHit` with `GetHitTarget`'s swapped rates and the weapon's +N only for types 1 to 3,
`RollAttackDamage`, half against a skeleton from a weapon a cleric may not use, a spell's weapon stopped by magic
resistance, HACK on a wall whose handler is 0FFh: its two sides' bytes raised), a dagger or a dart thrown
(`UseCarriedItem`, the hand refilled from the belt), a bow's arrow or a sling's rock shot (`UseItemByKind`: the hands,
then the quiver); the label on the hand (the damage, MISS, HACK, CAN'T REACH, NO AMMO: lastAction) and its rest (the
timers' kinds 0 to 5, N5c). A monster hit flashes white (`FlashMonsterHit`: the view drawn once with it in colour 15,
a flag in the view's record that the kernel's blitter draws as a flash, 42 bytes of the resident program), dies
(`KillMonster`: its drops copied onto its cell's list, the experience shared, `AddExperience` and `LevelUpSlot` with
`RollHitPoints`, "... has gained a level of experience." in its colour), and a sleeping group wakes. Things in flight
(`gProjectiles`, `r_flights`): `AddDDEffect`, effect 1's `MoveDDEffects` (half a cell every 4 ticks, the walls'
sides by `StepDDEffect`), `TestDDEffect` (a monster at the quarter attacked by the thrower's to-hit, the party's cell
hit by a monster's missile: `RunRecordAttack`), `ClearDDEffect` (the item put down where it stopped), `UpdateDDEffects`
after the monsters' turns and the party's step; the drider's throw. To make room in the resident program, the last of
the kernel's boot (the video mode, the palettes, the vectors, the GIME's interrupts: `rcom.asm r_boot`, a new entry)
and the nibble-swap table and the clearing of the rules' variables (`r_enter`) moved to the rules: 96 bytes free.
The time a blow takes (its flash, the member's block) is counted before its rest starts (`r_now`), as the PC's
clock runs meanwhile.

Not done in N5e: the things in flight are moved, hit and land as on the PC but are not drawn while they fly (the
PC's `DrawSlotProjectiles`: the thrown shapes seen from behind and in front, the item's icon from the side, at
positions of their own); drawn with the spells' missiles (N5f). The walls' handlers and the cells' scripts a flight
raises are N6's; the last monster's death ends the game as a party wiped out does (its winner's panel is N6's).

Proofs. Level D probes `UseItem`, `MoveDDEffects` and `UpdateDDEffects` too (`W` records with the flights, the cells'
item lists and the maze before and after, gCurMember and the clock after the call). A scene, "melee": kobolds and a
leech ahead, a member a point of experience short of a level, a bow with arrows in the quiver, daggers on a belt, a
sling with rocks; each hand used in turn for six rounds: blows, misses, throws, shots, kills, drops, a level gained.
273,284 checkpoints, none different (14,155 of the monsters' and the blows' and flights' records). On the CoCo,
`r_mtest` ends with three blows of member 0 on a kobold ahead and a dagger thrown by member 3, moved six times: the
kobold's hit points and flags, the label, the level and the experience, the dagger's place and the flight's record,
115 words, the same as the host build's.

**N5f, the spells' rules done (2026-11-26).** `src/rules/spells.c` (bank 7, block 3Ch) casts and `spellhit.c` (bank
8, block 3Dh) does what reaches the monsters; both blocks are read from the card after the boot like bank 6 (the
overlay area's second page and the sound page: N8 will need a page again, and the cold code of M3 the overlay
area). `CastSpell` (0EF3:2676: an attack spell ends invisibility, a weapon spell needs a free hand and no spell
weapon already, the slot is spent or the scroll or wand used, "<name> casts <spell>.", a spell on a member asks
which), `CastSpellOnTarget`, `StartItemCast` (scrolls: UseItemSlot's kinds 9 and 10), `UseWandItem` (kind 18, with
value 5's push), every apply handler of the 49 spells (dispatched on its far pointer's offset in 0EF3, kept from
`gSpells`), `ApplyTimedCharEffect`, the remove handlers through `ExpireSpellEffect` (the members' timers' negative
kinds, which N5c skipped), the spells' weapons (`CreateItemType` into the state's `gSpellItemTypes`, which every bank
now reads for the types 33h to 38h, `CreateItemRecord`, `DiscardEquippedItems`), the missiles (`StartCellEffect`:
records in state 2 whose hit is their spell's ddFn, `DamageTargetCell` with its flags, the Hit handlers, Ice Storm's
neighbours, the monsters' disintegrate and death spell, `LaunchMonsterSpell` for the monsters' casts), touches
(`CastMeleeEffect`), Burning Hands and Cone of Cold (deferred hits, `FinishDeferredHits`), Fear, the holds, and
`TurnUndead` on every pass. What the PC draws while a spell works is not drawn yet, but its randomness is spent as
the PC's (a missile's burst: `AnimateParticleBurst`'s three `RandomRange` a particle, 35 or 50 particles by the cell's
row; the cone's 150), and its time counted (`r_now`). Not done: the spell panel, the target's prompt on the
portraits, the camp's memorizing and praying (N5f's interface step), and the drawing of the missiles, bursts and
flashes (with the flights').

Proofs. Level D probes `CastSpell`, `CastSpellOnTarget`, `TurnUndead` and `UseWandItem` (`W` records, now with the
spells' globals before and after and the view's 18 cells: `AnimateEffect` reads three past `IsCellInView`'s 15, the
party's row, so a spell that hits the party's own cell bursts there); the `C` and `U` records carry
`gSpellItemTypes`. Eleven scenes cast every spell with an effect from scrolls in the members' hands (a member's
spells then aimed at member 0's portrait) and every wand, on kobolds and a leech: 337,498 checkpoints, none
different (36 casts, 11 on a target, 3 wands, 57,960 turnings, the missiles in 3,019 flights' moves). The first runs
found four things the native now does as the PC: the spells' names are `gSpells`' own lower-case strings, the
spell-made item types are the state's, a burst spends randomness without being drawn, and a scroll's cast takes the
time its flashes and Burning Hands' wait take. On the CoCo the MAME check boots with the three banks from the card
and passes as before.

**N5f, the spell panel (2026-11-26).** A spell book or a holy symbol used (UseItemSlot's kinds 5 and 6) opens the
spell panel (`src/rules/spellui.c`, bank 2: `OpenSpellPanel`, `SelectSpellLevel`, `HandleSpellList`,
`RedrawPartyPanel`): the rules post its rows (the level, the slot, the six names of `gNameTable` and ABORT SPELL) and
the kernel draws them (`menu.asm spanel`, in the camp's page: the five tabs, their labels, the inner panel, the rows,
on both screens); a click on a tab, a row or ABORT reaches the rules through new node kinds 14 to 17 (the fourteen
nodes list 1a has before list 1b's, and list 5, the target's prompt: the six portraits and ABORT, baked into the
inventory's page as `I_NSP` and `I_N5`; `ptr.asm pdisp` walks them first while the rules' `K_SMODE` says so). A cast
from the panel spends the slot as the PC's; a spell on a member asks for the portrait and `CastSpellOnTarget` takes
the click. Closing the panel puts back the area under it as the play screen has it, read from `START.IMG` on the card
a sector at a time (`menu.asm sclose`: the screens' original pixels are nowhere else in memory), and the compass is
drawn again. Tried in MAME: the panel drawn, the area restored to the pixel (but the pointer). `r_enter` and the party's
check moved from bank 1 (full) to bank 3 (`enter.c`). Not done: the lists 2a and 3a (the panel with the inventory or
the character information up), the camp's memorizing and praying (the fixture's members have no spell memorized, so
nothing can be cast from the panel yet), and the panel's own check in MAME (the model does not draw it).

**N5g, the camp's spells and rest (2026-11-27).** The camp menu's Rest Party, Memorize Spells and Pray for Spells,
and its Exit's "Your party needs to rest to gain spells.", are the rules' now: the kernel's camp loop (`menu.asm`)
calls `r_camp` (`src/rules/camp.c`) through a resident trampoline (`n1.asm mrules`, which maps the camp's page back
after), and the rules run the PC's screens as its loops do, drawing through new services of the camp's page (`mserv`:
BuildMenuButtons for menus 3 to 5, DrawListNode, DrawShadowText and gDrawText with line breaks and a background,
gFillRect, CopyRegion both ways, DrawFramedPanel, the disabled marks, DrawBox, the message window cleared, the input
once a frame). SelectPartyMember (`select.c`) marks the members who cannot be picked and takes a press on a
candidate's block; SpellSlotScreen (`slots.c`, with BuildSpellSlots and SpendSpellSlot on eov1's globals kept in the
PC's order, `r_cs`, and its tables as one) shows the five levels' tabs, the spells the book or the prayer offers with
their copies, "%d of %d Remaining.", the row under the pointer lit, the frame round the member (DrawRowList), and
takes, clears and leaves as the PC's; CampLoop (`rest.c`) rests: the hours, the spells gained and memorized in the
message window, the healers' Cure Light Wounds on the most wounded (after AskYesNo), the poisoned's damage, the
starving's, "Someone is still injured", "Poisoned party members will die!", "You can't rest here, monsters are
near.", "All characters are fully rested." (ShowMessageBox). The camp's start clears each member's last damage and
actions; after a screen every block is drawn again (once) and every member's slots sorted (SortSpellSlots). Room: the
level files' monster records went to the card (`docs/MEMORY.md` section 10).

Proofs. Level D probes SelectPartyMember, SpellSlotScreen, CampLoop and SortSpellSlots as W records with eov1's
globals before and after and the input each read (DispatchKeyWait's answers with the pointer, ReadKey's, each run of
the same counted: the host build's `r_key` and `r_readkey` give them back; a PC loop's pass with no key is the same
pass again, so the CoCo's pass a frame does what the PC's spinning passes do). Five scenes work them (`nlevd.py`
CAMP_SCENES): a mage memorizing at three levels (rows taken, a level full, Clear, an empty level, a press below the
list), both clerics praying, a rest with the healers healing, a poisoned and starving party (both questions answered
yes and no), a paladin too low, a mage without a book, and no mage or cleric able; every record is the PC's (level D in
all: 346,981 checkpoints, none different). In MAME
the camp tour's Rest Party now rests (the model clears the message window, `nui.py camp_rest`); a tour of the new
screens (memorize, Clear, tabs, pray, the needs-rest box, a rest of 16 hours) was looked at by hand: the screens are
the PC's, but the model does not draw them yet, so the check does not cover them (388 snapshots, 198 clicks, all
the model's). A rest takes the CoCo about as long
as its passes' monster updates (two each, as on the PC): 16 hours in 12 seconds. Not done: Scribe Scrolls, Drop
Character, Load, Save and Quit (N7); the keys (N5b7).

**N5h, the effects drawn (2026-11-27).** What the PC draws while a thing flies or a spell works, on the CoCo:

- **Things in flight** (DrawSlotProjectiles, ovl4:19C4). The rules post, for the view about to be drawn, each
  flight's sprite (`src/rules/fly.c r_fpost`: its slot, picture, size, mirror, x and y as the PC's tables give them).
  The kernel's slot pass adds them after each slot's monsters, clipped to the view. That code is about 145 bytes of low RAM
  at $0160 that nothing used (`src/rules/rcom.asm lowc`, copied there at the boot); the resident program only jumps
  to it, at the same bytes' cost. The post is made after the rules' pass and before any view the rules draw, and by
  the kernel's draw when the party turned or moved since (F_CELL, F_DIR).
  - Pictures: THROWN's twelve rows and its three flames became pictures 38 to 50, read into the floor pictures'
    cache like a floor picture the level's pack lacks (the host's rule for the cache, 2026-11-26).
  - When a picture does not fit, the cache is emptied and the floor's and the flights' pictures read again
    (`fx.asm mevict`). This fixed a bug from N5b6: the cache's pointer advanced 2 bytes a sector instead of 512, so a
    second picture overwrote the first.
- **Bursts and the cone** (AnimateEffect's AnimateParticleBurst, CastConeOfCold's AnimateConeOfCold).
  - The rules draw the particles' speeds from the dice as before, now into the rows the drawing reads (OLIST's and
    MAP's low RAM, free until the next view; `src/rules/burst.c`). The cone's RandomByte is its own three-byte
    generator, as on the PC.
  - The kernel draws the passes as the PC's loops do (`src/kern/fx.asm fpart`, assembly: CMOC's version was 6 times
    the PC's time for the cone and did not fit the common bank). The mask is the hidden screen with the view cleared
    and its slots from the burst's row drawn (`rcom.asm k_mask`, through the slot pass's new entry `slotsb`); the
    colours are the level's nearest (L_FXC); the PC's pace is kept; the clock is stopped meanwhile.
- **The flashes and the flames** (FlashPartyMembers, FlashViewDamage, CastBurningHands; `src/rules/flash.c`).
  - The flash frames are interface shapes (U_FLASH, drawn by ushape), and what each pass covers is put back from the
    hidden screen (the two hold the same).
  - The flames are picture 50, drawn by the kernel's sprite routine on the screen on view.

Room. The effects' kernel code is a new page (PHYS_FX, $2F, the interface's last shape page: `fx.asm` at $4900 to
$4FFF, 2 bytes free), and the card's readers moved there from the camp's page (525 bytes free now). Its variables
are low RAM the view's map leaves ($0F84 to $0FD2). The rules: the common bank 561 bytes free, bank 3 156, bank 5 61
(SelectPartyMember moved there from bank 8, which took flash.c: 814 free).

Proofs.

- **Against the PC** (`tools/nfx.py shots`, `flights`). The host port's playtests, with a shot every 50 ms after a throw
  or a cast and the game's memory beside each (`port/live.c`, TC_PLAY_DUMP). The scenes are level D's melee and spell
  scenes, the same with no monster (the missiles fly on), and the party stepping aside and turning (the side views,
  floor pictures flipped).
  - 403 shots whose view is drawn from the state they show have things in flight in view.
  - The model of DrawSlotProjectiles (`tools/nslots.py flight_draws`) gives every one of their 11,841 pixels.
  - Where no monster is about (368 shots), the whole view is the model's too.
- **On the CoCo** (`scripts/n1.sh check`, the harness's tests 132 to 134):
  - six sets of ten flights over the view;
  - six bursts (every row, each colour table) and three moments of the cone, each stopped after a pass, the model
    replaying the particles from the rows logged before the first;
  - the party's and a member's flash, two passes of the view's, and the flames.

  The models are `tools/nfx.py`'s and `nbake.py native_gime`'s, the flights' post logged beside each shot. All 409
  shots and 198 clicks are the model's (20 flight sprites in the FLY shots), and the dice's, the clock's and the
  monsters' checks are the host build's.

  The check found four faults, all fixed:
  - the cache's pointer (N5b6's);
  - the low code's loop counter, overwritten by the draw;
  - the post taking the view's cells from the kernel's last draw: it now works them out from the party's cell and
    facing (ds:199D), as a rule that turns or moves the party and then draws (N6) needs;
  - the harness reading the maze while the interface's page was mapped over it.
- **Level D**: 346,981 checkpoints, none different (the dice are spent as before).

Not done:

- The bursts and the flashes are checked against the native model only; the model and the code follow the decomp's
  routines line by line, but no PC shot was compared, since the PC's own particle state lives in a far buffer the
  tool does not yet read.
- On levels 2, 7, 8 and 11 THROWN's rows are 1 KB each, so all twelve cannot be in the 8 KB cache together; a view
  needing more than the cache holds still drops some.
- A burst's time on the CoCo is not measured yet.

**Lists 2a and 3a (2026-11-27).** The spell panel with the inventory or the character information up. The PC's
lists (BuildList2 and BuildList3 with gFlag set: gTable2a ds:52DA, gTable3a ds:528E):

- **2a** is the inventory's list 2b with the panel's nodes after its first, less the panel's two key nodes. For
  every press that is what the CoCo already walks: the panel's fourteen (`I_NSP`) before list 2b. The two key nodes
  have no size, so no press reaches them, and no node of the panel meets one of 2b's (or 1b's: list 1a the same).
  `tools/nui.py check_lists` proves both at every bake.
- **3a** is list 3b without its own spell menu's twelve nodes and its eat box, and without the panel's. While the
  panel is up, the information screen's spell nodes and eat box answer nothing, and the panel itself takes no press
  until the screen is left.
  - The CoCo keeps list 3b with those thirteen last (`nui.py info_nodes_coco`, proven to change no press: no box of
    theirs meets another), so list 3a is its first 19.
  - `src/kern/ptr.asm` walks that, and not the panel's nodes, when the rules' K_SMODE is 1 and the information is
    up.

Found on the way: K_SMODE ($1EFD) was never cleared at the boot (RAM above $0100 keeps what Disk BASIC left), so
the CoCo could start as if a panel were up; `r_boot` clears it now.

Proof: the MAME check's new clicks (lua/n1.lua N1_SPELLS: a click made with K_SMODE set, the model told so),
against the model (`nui.screen_nodes` with the panel up):

- the information opened from member 0's face;
- with the panel up, its eat box and its first tab called nothing, and its corner went back to the inventory;
- the inventory's eat box was taken as list 2a's;
- then the portrait closed the inventory.

All 416 shots and 205 clicks (the seven new ones among them) are the model's, and the rules' checks the host build's.

Not done: the keys (N5b7), which list 2a's two key nodes are for.

**N5b7a, the keys through the nodes (2026-11-27).** The PC offers a key to the screen's list as it offers a press
(DispatchNodeEvent's key path): a node whose key word +06 is the key takes it as the left button's press, +08 as the
right's. The callbacks act differently for a key (gMatchedNodeKey): OpenInventory opens the selected member's
inventory, and SelectPrevMember and SelectNextMember pick members 0 to 5 by F1 to F6 directly; the second checks
that the member is there, the first does not (QUIRK 0ACD:008C).

- **On the CoCo:**
  - The pointer's frame with no press ends in a resident stub (`n1.asm kkey`, out while the camp's loop runs). That
    calls `inv.asm pkey`, in the inventory's page, which reads the keyboard's matrix.
  - A key newly down is turned into the PC's key number (the AT keyboard's: `tools/nui.py KEY_MAP` as `I_KMAP`)
    and left for the rules (`K_KEY`).
  - The rules walk the keyed nodes of the list the screen has, as the pointer code walks it for a press: list 5
    alone; the panel's, then 1b, 2b or 3b; list 3a's 19. They do the callbacks as a key reaches them, on the kernel's
    state where they are the kernel's (`src/rules/keys.c`, bank 8; the tables `gkeys.c`, the common bank,
    `tools/nrules.py gkeys`).
- **The keys:** letters, digits, ENTER, BREAK (Esc) and the punctuation as the PC's. SHIFT adds the PC's 100h. The
  CoCo has no F3 to F6, so ALT with 1 to 6 stands for F1 to F6: members, targets, the inventory's members.
- **Kept the kernel's:**
  - the arrows, and F1 and F2 for turning, as before;
  - SPACE for the door ahead, except with the spell panel up, where it goes to the panel's node;
  - N and P for the levels, until the stairs (N6). So the PC's P, the character information's key, waits for them.

Proof (`lua/n1.lua N1_KEYPRESS`: CoCo keys pressed with SHIFT and ALT, logged as clicks are; the model
`nui.dispatch_key`). In turn:

- I opened the selected member's inventory;
- ALT+3 and ALT+2 picked members 2 and 1;
- ALT+6 was refused (no member 5);
- BREAK closed the inventory;
- ALT+1 selected member 0;
- SHIFT+ALT+1 reached the swap (a later step's);
- Q and 1 reached nothing;
- C opened the camp, then a click left it.

All 427 shots and 216 presses are the model's.

**N5b7b, the camp's keys (2026-11-27).** RunCampMenu takes a key after DispatchKeyWait (ovl1:1ACD): a button of the
menu up whose key word is the key is flashed and acts; Esc (6Eh) is the Exit, which from a menu other than the Camp's
brings the Camp's back (with the rules' box first while the party needs rest); ENTER, SPACE and the keypad's 5 press
the button lit; the keypad's 8 and 2 move the lit one to the previous or the next selectable button, wrapping, when
one is lit. The pointer's hover waits until the pointer moves after a key, as the PC's loop passes on a mouse's
event only.

- **On the CoCo:** `kkey` now also runs in the camp's loop: it maps the inventory's page for `pkey` and the camp's
  back after. With the camp up, the kernel's own keys (the arrows) are the camp's too: UP and DOWN for the keypad's 8
  and 2, BREAK for Esc. The camp's loop (`menu.asm mpass`) takes `K_KEY` and `mkey` matches it against `M_KEYS`
  (each button's key word's low byte, baked by `tools/nui.py menu_bake` between the buttons' records and the
  strings).
- **The rules' screens:** `campc.c r_key` (DispatchKeyWait on menus 3 to 5) gives a key that a button of the menu
  has as 8000h and its node, any other as itself; `r_readkey` takes a key as a press. These are not yet driven by
  the MAME check (its keys stop at the camp's own menus).
- **Bugs found:** the key was lost in `mpass` (saving the pointer's place overwrote B); `M_KEYS` pushed the strings
  34 bytes along while their references assumed them after the buttons' records (now checked by `menu_bake`).

Proof (`N1_KEYPRESS`, the model `nui.camp_pass(key=)`, then a plain pass as after a click): in the camp DOWN, DOWN,
UP moved the lit button; G opened Game Options; DOWN; BREAK brought the Camp menu back; BREAK left the camp. All 433
shots and 222 presses are the model's.

Deferred (the host, 2026-11-27; done 2026-12-03 as N9b, section 4.12): N5b7c, the mouse off (gMouseDisabled: "Mouse is ON", the item cursor, HandleMapKey's
keys), about 1 KB of interface code with no page free for it (docs/MEMORY.md). The CoCo's pointer is always there
and every screen takes the keys; N5b7c waits for M3's overlay (rarely run code read from the card), built when N6 or
a later step first runs out of room. N5 is otherwise done; N6 is next.

### 4.6 The level scripts (N6)

The PC's levels are driven by scripts: Westwood's bytecode in each level's INF file, 26 opcodes run by
`RunCellScript` (122E:1DA8, src/E122E.C; whitepaper 5.5). A cell's script runs when the party steps on or off it,
an item is put down or picked up there, a thing in flight enters it, its wall is clicked or SPACE is pressed at it,
or (cell 0) the level's timer fires. The scripts open doors, change walls, show text, set the level's and the game's
flags, spawn monsters, launch spells and items, move the party, give experience and change the level. The steps:

| Step | What |
|---|---|
| N6a | the interpreter and its opcodes as native rules (`src/rules/script.c`): `RunCellScript`, `EvaluateScriptExpr`, `MoveParty`, the doors (`OpenDoor`, `CloseDoor`, `ToggleDoor` and effect 12's `StepDoor`), `TickLevelScriptTimer`; proven on the host build (level D) |
| N6b | the scripts on the CoCo: a page for them (the decorations and doors drawn mirrored), the INFs on the card, the trigger tables at a level's entry, the scripts run from the kernel's steps, the floor and the flights, the door's effect and the level's timer; proven against the host build on all twelve levels (done 2026-11-28) |
| N6c | the level change (LOAD LEVEL, ECh: `ResetLevel`, `SaveLevelState`, `LoadLevel`), each level's state kept (the PC's `LEVELS.TMP`: the walls and the monsters, on the card), the stairs (done 2026-11-28; N and P stay, the harness's) |
| N6d | the wall handlers (`DispatchWallHandler` 122E:0896: the door buttons, the levers, the niches, forcing a door, SPACE), the text's colour codes (6 and 2) (done 2026-11-28, with M3's first overlay) |

**N6a, the interpreter (2026-11-27).** `src/rules/script.c` follows src/E122E.C handler by handler, on the level's
INF (`r_inf`). A cell's trigger is found by searching the INF's trigger table, as `LoadLevel` builds the maze's bytes
+4 and +7 from it (the masks of the cell's entries ORed, the last entry's offset). The expression stack, the call
stack and the scripts' globals are the PC's, stale entries included. Two quirks of the game's own:

- level 3's script at 03B6h sets a flag of monster record 30, one past the table; on the PC that writes into the
  item table after it (item 0's flags cleared, a bit set in item 1's), and the native rules do the same;
- the single-member DAMAGE takes the dice count, not the roll (QUIRK 122E:12CE, whitepaper 5.5.3).

LOAD LEVEL (N6b) and the event panels (E6h, `CharOverlay`, N7) stop a script on the host build and its record is
left out (counted as skipped); PLAY SOUND and the door's steps are silent until N8, but they mark the clock (`r_now`),
as the PC's clock runs while its sound driver plays.

Proof (level D, `tools/nlevd.py`). The probe records `RunCellScript`, `MoveParty`, `TickLevelScriptTimer` and
`StepDoor` as W records with the scripts' globals before and after, and each level's INF (`I` records). The goldens
and playtests reach few scripts (the start of level 1), so a new scene, "triggers", has the probed port run every
level's every trigger twice in each mode its mask allows and in 40h (the party put on the cell for 1 and 2, kept
alive), then cell 0's script and the level's timer; `CharOverlay` does nothing meanwhile. Every opcode the INFs use ran
(HEAL and IDENTIFY appear in none). Not reached in an expression: the dice (DBh), a member's class (DCh), an item in
a cell (F2h), `>=` and `<=` (they sit behind conditions the fixture's party and the harness do not meet; N6c's CoCo
check is to reach them). Result: 509,059 checkpoints, none different from the host build, 150,617 of them the
scripts' (6,280 from the scene).

**N6b, the scripts on the CoCo (2026-11-28).** the host's choice (2026-11-27): find the page by drawing decorations and
doors mirrored, and keep the INFs on the card (`docs/MEMORY.md` section 12). What changed:

- Memory. A mirrored decoration or door is its unmirrored sprite drawn mirrored (`tools/nbake.py decor_cmd`, the
  kernel's `spr` as for monsters since M2); the model flips the dither's columns there (`tools/nslots.py DECOR_MIRROR`).
  Levels 3 and 6 go from 27 pages of blocks and sprites to 26, so physical $1A is the rules' bank 9, the scripts.
  All 49,152 views of the twelve levels equal the model; the model without the flip is caught (313 views of level 1).
- The INFs on the card: `LEVMON.BIN` carries each level's INF after the monsters, 18 sectors of 436 bytes a level
  (`tools/nrules.py levmon`), read through `k_mread` a sector at a time (`script.c ib`, the buffer shared with the
  monsters' read); the trigger table (up to 522 bytes) and the timer are read at the level's entry (`r_script_level`).
- Where scripts run: the kernel's step now runs the rules' pass before it draws (`n1.asm`: `inc K_VDIRTY`, `hand`),
  so MoveParty's scripts change the maze before the one view is drawn, as on the PC (before, a scripted step drew
  twice and a key pressed meanwhile was lost); ClickFloorItem (8, 4), ClearDDEffect (4) and MoveDDEffects (10h) run
  their cells' scripts; effect 12 is StepDoor; TickLevelScriptTimer runs on every pass, after the effects. A place the
  harness sets (`H_PLACE`, $10FC) is taken without MoveParty.
- The interpreter reads its operands through a cursor (`nb`, `nw`; each RunCellScript keeps its caller's place),
  which saved 1 KB of 6809 code; bank 9 has 992 bytes free with the check in it.

Proof. Level D: the probe now records the level's INF and the scripts' globals for every record, so the floor's and
the flights' rules run their scripts on the host build too; 509,141 checkpoints, none different (the text colours,
which the PC's message code changes while it runs, left out of the records the scripts do not make). On the CoCo,
`scripts/n1.sh check` runs a second MAME session from the boot (`lua/n1.lua N1_STEST`, `r_stest`, H_RUL 135): on each
level the INF read from the card, its timer and trigger table, then every trigger twice in each mode as level D's
scene, cell 0 and the timer; sums of the maze, monsters, items, flags, members, lists, flights and the scripts'
globals against the host build's run of the same (`tools/nrules.py stest`): 3,209 scripts run, all twelve levels the
same. The first session's 433 screens equal the baker's but one: level 9's step onto cell 445 springs the thieves'
hall trap, whose dart the model does not draw (`tools/n1check.py SCRIPT_DRAWN`, reported apart).

**N6c, the level change (2026-11-28).** LOAD LEVEL (ECh) is LoadLevelOp (122E:1AAB) in `script.c`, in the PC's order:
the inventory or the spell panel put away, the party's cell and facing set, ResetLevel (the monsters' swings stopped,
things in flight dropped where they are, a moving door stepped to its end), SaveLevelState, then LoadLevel, MoveParty
to the cell on the new level, and the script ended. The level is loaded inside the rules' call, so the rest of the
MoveParty that ran the stairs' script runs on the new level, as on the PC:

- LEVELS.TMP is the card's ninth file: twelve slots of ten sectors, the maze (4,096 bytes, as L_MAZE has it) and the
  monsters (840 bytes, as r_mons). `tools/nsave.py levels` writes it from the saved game (each saved level's walls
  unpacked from the PC's LCW). Three new ops of the camp page's service (`src/kern/menu.asm mlvl`, through `k_camp`,
  so no new far entry): 20 a level's state written, 21 read back, 22 a level's pack loaded (`n1.asm loadlvl` through
  slot 3, which the rules' map puts back after; `uilevel`, the palette and the party's blocks to draw).
- `r_level` moved to bank 9: a level gSavedLevels has gets its walls and monsters from LEVELS.TMP (LoadMaze's
  LoadLevelState), else its file's; the boot now does the same for the save's level (SAVE.DAT's ST_MONS no longer read).
- CallOverlayOp's panel 10 is FindWordPanel (ovl2:09ED), the manual's word, asked on level 1's stairs the first time
  down: not asked on the CoCo, but its die is drawn (RollDice(1, 30, -1)) so the dice stay as the PC's after a right
  answer. The other panels (E6h) are still N7's.
- N and P stay, as the harness's teleports: they save nothing, and a saved level they enter comes back from LEVELS.TMP.

Proof. Level D: the probe now records the slots the PC reads (L records, the host build keeps them), the state it
saves (V, put before the record of every recorded call open then, as each replays the save) and the clock as LoadLevel
starts (Y, its timer's deadline and the monster groups' expiries); the host build's saves are checked against V. The
triggers scene now goes down and up the stairs: 155 LOAD LEVELs and 358 slot reads in the records, and 509,317
checkpoints, none different. On the CoCo, `r_stest` ends each level with LoadLevelOp's trip to the next level and back
(the state written, the pack loaded, the state read back): all twelve levels the same as the host build. The main
session's last block takes level 1's stairs down and level 2's back up (`lua/n1.lua N1_STAIRS`, `tools/n1check.py
STAIRS`): each place the stairs' rule, each view the model's.

**N6d, the walls' handlers (2026-11-28).** `src/rules/wall.c` (bank 10) is DispatchWallHandler and its handlers: the door
button (DoorButtonAction: ToggleDoor), the wall's script (WallScriptAction), the lever up and down (WallTypeUpAction,
WallTypeDownAction: the wall type stepped, the script run), forcing a door (ForceDoorAction: the strongest member, 1d20
against gForceDoorRoll), the door no one can pry open (UnpryableDoorAction) and the niche (WallNicheAction: its items
taken and put). They are reached three ways, as on the PC: a press on the view (ClickWallAhead, trigger 40h: the view's
node is kind 18, so the kernel's walk stops there and the rules go on to the floor's nodes when the answer is 0); SPACE
(ActivateWallAhead, trigger FFh: the PC's key for it works with the mouse off, the CoCo's SPACE always; the kernel's
own door stepping of N2d is gone); a thing in flight that a wall stops (StepDDEffect, triggers 10h and 1).

- The handlers' data per level, baked after its INF on the card (`tools/nrules.py walltab`, INF_SECTORS 20): the level's
  gWallHandlerIndex (the game's table, then its DefineWallType records) and the rectangles the click is tested in: the
  door buttons (gDoorButtons by gDoorButtonIndex, levels 4 to 6 shifted by the door's step) and the decorations'
  (IsWallDecorClicked reads its records one byte into gWallRecs' copies: each record's second cell, at its second
  place). QUIRK 122E:0055: a wall type with no decoration still tests record -1, the bytes before it: shape 0 at (0, 0)
  on every level (measured in level D's scene), a null shape on levels 7 to 9.
- The press is gClickX, gClickY, the pointer gDrawnX, gDrawnY (IsMouseInRect's): both the pointer at the press on the
  CoCo.
- The text's colour codes 6 and 2 (ShowText's) were already the CoCo's text code's and the model's (`text.asm`,
  `nui.py`).

Room (M3's first overlay). The handlers needed 1.2 KB of code and the common bank 8 bytes for each far entry; no bank had
them. The camp's code (bank 5: SpellSlotScreen, CampLoop, SelectPartyMember, 7.6 KB, run only in the camp) is now read
from the card (RULES3E.BIN) into the floor pictures' cache, $3E, as the camp opens (`menu.asm movl`, op 23 of
`k_camp`); the cache's pictures are given back to their blobs as `mevict` does and read again after the camp. Its page,
$27, is bank 10: the bursts (out of the common bank, which now has 1.5 KB free), the handlers, and the scripts' check
(out of bank 9, which now has 1.1 KB free).

Proof. Level D records DispatchWallHandler (H records: the cell, the side, the press, the pointer, the answer) and
every sound with the clock after it (Z records: the clock runs while the PC's driver plays, so the rules' sounds take
the clock at their place, `r_sound_now`). A new scene, "walls", presses every level's every wall that has a handler at
each of its baked rectangles and beside them, and uses ActivateWallAhead there (the view's cell ahead set as its drawing
would): 4,887 calls, every handler with presses that hit and miss, 528,476 checkpoints, none different. On the CoCo the
main session's last block presses SPACE and then the button of a door on level 1, the clock run between them
(`N1_WALLS`, WALL shots): the door the model's each time; the doors block's two SPACE shots of N2d went with the
kernel's stepping. 432 screens the model's but level 9's dart; the monsters' check now meets the handlers too (a
missile a wall stops), the host build given the level's tables for it.

### 4.7 Camp, saves and character creation (N7)

What is left of the PC's cold code: the camp's other buttons (overlay 1), the event panels the scripts open (overlay
5), the title's menu and character creation (overlays 0 and 2). The exit test is the milestone's: a save from the PC
loads and plays the same. The steps:

| Step | What |
|---|---|
| N7a | the camp's Game Options: Save Game and Load Game (SaveGame ovl3:1368, LoadGame ovl3:15B9: the CoCo's own save on the card, the state and the twelve levels' slots), Drop Character (DropCharacter ovl1:0000), Quit Game (ShutdownGame: the CoCo started again) (done 2026-11-28) |
| N7b | Scribe Scrolls (ovl1:1691) (done 2026-11-28) |
| N7c0 | room: the harness's checks to a card overlay, bank 11 (done 2026-11-29) |
| N7c | the event panels (CallOverlayOp's overlay 5, `CharOverlay` modes 0 to 7: the members who join, the resurrection, the choices), with the portraits read from the card |
| N7c1 | the panels' rules (modes 0 to 7: CharOverlay's dispatch, the eight panels, SelectMenu, MessagePanel, DrawText in text window 9 with its paging, AddPartyMember's record from the pool, QueueItem, the heal and the resurrection) in an overlay bank read into $3E as the panel opens, TEXT.DAT and the pool's records on the card; the frame, the text and the menus drawn on the CoCo, not yet the NPC's picture nor a new member's face; mode 8 (the portals' animation) runs its random draws without drawing, so the portals' scripts go on (done 2026-11-29) |
| N7c2 | the NPC pictures (OUTTAKE's cells over the view: DrawCharPortrait), baked in each level's colours and read from the card (done 2026-11-29) |
| N7c3 | the faces from the card: a member who joins (OUTTAKE's row A0h), and the PLAYFLD picture under an emptied block (Drop Character, ChooseChar) (done 2026-11-29) |
| N7c4a | the portals' animation (mode 8, TileAnimation) (done 2026-11-29) |
| N7c4b | the ending (mode 9: EndingAnimation, WinnerPanel, the machine started again) (done 2026-11-29) |
| N7d | the start: the title's menu (LoadGamePanel ovl2:0846: the saved game or a new party) and character creation (overlay 0: CreateCharacter, the race, class, alignment, abilities, portrait and name) |
| N7e | the exit test: a PC save loads and plays the same, and the CoCo's save goes back to the PC's format (`tools/nsave.py export`) and loads in the PC's game (done 2026-11-30) |

**N7a, the plan.** The PC keeps one saved game, EOBDATA.SAV: the state's blocks and LEVELS.TMP's image. The CoCo
keeps it as two card files: SAVE.DAT (the state, as the boot reads it: 19 sectors from ST_BASE) and SAVELV.DAT (the
twelve levels' slots, LEVELS.TMP's layout: the game's working copy is LEVELS.TMP, the saved one SAVELV.DAT). Save:
ResetLevel, the level's state into its slot (k_lstate 20) and its bit in gSavedLevels, the timers aged
(AgeCharTimers), the state written, the timers back (AdvanceCharTimers, the effects rearmed), LEVELS.TMP copied to
SAVELV.DAT. Load, in the PC's order: ResetLevel, the state read (the members' picture pointers kept), the timers from
the clock, SAVELV.DAT copied to LEVELS.TMP, the options taken, the level loaded (its pack, its slot), the kernel's
tables, the carried item; the camp left. The boot copies SAVELV.DAT to LEVELS.TMP too, as the PC's load from the title
writes LEVELS.TMP, so a game played and not saved starts again from its save. The code: `src/rules/save.c`, bank 10,
calling the card driver (`ide.asm card_read`, `card_write`) through the kernel's sector buffer (BUF, $0400, free while
the camp is up). Drop Character: RemovePartyMember, the reserve's record into the place, the box painted, the first
member selected, the portraits followed by their index (the party table's portrait slot found by portraitIndex, not
the slot). Quit: the yes/no box, then the machine started again (Disk BASIC's cold start, from code below $8000, which
the ROM does not cover). Proof: level D records SaveGame, LoadGame and DropCharacter in a scene of their own; MAME saves
in the camp, changes the game, loads, and compares.

**N7a, done (2026-11-28).** As planned, with these findings:

- The PC's clock runs while its files are read and written, so its AgeCharTimers and AdvanceCharTimers see a clock a
  tick or two past the call's start. The rules take the clock there (`r_disk_now`: on the CoCo `r_now`, the frames
  counted so far; on the host build the PC's, from level D's G records), as N6d did for the sounds.
- A load leaves gViewDirty set (the view drawn again).
- The title's load (LoadGamePanel, gGameLoadState FFh) loads no level: `r_load_game(1)` stops after the levels' copy,
  for N7d. Every run's start makes one, so level D now checks it on every golden and playtest.
- The party table's portrait slot is found by the member's portraitIndex among the interface's baked portraits
  (`g_ports`, the fixture's party), so a member dropped or a game loaded keeps its face; the model (`nui.py
  member_record`) does the same, and the harness's own fix for members 4 and 5 (copies of member 3) is gone.
- The camp's code page moved down to $5320 (the data ended at $522B): 224 bytes more, 191 free after the Game Options.
- The camp tour no longer presses Quit Game (only hovers): its box is the saves block's.
- Not done: the emptied block's picture after a drop (PLAYFLD under it, which the PC reloads): the CoCo's party has four
  members until N7c's members join, so Drop Character answers "You cannot have less than four characters." until then.

Proof, level D. The probe records SaveGame (J), LoadGame (L) and DropCharacter (X) as W records, with the saved game
as the port finds it (F records, EOBDATA.SAV whole) and the clock at the timers (G records). The host build has a card
of its own (SAVE.DAT, LEVELS.TMP, SAVELV.DAT by sector); a J's SAVE.DAT must equal the F's blocks and its SAVELV.DAT
each saved level the F's LCW unpacked; an L loads the host's card from the F. A V record made outside every recorded
call (the scene's own level change) is written as an L, so the host's LEVELS.TMP follows. The new scene, "saves":
timers ahead, due and at 1, SaveGame; to level 3, a member wounded, SaveGame, LoadGame; a party of six, DropCharacter
of a front member with items, of the reserve with items, of none and of an empty slot; SaveGame, LoadGame. In all, 4
saves, 52 loads (50 of them the title's), 4 drops: 538,404 checkpoints, none different.

Proof, MAME. The main session's last block (`lua/n1.lua N1_SAVES`, stick readings from `tools/n1check.py saves`): Save
Game, Yes, out of the camp (SAVED, and the state's digest: `save.c r_gtest`, H_RUL 136); a turn, a step, the next
level (MOVED); Load Game, Yes (LOADED: the saved place on level 1, the view the model's; the digest again); Quit Game,
No (QUITNO). The card is read back after the session (`chdman extracthd`, `card.py extract`) and `tools/nrules.py
saves` checks the two digests the same and the card's SAVE.DAT and SAVELV.DAT holding that state (LEVELS.TMP the saved
levels again). The second session ends with Quit Game, Yes: Disk BASIC's OK on its 32-column screen. 441 screens the
model's (four boxes shot and looked at, not modelled; level 9's dart apart); the rules', clock's, monsters' and
scripts' checks the host build's. Yes to the view after a load: 3.7 s; Save Game's box 6.9 s after Yes (the card's
writes, and the box's own wait).

**N7b, Scribe Scrolls (2026-11-28).** `src/rules/scribe.c` (bank 10) is ScribeScrolls: the party's scrolls (item type
22h) found, the mage picked (SelectPartyMember 31h), the candidates listed on menu 6, one lit, a press or a confirm key
scribing it (the spell's bit in the book, the scroll gone, its record freed, the owner's block drawn again). What it
needed and what it found:

- Menu 6 (its Exit, button 34, and the list's area, 35) baked into the camp's page (`nui.py menu_bake` through menu 6,
  36 buttons; the code at $5340 for the 37 bytes) and in the rules' button tables (`g_bx` and the others, 19 entries).
- The names are gMageSpellNames' 26 and, for a scroll of spell 26 to 32, the 7 after them in gClericSpellNames (QUIRK
  ovl1:1691: the PC indexes past the table); `gwall.c g_mnames`.
- QUIRK ovl1:1691: the search for candidates stops at the sixth, so a scroll past it of a spell the book has is not
  struck off and comes into the list as others are scribed (level D's scene reaches it).
- A fault of N7a's, found here: the camp's messages are generated only for the numbers in `tools/nrules.py CAMP_MSGS`,
  and N7a's (the save, load, drop and quit questions and boxes) were not there, so those boxes showed no text. The host
  build draws nothing, so level D could not see it, and the MAME boxes are not modelled. Now `nrules.py gdata` reads
  the rules' C for the numbers passed to r_box, r_ask, r_select_member, r_build and r_msg_text and stops the build when
  one is missing. The spell panel's code (`spellui.c`) moved to bank 9 for the room.

Proof. Level D: the probe records ScribeScrolls (V, a camp record with its input); the camp records now nest (each has
the input its own call read, SelectPartyMember's inside ScribeScrolls'). A new camp scene, "camp-scribe": nine scrolls
in members 0's and 1's places (six candidates, a known spell's after them, spell 27, one more), member 3's list (rows
pressed, a press below them), member 2's, member 3's again, "none this Mage needs", member 2 scribing the last, "no
scrolls": 6 ScribeScrolls, 541,073 checkpoints, none different. MAME (`lua/n1.lua N1_SCRIBE`): member 0's two hands
made scrolls of Armor and Burning Hands (H_RUL 137), Scribe Scrolls for member 3, both rows pressed: its book from 26Ch
to 26Fh, the hands empty (H_RUL 138, `nrules.py scribe`); the list's screens looked at (Armor lit, then Burning Hands
alone), as were the Game Options' boxes, now with their texts.

**N7c0, room for the harness's checks (2026-11-29).** After N7b bank 10 had 73 bytes free, bank 4 122 and bank 3 254.
The harness's checks (the code the game never runs) moved to bank 11, `src/rules/tests.c` and `stest.c`: the dice's
(`r_selftest`, from the common bank), the party's and the clock's (`r_ptest`, `r_ttest`, bank 3), the monsters'
(`r_mtest`, bank 4), the save's and the scripts' (`r_gtest`, `r_stest`, bank 10) and H_RUL 137 and 138 (the common
bank), with their dispatch (`r_htest`). Bank 11 is the card's twelfth file, TESTS.BIN, read into $3E as the camp's
bank 5 is (`menu.asm movl`, k_camp op 24: the cache's pictures given back, F_EVICT set) by `kern.c r_test` before each
check. The harness asks for a check only from the kernel's main loop (`n1.asm rtest`), never while the camp's code is
in $3E. What it found:

- The checks that draw the view (`r_ftest`, `r_btest`, `r_xtest`) stay in their banks: the view's draw reads pictures
  into $3E.
- So does a post of the floor's lists (`fx.asm mitems`, from `floor.c r_post`): the monsters' check (a kobold killed)
  hung when the kernel read its pictures over the running check. While a check runs, `r_post` only notes that a post is
  due (`r_tpost`), and `r_test` posts after it.
- Nothing tells that bank 11 is still in $3E: an empty cache (fx.asm c_ptr 0) is not enough, since a level change
  empties it without the page changing (the scripts' check on levels 10 to 12 ran from level 9's pictures). So the bank
  is read for each check: 16 sectors, about 30 checks a session.
- The monsters' check names gNearPosPair's first quarters itself (bank 4's `g_mpos` is not this bank's to read);
  `clock.c soonest` is exported as `r_soonest`.

Room after it: the common bank 1,580 bytes, bank 3 1,418, bank 4 1,736, bank 10 1,530; bank 11 has 3,484. Proof: level
D 541,065 checkpoints, none different (the door-lever playtest's own run 4 monster turns shorter than N7b's); MAME 447
screens the model's, the dice, party, clock, monsters, save, scribe and the twelve levels' scripts checks the host
build's, Quit to Disk BASIC's OK.

**N7c, the plan (2026-11-29).** The scripts open overlay 5's panels (CallOverlayOp, E6h; `src/EOV5.C CharOverlay`):
modes 0 to 7 on levels 4 (0, the injured dwarf), 5 (1, Armun's clan; 2, the cleric), 6 (6, the quit panel), 7 (3,
the drow patrol), 10 (4, Shindia; 7, Prince Keirgar) and 12 (5, surrender); mode 8, the portals' animation, on nine
levels; 9, the ending, on level 12; 10, the manual's word, on 1 and 6 (not asked since N6c). Until N7c a panel stops
its script (`script.c r_sfar`), so a portal's script never moves the party. A panel draws the NPC over the view
(OUTTAKE's cells, region 5), a panel across the screen's foot ((0, 79h) to (13Fh, C8h), over the message window and
the arrows), TEXT.DAT's story texts (51 of them, 16 KB, up to 1,813 bytes) in text window 9 in the 6 by 6 font, paged by
MessagePanel's "MORE" box (gScrollHook), and SelectMenu's rows of one, two or three columns; after it the PC loads
PLAYFLD and INVENT again and redraws the members.

- The code: an overlay bank (bank 12, the card's thirteenth file), read into $3E as a panel opens (k_camp op 25), as
  the camp's is; the floor's post waits while it runs (N7c0's `r_tovl`), since the cache's pictures would be read over it.
- The texts: TEXT.DAT on the card, read through a cursor a sector at a time (as the scripts read their INF), so
  DrawText takes a text byte by byte as the PC's does; the pool's nine records (2,187 bytes) on the card too, a
  member's copied into its place as it joins.
- The drawing: through the camp's page (`menu.asm mserv`): the filled panels (DrawFilledPanel), the 6 by 6 font's
  text (a new op), the fills; the screen's foot drawn again after the panel from START.IMG's screens on the card, then
  the compass and the members.
- Proof: level D records CharOverlay (P records) with the input it read (WaitKeyEvent's keys, the pointer and the
  press), the state after it and its random draws; a "panels" scene runs each mode on its level with each choice
  (the game flags set as the story would), and mode 8. MAME opens each panel from its script and looks at its screens.

**N7c1, done (2026-11-29).** `src/rules/panels.c` (bank 12, 6.8 KB, the card's thirteenth file PANELS.BIN; `gpanel.c`'s
menus, rows and strings from EOB.EXE's data) is CharOverlay for modes 0 to 7 with its eight panels, SelectMenu,
MessagePanel, PrintTableString, AddCharPanel, ChooseChar, AddPartyMember, QueueItem, BuildDeathList, HealLoop and
ResurrectPicker, and RemoveCarriedItems (0D1C:01CA); DrawText and DrawTextLine for text window 9 (its cursor and colour
kept between panels, as SetTextWindow keeps them). PANELS.DAT, the card's fourteenth file, holds TEXT.DAT and the pool's
nine records, read through the kernel's sector buffer. The camp's page draws them: ops 11 (DrawFilledPanel) and 12 (the
6 by 6 font's text), 25 (bank 12 into $3E); 56 bytes left there. After a panel the screen's foot is copied back from the
hidden screen, the message window emptied, the blocks drawn again and the view. CallOverlayOp (script.c): 0 to 7 the
panel, 8 the portals' animation's 248 random draws (ShuffleGrid's), 9 still stops the script (N7c4). What it found:

- A fault of the decomp's port: overlay 5 sets gScrollHook to MessagePanel through the stub as the overlay's code has it,
  02D0:00AC (02D0h the overlay's segment-table index, which the loader relocates); the port keeps the literal, so a
  panel whose text fills window 9 stops it. Level D's copy is patched (`nlevd.py PATCHES`); to report upstream.
- The panel's frame (0, 79h) to (13Fh, C8h) has its foot past the screen's last line: the PC's driver clips it, the
  CoCo's `upanel` drew it at $E000, over the program. The panel is drawn to line 199.
- `c_on` (the camp's loop up) must be set while a panel runs: without it a press goes to the map's nodes and `kkey` maps
  the inventory's page back where the camp's code is.
- The PC's clock moves while a panel reads its files and while the player reads, so the panel starts at the clock the
  probe records as it takes window 9, and its RemovePartyMember and ClearCharEffectSlot (both rearm the members'
  effects) at theirs (G records; on the CoCo its own clock). The clock after a panel is its input, as given.
- The scripts' check (r_stest) stops at a panel as the host build does: a panel there would read bank 12 over it.
- Not yet: the NPC's picture (N7c2), a new member's face (N7c3); an inventory open as a panel opens stays open.

Proof. Level D: CharOverlay as p records (a camp record: WaitKeyEvent's keys with the pointer and the press, E tokens;
window 9's cursor before and after), a "panels" scene: every mode on its level, each choice, Taghor, Dohrum, Tod (a
member dropped) and Keirgar joining, the death list, the heal, the bribe with and without the egg, presses on and off
the MORE box and a row, the pointer over a row: 551,316 checkpoints, none different (23 panels). MAME (`lua/n1.lua
N1_PANELS`): the party steps onto level 4's dwarf (Talk, then Tend his wounds, yes: Taghor joins) and level 5's Armun
(Hear proposal, Help him, yes: Dohrum joins), the keys written into K_KEY; `nrules.py panels` checks the members and the
game flags (H_RUL 139); the panels' screens looked at; the views after them the model's.

**N7c2, done (2026-11-29).** DrawCharPortrait (ovl5:00A1) on the CoCo. `tools/nbake.py npc_pictures`: each mode's cells of
OUTTAKE (gOuttakeCellRects, ds:7B2B) at DrawSheetCell's places, clipped to the view (region 5), dithered in the level the
scripts open the panel on (its view tables), and mode 2's six with a pool character picked (the cleric to the left, the
character's two cells beside it: the function's three tables, ds:7B77 to 7B88); `nbake.py levels` writes them to
NPCS.BIN (14 pictures, 46,759 bytes: per line its first byte, its count and (mask, pixels) pairs), the card's fifteenth
file. `panels.c portrait` reads a picture a line at a time and `src/rules/pblit.asm` (bank 12) draws each line on the
screen on view (its two pages mapped at $A000 for the line, the state's, as the interrupts touch only the direct page
and the GIME), the pointer off meanwhile; the view first put back from the hidden screen, where r_panel saved it
(CopyRegion to page 6). Before a panel's bank is read the view is drawn where the step went (CharOverlay's
DrawViewFrame), so the NPC stands in the right view. What it found: the kernel's direct page is $0000 (n1.asm `tfr a,dp`
with A 0): `shown` is $008D, not the $E08D the map names. QUIRK ovl5:00A1: a pool character past the sixth reads past the
three tables (none of the dungeon's bones are theirs: not drawn). Proof: level D unchanged (drawing only); MAME: the
dwarf on level 4 and Armun on level 5 over the view; the fourteen pictures looked at, rendered from NPCS.BIN in their
levels' palettes.

**N7c3, done (2026-11-29).** Each of the six places has a portrait storage, which U_PORTS points the kernel at: the
first four in the interface's page $2F (`nui.py` U_FACE0 to U_FACE3, around the effects' code there), the fifth and
sixth in banks 4 and 3 (`face4.c`, `face5.c`: 1,026 bytes each, the shapes' format), their entries written when a face
is first read in. `src/rules/faces.c` (bank 10): as k_member fills a live member's record, its face is read into its
place's storage when it holds another's (r_ports); at the boot every member's, alive or not (LoadGame cuts each one);
as it empties a place's record, the play screen under the block is put back on both screens (RedrawMember draws
nothing for an absent member; the PC reloads PLAYFLD), unless the inventory is up. PARTY.BIN, the card's sixteenth
file (`nbake.py party_bin`): the baked screen under each block (PLAYFLD in the shared colours there, the same on every
level), then OUTTAKE's nine faces and CHARGENA's sixty. `rcom.asm k_pcopy` writes bytes into any physical block (mapped
at $A000 for the copy). k_member's portrait slot is now the member's place (the model's `member_record` too); the model
cuts every member's face. What it found:

- A fault of N7c1's: the panel's closing copy of the screen's foot was 40 columns wide, and `menu.asm mcopy` copies 8
  lines at a time through M_BUF (713 bytes, so 22 columns at most), so it wrote over the camp's page from M_BUF to
  $548D, its code included: after a panel the camp did not open (a press there fell to other nodes). Copied in two
  halves. N7c1's and N7c2's checks never opened the camp after a panel; this step's does (Drop Character).
- An empty storage reads as a shape of no width, which `ushape` draws as 256 lines over whatever is there: an entry
  points at a storage only once a face is in it.
- CMOC types `(who & 1) ? 128 : 92` as a signed char (128 is -128): the block's x by arithmetic instead.

Proof. Level D unchanged (the host build draws nothing): 551,316 checkpoints the same; `nrules.py sync`: the 15 tables
the model's. MAME: the faces of Taghor and Dohrum after the two panels, and of the harness's fourth and fifth members
(their faces read at the boot), every screen the model's (477); then the camp's Drop Character of member 5 (`lua/n1.lua`,
after N1_PANELS): its place shows the play screen, `nrules.py panels` checks it is gone.

**N7c4a, the portals' animation, done (2026-11-29).** Each portal script is a stone (type 37, its value the portal's)
used on the portal's wall: CallOverlayOp 8, then LOAD LEVEL. `tools/nbake.py portal_block`: TileAnimation's 26 pictures
(PORTALA's five blocks and the two sets of five strips at their places, its frame's first state; PORTALB's ten frames,
opaque) in the dither of each of the ten levels with a portal, each picture from a sector of its own; they follow the
NPCs' pictures in NPCS.BIN (the card's directory holds sixteen files), from the sector its header's last word names,
with gPortalAnimScript (ds:7C32) at byte 64 of the portals' first sector. `panels.c r_portal` (bank 12, read like a
panel's, after the random draws N7c1 made): the first state, 1Eh ticks, then the script's pairs, 2 ticks a step counted
from its start, a picture the last step drew not drawn again, the pointer off throughout; `pblit.asm r_opaque_row` for
the frames. Pictures are read a sector at a time into BUF and each line drawn from there (`draw_rows`, the NPCs' too).
Not yet: the dissolve TileAnimation opens with (ShuffleGrid, ovl5:1E1B: here the first state appears at once) and the
sounds (N8). From the press to the next level: 17 s (the PC: about 9). Proof: level D unchanged; MAME (`lua/n1.lua
N1_PORTAL`): a stone made (H_RUL 141) and held at level 2's portal (cell 39's south face, wall type 68), its rectangle
pressed: the animation, then level 7, cell 910, facing 3, its view the model's; 495 screens the model's.

**N7c4b, the ending, done (2026-11-29).** Two ways in, as on the PC. Level 12's script at 0765h (cell 540, on
entering: a monster on cell 572, SET FLAG game 12, CallOverlayOp 9) runs EndingAnimation, then WinnerPanel, then
ShutdownGame; the last monster's death (type 21, KillMonster) runs WinnerPanel, then ShutdownGame (the host build keeps
`k_end` there, and its scripts stop at mode 9). `src/rules/ending.c`, bank 13: PANELS.BIN's second 8 KB, read into
$3E by `k_camp` op 26 (`menu.asm movl`: entry 12's sector plus 16). `tools/nbake.py ending_block`, in level 12's
dither, after the portals in NPCS.BIN (the header's word at 30): XDEATH1's six frames (opaque), XDEATH2's four
GetSpriteCellRle cells (colour 0 not drawn), and the slide's nineteen steps of XDEATH3's frame (from line 8). The PC
draws each step on page 2 over the saved view and copies the view out; the CoCo saves the view to the hidden screen once
(`c_copy`) and each step is, line by line, the bytes the frame does not wholly cover put back from there (a line with
80h in the picture format: `pblit.asm r_restore_row`), then the frame's bytes, so nothing flickers. WinnerPanel in
window 12 (x 8, y 4, 160 by 160) with its MORE box ((8Bh, A2h) to (A9h, AAh)): TEXT.DAT's string 33h (two pages), then
with the twelve Beholder Bonuses (gGameFlags & 1FFEh) the title, the first four names and the password (the six living
members' names, each character squared, summed; the low word in four hex digits, QUIRK ovl5:160A). The panels' text,
input and picture code moved into `src/rules/ptext.h`, included by both banks with their windows' numbers (its
variables panels.c's, shared: the rules' variables have no room for two sets); `pblit.asm` to the common bank. Not
yet: the sounds (N8). From the step to WinnerPanel: 10.5 s (the PC's ticks: 138, 7.6 s). A row of the panel's text
across the palette split (lines 118 to 123) takes the guard lines' contrast colour (`ui.asm utext`), grey. Proof:
level D unchanged; MAME (`lua/n1.lua N1_ENDING`, last in the main session): monster 0 put on cell 572 and flags 1 to 11
set (H_RUL 142), the party onto cell 540: the view after the slide (ENDED) the same as the pictures' model
(`tools/n1check.py ending_model`) in all 11,088 pixels the pictures set; the panel's three pages, the password cdce
(what the five members' names give); then Disk BASIC's OK; 504 screens the model's.

**N7d, the plan.** The PC starts in EOB.EXE's LoadItemData (ovl2:09CC): the INTRO picture with the menu under it
(LoadIntroScreen, LoadGamePanel: LOAD GAME IN PROGRESS, START A NEW PARTY, EXIT TO DOS, in text window 6 and the 8 by 8
font), then either LoadGame (the title's load) or RunCharacterPanel (overlay 0) and the new game (EnterMapScreen's
ResetMapScreen: level 1, cell 1EAh, facing north). On the CoCo the start runs before the first level is loaded, so the
level's pool of pages is free: the start's code and screen live there and are gone when the level comes. The steps:

| Step | What |
|---|---|
| N7d1 | the title: the card's directory on two sectors (32 files); the start's banks (TITLE.BIN, bank 14 on) read at the boot into the level's pool by the common bank's `r_title`, which the kernel calls after the saved game is read; the INTRO screen (TITLE.DAT: baked whole, INTRO.CPS with LoadIntroScreen's fill and panels, in sixteen colours of its own) shown from pages of its own; the menu as DrawOptionList and UpdateOptionList draw and run it (the keys; the selected row in colour B, as with no mouse), BlinkText on the pick; Load Game in Progress: the saved game the boot read, or "Unable to load your saved game!" when the card has none (SAVE.DAT not there); Exit to DOS: Disk BASIC (done 2026-11-30) |
| N7d2a | character creation's screen and pickers: CHARGEN's screen and pages, the four boxes with their frame and the box's animation, the race, class and alignment pickers (RunCharacterPanel, CreateCharacter, PickRace, PickClass, PickAlignment), in a bank of their own (15) (done 2026-11-30) |
| N7d2b | the rest of a member: the rolled abilities (RollCharacterStats with its limits), ReviewRolledStats, PickPortrait (CHARGENA's faces), ModifyCharacterStats, the name (EditTextField), DrawCharPanel (done 2026-11-30) |
| N7d3 | the new game: ViewCharacter (delete), PLAY: the starting equipment, spell books and base stats, the new game's state (the items as ITEM.DAT has them, level 1's start), then the game (done 2026-11-30) |
| N7d4 | the pointer on the start's screens (the title's list, the boxes, the pickers, the faces, the buttons: the PC's mouse paths) (done 2026-11-30) |


**N7d1, the title, done (2026-11-30).** As planned. The kernel's boot calls `r_title` (the common bank,
`src/rules/startc.c`) after `lsave`: TITLE.BIN, bank 14, read into physical block $00, then `t_title`
(`src/rules/title.c`). Its screen is blocks $04 to $07, shown by the GIME from there (the play screens in START.IMG are
untouched); its variables at $2000 (the level's tables' page, cleared first: it holds what Disk BASIC left); its frames
counted from PIA 0's field sync flag and its keys read from the matrix (no interrupt and no kernel loop run yet), the
keys taken as they go down, through the kernel's map to the PC's key numbers (`tools/nui.py KEY_MAP`, generated into
`gtitle.c` with the 8 by 8 font and the strings from EOB.EXE's data). `tools/nstart.py` bakes TITLE.DAT: INTRO.CPS in
EOBPAL.COL's colours (the golden's screen is exactly that) with LoadIntroScreen's fill and panels and window 6 cleared,
in sixteen colours of its own (the interface's 6 and 0Ch to 0Fh their nearest, never dithered; the rest chosen and
dithered by `npal.py`'s rule). The menu: DrawOptionList and UpdateOptionList with the keys (the selected row in colour
B, as with no mouse; the first and last keys of the PC have no CoCo key), BlinkText on the pick, DrawText's word wrap
in window 6 for the message. `tools/card.py`: the directory on sectors 1 and 2 (32 files), the files from sector 3, and
a file given as NAME=:KB has its room but not its flag; `save.c` sets SAVE.DAT's flag after a save and both loads
refuse a card without it. Not yet: the pointer on the title (the keys only). The menu is up 8.1 s after the LOADM; the
first view 4.5 s after the pick. Proof: `nstart.py`'s model in VGA colours equals the boot-title golden's two screens
pixel for pixel; level D unchanged (551,316 the same); MAME: the main session presses DOWN DOWN DOWN UP DOWN at the
title (`lua/n1.lua N1_TITLE`, a shot after each), then ENTER: the six title screens the model's, 510 screens in all; a
session of its own on a card with no saved game (`N1_TITLE0`, CARD0.IMG): ENTER, the message (the model's), SPACE, the
menu again, DOWN DOWN ENTER: Disk BASIC's OK.

**N7d2a, character creation's pickers, done (2026-11-30).** `tools/nchargen.py` models overlay 0 as the PC draws it
(its pages 0 and 2 as InitPanelScreens leaves them, CopyRegion, DrawShape, DrawPanelIcon, DrawRowList's frame,
AnimateMemberBox, the option lists in window 2, the far tables read from EOB.EXE's image: the row definitions at 206B,
the icons at 2080 and 2084): it equals the new-party golden and the new-character golden's race, class and alignment
screens pixel for pixel, each at the frame and frame colour the golden caught. Its CoCo half carries the same
operations on pages of palette slots: CHARGEN.DAT (the card's nineteenth file) holds character creation's own sixteen
colours, the colours' map, page 0 and page 2 as InitPanelScreens leaves them and the 27 shapes (the box's ten cells, the
icons), each dithered where it is first put and copied as bytes after, as on the CoCo. `src/rules/chargen.c` (bank 15,
TITLE.BIN's second page, $01) runs RunCharacterPanel and CreateCharacter's three pickers with the keys; bank 14 now
keeps the start's drawing, keys, option lists and every constant string (`start.h`; a switched bank cannot read
another's constants, so bank 15 names strings by number), with the PC's clock (gTicks) counted from the frames
(18.2 a second) for the frame's colours and the box's animation. The node lists are their keys (F1 to F4, P; a node's
key gives 8000h plus its number). PickClass's BACK is the mouse's only, as on the PC; PickAlignment's is BREAK or B.
After the alignment the panel's loop takes the next key (N7d2b goes on from there). Found: Exit to DOS and Quit Game
left the Multi-Pak's I/O select on the IDE card's slot, so the next LOADM failed (?IO ERROR); `save.c r_quit` puts both
selects back on slot 4. Proof: level D unchanged; the no-save session boots a second time after Exit to DOS (the LOADM
the fix allows), stops the start's clock (`title.c t_frame`: the harness gives it ticks), and walks the panel and the
pickers (ENTER, DOWN, ENTER, DOWN, ENTER, BREAK back to the class, ENTER, DOWN, ENTER, RIGHT): its eight screens equal
`nchargen.py check`'s, which runs chargen.c's loops step by step on the same keys and ticks.

**N7d2b, a member made, done (2026-11-30).** `src/rules/chargen2.c`, bank 16 (TITLE.BIN's third page, $02):
RollCharacterStats with RollAbilityScore and BuildAbilityLimits (the dice the rules', `dice.c`; the hit points
`combat.c r_hp`, bank 6, which now gives RollHitPoints, MaxHitPoints and MinHitPoints from one body, the level-up's
too), ReviewRolledStats (R, M, F, K), PickPortrait with FindFreePortrait (LEFT and RIGHT move the frame, then the
faces, as with no mouse), ModifyCharacterStats with EditStatField (RIGHT and LEFT change the value, UP and DOWN the
field, BREAK leaves; its limits gStatMin and gStatMax, whose seventh words are the hit points' limits as on the PC),
DrawCharPanel, the name (EditTextField: the letters, digits and signs; LEFT erases as BACKSPACE, SHIFT LEFT and RIGHT
move the cursor, ENTER ends, BREAK abandons), DrawCharName in the 6 by 6 font, the face in the box (DrawPanelRow).
DrawPartyStatus's PLAY with four members named. The faces are CHARGEN.DAT's shapes 27 to 70 (CHARGENA's 44 cells), the
member keeping only its portraitIndex (the game's faces come from the card: N7c3). Text from the state is copied to the
start's variables before bank 14 draws it (the screen is mapped where the state is while it draws). Found: the start's
clock moved when its variables grew, so it now heads them ($2000, the harness's freeze at $2004). Proof: level D
unchanged; the model draws the new-character golden's last screen (PickPortrait, its rolled values read off the screen:
the PC's dice state is not known) pixel for pixel; the no-save session goes on through the faces, a reroll, Modify (the
strength and the constitution, the hit points following), the faces again, the name (typed, one letter erased), then a
second member: twenty screens of character creation the same as `nchargen.py check`'s, which rolls with the CoCo's dice
state (`r_seed` read at the panel).

**N7d3, the new game, done (2026-11-30).** ViewCharacter (F1 to F4, the arrows, P, the confirm keys, BREAK or O
back, D deleting) and PLAY (P with four members made: the PLAY icon flashed, ShowEnteringGame) in `chargen.c`, bank
15; then GiveStartingEquipment, GiveStartingSpellBooks and SetBaseStats (`r_give_start`, `r_give_books`,
`r_base_stats`, host-built rules), and `r_title` answers 1: the kernel goes on to level 1 with the state as it is.
The state is NEW.DAT (the card's twentieth file, `tools/nsave.py new`), read over the boot's saved game as character
creation opens: no members, ResetMapScreen's level 1, cell 1EAh, facing north, ITEM.DAT's items, the options on,
ITEMTYPE.DAT's six spell items' types (gItemTypes' 33h to 38h run into ds:AD20). RollCharacterStats became a host-built
rule too (`r_roll_stats`, its limits passed in). Proof: level D probes the four (X records r, q, b, z) on the goldens
and the playtests, and a new playtest (`tests/playtest/new-game.play`: a human fighter, a mage, a cleric and a dwarf
fighter/cleric, PLAY, a step) reaches PLAY: 553,668 checkpoints, none different; and NEW.DAT equals the PC's state as
GiveStartingEquipment begins but for the members and ResetMapScreen's three words (`nlevd.py check`, every run). In
MAME the no-save session makes four members, views two, deletes one and makes it again, PLAY: 25 screens of character
creation the model's; the state the program holds then (8,621 bytes, read while the harness keeps it waiting) the
model's (`nchargen.py new_game`: its members, the starting equipment and the rest in Python); the new game's first
screen the same as n1check's model from that state (level 1, cell 1EAh, facing north, the party's blocks, the floor).

**N7d4, the pointer on the start's screens, done (2026-11-30).** `src/rules/cptr.c` (bank 15): the start reads the
right joystick port itself, as `ptr.asm`'s stick and adc do (a reading taken when it comes twice; x 5 * jx, y 25 * jy /
8), and draws gItemIcons[0] (SetPointerShape, ovl2:0000; generated into `gchargen.c` with the row nodes' boxes) on
page 0 with what it covers kept, its colours 0Ch to 0Fh the slots the start's colour map gives, cut for each parity of
x when the colours are shown (`title.c t_palette`). It is shown at every look for input (`t_key`, whose keyboard half
is now `t_scan`; FlushKeyBuffer takes the buttons too and shows nothing, as draws follow it) and taken off after a key
or a press (LockHidePointer), and where a draw while it waits covers it (HidePointerZone: the box's animation, the
row frame's colours, the name's cursor). A button newly down is a press, 41h or 42h at the pointer (gClickX,
gClickY). The PC's mouse paths: UpdateOptionList's hover (gHoverSelectsOption, 1 in EOB.EXE's data) and press in the
list's box, else the press left for the caller; the node lists' boxes (206B:0000) in `c_key`, a press in one giving
8000h plus its number (flags 1100h: both buttons); PickClass's BACK the pointer's only (over it, the buttons alone are
read: the PC's ReadKey); PickAlignment's BACK a press left by the list; and PickPortrait's mouse path: no frame, LEFT
and RIGHT turn the faces, a press takes one (with the mouse off, since N9b, the PC's frame moved by the keys). The harness's pointer: its place at $2006 and $2008 (the head of the start's variables, after
the clock), each title shot logged with it (PT=); `tools/nchargen.py ptr` gives the stick's readings for every place
pressed; a shot waits for a whole idle look (the flag cleared and set again twice), as a draw under way at the last tick
would otherwise be caught. Bank 15 has 627 bytes free, bank 14 728. Proof: the model with the pointer
(`nchargen.py pointer_slots`, `nstart.py menu_gime ptr`) equals the PC's mouse-party golden (START A NEW PARTY pressed,
then the first box) pixel for pixel, and the earlier goldens still; in MAME the main session hovers the title's rows
(each shot the model's, the row selected by the pointer) before LOAD GAME IN PROGRESS, and the no-save session presses
START A NEW PARTY with the pointer, then after its 25 keyboard screens 20 more with the pointer: a box, ViewCharacter,
DELETE, the box again, a race hovered and pressed, BACK from the class, the race, a class hovered and pressed, an
alignment, the faces turned and one pressed, REROLL, MODIFY (the value up, another field, OK), KEEP, the name, PLAY:
45 screens of character creation the model's, the new game's state and first screen the model's.

**N7e, the exit test, done (2026-11-30).** `tools/nexit.py`, run by `scripts/n1.sh check` after the other sessions
(and alone by `scripts/n1.sh exit`). The PC is the original EOB.EXE in the oracle (`tools/oracle`, playbook 25),
driven as a player would: LOAD GAME IN PROGRESS, the keys, then Camp, Game Options, Save Game, Yes; for the 300 ticks
after the load's key its memory is read at every tick (DGROUP 312Eh), and the save it read counts as read when the
memory holds all of it: the characters (but the pictures' far pointers, which it sets itself), the header, the items,
the options, the spell items' types, and the level's walls (gMaze's four bytes a cell) and monsters. Two legs: "one",
the fixture on level 1; "four", the fixture's party put at level 4's start (`nexit.py start`), which the PC loads,
walks and saves itself, so the leg's save is on another wall set. In each, the PC loads the input, walks W1 and saves
(P); loads P, walks W2 and saves (b); the CoCo, on a card made from P (`nsave.py import`, `levels`), loads it from the
title, walks W2 (`lua/n1.lua N1_EXIT`) and saves from the camp; the card is read back and its save turned into an
EOBDATA.SAV (`nsave.py export`: the blocks back in the PC's order, each saved level's walls packed by `compress_lcw`,
CompressLcw 19FC:0008 step for step, then its monsters) (C2); the PC loads C2 and saves at once (c). And the main
session's save, exported (M), loaded and saved by the PC. What holds: the PC's memory held P, C2 and M exactly (104
or 105 ticks after the key); C2 is b, every byte, but the monsters of the level the party is on, which move with each
machine's clock (the PC's in ticks, the CoCo's in frames; 25 and 9 moved on level 4); c is C2 and m is M but for the
first pass after a load, which both machines run (a point of food for each member; the timers that were due ended,
with the hands they kept busy; the PC's own picture pointers) and the monsters; the PC's screen after it loaded C2 is
its own after W2, pixel for pixel (the message window apart); the CoCo's screens on both legs are n1check's model of
P's party (`n1check.py DIR --save P`). The encoder is proven apart: on every packed slot the PC's code wrote in level
D's runs (43 slots, all twelve levels) and on the original's own in P and b (`nsave.py lcw`), the same bytes; and the
fixture's import exported again is the fixture (`nsave.py check`). Found: the boot loaded level 1 and put the party at
its start whatever the save said (`n1.asm arrive`), so a saved game anywhere else began at level 1's start; the boot now
takes the level, the cell and the facing from the state's header, as EnterMapScreen does (the new game's header is
level 1's start, so N7d3 did not show it). The first view on level 4 is up 13.8 s after the LOADM (4.9 s after the pick).

### 4.8 Sound, the intro and the ending (N8)

The plan is the sound study's (`../coco3/docs/SOUND-STUDY.md`) as the host decided it (2026-11-15) and accepted it again
for N8 (2026-11-30): in the dungeon the game's own one-voice sounds, the PC speaker's (`PCGAMESN.DAT`), on the CoCo's
6-bit DAC, with a level the PC speaker had no means for and the pitch capped; in the two musical scenes (the intro and
character creation) the DOS port's Tandy design (`ports/dos/sound`: the AdLib's music arranged for three tones, the
effects designed for the chip) mixed in software at 5,233 Hz; no Games Master Cartridge. Since 2026-12-02 the two
musical scenes play the AdLib's own music instead (below).

| Step | What |
|---|---|
| N8a | the dungeon's sound: the timer shared by the split and the sound, the speaker driver's player, the game's calls (done 2026-11-30) |
| N8b | character creation's music and the clicks: the Tandy design's streams and the mixer, while the start runs (done 2026-11-30) |
| N8c | the intro: INTRO.EXE's scenes, pictures and sounds, cold, from the card, before the title (done 2026-11-30) |
| N8d | the AdLib's own music in the intro and character creation, in the Tandy design's place (done 2026-12-02) |

**N8a, the dungeon's sound, done (2026-11-30).** Three parts.

The timer (`src/kern/snd.asm`, the constant page $FE00 to $FEED: always seen whatever the MMU holds). The split and
the sound share the GIME's one timer on one timeline. The timer counts lines and reloads itself at each expiry, so its
FIRQs never write $FF94: a write there starts the count again from the write (MAME's `gime.cpp reset_timer`), which
lengthened every interval by the time a FIRQ took and made the first design, an interrupt at each edge of the tone,
drift by a line in tens; each FIRQ writes only $FF95, the count the next reload takes. The boot measures the timer
(`src/rules/rcom.asm calib`, polled with the interrupts masked, 8 frames at counts of 1 and 6): the lines it counts
beyond its count (MAME: 2) and the frame (MAME: 262 lines). A frame's expiries are at line 2, the split at line 182
(as before N8, 180 counted from the border's interrupt and 2 more: it lands one line later than before, 122, still
in the guard lines 120 to 123) and line 260; while the tone sounds, every 3 lines from 2 to 260 (87 samples a frame),
the last interval F - 258. The vertical border's interrupt checks a mark set at the frame's last expiry and cleared at
the next frame's first; if the border was not between them the timeline starts again from the border (in MAME it
started once, at the boot, in every session). The player writes each frame's list a frame ahead (records: the next
expiry with work, a count for $FF95, the split, the marks, a tone change, the frame's end).

The tone is the PC speaker's square wave from a 16-bit phase stepped at each sample (5,213 a second), its top bit the
high or the low half: exact in pitch on average, as an edge timed for each half period would be. Edges were the
study's plan (43 cycles each); scheduled around the split they cost 110 to 190 cycles each (on average 6 to 10 % of
the CPU, near the cap 30 to 50 %), and the samples cost about 20 % while a sound plays and nothing while none does.
A pitch over 2.6 kHz plays an octave down, as often as needed (the study's cap; made so in the data). The level is the
distance's, 2.95 dB a cell, as the DOS port's Tandy player gives the AdLib's fade (177D:01AF); from 11 cells a sound is
not asked for; of two asked for in a frame the louder wins, the later of two the same.

The player (`src/kern/sndp.asm`, physical block $19, the levels' pool's last, from $0D44: level 11 fills the page to
there, the most of any level; `tools/nbake.py` keeps every level below and the kernel's `loadlvl` reads 7 sectors of
the page, so a pack that fills it carries the player's first 188 bytes, its code, which are read again as they were).
At the vertical border it runs the ticks of the PC's driver (291 Hz) that fall in the next frame, each one
`_SoundTick` (1948:0050) for voice 0: the songs as PCGAMESN.DAT has them, every word big-endian and an E6's frequency
word made its phase step, so the 6809 never divides (`tools/nsound.py`); the 63 songs a game sound can reach (3,783
bytes; four are not) and the note table's steps. The rules (`src/rules/sound.c`, bank 1) are the PC's front end on the
speaker card (src/E177D.C): PlaySound, PlaySoundAtCell one call late as its QUIRK has it, PlaySoundDefault; the calls
are where the PC makes them (the monsters' moves, unless the update is AreMonstersNear's quiet one, swings and spells;
the party's blows, throws, shots, potions, wands, damage, levels, food; the spells, their refusals and Turn Undead; the
doors, the scripts' sound op, the floor's put-downs, the portals, the ending; LoadLevel's silence), with
DrawViewFrame's and the map loop's PlaySoundDefault(0) that start the sound the last call recorded, the map loop's
sound near the party on levels 1 to 3 every 4 to 13 seconds (with its dice, which the CoCo had not rolled) and
MoveBlocked's (the kernel's, through `K_BLOCKED`).

Proof. `tools/nsound.py check`: every reachable song in the CoCo's form gives the PC's tones, tick for tick. In MAME
(`scripts/n1.sh sound`, in `check`): from the boot, each of the 62 sounding songs asked for at a level in turn; every
tone change the FIRQ made is the model's, in order and timed as its ticks within 2 samples, and between two changes
the samples' halves are the step's, within 2 (across a gap the stick's reads of the DAC leave, the halves the step gives there, of the parity the samples either side show), with no new start of the timeline;
a WAV of each (`build/n1/snd/`) is there for listening. Level D compares the sound calls too: each W record's calls
(PlaySound or PlaySoundAtCell, the sound, the cell) are the PC's, in order (the probe's Z records): 811,801 checkpoints, none different (the probe also records gQuietMonsterUpdate with an
UpdateMonsters, so AreMonstersNear's quiet updates replay quiet).
Memory: the constant page has 38 bytes free, the program 107, the player's page 140, bank 1 190, the common bank 255.

**N8b, character creation's sound, done (2026-11-30).** The Tandy design's music (game sound 14h) and the click of a
flashed icon (4Ch, FlashPanelIcon's), as the DOS port plays them on the chip's three tones, mixed in software on the
DAC (`src/kern/sndm.asm`). The start runs before the dungeon's interrupts, so the mixer has the GIME's timer to itself:
a FIRQ every 3 lines (5,233 a second), each one the three tones' 16-bit phases stepped and their top bits an index
into the sums of the amplitudes, to the DAC. A sample costs about 143 cycles of 342, so the start runs at a bit more
than half its speed while the music plays; it waits on the player's keys, so it is felt only in the draws.

The sounds are streams, not a player: `tools/nsound.py start` runs the DOS port's player (`ports/dos/sound/sndat.py`,
SNPLAY.ASM call for call) and writes, for each of its ticks (72.8 a second), the tones it wrote as the mixer's phase
steps and amplitudes (a tick with no write is counted, not stored): the music 14,951 bytes, the click 35. The tones
are shared as the DOS player shares the chip's channels: each has an owner, nobody, the music or the click; a click's
tones go to the free ones first, then the music's, the lowest first; at a sound's end each tone it held goes to the
other sound if that one sounds there, else to nobody. At the music's end a flag is set, as the DOS player sets the
AdLib driver's script flag, and WaitKeyOrPause starts the music again, as on the PC.

Memory: none of the start's. The streams and the tick's code fill physical blocks $14 and $15 (the levels' pool, which
the start leaves alone: 345 bytes free), mapped in slots 3 and 4 for a tick and given back; the sample's code (146
bytes) runs from low RAM $0200, the dungeon's draw list's room, where the start (`src/rules/cptr.c c_snd_on`) copies it
from the card's file `SNDM.BIN` (16 KB, the card's twenty-first) with the blocks. The start asks through the direct
page: A1h the music, A2h the click, A3h silence, values that no stray write of the start's makes (one of its writes
puts E4h at $30; not chased, since the values avoid it). The stick's reads take the DAC as in the dungeon. The GIME's
$FF90 cannot be read: the start writes its value whole (a read, changed and written back, crashed MAME).

Proof. `tools/nsound.py mixcheck`: the character creation session (`scripts/n1.sh check`, from the boot) logs the
mixer's operands at every tick it writes them, and the DOS port's player, given the same requests at the same ticks,
must write the same tones: 48,519 ticks (666 s), the music asked for 6 times and the click 28, every tone the same.
The session's 45 screens are still the model's, and the new game's state. The harness gives a tick budget at the
program's next look, as the model does, rather than while the program still draws: with the mixer's share of the CPU
the race picker was still drawing after a press, and its first frame took a tick the model gives after its first look.

**N8c, the intro, done (2026-11-30).** The intro (whitepaper 5.15) is code, not data: seven scene functions whose
loops draw and wait. Its screen changes by 2.5 MB over the 147 s, more than the card and the 6809 can move beside the
sound, so the CoCo replays the calls the scenes make rather than their pixels. `tools/nintro.py record` runs
INTRO.EXE in the oracle (VGA, AdLib) and records every call of the graphics driver (MCGA.OVL's exports: CopyPage,
CopyRegion, ClearPage, DrawLine, FillRect, the shapes' cut and draws, GetPixel and PutPixel, SetPalette), BlitImage
(ovl0:09AD, which writes page memory itself: hooked in the overlay), the pages each time a call finds one changed by
something else (the 21 pictures' loads, matched by name, and the load buffer's), the 51 PlaySound calls (their read of
the sound map), and the screen at every tick: 394,541 calls, 195,000 of them the five dissolves' pixels.
`nintro.py model` replays the calls on four pages from the pictures alone and gets the oracle's screen at all 2,722
ticks (a call caught drawing by a frame: each pixel the screen before it or after it), with one quirk of the driver
modelled: a copy that passes the bottom ends at line 198 (`sub cx, SCREEN_HEIGHT - 1`, MCGA.OVL 05D4).

The CoCo's form (`nintro.py pack`, INTRO.DAT, 1,088 KB on the card): an op stream (57 KB, 15 ops: WAIT, LOAD, PAL,
the copies, fills and whole lines, CUT and SHAPE, DISSOLVE with its row and column orders and each row's tick, BLIT,
MARK) and the pictures in the CoCo's colours (31 pages of 32 KB). Each palette's time has its own sixteen GIME
colours (npal's choice over the screens it shows; slot 0 black for index 0 alone, the shapes' transparent colour,
and slot 15 an opaque black); the pictures, fills and lines are dithered in 2x2 patterns. The PC recolours what its
pages hold when it sets a palette; the CoCo's nibbles cannot be, so at each palette change every page whose content is
still used is loaded afresh in the new colours. Shapes are cut into an arena whose places are planned on the host
(each shape from its cut to its last draw, first fit; with a copy a pixel right for those drawn at an odd x, so every
unflipped draw takes the byte path). `nintro.py ops` runs the stream as the 6809 will and holds it to the replay at
21 marks (screens where nothing changes for 6 PC ticks).

The player (`src/kern/intro.asm`, 3.5 KB of a block at $2000): the rules' r_title reads it from INTRO.DAT and calls
it before the title, with the level's pool free. A page is a set of four blocks; a load reads into the spare set and
swaps it in, the screen's at the next PAL's vertical sync. The source and destination are two 16 KB windows; rows are
walked by pointer and a window moves a block on only when a row passes into the next. The clock is the mixer's tick.
A key, or the harness's "SK" at $FE, ends it; every session but the intro's own skips it that way.

The sound: the DOS port's Tandy player (SNSOUND.DAT) given the 51 calls at their ticks, as one stream (20 KB) of the
chip's writes, the noise channel included; the mixer is N8b's with the noise (the renderer's: a 15-bit register, taps
on bits 0 and 4 for white noise, shifted at tone 2's pitch or at a fixed rate) and skips a silent tone or noise. It
takes about a third of the CPU.

The time. The first version took 382 s; rows walked by pointer, two columns a turn, the dissolve walked in y's order
within each of its step-rows (the same screen at each step-row's end), the shifted shapes and the lines unrolled
brought it to 167 s. The rest is drawing the 6809 does more slowly than the PC (the kings' shapes, the avalanche's
copies): there the player runs late and the waits after give the time back, as they would on a slow PC. So the CoCo's
timeline is measured (`scripts/n1.sh introtime`, `tools/intro_timing.txt`: each WAIT where a run without holds let it
go) and the sound's calls are placed on it, so that each piece starts with its scene: the CoCo's intro is 166 s
against the PC's 149 s in the oracle.

Proof (`scripts/n1.sh intro`, in `check`): from the boot, at each of the 21 marks the player waits for the harness's
shot; every shot is the op stream's model pixel for pixel; the player at most 2.7 s behind its timeline at a mark
(the holds); the mixer's tones and noise at each of its 12,130 ticks are the DOS port's player's given the same calls
on the CoCo's timeline.
Memory: none of the game's. Before the title the pool holds the five page sets ($00 to $13), the sound ($14 to $16),
the player ($18), the shape arena ($20 to $26), and the op stream in the dungeon's screens ($30 to $37), which
START.IMG filled at the boot with the interface: as it ends, or is skipped, the player reads those eight blocks back
from START.IMG (a first full check found 408 of the main session's screens changed without it).

**After the host's first play in XRoar (2026-11-30).** His notes and what came of them:

- The stick and the sound. The joystick is read through the DAC with the sound muted (src/kern/ptr.asm, cptr.c
  p_stick), once a frame while the pointer is live. Two things made that a noise. The DAC kept the read's last trial
  value after it, until the sound's next write: in the dungeon's silent frames up to 80 lines. And the dungeon's
  silence sat at the DAC's middle, so each mute was a step of half the range. In MAME's audio of a quiet stretch of the
  dungeon: a 60 Hz buzz at about -19 dBFS. Now the sound's last sample goes back on the DAC as the read ends (snd.asm
  sfree, s_dac; the mixer's m_dac for cptr.c), and the dungeon's tone runs from the DAC's bottom (2 + 8A over 2,
  snd.inc SND_LOW: the same swing), the muted level. The same stretch now measures at the floor; in character
  creation the frame-locked part of the audio fell from 600 to 750 peak to peak to 90 to 150, under the music by 45
  dB.
- The pointer. A reading was taken only when two reads in a row agreed, so a stick that kept moving left the pointer
  standing, then jumping. Now a reading is taken when it is the last again or two or more steps from the value taken
  (ptr.asm pfilt, cptr.c). The 64 steps of the stick's 6-bit reading remain: 5 pixels across, about 3 down.
- The intro's flashes. At a palette change every live page is loaded afresh into the spare set; once the screen's
  page had been swapped, the old screen was the spare, so the next page loaded into what was still shown (the
  captions' page, on black). The screen's page now loads last, right before PAL; and a picture loaded just before a
  palette change is no longer loaded twice.
- The intro's speed. The packer now cuts every drawing op to what it changes on the CoCo's model (nintro.py prune: a
  third of them change nothing; the copies split into groups of rows with their columns), and shapes drawn unflipped at
  an even x inside the width are cut as runs (OP_CUTR, OP_SHAPER: skips, opaque runs copied two bytes a turn, merged
  bytes); fills walk their rows. The CoCo's intro is now 150.1 s against the PC's 149.4 s: the kings' scene as fast as
  the PC's, the tower's and the orb's still about 1.4 times slower.
- Character creation. A profile (per frame: the CPU's place and the banks) put a quarter of its drawing in t_text's C
  (shifts by a variable, CMOC's runtime) and a sixth in r_copy's byte loop. The glyphs are now drawn from tables built
  at the title (ttext.asm, $3000 to $3FFF of the level's tables' page, past the start's variables), r_copy moves two
  bytes a turn (rcom.asm), t_copy copies a line once where it fits a block, t_line no longer multiplies. The faster
  start found a race in the harness: a key pressed while the start still drew went to FlushKeyBuffer, as on the PC.
  The harness now presses a key only after a look the start begins after it asks (lua/n1.lua tpress).

**The AdLib's music, of record (2026-12-02).** Since the host's second listening on the CoCo 3, the AdLib's own music is what
the intro and character creation play; the Tandy design's (N8b and N8c as first done) is the build option `FM=0`. Two
parts: character creation's, then the intro's with the faster mixer, the version of record.

The build (`scripts/n1.sh build`) also needs ymfm (`make ymfm` at the root) and, from the DOS port, `make -C ports/dos
ref sound`; it says which is missing.

**The AdLib's music on the DAC, character creation (the host's request, 2026-12-01).** the host
asked whether the CoCo, which synthesizes its sound in software, could play the AdLib's own music instead of the Tandy
arrangement.

The 6809 cannot run the OPL2 (per voice and sample, two operators of log-sine and exponential lookups, the modulator's
output added to the carrier's phase) for eight voices. But a voice is periodic in its note's phase at any moment: both
operators run at multiples (or a half) of the note's frequency and start together at a key-on. So the host runs the
chip and the CoCo plays its voices as wavetables. `tools/fm/fmscan.cpp` is ymfm's YM3812 (the DOS port's reference
model): `trace` replays a chip log and gives, at each tick of the AdLib driver (72.8 a second), every channel's patch,
note, and both operators' attenuations as the chip applies them (envelope, total level, key scaling); `wave` plays a
patch held at a given modulator level and gives the harmonics of a period. `tools/nfm.py` reduces the log: per tick
the eight loudest voices (a channel keeps its slot), each a base table (the period's harmonics below 0.45 of the
sample rate at its note, 64 int8 samples, one of 13 harmonic counts), a level (1.5 dB steps), a phase step, and the
vibrato and tremolo the chip's LFOs give it, which the CoCo runs. The music is the AdLib driver's own writes
(`ports/dos/sound/capture.py`, the 8088 model running Westwood's driver); the click (4Ch) is on channel 8, which the
music never uses, so it has a ninth voice and nothing is shared.

The mixer (`src/kern/sndf.asm`, in sndm.asm's place with its requests and entries, built when `FM=1`, the default): a FIRQ every 4 lines (3,925 a second), each live voice a 16-bit phase stepped and a read of its 64-byte
table in low RAM ($0C00, the dungeon's view's map's room), the values (each voice's swing from 0, so that silence is
the DAC's bottom, where the stick's reads mute it) summed and held to 255; about 90 cycles a sample and 27 a live voice. The
tick runs with the samples going on under it: the streams' events, then each voice whose base table or level changed
has its table copied from the base through its level's row of a table of 32 rows (block $15), two bytes a turn; the
voices' code blocks are two lists, the one at rest rewritten and turned to when the live voices change. A tick that comes due while one still runs is done
right after it. Memory during the start: blocks $14 (the tick's code and the low code's image), $15 (the rows), $16 to
$18 and $03 (166 base tables, 10.6 KB; the music's stream, 17 KB; the click's, 28 bytes): FMM.BIN, 48 KB, on the card
as SNDM.BIN.

Proof (`scripts/n1.sh fm`, and `check`): the character creation session from the boot, the mixer's live
voices at each of its 36,212 ticks (each one's base table, level and step) against `nfm.py`'s model of the mixer given
the same 33 requests: none different; the session's screens still the model's. MAME counts 3,924.9 samples and 72.83
ticks a second (the first version lost a sample a tick to the masked patch and slowed the ticks when a tick's copies
ran long: 1.8% flat and 8% slow). Against the AdLib's render on ymfm, the median correlation of the spectra (60 Hz to
1.9 kHz, 93 ms frames): MAME's output 0.885, the model 0.903, the Tandy arrangement 0.42 to 0.43. The cost was not measured:
by its cycles the first version's sample code took 59% of the CPU (6.2 voices live on average) with the tick's work on
top, against the Tandy sample code's 42%; the start waits on keys, so it shows only in its drawing. Listening files: `build/fm/listen/`.

**The AdLib's music: the intro, the faster mixer (2026-12-02, after the host's first play on his CoCo 3: the music
fine, the intro too slow, the opening's bass crackling).** The AdLib driver's writes for the intro come from Westwood's
own driver given the intro's 51 sound calls at their places on the CoCo's timeline (`tools/nfmcap.py`: INTRO.EXE's
rebuild on the 8088 model with every request of its own skipped and ours put in the driver's queue, gQueueRing, at its
timer interrupt). The mixer is `sndf.asm` assembled with INTRO (its tick counts the intro's clock, at $1A); `intro.asm`
with FM_SOUND loads its sound's blocks into $14 to $17, $28, $29 and $2B to $2F (the interface's; not $2A, which holds
one of boot1's 6309 patches: `rescr` reads them back from START.IMG after the screens, the header's next eight).

The crackle. The opening's bass is a voice at 17 Hz (a carrier of multiple 0 or 1 at half the pitch) at nearly full
level, its swing in the harmonics at 17 and 34 Hz that no speaker here plays: what was heard of it was its table's 64
steps (a change of value 1,088 times a second), the moves of its offset with every level (each voice went from 0) and
the sums it pushed past the DAC's top (429 samples). The mixer's error against the same voices with no limit but the
sample rate, 2 to 33 s: 8.2 dB under the music before; with a fixed middle 12.7; with tables of 256 as well 18.3 (128:
16.4); the six bits of the DAC cost 0.2 dB. So: harmonics below 38 Hz are left out (LOWEST), a note below 110 Hz has a
table of 128 (LOWF), the intro's values are about 128 and a list's start takes the live voices' 128s off (it reads no
stick, so silence can be the DAC's middle), and the gain rose from 170 to 230 (two samples clip in the whole intro).

The speed. A sample every 5 lines (3,140 a second, FM_ILINES) and the five loudest voices of what is heard (none more
than 24 dB under the loudest, a voice that plays stays until another is 4.5 dB louder, FM_IVOICES; by the spectra's
correlation five are as near the AdLib as eight); a voice 27 cycles instead of 29; the tick does the voices with an
event or an LFO alone, writes a step where its block is and builds a new list only when the live voices change (in the
list at rest, so no sample waits), and copies half as many tables (0.8 a tick). Before, the busy scenes had under a third
of the CPU the Tandy mixer leaves them.

| the intro in MAME (6809) | seconds | late at most |
|---|---:|---:|
| Tandy | 150.1 | |
| FM, 4 lines, 8 voices (the first) | 227.5 | 8.9 |
| FM, 5 lines, 5 voices (now) | 151.5 | 2.9 |

By the timing run alone: 4 lines and 5 voices 149.9 s, 4 and 6 154.4 s, 5 and 5 149.9 s. MAME's output against the
AdLib's render, the same measure: 0.882 (before 0.815); the first 30 s 0.783 (0.722).

Proof (`scripts/n1.sh intro`): all 21 marks the model's; the mixer's 10,917 ticks the model's, none lost (72.82
a second, no gap over 19 ms), 3,140 samples a second. The timeline (`tools/intro_timing_fm.txt`) is from the PC's (its
header alone), one build, then `introtime` once; a pass of `introtime` must start from a build packed with the file it
maps back through.

### 4.9 The start's screen and the Hitachi 6309 (after the host's first play, 2026-11-30)

the host asked for a start like poolrad's port's (its steps 8.9i and 8.13) and for what a 6309 can do for the game.

**The start.** Before: LOADM showed the command typed; at EXEC boot1 switched the GIME to its own mode over the
registers Disk BASIC had left, two seconds of red and green garbage until the intro's first picture (MAME,
`scripts/n1.sh boot`, a snapshot every quarter second). Now:

- LOADM shows a title: BOOT.BIN's first record writes BASIC's text screen (`tools/nboot.py`): EYE OF THE BEHOLDER,
  COLOR COMPUTER 3, LOADING.
- boot1 checks the machine before it changes anything (poolrad's probe): the MMU's slot 4 pointed at four blocks
  128 KB apart, a byte to each. A CoCo 1 or 2, or a CoCo 3 with 128 KB, gets the message through BASIC's own output
  routine and BASIC's OK (seen in MAME with `RAM=128K`).
- A 6309 is put in its native mode (poolrad's test: TFR W,Y gives W, 0, on a 6309 and $FFFF on a 6809); k_cpu, the
  direct page's $7D, tells the kernel, the rules and the intro.
- The loading screen (`src/kern/splash.inc`): the GIME's text, 40 by 24 cells with attributes, in block $37: the title
  in gold, the machine, the CPU (Motorola 6809, or Hitachi 6309 (native)), the storage (IDE, 8-bit or 16-bit
  transfers, as ide_init found the card; or "no IDE card answers" in red), and a bar of 32 cells. The bar counts the
  sectors read up to the intro's first picture: boot1 knows them all from the directory and INTRO.DAT's header and
  moves the bar as it reads; the intro moves it with its own reads and fills it before its first black. A read that
  fails says so on the screen.
- Block $37 is free from boot1 to the intro because boot1 no longer reads START.IMG's two screens ($30 to $37) when
  the card has the intro: its op stream fills them, and it reads them back from START.IMG as it ends. That is 128
  sectors fewer at the boot.

**The 6309.** Native mode runs the same code in fewer cycles. Three things needed care:

- Disk BASIC's NMI handler drops a 6809's interrupt frame (poolrad's step 8.9h found it): `r_quit` leaves native mode
  (LDMD #0) before it starts Disk BASIC again.
- The stick's comparator is read two NOPs after the DAC's write; a 6309 runs a NOP in one cycle, so there are four
  now (ptr.asm adc, cptr.c), the 6809's wait or more.
- The first full check on MAME's 6309 found a race in `r_boot` (rcom.asm), the 6809's too: it acknowledged the GIME's
  interrupts about 17 lines of work before it enabled them, so a vertical border in that window was served late, the
  sound's timeline started late and the next border started it again (snd.txt SYNCS 2). The acknowledgement now comes
  right before the enable.

Where the time goes: MAME's debugger traced the walk's 26 redraws, every instruction (`scripts/n1.sh prof TRACE=1`,
`tools/nprof.py --trace`, a 6809's cycles estimated by mnemonic and mode). `blit` took 24% of all the cycles (the
330 blocks of 32 bytes, a pair of LDD and STD for each four bytes), the waits for the border 10%, the party blocks'
text (`ui.asm utext`) about 15%, the rest copies, the sprites and the rules. (The sampler of one sample a frame
counts what runs at the same point of each frame, the stick's read, far too often: the trace is the profile.)

The patches. `src/boot/p6309.asm` is assembled with `--6309` at the kernel's own addresses (`k6309.inc`, from the maps
for the places and from the sources' EQUs for the constants, since lwlink's map adds a section's base to an EQU:
`tools/n6309.py`); its DECB records are the patches, carried in BOOT.BIN, and boot1 writes them over the 6809's code
on a 6309 only, before it enters the game. Each ends where the routine it replaces ends (FIT: an error if longer, NOPs
if shorter), so the 6809's game is the same bytes: GAME.BIN is byte for byte as before with the places marked (h63
labels). Seven patches, 307 bytes: `blit` by LDQ and STQ (four bytes an instruction); by TFM (a block at three cycles a byte)
the background's 660 bytes, the compass's lines, `ufill`'s bytes, `ucopyp`'s lines, the message window's scroll and
the rules' `r_copy`. boot1's own `ide_read` takes a TFM path itself (assembled with IDE_6309), with the interrupts
masked; the kernel's has no patch since the host's 6309 play in XRoar (below): a TFM from the card's data register lost
a byte at each interrupt taken during it. The intro is read after boot1, so on a 6309 it writes JMPs over the starts of its
busiest copies to TFM versions (h63tab): COPYPAGE, RECT's rows, FILL's bytes, CLEAR, SHAPER's copied runs, CUTR's runs.
Not patched: character creation's glyphs (read with the title, after boot1), the party blocks' text (per-pixel work no
6309 instruction shortens beyond native mode's cycles), the rules' C (CMOC's 6809 code, native mode only).

Measured in MAME (`MACHINE=coco3h`; the same card and the same BOOT.BIN on both machines):

| | 6809 | 6309, native mode only | 6309, native and the patches |
|---|---:|---:|---:|
| the walk's 26 redraws (`scripts/n1.sh prof`) | 117.5 ms | | 88.2 ms |
| the main session's redraws (mean of 291 to 297, spells and monsters' turns included) | 338.8 ms | 295.4 ms | 266.6 ms |
| a level change (16) | 2.69 s | 2.29 s | 1.46 s |
| a party block (member 0, 93 draws) | 130.9 ms | 108.7 ms | 104.5 ms |
| a message (54, both screens) | 110.5 ms | 92.5 ms | 72.5 ms |
| Load Game, from Yes to the view | 3.9 s | 3.4 s | 2.4 s |
| the portal's animation on level 2 | 19.0 s | 17.0 s | 15.5 s |
| character creation's session (its music's time) | 195.5 s | 160.8 s | 149.6 s |
| the title's menu after the LOADM | 9.44 s | 8.76 s | 8.32 s |
| the intro: the tower's marks 1 and 2, late by | 0.88, 1.30 s | 0.67, 0.93 s | 0.30, 0.76 s |
| the intro: the latest mark (16, after five pictures' loads) | 2.64 s | 1.90 s | 1.90 s |

Mark 16 waits on MAME's IDE, not on the copy (the same with the TFM reads). The main session's count of the camp's
boxes shot, not modelled, follows the timing (64, 62, 58); every shot taken is the model's. The start's screens:
`docs/img/start-loadm.png` (LOADM's title), `start-6809.png` and `start-6309.png` (the loading screen), `start-128k.png`
(BASIC's message on a CoCo 3 with 128 KB).

Proof: the full check on both machines (every screen of the main session, the scripts, character creation and the new
game, the exit test, the dungeon's sound, the intro's marks and sound), `scripts/n1.sh boot` on both and with 128 KB.
Not yet run on real hardware, and XRoar's 6309 is marked unverified by XRoar itself.

**After the host's second play (2026-11-30).** His notes, each reproduced in MAME where it could be (`scripts/n1.sh
repro`, lua/n1.lua N1_PLAY: the party or the monsters placed, keys and stick presses with the clock running, both
screens shot), and what came of them:

- CPU=6309 still said Motorola 6809: XRoar's 6309 powers up with W = $FFFF, and the test read W alone (poolrad's,
  which took W to be 0 after a reset; a real 6309 promises nothing either). boot1 now sets W (TFR D,W, which a 6809
  ignores) and reads it back. Traced in XRoar headless (`-trap pc=0x5000 -trap-trace-n`) on both CPUs.
- The spell book's garbled names: since N7b the panel (bank 9) took each name as a pointer from bank 2
  (r_spell_label), and read it with bank 9 mapped. It copies them now (r_spell_copy), and the rows are checked: rules
  test 143 (r_spell_rows) for each member's mage and cleric book at two levels, and a book of spells 1 to 6 put in
  for the test and given back (the fixture's books hold no names), against gNameTable (`tools/nrules.py sprows`, in
  the Scribe Scrolls part of the check).
- The spell book blinking: spanel drew both passes on one screen, as uion maps u_scr once and the second pass only
  changed u_scr; the view's flips then showed the panel and a compass in turn. Each pass maps its screen now. And the
  compass is not drawn while the panel is up, as DrawViewFrame (ovl4:1F51) skips DrawCompass while gFlag.
- The stray blue "KIMILOFIMMAROF": the level-up message, "<name> has gained a level of experience." The name went
  through, the rest was read in the wrong bank: r_name_msg (bank 3) printed a string its caller (banks 4, 6, 7, 8)
  passed. The same in r_status_effect's "is poisoned" and "is paralyzed". The name is now printed by k_name (the
  common bank) and the caller's string by the caller (K_NAME_MSG); r_status_effect takes a number. `tools/nrules.py
  split` now refuses a far call that pushes the address of its own bank's code or constants (the old code: twelve
  such calls found; `plant` plants one); a string passed through a wrapper's parameter it cannot see.
- The sound preference: the rules asked the state's copy of gSoundOn, which changes only when the game is saved; they
  ask the kernel's P_PREFS now, which Preferences toggles (as the PC's PlaySound and PlaySoundAtCell ask gSoundOn).
- Throwing: the view's upper half (ThrowMouseItem, 0ACD:0494, list 1b's last two nodes) was a later step's; now the
  carried item is thrown by gInventoryMember from gViewToCellPos[slot + dir * 4] (wall.c r_click_view). Seen flying.
- The attack's lag: the buttons were read once a pass of the main loop (ptr.asm ptick), and a press made and let go
  while the rules ran was lost; the PC's mouse driver keeps it. Now the vertical border's interrupt reads them each
  frame after the sound's work (n1.asm irq, pbtn) and keeps a press newly down in p_lat; ptick takes those with its
  own look (the interrupt kept out meanwhile, p_btn shared: a press is seen once, by the first look to find it down),
  where the pointer was drawn then (the stick read at the next look). The repro: test code 135 keeps the loop busy for
  21 s, a tap of 0.05 s in it; before, p_clk stayed 0; now 1 once the test ends. The first try failed the full check
  partly from the harness's own short presses (now held until the program takes them, lua/n1.lua spress) and the camp
  wait's race (now waits for c_cur and c_next).
- A crash the latch's timing exposed: mload (fx.asm) took a picture's sectors from its I_PSRC record unchecked. A
  stray icon (an item record past g_icon_pic's 100, or a picture of -1) named picture 115, whose record, past the
  table, held 0 sectors, which the card reads as 256: 128 KB from $A000 over the state, the rules and the kernel. The
  check's level 5 panel then crashed now and then on a level change (traced in MAME: the irq's jump into overwritten
  code). mfit (n1.asm, the fx bank has no room) refuses a picture past I_PICS's 51, or with no sectors or more than
  16; the item is not drawn. Not found yet: which step first wrote the stray icon (the garbage was the card's data,
  so it may itself be such a read).
- The alcove's scrolls drawn after both were taken: WallNicheAction changed the cell's list without the post the
  kernel draws the floor and the niches from (r_post); it posts now, as the floor's pickup does. (A post asked by any
  change of a cell's list, made by the kernel's loop between the rules' passes, was tried first: it ran in the middle
  of a portal's sequence and the check's portal sent the party to "level 79". The scripts' moves of items still post
  only where they did.) From the code: the repro's clicks did not reach a second take.
- The dagger shown as the rock: an inventory click on a hand updated the inventory's table, not the block's (the
  hands' icons), which the kernel draws the blocks from when the inventory closes; k_member now too. Seen in MAME.

**The 6309 in XRoar (2026-12-01).** the host's first play on XRoar's 6309: Pray for Spells stopped on the card's red
border (lfail), and the intro's first pictures came out skewed. MAME's `coco3h` passed every check, so the screen was
read from XRoar itself: its GDB stub stopped at the intro's second mark (o_mark, $2954), the shown set's four blocks
read through slot 2 and drawn with the palette (a scratch script). The 6809's and the 6309's screens there: different
with boot1's kernel patches, the same with the patches off (native mode on or off), the same with every patch but
`ide_read`'s. The 6309 reads a TFM's source byte, takes an interrupt that came before it stores it, and after the
RTI reads it again: from memory nothing changes, from the IDE's data register the byte is lost (XRoar's traces: the
FIRQ taken mid-TFM 148 times in a minute, X and W right each time; the extra read is not in the registers). The kernel
reads the card with the sound's FIRQ on, so each sector lost a byte an interrupt, the pictures drifted, and reading on
past a sector's end upset the card: the red border. The kernel's `ide_read` keeps its byte loop on the 6309 (native
mode still speeds it); the intro's six TFM copies are memory to memory and stay. After it, XRoar's 6309 draws the
intro's mark 2 as its 6809 does, byte for byte. Rule for later patches: no TFM from a device's register with
interrupts on.

### 4.10 Real hardware: the card beside HDB-DOS (N9a, 2026-12-01)

The emulators' card image starts at the card's sector 0. the host's SuperIDE card is HDB-DOS's (its 256 virtual drives
from the offset $052DDC = 339,420, drives 4 and 5 in use, NitrOS-9 below the offset), so the image cannot go there.
As the poolrad port's step 8.12 (played on this machine at the first try), the game takes a run of free HDB-DOS drives
and reads them itself (`docs/CARD.md` is the guide):

- The card's base. `src/kern/ide.asm`'s `setlba` adds CARD_BASEH:CARD_BASEL (the card sector of the image's sector 0)
  to every sector the kernel, boot1's copy and the intro read or write; 0 on the emulators' cards, the same bytes as
  before but for the helper (7 fewer). Every file's place stays the image's own (tools/card.py), so nothing else
  changes. boot1 checks that the directory's first name is GAME.BIN (`No game data at this card's place` if not).
- The Multi-Pak. boot1 selected the IDE's slot 1 for I/O and slot 4's ROM ($30), Quit Game both on 4 ($33): Disk
  BASIC's boot disk on the emulators. On the card the SuperIDE's slot for both (IDE_SLOT, default 1: $00), so Quit
  Game ends at HDB-DOS: MPI_RUN (boot1.asm) and MPI_QUIT (save.c), set by the build.
- `scripts/n1.sh card` (`make n1-card`): the whole build again in build/card with those constants (the slow parts'
  caches copied from build/n1), then `tools/ncard.py pack`: EOBIDE.IMG, the boot drive (BOOT.DSK, each 256-byte
  sector in the first half of a card sector, the HDB-DOS manual's layout) and the card image padded to whole drives,
  22 drives from IDE_DRIVE (default 210: poolrad's game has 200 to 205), and ide.env (the place).
- `tools/ncard.py` (after poolrad's `ide_card.py`): map (the drives in use, a free run), check (the card's size, drive
  4's directory where the offset puts it, the game's drives empty or an older build's), write (and read back), saves,
  pull (SAVE.DAT, SAVELV.DAT and the PC's EOBDATA.SAV by nsave.py export). An update keeps the card's saved game.

Proof: `make n1-card-check` (a build at card sector 130,851, $1FF23, past 65,536: the base's high byte and its carry) passed the whole check in MAME on a disk with the image there: 515 snapshots, none differing, the saves, the scripts, the title with no save, character creation, the exit test, the sound, the intro's 21 marks; the sectors before the image still zeros after. The real build (card sector 472,350) boots to the intro's mark 2 in XRoar on the 6809 and the 6309, its screen the standard build's byte for byte. The standard build (base 0) passes the whole check on both CPUs. `tools/ncard.py` on a fake 256 MB card laid out as the host's (drives 4 and 200 to 205 in use): map, check, write and read back, an update keeping a saved game, --fresh-saves, pull, the refusals (data in the run, another offset, a smaller card). Not proven: `LOADM"BOOT:210"` from HDB-DOS (no emulator has it), and anything on the CoCo itself.

### 4.11 Release 1.0: CoCo SDC and XRoar (2026-12-02)

the host called the port 1.0 and asked for two builds, CoCo SDC and XRoar; no floppies (the card image is 6.5 MB).

- **CoCo SDC.** `src/kern/sdc.asm` has `ide.asm`'s entries and reads and writes drive 0 by the SDC's command mode
  ($FF40 = $43, the command and status at $FF48, the sector number at $FF49, $80 and $A0 for a 256-byte sector read and
  written, the data by words at $FF4A). The facts are from the CoCo SDC's manual and NitrOS-9's driver (GPL: read, not
  copied). A card sector is two SDC sectors. The interrupts and the Multi-Pak are left as they are found: only a floppy
  controller in the same Multi-Pak would need more. `EOB.DSK` (`tools/sdcimg.py`) is one mountable file: a 35 track
  RS-DOS disk of 630 sectors with BOOT.BIN and AUTOEXEC.BAS, then the card image.
- **It starts by itself**, as poolrad's 1.3.0: SDC-DOS runs AUTOEXEC.BAS from drive 0 at power on. EXIT TO DOS and Quit
  Game cold start BASIC, which would start the game again, so they leave "EO" at $0E10 (3600), where BASIC's cold start
  does not clear it; AUTOEXEC.BAS finds it there, clears it and ends.
- **XRoar.** The IDE build (`build/n1`): BOOT.BIN and EOB.IMG, with launchers (`tools/pack/`). `-run BOOT.BIN` needs no
  disk controller.
- **What is given out holds no saved game.** CARD0.IMG has SAVE.DAT's room empty, LEVELS.TMP and SAVELV.DAT blank and no
  harness. The baked interface used to hold the fixture party's four faces, and the rules their numbers (`g_ports`):
  now the storages are blank and `r_party_boot` reads every face from the card. So the bytes do not depend on any save,
  and a clone with no `EOBDATA.SAV` builds the same release (`make dist-build`). `tools/distcheck.py` looks for the
  fixture in every file.
- **The debug keys are gone from play.** N and P changed the level wherever they were pressed (N2's, for the harness).
  They answer only when the harness has stopped the clock (K_CLK bit 0); P is the PC's Character Info again.
- **The version** (`VERSION`, 1.0.0) is on the loading screen. `docs/VERSIONING.md`, `docs/RELEASE.md`.

Proof (2026-12-02, the bytes of `build/dist`): the whole check passes in MAME on the 6809 and the 6309, on the IDE build
(which XRoar's folder is) and on the SDC build with `lua/sdc.lua`'s model of the SDC, which counts protocol faults (none);
`scripts/n1.sh auto` on both: RUN"AUTOEXEC" starts the game from EOB.DSK, EXIT TO DOS ends at OK, AUTOEXEC.BAS then stops
at once, and starts the game the next time. XRoar 1.12.1 with the folder's options boots EOB.IMG to the title, and a
sector written by the game is in the file. The intro takes 151.2 s from the SDC, 151.5 s from the IDE. The publisher's
rehearsal (2,903 private commits, 2,829 public ones) verifies clean, and `make dist-build` in that clone, with no saved
game, makes the same files byte for byte. `tools/distcheck.py`: 405 marks of the fixture, none found. Not proven: a real
CoCo SDC, and VCC.

### 4.12 Play without a mouse, and the members changing places (N9b, 2026-12-03)

the host asked how the PC's game is played without a mouse and what the CoCo lacked. Two things were missing: the PC's
keyboard mode (gMouseDisabled, ds:814A) and PickOrSwapMember (0ACD:0264).

- The keyboard mode. The PC's is on when it finds no mouse driver (src/E07C8.C) or when the camp's Preferences say
  "Mouse is OFF" (EOV1.C:1402). There is then no pointer; a frame in colour 0Fh marks gInventoryMember's place
  gCursorSlot (a hand of the party screen, DrawHandSlot 1547:07E7; any place of the inventory, DrawItemRow 0BD2:0917),
  GetCurrentItem and SetCurrentItem (0D1C:02DC, 0304) are that place, and HandleMapKey (0ACD:0D9D) takes the keys no
  node took: W, S, Z, A the frame (MoveKeyCursor), U UseItemSlot, D and T MoveListItem, G PickListItem, M
  ActivateWallAhead. All of it is in the rules (`mapkey.c`, `cursor.c`, `party.c`, `items.c`, `wall.c`, `camp.c`,
  `chargen2.c`) and the kernel (`ptr.asm` reads the keys alone and draws no pointer; `ui.asm uhand` and `inv.asm irow`
  the frame; `menu.asm` the button and no hover). The flag is low RAM $1FAE (K_MOFF, p_moff).
- The inventory's cursor draws its two places alone, as SetActionRow does (i_old, $1FAF).
- M on the title turns the mouse off or on: the CoCo's own. The PC asks its driver; nothing tells the CoCo whether a
  joystick or a mouse is plugged in, and without it a game could not be started and steered with nothing in the port
  but the keys (the pointer stays where the port reads, untested on a CoCo 3 with an empty port).
- QUIRK kept: ScribeScrolls' hover (EOV1.C:1162) looks at the pointer with the mouse off too; the PC's is at 0, 0 without
  a driver, so the CoCo's r_key gives 0, 0 (`campc.c`). A saved game loaded at the title with the mouse off keeps its
  carried item out of reach until the mouse is on again (EnterMapScreen 0ACD:0F72); one loaded in the camp puts it on
  the floor (LoadGame ovl3:15B9), as on the PC.
- The members changing places. The right button on a name strip, or SHIFT, ALT and 1 to 6 (the PC's shift F1 to F6),
  picks up a member: "Swapping" for its name, blinking every nine ticks (BlinkSelected 1414:0000), and list 4's nodes
  alone (K_SMODE 4: the names, and the rest of the party's side or BREAK to cancel, CancelMemberSwap 0ACD:0393); the
  next name changes the two records over (`swap.c`). No moves meanwhile: list 4 has none.
- Room. The saving and loading went to bank 13 (`savef.c`, read from the card into $3E when wanted), the rest of save.c
  apart: ShutdownGame to bank 3 (`save.c`; it must be in a block below $3C, which the ROM mode does not cover), the
  members dropped to bank 4 (`drop.c`), SortSpellSlots too (`sort.c`). docs/MEMORY.md section 30.

Proof. Level D's scene "keys" (`tools/nlevd.py`, `tools/levd/probe.c`): the decomp's port with the mouse off, 4 kinds of
record (HandleMapKey k, PickOrSwapMember m, CancelMemberSwap n, the mouse switched O), replayed by the host build, all
829,934 checkpoints of the run the same; the records of the mouse off that the goldens and playtests make are compared
now, not left out. In MAME (`N1_KEYPRESS`, `tools/nui.py` map_key, swap_members): a member picked up and put back, two
members changed over and back, the mouse turned off and on in the Preferences, the frame on the hands and in the
inventory (its quiver too), an item put down and picked up, M on the title: every pixel the model's.

Found on the way: a level's message came after leftover characters of an earlier one. ShowTextOp's colours end "02h 00h"
(the fill's colour 0) and `k_msg` stopped its copy at that 0, so the text code took it for the colour and the stale
byte after it for text. k_msg clears the byte after the end now (`rcom.asm`).

### 4.13 Character creation's buttons from the keyboard (N9c, 2026-12-05)

the host found character creation stuck without a mouse: nothing reached REROLL and the buttons beside it. The PC reaches
them only by their nodes' letters (the row definitions' keys, 206B:0000: R, M, F, K; P PLAY, D DELETE, O OK, B BACK), which
no screen shows, and its Keep key besides K is 61h, the keypad's 5, which the CoCo has not. The CoCo's own, with the
mouse off alone (with it on, the PC's as it was): a white frame on a button, in its node's box (`chargen2.c c_bframe`;
the icon drawn again as the frame leaves). ReviewRolledStats: the frame on REROLL, MODIFY, FACES or KEEP, the arrows
moving it, ENTER pressing it, a letter taking it to its button. RunCharacterPanel and ViewCharacter (`c_nav`): DOWN
from a lower box to PLAY (the four made) or to DELETE, LEFT and RIGHT between DELETE and OK, UP back to the boxes,
ENTER pressing the one framed. EditStatField: ENTER as OK. The code is in bank 16 (bank 15 had no room), one far stub.

Proof. The full check unchanged (character creation with the mouse on, every screen the model's). With the mouse off, by
hand: `scripts/n1.sh cgkeys` (`KEYS=`, lua/n1.lua N1_CGKEYS) played a whole party from the title with the keys alone,
the frame on each button in turn, REROLL, MODIFY, KEEP, DELETE, OK and PLAY pressed by ENTER, to "Entering game".

### 4.14 Reading an item's text (N9d, 2026-12-05)

the host put the Letter of Marque in a hand and nothing read it: UseItemSlot's class 11 (the Commission and Letter of
Marque, text 46, and the four scrolls of text, 47 to 50) was left to "N7" and never done, so the port returned having
done nothing. Now UseItemPanel (ovl5:1CDD) is `ending.c r_read_item`, beside WinnerPanel, whose window and MORE box it
shares: bank 13 read into $3E (k_camp op 26) by `items.c r_use_slot`, the inventory put away at once with the party's
blocks drawn (RestorePortraitPanel: `k_panel`, the kernel's `panel` called through kserv, as its loop does for i_req),
the spell panel closed, TEXT.DAT's string (the item's value) printed with MORE, then the foot below the view from the
hidden screen, the message window emptied, every block and the view drawn again. Button 2 on a hand or U (the cursor's
place, in the inventory too) reaches it.

Its first full check found an older fault. Growing bank 1 by the new case moved what a joining NPC's items copied: the
event panels' pool (gCharPool, PANELS.DAT after TEXT.DAT, `tools/nrules.py panels_dat`) was on the card in the PC's byte
order, and AddPartyMember (`panels.c add_member`) copies a record into the 6809's state as it is. Every word and long of
the record was reversed: the items' numbers (Taghor's 36, 41 and 43 read as 9216, 10496 and 11008, so `r_copy_item` copied 14 bytes from
wherever that pointed), the experience, effectFlags. Before, the bytes copied happened to make a drawable icon; after,
an icon past the table (70h) drew a shape of no sense over the hidden screen's foot, which the next panel copied into
view (the portal's shot, 407 pixels). Found with MAME write taps on the screen's pages: `ushape` from uhand, the
member's P_ICON. The card's copy now has the save's order (`nsave.CHAR_FIELDS`, as `tools/nsave.py` converts a saved
game); the host build's copy (`gpanel.c g_pdat`) keeps the PC's.

Proof. Level D: 830,138 checkpoints, none different (class 11 answers 0 now, as the decomp's after the panel). The full
check on the 6809 and the 6309, every snapshot the model's; Armun's panel's script pixels, not modelled, went from 904
to 619 (the garbage had been counted with them), and the joined members show their own items. By hand: `scripts/n1.sh
repro` with the mouse off, I, the cursor on Kimil's letter, U: the letter over the view in two pages with MORE, the
party's blocks beside it, the view back after.

### 4.15 The keyboard's queue (N9e, 2026-12-05)

the host found the keys clumsy: a key pressed while the game drew a step, opened a door or ran a monster's turn was often
not taken, and he had to press it again. Every key was read where the program looked for it, once a pass of its loop
(the kernel's `scan` for the moves, a column read for SPACE, `inv.asm pkey`'s matrix copy for the rest): a press made
and let go between two looks, which a pass of several frames leaves room for, was never seen. The PC's BIOS keeps a
buffer of the keys as they go down, so the original never loses one.

Now the vertical border's interrupt reads the matrix every frame (`inv.asm kscan`, in the inventory's page, called with
that page in the block window: its code is position-independent and its data in low RAM, `inv.inc` `kb_q` and after,
$0FD3 to $0FFF, the room the view's map leaves) and queues each key newly down, as its row * 8 + column with SHIFT and
ALT as they were then (16 entries; a full queue drops the key). `pkey` takes the next one when the rules have taken the
last (`K_KEY` empty, as the PC's buffer waits): a key for the nodes as before, or one of the kernel's own (the arrows,
F1, F2, SPACE, N and P), which it leaves in `kk_ev` for the loop's moves. A move key held repeats 10 frames after its
act ended, while `kscan`'s matrix still shows it down. FlushKeyBuffer (`rules.h K_FLUSH`) empties the queue too. In the
kernel `kscan` overran its space by 203 bytes, so it went to the inventory's page (4 bytes left there), and the
kernel's `scan` and SPACE read went away (45 bytes left). A full look costs some 750 cycles a frame: irq first reads
every column at once and calls `kscan` only while a key is down or was at its last look (`kb_any`).

The full check found two things in the harness. It pressed N again when a level's load outlasted its press's look;
the second press, lost before, now changed the level once more (the scripts' check found every second level wrong):
`lua/n1.lua nextlvl` waits for the level to change. And a Cone of Cold the bursts' check stops at pass 3 ends 29.54 s
later, against a wait of 30 s: the full look every frame made it 30.36 s and the next cone found the rules busy. The
wait is 60 s now; with the look skipped while no key is down the cone takes 29.58 s.

Proof. `scripts/n1.sh repro` with the clock running: four taps of F2 about 0.1 s apart turn the party four times (the
fourth queued while the third's view was drawn); three taps of RIGHT take three steps; RIGHT held 1.5 s takes five
steps and none after it is let go, as before. A key held from the title is no press (`iinit` takes every key as down).
The full check on the 6809 and the 6309: every snapshot the model's, the scripts on the twelve levels the host build's.

### 4.16 The left port's button (N9f, 2026-12-05)

the host plays with two one-button joysticks: the one in the right port moves the pointer and its button is the left
button; the PC's right button (use an item in a hand, pick up a member to move) was to be the button of the other, in
the left port. Only the right port's two buttons were read (`pbtn`: PA0 and PA2), so it did nothing; he saw the compass
change without the party turning, which the harness did not reproduce (in MAME the left port's button changes nothing
on the current build). Now `n1.asm pbtn`, `cptr.c` (the title's and character creation's pointer) and `title.c` read
all four lines: PA0 the left button, PA1, PA2 and PA3 the right. The keyboard's rows these hold low in every column
were already left out (`kscan`, `pkey`). Two bytes of the kernel (43 left).

Proof. `scripts/n1.sh repro` (`lua/n1.lua`'s `q:L1`, the left port's button 1, new) with the pointer on Kimil's dagger:
the hand is used and greys, the dagger thrown, as button 2 of the right port does.
The full check on the 6809 and the 6309 (562 and 558 snapshots, 267 clicks by the right port's buttons): every
snapshot the model's, the scripts on the twelve levels the host build's. The controls (`CONTROLS.txt`, the handout,
still one page) say it.

### 4.17 The title's credit (N9g, 2026-12-05)

the host asked, after playing 1.2.0 on his CoCo, for the version and the port's author on the title screen in the menu's
letters, as the poolrad port's credits name them. It is a DEVIATION from the PC's screen: `Version X.Y.Z - CoCo port
by episcopus`, centred in the menu's style (DrawShadowText, colour A 0Fh, the shadow 0Ch) on lines 0 to 7. Below the
menu there is no room: its outer frame runs to line 194, leaving five lines, and the 8 by 8 font needs seven; lines 0
to 7, above the picture's frame (from line 8), are the only band of eight free across the screen (the glyphs use their
rows 0 to 6, the shadow row 7). `tools/nstart.py credit` makes the text from `VERSION`; `tools/nrules.py` writes it
into `gtitle.c` as `g_credit` (bank 14, 188 bytes left); `title.c t_title` draws it each time the title's picture is
read, and the model (`nstart.py menu_page`) has it, so every title shot the check takes proves it.

Proof. The full check on the 6809 and the 6309: the 14 title shots (the menu each way, the M key, the pointer, the
message of a load with no saved game) the model's to the pixel, every other snapshot the model's, the scripts on the
twelve levels the host build's.

## 5. How each piece is proven

The project's rule holds here: evidence or it did not happen, and tools write the verdicts.

| Level | What | Tool |
|---|---|---|
| A | the baker's model of a screen equals the host port's screenshot | `tools/viewref.py` (walls: three of the walk playtest's shots the same pixel for pixel, six more differ only by the 93 to 98 pixels of the pointer) |
| B | the baked tables draw the model, everywhere | `tools/nbake.py check` (level 1: all 4,096 views, every cell and facing, the same) |
| C | the CoCo draws the baked screen | `scripts/n1.sh check`: booted from Disk BASIC in headless MAME; every snapshot compared with the baker's screen pixel for pixel (67 of 67 the same: a walk of 26 keys and 40 places over the level) and every move with the decomp's rule (`StepIfOpen`) |
| D | the rules: the native rules' host build beside the decomp's port, on the playtests and goldens, state compared at checkpoints (party, maze, monsters, items) | `tools/nlevd.py all`: every call of a native rule's function in the probed port (7 goldens, 19 playtests, 8 monkey runs, level D's scenes) made again on the host build, the answer and the state after compared (N5b6: 237,019 checkpoints of `RollDice`, `MemberIs`, `HealCharacter`, `ItemClassAllowed`, `CanUseHand`, `ScanListItem`, `SetMouseItem`, `SwapSelectedItem`, `ComputeArmourClass`, `ApplyItemEffect`, `UseItemSlot`, `UseSelectedItem`, `EatFood`, `ClickFloorItem`, `RebuildItemList`, none different); `tools/nrules.py`: the host build against the decomp's `RollDice`, the CoCo's dice and party check against the host build |
| E | play: the host playtests' scripts played on the CoCo build (as `ports/coco3`'s `playtl.py` does), screens against the baker's model | to build (N4 on) |

## 6. Milestones

| Step | What | Done when |
|---|---|---|
| N1 | the 3D view's walls, natively; walking level 1; the two palettes and the split (section 4.1) | done |
| N2 | the whole view: decorations, doors and their animation, items on the floor, the compass; all twelve levels baked (five wall sets); the level pack read from the card on a level change; stairs | every view of every level equals the model; the model equals the host's shots (decorations, doors, items included). Done so far: N2a, the walls of all twelve levels (4,096 views each against the model), `LEVELS.PAK` and the engine's loader, N and P for the stairs until the scripts (N6); N2b, the wall decorations as overlay blocks (section 4.2), every view of every level against the model, the model against the host's shots; N2c, the doors as sprites in all their states, the same proofs and the door states in MAME on levels 1, 4, 8 and 10. N2d, the compass (DrawCompass's icons baked per facing, drawn when a screen shows another) and SPACE to open or close the door ahead through its five states; the program moved to $E000 (7.5 KB). N2e, the items on the floor (DrawSlotItems: the cell rings in item order, the places, sizes, jitter and the door clip) as sprites, from a new game's ITEM.DAT, the model equal to the host's shots with the save's items. N2 is done but for the stairs (N6) |
| N3 | monsters in the view: pictures pre-scaled and pre-mirrored, masked blits; their records and movement | views with monsters against the host's. Done (section 4.3) but the movement, which is the rules' (N5) |
| M2 | the memory plan's view changes (`docs/MEMORY.md`): decorations as sprites, monsters mirrored while drawn, one window | done: every level at most 34 pages, the same proofs |
| N4 | the interface: portraits, panels, text and fonts, the pointer (save-under on two screens), the mouse and joystick, the inventory and character screens | the playtests' menus and screens on the CoCo against the host's. Done so far: N4a, the party blocks; N4b, the message window; N4c, the pointer and the mouse; N4d, the inventory; N4e, the character information; N4f, the camp menu's frames and buttons (section 4.4) |
| N5 | the rules: characters, items, combat, spells, monsters' turns, in native C, with the host build beside the decomp's port | level D passes on the goldens and playtests. First N5.0, the compiler bake-off (section 4.5): CMOC chosen, with its GPLv3 runtime. N5a: the banks (common and switched, farcall), the game state's pages, the kernel's services from C, the page budget; the dice and the first party rules; level D's tool (`tools/nlevd.py`), every checkpoint the same. N5a is done. N5b (section 4.5's table): N5b1 done, the saved game as the state and the kernel's tables from it; N5b2 done, the carried item; N5b3 done, the hands; N5b4 and N5b5 done, the inventory's places and the eat box; N5b6 done, the floor. N5c done: the clock and the timed effects. N5d done: the monsters' turns. N5e's rules done: the party's blows, things in flight (not yet drawn while they fly). N5f's rules done: the spells; the spell panel done. N5g done: the camp's memorizing, praying and resting. N5h done: things in flight, bursts, the cone, the flashes and the flames drawn. Lists 2a and 3a done: the spell panel with the inventory or the information up. N5b7a and N5b7b done: the keys through the nodes, the camp's keys. The mouse off (N5b7c) is N9b |
| N6 | the level scripts (Westwood's bytecode, 26 opcodes), timers, level state | the scripts' effects equal the decomp's on every level. Done (2026-11-28): N6a to N6d (section 4.6) |
| N7 | camp, rest, saves (native; a host tool imports a PC `EOBDATA.SAV`), character generation | a save from the PC loads and plays the same. Section 4.7's steps: N7a done, the camp's Game Options (Save Game, Load Game, Drop Character, Quit Game); N7b done, Scribe Scrolls; N7c0 done, the harness's checks to a card overlay; N7c1 done, the event panels' rules; N7c2 done, the NPC pictures; N7c3 done, the faces from the card; N7c4a done, the portals' animation; N7c4b done, the ending; N7d1 done, the title; N7d2a done, character creation's pickers; N7d2b done, a member made; N7d3 done, the new game; N7d4 done, the pointer on the start's screens; N7e done, the exit test (a PC save loads and plays the same on the CoCo, the CoCo's save loads in the PC's game: `tools/nexit.py`). N7 is done (2026-11-30) |
| N8 | sound (the speaker effects on the DAC, `../coco3/docs/SOUND-STUDY.md`), the intro and the ending (cold, packed) | listened to by the host. Section 4.8's steps: N8a done, the dungeon's sound (the speaker's songs, the timer shared with the split, the game's calls); N8b done, character creation's music and clicks (the Tandy design mixed on the DAC); N8c done, the intro (INTRO.EXE's calls replayed, its Tandy sound with the noise). N8d done, the AdLib's own music in the intro and character creation, listened to by the host on the CoCo 3 (2026-12-02). After his first play: the start's screen and the 6309's native mode and patches (section 4.9) |
| N9 | real hardware: HDB-DOS on the SuperIDE, XRoar's and the CoCo's GIME revisions | played on the host's CoCo 3. N9a done: the card beside HDB-DOS (section 4.10, `docs/CARD.md`). N9b done: play without a mouse, the members changing places (section 4.12). N9c done: character creation's buttons from the keyboard (section 4.13). N9d done: reading an item's text; the NPC pool in the 6809's order (section 4.14). N9e done: the keyboard's queue (section 4.15). N9f done: a joystick in the left port as the right button (section 4.16). N9g done: the version and the port's author on the title (section 4.17) |
| 1.0 | the first release: the CoCo SDC and XRoar builds, the version, the repository ready to publish (section 4.11, `docs/RELEASE.md`) | published with the port video |

## 7. What carries over from ports/coco3, and what does not

Carried over: the boot loader (`src/boot/boot1.asm`: Disk BASIC loads it, it reads `GAME.BIN` and `START.IMG` from the
card into physical memory), the IDE driver (`src/kern/ide.asm`), the card image (`tools/card.py`), the colour work
(`tools/palset.py`, `tools/gime.py`, the palette decisions), the input driver (`src/engine/input.asm`: keys, joystick,
the vertical border's clock; N4), the MAME and XRoar workflow, the playtest harness's approach, the C64 study, and every
lesson about CMOC (`tools/bytecheck.py`, `tools/cmoccheck.py`).

Left behind: `tc2c --profile coco`, the arena and its accessors, the code banks' trampoline and pool, the pager, the
PC's drivers and the converter. `ports/coco3` stays as it is: it is the proof that the decompiled game runs on the
CoCo unchanged, and the reference for anything the native port gets wrong.

## 8. Decisions (the host, 2026-11-24)

- **D1, the rewrite.** Go native, as above. `ports/coco3` stays playable and frozen after C13.
- **D2, the rules' language.** C for CMOC with a host build, proven against the decomp's port; assembly for what a
  profile says is hot.
- **D3, saves.** A native save format, and a host tool that converts a PC save both ways.
- **D4, the art.** The VGA art through the GIME's colours, not redrawn, with three amendments: a palette chosen for
  each level (its wall set and its monsters) rather than one for the game; a mid-screen palette split, so that the
  interface from the compass down has colours of its own and takes none from the view; the interface panels in solid
  colours, never dithered. Section 4.1 is how.
- **M1 to M4, memory** (`docs/MEMORY.md` section 6). The game runs on a 512 KB CoCo 3 with a 6809; a 6309 (its
  native mode) and 2 MB are used when present. The view's three changes (done), the cold code from the card, the
  other levels' state on the card.

## 9. Risks

- The rules are the bulk of the work (the game's 43 C units are 128 KB of x86 code, `../coco3/docs/PHASE-C5.md`). The host build and the decomp's
  port side by side make each rule provable on its own, which is what keeps this tractable.
- Memory: monsters at three distances and two facings, pre-scaled, are the largest unknown in a level's pack. N3
  measures it before anything depends on it; a mirror table at blit time (nibble swap) halves it if needed.
- The pointer on a double-buffered screen needs its save-under on both screens.
- The palette split depends on the GIME's timer: the four guard lines absorb a line either way (section 4.1), but
  XRoar and the 1986 and 1987 chips on real hardware must each be checked (N9, earlier in XRoar).
