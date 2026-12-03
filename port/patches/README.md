# port/patches: what the ports change in the game's source, on purpose

`src/` is the original and stays it. A patch here is applied, as the build starts, to a copy of the unit it names
(`patch -p1 --fuzz=0`, so a change in `src/` under a patch fails the build); every build that plays the game uses the
same file:

| Patch | Change | Used by |
|---|---|---|
| `no-manual-check.patch` | The copy protection is skipped. `FindWordPanel` (ovl2:09ED) asks for a word from the manual the first time the party takes the stairs down at level 1 (18,23) and level 6 (1,20), and quits the game after three wrong words. It now returns as a right first answer would, with nothing drawn, after rolling the die that picks the word (`RollDice(1, 30, -1)`), so what is random afterwards is unchanged | the SDL port (`port/port.mk`), the Tandy 1000 EX build (`ports/dos/patches/series`), the first CoCo 3 port (`ports/coco3/scripts/tc2c.sh`, branch `port/coco3`) |

The native CoCo 3 port (`ports/coco3n`) is its own program and never asked (its script op E6h rolls the same die).
`make rebuild` links the original programs, which ask.

`make port PORT_PATCHES=` builds the SDL port without them; `make port-playtest NAME=stairs-level1` and
`NAME=stairs-level6` (`tests/playtest/`) fail on that build and pass on the patched one. `make -C ports/dos manual`
is the same test of the DOS build, against the build without patches.
