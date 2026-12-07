* ptr.inc: the pointer's RAM (src/kern/ptr.asm, and pcut.asm's cut)
p_x             EQU     $1B00           word: the pointer (its hot spot, the shape's corner)
p_y             EQU     $1B02
p_btn           EQU     $1B03           the buttons down at the last look: bit 0 the left, bit 1 the right
p_lat           EQU     $1ED3           the presses the irq saw since ptick's last look (n1.asm irq; bits as p_btn)
p_rx            EQU     $1B04           the axes' last readings, and the values taken
p_ry            EQU     $1B05
p_jx            EQU     $1B06
p_jy            EQU     $1B07
p_sel           EQU     $1B08           gInventoryMember
p_clk           EQU     $1B09           the presses offered to the nodes (for the harness)
p_n             EQU     $1B0A           the nodes the last one called (to 8, in p_log)
p_log           EQU     $1B0B
p_c             EQU     $1B13           prect: a line's bytes; pdisp: the press
p_r             EQU     $1B14           prect: the lines; pdisp: the node
pr_x            EQU     $1B15           word: prect's corner
pr_y            EQU     $1B17
p_nx            EQU     $1B18           word: place's x
p_blv           EQU     $1B1A           the level ptab made p_tb for ($FF none)
p_k             EQU     $1B1B           counters
p_k2            EQU     $1B1C
p_k3            EQU     $1B1D
p_t             EQU     $1B1E
p_cnt           EQU     $1B1F           pdisp: the list's nodes
p_ra            EQU     $1B20           screen A's: drawn (1), its x (word) and y, then what it covers (144)
p_rb            EQU     $1BB4           screen B's (to $1C47)
p_pd            EQU     $1C48           the shape cut for x even, then odd: 16 lines of 9 (mask, pair) (to $1E87)
p_tb            EQU     $1E88           the pairs' bytes above the split, on the guard lines, below (3 by 25)
* the carried item (step N5b2): its icon, and the state of its draw (pidraw)
* (p_icn and p_live, which n1.asm's kptr sets too, are in inv.inc)
p_q             EQU     $1ED6           pidraw: DrawShape's left clip quirk applies
p_cx            EQU     $1ED7           word: the icon's corner, x (signed)
p_cy            EQU     $1ED9           word: and y
p_b0            EQU     $1EDB           word: the screen byte of its first column (signed)
p_src           EQU     $1EDD           word: the cut for its parity
p_ln            EQU     $1EDF           word: the line's first byte on the screen
p_lr            EQU     $1EE1           word: a byte's two colours
p_yy            EQU     $1EE3           the line
p_te            EQU     $1EE4           the line's dither tables for an even x and an odd x (their high bytes)
p_to            EQU     $1EE5
