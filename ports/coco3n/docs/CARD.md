# The game on a SuperIDE's CompactFlash card (step N9a)

This is how to play the native port on a real CoCo 3. You need:

- a CoCo 3 with 512 KB;
- a Cloud-9 SuperIDE (or a Glenside IDE) with HDB-DOS, and its CompactFlash card;
- a card reader on the Mac.

The game shares the card with HDB-DOS and anything else on it. It takes a run of HDB-DOS's virtual drives that nobody uses, 210 to 231 by default. The poolrad port uses 200 to 205.

- Drive 210 is an ordinary disk holding `BOOT.BIN`, which HDB-DOS can list and load.
- Drives 211 on hold the game's card image. Only the game's own driver reads them (`src/kern/ide.asm`, with the image's first sector built in).

`tools/ncard.py` writes the card. It writes only at the place the build says, and refuses if anything there is not empty or an older build of this game.

## Build

```bash
make n1-card
```

This takes about two minutes and writes `build/card/EOBIDE.IMG` (22 drives, 6.8 MB) and `build/card/ide.env`, which records the place. The defaults are for the 256 MB card on the SuperIDE sheet:

| Option | Default | What it is |
|---|---|---|
| `IDE_HDB_OFFSET` | `339420` | the card's HDB-DOS offset (`$052DDC`) |
| `IDE_DRIVE` | `210` | the drive holding `BOOT.BIN`; the image goes in the drives after it |
| `IDE_SLOT` | `1` | the SuperIDE's Multi-Pak slot. The game selects it for both I/O and ROM, so Quit Game ends at HDB-DOS's `OK`. Without a Multi-Pak it changes nothing. |
| `SAVE` | the fixture | a PC `EOBDATA.SAV` to start from (LOAD GAME IN PROGRESS) |

## Put it on the card

With the card in the Mac's reader (say it shows as `/dev/disk4` in `diskutil list`):

```bash
diskutil unmountDisk /dev/disk4
sudo dd if=/dev/rdisk4 of=superide-backup.img bs=1m
sudo ../../.venv/bin/python tools/ncard.py map /dev/rdisk4
sudo ../../.venv/bin/python tools/ncard.py check /dev/rdisk4
sudo ../../.venv/bin/python tools/ncard.py write /dev/rdisk4 --yes
diskutil eject /dev/disk4
```

- `dd` backs the card up first.
- `map` is read only. It shows which drives are in use (`#`) and the highest free run of 22 drives. If 210 to 231 are not free, build again with `make n1-card IDE_DRIVE=n` using the drive it suggests.
- `check` is read only. It must say `OK: nothing in the way`. It checks:
  - the card's size;
  - that drive 4 has a directory where HDB-DOS keeps it, which proves the offset;
  - that the game's drives are free.
- `write` writes the file and reads it back.

## Play

With the power off, put the card in the SuperIDE. Switch on; HDB-DOS starts. Then type:

```
DIR 210
LOADM"BOOT:210":EXEC
```

`DIR 210` should list `BOOT BIN`, which proves the drive. The loading screen then shows what was found: the CPU (6809 or 6309), the card's transfer mode, and a bar. The intro follows.

If the loading screen shows something in red, send that text:

| Message | Meaning |
|---|---|
| `no IDE card answers` | the interface is not on the selected slot |
| `No game data at this card's place` | the build's place and the card's do not match |
| `Loading failed: card read error` | the card stopped while reading |

## Update with a newer build

Run `make n1-card` again, then the same `check` and `write`. `check` reports an older build at the place (`UPDATE`). `write` replaces it and keeps the card's saved game (`SAVE.DAT` and `SAVELV.DAT`).

The saved game is the game's state as the CoCo holds it in memory. If a build changes that state's layout, it cannot read an older saved game. In that case:

- `--fresh-saves` takes the build's own saved game instead; or
- pull the saved game first, then build with it (`make n1-card SAVE=dir/EOBDATA.SAV`).

## Saved games to the PC

```bash
sudo ../../.venv/bin/python tools/ncard.py saves /dev/rdisk4
sudo ../../.venv/bin/python tools/ncard.py pull /dev/rdisk4 --to save-from-coco
```

`pull` writes `SAVE.DAT`, `SAVELV.DAT` and the PC's `EOBDATA.SAV` (`tools/nsave.py export`, proven by N7's exit test).

## What is proven, and what is not

- `make n1-card-check` builds the game at a test place, card sector 130,851 (`$1FF23`). That place exercises the base's high byte and its carry. MAME then runs the whole check on a disk with the image there:
  - every session (play, saves, the scripts, the title with no save, character creation, the exit test, the sound, the intro);
  - the sectors before the image are still zeros afterwards.
- The card tool was tested on a fake 256 MB card, with HDB-DOS disks in drives 4 and 200 to 205 as on the owner's card:
  - map, check, write and read back;
  - an update that keeps a saved game, and `--fresh-saves`;
  - pull;
  - refusals: data in the run, another offset, a smaller card.
- Not proven, because neither emulator has HDB-DOS: `LOADM"BOOT:210"` itself. The boot drive is the emulators' `BOOT.DSK`, sector for sector, in the first half of each card sector (the HDB-DOS manual's layout), which is the layout the poolrad port loaded from on this card.
- Not yet seen on the CoCo: everything.
