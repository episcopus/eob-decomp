* inv.inc: the inventory's RAM (step N4d, src/kern/inv.asm), shared by n1.asm, ui.asm and ptr.asm
INV             EQU     $1910           the party's inventories: 6 of 32 bytes (tools/nui.py inventory_record)
I_FOOD          EQU     27              a member's: the 27 places' icons ($FF none), the food, the quiver's count
I_QUIV          EQU     28
i_mode          EQU     $19D0           gPanelMode: 0 the party blocks, 1 the inventory of p_sel, 2 its character information
i_req           EQU     $19D1           1: the screen's right part to draw again (ptr.asm pdisp, or the harness)
i_cur           EQU     $19D3           gCursorSlot
H_PNL           EQU     $10F9           written for the harness: 1 while the right part is drawn, then 0
INFO            EQU     $1F00           the party's character information: 6 of 26 bytes (tools/nui.py info_record):
I_STATS         EQU     0               the six stats, the strength's percentile, the armour class, the race, the
I_PCT           EQU     6               class, the alignment, the three levels, the three experiences (big-endian)
I_AC            EQU     7
I_RACE          EQU     8
I_CLASS         EQU     9
I_ALIGN         EQU     10
I_LEVELS        EQU     11
I_EXP           EQU     14
p_icn           EQU     $1ED4           the pointer's icon (ptr.asm, step N5b2): 0 the arrow, else gItemIcons[p_icn]
p_live          EQU     $1ED5           nonzero once ptr.asm's pinit has run (n1.asm kptr cuts and draws only then)
