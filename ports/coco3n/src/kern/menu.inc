* menu.inc: the camp menu's RAM (step N4f, src/kern/menu.asm), shared by n1.asm and ptr.asm
c_req           EQU     $1FA0           1: the camp asked for (ptr.asm pdisp), n1.asm's loop opens it
c_on            EQU     $1FA1           1 while the camp's loop runs: pdisp leaves it the presses
c_prs           EQU     $1FA2           the press pdisp left (1 the left button, 2 the right), 0 none
c_cur           EQU     $1FA3           RunCampMenu's curMenu, nextMenu, lit and hot (buttons: gButtonDefs
c_next          EQU     $1FA4           indices; $FF none)
c_lit           EQU     $1FA5
c_hot           EQU     $1FA6
H_CMP           EQU     $10FA           written for the harness: 1 while the camp draws, then 0
P_PREFS         EQU     $1700+195       the party table's last byte: bit 0 the tunes on, bit 1 the sounds
