/* bake.cmd: vlink's script for the bake-off's vbcc image (tools/bakeoff.py): every section in one block from $2000,
   in load order, the startup first; .bss is not loaded (driver.c clears its state). */
MEMORY
{
  ram : org = 0x2000, len = 0x5E00
}

SECTIONS {
  .text: { *(.text) } > ram
  .rodata: { *(.rodata) } > ram
  .dpage: { *(.dpage) } > ram
  .data: { *(.data) } > ram
  .bss (NOLOAD) : { *(.bss) } > ram
}
