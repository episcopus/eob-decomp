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
