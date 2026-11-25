* inv.inc: the inventory's RAM (step N4d, src/kern/inv.asm), shared by n1.asm, ui.asm and ptr.asm
INV             EQU     $1910           the party's inventories: 6 of 32 bytes (tools/nui.py inventory_record)
I_FOOD          EQU     27              a member's: the 27 places' icons ($FF none), the food, the quiver's count
I_QUIV          EQU     28
i_mode          EQU     $19D0           gPanelMode: 0 the party blocks, 1 the inventory of p_sel
i_req           EQU     $19D1           1: the screen's right part to draw again (ptr.asm pdisp, or the harness)
i_cur           EQU     $19D3           gCursorSlot
H_PNL           EQU     $10F9           written for the harness: 1 while the right part is drawn, then 0
