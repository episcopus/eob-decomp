# The native CoCo 3 port of Eye of the Beholder: a history

A log of what was done, decided and measured, in order, kept as the raw material for a video, as
`../coco3/HISTORY.md` is for the translated port. Technical detail lives in `docs/`.

## Why a second CoCo 3 port (2026-11-24)

The translated port (`../coco3`) reached a playable game on 2026-11-23 and then got faster step by step: a turn from
26 to 34 seconds down to 7.4 to 7.8, a saved game's load from 790 seconds down to 173. Each step removed a real hot
spot and gave 10 to 30 %. the host's question: are these diminishing returns, and should the game be rewritten for the
CoCo 3, as Jackasser's C64 port rewrote it for the C64?

The assessment (`docs/PLAN.md` section 1) says yes. What is left in a turn is the design of a translation: the PC's
1 MB memory reached through accessors and paged to the card, the view composed at 8 bits a pixel and converted, the
level's art unpacked, mirrored and scaled every frame, 269 KB of compiled code in 27 banks. The translation exists to
keep those things, so it cannot remove them. The C64 port takes a step in 0.18 s on a slower CPU; that is about 40
times better than the translation, and the translation's curve flattens long before.

The native plan: bake everything that does not depend on play on the host, in the GIME's own form; write the engine in
6809 assembly; write the rules anew from the decomp, for the 6809, and prove each against the decomp's own host build.
The decomp is what makes this different from the C64's rewrite: every rule, table and picture is known, and there is an
oracle to compare with.

## N1: the view, natively (2026-11-24)

Before committing to the rewrite, its hardest promise was measured: the 3D view, which is 93 % of a turn in the
translated port.

EOB's view is not 3D. It is a 22 by 15 grid of 8 by 8 blocks, filled by 25 placements of hand-drawn wall pieces at
fixed places (`BuildViewBlockMap`). The baker (`tools/nbake.py`) runs the decomp's two functions as a model, then
bakes each placement, for each wall set and each of the floor's two mirror parities, into runs of finished blocks: 32
bytes each, already composed, mirrored and dithered into the level's 16 colours. Level 1's walls become 2,510 blocks
(80 KB) and 18.6 KB of runs. On the CoCo a redraw is a map of 330 block numbers and 330 copies of 32 bytes; the whole
program is 1,146 bytes.

The proof has three links. The model against the host port's screenshots: three of the walk playtest's shots are the
same to the pixel, six more differ only by the mouse pointer (one shot has rubble and items in front, which N1 does
not draw yet). The baked tables against the model: all 4,096 views of level 1, every cell and facing, the same. The
CoCo against the baked screens: booted from Disk BASIC in headless MAME, walked and set down at 40 places over the
level, 67 screens, all the same to the pixel, every move as the decomp's `StepIfOpen` allows.

