* rt.inc: the direct page words that boot1.asm and ide.asm share (the subset of ports/coco3's
* src/rt/rt.inc that they use; the native port keeps their places).
ide_mode        EQU     $78             byte: 0 words through the latch, 1 bytes (ide.asm)
ide_lba         EQU     $79             3 bytes: the sector to read, big-endian
k_cpu           EQU     $7D             byte: 1 a Hitachi 6309 in its native mode (boot1.asm), 0 a 6809
