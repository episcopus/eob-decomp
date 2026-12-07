Eye of the Beholder for the Tandy CoCo 3: XRoar
===============================================

What is in this folder
  EOB.IMG         the whole game on a (virtual) IDE disk, 6.6 MB, the only data file; the saved game is written into it
  BOOT.BIN        the program that starts it
  Play.command    starts XRoar with both (macOS: double-click; if macOS refuses, right-click, Open. Linux: sh Play.command)
  Play.bat        the same for Windows
  roms            put the CoCo 3 ROM here: coco3.rom (XRoar's own ROM folder works too: ~/.xroar/roms)

You need
  XRoar 1.x (https://www.6809.org.uk/xroar/; on a Mac: brew install xroar) and the CoCo 3 ROM, coco3.rom, which is not
  part of this folder.

Playing it
  Start Play.command or Play.bat. The host's mouse moves the pointer. The same from a command line:
  xroar -m coco3 -ram 512 -ram-init clear -tv-input rgb -rompath roms -cart ide -load-hd0 EOB.IMG -joy-right mjoy0 -run BOOT.BIN
  Add   -machine-cpu 6309   for a Hitachi 6309, which is faster.

  From XRoar's menus: Machine, Tandy CoCo 3 (512 KB); Cartridge, IDE Interface; the right joystick from the mouse; HD 0,
  insert EOB.IMG; TV input, RGB; then File, Run, BOOT.BIN.

Saved game
  It is written into EOB.IMG: keep a copy of the file to start over.

What is proven
  This build boots to the title in XRoar 1.12.1 and a sector the game writes is in EOB.IMG; the whole test of the port
  passes on the same build in MAME's IDE, on the 6809 and the 6309.
