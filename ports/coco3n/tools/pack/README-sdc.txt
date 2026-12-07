Eye of the Beholder for the Tandy CoCo 3: CoCo SDC
==================================================

What this is
  EOB.DSK, one file of 6.7 MB: a bootable 35 track disk at its start and the whole game behind it. The game reads its
  data through the CoCo SDC's own commands, so there is nothing to swap. It starts by itself.

You need
  A CoCo 3 with 512 KB (6809 or 6309), an RGB monitor for the right colours, and a CoCo SDC with its SDC-DOS.

Playing it
  1. Copy EOB.DSK and STARTUP.CFG from this folder to the top of the SD card. STARTUP.CFG holds one line,   0=EOB.DSK
     which mounts the game as drive 0 at every start; nothing needs editing.
  2. If the card already has a STARTUP.CFG of yours, do not replace it: add the line   0=EOB.DSK   to it instead (in place
     of any other line for drive 0). To mount it by hand instead, type:   DRIVE 0,"EOB.DSK"
  3. Switch on. EOB.DSK holds an AUTOEXEC.BAS, so the SDC's Disk BASIC loads the game by itself. If yours does not run
     one, or you mounted the file by hand, type:
     RUN"AUTOEXEC"     and press ENTER   (LOADM"BOOT":EXEC does the same)
  With a Multi-Pak, put the SDC in the slot the switch selects. The game leaves that choice alone.

Stopping
  EXIT TO DOS at the title and Quit Game in the camp end at BASIC's OK; the game does not start again by itself until
  the next time AUTOEXEC.BAS runs.

Saved game
  It is written into EOB.DSK. Copy the file from the SD card to keep it; a newer EOB.DSK copied over it has no saved game.

If it stops while loading
  The loading screen says what it found. "no CoCo SDC answers": the SDC is not on the selected slot. "Mount EOB.DSK as
  drive 0": another file is there. "Loading failed: card read error": drive 0 has no image, or the card stopped.

What is proven
  The whole test of the port passes on this build in MAME with a model of the SDC's registers, on the 6809 and the 6309,
  the autostart and the quit with it. It has not been run on a real SDC or on VCC yet: if it stops, send what the screen says.
