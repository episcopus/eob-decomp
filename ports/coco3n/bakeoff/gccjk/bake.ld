/* bake.ld: GNU ld's script for the bake-off's image from JKBert's gcc6809 (tools/bakeoff.py): one block from
   $2000, the startup first; .bss is not loaded (driver.c clears its state). */
ENTRY(__start)
SECTIONS
{
  . = 0x2000;
  .text : { *(.text.start) *(.text .text.*) }
  .rodata : { *(.rodata .rodata.*) }
  .data : { *(.data .data.*) }
  .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) }
}