![The translated port's host build and the native CoCo build at the same place](docs/img/n1-host-vs-coco.png)

The number: a key to a new view on screen in 80 ms on average (67 to 83, the wait for the vertical sync included),
where the translated port takes 7.4 to 7.8 seconds. About a hundred times faster. The first view is up 6.4 seconds after
`LOADM`, with all of level 1's view data read from the card.

![Four of MAME's screens](docs/img/n1-mame.png)

Open after N1: the 16 colours were chosen from views and the empty play screen, without portraits, and the bricks'
dither is coarse; they will be chosen again when the screen is complete (N4). Next is N2: the rest of the view and all
twelve levels.

## The colours: a palette per level, and a second one below the view (2026-11-24)

the host accepted the plan's four proposals and changed the fourth: use the GIME's colours as far as they go, a palette
for each level instead of one for the game, a palette swap in the middle of the screen so that the interface from the
compass down has colours of its own, and panels in solid colours, never dithered.

The screen now has two palettes a frame. Five registers are shared by both and by every level: the panels' black,
blue and lavender, and a navy and a grey for the marble. Above the split, the other eleven are the level's own, chosen
from its views; below, they are the interface's, one set for the game (its colours are the same in every level's
palette file). Every panel pixel is its nearest colour: frames, buttons, compass and text box are solid. The slate
marble is the one thing still dithered, from the shared registers only, because no GIME colour is near it: solid, it
turns into black with grey streaks. It is a one-line switch if the host wants it solid.

The swap: the vertical border's interrupt puts the level's eleven back and starts the GIME's timer, which counts lines;
the timer's interrupt writes the interface's eleven. The four lines under the view use only the shared registers, so
the write can land anywhere in those four lines and nothing on screen changes while it happens. Finding the count
took two surprises in MAME: the tap that was to log the raster line found that every other frame had no split at all
(writing the timer's high byte restarts it with the low byte, which the last interrupt had cleared: the low byte goes
first now), and the first count landed three lines late. Swept from 176 to 183, the counts 179 to 182 all give the
baker's screen exactly; the program uses 180.

The proof is as before: all 4,096 views of level 1 through the new palette equal the model, and in MAME the 67 screens
of the walk and the 40 places equal the baker's, pixel for pixel, each line through the palette of its band. The
redraw is unchanged at 81 ms on average.

![The split screen in MAME](docs/img/n1-split-mame.png)

## N2a: all twelve levels, and a level in under a second (2026-11-24)

The baker now does every level. All five wall sets go through the same tables: on each of the twelve levels all
4,096 views (every cell, every facing) drawn from the baked runs equal the decomp's model, with no change to the
method. A level's walls take 75 to 97 KB of finished blocks and 14 to 20 KB of runs; with its tables a level's pack is
120 KB (brick, drow, Xanatha) or 136 KB (blue, green). The twelve packs are one file on the card, `LEVELS.PAK`,
1.5 MB.

The engine reads a pack with the IDE driver straight into the physical blocks the first level came in, through the
same 8 KB window the blitter reads blocks through, and then shows the new level's first view and its colours on the
same frame (the interrupt now reads the palettes from copies, so the level loading underneath the screen does not
change what is on it). Until the level scripts exist (N6) the stairs are two keys, N and P. In MAME a level change
takes 0.85 s from the key to the new level on screen (0.79 to 0.92 over 16 changes); the translated port takes
minutes. The check walks the first level, then steps and turns on each of the other eleven and back: 107 screens,
each the baker's to the pixel, on the level the program says it is on.

Levels sharing a wall set get the same eleven colours for now, since their samples are walls alone; they will differ
once decorations and monsters are in the samples.

## N2b: decorations (2026-11-24)

The notices, levers, niches, the rubble and the stairs are decorations: hand-drawn shapes cut from a picture per
level (`brick1` to `brick3`, ...) by the records of the wall set's `.DAT`, chained to wall types by the level's
script, drawn by `DrawSlotDecorations` for each of the 18 view slots, farthest first, clipped to the columns no
nearer wall hides. `tools/nslots.py` transcribes the loader, the span and the drawing. Checked against the host
port's screenshots, the model drew a black wedge where the host showed a sconce: a shape's transparent colour
turned out to be VGA colour 0, not the cutter's code 0 (the driver translates the code and tests the colour).
With that, every decoration in the door-lever and walk playtests is the host's pixel for pixel; what still
differs is the floor items, the doors' leaves and the pointer.

The CoCo draws decorations as overlay blocks: since the clip is in whole 8-pixel columns, everything a slot's
decoration draws can be baked block by block, with a mask. The engine computes each slot's span with the decomp's
own two tables, keeps the overlay entries in it while it builds the map, and after the walls' blit lays each
block over the screen (`AND` the mask, `OR` the pixels). All 4,096 views of each of the twelve levels equal the
model, and in MAME all 107 screens of the check equal the baker's, 40 of them with decorations. A planted fault
(the span ignored) makes 147 of 1,024 views differ, so the check sees what it should.

The palette per level now counts the decorations: views are sampled with them drawn, plus every shape's pixels.
The three brick levels no longer share one palette, and the rubble's light grey has a register of its own.

The redraw is 88 ms on average (75 to 157 with the rubble's big overlay); a level change is 1.27 s, the packs
being about 200 KB with their decorations.

![The rubble at the start, in MAME](docs/img/n2-decor-mame.png)

## N2c: doors, and a sprite blitter (2026-11-24)

A door is a wall type (its frame is in the walls) plus a leaf that `DrawSlotDoor` draws in one of four ways,
one for each group of levels: the brick doors lift, the blue ones slide apart in two mirrored halves, the drow
ones lift in front of a back panel (a web, with its spider), the green ones split like jaws. A door opens by its
wall type stepping through five values. The model transcribes it with its clips and its quirks (the second door
style reads the first's button places; on level 12 the row clip reads one byte past its table), and it matches
the host's door-lever playtest: the closed door the party walks up to, pixel for pixel, and the open one after
the lever.

The first try baked the doors like the decorations, as overlay blocks, and the packs grew by up to 115 KB: the
leaf moves by a few lines at each step, so nothing repeats. Level 2 no longer fitted in memory, and monsters
are still to come. So doors became sprites: each shape stored once, masked and dithered, and drawn at run time
by a clipped blitter, from commands the baker writes for each slot and door type (which sprite, where, inside
which clip). The commands go into the same ordered list as the overlays, so everything is drawn in the decomp's
order. All views of the twelve levels equal the model; a planted fault (the door's row clip ignored) makes 35
of 2,048 views differ. In MAME the harness sets a door through its five states on levels 1, 4, 8 and 10: 127
screens, all the baker's.

![The four kinds of door, closed and open, in MAME](docs/img/n2-doors-mame.png)

## N2d: the compass and the door key (2026-11-24)

the host liked the look: the dithered view and the compass. The compass now turns. `DrawCompass` draws three
icons cut from `DECORATE` over the play screen; their transparent pixels are the same in all four facings,
so a facing's compass never shows a trace of the one before, and each can be baked as three small rectangles
of the screen in the interface's solid colours (1.9 KB for all four). The program copies them into a screen
when that screen shows another facing.

SPACE opens the door straight ahead, or closes it: its wall type steps through its family's five values, a
view drawn at each step, as the PC's doors move. Who may open which door (buttons, levers, locks) is the rules'
business, later.

The program outgrew the 4 KB it had at $1000 and moved to $E000, the 7.5 KB where Disk BASIC kept its copy of
the ROM. The MAME check now also opens and closes a door on each of four levels: 135 screens, all the baker's,
the compass at every facing the walk turns to.

## N2e: items on the floor (2026-11-24)

Items are the first thing in the view that moves at run time: the party will pick them up and drop them. So they
are not baked into the view; the program draws them. A cell's items are a ring the game rebuilds in item order,
and `DrawSlotItems` walks it from the oldest; where each lands comes from tables by the party's facing, the view
slot and the item's quarter of the cell (or a wall niche), its size from the slot's row, then half its width
off, its height off and a jitter by its number. In front of a door the item is clipped to another slot's span
and lifted four lines. The model reads the items from the save the host's playtests start from, and with them
the start shot differs from the host's by the mouse pointer only, and the shot at the door with the skeleton not
at all.

On the CoCo each picture a level's items use is a masked sprite at its four sizes, and the item step emits
sprite commands into the same ordered list as the decorations and doors. To keep memory, an item's sprite is
dithered from its own top line rather than the screen's, one copy instead of two; the reference rendering does
the same, so the proofs still compare exactly: every view of every level against the model, a planted fault
(items a line low) caught, and in MAME 135 screens, 42 with items in view, all the baker's.

Memory was tightening, so the boot changed: `START.IMG` holds only the two screens, and the program reads level 1
from `LEVELS.PAK` like any other. That frees the six physical blocks boot1 runs in and six more, 44 in all for a
level's blocks and sprites; the largest level uses 31.

![The start, with the rocks on the floor](docs/img/n2-items-mame.png)

## N3: monsters (2026-11-24)

Monsters are the view's last and largest piece: two kinds per level, six pictures each (front, back, two sides
that also serve as walking steps, two attack swings), shrunk once or twice by the game itself for the second
and third rows of distance, mirrored for some facings. The model transcribes the three loaders, the shrinking
routine (run on the shape's own bytes, its quirks and all) and `DrawSlotMonsters`.

No playtest showed a monster up close, so the proof needed new pictures from the host port. A small tool edits a
copy of the fixture save: the party at the start facing east down a corridor, and the level's monster records
replaced by a scene. The first shots were taken three seconds after the load, and the kobolds had walked up to
the party by then: monsters marked as standing still move all the same. Marked never alerted and shot 0.6
seconds after the load, they stay put, and the four scenes (kobolds in every place and facing, leeches, the
other walk phase, both attack swings) are the host's to the pixel, mouse pointer aside.

On the CoCo they are sprites again, the same blitter as the doors and the items. Stored as full rectangles with
masks and mirrored copies they would have taken up to 190 KB a level; stored line by line, only the span of each
line that is drawn, 116 KB at most, which fits. The doors and items got smaller with the same change. Each level's
colours now count its two monster kinds, so the kobolds' skin and blades have colours of their own.

All 4,096 views of every level equal the model with its monsters where the level file puts them, and in MAME the
harness also plays the four host scenes on the CoCo: 139 screens, all the baker's. The redraw is 114 ms on average.

![The host port's scenes above, the CoCo's below](docs/img/n3-monsters.png)

## The memory plan (2026-11-24)

With the view complete, the fullest level's pack takes 48 of the CoCo's 64 pages; with the two screens and the
program, six pages are left for the interface, the rules, the state and sound, which need about eighteen.
`docs/MEMORY.md` measures where it goes and what can be freed: decorations drawn as sprites instead of pre-composed
blocks (half their size), monsters mirrored while drawn instead of stored twice, one window for the piece runs
and the lists. Together they take a level from 48 pages to 34 at most. The rules' code that runs every turn
(60 to 80 KB, estimated from the decomp's 76.5 KB of resident x86) goes in 8 KB banks that share the four
slots the renderer uses only while it draws; the code used rarely (character creation, camp, saves) comes
from the card into a 16 KB area, as the PC game's own overlays did; the other levels' changes live on the card,
as the PC's `LEVELS.TMP`. The plan fits 512 KB with two pages to spare on the worst level and uses 2 MB, where a
CoCo has it, as a cache.

## M2: the view made smaller (2026-11-24)

the host agreed to the memory plan and answered its question: his CoCo 3 has 512 KB and a 6809, and that is the machine
the game must run on; a 6309 and 2 MB are welcome when present, never required.

The three changes are in. Decorations are sprites now, like the doors: each shape stored once at the line parity it is
drawn at, a slot's list the decomp's own draws as commands. Before, every draw had been pre-composed into 8 by 8
blocks at its place, so a torch seen from three slots was stored three times over; the blocks and their blit are
gone, and the program got smaller. A monster's mirrored frames are no longer a second copy: the sprite blitter draws
the line backwards, each byte's two pixels swapped through a 256-byte table. That turns the dither around across the
shape too, so the reference says so (a second bit beside the line's parity), and the proof is exact still. The piece
runs and the lists share one window, sized to what they hold. Packing the sprites largest first saved three more
pages on the worst level.

Every level now takes 28 to 34 of the 64 pages, where the fullest took 48: room for the rules, the state, the
interface and the sound. All 4,096 views of each level equal the model, three planted faults are caught, and the 139
MAME screens are all the baker's, mirrored monsters among them. The redraw is unchanged at 114 ms; a level change
went from 2.1 s to 1.6, because there is less to read.

## N4a: the party on screen (2026-11-24)

The interface starts with the six character blocks on the right of the play screen: name, portrait, the two
hands with what they hold, hit points, a frame that changes with spells and poison. The decomp draws them from a
dozen small routines; a subagent transcribed them into a model and the model drew the fixture party exactly as
the PC game does, to the pixel. Two small surprises: whether hit points show as numbers or as a bar is a
preference saved in the game file, and the game's small font has no lower case (its lower-case letters are
copies of the capitals).

On the CoCo the blocks are not pictures baked ahead: they show the rules' state, so the program draws them as the
PC does, from the game's own shapes and font, converting colours as it draws. A portrait above the split takes
the level's colours, as the view does, so on the drow levels, whose palette is purple and grey, faces come out
yellowish; the panels stay clean and identical everywhere. The harness writes seven made-up party states into the
program's memory (a dead member, an unconscious one, poison, the bar graphs, every label a hand can show, the
frames of spells, a third row of members across the palette split), and every screen is the model's.

Drawing four blocks takes half a second, so a level change draws them once and copies them to the other screen.

![The PC game's screen, the CoCo's on level 1, and on level 8](docs/img/n4a-party.png)

## N4b: the message window (2026-11-25)

The strip of text under the view is where the game talks: "You can't go that way.", what was picked up, what hit
whom. The PC draws it with a small text console: word wrap, a few control codes for colours and columns, and a
scroll of one line when the third line is full. Every step the party takes prints an empty line, so the window
scrolls as you walk, which is why the PC's message window empties itself after a few steps.

The console was transcribed into the model first and proven against the PC game itself: the host port walked the
same 26 keys the CoCo's test walks, by clicking the arrow buttons, and the model's window equals the PC's after
every one of them, scrolls included. On the CoCo the same two routines draw the text on both screens, and the
MAME check now compares the message window on all 153 of its screens, plus seven test strings the harness has the
program print: a long message wrapped, the colour codes, a word too wide for the window, columns and padding.

The program at $E000 was nearly full, so this code is the first to live elsewhere: in the last 2 KB of the
interface's data page, which is mapped whenever the interface draws anyway. The build moves it there from the
program file. A step's scroll takes 33 ms; a blocked step's message about 80 to 110. Making it fast showed that
the fill routine under every panel spent 40 cycles a byte; it now spends 14.

![The PC's message window and the CoCo's after the same walk, then the CoCo's after the test strings](docs/img/n4b-messages.png)

## N4c: the pointer and the mouse (2026-11-25)

The PC game draws its own mouse pointer, the arrow from the item icons' sheet, and every click goes through one
routine that offers it to the screen's hit boxes in order: the 3D view, the six character blocks, the camp
button, the floor spots, the faces, the hands, the name strips, the six arrows, the throw areas. Each box has a
callback, and the callback's answer decides whether the click goes on to the next box. That is how one click on
a face both selects the character and opens the inventory.

The model reads the 38 boxes straight out of the game's data and walks a click through them the way the
decomp's dispatcher does. The pointer was proven against the PC game first: clicks at seven empty places,
including against the right and bottom edges where the arrow is cut off, and the model's arrow equals the PC's
in every shot.

On the CoCo the mouse is the right joystick port, so a joystick or a Color Mouse works: 64 steps an axis, five
pixels across and about three down. The pointer is drawn on the screen being shown, with what it covers saved,
and jumps to the other screen at every flip so the view can be drawn underneath it. In MAME the harness moved
the stick and pressed the buttons 44 times, once in every box and at places with no box; each click reached the
boxes the PC's rule says, and the arrows walked the party. All 197 screens match the model, pointer included.

Drawing the arrow through the general shape routine took 16 ms a move. The arrow has only four colours, and each
turns into a single CoCo colour wherever it lands, so the arrow is now cut once into masks and colour pairs and
drawn in 7.8 ms. One bug was in the test harness, not the game: it wrote the door and monster tests into memory
at the moment the program had the interface's page mapped there for the stick, so the writes went to the wrong
page. It now waits for the level's page to be back.

![The CoCo after a click on the forward arrow, and the PC's pointer beside the CoCo's](docs/img/n4c-pointer.png)

## N4d: the inventory (2026-11-25)

A click on a character's face now opens the inventory, as on the PC: the portrait, the name, hit points and food,
a status line, and the 27 places where items go, with each item's icon. The two arrows at the top step through the
party; a click on the portrait closes it. While it is up the party can still walk with the arrows.

The model was proven against the PC game first, on its own saves: the fixture party opened, stepped through and
closed, then an edited save with six characters in every state the screen shows (dead, unconscious, poisoned,
slowed by poison, paralysed, hungry and starving), one character carrying 27 items and 12 arrows, and the same
again with the hit points drawn as bars. All 27 shots match. Two things turned up. The PC ate one point of food
during the test, its food timer firing before the first shot, which moved the food bar by a pixel and once
changed its colour. And closing the inventory leaves two short lines below each character's frame, because the PC
copies the whole area back where it normally copies 50 lines per character; the lines stay until the next time
the inventory opens. The CoCo does the same.

Memory was the real work. The inventory's background is 12 KB on screen; encoded line by line as runs, raw bytes
and copies of the line above it takes 1.5 KB. Closing has to put the play screen's own picture back under the
characters, and the marble at the bottom does not pack (4.9 KB), so it lives in a page of item icons, and 14 icons
moved into the inventory's new page to make room. That page is the eighth page of the view's window, which no level
ever used, so the levels lose nothing.

In MAME, 269 screens all match the model, among them twelve inventories the harness set up and 103 clicks that
each did what the decomp's rule says. Opening takes about half a second, three quarters with every place full;
closing 0.8 to 1.1 s.

![The PC's inventory (left) and the CoCo's (right), the same character](docs/img/n4d-inventory.png)

## The interface's colours at the split (2026-11-25)

The first look at the CoCo's inventory showed its background dark grey above line 120 and light grey below: the
screen changes palette under the 3D view, and above that line the interface could only use five colours shared by
both palettes. the host's guardrails: the interface may give way to the view, but it must not change colour half way
down, and its background should be a colour the level's view uses, one that sits well with the item icons and faces.

The measurements made the choice easy. The panel's light grey is already in the view's palette of all twelve levels,
because the walls need it, so making it a sixth shared colour costs the view nothing (its colour error is the same
to two decimals everywhere). White would have been a seventh, but levels 3 and 9 do not use it, and forcing it would
cost them view colours, so it stays the interface's. The panels now keep to the shared colours and are one colour
across the split. The text and bars the program draws take the level's nearest colour above the split instead, so
a hungry character's food bar stays red and a poisoned character's name stays red, where before both were grey (the
poisoned name was nearly unreadable).

The change found a bug the old colours had hidden: the CoCo drew every food bar in the "fed" colour. All three bar
colours used to turn the same grey above the split, so no comparison could tell them apart. With colours that mean
something again, the check caught it at once. All 269 MAME screens match the model.

![The inventory on the PC, on the CoCo before, and after: one grey across the split, the hungry bar red](docs/img/n4d-colours.png)

## N4e: the character information (2026-11-25)

The corner of the inventory turns it into the character sheet: class, alignment and race, the six stats, armour
class, and each class's experience and level. The arrows still step through the party, and the corner turns it back.

The model matched the PC game on all 33 shots the first time, including a save edited to show what the fixture party
does not: characters with three classes, a seven-digit experience, a negative armour class, an exceptional strength of
18/99, and stats of 3 and 25. The PC has two small oddities, kept as they are: a strength percentile of 100 is written
18/00, and the experience numbers are placed at three pixels a digit with a six-pixel font, so they are centred rather
than right-aligned, and seven digits run into the class name.

The CoCo draws it from the inventory's page: the names come straight from the game's own tables, the stats from a
26-byte record per character, and experience needed a small 32-bit decimal routine, the 6809 having no divide. In
MAME all 306 screens match the model, among them 24 character sheets set up by the test and 128 clicks.

![The character information on the PC (left) and on the CoCo (right)](docs/img/n4e-info.png)

## The guard lines' contrast rule (2026-11-25)

The character page showed one flaw: the CHARISMA row sits on the four lines where the palette switches, where only
the six shared colours are safe. White is not one of them, so the bottom of the charisma value turned into the
panel's own light grey and disappeared. the host chose a contrast rule over a seventh shared colour, which would have
cost the 3D view of levels 3 and 9 a colour: on those four lines, text that would land on its own background's
colour takes the next nearest shared colour, here lilac on the grey panel. It touches 6 to 9 pixels of each character
page and nothing else; the model and MAME agree on all 306 screens and 128 clicks again.

![Before (left) and after (right): the charisma value's last rows, now lilac](docs/img/n4e-guard.png)

## N4f: the camp menu (2026-11-25)

The CAMP button now opens the camp menu. On the PC it is a window over the 3D view with a header and a column of
bevelled buttons: Camp, then Game Options and Preferences, each with an Exit. This step draws the menus and their
buttons and makes them behave as on the PC; what most buttons open (resting, spells, scrolls, loading and saving)
comes with the rules, in N7.

The PC's menu loop runs all the time, so the button under the pointer lights up as the pointer moves over it, and
a button the pointer has left is redrawn plainly, losing the shadow under its text but keeping the old one under
the frame. Clicking a button flashes it, then it acts. The Preferences toggles work: tunes, sounds, and the bar
graphs, which redraw the party's hit points as bars at once. The model matched all 19 shots of a tour through the
menus on the PC the first time.

The CoCo runs the menu from a page of its own, the eighth of the interface, freed from the levels' window, which
never needed more than five. It builds each menu off screen and copies it in, as the PC does. In MAME all 334
screens match the model, among them 28 clicks in the camp, including the buttons that do nothing yet. Building a
menu takes about a second, lighting a button about 60 ms.

Two bugs along the way. The camp's flags sat in memory nothing cleared at start, so the camp could open on its own
at boot. And a wait the test harness made after every click crashed MAME itself, always at the same click of the
inventory tour; it now waits only when the camp is involved.

![Preferences on the PC (left) and on the CoCo (right), the bar graphs just turned on](docs/img/n4f-camp.png)


## N5.0: the compiler bake-off (2026-11-26)

Before writing the rules in C, we measured which 6809 C compiler to write them for, on a dozen routines taken from
the game's own rules: dice, to-hit and damage, item lists, sorting spell slots, experience, a maze step, the timers,
a script loop and a monster's step. A Mac build gives the right answers; each compiler's build runs in MAME's CoCo 3,
which times every routine and checks every answer.

Four compilers were tried. vbcc's new 6809 release gets most answers wrong at every setting: it loses track of a
register inside an ordinary loop and calls a function with the wrong arguments. GCC with the patch shipped in
lwtools produces the smallest code, but its runtime library lacks the 32-bit multiply and divide, so nothing links.
JKBert's new GCC port gets everything right once we filled two gaps in its library (one missing helper, and a
6309 multiply that treats a signed instruction as unsigned), and it is the fastest, but its code is almost half again
as large as CMOC's and it uses a different assembler and linker from ours. CMOC, which the port already uses, makes
the smallest code that runs right, about 3 KB for the twelve routines.

CMOC has two traps, both now standing tests: one real code generation bug in 32-bit shifts, and a byte shifted left
without being widened first. Two writing rules avoid them. The biggest cost on every compiler is 32-bit division
(about 30,000 cycles a die roll under CMOC), so the rules will roll dice without it.

The recommendation is CMOC. One question is open: CMOC's runtime library is under the GPL, so the game's binary
would be too, unless we write our own small set of helpers.

the host chose CMOC, and to accept its runtime library's licence, the GPLv3, rather than write our own helpers. The
port's source is already public; a binary given out will go with it under the GPL's terms, and the port's own files
need a licence set before that happens.

## N5a begun: the first C on the CoCo (2026-11-26)

The first rules in C run in the game. They are the dice: Borland's random number generator and the game's
`RollDice`, written so the CoCo draws the same numbers in the same order as the PC, which the later comparisons with
the decomp's port depend on. `RollDice` divides by 32767, the single most expensive thing the bake-off found; on the
CoCo it is now two 8-bit multiplies and a correction, checked exact on all 4.2 million inputs it can get.

The C lives in an 8 KB bank of its own, at physical page $1F (one page less for a level's art), with CMOC's runtime
helpers linked beside it: only the four the dice use, 198 bytes. The kernel calls into the bank through a five
instruction stub. A Mac build of the same C rolls 2.54 million dice against the decomp's own `RollDice` without a
difference, and the CoCo, booted in MAME, rolls five runs of dice that match the Mac build word for word.


## N5a: two banks, the game state, the page budget (2026-11-26)

The rules now span two banks. A common bank at $8000 is mapped whenever the rules run: it holds the kernel's
entries, the dice and CMOC's helpers. Beside it, a switched bank at $6000 holds the first of the party's rules,
`MemberIs` and `HealCharacter`. A call from one switched bank into another goes through a short trampoline that
keeps its own little stack of banks, so the C never knows. The build tool rewrites those calls and refuses
anything else that would reach across banks. That matters, because the linker resolves such a reference to the
wrong code without a word.

The game state has its two pages at $A000, laid out record for record as the PC's save file. The C can call
back into the kernel: a message printed in the message window, the party's blocks drawn again. The page budget is
settled against the worst level. Levels 3 and 6 fill pages $00 to $1A exactly, so everything above is given out:
six pages of rules code, two of state, two for cold code, one for sound and one spare. The check heals the party
on the CoCo; the hit points and the message match the Mac build's, and the redrawn blocks match the baker's model.

## N5a: level D, the native rules beside the decomp's port (2026-11-26)

Each rule written for the CoCo is now checked against the decomp's own port, on everything the port can play. A
small probe is linked into a copy of the port. Every time the game calls one of the functions the native rules
have, the probe notes the state the function reads, its arguments, its answer and the state after. The Mac build
of the native rules then makes each call again on the same state and compares. The probe only reads memory, and
each golden replays on the probed port exactly as on the port itself.

The sessions are the goldens, the playtests, a few runs of the random monkey, and one scene of level D's own: the
saved game with the party wounded and potions in their hands, each drunk in turn, since nothing else heals. That is
223,961 checkpoints so far (rolls of the dice, `MemberIs`, `HealCharacter`), and none differs. The first run found
one that did: the game sometimes asks about member -1, and the source asks about a seventh member, and the PC
version reads whatever bytes sit where that record would be. The native version now does the same through one
small function, which the scripts and the level's timer will feed when they arrive.

## N5b1: the saved game is the state (2026-11-26)

Until now the party on screen came from tables the baker wrote from the PC's saved game. Now the game state is
what the screen shows. A small tool turns the PC's save into the CoCo's own, with every number of two or four bytes
turned around for the 6809, and the card carries it as SAVE.DAT. At boot the program reads it straight into the
state's pages, and the rules, in C, fill the kernel's tables from it: each member's block, the inventories, the
character sheets. That needs the first item rules: which class may use an item, whether a hand can be used, how many
arrows are in the quiver. The tables the C writes are byte for byte what the baker's model gives, on the fixture
save and on four edited ones, and every screen of the MAME check is unchanged.

The compiler had one more surprise: its optimiser calls a multiply helper that its runtime for our target does not
contain. We wrote our own, a dozen instructions. Level D now watches six functions, and all 224,735 checkpoints
match the decomp's port.

## N5b2: the carried item (2026-11-26)

Taking an item now puts it on the pointer. The rules in C set the carried item, print its name with " taken." in
the message window, and tell the kernel to draw the item's icon as the pointer. The names come from the game's
files through a second bank of rules code, the first time one bank calls into another for real. The icon is
dithered pixel by pixel through the colours of the line it is on, like every other picture on screen.

The PC draws that icon with a small quirk of its own: near the left edge, at odd positions, the icon's last two
columns are not drawn. The model and the CoCo keep it, so the screens match the PC's to the pixel. Level D found
something more interesting: the decomp's portable build prints "taken." with no name at all. The original game
relocates the address of the names table when it loads, and the decomp's C source has that address as a plain
number, so the portable build looked in the wrong place. The decomp's source now names the table, its portable
build prints the names, and level D compares against it with no correction: 228,116 checkpoints, all the same.

## N5b3: the hands (2026-11-26)

The first thing a player does with the party now works on the CoCo: a click on a hand takes its item onto the
pointer, with its name in the message window, and a click puts it back or into another member's hand. A right
click uses the item: a potion is drunk and heals, armour says it is used when worn, a key says it is not used that
way. The kernel hands the click to the rules in C, and only the changed member's block is drawn again. The model
follows every click of the MAME check, and level D finds every rule that changes the state the same as the decomp's
port, once its records carried the dice's state too.

## N5b4 and N5b5: the inventory and eating (2026-11-26)

The inventory works now: a click on a place takes its item or puts the carried one there, when the place takes that
kind of item; the quiver keeps its arrows in a list, one taken or added at a time. The eat box feeds the member the
rations on the pointer. The rules for these live in the second bank beside the item names. On the way the program
in high memory had quietly grown past its end into the page that holds the interrupt vectors' jumps; the build now
refuses that, and the kernel's two dispatchers moved into C to make room.

## N5b6: the floor (2026-11-26)

Items can now be picked up from the floor and put down again, and the view shows them where the game keeps them,
not where a new game had them. The rules keep each cell's items in the same circular lists the PC uses, and write
the view's lists after every change; the program copies them where the drawing code reads them. Any item can be
dropped on any level, but each level's pack holds only its own items' pictures, so the card now carries all of
them for every level and the program reads a missing one into the spare page the first time it lies on the floor.
On the way the order a cell's items are drawn in turned out not to be item order but the order the PC's list walk
gives, which matters once three items share a place.

## N5c: the clock and the timed effects (2026-11-26)

Time passes in the dungeon now. The PC counts 18.2 ticks a second and keeps a table of sixteen timed effects; the
rules have the same table and run it from the CoCo's frames, so a member's food drops a point a minute, a poisoned
member loses 5 hit points every 30 seconds with the damage shown for a moment, and giant strength wears off after a
few minutes. The potions of giant strength, poison and cure poison can be drunk. The clock stops for the camp menu
and a level's load, as on the PC. A small surprise from the comparison with the decomp: a potion's timer starts 16
ticks after the click, because the PC flashes the member's block first and its clock keeps running meanwhile; the
rules now count the flash's time too, ready for when the flash is drawn. The kernel calls the rules once a frame,
which costs about 2 % of the processor, and the screen checks hold the clock still so they stay exact.

## N5d: the monsters' turns (2026-11-26)

The monsters move now. Each level's four update groups take their turns at the periods its file gives (a monster
of level 1 every 1.4 or 1.9 seconds); a monster notices the party within three cells unless the party is behind it,
hunts it, walks, follows a wall, stands, sleeps with its group or waits, as on the PC. Next to the party it swings
every other turn, its two attack frames drawn, and the swing hits a member by the PC's rules: the side it faces, the
first member there alive, a to-hit roll against the armour class, the damage, and by its type poison, paralysis or a
metal item eaten. The party can no longer walk into a monster's cell. The saved game's monsters are those of its
level as the PC's save keeps them. The comparison with the decomp passed on its first run: 6,273 of the monsters'
turns, a scene of a dozen monster types round the party included, every one the same as the PC's. Not yet: the
monsters' spells and thrown missiles (their turn is spent), the party's blows (N5e), and a level left and entered
again gets its file's monsters back until the levels' state is kept (N6).

## N5e: the party's blows (2026-11-26)

The party fights back. A right click on a hand swings a sword or an axe at the monster ahead, throws a dagger, or
shoots an arrow or a sling's rock, with the PC's rolls to hit and for damage; the hand shows the damage or MISS, HACK,
CAN'T REACH or NO AMMO, and rests before it may act again. A monster hit flashes white, which took a new mode in the
kernel's sprite drawing, and one killed drops what it carried and shares its experience, so members gain levels with
the game's own message in its colour. Thrown and shot things fly half a cell at a time, through the walls that let
them, and hit or land where they stop, though they are not drawn while in the air yet. To find room in the kernel's
resident program, the last of its start-up moved into the rules. The comparison with the decomp passed: a scene of
blows, throws, shots, kills and a level gained, every one of 273,284 checkpoints the same.

## N5f: the spells' rules (2026-11-26)

Every spell with an effect now works in the rules: the mage's and the cleric's, cast from a scroll or a wand for now
(the spell panel comes next). Missiles fly and burst, Fireball and Ice Storm hurt every monster in the cell, Lightning
Bolt goes through them, the holds freeze monsters for fifteen turns, Fear sends them running, the weapons of
Shocking Grasp, Vampiric Touch and Flame Blade appear in a free hand and vanish when the spell ends, and timed spells
like Bless, Haste and Shield end with the game's own message. Clerics turn undead on their own as on the PC. The
spells needed two more 8 KB banks, read from the card after the start. The comparison found a nice detail of the
original: when a spell's burst hits the party's own cell, the game looks for that cell three entries past the end of
the table it means to read, finds the party's row there, and draws the burst anyway; the rules now do the same.
337,498 checkpoints, every one the same.

## N5f: the spell panel (2026-11-26)

A right click on a spell book or a holy symbol now opens the spell panel over the compass, with its five level tabs
and the member's memorized spells, as on the PC; a click on a spell casts it, and a spell on a member asks which
portrait. Closing the panel brings back what was under it: since the CoCo has no spare memory for a copy, the kernel
reads those lines of the play screen back from the card. The camp's screens to memorize and pray for spells are next,
since the saved party has none memorized yet.

## Lists 2a and 3a: the spell panel with the inventory or the character sheet up (2026-11-27)

Fixed the spell panel so that when you have the inventory or character sheet up the panel behaves like on the PC.
The panel's buttons and spell lines still respond to clicks when the inventory is up, as per the PC's button list for
that screen. When the character sheet is up the PC silently removes the panel's buttons as well as the sheet's own
spell buttons and food box until you close the sheet, and now we do the same on the CoCo. This was a reordering of
one data table and a few bytes in the pointer code, given the lack of space left.

While doing this I also found that the byte in the CoCo's memory that flags whether the spell panel is up was not
being reset at the start of the game, meaning we could start as if a spell panel were open. Now that is taken care
of too.

## N5h: things in flight, bursts and flashes (2026-11-27)

The things that the PC draws in a fight are now drawn on the CoCo 3 port as well. When you throw a dagger, shoot an
arrow or a rock, or cast a missile spell, you see it flying down the corridor, from behind, and from the side when you
step aside, the item turned the right way. When it hits it bursts into sparks all around its target, with the same
particles as the PC (number, speeds, colours), hidden behind whatever is nearer. Cone of Cold fills the view with its
150 frost particles and Burning Hands throws its six flames over the view. A member who drinks a potion or gets a
spell flashes with the PC's sparkles, and a wand or turning the undead flashes the whole view.

I checked the flights against the PC itself, taking 403 screenshots of its view while things were flying, and every
pixel of every flight matched my model.

Memory was the hard part again, with the effects' code having to be pushed into a corner of an interface page and
about 150 bytes of low memory that nobody was using. The particles borrow the view's own work space, between frames.

A bug from the floor pictures' cache came up along the way and was fixed, where a second picture read into the cache
would overwrite the first.

## N5g: memorizing, praying and resting (2026-11-27)

The camp's spell screens work. Memorize Spells asks which mage (the others' names are crossed out, as on the PC), then
shows the five spell levels' tabs, the spells in the mage's book with the copies taken, and how many remain; a click
takes a copy, Clear gives the level's back, and leaving writes the choices into the mage's slots, spent until the
party rests. Pray for Spells does the same for a cleric or a paladin. Rest Party then passes the hours: the message
window tells who gained or memorized which spell, a cleric with Cure Light Wounds heals the most wounded when the
party says yes, poison and hunger take their toll, and the game asks the PC's questions ("Poisoned party members will
die! Rest anyway?", "Someone is still injured. Rest until healed?"). The comparison with the decomp passed on every
screen and rest of five new scenes, each replaying the PC's own clicks. Memory was the hard part: the screens are
10.6 KB of code and text and no page was free, so the twelve levels' monster lists, which are read only when a level
is entered, moved to the card, as the levels themselves are. A rest of 16 hours takes the CoCo about 12 seconds.

## N5b7: playing with the keyboard (2026-11-27)

The port now takes the PC's keys, not just the pointer on the joystick. On the PC a key goes to the same list of
on-screen buttons a mouse click goes to, and the button that has that key acts as if it was clicked. The CoCo does
the same now: I opens the inventory of the selected member, BREAK (the Esc key) closes it, and C opens the camp. The
CoCo does not have F1 to F6 keys, so ALT with 1 to 6 does what they do on the PC, selecting one of the party members
directly. The PC has a quirk where F1 and F2 select an empty place without checking, so I have kept that as well.

In the camp, a button's letter presses it, the up and down arrows move the lit button, and ENTER or SPACE press the
lit one. BREAK goes back to the Camp menu, and from there out of the camp.

The bugs of the day: the key was read and then lost, because saving the position of the pointer wiped the register
that held it; the table of the buttons' keys pushed the camp's labels 34 bytes along, so the menus came out garbled;
and for a while I was testing an old disk image, as the emulator reads a hard disk file the build had not refreshed.

I checked it in the emulator against my model of the PC's code: every key did what the PC does and every screenshot
matched.

There is still more keyboard work to do: playing with the mouse turned off (the PC's "Mouse is ON" switch, and the
keyboard cursor for items). That is about 1 KB of interface code I don't have room for yet.

## N6: the level scripts (2026-11-28)

The level scripts now run on the CoCo, not just in my host build. Each level of the PC game has a little program in its
INF file, written in Westwood's bytecode with 26 instructions. It runs when the party steps on or off a cell, puts down
or picks up an item there, something flies into it, a wall is clicked, or on a timer. The scripts open doors, change
walls, show text, set flags, spawn monsters, throw darts, give experience, move the party and change the level.

First step (N6a): I wrote the interpreter as native C and proved it against my port of the decompiled game: 509,141
checkpoints, none different. A new test scene runs every trigger of all twelve levels.

Two quirks of the original kept: a script on level 3 sets a flag on monster number 30 when there are only 30 (0 to 29),
which on the PC writes into the item table, so the CoCo does the same; and one damage instruction hurts a single member
by the dice count instead of the roll.

The problem was memory: the interpreter is about 7 KB of 6809 code and a level's script data up to 7.4 KB, and there
was not one free 8 KB page left on a 512 KB CoCo 3. I freed a page by drawing wall decorations and doors mirrored at
draw time, as the monsters already are, instead of storing a mirrored copy: that saves 3 to 14 KB a level and brought
the worst levels (3 and 6) from 27 pages to 26. The scripts' data stays on the card: the rules read a 512-byte sector
when a script needs bytes they don't have, and each level's trigger table is copied into memory when the level is
entered.

Squeezing it in: the interpreter at first did not fit its page, so I rewrote how it reads its operands (one read cursor
instead of an address computed for every byte), which saved about 1 KB and proved the same on all the checkpoints. A
real fix found on the way: the CoCo drew the view after a step and then again after the step's script ran, and a key
pressed during the second draw was lost; now the scripts run first and the view is drawn once, as on the PC.

Checked on the emulated CoCo: on each of the twelve levels the CoCo runs every trigger (3,209 scripts in all) and the
result matches the host build exactly: the maze, the monsters, the items, the flags, the party. Next: changing levels
by the stairs and remembering each level's state on the card, then the wall buttons and levers.

## N6c: the stairs and the levels' state (2026-11-28)

It's now possible to change levels on the CoCo, just like on the PC. The stairs are scripts, and the script's LOAD
LEVEL instruction saves the level you're leaving and loads the next one. On the PC, the state of each level (its walls
and its monsters) is kept in a file, LEVELS.TMP, and on the CoCo it's a file on the card, 60 KB, twelve slots of ten
sectors. The CoCo writes to the card for the first time! So when you go back up the stairs to a level, its doors and
its monsters are as you left them.

I wanted to keep the same order as on the PC, where the level is loaded midway through the script, so the rest of the
party's step happens on the new level. This meant loading the level's 300 KB or so of graphics from within the rules,
and I managed to do so from the code page of the camp screen, which had room.

The first time you go down the stairs on level 1, the game asks for a word from the manual, the old copy protection.
The CoCo doesn't ask for it, but it still rolls the die that the PC rolls to pick the word, so everything random after
that stays the same as on the PC.

Proof: my test scene of the decompiled game now goes up and down every staircase, 155 level changes, each level's saved
state compared byte for byte, and 509,317 checkpoints, none different. The emulated CoCo's scripts check now ends each
level with a trip to the next level and back, and all twelve match the host build. And the main test session goes down
the stairs on level 1 and back up, with every screen as expected.

Next: the wall buttons and levers, and the colours in the scripts' messages.

## N6d: buttons, levers and niches (2026-11-28)

The walls are interactive now on the CoCo: door buttons open and close the doors, levers move, the wall niches take
and give back items, some doors can be forced, and some doors tell you no one can pry them open.

On the PC this works by clicking on the view, and the game then checks the wall in front of you. Each type of wall has
its own handler, and the click must land on the button or the decoration for it to count. On the CoCo I use the same
rectangles: I bake them per level from the game's data and put them alongside the level's scripts on the card.

The PC also has a key for this, but only with the mouse turned off. SPACE used to be my own shortcut that stepped the
door directly; that is gone, and SPACE now does what the PC's key does.

There's a quirk I had to copy: a wall with a handler but no decoration still checks a click region, made up of
whatever bytes happen to be in memory just before the decoration table. On every level that is a small region in the
top left corner of the view.

I had run out of room for the code, so I did the first part of my plan to load rarely used code from the card. The
camp's screens (7.6 KB) now load from the card when you open the camp, into the page I cache floor item pictures in,
which the camp doesn't need; the pictures load again after. That freed a whole page, and moving the spell burst code
there gave the shared code bank 1.5 KB of room back.

To prove it, a new test scene in my port of the decompiled game clicks every wall with a handler on all twelve levels,
on and beside each button and decoration, and uses the keyboard action too: 4,887 calls. To get it exact I also had to
record when the PC's sounds happen, since the PC's clock runs while a sound plays. 528,476 checkpoints, none different.
In the emulated CoCo's test session, SPACE and then a click on the button of a door on level 1 open and close it as
expected.

That finishes the level scripts (N6). Next up is N7: saving the game, camp and character creation.

## N7a: saving, loading and quitting (2026-11-28)

N7a is done: in the camp's Game Options, Save Game, Load Game, Drop Character and Quit Game now work on the CoCo.

The PC keeps one saved game, EOBDATA.SAV, holding the party, the items and every level the party has changed. On the
CoCo the save is two files on the card: SAVE.DAT for the party and items, and SAVELV.DAT for the twelve levels' state.
The game plays from a working copy of the levels (LEVELS.TMP); saving copies it into SAVELV.DAT and loading copies it
back. The boot copies it back too, so a game you played and did not save starts again from the save.

Load Game puts you back where you saved, on the level you saved on, even from another level. In the emulator it takes
about 4 seconds from Yes to the view. Quit Game restarts the CoCo into Disk BASIC, the closest thing to the PC going
back to DOS. That code has to run from memory below $8000, because switching the ROM back on covers everything above
it.

A timing detail I had to match: the PC's clock keeps running while it reads and writes files, so it ages the
characters' effect timers a tick or two after the save starts. The test records those clock readings, as I did for
sounds.

Drop Character works in the rules, but on the CoCo the party has four characters until others can join in a later
step, so for now it shows the PC's message that you cannot have fewer than four characters. The camp's code page was
full (1 byte free), so I moved its code down into unused space at the end of its data, for 224 more bytes.

To prove it, a new test scene in my port of the decompiled game saves with timers about to run out, changes level,
wounds a character, saves again, loads, builds a party of six and drops characters with and without items. Each saved
file is compared byte for byte with the one the PC wrote, and every recorded run now also checks the PC's own load at
the title screen. 538,404 checkpoints, none different. In the emulated CoCo, the test session saves in the camp, turns,
steps and goes to level 2, then loads: it is back on level 1 where it saved, and the state matches what was written to
the card. Quit Game then lands on Disk BASIC's OK prompt.

Next is N7b, scribing scrolls.

## N7b: scribing scrolls (2026-11-28)

The Scribe Scrolls function in the camp works on the CoCo. The mage copies the spells from scrolls the party is
carrying to their spell book.

The display lists up to six scrolls the mage can use. You can point at a scroll to highlight it, and then click it to
scribe it. The spell is copied to the mage's spell book and the scroll is consumed.

The PC's display has a few quirks that I copied. It reads spell names beyond the end of the mage's name table, so a
scroll for spell 26 or higher will display a cleric spell's name. Also, after the sixth candidate, the check against
the spell book is skipped. This means a scroll for a spell the mage already has can appear in the list after other
scrolls have been scribed.

In the process of looking at the screenshots, I noticed an issue with N7a. The yes/no questions and messages for Save,
Load, Drop and Quit were not displaying text on the CoCo. The port only carries the camp messages that are on a list,
and those were missing from it. My comparison test could not catch this because it compares game state rather than what
is drawn, and the boxes were not part of the screen model.

I fixed this by adding the messages, and now the build checks that all message numbers used by the code are in the
list, so this cannot happen silently again.

In order to make room for this, I moved the spell panel's code to another bank. The code banks are now getting pretty
full. Before N7c needs more room, I plan to move the test-only code into its own overlay that loads from the card on
demand when the test harness calls for it, similar to how the camp's code works.

As proof, I created a new test scene in my port of the decompiled game that sets up nine scrolls and runs Scribe Scrolls
six times, including both "nothing to scribe" messages. With it, level D has 541,073 checkpoints, none different. In
the emulated CoCo, two scrolls are scribed by the mage, their spells are added to the mage's spell book and the scrolls
are used up.

Next up is N7c, the event panels, for instance when characters join the party.

## N7c0: room for the harness's checks (2026-11-29)

After N7b I was getting low on room in the code banks, with 73 bytes left in bank 10, 122 in bank 4 and 254 in bank 3. A
lot of that was the code for the test harness's checks (dice, party, clock, monster, save, scripts) that the game itself
doesn't actually run. There's 4.7 KB of that. This is a good candidate for the on card code trick I used for the camp's
code, where the file is loaded into the floor pictures' cache page when the camp opens.

I created a new bank 11 and a file on the card (TESTS.BIN) containing these checks, which the rules load into the cache
page whenever the harness requests one of the checks. The checks which involve drawing the view (the things in flight,
bursts, flashes) were left in place since they involve loading pictures in the cache page.

The first time I ran the test the monsters' check hung. The rules were posting the floor's items when one of the
monsters died, which would load their pictures in the cache page, over the running test code. Now the rules just note
that a post is due when a check is running, and actually do it after the check returns.

The second time I ran the test the scripts' check failed on levels 10 to 12. I had tried to optimize by not reloading
the page when the cache appeared to be empty, but it turns out the cache gets emptied on a level change without clearing
the page, so the test was running from the leftover pictures. Now it is reloaded each time. That's 16 sectors, but only
about 30 checks per run.

Now the free space is as follows: 1,580 bytes in the common bank, 1,418 in bank 3, 1,736 in bank 4, 1,530 in bank 10.
Bank 11 which I created has 3,484 bytes free for future checks.

The level D proof has 541,065 checkpoints, none different. In the emulator, 447 screens match the model. The dice,
clock, monsters, save and load, scribe, and all twelve levels' scripts checks match the host build. Quit still reaches
Disk BASIC.

Next up is N7c, the event panels.

## N7c1: the event panels' rules (2026-11-29)

N7c is the event panels, which are the conversations that the dungeon's scripts open. This includes the injured dwarf on
level 4, Armun's dwarf clan and their cleric on level 5, the drow patrol on level 7, Shindia and Prince Keirgar on level
10, and the surrender on level 12. So far, a panel just stopped its script on the CoCo. The stone portals' animation
stopped its script the same way, so the portals never moved the party.

I broke N7c into four pieces. N7c1, which I'm done with now, is the rules for the panels. This includes the eight
panels, their menus, the story texts in the panel's text window with their MORE pages, the characters who join the party
from the game's pool of nine pre-made characters, the healing and resurrection done by the cleric, and the items given
and taken. N7c2, N7c3 and N7c4 will deal with the NPCs' pictures, the faces of new party members, and the portals'
animation and the ending.

The panel code is another overlay, read from the card into the same 8 KB page as the camp's code and the test code. The
16 KB of story text and the pool's characters stay on the card and are read a sector at a time as the text gets drawn.

The portals' animation is not drawn yet, but it now draws the same random numbers as the PC's does, so the scripts carry
on and the game state stays the same.

A few things went wrong along the way. First, the port of the decompiled game itself broke on any panel whose text
filled the window. The panel sets a hook to its MORE box using an overlay segment number which the port can't resolve. I
patched the copy level D uses; reporting it upstream is still to do.

Second, the panel's frame on the PC runs one line past the bottom of the screen. The PC's driver clips it, but on the
CoCo that line got drawn over its own program. Third, the CoCo kept reading the keyboard through the inventory's code
page while the panel's code expected the camp's page. Setting the camp's "loop up" flag during a panel fixed that. Both
of these crashed MAME before I figured them out.

Level D now records each panel with the keys it read, and a new scene runs every panel with each choice: 551,316
checkpoints, none of them different, 23 of them panels.

In the emulated CoCo, the party steps onto the injured dwarf's cell on level 4, talks, tends his wounds and Taghor
joins. Then on level 5 the party hears Armun out, agrees to help and Dohrum joins. All 477 screens that the check
compares match the model.

Next is N7c2, the NPC pictures.

## N7c2: the NPC pictures (2026-11-29)

Today I put in the pictures for the NPCs. They are the injured dwarf, Armun, the dwarven cleric, the drow patrol leader,
Shindia, Prince Keirgar in his bonds, the robed figure, and the beholder for the surrender.

These are drawn by the PC over the dungeon view, the pictures coming from the OUTTAKE sheet. The baker now cuts the same
cells and places them, clips them to the view and dithers them in the colours of the level they appear on. There are 14
pictures: one per panel and six more for the resurrection, where the cleric stands beside the character being brought
back.

These live in a new card file of about 46 KB. A panel reads its picture a line at a time and draws it with a small new
piece of assembly that maps the screen in for each line.

The CoCo now draws the view where the step went before the panel opens, as the PC does, so the NPC stands in the right
place. I ran into a bug where the routine looked up which screen is on view at the wrong address and always drew on the
second screen. This happened to be the one shown on level 4, so the dwarf appeared there and Armun did not on level 5,
until I read the screen's bytes back in the emulator and saw where they went.

Proof: level D is unchanged at 551,316 checkpoints, none different, since the pictures are drawing only. In the emulator
the dwarf and Armun appear over the view, and all the pictures look right rendered in their levels' colours.

Next is N7c3, the new members' faces from the card.

## N7c3: faces from the card (2026-11-29)

Next up for the CoCo port was faces for the party. The CoCo interface pages have had a place for the four faces from the
test party, but up to now these faces have been baked in, and faces for party members that have joined since (Taghor and
Dohrum in N7c1) have been empty.

N7c3 adds a card file for the faces. The six places now each have somewhere to store their face, the first four in the
interface's page like before, and the fifth and sixth in two of the rules' banks since the interface pages are now full.
When the face in the place is for a different party member, the rules load the correct face from the new card file,
which holds all the faces from the game: the nine for the pre-made characters and the sixty for characters made in
character creation, which N7d will need.

The same file also holds the play screen under the six party blocks, and N7c3 uses it to restore the marble background
under a block when a party member is dropped, like the PC does by reloading its play screen.

The emulator check revealed a few bugs. The most serious had been there since N7c1: the camp wouldn't open after a
panel. The panel's copy of the bottom of the screen was 40 columns wide and the camp's copy routine only buffers 22, so
it wrote over the camp's own code. Copying it in two halves fixed that. Another is that the places for the faces started
out empty, and the kernel would draw an empty face as 256 lines of garbage, so now the faces are loaded at the boot for
all party members. And a compiler quirk: CMOC typed a conditional of 128 or 92 as a signed char, so 128 became -128 and
the background got drawn 192 pixels to the left.

Proof: level D is unchanged at 551,316 checkpoints, none different. In the emulator, after the two panels, Taghor and
Dohrum show their faces, then the camp's Drop Character drops Dohrum and his place shows the play screen.

Next is N7c4, the portals' animation and the ending.

## N7c4a: the portals' animation (2026-11-29)

In the PC game, using the right stone on a portal plays an animation of the portal opening before the party is carried
to another level. On the CoCo the portals' scripts had stopped at the animation until N7c1, which made them carry on
without drawing anything.

Now the CoCo draws it. The baker cuts the animation's 26 pictures from the PC's two PORTAL sheets: five brightnesses of
the stone blocks and of the two glyph strips, and the eleven states of the portal's middle. It dithers them in the
colours of each of the ten levels with a portal, and they go on the card after the NPC pictures, about 580 KB in all.

The panels' bank plays the PC's own animation script from the game's data, drawing each picture a line at a time and
waiting the PC's two ticks between steps. The first version took about 30 seconds, because it read the card a byte at a
time through a function call. Reading whole sectors and drawing each line straight from the card buffer, skipping
pictures that have not changed since the last step, and turning the pointer off once for the whole animation brought it
to about 17 seconds from the press to the next level. The PC takes about 9; the dissolve the PC opens with is not done
yet.

A harness detail: the view after the level change was being shot before it was drawn, so it now waits for the view drawn
at the party's new place.

Proof: level D unchanged at 551,316 checkpoints, none different. In the emulator the party holds the stone at level 2's
portal, the animation plays, and the party arrives on level 7 where the script says, its view matching the model; all
495 screens match.

Next is N7c4b, the ending.

## N7c4b: the ending (2026-11-29)

In the PC game the good ending comes from level 12's scripts: when the party steps onto one cell with a monster on the
cell beyond it, the script sets the twelfth Beholder Bonus flag and calls the ending from the overlay. That plays an
animation of Xanathar's death and shows a winner's panel before the game shuts down to DOS. Killing Xanathar outright
(the last monster type) just shows the winner's panel and shuts down. On the CoCo the script used to stop at the
ending, and killing Xanathar ended the game as if the party had been wiped out.

Now both are like the PC's. The animation is made of pictures from three PC screens: six frames of Xanathar dying, four
more drawn over them, then a glass frame sliding down over the view in nineteen steps. The baker dithers them in level
12's colours and appends them to the NPC picture file on the card, about 107 KB, since the card's directory is full.

The PC draws each slide step on a hidden page and then copies the whole view to the screen. On the CoCo I save the view
to the hidden screen once, then for each step, a line at a time, copy back from there only the bytes the frame does not
cover and draw the frame's bytes, so nothing flickers. That took a third kind of line in the picture format: one copied
back from the hidden screen.

The winner's panel shows the game's final story text, two pages of it. If all twelve Beholder Bonuses have been found,
it also shows the names of the winning party and a password made from those names (the sum of each letter squared, its
low 16 bits in hex, which is what the PC's printf reads from the long it is given). After the panel the CoCo restarts
into Disk BASIC, as Quit Game does.

The code is a new bank 13, stored in the second half of the panels' card file and loaded by a new kernel call. So that
the text window and the MORE box are not written twice, the panels' text and picture code went into a header both banks
include, each with its own window's sizes, and the line drawing moved to the common bank.

From the step onto the cell to the winner's panel takes 10.5 seconds; the PC's ticks add up to 7.6. One row of the
panel's text sits across the screen's palette split and comes out grey, by the same rule the message window follows
there.

Proof: level D unchanged at 551,316 checkpoints, none different. In the emulator the harness puts a monster on the cell
beyond the trigger, sets the other eleven Beholder Bonus flags and steps the party onto the cell: the view after the
slide matches the model built from the baked pictures in all 11,088 pixels they set, the panel's three pages follow
with the password cdce (what the party's five names give), and Disk BASIC comes back. All 504 screens match.

Next is N7d, the title's menu and character creation.

## N7d1: the title (2026-11-30)

The CoCo now comes up the same way as the PC, with the Eye of the Beholder picture and the Load Game in Progress, Start
a New Party, Exit to DOS menu below it.

The title comes up before the first level is loaded, so the pages a level would use are free: the title's code (a new
bank 14) and its own screen go there, and the level simply overwrites them when it loads. The picture is baked whole
on the PC side, as the PC's LoadIntroScreen leaves it, in sixteen colours of its own (nothing else is on the screen),
and the menu text is drawn on the CoCo in the game's 8 by 8 font, with the same drop shadow and the selected row in
red. I read the keyboard directly, since the kernel's loop is not running yet: up and down move the selection, Enter
picks it, and the picked row blinks three times as on the PC.

Load Game in Progress plays the saved game the boot already read. If the card has no saved game, it shows the PC's
message, Unable to load your saved game!, and waits for a key. For that a card can now hold a file's room without the
file being there, and saving the game marks it there. Exit to DOS restarts into Disk BASIC, as Quit Game does. Start a
New Party does nothing yet: that is character creation, the next step. The card's directory was full at sixteen files,
so it now spans two sectors, for 32.

One thing I noticed along the way: the title's variables are in a page holding whatever the last program left there,
so the selected row started at a random place until I cleared them.

The menu comes up about 8 seconds after LOADM, and the first view about 4 seconds after Enter.

Proof: the model of the title screen matches the PC's golden screens pixel for pixel. Level D unchanged at 551,316
checkpoints, none different. In the emulator the main session moves through the menu before loading: all six title
screens match the model, then the rest of the session as before, 510 screens matching. A second session, on a card with
no saved game, shows the message, which matches the model, then exits to Disk BASIC.

Next is N7d2, character creation's screen and choices.

## N7d2a: character creation's pickers (2026-11-30)

Start a New Party now opens the Character Generation screen on the CoCo, with the four boxes, the prompt to pick one,
the colour-cycling frame around the selected box and the sparkle animation in the box being made. Picking a box runs
the race, class and alignment lists just as on the PC, with the classes limited by the race and the alignments by the
class. Break or B in the alignment list goes back to the class list, as on the PC (whose class list has its Back button
for the mouse only). The rolled abilities, the portraits and the name are the next step; for now the screen goes back
to choosing a box after the alignment.

To do this I first wrote a model of the PC's overlay that draws exactly as the PC does, on its two pages. It matches
the four golden screens from the original game pixel for pixel: the new party screen and the race, class and alignment
lists. The CoCo side bakes the screen, the hidden page and the 27 small pictures (the box animation and the icons) in
sixteen colours of its own, and the model carries the same operations as the CoCo does them.

The code is a second bank beside the title's. The title's bank now holds all the drawing, the keys, the lists and every
string, since one bank cannot read another's constants.

On the way I also found that after Exit to DOS or Quit Game the Multi-Pak was still pointing the disk controller's
addresses at the hard drive card, so the next LOADM gave ?IO ERROR. That would have bitten anyone who quit and tried to
load again. The quit now hands the slot back first.

Proof: level D unchanged at 551,316 checkpoints. In the emulator the no-save session now exits to Disk BASIC, loads the
game again, stops the clock so the animation is repeatable, and walks the boxes and the three lists, including going
back from the alignment: all eight screens match the model, which runs the CoCo's own loops step by step on the same
keys and clock ticks. The main session is unchanged, 510 screens matching.

Next is N7d2b: the rolled abilities, the portraits, Modify and the name.

## N7d2b: a member made (2026-11-30)

After the alignment, character creation now goes on as on the PC: the abilities are rolled, then come the faces to
choose from, then the review screen with Reroll, Modify, Faces and Keep, and then the name. The rolls use the game's own
dice and its rules for the limits by race and class, while the hit points use the same routine as gaining a level,
which I made serve both. Modify edits each ability with the arrows, the hit points and armour class following the
constitution and dexterity as on the PC. The name is typed on the CoCo's keyboard, where the left arrow erases as
backspace does, Shift with the arrows moves the cursor, and Enter finishes.

The 44 faces are from the game's CHARGENA picture. The member keeps only which face it is, as the game draws its faces
from the card. This half is a third bank of the start, next to the title's and the pickers'.

On the way I found that the clock the harness stops had moved when I added variables to the start, so the clock now
sits at the head of them.

Proof: level D unchanged at 551,316 checkpoints. The model draws the original game's last golden screen (the faces with
the rolled values) pixel for pixel, using the values read off that screen since the PC's dice state is not known. In
the emulator the session goes on through the faces, a reroll, Modify, the faces again, typing a name with one letter
erased, and a second member: twenty screens, all the same as the model's, which rolls with the CoCo's own dice state
read at the start.

Next is N7d3: viewing and deleting a member, Play, and the new game itself.

## N7d3: the new game (2026-11-30)

A new party can now be made and played on the CoCo from start to finish: four members, then Play, and the game starts
at the beginning of level 1, facing north, just as on the PC. Before pressing Play you can look at a member's page,
move to the others, or delete one, which takes you straight to making a new member in that box, as on the PC. Play
gives each member the starting equipment for their class (weapons and armour, a ration each, a spell book for a mage),
sets the base abilities and starts the game.

The new game's state is a file on the card, made from the game's own data files: the items as they are in ITEM.DAT,
the spell items' types from ITEMTYPE.DAT, no members, and the start of level 1.

For the proof against the original I added the character creation rules to level D's probes, and a new playtest on the
PC that makes a party of four (a fighter, a mage, a cleric and a dwarf fighter-cleric) and presses Play. All the calls
match the native rules, 553,668 checkpoints with none different, and the new game's state equals the PC's at the moment
the equipment is handed out, apart from the members themselves.

In the emulator the session makes four members, views two of them, deletes one and makes it again, and then plays. The
25 screens of character creation, the whole state when Play is pressed, and the first screen of the game all match the
model.

This completes N7d, the title and character creation. What remains around it: the pointer on these screens (only the
keyboard so far, as on the PC with no mouse), the PC save round trip (N7e), and the sounds (N8).

## N7e: the exit test (2026-11-30)

This is the exit test for N7. It tests that saves from the PC version can be loaded and played on the CoCo, and that
saves from the CoCo can be converted to the PC's format and loaded into the PC version.

The PC version is the original EOB.EXE running in our emulator oracle. The oracle is controlled like a player: Load
Game in Progress, a walk around, then Camp, Game Options, Save Game, Yes.

To make sure the PC was actually loading the save, the test reads its memory at every tick after the load key is
pressed. About 105 ticks later the save is fully loaded and visible in memory, byte for byte: all the characters, the
header, the items, and the level's walls and monsters.

I run this test twice, once on level 1 with the fixture save, and once on level 4. For level 4, the PC makes the save
as part of the test: the party starts at the beginning of level 4, walks, then saves.

Then the save is loaded on the CoCo, from the title screen. The CoCo does the same walk with the same keys and saves
from the camp. Its save is read off the card and converted back to the PC's format. It is the same byte for byte as the
PC's save, except for the monsters on the current level, which move by each machine's own clock.

Then the CoCo's save is loaded on the PC. The screen is pixel for pixel the one the PC showed itself after the same
walk. And if the PC saves again, it is the same byte for byte, except for what the first moment after any load does
(one food point per member, timers that were due) and the monsters.

The level maps in a save are compressed by the PC's own LCW encoder, which I wrote in Python step for step from the
original's assembly. It produces the same bytes as the original for all 43 compressed level maps written by the PC's
code in our runs, across all twelve levels. Our notes on that assembly said the encoder had never been checked, so now
it is.

One thing I had to fix: the CoCo always started at the beginning of level 1, even if the save said otherwise. The boot
took the place from the level rather than from the saved game, so a game saved anywhere else started in the wrong
place. Character creation's new game starts at the beginning of level 1, so the last step did not expose it. The boot
now takes the level, square and facing from the saved game.

Now N7 is complete except for the pointer on the title and character creation screens, which is next (N7d4).

## N7d4: the pointer at the start (2026-11-30)

The title and character creation screens now have the pointer, so the joystick or the Color Mouse works there as it
does in the game. This completes milestone N7: camp, saves, event panels, title and character creation.

The trick is that these screens run before the game's own loop exists, so the start reads the joystick itself, the
same way the game's pointer code does, and draws the same arrow, keeping what is underneath.

It follows the PC with a mouse. Moving over a list row selects it and a press picks it. On the character creation
screens, pressing a box or a button does what its key does. The Back icon in the class list works only with the
pointer, as it does on the PC.

The one visible change is the face picker. The CoCo's game runs with the mouse on, so the start now does too, and the
face picker works as the PC's does with a mouse: there is no frame, the left and right arrows turn the faces, and you
press the face you want. Before, it worked as the PC's does without a mouse.

The model, now drawing the pointer, matches the PC's own recording with a mouse (a new party started with a click, then
the first box) pixel for pixel. Level D is unchanged at 553,668 checkpoints.

In the emulator the title's rows are hovered before the game is loaded. Character creation then gets 20 new screens
made with the pointer (only the name is typed): a box, viewing and deleting a member, races, Back, classes, an
alignment, turning and picking faces, Reroll, Modify, Keep, and Play. All 45 character creation screens match the
model, as do the new game's state and its first screen.

Also fixed in the test harness: a screenshot could catch the box animation half drawn under the pointer, so each shot
now waits for a full idle pass first.

Next is N8, sound and the intro.

## N8a: the dungeon's sound (2026-11-30)

The dungeon has sound. It's the game's native PC speaker sounds (PCGAMESN.DAT), one voice, played on the CoCo's 6-bit
DAC, as the sound study concluded. Next is the music in character creation, then the intro (N8b, N8c).

The DAC can do something the PC speaker could not: a volume. Each sound plays quieter with distance, 3 dB per square,
and is not played from 11 squares away. When two sounds start in the same frame, the louder one wins. Pitches above
2.6 kHz play an octave lower.

This was hard because of the GIME's single timer, which was already used for the palette change below the view. Now
the palette change and the sound share one timeline: the timer interrupts at the palette change, at the ends of the
frame, and every 3 lines while a sound plays.

I originally wanted to interrupt at each edge of the square wave, as the study proposed. This drifted in MAME: writing
the high register of the timer restarts the count from the moment of the write, so each interrupt made the next
interval a little longer. Now the interrupts only write the low register, which the timer picks up at its next reload,
so the timeline stays exact.

The boot measures the timer (how many lines it adds to the count it is given, and how many lines a frame has), so this
should work the same in XRoar and on my real CoCo.

Timing each edge around the palette change cost much more than the study's 43 cycles, so the tone is now a phase
accumulator sampled every 3 lines while a sound plays, 5,213 samples a second. The pitch is exact on average. It takes
about a fifth of the CPU while a sound plays and nothing when it is silent.

The palette change now happens one line later than before, on line 122, still inside the guard lines 120 to 123.

The player that runs the PC's sound driver lives at the top of the last page of the level pool, which no level fills
that far. It holds the 63 songs the game can reach, 3.8 KB.

All the game's sound calls are in where the PC makes them: monsters moving, attacking and casting, the party's blows,
throws, potions, wands, damage and level gains, spells and refusals, doors, level scripts, the portals and the ending.
Also the random sound near the party on levels 1 to 3, whose dice rolls the CoCo had been skipping.

Proof: in the emulator every song is played and each tone change matches the model of the PC's driver, in order and
in time, and the output's frequency matches between changes. Level D now also compares every sound call with the PC's,
811,801 checkpoints, none different.

Also fixed in the test harness: the first title screenshot was taken before the screen showed the pointer, so title
shots now wait two frames.

Nobody has heard the sounds yet. There are WAV files of each one from the emulator for listening.

## N8b: character creation's music (2026-11-30)

Character creation now has music, and the click when an icon flashes, mixed in software on the CoCo's 6-bit DAC, as the
DOS port plays them in the Tandy design (three tones).

The character creation scene doesn't run the dungeon's interrupts yet, so the mixer has the GIME timer to itself: an
interrupt every 3 lines, 5,233 samples a second. Each one updates the three 16-bit phases and looks up the sum of the
tones in their high half. This is 143 cycles out of 342, so character creation goes a little more than half speed, but
since it spends most of its time waiting for keys, you only really see it in the drawing.

There's no music player on the CoCo. A tool runs the DOS port's player and records which tones it writes for each tick
(72.8 a second), and that is what the CoCo replays. The music is about 15 KB, the click 35 bytes. The three tones are
shared between the two as the DOS player shares the chip's channels, and when the music ends it starts again, like on
the PC.

This doesn't cost extra memory: the streams are in two pages of the level pool, which character creation doesn't use,
and the sample code is in the dungeon's draw list room in low RAM. Both load from a new file on the card.

Two bugs on the way: reading the GIME register $FF90 to change one bit crashed MAME (the register is write-only), and a
stray write in the start code kept landing on the request byte, so requests now use values that write never makes.

Proof: the emulator logs what the mixer was given at every tick of an 11-minute session (the music asked for 6 times,
the click 28) and every tone matches the DOS port's player given the same requests.

The test harness changed: it was giving the frozen clock its tick budget while the program was still drawing the race
picker (slower now with the mixer running), so the CoCo's box animation was one step behind the model on six screens. It
now gives the budget at the program's next key check, like the model does, and all 45 character creation screens match
the model again.

Next is the intro (N8c). Nobody has heard the music on the CoCo yet.

## N8c: the intro (2026-11-30)

INTRO.EXE's scenes, pictures and sound now play on the CoCo from the card before the title. This completes N8, except
for listening to it.

The intro on the PC changes the screen by 2.5 MB. This is too much to stream from the card along with the sound. So the
CoCo does not play back pixels, but the drawing calls the scenes make.

I made a tool to run INTRO.EXE in the oracle and save all calls to the graphics driver, all 21 picture loads, all 8
palettes, all 51 sound calls and the screen at each tick. I could then replay all the calls to get the oracle's screen
at all 2,722 ticks. One quirk of the driver needed to be modelled: a copy going beyond the bottom of the screen stops at
line 198, so line 199 is never copied at that point. I also had to hook one routine (BlitImage) that writes directly to
page memory rather than calling the driver.

The CoCo version is a 57 KB stream of ops, plus 31 pictures which I converted to the CoCo's colours (1 MB on the card).
Each palette gets its own 16 colours, dithered. When the PC changes palettes, the pages change colour on their own. The
CoCo cannot do that with 16-colour pixels, so at each palette change I load fresh copies of the pages still in use.

The player is 3.5 KB of 6809 code, runs before the title and leaves nothing resident.

The sound is the DOS port's Tandy player given the 51 calls, pre-rendered as one stream. This time it includes the noise
channel, which the intro's effects use. The mixer takes about a third of the CPU.

The first version took 382 seconds for a 147-second intro. Optimizing the copies, the shapes, the dissolves and the
lines got it to 167 seconds.

The rest is drawing the 6809 is just slower at than the PC, like the kings' sprites. The intro also runs slower on a
slow PC, and there the music starts when each scene calls for it. So I measure the CoCo's own timeline once and place
the sound calls on it, so each piece of music starts with its scene. The CoCo's intro is 166 seconds against the PC's
149 in the oracle.

Two bugs on the way: a fast copy loop used the 6809 instruction that pulls four bytes at once, which also overwrote its
own loop counter; and the mixer lost its place in the sound stream because a routine it called reused the register
holding it.

Proof: at 21 points in the intro, the emulator's screen matches the model pixel for pixel, and every one of the 12,130
sound ticks matches the DOS player's.

Pressing a key skips the intro. Every other test session skips it automatically.

Nobody has seen or heard it on the CoCo yet. Next is N9, real hardware.

## N8: after the first play (2026-11-30)

After the first play in XRoar I wrote down what was wrong with the port. This entry covers the fixes.

The buzzing in the dungeon and the noise under the character creation music had one cause: the joystick read. The CoCo
reads the stick through the DAC, trying values on it with the sound muted, once a frame. After the read the DAC kept the
last trial value until the sound wrote to it again, which in a quiet frame of the dungeon could be up to 80 lines later.
And the dungeon's silence sat in the middle of the DAC, so each mute was a large step. In the MAME recording that is a
60 Hz buzz at around -19 dBFS.

Now the sound's last sample is written back to the DAC as soon as the read is done, and the dungeon's tones run from the
bottom of the DAC, which is where a muted sound sits, with the same loudness as before. The buzz is gone from the
recording, and the noise under the character creation music is down by a factor of five, about 45 dB under the music.

The jerky pointer was partly the hardware (64 steps across 320 pixels) and mostly our filter: it only took a reading
when two reads in a row agreed, so while the mouse kept moving the pointer stood still and then jumped. Now it follows a
moving stick and only ignores one-step jitter.

The flashing in the intro was the player loading the next page into the one still on screen at a palette change. The
screen's page now loads last, right before the palette switch. This also fixes the wrong colours at the title.

The intro was choppy in the tower, orb, kings and hands scenes. The packer now trims every drawing operation to what it
actually changes on the CoCo (about a third of them change nothing), and sprites are stored as runs of transparent,
opaque and partial bytes, which makes them much faster to draw. The CoCo's intro now takes 150.1 seconds against the
PC's 149.4. The kings scene is as fast as the PC's; the tower and orb are still about 1.4 times slower.

Character creation spent a quarter of its time drawing text in C with variable shifts, and a sixth in a byte-by-byte
copy. Text is now drawn from tables in assembly, the copy moves two bytes at a time, and a few other paths are faster.
The whole flow takes about a third of the time.

The speedup revealed a race in the test harness: it pressed keys while character creation was still drawing, and the
game flushed them, as it does on the PC. The harness now waits until the game is actually asking for a key.

All the checks pass again: the intro's 21 points pixel for pixel and its sound, the 45 character creation screens, the
dungeon sounds, and the rest of the full check.

Next is to play it again in XRoar to hear and see the difference.

## The start's screen and the 6309 (2026-11-30)

After my first play I asked for a Pool of Radiance style start screen and for speedups for people with a Hitachi 6309
in their CoCo 3.

Before this, LOADM showed the command you typed, and at EXEC there were a couple of seconds of red and green garbage
before the intro's first picture came up.

Now LOADM shows a title on BASIC's text screen (Eye of the Beholder, Color Computer 3, Loading), written by the first
record of the boot file. At EXEC the loader first checks for a CoCo 3 with 512K. If it isn't there (a CoCo 1 or 2, or a
CoCo 3 with 128K), the loader prints a message through BASIC and returns to the OK prompt.

If it is, the loader switches to a colour 40-column text screen with the title in gold, the computer, the processor
(Motorola 6809, or Hitachi 6309 in native mode), the storage (IDE with 8-bit or 16-bit transfers) and a loading bar.
The bar counts the sectors read up to the intro's first picture. The loader moves it, then the intro moves it with its
own reads and fills it before going to black.

The loader no longer reads the two game screens at boot, because the intro overwrites them and reads them back when it
ends. That saves 128 sectors, and frees the block where the loading screen lives.

On a 6309 the loader switches to native mode, which runs the same code in fewer cycles. Quitting to BASIC switches
back, since Disk BASIC's disk interrupt handler expects a 6809 interrupt frame. The Pool of Radiance port found that
one.

To figure out where 6309 instructions would help, I traced every instruction of 26 redraws in MAME's debugger. Copying
the view's blocks was a quarter of all the cycles. So there are eight 6309 patches, 375 bytes, carried in the boot file
and written over the 6809 code only on a 6309. The first is the view copy with LDQ and STQ, four bytes per instruction.
The rest are TFM block moves for the background, the compass, fills, the party block copies, the message scroll, the
card reads and a copy the rules use. The intro swaps in TFM versions of its own copies when it starts. The tricky part
is that each patch has to fit exactly where the code it replaces sits, so that the 6809 game is the same bytes as
before.

The first full check on MAME's 6309 found a race the 6809 also had: interrupts were acknowledged too early at boot,
which made the sound restart its timing once. Fixed for both machines.

The numbers in MAME, 6809 against 6309:

- a walk's redraws: 117 ms against 88 ms
- a level change: 2.7 s against 1.5 s
- a message: 110 ms against 72 ms
- loading a saved game: 3.9 s against 2.4 s
- the intro's slow tower scene: about twice as close to the PC's timing

Every check passes on both machines: all the screens, the sound, the intro and the exit test.

None of this has run on real hardware yet, and XRoar marks its own 6309 as unverified. Next is to try it in XRoar,
including with CPU=6309.

## After the second play (2026-11-30)

Here's what was behind the eight notes I left after my second play in XRoar. Seven are fixed:

- CPU=6309 still reported Motorola 6809 at boot. The CPU test only looked at the W register, which XRoar's 6309 has
  at FFFF after power-up. The test assumed the reset cleared it, as the Pool of Radiance port did. Now I set the W
  register and read it back. A 6809 just ignores the set. I traced this in XRoar on both CPUs.
- The spell book showed corrupted spell names. The spell panel is in one memory bank but asked another bank for the
  names as pointers, then read them with its own bank mapped, so it printed its own code as text. Now it copies the
  names, and a new check compares each row of the panel with the game's spell names.
- The spell book flashed in combat. The panel was only ever drawn on one of the two screens, so every redraw of the
  view toggled between the panel and the compass. Now it is drawn on both screens and, like the PC version, the
  compass is not drawn while the spell book is open.
- The weird blue line after closing an inventory, KIMILOFIMMAROF, was the level up message: Kimil and Immar had just
  gained a level. The name printed, but the rest of the message was read from the wrong bank. The same bug was hiding
  in the poisoned and paralyzed messages. Now the build refuses any call that passes a pointer into its own bank to
  another bank, and on the old code it found 12 of them.
- The sound on/off preference didn't work. The sound code read the setting from the saved game, which only updates
  when you save. Now it reads the live one.
- Throwing an item by clicking in the top half of the view works now. It was in the original and I had left it for
  later.
- The lag when attacking while being attacked is found but not fixed yet. The mouse buttons are only read once per
  pass of the main loop, so a click made and released while the game is busy with a monster's attack is lost. I tried
  latching the buttons in the vertical blank interrupt, but the full check kept failing with it, so I took it out.
  Afterwards it turned out the test harness had the same problem: its own clicks were too short and fell into those
  busy gaps (scribing a scroll keeps the camp from reading the buttons for over two seconds). The harness now holds a
  click until the game takes it, so the latch can get another go on solid ground.
- The scrolls still visible in the alcove: taking an item out of a wall niche didn't refresh the list the view draws
  from. Now it does, as picking an item up from the floor always did.
- The dagger displayed as a rock: moving an item into a hand from the inventory updated the inventory but not the
  party block's copy of the hands, so the previous item came back when the inventory closed.

I also built a little harness for playing: it places the party or monsters somewhere, clicks and presses keys with
the game clock running, and takes snapshots of both screens.

All the checks pass again, on the 6809 and the 6309. Next is another play in XRoar, including on the 6309.

## The attack lag fixed (2026-12-01)

My second play had a lag when attacking. The game was only looking at the mouse buttons once each time through the
main loop, so a click that happened and was released while the game was busy with a monster's attack was lost.

I fixed that by having the vertical blank interrupt look at the buttons every frame (60 times a second) and latch any
new press for the main loop, which then acts on it where the pointer was drawn at the time. Each press is counted
once, by whichever of the two looks sees the button go down first.

I tested this by having the rules run a self test that keeps the game busy for 21 seconds while the harness taps the
button for a twentieth of a second. Without the fix the tap is lost; with it, the tap is acted on once, right after
the self test completes.

The first time I ran the full checks with this in place, the game crashed right after the level 5 panel, on the next
level change. That turned out not to be the latch. An item with a stray icon asked for a floor picture past the end of
the level's table, whose record said 0 sectors. The card takes 0 as 256 sectors, so 128 KB poured into memory over the
game state, the rules and the kernel. It depended on timing, which is why it only came up now and then, and the latch
shifted the timing enough to expose it.

I fixed this by making the picture loader refuse a picture past the table or with no sectors; the item just isn't
drawn. The full checks pass again on the 6809 and the 6309. Next up is another play in XRoar, to see how it feels in
the heat of battle.

## The 6309 in XRoar (2026-12-01)

When I first played in 6309 mode in XRoar, two things went wrong: Pray for Spells stopped on a red screen and hung,
and the Westwood logo at the start of the intro was smeared diagonally.

Both came from one of the 6309 speedups: reading a sector from the CF card with the 6309's block move instruction,
TFM. When an interrupt comes in the middle of a TFM, the 6309 has already read the next byte but not stored it, and it
reads it again after the interrupt. From memory that changes nothing, but from the card's data register it swallows a
byte. The game reads the card with the sound's fast timer interrupt running, so every interrupt during a read lost a
byte: the pictures drifted one byte per interrupt, which is the diagonal smear, and reading past the end confused the
card, which is the red card-failed screen at Pray.

MAME's 6309 doesn't do this, so all my checks passed there. XRoar does, as the real chip is reported to. I found it by
stopping XRoar at the logo through its debugger port, rendering the screen, and turning the 6309 features off one at a
time.

The fix is to put the game's card reads back on the plain loop, which native mode still speeds up. The boot loader
keeps its TFM read since it runs with interrupts off. With that, the intro's logo in XRoar on the 6309 is identical to
the 6809's.

## The card beside HDB-DOS (2026-12-01)

With the port playing well, the next step is my real CoCo 3. The emulators' card image starts at sector 0 of the
CompactFlash card, but my SuperIDE card belongs to HDB-DOS: 256 virtual floppy drives starting at sector 339,420, my
own disks in drives 4 and 5, and NitrOS-9 below that.

So I did what the poolrad port did in its step 8.12, which booted on this same machine the first time: the game takes
a run of free HDB-DOS drives (210 to 231) and reads them itself. Drive 210 is a normal disk with BOOT.BIN, so HDB-DOS
can LOADM it, and the card image fills drives 211 to 231.

The card driver now adds a base sector, built into the game, to every read and write; it is 0 on the emulators' cards.
The loader says "No game data at this card's place" instead of crashing if the directory isn't there. The Multi-Pak
selects point at the SuperIDE's slot for both I/O and ROM, so Quit Game ends at HDB-DOS's OK prompt.

`make n1-card` builds build/card/EOBIDE.IMG, and tools/ncard.py puts it on the card: it maps which drives are in use,
checks that the card is the right one and the place is free, writes and reads back, keeps the saved game on an
update, and pulls a saved game to the PC.

To prove it, a test build placed the image at card sector 130,851, past 65,536 so the base's high byte and carry are
used, and ran the whole MAME check: 515 screens identical, the saves, the exit test, the intro, and the sectors before
the image still zeros. The real build, at sector 472,350, boots to the intro in XRoar on both CPUs with the same screen
as the standard build. The card tool passed its tests on a fake 256 MB card laid out like mine.

What is left unproven is the LOADM from HDB-DOS itself, since no emulator has HDB-DOS, and anything on the CoCo. The
steps are in docs/CARD.md.

## The AdLib's music (2026-12-02)

So far the intro and character creation played the Tandy design's music: the AdLib music arranged for three
square-wave tones. Since the CoCo makes its sound in software, I wanted to see if I could play the AdLib's own music
instead.

The AdLib's OPL2 chip is too much for a 1.79 MHz 6809 to emulate in real time, with two operators per voice for every
sample. But if you look at the chip at any given moment, each voice is only repeating the same period of a wave. So you
can run an emulation of the chip (ymfm) in advance on the PC, and for every tick (72.8 a second) record the shape,
loudness and pitch of each voice. The CoCo then stores those wave shapes in small tables and mixes up to 8 of them,
along with the click, to the 6-bit DAC.

I got this to work for character creation first. It plays 3,925 samples a second, and in MAME every one of the 36,212
ticks was the same as the model. The match with a real AdLib rendering went from 0.43 for the Tandy arrangement to
0.885, with 1 being identical.

The intro's music is played by Westwood's own AdLib driver, called as the scenes go. So I run that driver on the PC
model and give it the intro's 51 sound calls at the moments the CoCo reaches them. That way the music and pictures stay
together.

Then I tried it on my real CoCo 3. It sounded ok, but the intro was too slow (227 seconds in MAME, compared to 150 with
the Tandy music). Also the bass at the opening sounded crackly.

The likely reason for the crackle was that the opening bass is a 17 Hz voice near full volume, which nobody can hear.
What was heard was its side effects, like the coarse steps of its 64-entry table, jumps in level, and clipping.

So I dropped the parts under 38 Hz, used 128-entry tables for low notes, and centered silence in the middle of the DAC
for the intro.

To make it faster, the intro now plays a sample every 5 scan lines instead of 4 (3,140 a second), only the five voices
you would hear, and has a much lighter tick.

The intro is now 151.5 seconds in MAME, and its match with the AdLib went up from 0.815 to 0.882.

I listened to it on the CoCo and I am happy with it, so it is now the music of record for the intro and character
creation. The Tandy music is still there as a build option (FM=0).

Proof: the full MAME check passes on the 6809 and the 6309, with every tick of both pieces the same as the model.

## Version 1.0 (2026-12-02)

I decided to call this 1.0, since I have played it enough on my CoCo 3 and the emulators that I am comfortable with it.

There are two builds: one for the CoCo SDC, and one for the XRoar emulator. I decided not to make floppies, given how
large the game is (6.5 MB). The SuperIDE card can still be built from the source.

The CoCo SDC build is a single file called EOB.DSK. Its start is a standard bootable disk, and the rest of the file is
the game's data, which it reads using the SDC's own commands. It starts by itself when you turn on the CoCo, like my Pool
of Radiance port's latest version.

That made quitting more tricky, since quitting means restarting BASIC, which would then start the game again. To solve
this the game leaves a flag in memory (the two letters EO) that survives the restart. The start program sees the flag
and stops.

In prepping for release I found a few things left over. The N and P keys still skipped levels, which I had added for my
test harness, so pressing P when you were playing would send you to another level rather than showing your character.
Now they only do that in the test harness.

Also the built game had the faces of my own party, from my test save. Now no build includes anything from a saved game,
and the faces are always read from the card when a game starts.

I also added the version number to the loading screen, and a changelog.

As proof, the whole check passes in MAME on the 6809 and the 6309 for both builds. For the SDC I wrote a model of it and
ran the check against that. XRoar boots the release folder to the title screen.

What is left is to try the SDC build on a real CoCo SDC. I will be publishing the port together with the video about it.

## Playing without a mouse (2026-12-03)

I wanted to know how the PC game was played when there was no mouse, and what that would mean for someone who had no
mouse or joystick on their CoCo 3.

The original game has a full keyboard mode, which is enabled by pressing the "Mouse is ON" button in the camp, or
automatically when there's no mouse. The pointer disappears and a white frame appears around one hand of one of your
party members. The W, S, Z and A keys move the frame around, the U key uses whatever item is under it, D drops it, T
throws it, G picks one up from the floor, and M works the wall ahead.

My port was missing this keyboard mode. The button did nothing, and in the dungeon you could not pick up, drop or throw
anything using just the keys. Also, you could not change the order of the characters in the party, which is possible on
the PC with a right click on the name, or using SHIFT with the F1 to F6 keys.

Both are in now. On the CoCo, the SHIFT and ALT keys with 1 to 6 pick up the member and swap them, and the BREAK key
cancels.

The only thing I added that the PC does not have is the M key on the title screen to turn off the mouse, which is useful
because the CoCo cannot detect whether a mouse is plugged in, where the PC asks its mouse driver.

The tricky part was to make space. There were only a few bytes left in the parts of memory which must be there all the
time, so I moved some code which is not often used, such as saving the game, to a page which is read from the disk on
demand.

I have not tested this on a real CoCo 3 with no joystick plugged in. But the host build of the rules now also plays a
session of this mode's keys against the original, and there's not a single difference in the 829,934 checkpoints
overall. Also, in MAME, the frame around the hand, the swapping of characters and the M key are the same as the model
down to the pixel.
