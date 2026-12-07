# Eye of the Beholder for the Tandy Color Computer 3

Two builds of the same game, a folder each, with its own README.

| Folder | For | Files |
|---|---|---|
| `01-coco-sdc` | a CoCo 3 with a CoCo SDC; it starts by itself | `EOB.DSK`, `STARTUP.CFG`, `Controls.pdf` |
| `02-xroar` | XRoar on a Mac, Linux or Windows | `EOB.IMG`, `BOOT.BIN`, a launcher, `Controls.pdf` |

Both need a CoCo 3 with 512 KB (real or emulated), a 6809 or a 6309, and an RGB monitor (or the emulator's RGB setting)
for the right colours. The CoCo 3's ROM is not included. `Controls.pdf`, in each folder, is the keys on one page to print.

For a SuperIDE or Glenside IDE with HDB-DOS, the card image is built from the source for your card: `docs/CARD.md` in
`ports/coco3n`.

The folders contain the game's data (art, maps, text, sound), which belongs to its owners. The public source repository
does not: it builds these folders from your own copy of the game.

Licences: `LICENSES.txt`.
