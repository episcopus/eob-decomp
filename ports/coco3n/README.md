# ports/coco3n: Eye of the Beholder rewritten for the Tandy Color Computer 3

A native port: a new 6809 engine and rules written for the CoCo 3, keeping Westwood's data and the decomp's
behaviour, as the C64 port kept them for the C64. Everything that does not depend on play is baked on the host
(`tools/nbake.py`) into the GIME's own form; the CoCo reads it in place. `docs/PLAN.md` says why (the translated port,
`../coco3`, stopped paying at 7 to 8 s a turn) and how; `HISTORY.md` is the story.

## Plan

| Step | What | State |
|---|---|---|
| N1 | the 3D view's walls, natively; walking level 1 | done: a redraw in 80 ms (67 to 83) against 7.4 s; every view the decomp's (`docs/PLAN.md` sections 2, 4, 5) |
| N2 | the whole view (decorations, doors, items, compass), all twelve levels, level packs from the card | next |
| N3 to N9 | monsters, the interface, the rules, the scripts, camp and saves, sound and the intro, real hardware | `docs/PLAN.md` section 6 |

## Commands

| Command | What |
|---|---|
| `make n1` | bake level 1, assemble the program and the loader, the boot disk and the card (`build/n1`) |
| `make n1-check` | the same booted in headless MAME (Disk BASIC, `LOADM"BOOT":EXEC`), a walk and 40 places over the level, each redraw timed, each screen against the baker's pixel for pixel, each move against the decomp's rule |
| `make n1-play` | the same in an XRoar window: UP forward, DOWN back, LEFT and RIGHT sideways, F1 and F2 turn; `CPU=6309` on XRoar's Hitachi 6309 |
| `make n1-card` | (step N9a) the game for a SuperIDE's CompactFlash card beside HDB-DOS, `build/card/EOBIDE.IMG`; `tools/ncard.py` puts it on the card (`docs/CARD.md`) |
| `make n1-card-check` | the same at a test place on the card (past 65,536 sectors) and the whole check on it in MAME |
| `MACHINE=coco3h scripts/n1.sh check` | the check on MAME's 6309 machine (native mode and its patches, `src/boot/p6309.asm`) |
| `scripts/n1.sh boot` | the start as the player sees it: a snapshot every `BOOT_STEP` seconds from the LOADM to the intro (`build/boot/LABEL`); `MACHINE=coco3h`, `RAM=128K` |
| `scripts/n1.sh repro` | a play note reproduced: `PLAY="p:cell:dir f:i c:jx,jy,b k:KEY w:s s:name ..."` (lua/n1.lua N1_PLAY), snapshots in `build/repro/LABEL`; `TRACE=1` with `t:name`/`t:off` |
| `scripts/n1.sh prof` | a walk's profile (`tools/nprof.py`); `TRACE=1` traces each redraw in MAME's debugger, every instruction counted |
| `make bake-check` | the baked tables against the decomp's view model on every cell and facing of level 1 |
| `make viewref` | the view model against the host port's walk playtest (`make port-playtest NAME=walk MONKEY=0` at the root first) |

The intro and character creation play the AdLib's own music (`docs/PLAN.md` 4.8; `FM=0` builds the Tandy design's). Its
build reads ymfm (`make ymfm` at the root) and the DOS port's captures (`make -C ../dos ref sound`).

Toolchain as `../coco3` (`make -C ../coco3 doctor`): the `jamieleecho/coco-dev` image (LWTOOLS, ToolShed, MAME,
chdman), XRoar on the host, ROMs in `roms/` (not in git; `coco3.rom`, `coco_fdc/disk11.rom`; MAME's sets `coco3.zip`
and `coco3h.zip`, the 6309 machine's).

## Conventions

As the rest of the repository (`../../AGENTS.md`): evidence for every claim, small commits (`coco3n: <what> [N<n>]`),
no em or en dashes. The ROMs and the game's data are never committed; everything baked is under `build/`.
